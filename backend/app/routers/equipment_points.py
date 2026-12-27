"""设备关联 WinCC 测点（用户 2026-12-27，设计见 docs/LEARNING_DESIGN.md）。

- 设备和测点多对多：一个泵池液位可能对应两台泵
- 程序只按设备编号给建议，人勾选保存后才算关联
- 要同时有 wincc.link 和这台设备的 equipment.manage；只读点表，不碰接收服务和历史数据
"""

import hashlib
import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, equipment_parts, permissions
from ..db import begin_sqlite_write, get_db
from ..equipment_point_match import code_pattern, guess_role
from ..models import Equipment, EquipmentPart, EquipmentPoint, User, WinccPoint, WinccSource
from ..security import get_current_user
from . import wincc

router = APIRouter(prefix="/api/equipment", tags=["equipment"])
DB = Annotated[Session, Depends(get_db)]
Current = Annotated[User, Depends(get_current_user)]


class Link(BaseModel):
    point_id: int
    part_id: int | None = None
    role: Literal["run", "fault", "other"] = "other"


class LinksIn(BaseModel):
    rev: str
    items: list[Link] = Field(max_length=200)


def _equipment(db: Session, user: User, eid: int, lock=False) -> Equipment:
    who = permissions.who(db, user)
    permissions.require(who.has("wincc.link"))
    if lock:
        begin_sqlite_write(db)
    e = db.get(Equipment, eid, with_for_update=lock)
    if e is None:
        raise HTTPException(404, "equipment not found")
    permissions.require(who.dept_ok("equipment.manage", e.department_id), "no permission to manage equipment")
    return e


def _links(db: Session, eid: int) -> dict[int, EquipmentPoint]:
    return {r.point_id: r for r in db.scalars(select(EquipmentPoint).where(EquipmentPoint.equipment_id == eid))}


def _rev(links: dict[int, EquipmentPoint]) -> str:
    rows = sorted((r.point_id, r.part_id, r.role) for r in links.values())
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()[:16]


def _out(db: Session, e: Equipment) -> dict:
    links = _links(db, e.id)
    others: dict[int, list[str]] = {}
    for pid, code in db.execute(select(EquipmentPoint.point_id, Equipment.code).join(
            Equipment, Equipment.id == EquipmentPoint.equipment_id).where(EquipmentPoint.equipment_id != e.id)
            .order_by(Equipment.code)):
        others.setdefault(pid, []).append(code)
    pattern = code_pattern(e.code)
    items = []
    query = (select(WinccPoint, WinccSource)
             .outerjoin(WinccSource, WinccSource.code == WinccPoint.source)
             .order_by(WinccPoint.source, WinccPoint.item_id))
    for p, src in db.execute(query):
        link = links.get(p.id)
        usable = p.active and src is not None and not src.deleted
        if link is None and not usable:
            continue
        texts = [v for v in (p.item_id, p.alias, p.name_zh, p.name_sr, p.name_en) if v]
        items.append(dict(
            id=p.id, source=p.source, source_name=src.name if src else p.source, item_id=p.item_id, alias=p.alias,
            name=dict(zh=p.name_zh, sr=p.name_sr, en=p.name_en), unit=p.unit, kind=p.kind, usable=usable,
            linked=link is not None, part_id=link.part_id if link else None,
            role=link.role if link else guess_role(p.kind, texts),
            suggested=bool(pattern and any(pattern.search(s) for s in texts)),
            others=others.get(p.id, [])))
    items.sort(key=lambda i: (not i["linked"], not i["suggested"]))
    parts = db.scalars(equipment_parts.parts_query().where(EquipmentPart.equipment_id == e.id))
    return dict(rev=_rev(links), items=items,
                parts=[dict(id=p.id, name=equipment_parts.names(p), is_active=p.is_active) for p in parts])


@router.get("/{eid}/wincc-points")
def get_points(eid: int, db: DB, user: Current):
    return _out(db, _equipment(db, user, eid))


def _lock_targets(db, eid, before, after):
    """设备已锁定。只读写差异涉及的点和部件，旧值也要用于审计。"""
    added = after.keys() - before.keys()
    if added and db.get_bind().dialect.name == "postgresql":
        # put_settings 先锁版本行，再以未指定顺序锁全部来源。先共用版本锁，
        # 避免两边以不同顺序持有多个来源锁。只取锁，不递增设置版本。
        wincc._revision(db, "wincc_settings_rev", lock=True)

    # 与 wincc.put_points 同序。它对来源只做普通读，不会反向等来源锁。
    ids = before.keys() | after.keys()
    query = select(WinccPoint).where(WinccPoint.id.in_(ids)).order_by(WinccPoint.id)
    points = {p.id: p for p in db.scalars(query.with_for_update())}
    if added:
        codes = {points[pid].source for pid in added if pid in points}
        sources = (select(WinccSource).where(WinccSource.code.in_(codes))
                   .order_by(WinccSource.code).with_for_update(read=True))
        available = {s.code for s in db.scalars(sources) if not s.deleted}
        for pid in added:
            point = points.get(pid)
            if point is None or not point.active or point.source not in available:
                raise HTTPException(400, "unknown wincc point")

    part_ids = {r.part_id for r in (*before.values(), *after.values()) if r.part_id is not None}
    parts = {}
    if part_ids:
        query = (select(EquipmentPart).where(EquipmentPart.equipment_id == eid, EquipmentPart.id.in_(part_ids))
                 .order_by(EquipmentPart.id).with_for_update())
        parts = {p.id: p for p in db.scalars(query)}
    return points, parts


def _apply_changes(db, user, eid, before, after):
    points, parts = _lock_targets(db, eid, before, after)
    for pid, item in after.items():
        old = before.get(pid)
        if item.role != "other" and (not old or old.role != item.role) and points[pid].kind != "bool":
            raise HTTPException(400, "run and fault signals must be on/off points")
        if item.part_id is not None and (not old or old.part_id != item.part_id):
            part = parts.get(item.part_id)
            if part is None or not part.is_active:
                raise HTTPException(400, "invalid equipment part")

    def brief(row):
        point, part = points[row.point_id], parts.get(row.part_id)
        return dict(point=f"{point.source}:{point.item_id}", role=row.role,
                    part=equipment_parts.name(part, "zh") if part else None)

    audit.log(db, user_id=user.id, action="update", entity="equipment", entity_id=eid,
              field="wincc_points", old=[brief(r) for r in before.values()], new=[brief(r) for r in after.values()])
    for pid, row in before.items():
        if pid not in after:
            db.delete(row)
    for pid, item in after.items():
        if pid in before:
            before[pid].part_id, before[pid].role = item.part_id, item.role
        else:
            db.add(EquipmentPoint(equipment_id=eid, **item.model_dump()))


@router.put("/{eid}/wincc-points")
def put_points(eid: int, body: LinksIn, db: DB, user: Current):
    """整份替换。未改的关联跳过校验，点、来源或部件停用后仍可原样保存。"""
    e = _equipment(db, user, eid, lock=True)
    old = _links(db, eid)
    if body.rev != _rev(old):
        raise HTTPException(409, "equipment points were changed by someone else")
    new = {item.point_id: item for item in body.items}
    if len(new) != len(body.items):
        raise HTTPException(400, "duplicate wincc point")

    unchanged = {pid for pid, item in new.items() if pid in old
                 and (old[pid].part_id, old[pid].role) == (item.part_id, item.role)}
    before = {pid: row for pid, row in old.items() if pid not in unchanged}
    after = {pid: item for pid, item in new.items() if pid not in unchanged}
    if before or after:
        _apply_changes(db, user, eid, before, after)
    db.commit()
    return _out(db, e)

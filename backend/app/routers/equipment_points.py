"""设备关联 WinCC 测点（用户 2026-12-27，设计见 docs/LEARNING_DESIGN.md）。

- 设备和测点多对多：一个泵池液位可能对应两台泵
- 程序只按设备编号给建议，人勾选保存后才算关联
- 要同时有 wincc.link 和这台设备的 equipment.manage；只读点表，不碰接收服务和历史数据
"""

import hashlib
import json
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import audit, equipment_parts, permissions
from ..db import begin_sqlite_write, get_db
from ..models import Equipment, EquipmentPart, EquipmentPoint, User, WinccPoint, WinccSource
from ..security import get_current_user

router = APIRouter(prefix="/api/equipment", tags=["equipment"])
DB = Annotated[Session, Depends(get_db)]
Current = Annotated[User, Depends(get_current_user)]
# 开关量的用途按名称猜，只是预选，人可以改
FAULT = re.compile(r"故障|跳闸|kvar|fault|trip|alarm", re.I)
RUN = re.compile(r"运行|\brun|\brad\b|radi\b|u radu", re.I)


class Link(BaseModel):
    point_id: int
    part_id: int | None = None
    role: Literal["run", "fault", "other"] = "other"


class LinksIn(BaseModel):
    rev: str
    items: list[Link] = Field(max_length=200)


def code_pattern(code: str) -> re.Pattern | None:
    """设备编号在位号里的写法：分隔符、大小写、前导零可以不同；P-1 不能配上 P-10、P-1A、SP-1。"""
    tokens = re.findall(r"[^\W\d_]+|\d+", code.lower())
    if len("".join(tokens)) < 2:
        return None
    body = r"[\W_]*".join("0*" + (t.lstrip("0") or "0") if t.isdigit() else re.escape(t) for t in tokens)
    # 数字后面只跟一个字母的（P-1A）是另一台。只看拉丁字母：「P-1泵」中间没有空格也要认
    end = r"(?!\d|[a-z](?![a-z]))" if tokens[-1].isdigit() else r"(?![0-9a-z])"
    return re.compile(r"(?<![0-9a-z])" + body + end)


def _texts(p: WinccPoint) -> list[str]:
    return [p.item_id, p.alias, p.name_zh, p.name_sr, p.name_en]


def _guess_role(p: WinccPoint) -> str:
    if p.kind != "bool":
        return "other"
    text = " ".join(_texts(p)).replace("_", " ")
    return "fault" if FAULT.search(text) else "run" if RUN.search(text) else "other"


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
    sources = {s.code: s for s in db.scalars(select(WinccSource))}
    others: dict[int, list[str]] = {}
    for pid, code in db.execute(select(EquipmentPoint.point_id, Equipment.code).join(
            Equipment, Equipment.id == EquipmentPoint.equipment_id).where(EquipmentPoint.equipment_id != e.id)
            .order_by(Equipment.code)):
        others.setdefault(pid, []).append(code)
    pattern = code_pattern(e.code)
    items = []
    for p in db.scalars(select(WinccPoint).order_by(WinccPoint.source, WinccPoint.item_id)):
        link, src = links.get(p.id), sources.get(p.source)
        usable = p.active and src is not None and not src.deleted
        if link is None and not usable:
            continue
        items.append(dict(
            id=p.id, source=p.source, source_name=src.name if src else p.source, item_id=p.item_id, alias=p.alias,
            name=dict(zh=p.name_zh, sr=p.name_sr, en=p.name_en), unit=p.unit, kind=p.kind, usable=usable,
            linked=link is not None, part_id=link.part_id if link else None,
            role=link.role if link else _guess_role(p),
            suggested=bool(pattern and any(pattern.search((s or "").lower()) for s in _texts(p))),
            others=others.get(p.id, [])))
    items.sort(key=lambda i: (not i["linked"], not i["suggested"]))
    parts = db.scalars(equipment_parts.parts_query().where(EquipmentPart.equipment_id == e.id))
    return dict(rev=_rev(links), items=items,
                parts=[dict(id=p.id, name=equipment_parts.names(p), is_active=p.is_active) for p in parts])


@router.get("/{eid}/wincc-points")
def get_points(eid: int, db: DB, user: Current):
    return _out(db, _equipment(db, user, eid))


@router.put("/{eid}/wincc-points")
def put_points(eid: int, body: LinksIn, db: DB, user: Current):
    """整份替换。已有的关联原样保留时不再检查：点停用、来源删除、部件停用后，旧关联仍要能存。"""
    e = _equipment(db, user, eid, lock=True)
    old = _links(db, eid)
    if body.rev != _rev(old):
        raise HTTPException(409, "equipment points were changed by someone else")
    new = {i.point_id: i for i in body.items}
    if len(new) != len(body.items):
        raise HTTPException(400, "duplicate wincc point")
    ids = new.keys() | old.keys()
    points = {p.id: p for p in db.scalars(select(WinccPoint).where(WinccPoint.id.in_(ids)))}
    retired = set(db.scalars(select(WinccSource.code).where(WinccSource.deleted)))
    # 锁住部件，免得刚选上就被删掉
    parts = {p.id: p for p in db.scalars(select(EquipmentPart).where(EquipmentPart.equipment_id == eid)
                                         .order_by(EquipmentPart.id).with_for_update())}

    def brief(row):
        p, part = points[row.point_id], parts.get(row.part_id)
        return dict(point=f"{p.source}:{p.item_id}", role=row.role, part=equipment_parts.name(part, "zh") if part else None)

    removed, added = [], []
    for pid, item in new.items():
        row, p = old.get(pid), points.get(pid)
        if row and (row.part_id, row.role) == (item.part_id, item.role):
            continue
        if row is None and (p is None or not p.active or p.source in retired):
            raise HTTPException(400, "unknown wincc point")
        if item.role != "other" and p.kind != "bool" and (row is None or row.role != item.role):
            raise HTTPException(400, "run and fault signals must be on/off points")
        if item.part_id is not None and (row is None or row.part_id != item.part_id):
            part = parts.get(item.part_id)
            if part is None or not part.is_active:
                raise HTTPException(400, "invalid equipment part")
        if row:
            removed.append(brief(row))
            row.part_id, row.role = item.part_id, item.role
        else:
            row = EquipmentPoint(equipment_id=eid, point_id=pid, part_id=item.part_id, role=item.role)
            db.add(row)
        added.append(brief(row))
    for pid, row in old.items():
        if pid not in new:
            removed.append(brief(row))
            db.delete(row)
    if removed or added:
        audit.log(db, user_id=user.id, action="update", entity="equipment", entity_id=eid,
                  field="wincc_points", old=removed, new=added)
    db.commit()
    return _out(db, e)

"""设备台账：设备编号、名称、区域、型号、备注；任务可以关联设备。

- 看：所有登录的人（任务表单里选设备也要用）
- 新增 / 修改 / 停用 / 删除 / 导入：有 equipment.manage 权限的人（默认管理员、班长、副班长）
- 名称 / 区域 / 备注三语：只填一种也行，后台用 DeepSeek 补齐空着的语言；改了原文（录入语言）会重新翻译，
  只改某个译文 = 人工校对，保留
"""

import io
import re
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse
from pathlib import Path
from openpyxl import Workbook, load_workbook
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .. import audit, change_undo, equipment_parts, part_match, permissions, translation_service, usage
from ..db import begin_sqlite_write, get_db
from ..models import Equipment, EquipmentPart, EquipmentPoint, Task, User, utcnow
from ..schemas import Lang, Trilingual, UTCDateTime
from ..config import get_settings
from ..images import InvalidImage, process_spare_photo
from ..security import get_current_user, part_photo_url, spare_photo_url, verify_part_photo_token
from ..departments import get_dept

router = APIRouter(prefix="/api/equipment", tags=["equipment"])
LANGS = ("zh", "sr", "en")
FIELDS = translation_service.EQUIPMENT_FIELDS
MAX = translation_service.EQUIPMENT_MAX
OPEN = ("not_started", "in_progress")


class EquipmentIn(BaseModel):
    code: str | None = Field(default=None, max_length=60)
    name: Trilingual | None = None
    area: Trilingual | None = None
    note: Trilingual | None = None
    model: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None
    lang: Lang = "zh"  # 录入时的界面语言


class EquipmentOut(BaseModel):
    id: int
    code: str
    name: Trilingual
    area: Trilingual
    note: Trilingual
    model: str
    source_lang: str
    translation_status: str
    is_active: bool
    tasks_total: int = 0
    tasks_open: int = 0
    last_task_date: str | None = None
    updated_at: UTCDateTime
    can_manage: bool = False
    can_retire: bool = False
    department_id: int | None = None  # 空 = 全厂共用


def _tri(e: Equipment, f: str) -> Trilingual:
    return Trilingual(**{l: getattr(e, f"{f}_{l}") for l in LANGS})


def _out(e: Equipment, stats: dict, who: permissions.Who) -> EquipmentOut:
    retire = who.dept_ok("equipment.retire", e.department_id)
    can = who.dept_ok("equipment.manage", e.department_id)
    total, open_, last = stats.get(e.id, (0, 0, None))
    return EquipmentOut(id=e.id, code=e.code, name=_tri(e, "name"), area=_tri(e, "area"), note=_tri(e, "note"),
                        model=e.model or "", source_lang=e.source_lang, translation_status=e.translation_status,
                        is_active=e.is_active, tasks_total=total, tasks_open=open_,
                        last_task_date=str(last) if last else None, updated_at=e.updated_at, can_manage=can, can_retire=retire,
                        department_id=e.department_id)


def _stats(db: Session, ids: list[int] | None = None) -> dict:
    """设备 id → (任务数, 未完成数, 最近任务的班次日期)；已移交的不算（链上只算最新一条）。"""
    from .. import task_equipment

    links = task_equipment.links()
    q = (select(links.c.equipment_id, Task.status, func.count(), func.max(Task.shift_date))
         .join(Task, Task.id == links.c.task_id).where(Task.status != "handed_over")
         .group_by(links.c.equipment_id, Task.status))
    if ids is not None:
        q = q.where(links.c.equipment_id.in_(ids))
    out: dict[int, list] = {}
    for eid, st, n, last in db.execute(q).all():
        cur = out.setdefault(eid, [0, 0, None])
        cur[0] += n
        if st in OPEN:
            cur[1] += n
        if last and (cur[2] is None or last > cur[2]):
            cur[2] = last
    return {k: tuple(v) for k, v in out.items()}


def _can(db: Session, user: User, dept_id: int | None) -> bool:
    """能不能管这个车间的设备（全厂共用的设备 = 只有全厂范围的人能管）。"""
    return permissions.who(db, user).dept_ok("equipment.manage", dept_id)


def _require(db: Session, user: User, dept_id: int | None) -> None:
    permissions.require(_can(db, user, dept_id), "no permission to manage equipment")


def _in_dept(query, dept: int | None, all_departments: bool = False):
    """当前车间的设备 + 全厂共用的。"""
    if all_departments:
        return query
    return query.where(or_(Equipment.department_id == dept, Equipment.department_id.is_(None)))


def _clean_code(code: str | None) -> str:
    code = (code or "").strip()
    if not code:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "equipment code required")
    return code


def _apply(e: Equipment, body: EquipmentIn, creating: bool) -> tuple[dict, bool]:
    """算出要改的列。返回 (changes, 需要翻译)。
    改了原文（录入语言那一列）→ 其他语言清空重新翻译（除非同时也改了它们）；只改译文 = 人工校对，保留。"""
    changes: dict = {}
    need = False
    for f in FIELDS:
        tri: Trilingual | None = getattr(body, f)
        if tri is None:
            continue
        new = {l: (translation_service.fit(getattr(tri, l) or "", MAX[f]) or None) for l in LANGS}
        old = {l: (None if creating else getattr(e, f"{f}_{l}")) for l in LANGS}
        changed = [l for l in LANGS if new[l] != old[l]]
        if not changed:
            continue
        src = e.source_lang if not creating else None
        if not creating and src in changed and len(changed) == 1 and new[src]:
            for l in LANGS:  # 原文改了 → 旧译文作废
                if l != src:
                    new[l] = None
        for l in LANGS:
            if new[l] != old[l]:
                changes[f"{f}_{l}"] = new[l]
        if any(new.values()) and not all(new.values()):
            need = True
    return changes, need


@router.get("", response_model=list[EquipmentOut])
def list_equipment(q: str | None = Query(default=None, max_length=100), include_inactive: bool = False,
                   all_departments: bool = False, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    """当前车间的设备和全厂共用的设备（all_departments = 全部车间，例如看跨车间任务关联的设备）。"""
    query = _in_dept(select(Equipment), dept, all_departments)
    if not include_inactive:
        query = query.where(Equipment.is_active.is_(True))
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(or_(Equipment.code.ilike(like), Equipment.model.ilike(like),
                                *[getattr(Equipment, f"{f}_{l}").ilike(like) for f in ("name", "area") for l in LANGS]))
    rows = db.scalars(query.order_by(Equipment.code)).all()
    stats = _stats(db)
    who = permissions.who(db, user)
    return [_out(e, stats, who) for e in rows]


@router.get("/{eid}", response_model=EquipmentOut)
def get_equipment(eid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    e = db.get(Equipment, eid)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return _out(e, _stats(db, [eid]), permissions.who(db, user))


@router.post("", response_model=EquipmentOut, status_code=201)
def create_equipment(body: EquipmentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                     dept: int | None = Depends(get_dept)):
    """新设备属于当前车间。"""
    _require(db, user, dept)
    code = _clean_code(body.code)
    if db.scalar(select(Equipment.id).where(Equipment.code == code)):
        raise HTTPException(status.HTTP_409_CONFLICT, "equipment code already exists")
    if body.name is None or not any((getattr(body.name, l) or "").strip() for l in LANGS):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "equipment name required")
    e = _create(db, user, code, body, dept)
    db.commit()
    translation_service.enqueue_equipment(e.id)
    db.refresh(e)
    return _out(e, {}, permissions.who(db, user))


def _create(db: Session, user: User, code: str, body: EquipmentIn, dept: int | None) -> Equipment:
    now = utcnow()
    name = body.name or Trilingual()
    src = body.lang if (getattr(name, body.lang) or "").strip() else next(
        (l for l in LANGS if (getattr(name, l) or "").strip()), body.lang)
    e = Equipment(code=code, model=(body.model or "").strip(), source_lang=src, translation_status="pending",
                  is_active=True if body.is_active is None else body.is_active, department_id=dept,
                  created_by=user.id, updated_by=user.id, created_at=now, updated_at=now)
    changes, need = _apply(e, body, creating=True)
    for k, v in changes.items():
        setattr(e, k, v)
    e.translation_status = "pending" if need else "done"
    db.add(e)
    db.flush()
    audit.log(db, user_id=user.id, action="create", entity="equipment", entity_id=e.id,
              new={"code": code, "model": e.model, **changes})
    return e


@router.patch("/{eid}", response_model=EquipmentOut)
def update_equipment(eid: int, body: EquipmentIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    e = db.get(Equipment, eid)
    if e is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    who = permissions.who(db, user)
    manage = who.dept_ok("equipment.manage", e.department_id)
    retire = who.dept_ok("equipment.retire", e.department_id)
    permissions.require(manage or retire)
    changes = _update(db, e, body)
    for field, value in changes.items():
        if getattr(e, field) != value:
            permissions.require(retire if field == "is_active" else manage)
    if audit.log_changes(db, e, changes, user_id=user.id, entity="equipment", entity_id=e.id):
        e.updated_by, e.updated_at = user.id, utcnow()
    if translation_service.equipment_missing(e):
        e.translation_status = "pending"
    if e.name_zh is None and e.name_sr is None and e.name_en is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "equipment name required")
    db.commit()
    if e.translation_status == "pending":
        translation_service.enqueue_equipment(e.id)
    db.refresh(e)
    return _out(e, _stats(db, [e.id]), who)


def _update(db: Session, e: Equipment, body: EquipmentIn) -> dict:
    changes, _need = _apply(e, body, creating=False)
    if body.code is not None:
        code = _clean_code(body.code)
        if code != e.code:
            if db.scalar(select(Equipment.id).where(Equipment.code == code, Equipment.id != e.id)):
                raise HTTPException(status.HTTP_409_CONFLICT, "equipment code already exists")
            changes["code"] = code
    if body.model is not None:
        changes["model"] = body.model.strip()
    if body.is_active is not None:
        changes["is_active"] = body.is_active
    return changes


@router.delete("/{eid}", status_code=204)
def delete_equipment(eid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """只能删没关联过任务的设备；关联过的请停用。"""
    begin_sqlite_write(db)
    e = _part_owner(db, eid, user, "equipment.retire")
    from .. import task_equipment

    if db.scalar(select(Task.id).where(task_equipment.matches([eid])).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "equipment has tasks; deactivate it instead")
    if db.scalar(select(EquipmentPoint.point_id).where(EquipmentPoint.equipment_id == eid).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "equipment is linked to wincc points; unlink them first")
    if usage.equipment_refs(db, eid):
        raise HTTPException(status.HTTP_409_CONFLICT, "equipment has related records; deactivate it instead")
    audit.log(db, user_id=user.id, action="delete", entity="equipment", entity_id=e.id,
              old={"code": e.code, "name": e.name_zh or e.name_sr or e.name_en})
    for part in _parts(db, eid):
        _audit_part_deletion(db, user, part)
        db.delete(part)
    db.flush()
    db.delete(e)
    db.commit()


class PartExpected(BaseModel):
    """编辑窗口打开时的原值，只带要改的栏目。"""
    name: Trilingual | None = None
    model: str | None = None
    manufacturer: str | None = None
    quantity: int | None = None
    no_spare: bool | None = None


class PartIn(BaseModel):
    expected: PartExpected | None = None
    quantity: int = Field(default=1, ge=1, le=2147483647, strict=True)
    name: Trilingual | None = None
    model: str | None = Field(default=None, max_length=200)  # 型号规格；送 "" 清空
    manufacturer: str | None = Field(default=None, max_length=200)  # 厂家；送 "" 清空
    no_spare: bool | None = None  # 不需要备件
    sort_order: int | None = None
    is_active: bool | None = None


class PartOut(BaseModel):
    quantity: int
    id: int
    name: Trilingual
    sort_order: int
    is_active: bool
    used: bool
    model: str | None = None
    manufacturer: str | None = None
    no_spare: bool = False
    photo_url: str | None = None
    photo_from_spare: bool = False  # 部件自己没传图片，用的是型号 + 厂家一样的备件的图片
    spares: list[dict] = []  # 对应的备件（型号 + 厂家一样；只给能看备件的人）


class PartsCopy(BaseModel):
    equipment_id: int


def _parts(db, eid):
    return list(db.scalars(equipment_parts.parts_query().where(EquipmentPart.equipment_id == eid)))


def _part_owner(db, eid, user=None, perm="equipment.manage"):
    equipment = db.get(Equipment, eid, with_for_update=True) if user else db.get(Equipment, eid)
    if equipment is None:
        raise HTTPException(404, "equipment not found")
    if user:
        permissions.require(permissions.who(db, user).dept_ok(perm, equipment.department_id), "no permission to manage equipment")
    return equipment


def _part_names(name):
    name = name or Trilingual()
    values = {l: translation_service.equipment_name(getattr(name, l) or "", l) or None for l in LANGS}
    if not any(values.values()):
        raise HTTPException(400, "part name required")
    return values


def _add_part(db, user, eid, names, order, model=None, photo_path=None, manufacturer=None, no_spare=False, quantity=1):
    columns = {f"name_{l}": value for l, value in names.items()} | {
        "quantity": quantity, "model": model or None, "manufacturer": manufacturer or None, "no_spare": bool(no_spare), "photo_path": photo_path}
    part = EquipmentPart(equipment_id=eid, sort_order=order, **columns)
    db.add(part)
    db.flush()
    audit.log(db, user_id=user.id, action="create", entity="equipment_part", entity_id=part.id,
              new={"equipment_id": eid, "sort_order": order, **columns})
    return part.id


def _spare_brief(spare):
    available = sum((b.quantity - b.reserved_qty for b in spare.balances), 0)
    return {"id": spare.id, "code": spare.code, "department_id": spare.department_id,
            "name": {"zh": spare.name_zh, "sr": spare.name_sr, "en": spare.name_en}, "source_lang": spare.source_lang,
            "model": spare.model, "manufacturer": spare.manufacturer, "unit": spare.unit, "available_qty": available}


def _parts_out(db, eid, user=None):
    from .. import task_equipment

    used = task_equipment.used_parts(db, eid) | set(db.scalars(
        select(EquipmentPoint.part_id).where(EquipmentPoint.equipment_id == eid)))
    parts = _parts(db, eid)
    matches = part_match.spares_by_part(db, parts, db.get(Equipment, eid))
    who = permissions.who(db, user) if user else None
    out = []
    for p in parts:
        spares = matches.get(p.id, [])
        photo, from_spare = (part_photo_url(eid, p.id, p.photo_path) if p.photo_path else None), False
        if photo is None:
            # 型号 + 厂家一样的备件已经有图片：直接用，不用再传一次（用户 2026-12-15）
            spare = next((s for s in spares if s.photo_path), None)
            if spare is not None:
                photo, from_spare = spare_photo_url(spare.id, spare.photo_path), True
        visible = [_spare_brief(s) for s in spares if who and who.dept_ok("spare.view", s.department_id)]
        out.append(PartOut(id=p.id, quantity=p.quantity, name=equipment_parts.brief(p), sort_order=p.sort_order,
                           is_active=p.is_active, used=p.id in used, model=p.model, manufacturer=p.manufacturer,
                           no_spare=bool(p.no_spare), photo_url=photo, photo_from_spare=from_spare, spares=visible))
    return out


@router.get("/{eid}/parts", response_model=list[PartOut])
def list_parts(eid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _part_owner(db, eid)
    return _parts_out(db, eid, user)


@router.post("/{eid}/parts", response_model=list[PartOut], status_code=201)
def add_part(eid: int, body: PartIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _part_owner(db, eid, user)
    order = max((p.sort_order for p in _parts(db, eid)), default=-1) + 1
    pid = _add_part(db, user, eid, _part_names(body.name), order, (body.model or "").strip() or None,
                    manufacturer=(body.manufacturer or "").strip() or None, no_spare=bool(body.no_spare), quantity=body.quantity)
    db.commit()
    translation_service.enqueue_part(pid)
    return _parts_out(db, eid, user)


@router.post("/{eid}/parts/copy", response_model=list[PartOut])
def copy_parts(eid: int, body: PartsCopy, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _part_owner(db, eid, user)
    _part_owner(db, body.equipment_id)
    if eid == body.equipment_id:
        raise HTTPException(400, "choose another equipment")
    existing = _parts(db, eid)
    known = {(l, v.casefold()) for p in existing for l, v in equipment_parts.names(p).items() if v}
    order = max((p.sort_order for p in existing), default=-1) + 1
    added = []
    for p in _parts(db, body.equipment_id):
        names = equipment_parts.names(p)
        keys = {(l, v.casefold()) for l, v in names.items() if v}
        if p.is_active and not (known & keys):
            added.append(_add_part(db, user, eid, names, order, p.model, p.photo_path,
                                   manufacturer=p.manufacturer, no_spare=p.no_spare, quantity=p.quantity))
            known.update(keys)
            order += 1
    db.commit()
    for pid in added:
        translation_service.enqueue_part(pid)
    return _parts_out(db, eid, user)


@router.put("/{eid}/parts/order", response_model=list[PartOut])
def reorder_parts(eid: int, ids: list[int], db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _part_owner(db, eid, user)
    parts = {part.id: part for part in _parts(db, eid)}
    if len(ids) != len(parts) or set(ids) != parts.keys():
        raise HTTPException(409, "parts list changed")
    for order, pid in enumerate(ids):
        audit.log_changes(db, parts[pid], {"sort_order": order}, user_id=user.id,
                          entity="equipment_part", entity_id=pid)
    db.commit()
    return _parts_out(db, eid, user)


def _part_for_write(db, user, eid, pid):
    _part_owner(db, eid, user)
    part = db.get(EquipmentPart, pid, with_for_update=True)
    if part is None or part.equipment_id != eid:
        raise HTTPException(404, "equipment part not found")
    from .. import task_equipment

    used = "tasks" if task_equipment.part_used(db, pid) else None
    if used is None and db.scalar(select(EquipmentPoint.point_id).where(EquipmentPoint.part_id == pid).limit(1)):
        used = "points"
    return part, used


@router.patch("/{eid}/parts/{pid}", response_model=list[PartOut])
def update_part(eid: int, pid: int, body: PartIn, response: Response, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    part, used = _part_for_write(db, user, eid, pid)
    change_undo.lock(db, part)
    before = change_undo.part_snapshot(part)
    if body.expected:
        change_undo.check_expected(db, change_undo.PART, part, body.expected.model_dump(exclude_unset=True), before)
    changes = {}
    if body.name is not None:
        changes.update({f"name_{l}": v for l, v in _part_names(body.name).items()})
    if "model" in body.model_fields_set:
        changes["model"] = (body.model or "").strip() or None
    if "manufacturer" in body.model_fields_set:
        changes["manufacturer"] = (body.manufacturer or "").strip() or None
    if "quantity" in body.model_fields_set:
        changes["quantity"] = body.quantity
    if body.no_spare is not None:
        changes["no_spare"] = body.no_spare
    if body.sort_order is not None:
        changes["sort_order"] = body.sort_order
    if body.is_active is not None:
        if not body.is_active and not used and part.is_active:
            raise HTTPException(409, "unused part can be deleted")
        changes["is_active"] = body.is_active
    names, change = {l: changes.get(f"name_{l}") for l in LANGS}, uuid4().hex
    extra = {"change": change}
    if body.name is not None and not change_undo.same("name", before["name"], names):
        extra["names"] = {"old": before["name"], "new": names}
    changed = audit.log_changes(db, part, changes, user_id=user.id, entity="equipment_part", entity_id=pid, extra=extra)
    db.commit()
    if changed:
        response.headers[change_undo.HEADER] = change
    if body.name is not None:
        translation_service.enqueue_part(pid)
        db.expire(part)
    return _parts_out(db, eid, user)


@router.post("/{eid}/parts/{pid}/photo", response_model=list[PartOut])
def upload_part_photo(eid: int, pid: int, file: UploadFile = File(...), db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    """部件图片：一张，换图就替换（和备件照片一样压到长边 1600、不裁剪）。"""
    part, _ = _part_for_write(db, user, eid, pid)
    data = file.file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "file too large")
    try:
        path = process_spare_photo(data, Path(get_settings().upload_dir), "parts")
    except InvalidImage:
        raise HTTPException(400, "not a supported image") from None
    audit.log_changes(db, part, {"photo_path": path}, user_id=user.id, entity="equipment_part", entity_id=pid)
    db.commit()
    return _parts_out(db, eid, user)


@router.delete("/{eid}/parts/{pid}/photo", response_model=list[PartOut])
def delete_part_photo(eid: int, pid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    part, _ = _part_for_write(db, user, eid, pid)
    audit.log_changes(db, part, {"photo_path": None}, user_id=user.id, entity="equipment_part", entity_id=pid)
    db.commit()
    return _parts_out(db, eid, user)


@router.get("/{eid}/parts/{pid}/photo", include_in_schema=False)
def part_photo(eid: int, pid: int, t: str, db: Session = Depends(get_db)):
    part = db.get(EquipmentPart, pid)
    if part is None or part.equipment_id != eid or not part.photo_path or not verify_part_photo_token(t, pid):
        raise HTTPException(404)
    path = Path(get_settings().upload_dir) / part.photo_path
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=43200"})


@router.delete("/{eid}/parts/{pid}", status_code=204)
def delete_part(eid: int, pid: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    begin_sqlite_write(db)
    part, used = _part_for_write(db, user, eid, pid)
    if used == "points":
        raise HTTPException(409, "part is linked to wincc points; deactivate it instead")
    if used:
        raise HTTPException(409, "part has tasks; deactivate it instead")
    _audit_part_deletion(db, user, part)
    db.delete(part)
    db.commit()


def _audit_part_deletion(db, user, part):
    audit.log(db, user_id=user.id, action="delete", entity="equipment_part", entity_id=part.id,
              old={"equipment_id": part.equipment_id, "name": equipment_parts.names(part)})


# ---------------- Excel 导入 / 导出 ----------------
HEAD = {  # 列 → 三语表头
    "code": ("设备编号", "Šifra opreme", "Equipment code"),
    "name": ("名称", "Naziv", "Name"),
    "area": ("区域", "Lokacija", "Area"),
    "model": ("型号规格", "Model / tip", "Model"),
    "note": ("备注", "Napomena", "Note"),
    "active": ("在用", "Aktivna", "Active"),
    "parts": equipment_parts.PART_LABEL,
}
ALIASES = {"编号": "code", "设备号": "code", "šifra": "code", "code": "code", "型号": "model", "规格": "model",
           "model": "model", "tip": "model", "位置": "area", "area": "area", "oblast": "area", "名字": "name",
           "设备名称": "name", "name": "name", "napomena": "note", "note": "note", "启用": "active", "active": "active"}
YES = {"1", "是", "在用", "y", "yes", "da", "true", "√", "✓"}
NO = {"0", "否", "停用", "n", "no", "ne", "false", "×"}


def _header_key(h: str) -> tuple[str, str | None] | None:
    """表头 → (列, 语言)。「名称 zh」「Naziv sr」= 指定语言；不带语言 = 导入时选的语言。"""
    h = (h or "").strip()
    if not h:
        return None
    lang = None
    parts = h.rsplit(None, 1)
    if len(parts) == 2 and parts[1].lower() in LANGS:
        h, lang = parts[0], parts[1].lower()
    for key, names in HEAD.items():
        if h.lower() in (n.lower() for n in names):
            return key, lang
    key = ALIASES.get(h.lower())
    return (key, lang) if key else None


@router.get("/export/xlsx")
def export_equipment(lang: Lang = "zh", db: Session = Depends(get_db), user: User = Depends(get_current_user),
                     dept: int | None = Depends(get_dept)):
    """导出当前车间的设备和全厂共用的设备。"""
    permissions.require(permissions.who(db, user).dept_ok("equipment.export", dept))
    i = LANGS.index(lang)
    wb = Workbook()
    ws = wb.active
    ws.title = {"zh": "设备台账", "sr": "Oprema", "en": "Equipment"}[lang]
    cols = [("code", None)] + [(f, l) for f in ("name", "area") for l in LANGS] + [("model", None)] + \
        [("note", l) for l in LANGS] + [("active", None), ("parts", None)]
    ws.append([HEAD[k][i] + (f" {l}" if l else "") for k, l in cols])
    equipment = db.scalars(_in_dept(select(Equipment), dept).order_by(Equipment.code)).all()
    by_equipment = {}
    for part in db.scalars(equipment_parts.parts_query().where(
            EquipmentPart.equipment_id.in_([e.id for e in equipment]), EquipmentPart.is_active.is_(True))):
        by_equipment.setdefault(part.equipment_id, []).append(equipment_parts.name(part, lang))
    for e in equipment:
        row = []
        for k, l in cols:
            if k == "parts":
                row.append(", ".join(by_equipment.get(e.id, [])))
            elif k == "code":
                row.append(e.code)
            elif k == "model":
                row.append(e.model or "")
            elif k == "active":
                row.append(("是", "da", "yes")[i] if e.is_active else ("否", "ne", "no")[i])
            else:
                row.append(getattr(e, f"{k}_{l}") or "")
        ws.append(row)
    for col, w in zip("ABCDEFGHIJKLM", (14, 22, 22, 22, 16, 16, 16, 18, 24, 24, 24, 8, 35)):
        ws.column_dimensions[col].width = w
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    audit.log(db, user_id=user.id, action="export", entity="equipment", entity_id="all")
    db.commit()
    fname = f"equipment-{datetime.now():%Y%m%d}.xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{fname}"'})


class ImportRowError(BaseModel):
    row: int
    error: str


class ImportResult(BaseModel):
    created: int
    updated: int
    unchanged: int
    errors: list[ImportRowError]
    applied: bool


@router.post("/import/xlsx", response_model=ImportResult)
async def import_equipment(file: UploadFile = File(...), lang: Lang = Form("zh"), dry_run: bool = Form(True),
                           db: Session = Depends(get_db), user: User = Depends(get_current_user),
                           dept: int | None = Depends(get_dept)):
    """按设备编号合并：编号已有 → 更新填了的格子；没有 → 新增到当前车间。有一行错就全不导入。dry_run = 只检查。
    编号是别的车间（或全厂共用）、自己管不了的设备 → 这一行报错。"""
    _require(db, user, dept)
    who = permissions.who(db, user)
    permissions.require(who.dept_ok("equipment.import", dept))
    data = await file.read()
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty file")
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file too large")
    try:
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
    except Exception as err:  # noqa: BLE001
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "not an .xlsx file") from err
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "empty file")
    cols = [_header_key(str(h) if h is not None else "") for h in rows[0]]
    if not any(c and c[0] == "code" for c in cols):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "missing column: equipment code")
    existing = {e.code: e for e in db.scalars(select(Equipment)).all()}
    errors: list[ImportRowError] = []
    plan: list[tuple[str, Equipment | None, EquipmentIn, list[tuple[str, str]]]] = []
    seen: set[str] = set()
    for n, row in enumerate(rows[1:], start=2):
        vals: dict = {"name": {}, "area": {}, "note": {}}
        code = model = active = None
        parts = []
        for c, v in zip(cols, row):
            if c is None or v is None or str(v).strip() == "":
                continue
            v = str(v).strip()
            key, l = c
            if key == "code":
                code = v
            elif key == "model":
                model = v
            elif key == "parts":
                for item in re.split(r"[,，、]", v):
                    language = l or lang
                    clean = translation_service.equipment_name(item, language)
                    if clean:
                        parts.append((language, clean))
            elif key == "active":
                if v.lower() in YES:
                    active = True
                elif v.lower() in NO:
                    active = False
                else:
                    errors.append(ImportRowError(row=n, error=f"bad active value: {v}"))
            else:
                vals[key][l or lang] = v
        if code is None and not any(vals[f] for f in vals) and model is None and not parts:
            continue  # 空行
        if not code:
            errors.append(ImportRowError(row=n, error="equipment code required"))
            continue
        if len(code) > 60:
            errors.append(ImportRowError(row=n, error="equipment code too long"))
            continue
        if code in seen:
            errors.append(ImportRowError(row=n, error=f"duplicate code in file: {code}"))
            continue
        seen.add(code)
        e = existing.get(code)
        if e is not None and not who.dept_ok("equipment.manage", e.department_id):
            errors.append(ImportRowError(row=n, error=f"{code} belongs to another department"))
            continue
        if e is not None and (not who.dept_ok("equipment.import", e.department_id) or
                (active is not None and active != e.is_active and not who.dept_ok("equipment.retire", e.department_id))):
            errors.append(ImportRowError(row=n, error="no permission to manage equipment"))
            continue
        if e is None and not vals["name"]:
            errors.append(ImportRowError(row=n, error="equipment name required"))
            continue
        body = EquipmentIn(code=code, model=model, is_active=active, lang=lang)
        for f in FIELDS:
            if vals[f]:  # 只更新填了的语言，没填的保持原样
                cur = {l: (getattr(e, f"{f}_{l}") if e else None) for l in LANGS}
                setattr(body, f, Trilingual(**(cur | vals[f])))
        plan.append((code, e, body, parts))
    created = updated = unchanged = 0
    if errors:
        return ImportResult(created=0, updated=0, unchanged=0, errors=errors, applied=False)
    touched: list[Equipment] = []
    part_ids = []
    for code, e, body, parts in plan:
        if e is None:
            created += 1
            if not dry_run:
                e = _create(db, user, code, body, dept)
                touched.append(e)
                for order, (l, name) in enumerate(_missing_parts([], parts)):
                    part_ids.append(_add_part(db, user, e.id, {l: name}, order))
            continue
        changes = _update(db, e, body)
        changes = {k: v for k, v in changes.items() if getattr(e, k) != v}
        existing_parts = []
        if parts:
            if not dry_run:
                _part_owner(db, e.id, user)
            existing_parts = _parts(db, e.id)
        missing = _missing_parts(existing_parts, parts)
        if not changes and not missing:
            unchanged += 1
            continue
        updated += 1
        if not dry_run:
            order = max((p.sort_order for p in existing_parts), default=-1) + 1
            for offset, (l, name) in enumerate(missing):
                part_ids.append(_add_part(db, user, e.id, {l: name}, order + offset))
            audit.log_changes(db, e, changes, user_id=user.id, entity="equipment", entity_id=e.id)
            e.updated_by, e.updated_at = user.id, utcnow()
            if translation_service.equipment_missing(e):
                e.translation_status = "pending"
            touched.append(e)
    if dry_run:
        db.rollback()
        return ImportResult(created=created, updated=updated, unchanged=unchanged, errors=[], applied=False)
    audit.log(db, user_id=user.id, action="import", entity="equipment", entity_id="xlsx",
              new={"created": created, "updated": updated, "file": file.filename})
    db.commit()
    for pid in part_ids:
        translation_service.enqueue_part(pid)
    for e in touched:
        if e.translation_status == "pending":
            translation_service.enqueue_equipment(e.id)
    return ImportResult(created=created, updated=updated, unchanged=unchanged, errors=[], applied=True)


def _missing_parts(existing, requested):
    known = {(l, equipment_parts.name(p, l).casefold()) for p in existing for l in LANGS}
    missing = []
    for lang, name in requested:
        key = (lang, name.casefold())
        if key not in known:
            missing.append((lang, name))
            known.add(key)
    return missing

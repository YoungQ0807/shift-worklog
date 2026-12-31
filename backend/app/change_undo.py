"""改备件、改设备部件的防手误保护（用户 2026-12-28）：

- 防止互相覆盖：编辑窗口带上打开时的原值（expected），这些栏目期间被别人改过就返回 409，不写库；不带 expected 的调用方行为不变。
- 撤销本次修改：按操作记录恢复这一次改动的栏目。只有本人能撤；现在的值必须还是那次保存的值。
- 系统自动补的译名不算别人改过；撤销时连同按错误内容翻出来的译名一起恢复。

操作记录的 extra 里：change = 这次保存的编号，names = 部件三语名称改前 / 改后，undo_of = 撤销的是哪一次。
"""
from decimal import Decimal
import json

from fastapi import HTTPException
from sqlalchemy import select, update

from . import audit, equipment_parts, part_match, spare_issue_service, spare_service
from .models import AuditLog, Equipment, EquipmentPart, SparePart, utcnow

LANGS = ("zh", "sr", "en")
TRI = ("name", "note")
SPARE, PART = "spare_part", "equipment_part"
HEADER = "X-Change-Id"


def conflict():
    return HTTPException(409, "record changed by others")


# ---------- 比较 ----------

def same(field, a, b):
    if field in TRI:
        return all(((a or {}).get(l) or "") == ((b or {}).get(l) or "") for l in LANGS)
    if field == "equipment_ids":
        return set(a or []) == set(b or [])
    if field == "minimum_qty":
        return Decimal(str(a or 0)) == Decimal(str(b or 0))
    return (a or "") == (b or "")


def changed_fields(old, new):
    return [field for field in old if field in new and not same(field, old[field], new[field])]


def machines(db, snapshots):
    """这些快照里提到的设备 {id: Equipment}；已经不存在的没有。"""
    ids = {i for s in snapshots for i in (s or {}).get("equipment_ids") or []}
    return {e.id: e for e in db.scalars(select(Equipment).where(Equipment.id.in_(ids)))} if ids else {}


def _machine(item):
    return item and {"code": item.code, "name": spare_service.tri(item, "name"), "area": spare_service.tri(item, "area"),
                     "source_lang": item.source_lang}


def describe(old, new, found):
    """给网页显示的「旧值 → 新值」，只列变化的栏目；设备给编号和名称，不给内部编号。"""
    out = []
    for field in changed_fields(old, new):
        if field in TRI:
            out += [{"field": field, "lang": l, "old": (old[field] or {}).get(l), "new": (new[field] or {}).get(l)}
                    for l in LANGS if ((old[field] or {}).get(l) or "") != ((new[field] or {}).get(l) or "")]
        elif field == "equipment_ids":
            before, after = set(old[field] or []), set(new[field] or [])
            out.append({"field": "equipment", "removed": [_machine(found.get(i)) for i in sorted(before - after)],
                        "added": [_machine(found.get(i)) for i in sorted(after - before)]})
        else:
            out.append({"field": field, "old": old[field], "new": new[field]})
    return out


# ---------- 防止互相覆盖 ----------

def lock(db, row):
    """拿到写锁后重新读这一行：SQLite 的 SELECT … FOR UPDATE 不加锁，先原样写一次，之后的检查和写入才在同一个事务里。"""
    model = type(row)
    done = db.execute(update(model).where(model.id == row.id).values(is_active=model.is_active)
                      .execution_options(synchronize_session=False))
    if done.rowcount != 1:
        raise HTTPException(404)
    db.expire(row)


def _translations(db, entity, ident, after=0):
    """系统自动补的译名：[{列: 译文}]，按时间顺序。"""
    rows = db.scalars(select(AuditLog.new_value).where(
        AuditLog.entity == entity, AuditLog.entity_id == str(ident), AuditLog.action == "translate",
        AuditLog.user_id.is_(None), AuditLog.id > after).order_by(AuditLog.id))
    return [json.loads(value) for value in rows if value]


def check_expected(db, entity, row, expected, current):
    """expected：编辑窗口打开时的原值，只有要改的栏目。期间被人改过就拒绝；系统补上空着的译名不算。"""
    filled = None
    for field, value in expected.items():
        if field not in TRI:
            if not same(field, value, current[field]):
                raise conflict()
            continue
        for l in LANGS:
            before, now = (value or {}).get(l) or "", current[field].get(l) or ""
            if before == now:
                continue
            if filled is None:
                filled = _translations(db, entity, row.id)
            if before or not any(t.get(f"{field}_{l}") == now for t in filled):
                raise conflict()


# ---------- 撤销 ----------

def _rows(db, user, entity, ident, change):
    scope = (AuditLog.entity == entity, AuditLog.entity_id == str(ident))
    rows = list(db.scalars(select(AuditLog).where(*scope, AuditLog.extra["change"].as_string() == change)
                           .order_by(AuditLog.id)))
    if not rows:
        raise HTTPException(404, "change not found")
    if any(r.user_id != user.id for r in rows):
        raise HTTPException(403, "only the person who made the change can undo it")
    if db.scalar(select(AuditLog.id).where(*scope, AuditLog.extra["undo_of"].as_string() == change).limit(1)):
        raise HTTPException(409, "change already undone")
    return rows


def _target(db, entity, ident, rows, old, saved, current):
    """核对现在的值还是那次保存的值（加上之后系统补的译名），返回要恢复成的样子。"""
    fields = changed_fields(old, saved)
    expected = {f: dict(saved[f] or {}) if f in TRI else saved[f] for f in fields}
    for filled in _translations(db, entity, ident, after=rows[-1].id):
        for column, value in filled.items():
            field, _, lang = column.rpartition("_")
            if field in TRI and field in expected:
                expected[field][lang] = value
    if any(not same(f, expected[f], current[f]) for f in fields):
        raise conflict()
    return {**current, **{f: old[f] for f in fields}}


def spare_plan(db, user, part, change):
    rows = _rows(db, user, SPARE, part.id, change)
    old, saved = json.loads(rows[0].old_value), json.loads(rows[0].new_value)
    current = spare_service.snapshot(part)
    target = _target(db, SPARE, part.id, rows, old, saved, current)
    # 适用设备：只放回这次修改确实去掉的（当时就关联着，停用、别的车间的也放回）；已经不存在的放不回
    removed = set(old["equipment_ids"]) - set(saved["equipment_ids"])
    found = machines(db, [old, saved, current])
    missing = len(removed - found.keys()) + len((rows[0].extra or {}).get("dropped_missing") or [])
    target["equipment_ids"] = [i for i in target["equipment_ids"] if i in found]
    return {"current": current, "target": target, "changes": describe(current, target, found), "missing": missing,
            "machines": found}


def _part_value(field, text):
    return json.loads(text) if text is not None and field in ("quantity", "no_spare", "is_active", "sort_order") else text


def part_snapshot(part):
    return {"name": equipment_parts.names(part), **{f: getattr(part, f) for f in (
        "model", "manufacturer", "quantity", "no_spare", "is_active", "sort_order")}}


def part_plan(db, user, part, change):
    rows = _rows(db, user, PART, part.id, change)
    old, saved = {}, {}
    for r in rows:
        if not r.field.startswith("name_"):
            old[r.field], saved[r.field] = _part_value(r.field, r.old_value), _part_value(r.field, r.new_value)
    names = (rows[0].extra or {}).get("names")
    if names:
        old["name"], saved["name"] = names["old"], names["new"]
    current = part_snapshot(part)
    target = _target(db, PART, part.id, rows, old, saved, current)
    return {"current": current, "target": target, "changes": describe(current, target, {}), "missing": 0}


def preview(plan):
    return {"changes": plan["changes"], "missing": plan["missing"]}


def _matching_items(db, part):
    pairs = part_match.active_parts(db, part.department_id)
    return {item.id for item, _ in part_match.parts_by_spare([part], pairs)[part.id]}


def undo_spare(db, user, part, change):
    plan = spare_plan(db, user, part, change)
    if not plan["changes"]:
        raise HTTPException(409, "nothing to undo")
    target, fields = plan["target"], changed_fields(plan["current"], plan["target"])
    if "code" in fields:
        spare_service.check_code(db, part.department_id, target["code"], part)
    if "unit" in fields:
        spare_service.check_unit(db, part)
    items = _matching_items(db, part)
    for field in fields:
        if field in TRI:
            for l in LANGS:
                setattr(part, f"{field}_{l}", target[field].get(l))
        elif field == "equipment_ids":
            part.equipment = [plan["machines"][i] for i in target[field]]
        elif field == "minimum_qty":
            part.minimum_qty = Decimal(target[field])
        else:
            setattr(part, field, target[field])
    part.updated_by, part.updated_at = user.id, utcnow()
    db.flush()
    audit.log(db, user_id=user.id, action="undo", entity=SPARE, entity_id=part.id, old=plan["current"],
              new=spare_service.snapshot(part), extra={"undo_of": change})
    # 型号变回去后，设备部件那边「没有对应的备件」也可能重新成立
    spare_issue_service.recheck_related(db, user, part.department_id, spare_ids=[part.id],
                                        item_ids=items | _matching_items(db, part))
    return plan


def _matching_spares(db, part, machine):
    query = select(SparePart).where(SparePart.is_active.is_(True), spare_service.current_catalog())
    if machine.department_id is not None:
        query = query.where(SparePart.department_id == machine.department_id)
    found = part_match.parts_by_spare(db.scalars(query), [(part, machine)])
    return {sid for sid, links in found.items() if links}


def undo_part(db, user, part, change):
    plan = part_plan(db, user, part, change)
    if not plan["changes"]:
        raise HTTPException(409, "nothing to undo")
    machine = db.get(Equipment, part.equipment_id)
    spares = _matching_spares(db, part, machine)
    changes = {}
    for field in changed_fields(plan["current"], plan["target"]):
        if field == "name":
            changes.update({f"name_{l}": plan["target"]["name"].get(l) for l in LANGS})
        else:
            changes[field] = plan["target"][field]
    audit.log_changes(db, part, changes, user_id=user.id, entity=PART, entity_id=part.id, action="undo",
                      extra={"undo_of": change})
    db.flush()
    spares |= _matching_spares(db, part, machine)
    # 全厂共用设备的部件会影响各车间的备件
    owners = {}
    for sid, dept in db.execute(select(SparePart.id, SparePart.department_id).where(SparePart.id.in_(spares))):
        owners.setdefault(dept, []).append(sid)
    if machine.department_id is not None:
        owners.setdefault(machine.department_id, [])
    for dept, ids in sorted(owners.items()):
        spare_issue_service.recheck_related(db, user, dept, spare_ids=ids,
                                            item_ids=[part.id] if dept == machine.department_id else [])
    return plan

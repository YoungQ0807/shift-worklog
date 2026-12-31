"""Source questions and deterministic, read-only consistency checks.

Checks may append/resolve issue records and audit entries, never change stock,
tasks, equipment, people, permissions or migration state.
"""
from collections import defaultdict
from datetime import timezone
from decimal import Decimal
import hashlib
import json
import math
import re

from sqlalchemy import or_, select

from . import alerts, audit, migrate, part_match, permissions, spare_service, spare_duplicates
from .models import (Department, Equipment, Project, Role, SpareBalance, SpareEquipment, SpareIssue,
                     SpareMovement, SparePart, SpareUsage, Task, Team, User, Worker, utcnow)
from .schedule_service import local_now


BASE_MODULES = ["spares", "equipment", "tasks", "projects", "workers", "stock"]
ADMIN_MODULES = ["roles", "accounts", "configuration", "storage"]


def safe_raw(value):
    """Keep source text and numbers, with a bounded JSON representation."""
    def clean(item):
        if isinstance(item, dict):
            return {str(k): clean(v) for k, v in item.items()}
        if isinstance(item, (list, tuple)):
            return [clean(v) for v in item]
        if isinstance(item, float) and not math.isfinite(item):
            return str(item)
        return item
    text = json.dumps(clean(value or {}), ensure_ascii=False, default=str)
    if len(text.encode("utf-8")) > 65536:
        from fastapi import HTTPException
        raise HTTPException(400, "spare issue raw data too large")
    return json.loads(text)


def source_name(value):
    return (value or "").replace("\\", "/").rsplit("/", 1)[-1] or None


def visible_query(user, dept):
    query = select(SpareIssue).where(SpareIssue.department_id == dept)
    return query if user.role == "admin" else query.where(SpareIssue.visibility != "admin")


def open_count(db, user, dept):
    from sqlalchemy import func
    return db.scalar(select(func.count()).select_from(
        visible_query(user, dept).where(SpareIssue.status == "open").subquery())) or 0


def validate_links(db, dept, spare_id, equipment_id):
    from fastapi import HTTPException
    if spare_id is not None:
        part = db.scalar(select(SparePart).where(SparePart.id == spare_id, spare_service.current_catalog()))
        if part is None or part.department_id != dept:
            raise HTTPException(400, "spare issue link invalid")
    if equipment_id is not None:
        equipment = db.get(Equipment, equipment_id)
        if equipment is None or equipment.department_id != dept:
            raise HTTPException(400, "spare issue link invalid")


def signature(category, problem, raw):
    """自检结果的指纹：问题类别、文字和原始数据（缺哪几项、差多少数……）都一样才算同一个问题。"""
    payload = json.dumps({"category": category, "problem": problem, "raw": safe_raw(raw)},
                         sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def snapshot(row):
    return {key: getattr(row, key) for key in (
        "source_key", "origin", "visibility", "category", "problem", "note", "status",
        "source_file", "source_sheet", "source_row", "raw", "spare_id", "equipment_id")}


def upsert_issue(db, user, dept, *, source_key, category, problem, note="", origin="manual",
                 visibility="department", spare_id=None, equipment_id=None, source_file=None,
                 source_sheet=None, source_row=None, raw=None, reopen=False):
    """Create by stable key; repeat imports preserve human notes and status.

    Self-check callers opt into reopening a finding that is still present.
    No transaction commit is performed here, so import callers stay atomic.
    """
    if len(source_key) > 180:
        source_key = origin + ":" + hashlib.sha256(source_key.encode("utf-8")).hexdigest()
    row = db.scalar(select(SpareIssue).where(
        SpareIssue.department_id == dept, SpareIssue.source_key == source_key).with_for_update())
    now = utcnow()
    values = {"category": category, "problem": problem, "raw": safe_raw(raw),
              "spare_id": spare_id, "equipment_id": equipment_id,
              "source_file": source_name(source_file), "source_sheet": source_sheet,
              "source_row": source_row}
    if row is None:
        row = SpareIssue(department_id=dept, source_key=source_key, origin=origin, visibility=visibility,
                         note=note or "", status="open", created_by=user.id, updated_by=user.id,
                         created_at=now, updated_at=now, **values)
        db.add(row)
        db.flush()
        audit.log(db, user_id=user.id, action="create", entity="spare_issue", entity_id=row.id, new=snapshot(row))
        return row, "created"
    if not reopen:
        return row, "unchanged"
    # 人工确认过、问题一模一样 → 保持已处理；问题变了（多缺一项、数字变了）才重新打开
    if row.status == "resolved" and row.ack_signature and row.ack_signature == signature(category, problem, raw):
        return row, "unchanged"
    changes = {key: value for key, value in values.items() if getattr(row, key) != value}
    if row.status != "open":
        changes.update(status="open", resolved_by=None, resolved_at=None, ack_signature=None)
    if changes:
        audit.log_changes(db, row, changes, user_id=user.id, entity="spare_issue", entity_id=row.id)
        row.updated_by, row.updated_at = user.id, now
        return row, "updated"
    return row, "unchanged"


def outputs(db, rows, user):
    who = permissions.who(db, user)
    parts = {part.id: part for part in db.scalars(select(SparePart).where(
        SparePart.id.in_({r.spare_id for r in rows if r.spare_id is not None})))}
    equipment = {item.id: item for item in db.scalars(select(Equipment).where(
        Equipment.id.in_({r.equipment_id for r in rows if r.equipment_id is not None})))}
    people = dict(db.execute(select(User.id, User.full_name).where(User.id.in_(
        {ident for r in rows for ident in (r.created_by, r.updated_by, r.resolved_by) if ident is not None}))).all())
    result = []
    for row in rows:
        part, machine = parts.get(row.spare_id), equipment.get(row.equipment_id)
        result.append({**snapshot(row), "id": row.id,
            "spare": {"id": part.id, "code": part.code, "name": spare_service.tri(part, "name"),
                      "source_lang": part.source_lang, "model": part.model,
                      "technical_parameters": part.technical_parameters, "manufacturer": part.manufacturer} if part else None,
            "equipment": {"id": machine.id, "code": machine.code, "name": spare_service.tri(machine, "name"),
                          "source_lang": machine.source_lang} if machine else None,
            "created_at": spare_service.as_utc(row.created_at), "updated_at": spare_service.as_utc(row.updated_at),
            "resolved_at": spare_service.as_utc(row.resolved_at),
            "created_by_name": people.get(row.created_by, ""), "updated_by_name": people.get(row.updated_by, ""),
            "resolved_by_name": people.get(row.resolved_by),
            "can_manage": who.dept_ok("spare.manage", row.department_id) and
                          (row.visibility != "admin" or user.role == "admin")})
    return result


def _legacy_missing_fields(problem):
    # Only retire known import messages. Never infer a match from a substring.
    match = re.fullmatch(r"(?:资料待补|备件资料缺少)\s*[:：]\s*(.+)", problem.strip())
    if not match:
        return False
    fields = {field.strip() for field in re.split(r"[、,，;；]", match[1])}
    return fields <= {"名称", "规格型号", "备件编码", "生产厂家", "主要技术参数", "适用设备"}


def _blank(value):
    return spare_service.is_blank(value)


def _decimal(value):
    try:
        value = Decimal(str(value))
        return value if value.is_finite() else None
    except Exception:
        return None


def _key(module, kind, ident, code):
    return f"check:{module}:{kind}:{ident}:{code}"


def _raw(module, kind, ident, code, extra):
    return {"module": module, "object_type": kind, "object_id": ident, "check_code": code, **(extra or {})}


# 下面三个规则由全部自检（self_check）和只查一个对象（current_finding）共用，不要另写一份。
def _check_part(db, part, dept, machine_map, finding):
    """一个在用备件：必填资料、适用设备。"""
    # 只查必填：名称 + 规格型号（能在现有备件里找到它就够了，用户 2026-12-08 定的）。
    # 编码（不填自动生成）、生产厂家、主要技术参数、适用设备可以空着，不提醒。
    missing = [] if any(not _blank(getattr(part, "name_" + lang)) for lang in ("zh", "sr", "en")) else ["名称"]
    if _blank(part.model):
        missing.append("规格型号")
    if missing:
        finding("spares", "part", part.id, "missing_fields", "备件资料缺少：" + "、".join(missing),
                spare_id=part.id, raw={"missing_fields": missing})
    invalid = [e.id for e in part.equipment if e.department_id != dept or not e.is_active]
    # Read association rows too: a broken FK must not disappear through the relationship.
    links = db.scalars(select(SpareEquipment.equipment_id).where(SpareEquipment.spare_id == part.id)).all()
    invalid.extend(ident for ident in links if ident not in machine_map)
    if invalid:
        finding("spares", "part", part.id, "equipment_mapping", "备件适用设备包含停用、异车间或不存在的设备，需核对",
                category="equipment", spare_id=part.id, raw={"equipment_ids": sorted(set(invalid))})


def _check_equipment_part(item, machine, dept, matched, finding):
    """一个在用设备部件：没填型号 / 没有对应的备件。"""
    if machine.department_id != dept or item.no_spare:
        return
    info = {"equipment_id": machine.id, "part_name": {"zh": item.name_zh, "sr": item.name_sr, "en": item.name_en},
            "model": item.model or "", "manufacturer": item.manufacturer or ""}
    if part_match.norm(item.model) is None:
        finding("equipment", "equipment_part", item.id, "no_model", "设备部件没填型号规格，找不到对应的备件",
                category="equipment", equipment_id=machine.id, raw=info)
    elif not matched:
        finding("equipment", "equipment_part", item.id, "no_spare", "设备部件没有对应的备件（型号、厂家一样的）",
                category="equipment", equipment_id=machine.id, raw=info)


def _check_no_part(part, dept, matches, finding):
    """一个在用备件：找不到用在哪个设备部件上。"""
    # 型号没填的已经报「备件资料缺少」，这里不重复
    if part.no_part_note or _blank(part.model) or matches:
        return
    stale = sorted(e.id for e in part.equipment if not e.is_active or e.department_id != dept)
    finding("spares", "part", part.id, "no_part", "备件找不到对应的设备部件（型号、厂家一样的）",
            category="equipment", spare_id=part.id,
            raw={"model": part.model, "manufacturer": part.manufacturer, "inactive_equipment_ids": stale})


def _auto_resolve(db, user, row):
    # 自动关闭不记指纹：修好后同样的问题再出现要重新提醒
    audit.log_changes(db, row, {"status": "resolved", "resolved_by": user.id, "resolved_at": utcnow(), "ack_signature": None},
                      user_id=user.id, entity="spare_issue", entity_id=row.id)
    row.updated_by, row.updated_at = user.id, utcnow()


# 能只查一个对象的自检问题：资料和对应关系。库存、任务、账号等要对整个车间的账，只能全部自检
SINGLE_CHECKS = {("part", code) for code in ("missing_fields", "equipment_mapping", "no_part", "duplicate")} | {
    ("equipment_part", code) for code in ("no_spare", "no_model")}


def single_check(row):
    raw = row.raw or {}
    return row.origin == "self_check" and (raw.get("object_type"), raw.get("check_code")) in SINGLE_CHECKS


def current_finding(db, row, dept):
    """按自检的规则只查这条异常说的那个对象：问题还在返回最新结果（同 self_check 的 findings），没了返回 None。只读。"""
    kind, code, ident = (row.raw.get(k) for k in ("object_type", "check_code", "object_id"))
    catalog = select(SparePart).where(SparePart.department_id == dept, spare_service.current_catalog())
    if code == "duplicate":
        return next((f for f in spare_duplicates.findings(db.scalars(catalog)) if f["source_key"] == row.source_key), None)
    found = {}

    def finding(module, kind, ident, code, problem, *, category="data", spare_id=None, equipment_id=None, raw=None):
        key = _key(module, kind, ident, code)
        found[key] = {"source_key": key, "category": category, "problem": problem, "origin": "self_check",
                      "visibility": "department", "spare_id": spare_id, "equipment_id": equipment_id,
                      "raw": _raw(module, kind, ident, code, raw)}

    if kind == "part":
        part = db.scalar(catalog.where(SparePart.id == ident, SparePart.is_active.is_(True)))
        if part is not None:
            if code == "no_part":
                matches = part_match.parts_by_spare([part], part_match.active_parts(db, dept))[part.id]
                _check_no_part(part, dept, matches, finding)
            else:
                _check_part(db, part, dept, {e.id: e for e in db.scalars(select(Equipment))}, finding)
    else:
        pair = next(((p, e) for p, e in part_match.active_parts(db, dept) if p.id == ident), None)
        if pair is not None:
            spares = db.scalars(catalog.where(SparePart.is_active.is_(True)))
            matched = any(part_match.parts_by_spare(spares, [pair]).values())
            _check_equipment_part(*pair, dept, matched, finding)
    return found.get(row.source_key)


def recheck(db, user, dept, row):
    """只重查这一条：问题没了就关闭，还在就更新（同全部自检）。返回问题还在不在。"""
    db.scalar(select(Department.id).where(Department.id == dept).with_for_update())
    value = current_finding(db, row, dept)
    if value is not None:
        upsert_issue(db, user, dept, **value, reopen=True)
    elif row.status == "open":
        _auto_resolve(db, user, row)
    db.flush()
    return value is not None


def recheck_related(db, user, dept, *, spare_ids=(), item_ids=()):
    """重查这些备件、设备部件已经记过的异常（撤销后用）：问题又成立的重新打开，没了的关闭。不新增没记过的。"""
    keys = [_key("spares", "part", i, code) for i in spare_ids for code in ("missing_fields", "equipment_mapping", "no_part")]
    keys += [_key("equipment", "equipment_part", i, code) for i in item_ids for code in ("no_spare", "no_model")]
    pairs = [pattern for i in spare_ids for pattern in (f"check:spares:part:{i}-%:duplicate", f"check:spares:part:%-{i}:duplicate")]
    if not keys:
        return
    db.flush()
    for row in db.scalars(select(SpareIssue).where(
            SpareIssue.department_id == dept, SpareIssue.origin == "self_check",
            or_(SpareIssue.source_key.in_(keys), *(SpareIssue.source_key.like(p) for p in pairs)))
            .order_by(SpareIssue.id)).all():
        if single_check(row):
            recheck(db, user, dept, row)


def self_check(db, user, dept):
    """Inspect current-workshop data and, for system admins, basic global health."""
    db.scalar(select(Department.id).where(Department.id == dept).with_for_update())
    modules = list(BASE_MODULES) + (list(ADMIN_MODULES) if user.role == "admin" else [])
    counts = dict.fromkeys(modules, 0)
    findings = {}
    parts = list(db.scalars(select(SparePart).where(SparePart.department_id == dept, spare_service.current_catalog())))
    own_parts = {p.id: p for p in parts}
    machines = list(db.scalars(select(Equipment)))
    machine_map = {item.id: item for item in machines}
    teams = list(db.scalars(select(Team)))
    team_map = {item.id: item for item in teams}
    own_teams = {item.id for item in teams if item.department_id == dept}
    workers = list(db.scalars(select(Worker).where(Worker.department_id == dept)))
    roles = list(db.scalars(select(Role)))
    role_ids = {r.id for r in roles if r.department_id in (None, dept)}
    users = list(db.scalars(select(User)))
    user_map = {item.id: item for item in users}
    tasks = list(db.scalars(select(Task).where(Task.team_id.in_(own_teams))))
    projects = list(db.scalars(select(Project).where(Project.team_id.in_(own_teams))))
    usages = list(db.scalars(select(SpareUsage).where(SpareUsage.department_id == dept)))
    movements = list(db.scalars(select(SpareMovement).where(SpareMovement.department_id == dept)))
    balances = list(db.scalars(select(SpareBalance).where(SpareBalance.spare_id.in_(own_parts))))
    own_balances = {item.id: item for item in balances}
    # Also inspect records that incorrectly reference this workshop's balances.
    all_usages = list(db.scalars(select(SpareUsage).where(or_(
        SpareUsage.department_id == dept, SpareUsage.balance_id.in_(own_balances)))))
    all_movements = list(db.scalars(select(SpareMovement).where(or_(
        SpareMovement.department_id == dept, SpareMovement.balance_id.in_(own_balances)))))
    balance_ids = {item.balance_id for item in [*usages, *movements]}
    balance_map = {item.id: item for item in db.scalars(select(SpareBalance).where(
        SpareBalance.id.in_(balance_ids | set(own_balances))))}
    counts.update(spares=len(parts), equipment=sum(e.department_id == dept for e in machines),
                  tasks=len(tasks), projects=len(projects), workers=len(workers),
                  stock=len(balances) + len(all_usages) + len(all_movements))

    def finding(module, kind, ident, code, problem, *, category="data", spare_id=None,
                equipment_id=None, raw=None, admin=False):
        key = _key(module, kind, ident, code)
        findings[key] = {"source_key": key, "category": category, "problem": problem,
            "origin": "self_check", "visibility": "admin" if admin else "department",
            "spare_id": spare_id if spare_id in own_parts else None,
            "equipment_id": equipment_id if machine_map.get(equipment_id) is not None and
                machine_map[equipment_id].department_id == dept else None,
            "raw": _raw(module, kind, ident, code, raw)}

    for duplicate in spare_duplicates.findings(parts):
        findings[duplicate["source_key"]] = duplicate

    for part in parts:
        if part.is_active:
            _check_part(db, part, dept, machine_map, finding)

    # 设备部件 ↔ 备件（型号 + 厂家一样，app/part_match.py；用户 2026-12-15）：
    # 每个设备部件都要有备件（勾了「不需要备件」的除外），每个在用备件都要找得到用在哪个设备部件上
    # （人工「取消关联并备注」过的除外，例如设备已经取消）。
    pairs = part_match.active_parts(db, dept)
    used = part_match.parts_by_spare([p for p in parts if p.is_active], pairs)
    active_spares = [p for p in parts if p.is_active]
    for item, machine in pairs:
        matched = any(part_match.same(item.model, item.manufacturer, s.model, s.manufacturer) for s in active_spares)
        _check_equipment_part(item, machine, dept, matched, finding)
    for part in active_spares:
        _check_no_part(part, dept, used.get(part.id), finding)
    counts["equipment"] += len(pairs)

    movement_totals = defaultdict(lambda: Decimal(0))
    pending_totals = defaultdict(lambda: Decimal(0))
    issue_moves, return_moves = defaultdict(list), defaultdict(list)
    for item in all_movements:
        amount = _decimal(item.quantity)
        if item.balance_id in own_balances and amount is not None:
            movement_totals[item.balance_id] += amount
        if item.usage_id is not None:
            if item.kind == "issue": issue_moves[item.usage_id].append(item)
            if item.kind == "return": return_moves[item.usage_id].append(item)
        balance = balance_map.get(item.balance_id)
        if balance is None or balance.spare_id != item.spare_id or item.spare_id not in own_parts or item.department_id != dept:
            finding("stock", "movement", item.id, "invalid_link", "库存流水的备件、库位或车间关联不一致，需核对",
                    category="stock", spare_id=item.spare_id,
                    raw={"spare_id": item.spare_id, "balance_id": item.balance_id})
        if amount is None:
            finding("stock", "movement", item.id, "invalid_quantity", "库存流水数量不是有效数值", category="stock", spare_id=item.spare_id)
    usage_ids = {item.id for item in all_usages}
    for item in all_movements:
        if item.usage_id is not None and item.usage_id not in usage_ids:
            # It may be a valid reference to another location; distinguish missing rows.
            if db.get(SpareUsage, item.usage_id) is None:
                finding("stock", "movement", item.id, "usage_missing", "库存流水关联的用料申请不存在", category="stock", spare_id=item.spare_id)
    for item in all_usages:
        quantity, returned = _decimal(item.quantity), _decimal(item.returned_qty)
        if item.status == "pending" and item.balance_id in own_balances and quantity is not None:
            pending_totals[item.balance_id] += quantity
        balance = balance_map.get(item.balance_id)
        if balance is None or balance.spare_id != item.spare_id or item.spare_id not in own_parts or item.department_id != dept:
            finding("stock", "usage", item.id, "invalid_link", "用料申请的备件、库位或车间关联不一致，需核对",
                    category="stock", spare_id=item.spare_id,
                    raw={"spare_id": item.spare_id, "balance_id": item.balance_id})
        if quantity is None or quantity <= 0 or returned is None or returned < 0 or (quantity is not None and returned is not None and returned > quantity):
            finding("stock", "usage", item.id, "invalid_quantity", "用料申请数量或累计退回数量不合法", category="stock", spare_id=item.spare_id)
        issued = issue_moves[item.id]
        if item.status == "confirmed":
            good = (len(issued) == 1 and quantity is not None and _decimal(issued[0].quantity) == -quantity
                    and issued[0].balance_id == item.balance_id and issued[0].spare_id == item.spare_id)
            if not good:
                finding("stock", "usage", item.id, "confirmed_issue", "已确认用料应有且只有一笔数量一致的出库流水",
                        category="stock", spare_id=item.spare_id, raw={"issue_movement_ids": [m.id for m in issued]})
        elif issued:
            finding("stock", "usage", item.id, "unconfirmed_issue", "未确认或已取消申请出现了出库流水", category="stock", spare_id=item.spare_id)
        if returned is not None:
            returned_total = sum((_decimal(m.quantity) or Decimal(0) for m in return_moves[item.id]), Decimal(0))
            if returned_total != returned:
                finding("stock", "usage", item.id, "returned_total", "用料累计退回数与退回流水不一致", category="stock", spare_id=item.spare_id,
                        raw={"usage_returned": str(returned), "movement_returned": str(returned_total)})
        if item.status not in ("pending", "confirmed", "cancelled"):
            finding("stock", "usage", item.id, "invalid_status", "用料申请状态不合法", category="stock", spare_id=item.spare_id)
        for key, model in (("task_id", Task), ("task_root_id", Task), ("equipment_id", Equipment), ("worker_id", Worker),
                           ("requested_by", User), ("confirmed_by", User)):
            ident = getattr(item, key)
            if ident is not None and db.get(model, ident) is None:
                finding("stock", "usage", item.id, "missing_" + key, "用料申请关联的记录不存在：" + key,
                        spare_id=item.spare_id, raw={"field": key, "reference_id": ident})
    for balance in balances:
        quantity, reserved = _decimal(balance.quantity), _decimal(balance.reserved_qty)
        if quantity is None or reserved is None or quantity < 0 or reserved < 0 or quantity < reserved:
            finding("stock", "balance", balance.id, "invalid_balance", "库存现有量和预留量不满足非负且预留不超过现有的规则",
                    category="stock", spare_id=balance.spare_id)
        if quantity is not None and quantity != movement_totals[balance.id]:
            finding("stock", "balance", balance.id, "ledger_total", "库存现有量与已登记流水合计不一致", category="stock", spare_id=balance.spare_id,
                    raw={"balance": str(quantity), "ledger": str(movement_totals[balance.id])})
        if reserved is not None and reserved != pending_totals[balance.id]:
            finding("stock", "balance", balance.id, "reservation_total", "库存预留量与待确认申请合计不一致", category="stock", spare_id=balance.spare_id,
                    raw={"reserved": str(reserved), "pending": str(pending_totals[balance.id])})

    for item in machines:
        if item.department_id != dept:
            continue
        if _blank(item.code) or not any(not _blank(getattr(item, "name_" + lang)) for lang in ("zh", "sr", "en")):
            finding("equipment", "equipment", item.id, "missing_identity", "设备缺少编号或名称", category="system", equipment_id=item.id)
        if item.created_by not in user_map or item.updated_by not in user_map:
            finding("equipment", "equipment", item.id, "account_missing", "设备关联的创建或更新账号不存在", category="system", equipment_id=item.id)
    counts["workers"] += len(own_teams)
    for item in teams:
        if item.id in own_teams and (item.kind not in ("cycle", "manual") or
                (item.active_from and item.active_to and item.active_from > item.active_to)):
            finding("workers", "team", item.id, "invalid_configuration", "班组类型或有效日期不合法", category="system")
    for item in workers:
        if item.team_id is not None and (item.team_id not in team_map or team_map[item.team_id].department_id != dept):
            finding("workers", "worker", item.id, "team_link", "员工的班组与车间关联不一致", category="system", raw={"team_id": item.team_id})
        if item.role_id is not None and item.role_id not in role_ids:
            finding("workers", "worker", item.id, "role_missing", "员工关联的角色在本车间不存在", category="system")
    for item in tasks:
        if item.equipment_id is not None and item.equipment_id not in machine_map:
            finding("tasks", "task", item.id, "equipment_missing", "任务关联的设备不存在", category="system", raw={"equipment_id": item.equipment_id})
        # Existing cross-workshop support keeps its original equipment; it is not an error.
        bad_time = (item.start_at is not None and item.end_at is not None and
                    spare_service.as_utc(item.end_at) < spare_service.as_utc(item.start_at))
        bad_state = (item.status not in ("not_started", "in_progress", "done", "handed_over", "discarded") or
                     (item.status == "not_started" and (item.start_at is not None or item.end_at is not None)) or
                     (item.status == "in_progress" and item.start_at is None) or
                     (item.status == "done" and (item.start_at is None or item.end_at is None)) or
                     (item.status == "handed_over" and item.start_at is not None and item.end_at is None))
        if bad_time or bad_state:
            finding("tasks", "task", item.id, "state_time", "任务状态与开始、结束时间不一致，需核对", category="system",
                    raw={"status": item.status, "start_at": item.start_at, "end_at": item.end_at})
        for key, model in (("origin_team_id", Team), ("source_task_id", Task), ("project_id", Project),
                           ("lead_worker_id", Worker), ("created_by", User), ("updated_by", User)):
            ident = getattr(item, key)
            if ident is not None and db.get(model, ident) is None:
                finding("tasks", "task", item.id, "missing_" + key, "任务关联的记录不存在：" + key, category="system",
                        raw={"field": key, "reference_id": ident})
    for item in projects:
        if item.equipment_id is not None and item.equipment_id not in machine_map:
            finding("projects", "project", item.id, "equipment_missing", "项目关联的设备不存在", category="system", raw={"equipment_id": item.equipment_id})
        if item.closed_at is not None and db.scalar(select(Task.id).where(
                Task.project_id == item.id, Task.status.in_(("not_started", "in_progress"))).limit(1)) is not None:
            finding("projects", "project", item.id, "closed_with_open_tasks", "已结束项目仍有未完成子任务", category="system")

    if user.role == "admin":
        counts.update(roles=len(roles), accounts=len(users), configuration=1, storage=1)
        for role in roles:
            value = role.permissions
            invalid = ({str(k): str(v) for k, v in value.items() if k not in permissions.PERMS or v not in permissions.PERMS[k]}
                       if isinstance(value, dict) else {"permissions": "not an object"})
            if invalid or role.login_mode not in ("password", "pin"):
                finding("roles", "role", role.id, "invalid_permissions", "角色含有不支持的权限范围或登录方式", category="system",
                        admin=True, raw={"invalid_permissions": invalid, "login_mode": role.login_mode})
        for account in users:
            worker = db.get(Worker, account.worker_id) if account.worker_id is not None else None
            invalid = []
            if account.role != "admin" and (account.worker_id is None or worker is None): invalid.append("missing_worker")
            if account.team_id is not None and account.team_id not in team_map: invalid.append("missing_team")
            if account.is_active and worker is not None and not worker.is_active: invalid.append("inactive_worker")
            if not account.username or not account.password_hash: invalid.append("missing_login_data")
            if invalid:
                finding("accounts", "user", account.id, "invalid_link", "账号缺少有效人员、班组或登录关联", category="system",
                        admin=True, raw={"problems": invalid})
        try:
            actual, expected = migrate.current_revision(db.connection()), migrate.head_revision()
            if actual != expected:
                finding("configuration", "database", "schema", "migration_head", "数据库迁移版本与程序版本不一致", category="system",
                        admin=True, raw={"current_revision": actual, "expected_revision": expected})
        except Exception as exc:
            finding("configuration", "database", "schema", "migration_unavailable", "未能检查数据库迁移版本", category="system",
                    admin=True, raw={"error_type": type(exc).__name__})
        descriptions = {"backup_failed": "最近一次备份失败", "backup_old": "最近一次成功备份超过时限",
                        "backup_never": "尚无成功备份记录", "disk_low": "数据或备份磁盘剩余空间不足"}
        try:
            for item in alerts.current(local_now()):
                code = item.get("code", "unknown")
                path_key = hashlib.sha256(str(item.get("path", "")).encode()).hexdigest()[:12]
                finding("storage", "health", code + path_key, code, descriptions.get(code, "存储健康检查返回问题"),
                        category="system", admin=True,
                        raw={key: item[key] for key in ("code", "at", "hours", "path", "free_gb", "free_pct") if key in item})
        except Exception as exc:
            finding("storage", "health", "probe", "unavailable", "未能完成备份与磁盘健康检查", category="system", admin=True,
                    raw={"error_type": type(exc).__name__})

    created = updated = resolved = 0
    for value in findings.values():
        _, action = upsert_issue(db, user, dept, **value, reopen=True)
        created += action == "created"
        updated += action == "updated"
    for row in db.scalars(select(SpareIssue).where(
            SpareIssue.department_id == dept, SpareIssue.status == "open",
            or_(SpareIssue.origin == "self_check",
                (SpareIssue.origin == "import") & (SpareIssue.category == "data"))).with_for_update()):
        if row.origin == "import":
            # Active parts were checked above. Any remaining required fields
            # are tracked by their own self-check issue, without rewriting raw data.
            part = own_parts.get(row.spare_id)
            if ("spares" not in modules or not part or not part.is_active
                    or not _legacy_missing_fields(row.problem)):
                continue
        elif row.raw.get("module") not in modules or row.source_key in findings:
            continue
        if row.visibility == "admin" and user.role != "admin":
            continue
        _auto_resolve(db, user, row)
        resolved += 1
    db.flush()  # 会话关了 autoflush：先写入刚关闭的，下面的「待核对」数才对
    result = {"scanned": sum(counts.values()), "created": created, "updated": updated, "resolved": resolved,
              "open_count": open_count(db, user, dept), "modules_checked": modules,
              "checked_at": spare_service.as_utc(utcnow()), "counts": counts}
    audit.log(db, user_id=user.id, action="self_check", entity="spare_issue", entity_id=f"department:{dept}", new=result)
    return result


def refresh_duplicates(db, user, dept):
    """After a merge, update only duplicate findings. Leave unrelated issues alone."""
    parts = db.scalars(select(SparePart).where(SparePart.department_id == dept,
                                               SparePart.is_active.is_(True)))
    current = set()
    for value in spare_duplicates.findings(parts):
        current.add(value["source_key"])
        upsert_issue(db, user, dept, **value, reopen=True)
    for row in db.scalars(select(SpareIssue).where(
            SpareIssue.department_id == dept, SpareIssue.status == "open",
            SpareIssue.origin == "self_check",
            SpareIssue.source_key.like("check:spares:part:%:duplicate")).with_for_update()):
        if row.source_key not in current:
            audit.log_changes(db, row, {"status": "resolved", "resolved_by": user.id, "resolved_at": utcnow(),
                                        "ack_signature": None}, user_id=user.id, entity="spare_issue", entity_id=row.id)
            row.updated_by, row.updated_at = user.id, utcnow()
    db.flush()

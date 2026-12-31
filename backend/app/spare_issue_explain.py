"""「问题出在哪里」：把一条异常说的对象现在的情况查出来给网页显示。只读，不写库、不改原始数据。"""
from difflib import SequenceMatcher

from sqlalchemy import select

from . import equipment_parts, part_match, spare_duplicates, spare_issue_service as issues
from . import spare_service, task_service
from .models import (Equipment, EquipmentPart, Project, Role, SpareBalance, SpareEquipment, SpareMerge,
                     SpareMovement, SparePart, SpareUsage, Task, Team, User, Worker)

SIMILAR = 0.8  # difflib 相似度不低于它才算相近
LIMIT = 5
MIN_PREFIX = 3  # 太短的型号（一两个字符）不按「互为前缀」算，否则什么都相近


# ---------- 型号比较 ----------

def _bare(value):
    """去掉空格和符号的型号，只用来找相近的，不能当成同一种的依据。"""
    return "".join(ch for ch in part_match.norm(value) or "" if ch.isalnum())


def similarity(a, b):
    """两个型号相近的程度：1 = 去掉空格和符号后相同；0 = 不相近。"""
    a, b = _bare(a), _bare(b)
    if not a or not b:
        return 0
    if a == b:
        return 1
    matcher = SequenceMatcher(None, a, b, autojunk=False)
    prefix = min(len(a), len(b)) >= MIN_PREFIX and (a.startswith(b) or b.startswith(a))
    if not prefix and (matcher.real_quick_ratio() < SIMILAR or matcher.quick_ratio() < SIMILAR):
        return 0
    ratio = matcher.ratio()
    if prefix:
        return max(ratio, SIMILAR)
    return ratio if ratio >= SIMILAR else 0


def diff(a, b):
    """逐字比较两个型号：各返回 [{text, changed}]。大小写和空格不算不同（和匹配规则一样）。"""
    def significant(text):
        return [(i, ch.casefold()) for i, ch in enumerate(text) if not ch.isspace()]

    def pieces(text, changed):
        out = []
        for i, ch in enumerate(text):
            flag = i in changed
            if out and out[-1]["changed"] == flag:
                out[-1]["text"] += ch
            else:
                out.append({"text": ch, "changed": flag})
        return out

    a, b = a or "", b or ""
    left, right = significant(a), significant(b)
    marks = set(), set()
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, [c for _, c in left], [c for _, c in right],
                                               autojunk=False).get_opcodes():
        if tag != "equal":
            marks[0].update(i for i, _ in left[i1:i2])
            marks[1].update(i for i, _ in right[j1:j2])
    return pieces(a, marks[0]), pieces(b, marks[1])


def _compare(spare, item):
    """备件和设备部件差在哪里（匹配规则见 part_match）。型号不相近返回 None。"""
    score = similarity(spare.model, item.model)
    if not score:
        return None
    model, maker = part_match.norm(spare.model), part_match.norm(item.manufacturer)
    # 部件没填厂家时只看型号
    same_maker = maker is None or maker == part_match.norm(spare.manufacturer)
    spare_model, part_model = diff(spare.model, item.model)
    return {
        "score": score, "model_differs": model != part_match.norm(item.model),
        "maker": "same" if same_maker else "different" if part_match.norm(spare.manufacturer) else "spare_blank",
        # 订货号和型号填的是同一个号：改型号时要一起改
        "order_follows": part_match.norm(spare.order_number) == model,
        "spare_model": spare_model, "part_model": part_model}


def _closest(rows):
    rows = [row for row in rows if row[0]]
    rows.sort(key=lambda row: (-row[0]["score"], row[0]["maker"] != "same", row[1]))
    return [value for _, _, value in rows[:LIMIT]]


# ---------- 对象 ----------

def _spare(part):
    return {"id": part.id, "code": part.code, "name": spare_service.tri(part, "name"), "source_lang": part.source_lang,
            "model": part.model, "manufacturer": part.manufacturer, "order_number": part.order_number,
            "is_active": part.is_active}


def _machine(item):
    return {"id": item.id, "code": item.code, "name": spare_service.tri(item, "name"), "source_lang": item.source_lang}


def _item(item, machine, who):
    return {"id": item.id, "name": equipment_parts.names(item), "model": item.model or "",
            "manufacturer": item.manufacturer or "", "equipment": _machine(machine),
            "can_manage": who.dept_ok("equipment.manage", machine.department_id)}


def equipment_links(db, part):
    """备件的适用设备，逐台写明现在的情况。usable = 保存备件时后端接受（本车间在用）。"""
    ids = list(db.scalars(select(SpareEquipment.equipment_id).where(SpareEquipment.spare_id == part.id)))
    machines = {e.id: e for e in db.scalars(select(Equipment).where(Equipment.id.in_(ids)))}
    out = []
    for eid in ids:
        machine = machines.get(eid)
        if machine is None:
            out.append({"id": eid, "code": None, "name": None, "source_lang": None, "states": ["missing"], "usable": False})
            continue
        states = [] if machine.is_active else ["inactive"]
        if machine.department_id is None:
            states.append("shared")
        elif machine.department_id != part.department_id:
            states.append("other_department")
        out.append({**_machine(machine), "states": states or ["active"], "usable": not states})
    return sorted(out, key=lambda e: (e["usable"], e["code"] or ""))


def _own_part(db, row, spare_id):
    part = db.get(SparePart, spare_id) if spare_id else None
    return part if part is not None and part.department_id == row.department_id else None


def _object(db, row, who):
    """其他类型：问题说的是哪个对象。没有、已删除或没有权限看的返回 None。"""
    kind, key = row.raw.get("object_type"), row.raw.get("object_id")
    if not isinstance(key, int):
        return None

    def out(name, code=None, location=None):
        name = name if isinstance(name, dict) else {"zh": name, "sr": name, "en": name}
        return {"type": kind, "name": name, "code": code, "location": location}

    if kind in ("balance", "movement", "usage"):
        record = db.get({"balance": SpareBalance, "movement": SpareMovement, "usage": SpareUsage}[kind], key)
        balance = record if kind == "balance" else record and db.get(SpareBalance, record.balance_id)
        part = record and _own_part(db, row, record.spare_id)
        return out(spare_service.tri(part, "name"), part.code, balance.location if balance else None) if part else None
    if kind == "equipment":
        machine = db.get(Equipment, key)
        return out(spare_service.tri(machine, "name"), machine.code) if machine else None
    if kind == "task":
        task = db.get(Task, key)
        return out(spare_service.tri(task, "content")) if task and task_service.visible(who, task) else None
    if kind == "project":
        project, teams = db.get(Project, key), who.visible_team_ids()
        return out(spare_service.tri(project, "name")) if project and (teams is None or project.team_id in teams) else None
    if kind == "worker":
        worker = db.get(Worker, key)
        return out(worker.name) if worker else None
    if kind in ("team", "role"):
        item = db.get(Team if kind == "team" else Role, key)
        return out(spare_service.tri(item, "name")) if item else None
    if kind == "user":
        account = db.get(User, key)
        return out(account.full_name) if account else None
    return None


# ---------- 各类型 ----------

def _part_issue(db, row, who, code):
    part = _own_part(db, row, row.raw.get("object_id"))
    if part is None:
        return {"spare": None}
    data = {"spare": _spare(part)}
    if code == "missing_fields":
        names = spare_service.tri(part, "name").values()
        return {**data, "missing": [key for key, blank in (
            ("name", all(spare_service.is_blank(n) for n in names)), ("model", spare_service.is_blank(part.model))) if blank]}
    data["equipment"] = equipment_links(db, part)
    if code == "no_part":
        rows = []
        for item, machine in part_match.active_parts(db, row.department_id):
            found = _compare(part, item)
            if found:
                rows.append((found, (machine.code, item.sort_order, item.id),
                             {"compare": found, "part": _item(item, machine, who)}))
        data["candidates"] = _closest(rows)
    return data


def _equipment_part_issue(db, row, who, code):
    item = db.get(EquipmentPart, row.raw.get("object_id"))
    machine = item and db.get(Equipment, item.equipment_id)
    if machine is None or machine.department_id != row.department_id:
        return {"part": None}
    data = {"part": _item(item, machine, who)}
    if code == "no_spare":
        rows = []
        for spare in db.scalars(select(SparePart).where(
                SparePart.department_id == row.department_id, SparePart.is_active.is_(True),
                spare_service.current_catalog())):
            found = _compare(spare, item)
            if found:
                rows.append((found, (spare.code, spare.id), {"compare": found, "spare": _spare(spare)}))
        data["candidates"] = _closest(rows)
    return data


def _order(value):
    return "".join(spare_duplicates.key(value).split())


def _duplicate(db, row):
    pair = [_own_part(db, row, key) for key in row.raw.get("ids") or []]
    if len(pair) != 2 or None in pair:
        return {"spares": [], "rows": []}
    a, b = pair

    def state(x, y, same):
        return "missing" if x or y else "same" if same else "different"

    blank = spare_service.is_blank
    rows = [{"field": "name", "state": state(not spare_duplicates.names(a), not spare_duplicates.names(b),
                                             spare_duplicates.names(a) & spare_duplicates.names(b))}]
    for field, compare in (("model", spare_duplicates.key), ("manufacturer", spare_duplicates.key), ("order_number", _order)):
        x, y = getattr(a, field), getattr(b, field)
        rows.append({"field": field, "values": ["" if blank(x) else x, "" if blank(y) else y],
                     "state": state(blank(x), blank(y), compare(x) == compare(y))})
    totals = [sum((balance.quantity for balance in part.balances), 0) for part in pair]
    rows.append({"field": "unit", "values": [a.unit, b.unit], "state": state(0, 0, a.unit == b.unit)})
    rows.append({"field": "quantity", "values": [str(n) for n in totals], "state": state(0, 0, totals[0] == totals[1])})
    return {"spares": [{**_spare(p), "merged": db.get(SpareMerge, p.id) is not None} for p in pair], "rows": rows}


def explain(db, row, who):
    """一条异常的展开内容。type：能单独重查的六种是「对象.问题代码」，其余都是 other。"""
    single = issues.single_check(row)
    kind, code = row.raw.get("object_type"), row.raw.get("check_code")
    data = {"id": row.id, "type": f"{kind}.{code}" if single else "other",
            # 按现在的资料问题还在不在；other 要全部自检才知道
            "present": issues.current_finding(db, row, row.department_id) is not None if single else None,
            "can_manage": who.dept_ok("spare.manage", row.department_id)}
    if not single:
        return {**data, "object": _object(db, row, who) if row.origin == "self_check" else None}
    if code == "duplicate":
        return {**data, **_duplicate(db, row)}
    return {**data, **(_part_issue if kind == "part" else _equipment_part_issue)(db, row, who, code)}

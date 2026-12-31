"""操作记录只读查询。名称取自当前台账，缺失时只用本条快照。"""

import json
import re
from collections import defaultdict

from sqlalchemy import case, func, select

from . import models as m


def ident(value):
    if isinstance(value, str) and len(value) <= 10 and value.isascii() and value.isdecimal():
        value = int(value)
    return value if type(value) is int and 0 < value <= 2**31 - 1 else None


def _short(text):
    text = (text or "").replace("\n", " ").strip()
    return text[:40] + "…" if len(text) > 40 else text


def _localized(model, lang, field="name"):
    cols = [getattr(model, f"{field}_{key}") for key in dict.fromkeys((lang, "zh", "sr", "en"))]
    source = getattr(model, "source_lang", None)
    if model == m.Feedback:
        source = model.content_lang
    if source is not None:
        cols.insert(1, case({key: getattr(model, f"{field}_{key}") for key in ("zh", "sr", "en")}, value=source))
    return func.coalesce(*(func.nullif(col, "") for col in cols))


def _lookup(db, want, lang):
    """只读需要的列，避免加载画面、报告正文和关联集合。"""
    result = {key: {} for key in want}

    def read(key, pk, *cols, label=None):
        if ids := want.get(key):
            for i, *values in db.execute(select(pk, *cols).where(pk.in_(ids))):
                text = label(*values) if label else values[0]
                if text:
                    result[key][str(i)] = text

    for key, model in (("team", m.Team), ("department", m.Department), ("workshop", m.Workshop),
                       ("plant", m.Plant), ("role", m.Role), ("part", m.EquipmentPart),
                       ("wincc_screen", m.WinccScreen), ("wincc_screen_check", m.WinccScreen)):
        read(key, model.id, _localized(model, lang))
    for key, model in (("worker", m.Worker), ("inspection", m.InspectionTemplate),
                       ("wincc_bot", m.WinccBot), ("wincc_report", m.WinccReport),
                       ("wincc_trend_group", m.WinccTrendGroup), ("wincc_out_client", m.WinccOutClient),
                       ("wincc_out_push", m.WinccOutPush)):
        read(key, model.id, model.name)
    for key, model in (("equipment", m.Equipment), ("spare_part", m.SparePart)):
        read(key, model.id, model.code, _localized(model, lang),
             label=lambda code, name: f"{code} {name or ''}".strip())
    read("plant_code", m.Plant.code, _localized(m.Plant, lang))
    read("user_name", m.User.id, m.User.full_name)
    read("user", m.User.id, m.User.full_name, m.User.username,
         label=lambda name, login: f"{name}（{login}）" if name != login else login)
    read("glossary", m.GlossaryTerm.id, m.GlossaryTerm.zh, m.GlossaryTerm.sr, m.GlossaryTerm.en,
         label=lambda *terms: " / ".join(terms))
    read("task", m.Task.id, _localized(m.Task, lang, "content"), label=_short)
    read("project", m.Project.id, _localized(m.Project, lang), label=_short)
    read("feedback", m.Feedback.id, _localized(m.Feedback, lang, "content"), label=_short)
    read("ai_report", m.AiReport.id, m.AiReport.start, m.AiReport.end, label=lambda a, b: f"{a} ~ {b}")
    read("equipment_doc", m.EquipmentDoc.id, func.coalesce(_localized(m.EquipmentDoc, lang, "title"), m.EquipmentDoc.title))
    read("spare_issue", m.SpareIssue.id, m.SpareIssue.problem, label=_short)
    read("exam_paper", m.Exam.id, m.Exam.title)
    read("exam_question", m.ExamQuestion.id, m.ExamQuestion.code)
    read("wincc_point", m.WinccPoint.id, func.coalesce(_localized(m.WinccPoint, lang),
                                                       func.nullif(m.WinccPoint.alias, ""), m.WinccPoint.item_id))
    read("wincc_part", m.WinccPart.uid, _localized(m.WinccPart, lang))
    for key in ("wincc_source", "wincc_point_table"):
        read(key, m.WinccSource.code, m.WinccSource.name)
    return result


def _snapshot(row, lang):
    for raw in (row.new_value, row.old_value):
        value = _parse(raw)
        if row.field and (row.field == "name" or not isinstance(value, dict)):
            value = {row.field: value}
        if not isinstance(value, dict):
            continue
        for key in dict.fromkeys((f"name_{lang}", "name_zh", "name_sr", "name_en", "name", "code", "title")):
            text = value.get(key)
            if isinstance(text, dict):
                text = text.get(lang) or text.get("zh") or text.get("sr") or text.get("en")
            if isinstance(text, str) and text.strip():
                return _short(text)


def _plan_tasks(ids):
    # 移交链共用工期，打开最新一段。
    return select(m.Task.work_plan_id, func.max(m.Task.id)).where(m.Task.work_plan_id.in_(ids)).group_by(m.Task.work_plan_id)


def _key(r):
    if r.entity in ("wincc_source", "wincc_point_table", "wincc_part", "attendance"):
        return r.entity_id
    # 考题导出记的是单位，导入记的是批次，自检也不指向某一条异常。
    if r.entity in ("spare_import", "exam_import") or (r.entity, r.action) in {
        ("exam_question", "export"), ("spare_issue", "self_check"),
    }:
        return None
    return ident(r.entity_id)


def labels(db, rows, lang):
    want = defaultdict(set)
    for r in rows:
        if key := _key(r):
            want[r.entity].add(key)
    tasks = {}
    if ids := want.get("work_plan"):
        tasks["work_plan"] = dict(db.execute(_plan_tasks(ids)).all())
    if ids := want.get("task_log"):
        tasks["task_log"] = dict(db.execute(select(m.TaskLog.id, m.TaskLog.task_id).where(m.TaskLog.id.in_(ids))).all())
    for links in tasks.values():
        want["task"].update(links.values())
    overtime = []
    if ids := want.get("overtime"):
        overtime = db.scalars(select(m.Overtime).where(m.Overtime.id.in_(ids))).all()
        want["worker"].update(o.worker_id for o in overtime if o.worker_id)
        want["team"].update(o.team_id for o in overtime if o.team_id)
    attendance = {}
    for key in want.get("attendance", ()):
        parts = key.split(":")
        if len(parts) == 2 and (wid := ident(parts[0])):
            attendance[key] = (str(wid), parts[1])
            want["worker"].add(wid)

    names = _lookup(db, want, lang)
    for entity, links in tasks.items():
        names[entity] = {str(k): names["task"].get(str(v)) for k, v in links.items()}
    for o in overtime:
        who = names["worker"].get(str(o.worker_id)) if o.worker_id else names["team"].get(str(o.team_id))
        names["overtime"][str(o.id)] = f"{who} {o.day}"
    for key, (wid, day) in attendance.items():
        names["attendance"][key] = f"{names['worker'].get(wid, '#' + wid)} {day}"
    for key, model in (("equipment_part", m.EquipmentPart), ("experience_card", m.ExperienceCard),
                       ("fault_snapshot", m.FaultSnapshot)):
        if ids := want.get(key):
            cols = [_localized(model, lang)] if model == m.EquipmentPart else []
            q = select(model.id, m.Equipment.code, *cols).join(m.Equipment, model.equipment_id == m.Equipment.id)
            for i, code, *part in db.execute(q.where(model.id.in_(ids))):
                names[key][str(i)] = f"{code} · {part[0]}" if part and part[0] else code
    for key, model in (("spare_usage", m.SpareUsage), ("spare_movement", m.SpareMovement)):
        if ids := want.get(key):
            q = select(model.id, _localized(m.SparePart, lang), m.SparePart.code, model.quantity).join(
                m.SparePart, model.spare_id == m.SparePart.id)
            for i, name, code, qty in db.execute(q.where(model.id.in_(ids))):
                names[key][str(i)] = f"{name or code} × {qty.normalize():f}"
    return {r.id: names.get(r.entity, {}).get(str(_key(r))) or _snapshot(r, lang) for r in rows}


_FIELDS = {
    "worker": "worker_id worker_ids lead_worker_id lead_worker workers lead",
    "user": "confirmed_by discarded_by resolved_by requested_by handled_by created_by updated_by user_id",
    "team": "team_id origin_team_id to_team from_team_id to_team_id default_team_id",
    "department": "department_id", "workshop": "workshop_id", "plant": "plant_id plant",
    "role": "role_id", "equipment": "equipment_id equipment_ids", "part": "part_id equipment_part_id",
    "spare": "spare_id", "project": "project_id", "task": "task_id source_task_id task_root_id from_task_id to_task_id",
    "point": "point_ids",
}
_KIND = {key: kind for kind, keys in _FIELDS.items() for key in keys.split()}
_ALIAS = {"user": "user_name", "spare": "spare_part", "point": "wincc_point"}
_EXTRA = set(_KIND) | set("""
    effective_from note removed auto day fields version source approved_langs count reason from to
    detected recorded item_id item_ids assignment_id resume submit_kind show handover_count kind
    bytes via log_id lang shift keep_manual queued restore title redo texts filename size text_status
    batch method attachment_id taken_at taken_at_source old_id new_id old_ids new_ids active
    html_changed definition_bytes images sheet ai_question waiting html_bytes create update created updated
    unchanged approved url_changed secret_changed
""".split())
_PRIVATE = re.compile(r"password|passwd|secret|token|webhook|url|answer|api_?key|passphrase|key_enc|(?:private|access|signing)_key|pin_hash|"
                      r"^(key|pin|digest|authorization|allowed_ips?|site_hosts|address|ip|密码|密钥|答案)$", re.I)
# 中文标点可紧跟网址，英文句末标点也保留。
_URL = re.compile(r"""(?:https?|wss?|ftp)://[^\s<>"，。；！？、（）【】“”‘’]*(?<![.,;!?)'\]])""", re.I)


def _parse(raw):
    if raw and raw.lstrip().startswith(("{", "[")):
        try:
            return json.loads(raw)
        except (ValueError, RecursionError):
            pass
    return raw


def _status(value):
    return isinstance(value, bool) or value in ("changed", "unchanged", "cleared")


def _safe(value, key=""):
    if _PRIVATE.search(key):
        return value if _status(value) else None
    if isinstance(value, dict):
        return {k: _safe(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_safe(v) for v in value]
    if isinstance(value, str):
        value = _URL.sub("…", value)
        if re.search(r"(?:password|secret|token|api_key|webhook)\s*[:=]", value, re.I):
            return None
        if value.lstrip().startswith(("{", "[")) and _PRIVATE.search(value):
            return None
    return value


def detail_values(row):
    def value(raw):
        parsed = _parse(raw)
        if ((row.entity_id in ("default_password", "server_address") and row.field != "show_on_login")
                or row.entity in ("exam_question", "exam_import", "exam_paper")):
            return None
        try:
            if _PRIVATE.search(row.field or ""):
                # audit.log 把单字段布尔值存成 JSON 文本。
                return raw if raw in ("true", "false") or _status(raw) else None
            if row.entity == "feishu_webhook" and not isinstance(parsed, dict):
                return None
            safe = _safe(parsed)
            if safe is None or isinstance(safe, str):
                return safe
            return raw if safe == parsed else json.dumps(safe, ensure_ascii=False)
        except RecursionError:
            return None

    # 附加信息只保留已知字段和简单值，不透传导入、审核等原始载荷。
    extra = {}
    for k, v in (row.extra or {}).items():
        if k in ("items", "pipes") and isinstance(v, dict):
            extra[k] = {a: b for a, b in v.items() if a in ("added", "changed", "removed") and type(b) is int}
            continue
        if k not in _EXTRA or isinstance(v, dict):
            continue
        if isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v):
            continue
        if row.entity.startswith("exam_") and k not in {
            "worker_id", "worker_ids", "assignment_id", "item_id", "item_ids", "resume", "show",
            "submit_kind", "version", "source", "approved_langs", "count", "created", "updated",
            "create", "update", "unchanged", "approved",
        }:
            continue
        extra[k] = _safe(v, k)
    return dict(old_value=value(row.old_value), new_value=value(row.new_value), extra=extra or None)


def references(db, rows, lang):
    want = defaultdict(set)

    def collect(key, value):
        if isinstance(value, dict):
            for k, v in value.items():
                if not _PRIVATE.search(k):
                    collect(k, v)
        elif isinstance(value, list):
            for v in value:
                collect(key, v)
        elif kind := _KIND.get(key):
            if i := ident(value):
                want[_ALIAS.get(kind, kind)].add(i)
            elif key == "plant" and isinstance(value, str) and len(value) <= 20:
                want["plant_code"].add(value)

    for row in rows:
        for raw in (row.old_value, row.new_value):
            if not _PRIVATE.search(row.field or ""):
                collect(row.field, _parse(raw))
        collect(None, row.extra)
    found = _lookup(db, want, lang)
    result = {kind: found.get(_ALIAS.get(kind, kind), {}) for kind in _FIELDS}
    result["plant"].update(found.get("plant_code", {}))
    codes = {}
    if ids := want.get("equipment"):
        codes = dict(db.execute(select(m.Equipment.id, m.Equipment.code).where(m.Equipment.id.in_(ids))).all())
    return result, codes


def target(db, row, lang):
    kind, i = row.entity, _key(row)
    if not i:
        return None
    equipment_id = None
    links = {"task_log": m.TaskLog.task_id, "experience_card": m.ExperienceCard.task_id,
             "fault_snapshot": m.FaultSnapshot.root_task_id, "spare_usage": m.SpareUsage.task_id}
    if kind in links:
        col = links[kind]
        kind, i = "task", db.scalar(select(col).where(col.class_.id == i))
    elif kind == "work_plan":
        kind, i = "task", db.scalar(select(func.max(m.Task.id)).where(m.Task.work_plan_id == i))
    elif kind == "spare_issue":
        issue = db.execute(select(m.SpareIssue.spare_id, m.SpareIssue.equipment_id).where(m.SpareIssue.id == i)).first()
        if not issue:
            return None
        kind, i = ("spare_part", issue.spare_id) if issue.spare_id else ("equipment", issue.equipment_id)
    elif kind == "spare_movement":
        kind, i = "spare_part", db.scalar(select(m.SpareMovement.spare_id).where(m.SpareMovement.id == i))
    if not i:
        return None

    if kind in ("task", "project"):
        model = m.Task if kind == "task" else m.Project
        q = select(m.Team.department_id).select_from(model).join(m.Team, model.team_id == m.Team.id).where(model.id == i)
    elif kind in ("equipment", "equipment_part", "equipment_doc"):
        if kind == "equipment_part":
            equipment_id = db.scalar(select(m.EquipmentPart.equipment_id).where(m.EquipmentPart.id == i))
        elif kind == "equipment_doc":
            doc = m.EquipmentDoc
            equipment_id = db.scalar(select(doc.equipment_id).where(doc.id == i, doc.is_active, doc.deleted_at.is_(None)))
        q = select(m.Equipment.department_id).where(m.Equipment.id == (i if kind == "equipment" else equipment_id))
    elif kind == "spare_part":
        kind = "spare"
        seen = set()
        while merged := db.get(m.SpareMerge, i):
            if i in seen:
                return None
            seen.add(i)
            i = merged.target_id
        q = select(m.SparePart.department_id).where(m.SparePart.id == i)
    elif kind == "ai_report":
        q = (select(func.coalesce(m.AiReport.department_id, m.Team.department_id)).select_from(m.AiReport)
             .outerjoin(m.Team, m.AiReport.team_id == m.Team.id).where(m.AiReport.id == i))
    else:
        return None
    found = db.execute(q).first()
    if found is None:
        return None
    dept = found[0]
    name = db.scalar(select(_localized(m.Department, lang)).where(m.Department.id == dept)) if dept else None
    return dict(kind=kind, id=i, equipment_id=equipment_id, department_id=dept, department=name)

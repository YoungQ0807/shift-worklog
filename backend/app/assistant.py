"""AI 智能问答（用户 2026-12-15）。

做法：AI 自己不碰数据库，只能调用下面几种「查询工具」（函数调用 / tools）；每个工具由程序执行，
**按提问人的权限过滤**（看任务的范围、当前车间、看备件的权限），结果再交给 AI 组织成回答。
所以 AI 看到的数据 = 提问人自己在系统里能看到的数据，数字都来自程序查询。

工具：search_tasks（查任务）、equipment_history（某台设备的历史）、worker_work（某人做了什么）、
on_duty（现在谁在岗、忙不忙）、search_documents（设备资料库）、recommend_workers（派工推荐，app/dispatch.py）、
search_spares（备件库存）。
每问一次 2～6 次 AI 调用（用翻译模型，关闭思考，快、便宜）。
"""

import inspect
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import app_settings, departments, dispatch, knowledge, llm_config, permissions, planning_service
from . import roster, translation_service, work_periods
from .models import (Department, Equipment, EquipmentDoc, EquipmentPart, SpareBalance, SparePart, Task, Team,
                     User, Worker, utcnow)
from .schedule_service import load_schedule, local_now
from .task_service import OPEN, to_utc

log = logging.getLogger("assistant")
MAX_ROUNDS = 6
CALL_TIMEOUT = 60.0
RESULT_CHARS = 14000  # 一个工具结果最多给 AI 这么多字
HISTORY_TURNS = 6
KIND_NAMES = {"fault": "故障维修 / fault repair", "maintenance": "计划检修 / planned maintenance",
              "inspection": "巡查 / inspection", "other": "其他 / other"}
SHIFT_NAMES = {"day": "白班 / day shift", "mid": "中班 / middle shift", "night": "夜班 / night shift"}
LANG_NAME = {"zh": "简体中文", "sr": "srpski (latinica)", "en": "English"}


class AssistantError(Exception):
    pass


@dataclass
class Ctx:
    db: Session
    user: User
    who: permissions.Who
    dept: int | None  # 当前车间
    lang: str
    now: datetime = field(default_factory=local_now)
    sched: object = None
    used: list = field(default_factory=list)

    def __post_init__(self):
        self.sched = self.sched or load_schedule(self.db)


# ---------------- 小工具 ----------------
def _l(obj, f: str, lang: str) -> str:
    return getattr(obj, f"{f}_{lang}", None) or getattr(obj, f"{f}_zh", None) or getattr(obj, f"{f}_en", None) or ""


def _date(v) -> date | None:
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _text(t: Task, lang: str, f: str = "content") -> str:
    src = getattr(t, f"{f}_{t.source_lang}", None) or ""
    return (getattr(t, f"{f}_{lang}", None) or src or "").strip()


def _dept_team_ids(ctx: Ctx) -> set[int]:
    return departments.team_ids(ctx.db, ctx.dept)


def _visible(ctx: Ctx, q):
    """同任务列表：只能看本班组 / 本车间（按「看任务」权限）+ 自己参与的；能看全厂的人默认当前车间。"""
    vis = ctx.who.visible_team_ids()
    if vis is not None:
        if ctx.who.worker_id:
            return q.where(or_(Task.team_id.in_(vis), Task.workers.any(Worker.id == ctx.who.worker_id)))
        return q.where(Task.team_id.in_(vis))
    return q.where(Task.team_id.in_(_dept_team_ids(ctx)))


def _equipment_ids(ctx: Ctx, name: str, limit: int = 5) -> list[Equipment]:
    like = f"%{name.strip()}%"
    q = (select(Equipment).where(or_(Equipment.department_id == ctx.dept, Equipment.department_id.is_(None)),
                                 or_(Equipment.code.ilike(like), *[getattr(Equipment, f"name_{l}").ilike(like)
                                                                   for l in ("zh", "sr", "en")]))
         .order_by(Equipment.is_active.desc(), Equipment.code).limit(limit))
    return list(ctx.db.scalars(q))


def _workers(ctx: Ctx, name: str, limit: int = 5) -> list[Worker]:
    q = select(Worker).where(Worker.name.ilike(f"%{name.strip()}%"))
    if ctx.who.scope("task.view") != "all" or ctx.dept is not None:
        q = q.where(Worker.department_id == ctx.dept)
    return list(ctx.db.scalars(q.order_by(Worker.is_active.desc(), Worker.name).limit(limit)))


def _team_names(ctx: Ctx) -> dict[int, str]:
    return {t.id: _l(t, "name", ctx.lang) for t in ctx.db.scalars(select(Team))}


def _hours(t: Task) -> float | None:
    if t.start_at and t.end_at:
        return round((to_utc(t.end_at) - to_utc(t.start_at)).total_seconds() / 3600, 1)
    return None


def _task_row(ctx: Ctx, t: Task, teams: dict, eq: dict, parts: dict, cfg: dict) -> dict:
    lead = next((w.name for w in t.workers if w.id == t.lead_worker_id), None)
    row = {
        "id": t.id, "date": t.shift_date.isoformat(), "shift": t.shift_kind, "team": teams.get(t.team_id, "-"),
        "status": t.status, "kind": t.kind, "content": _text(t, ctx.lang)[:300],
        "lead": lead, "workers": [w.name for w in t.workers],
    }
    if t.equipment_id:
        row["equipment"] = eq.get(t.equipment_id)
    if t.equipment_part_id:
        row["part"] = parts.get(t.equipment_part_id)
    if t.fault_category:
        row["fault_category"] = t.fault_category
    if (left := _text(t, ctx.lang, "leftover")):
        row["leftover"] = left[:200]
    if (h := _hours(t)) is not None:
        row["hours"] = h
    if t.status in OPEN and planning_service.is_overdue(t, utcnow(), cfg["overdue_hours"], cfg["overdue_handovers"]):
        row["overdue"] = True
    if t.handover_count:
        row["handovers"] = t.handover_count
    return row


def _rows(ctx: Ctx, tasks: list[Task]) -> list[dict]:
    teams = _team_names(ctx)
    eids = {t.equipment_id for t in tasks if t.equipment_id}
    pids = {t.equipment_part_id for t in tasks if t.equipment_part_id}
    eq = {e.id: f"{e.code} {_l(e, 'name', ctx.lang)}".strip()
          for e in ctx.db.scalars(select(Equipment).where(Equipment.id.in_(eids or [-1])))}
    parts = {p.id: _l(p, "name", ctx.lang) for p in ctx.db.scalars(select(EquipmentPart).where(EquipmentPart.id.in_(pids or [-1])))}
    cfg = app_settings.get_all(ctx.db)
    return [_task_row(ctx, t, teams, eq, parts, cfg) for t in tasks]


# ---------------- 工具 ----------------
def tool_search_tasks(ctx: Ctx, keyword: str = "", equipment: str = "", worker: str = "", team: str = "",
                      status: str = "any", kind: str = "", date_from: str = "", date_to: str = "",
                      overdue_only: bool = False, limit: int = 20) -> dict:
    q = _visible(ctx, select(Task).options(selectinload(Task.workers)))
    notes = []
    if equipment:
        es = _equipment_ids(ctx, equipment, 10)
        if not es:
            return {"total": 0, "items": [], "note": f"no equipment matches '{equipment}'"}
        q = q.where(Task.equipment_id.in_([e.id for e in es]))
    if worker:
        ws = _workers(ctx, worker, 10)
        if not ws:
            return {"total": 0, "items": [], "note": f"no person matches '{worker}'"}
        q = q.where(Task.workers.any(Worker.id.in_([w.id for w in ws])))
    if team:
        like = f"%{team.strip()}%"
        tids = [t.id for t in ctx.db.scalars(select(Team).where(or_(*[getattr(Team, f"name_{l}").ilike(like)
                                                                      for l in ("zh", "sr", "en")])))]
        q = q.where(Task.team_id.in_(tids or [-1]))
    if status == "open":
        q = q.where(Task.status.in_(OPEN))
    elif status == "done":
        q = q.where(Task.status == "done")
    elif status in ("not_started", "in_progress", "handed_over", "discarded"):
        q = q.where(Task.status == status)
    if kind in KIND_NAMES:
        q = q.where(Task.kind == kind)
    if (d := _date(date_from)):
        q = q.where(Task.shift_date >= d)
    if (d := _date(date_to)):
        q = q.where(Task.shift_date <= d)
    if keyword:
        like = f"%{keyword.strip()}%"
        q = q.where(or_(*[getattr(Task, f"{p}_{l}").ilike(like) for p in ("content", "leftover")
                          for l in ("zh", "sr", "en")]))
    if overdue_only:
        from .task_service import overdue_clause

        q = q.where(overdue_clause(ctx.db, utcnow()))
    total = ctx.db.scalar(select(func.count()).select_from(q.subquery()))
    tasks = list(ctx.db.scalars(q.order_by(Task.shift_date.desc(), Task.id.desc()).limit(max(1, min(int(limit or 20), 40)))))
    if total > len(tasks):
        notes.append(f"showing newest {len(tasks)} of {total}")
    return {"total": total, "items": _rows(ctx, tasks), **({"note": "; ".join(notes)} if notes else {})}


def tool_equipment_history(ctx: Ctx, equipment: str, days: int = 180) -> dict:
    es = _equipment_ids(ctx, equipment, 3)
    if not es:
        return {"note": f"no equipment matches '{equipment}'"}
    since = ctx.now.date() - timedelta(days=max(7, min(int(days or 180), 1095)))
    out = []
    for e in es:
        base = _visible(ctx, select(Task).options(selectinload(Task.workers))).where(
            Task.equipment_id == e.id, Task.shift_date >= since, Task.status != "handed_over")
        tasks = list(ctx.db.scalars(base.order_by(Task.shift_date.desc(), Task.id.desc())))
        by_kind = {}
        for t in tasks:
            by_kind[t.kind] = by_kind.get(t.kind, 0) + 1
        faults = [t for t in tasks if t.kind == "fault"]
        part_counts = {}
        for t in faults:
            if t.equipment_part_id:
                part_counts[t.equipment_part_id] = part_counts.get(t.equipment_part_id, 0) + 1
        part_rows = list(ctx.db.scalars(select(EquipmentPart).where(EquipmentPart.equipment_id == e.id)
                                        .order_by(EquipmentPart.sort_order, EquipmentPart.id)))
        parts = {p.id: _l(p, "name", ctx.lang) for p in part_rows}
        docs = [d.title for d in ctx.db.scalars(select(EquipmentDoc).where(
            EquipmentDoc.equipment_id == e.id, EquipmentDoc.is_active.is_(True)))]
        out.append({
            "code": e.code, "name": _l(e, "name", ctx.lang), "area": _l(e, "area", ctx.lang), "model": e.model,
            "active": e.is_active, "since": since.isoformat(), "tasks_total": len(tasks), "by_kind": by_kind,
            "open": sum(t.status in OPEN for t in tasks), "faults": len(faults),
            "faults_last_30_days": sum(t.shift_date >= ctx.now.date() - timedelta(days=30) for t in faults),
            "faults_by_part": {parts.get(k, str(k)): v for k, v in part_counts.items()},
            "parts": [{"name": parts[p.id], "model": p.model, "manufacturer": p.manufacturer} for p in part_rows if p.is_active][:60],
            "parts": list(parts.values()), "documents": docs,
            "recent": _rows(ctx, tasks[:15]),
        })
    return {"equipment": out}


def tool_worker_work(ctx: Ctx, worker: str, date_from: str = "", date_to: str = "") -> dict:
    ws = _workers(ctx, worker, 3)
    if not ws:
        return {"note": f"no person matches '{worker}'"}
    d1 = _date(date_from) or ctx.now.date().replace(day=1)
    d2 = _date(date_to) or ctx.now.date()
    out = []
    for w in ws:
        q = _visible(ctx, select(Task).options(selectinload(Task.workers))).where(
            Task.workers.any(Worker.id == w.id), Task.shift_date >= d1, Task.shift_date <= d2)
        tasks = list(ctx.db.scalars(q.order_by(Task.shift_date.desc(), Task.id.desc())))
        periods = work_periods.load(ctx.db, [t.id for t in tasks])
        hours = sum(h for t in tasks if (h := work_periods.person_hours(t, periods.get(t.id, {}).get(w.id))) is not None)
        by_kind = {}
        for t in tasks:
            by_kind[t.kind] = by_kind.get(t.kind, 0) + 1
        out.append({"name": w.name, "team": _team_names(ctx).get(w.team_id, "-"), "from": d1.isoformat(),
                    "to": d2.isoformat(), "tasks": len(tasks), "done": sum(t.status == "done" for t in tasks),
                    "as_lead": sum(t.lead_worker_id == w.id for t in tasks), "hours": round(hours, 1),
                    "by_kind": by_kind, "items": _rows(ctx, tasks[:25])})
    return {"people": out}


def _busy(ctx: Ctx, ids: set[int]) -> dict[int, str]:
    rows = ctx.db.scalars(select(Task).options(selectinload(Task.workers)).where(
        Task.status.in_(OPEN), Task.shift_date >= ctx.now.date() - timedelta(days=1),
        Task.workers.any(Worker.id.in_(ids or [-1]))))
    out = {}
    for t in rows:
        for w in t.workers:
            if w.id in ids:
                if t.status == "in_progress" and t.end_at is None:
                    out[w.id] = "busy"
                else:
                    out.setdefault(w.id, "assigned")
    return out


def tool_on_duty(ctx: Ctx, which: str = "current") -> dict:
    d, k = ctx.sched.shift_at(ctx.now)
    if which == "next":
        d, k = ctx.sched.next_shift(d, k)
    pres = roster.on_duty(ctx.db, ctx.sched, d, k, ctx.dept, ctx.now if which != "next" else None)
    workers = {w.id: w for w in ctx.db.scalars(select(Worker).where(Worker.id.in_(list(pres) or [-1])))}
    busy = _busy(ctx, set(pres))
    teams = _team_names(ctx)
    people = [{"name": workers[i].name, "team": teams.get(p.team_id, "-"), "status": busy.get(i, "idle")}
              for i, p in pres.items() if i in workers]
    people.sort(key=lambda r: (r["team"], r["name"]))
    return {"shift_date": d.isoformat(), "shift": k, "on_duty": len(people),
            "busy": sum(r["status"] == "busy" for r in people), "people": people}


def tool_search_documents(ctx: Ctx, query: str, equipment: str = "") -> dict:
    if equipment:
        ids = [e.id for e in _equipment_ids(ctx, equipment, 10)]
        if not ids:
            return {"note": f"no equipment matches '{equipment}'"}
    else:
        ids = list(ctx.db.scalars(select(Equipment.id).where(
            or_(Equipment.department_id == ctx.dept, Equipment.department_id.is_(None)))))
    hits = knowledge.search(ctx.db, query, ids, limit=5)
    names = {e.id: f"{e.code} {_l(e, 'name', ctx.lang)}" for e in ctx.db.scalars(
        select(Equipment).where(Equipment.id.in_({h["equipment_id"] for h in hits} or {-1})))}
    for h in hits:
        h["equipment"] = names.get(h.pop("equipment_id"))
    return {"results": hits} if hits else {"results": [], "note": "nothing found in the uploaded documents"}


def tool_recommend_workers(ctx: Ctx, equipment: str = "", kind: str = "", description: str = "") -> dict:
    d, k = ctx.sched.shift_at(ctx.now)
    ids = set(roster.on_duty(ctx.db, ctx.sched, d, k, ctx.dept, ctx.now))
    eq = _equipment_ids(ctx, equipment, 1) if equipment else []
    recs = dispatch.recommend(ctx.db, ids, today=ctx.now.date(), equipment_id=eq[0].id if eq else None,
                              kind=kind if kind in KIND_NAMES else None, text=description)
    teams = _team_names(ctx)
    for r in recs:
        r["team"] = teams.get(r.pop("team_id"), "-")
        r.pop("worker_id")
    return {"shift_date": d.isoformat(), "shift": k,
            "equipment": f"{eq[0].code} {_l(eq[0], 'name', ctx.lang)}" if eq else None,
            "candidates_on_duty": len(ids), "ranking": recs,
            "how": "score from the last 365 days: same part ×3, same equipment ×2, similar content ×2, same kind, "
                   "minus busy now / already assigned"}


def tool_search_spares(ctx: Ctx, keyword: str) -> dict:
    if not ctx.who.has("spare.view"):
        return {"note": "this user has no permission to see spare parts"}
    like = f"%{keyword.strip()}%"
    q = select(SparePart).where(SparePart.is_active.is_(True), or_(
        SparePart.code.ilike(like), SparePart.model.ilike(like), SparePart.manufacturer.ilike(like),
        *[getattr(SparePart, f"name_{l}").ilike(like) for l in ("zh", "sr", "en")]))
    if ctx.who.scope("spare.view") != "all" or ctx.dept is not None:
        q = q.where(SparePart.department_id == ctx.dept)
    spares = list(ctx.db.scalars(q.limit(15)))
    bal = {}
    for b in ctx.db.scalars(select(SpareBalance).where(SpareBalance.spare_id.in_([s.id for s in spares] or [-1]))):
        bal.setdefault(b.spare_id, []).append({"location": b.location, "quantity": float(b.quantity),
                                               "reserved": float(b.reserved_qty)})
    return {"items": [{"code": s.code, "name": _l(s, "name", ctx.lang), "model": s.model, "unit": s.unit,
                       "manufacturer": s.manufacturer, "minimum": float(s.minimum_qty),
                       "stock": bal.get(s.id, []), "total": sum(b["quantity"] for b in bal.get(s.id, []))}
                      for s in spares]}


TOOLS = {
    "search_tasks": tool_search_tasks, "equipment_history": tool_equipment_history,
    "worker_work": tool_worker_work, "on_duty": tool_on_duty, "search_documents": tool_search_documents,
    "recommend_workers": tool_recommend_workers, "search_spares": tool_search_spares,
}


def _fn(name, desc, props, required=()):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(required)}}}


S = {"type": "string"}
TOOL_SPECS = [
    _fn("search_tasks", "Search work records (tasks) the user can see. Use for questions about open / unfinished "
        "work, overdue tasks, what was done on a date, tasks of a team, tasks mentioning something. A task chain "
        "handed over between shifts appears as several records (status handed_over for earlier ones).",
        {"keyword": S | {"description": "text that must appear in the task content (one short word or code)"},
         "equipment": S | {"description": "equipment code or name"},
         "worker": S | {"description": "person's name (part of it is fine)"},
         "team": S | {"description": "team name, e.g. 1班"},
         "status": {"type": "string", "enum": ["any", "open", "done", "not_started", "in_progress", "handed_over", "discarded"]},
         "kind": {"type": "string", "enum": ["", "fault", "maintenance", "inspection", "other"]},
         "date_from": S | {"description": "YYYY-MM-DD (shift date)"}, "date_to": S | {"description": "YYYY-MM-DD"},
         "overdue_only": {"type": "boolean"}, "limit": {"type": "integer", "description": "max 40"}}),
    _fn("equipment_history", "History of one piece of equipment: fault counts, faults by part, recent tasks, "
        "uploaded documents. Use for 'recent faults of X', 'how often does X break'.",
        {"equipment": S | {"description": "equipment code or name"}, "days": {"type": "integer"}}, ["equipment"]),
    _fn("worker_work", "What one person did in a period: number of tasks, hours, by kind, task list. "
        "Default period is this month.",
        {"worker": S, "date_from": S, "date_to": S}, ["worker"]),
    _fn("on_duty", "Who is on duty now (or in the next shift) in the user's workshop and whether each is busy, "
        "assigned or idle.", {"which": {"type": "string", "enum": ["current", "next"]}}),
    _fn("search_documents", "Search the text of uploaded equipment documents (manuals, specifications). "
        "Use for technical questions: parameters, fault codes, wiring, maintenance procedures.",
        {"query": S | {"description": "a few keywords, e.g. 'overcurrent fault code' or '过流 故障代码'"},
         "equipment": S | {"description": "optional equipment code or name"}}, ["query"]),
    _fn("recommend_workers", "Rank the people on duty now by how suitable they are for a job, from history "
        "(who fixed this equipment / similar problems, average time) and whether they are busy.",
        {"equipment": S, "kind": {"type": "string", "enum": ["", "fault", "maintenance", "inspection", "other"]},
         "description": S | {"description": "the job / fault description"}}),
    _fn("search_spares", "Spare parts in stock: code, model, quantity by location.",
        {"keyword": S | {"description": "name, code or model"}}, ["keyword"]),
]

SYSTEM = """You are the assistant of a work-record system in a mineral processing plant (maintenance electricians working in shifts). You answer questions from {user_desc}.

Facts:
- Now (plant local time): {now}; today is {today} ({weekday}); current shift: {shift_date} {shift}. Shifts: night = previous day 23:00 to 07:00 and belongs to the day it ends; day 07:00-15:00; middle 15:00-23:00.
- Workshop: {dept}.
- Task kinds: fault = fault repair, maintenance = planned maintenance, inspection, other. Status: not_started, in_progress, done, handed_over (passed to the next shift, the work continues in a newer record), discarded.

Rules:
1. Get facts ONLY by calling the tools. Never invent tasks, numbers, names or dates. If the tools return nothing, say so plainly.
2. The tools only return data this user may see; don't speculate about other data.
3. Answer in {lang_name}. Serbian must be in Latin script. Keep people's names, equipment codes and numbers exactly as given.
4. Be short and practical: first the direct answer, then the key details as a short list. No long introductions.
5. When you mention a specific task, add its reference like [#123] (the task id) so the user can open it.
6. For "who should do it" questions, use recommend_workers and explain the reason in plain words (how many times they fixed it, average time, busy or not). This is only a suggestion; the team leader decides.
7. For technical questions, search the documents first; quote the page if given. If documents have nothing, you may give general engineering advice but say clearly that it is general advice, not from the plant's documents.
8. Relative dates ("this week", "last month") are calendar periods; weeks start on Monday."""


def _system(ctx: Ctx) -> str:
    d, k = ctx.sched.shift_at(ctx.now)
    dept = ctx.db.get(Department, ctx.dept) if ctx.dept else None
    worker = ctx.db.get(Worker, ctx.user.worker_id) if ctx.user.worker_id else None
    desc = "the system administrator" if ctx.who.is_admin else f"{worker.name if worker else ctx.user.username}"
    return SYSTEM.format(user_desc=desc, now=ctx.now.strftime("%Y-%m-%d %H:%M"), today=ctx.now.date().isoformat(),
                         weekday=ctx.now.strftime("%A"), shift_date=d.isoformat(), shift=SHIFT_NAMES.get(k, k),
                         dept=_l(dept, "name", ctx.lang) if dept else "-", lang_name=LANG_NAME[ctx.lang])


def run_tool(ctx: Ctx, name: str, raw_args: str) -> str:
    fn = TOOLS.get(name)
    try:
        args = json.loads(raw_args or "{}")
        if not isinstance(args, dict):
            raise ValueError
    except ValueError:
        return json.dumps({"error": "arguments must be a JSON object"})
    ctx.used.append({"name": name, "args": args})
    if fn is None:
        return json.dumps({"error": f"unknown tool {name}"})
    params = inspect.signature(fn).parameters
    unknown = sorted(k for k in args if k not in params or k == "ctx")
    try:  # 模型偶尔编出不存在的参数：去掉、告诉它，不让整次查询失败
        result = fn(ctx, **{k: v for k, v in args.items() if v is not None and k not in unknown})
        if unknown and isinstance(result, dict):
            result["ignored_arguments"] = unknown
    except TypeError as e:
        return json.dumps({"error": f"bad arguments: {e}"})
    except Exception:  # 查询出错不要让整次问答失败
        log.exception("tool %s failed", name)
        ctx.db.rollback()
        return json.dumps({"error": "query failed"})
    text = json.dumps(result, ensure_ascii=False, default=str)
    return text if len(text) <= RESULT_CHARS else text[:RESULT_CHARS] + '…"(truncated)'


def _post(client: httpx.Client, cfg, body: dict) -> dict:
    url = cfg.base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {cfg.api_key}"}
    last = None
    for attempt in range(2):
        if attempt:
            time.sleep(2)
        try:
            r = client.post(url, json=body, headers=headers, timeout=CALL_TIMEOUT)
        except httpx.HTTPError as e:
            last = f"network: {e}"
            continue
        if r.status_code == 429 or r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            continue
        if r.status_code != 200:
            raise AssistantError(f"HTTP {r.status_code}: {r.text[:200]}")
        try:
            return r.json()
        except ValueError:
            last = "invalid response"
    raise AssistantError(f"AI not reachable: {last}")


def ask(ctx: Ctx, question: str, history: list[dict]) -> tuple[str, int]:
    """问一个问题，返回 (回答, 用掉的 token 数)。history = 之前几轮 [{role: user|assistant, content}]。"""
    cfg = llm_config.current()
    if not cfg.configured:
        raise AssistantError("AI API not configured")
    messages = [{"role": "system", "content": _system(ctx)}]
    for m in history[-HISTORY_TURNS * 2:]:
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str):
            messages.append({"role": m["role"], "content": m["content"][:2000]})
    messages.append({"role": "user", "content": question})
    tokens = 0
    with translation_service.client_factory() as client:
        for rnd in range(MAX_ROUNDS):
            last = rnd == MAX_ROUNDS - 1
            body = {"model": cfg.translate_model, "messages": messages, "stream": False, "temperature": 0.2,
                    "tools": TOOL_SPECS, "tool_choice": "none" if last else "auto", **cfg.extra_body}
            j = _post(client, cfg, body)
            tokens += int((j.get("usage") or {}).get("total_tokens") or 0)
            try:
                msg = j["choices"][0]["message"]
            except (KeyError, IndexError, TypeError) as e:
                raise AssistantError("unexpected AI response") from e
            calls = msg.get("tool_calls") or []
            if not calls:
                answer = (msg.get("content") or "").strip()
                if not answer:
                    raise AssistantError("empty answer")
                if ctx.lang == "sr":
                    from .translator import to_latin

                    answer = to_latin(answer)
                return answer, tokens
            messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls[:4]})
            for c in calls[:4]:
                f = c.get("function") or {}
                messages.append({"role": "tool", "tool_call_id": c.get("id"),
                                 "content": run_tool(ctx, f.get("name", ""), f.get("arguments", "{}"))})
    raise AssistantError("no answer")

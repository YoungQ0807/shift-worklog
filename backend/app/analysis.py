"""AI 工作量分析。

数字全部由程序算好（build_stats），模型只拿到统计结果和少量任务摘要，负责写分析报告。
这样报告里的每个数字都能在页面上的统计表里核对。
"""

import json
import logging
import statistics
import threading
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import attendance_service as att, work_periods
from . import ai_terms, app_settings, llm_config, outbound, overtime_service, planning_service, translation_service
from .analysis_html import KINDS, LABELS, PRIORITIES
from .db import SessionLocal
from .models import AiReport, Task, TaskHandover, Team, Worker, utcnow
from .pseudonym import Pseudonyms
from .schedule_service import load_schedule
from .translator import to_latin

log = logging.getLogger("analysis")
OPEN = ("not_started", "in_progress")
SAMPLES_PER_PERSON = 6
ANALYSIS_TIMEOUT = 240.0


def _aware(d: datetime | None) -> datetime | None:
    if d is not None and d.tzinfo is None:
        return d.replace(tzinfo=timezone.utc)
    return d


def _hours(t: Task) -> float | None:
    if t.start_at and t.end_at:
        return round((_aware(t.end_at) - _aware(t.start_at)).total_seconds() / 3600, 2)
    return None


def _text(t: Task, lang: str) -> str:
    src = getattr(t, f"content_{t.source_lang}") or ""
    return (getattr(t, f"content_{lang}") or src).replace("\n", " ")[:80]


def build_stats(db: Session, start: date, end: date, team_id: int | None, lang: str,
                dept_id: int | None = None) -> dict:
    """按人、按班组汇总。按班次日期筛选，每日任务工时按任务计一次。
    个人工时按单独设置的时段计算，未设置时按整段计算。同一人多项任务重叠的时间只计一次。
    没选班组时：dept_id 给了就只算这个车间。"""
    tq = select(Team)
    if dept_id is not None and not team_id:
        tq = tq.where(Team.department_id == dept_id)
    teams = {t.id: t for t in db.scalars(tq)}
    tname = lambda tid: getattr(teams[tid], f"name_{lang}") if tid in teams else "-"
    now = utcnow()
    cfg_overdue = app_settings.get_all(db)

    q = select(Task).options(selectinload(Task.workers)).where(Task.shift_date >= start, Task.shift_date <= end)
    if team_id:
        q = q.where(Task.team_id == team_id)
    elif dept_id is not None:
        q = q.where(Task.team_id.in_(set(teams)))
    tasks = list(db.scalars(q))

    wq = select(Worker).where(Worker.is_active.is_(True))
    if team_id:
        wq = wq.where(Worker.team_id == team_id)
    elif dept_id is not None:
        wq = wq.where(Worker.department_id == dept_id)
    workers = {w.id: w for w in db.scalars(wq)}
    tasks_by_worker = defaultdict(list)
    tasks_by_team = defaultdict(list)
    for t in tasks:
        tasks_by_team[t.team_id].append(t)
        for w in t.workers:
            tasks_by_worker[w.id].append(t)
            workers.setdefault(w.id, w)  # 来帮忙的其他班组员工也算
    roster = list(workers.values())
    sched = load_schedule(db)
    eff = att.effective(db, roster, start, end, sched)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    daily = {day: dict(date=day.isoformat(), tasks=0, done=0, task_hours=0, overtime_hours=0)
             for day in days}
    kinds = dict.fromkeys(KINDS, 0)
    for task in tasks:
        day = daily[task.shift_date]
        day["tasks"] += 1
        day["done"] += task.status == "done"
        day["task_hours"] += _hours(task) or 0
        kinds[task.kind if task.kind in kinds else "other"] += 1
    ot_hours = defaultdict(float)
    for entry in overtime_service.expand(db, start, end, roster):
        ot_hours[entry.worker_id] += entry.hours
        daily[entry.day]["overtime_hours"] += entry.hours
    for day in daily.values():
        for key in ("task_hours", "overtime_hours"):
            day[key] = round(day[key], 2)
    planned = att.scheduled_counts(db, roster, start, end, sched)

    def overdue(t: Task) -> bool:
        return planning_service.is_overdue(t, now, cfg_overdue["overdue_hours"], cfg_overdue["overdue_handovers"])

    ids = [t.id for t in tasks]
    periods = work_periods.load(db, ids)
    people = []
    for w in sorted(workers.values(), key=lambda x: (x.team_id or 999, x.name)):
        mine = tasks_by_worker.get(w.id, ())
        row = eff[w.id]
        present = sum(1 for a in row.values() if a.status == "present")
        hours = round(work_periods.person_total_hours(mine, w.id, periods), 1)
        people.append({
            "name": w.name,
            "team": tname(w.team_id),
            "scheduled_shifts": planned[w.id],
            "present_shifts": present,
            "leave": sum(1 for a in row.values() if a.status == "leave"),
            "sick": sum(1 for a in row.values() if a.status == "sick"),
            "absent": sum(1 for a in row.values() if a.status == "absent"),
            "cover_shifts_for_other_teams": sum(1 for a in row.values()
                                                if a.status == "present" and a.team_id and a.team_id != w.team_id),
            "tasks": len(mine),
            "lead_tasks": sum(1 for t in mine if t.lead_worker_id == w.id),  # 其中当带队人的
            "done": sum(1 for t in mine if t.status == "done"),
            "open": sum(1 for t in mine if t.status in OPEN),
            "handed_over": sum(1 for t in mine if t.status == "handed_over"),
            "discarded": sum(1 for t in mine if t.status == "discarded"),
            "task_hours": hours,
            "overtime_hours": round(ot_hours.get(w.id, 0), 2),  # 登记的加班时长（班次结束后）
            "hours_per_present_shift": round(hours / present, 2) if present else None,
            "open_overdue": sum(1 for t in mine if overdue(t)),
            "sample_tasks": [_text(t, lang) for t in sorted(mine, key=lambda t: t.created_at)[:SAMPLES_PER_PERSON]],
        })

    members_by_name = defaultdict(list)
    for p in people:
        members_by_name[p["team"]].append(p)
    hos = list(db.scalars(select(TaskHandover).where(
        TaskHandover.kind == "handover",
        TaskHandover.from_task_id.in_(ids) | TaskHandover.to_task_id.in_(ids)))) if ids else []
    handovers_out = Counter(h.from_team_id for h in hos)
    handovers_in = Counter(h.to_team_id for h in hos)
    team_rows = []
    for tid in sorted(tasks_by_team.keys() | ({team_id} if team_id else set(teams))):
        tt = tasks_by_team.get(tid, ())
        done_h = [h for t in tt if t.status == "done" and (h := _hours(t)) is not None]
        members = members_by_name.get(tname(tid), ())
        counts = [p["tasks"] for p in members]
        team_rows.append({
            "team": tname(tid),
            "kind": ("main" if teams[tid].is_main else "merged") if tid in teams else "",  # 主班组 / 合并显示的班组
            "tasks": len(tt),
            "by_status": {s: sum(1 for t in tt if t.status == s) for s in ("not_started", "in_progress", "done", "handed_over", "discarded")},
            "handovers_out": handovers_out[tid],
            "handovers_in": handovers_in[tid],
            "open_overdue": sum(1 for t in tt if overdue(t)),
            "max_handover_count": max((t.handover_count for t in tt), default=0),
            "avg_task_hours_done": round(statistics.mean(done_h), 2) if done_h else None,
            "tasks_without_workers": sum(1 for t in tt if not t.workers and t.status != "discarded"),
            "members": len(members),
            "tasks_per_member": {"min": min(counts), "median": statistics.median(counts), "max": max(counts)} if counts else None,
            "members_present_but_no_tasks": [p["name"] for p in members if p["present_shifts"] > 0 and p["tasks"] == 0],
        })

    return {
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": len(days)},
        "scope_team": tname(team_id) if team_id else None,
        "rules": {
            "shift_hours": 8,
            "task_hours": "Each worker’s hours use their recorded periods or the full task duration by default. Overlapping time counts once per worker.",
            "daily_task_hours": "end - start counted once per task, regardless of number of workers",
            "attendance": "default from the shift schedule; only leave/sick/absent/swaps are recorded explicitly",
            "overdue": ("open planned work: only after its inclusive planned end; "
                        f"ordinary work: older than {cfg_overdue['overdue_hours']} h since first entry or "
                        f"handed over >= {cfg_overdue['overdue_handovers']} times, or booked start reached"),
            "tasks_without_times": "Skip tasks with incomplete times for daily totals. Skip a worker’s task if any of their periods cannot be resolved.",
        },
        "totals": {
            "tasks": len(tasks),
            "with_hours": sum(1 for t in tasks if _hours(t) is not None),
            "people": len(people),
        },
        "daily": list(daily.values()),
        "kinds": kinds,
        "teams": team_rows,
        "people": people,
    }


LANG_NAME = {"zh": "简体中文", "sr": "srpski (latinica)", "en": "English"}

SYSTEM_PROMPT = """You are an experienced maintenance and production manager in a mineral processing plant (crushing, grinding, flotation, dewatering, conveying, power distribution). You review how work was distributed among shift teams and workers and write a clear, fair report for plant management.

Rules:
- Use ONLY the statistics provided. Quote the concrete numbers you rely on. Never invent data, names or events.
- The numbers are already computed; do not calculate new figures. Respect the counting rules given in "rules".
- Judge the arrangement of work (balance between people and teams, handovers, overdue items, unassigned tasks, attendance), not people's character. Be constructive and specific.
- When the data is too thin to conclude (few tasks, many tasks without times, short period), say so explicitly instead of guessing.
- "overtime_hours" is registered overtime after the end of the person's shift (hours).
- "lead_tasks" counts tasks where the person was the designated team lead (they are also counted in "tasks").
- Daily totals count each task once. Each worker’s hours use their recorded periods or the full task duration by default. Overlapping time counts once per worker. Both people.task_hours and hours_per_present_shift use this rule.
- Never say a threshold or condition was reached (e.g. the overdue rules) unless the statistics show it; "max_handover_count" gives the highest handover count per team.
{names_rule}
- Return only a JSON object, with no Markdown or HTML. Write all prose in {lang_name}. Use these keys:
  "summary": a string of 1–2 sentences.
  "points": 3–6 objects with "level" ("good", "warn" or "bad") and "text" (string).
  "attention": 0–8 objects with "who" (a PERSON code from people or a team name exactly as in the statistics), "kind" ("person" or "team") and "reason" (string with evidence numbers).
  "recommendations": 2–6 objects with "priority" ("high", "medium" or "low") and "text" (string). Make them concrete and actionable.
  "limitations": 0–4 strings.
  Keep each string at most 600 characters. Each problem must give its evidence numbers.
  JSON shape: {"summary":"…","points":[{"level":"good","text":"…"}],"attention":[{"who":"PERSON_01","kind":"person","reason":"…"}],"recommendations":[{"priority":"high","text":"…"}],"limitations":["…"]}"""


def parse_report(text: str) -> dict:
    """Validate the JSON response and retain only fields used in the report."""
    payload = json.loads(text)

    def clean(value):
        if isinstance(value, str):
            # PostgreSQL JSON rejects null characters and unpaired surrogates.
            return value.replace("\x00", "").encode("utf-8", "replace").decode().strip()[:600].rstrip()
        return ""

    if not isinstance(payload, dict) or not (summary := clean(payload.get("summary"))):
        raise ValueError("missing report summary")

    def items(key, limit, fields=None, enums=None):
        source = payload.get(key)
        if not isinstance(source, list):
            return []
        result = []
        for item in source:
            if fields is None:
                entry = clean(item)
                if not entry:
                    continue
            else:
                if not isinstance(item, dict):
                    continue
                entry = {field: clean(item.get(field)) for field in fields}
                if not all(entry.values()) or any(entry[field] not in allowed for field, allowed in enums.items()):
                    continue
            result.append(entry)
            if len(result) == limit:
                break
        return result

    return {
        "summary": summary,
        "points": items("points", 6, ("level", "text"), {"level": ("good", "warn", "bad")}),
        "attention": items("attention", 8, ("who", "kind", "reason"), {"kind": ("person", "team")}),
        "recommendations": items("recommendations", 6, ("priority", "text"),
                                 {"priority": PRIORITIES}),
        "limitations": items("limitations", 4),
    }


def restore_report(report: dict, ps: Pseudonyms, masked: dict, lang: str) -> dict:
    people = {p["name"] for p in masked["people"]}
    teams = {t["team"] for t in masked["teams"]}

    def restore(value):
        text = ps.restore(value, lang)
        return to_latin(text) if lang == "sr" else text

    return {
        "summary": restore(report["summary"]),
        "points": [{k: restore(v) for k, v in item.items()} for item in report["points"]],
        "attention": [{k: restore(v) for k, v in item.items()} for item in report["attention"]
                      if item["who"] in (people if item["kind"] == "person" else teams)],
        "recommendations": [{k: restore(v) for k, v in item.items()}
                            for item in sorted(report["recommendations"],
                                               key=lambda x: PRIORITIES.index(x["priority"]))],
        "limitations": [restore(text) for text in report["limitations"]],
    }


def render_markdown(report: dict, lang: str) -> str:
    labels = LABELS[lang]
    return "\n\n".join([
        f"## {labels['summary']}\n\n{report['summary']}",
        *[f"## {labels[key]}\n\n" + "\n".join(f"- {text}" for text in entries)
          for key, entries in (
              ("points", [f"**{labels[i['level']]}** · {i['text']}" for i in report["points"]]),
              ("attention", [f"**{i['who']}** ({labels[i['kind']]}) · {i['reason']}" for i in report["attention"]]),
              ("recommendations", [f"**{labels[i['priority']]}** · {i['text']}" for i in report["recommendations"]]),
              ("limitations", report["limitations"]),
          ) if entries],
    ])


def mask_stats(stats: dict, roster: list[str]) -> tuple[dict, Pseudonyms]:
    """发给模型的那份统计：人名换成代号（人员表、「在岗但没有任务」名单、任务内容里出现的名册人名）。
    本地存的 stats 不变（页面上照样显示真名）。"""
    ps = Pseudonyms(roster)
    people = [p | {"name": ps.code(p["name"]), "team": ps.text(p["team"]), "sample_tasks": [ps.text(x) for x in p["sample_tasks"]]}
              for p in stats["people"]]
    teams = [t | {"team": ps.text(t["team"]), "members_present_but_no_tasks": [ps.code(n) for n in t["members_present_but_no_tasks"]]}
             for t in stats["teams"]]
    return stats | {"people": people, "teams": teams,
                    "scope_team": ps.text(stats["scope_team"])}, ps


NAMES_MASKED = ("- For privacy, people are identified only by codes such as PERSON_01 (also inside task texts). "
                "Always use the code exactly as given; never guess, invent or translate real names.")
NAMES_REAL = ("- People are identified by their real names. Copy every name exactly as written in the statistics "
              "(also Chinese names in a Serbian or English report); never translate, transliterate or invent names.")
REPORT_KIND = {
    "daily": "This is the DAILY report for one shift day. Focus on what happened that day: open and overdue work, "
             "unassigned tasks, handovers and anything the next shifts must know.",
    "weekly": "This is the WEEKLY report. Summarise the week and point out trends between days, teams and people.",
    "monthly": "This is the MONTHLY report. Summarise the month for plant management: balance of work, recurring "
               "problems and concrete improvements.",
}
# 发给 AI 前要不要把人名换成代号（app_settings；用户 2026-12-15：「全部使用真名，不用隐去，以后有必要再说」→ 默认不隐去）
MASK_NAMES_KEY = "ai_mask_names"


def mask_names(db) -> bool:
    from .models import AppSetting

    row = db.get(AppSetting, MASK_NAMES_KEY)
    return row.value if row is not None and isinstance(row.value, bool) else False


def build_messages(stats: dict, lang: str, *, masked: bool = True, kind: str = "manual") -> list[dict]:
    system = (SYSTEM_PROMPT.replace("{lang_name}", LANG_NAME[lang])
              .replace("{names_rule}", NAMES_MASKED if masked else NAMES_REAL))
    if not masked:
        system = (system.replace("a PERSON code from people", "a person's name exactly as in people")
                  .replace('"who":"PERSON_01"', '"who":"<name>"'))
    hint = REPORT_KIND.get(kind)
    return [
        {"role": "system", "content": system + ai_terms.rule(lang)},
        {"role": "user", "content": (hint + "\n\n" if hint else "") + "Statistics (JSON):\n" + json.dumps(stats, ensure_ascii=False)},
    ]


def real_names(report: dict, roster: list[str], lang: str) -> dict:
    """不隐去人名时：塞语 / 英语报告里中文名后面加拼音（和隐去时换回真名的写法一样），塞语转拉丁字母。"""
    from .pseudonym import _CJK, display_name
    import re

    names = sorted({n.strip() for n in roster if len(n.strip()) >= 2 and _CJK.search(n)}, key=len, reverse=True)
    pat = re.compile("(?:" + "|".join(re.escape(n) for n in names) + r")(?!\s*\()") if names and lang != "zh" else None

    def fix(value: str) -> str:
        text = pat.sub(lambda m: display_name(m.group(0), lang), value) if pat else value
        return to_latin(text) if lang == "sr" else text

    return {
        "summary": fix(report["summary"]),
        "points": [{k: fix(v) for k, v in item.items()} for item in report["points"]],
        "attention": [item | {"reason": fix(item["reason"]), "who": fix(item["who"])} for item in report["attention"]],
        "recommendations": [{k: fix(v) for k, v in item.items()}
                            for item in sorted(report["recommendations"], key=lambda x: PRIORITIES.index(x["priority"]))],
        "limitations": [fix(text) for text in report["limitations"]],
    }


class AnalysisError(Exception):
    pass


def call_model(messages: list[dict], parse=parse_report, *, feature: str, attempts=2,
               cfg: llm_config.LLMConfig | None = None, timeout=ANALYSIS_TIMEOUT) -> tuple[dict, dict, str]:
    """调用分析模型，返回 (报告内容, token 用量, 模型名)。网络错误、5xx、429、无效 JSON 默认重试 1 次。"""
    cfg = cfg or llm_config.current()
    if not cfg.configured:
        raise AnalysisError("AI API not configured")
    model, extra = cfg.use(feature)
    body = {"model": model, "messages": messages, "stream": False, "response_format": {"type": "json_object"}, **extra}
    hide = outbound.redactor(cfg.base_url)
    if hide:
        body = hide.body(body)
    headers = {"Authorization": f"Bearer {cfg.api_key}"}
    url = cfg.base_url.rstrip("/") + "/chat/completions"
    last = None
    with translation_service.client_factory() as client:
        for attempt in range(attempts):
            if attempt:
                time.sleep(3)
            try:
                r = client.post(url, json=body, headers=headers, timeout=timeout)
            except httpx.HTTPError as e:
                last = f"network: {llm_config.error_text(cfg, e)}"
                continue
            if r.status_code == 429 or r.status_code >= 500:
                last = f"HTTP {r.status_code}: {llm_config.error_text(cfg, r.text, 200)}"
                continue
            if r.status_code != 200:
                raise AnalysisError(f"HTTP {r.status_code}: {llm_config.error_text(cfg, r.text, 300)}")
            try:
                j = r.json()
                content = j["choices"][0]["message"]["content"]
                report = parse(hide.restore(content) if hide else content)
            except (ValueError, KeyError, IndexError, TypeError, RecursionError):
                last = "invalid JSON report or missing summary"
                continue
            usage = j.get("usage")
            usage = {k: v for k, v in usage.items() if isinstance(v, (int, float))} if isinstance(usage, dict) else {}
            return report, usage, model
    raise AnalysisError(f"failed after {attempts} tries: {last}")


def run_report(report_id: int) -> None:
    """后台执行：算统计 → 调模型 → 存报告。"""
    with SessionLocal() as db:
        rep = db.get(AiReport, report_id)
        if rep is None or rep.status not in ("pending", "failed"):
            return
        rep.status = "running"
        db.commit()
        try:
            stats = build_stats(db, rep.start, rep.end, rep.team_id, rep.lang, rep.department_id)
            rep.stats = stats
            db.commit()
            if stats["totals"]["tasks"] == 0:
                raise AnalysisError("no tasks in the selected period")
            roster = list(db.scalars(select(Worker.name)))
            if mask_names(db):
                masked, ps = mask_stats(stats, roster)  # 发出去的只有代号，不带真名（pseudonym.py）
                report, usage, model = call_model(build_messages(masked, rep.lang, kind=rep.kind), feature="analysis")
                rep.report_json = restore_report(report, ps, masked, rep.lang)
            else:
                report, usage, model = call_model(build_messages(stats, rep.lang, masked=False, kind=rep.kind), feature="analysis")
                people = {p["name"] for p in stats["people"]}
                teams = {t["team"] for t in stats["teams"]}
                report["attention"] = [a for a in report["attention"]
                                       if a["who"] in (people if a["kind"] == "person" else teams)]
                rep.report_json = real_names(report, roster, rep.lang)
            rep.report_json = ai_terms.report(rep.report_json, rep.lang)
            rep.report_md = render_markdown(rep.report_json, rep.lang)
            rep.usage, rep.model = usage, model
            rep.status = "done"
        except Exception as e:  # noqa: BLE001  记录任何失败原因，页面上显示
            log.warning("analysis %s failed: %s", report_id, e)
            rep.status = "failed"
            rep.error = str(e)[:1000]
        rep.finished_at = utcnow()
        db.commit()
        if rep.kind != "manual":
            from . import report_schedule

            report_schedule.after_run(db, rep)  # 定期报表：发到飞书（开了的话）
            db.commit()


def start_in_background(report_id: int) -> None:
    threading.Thread(target=run_report, args=(report_id,), daemon=True, name=f"analysis-{report_id}").start()

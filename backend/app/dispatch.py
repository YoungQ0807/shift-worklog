"""辅助派工：这件活谁合适（用户 2026-12-15）。

全部由程序按历史数据算（不调用 AI，没有额外负担）；历史越多越准，每完成一条任务都自动算进去：
  - 修过这台设备 / 这个部件几次，类似的活（内容相近）做过几次，同类型的活做过几次
  - 这台设备上平均每次用多久（按人算的工时）、最近一次是哪天
  - 现在忙不忙：有进行中的任务 = 忙碌，有安排了没开始的 = 已安排
只在「这个班次在岗的人」里推荐（统一规则 app/roster.py），所以推荐的人都能直接分配。
"""

import re
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from . import work_periods
from .models import Task, Worker
from .task_service import OPEN

HISTORY_DAYS = 365
DONE = ("done", "handed_over", "in_progress")


def _bigrams(text: str) -> set[str]:
    s = re.sub(r"[^0-9a-z一-鿿À-ɏ]+", "", (text or "").lower())
    return {s[i:i + 2] for i in range(len(s) - 1)}


def similarity(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def _task_grams(t: Task) -> list[set[str]]:
    return [g for lang in ("zh", "sr", "en") if (g := _bigrams(getattr(t, f"content_{lang}") or ""))]


def recommend(db: Session, candidate_ids: set[int], *, today: date, equipment_id: int | None = None,
              part_id: int | None = None, kind: str | None = None, text: str = "",
              exclude_task_id: int | None = None, limit: int = 8) -> list[dict]:
    """在 candidate_ids 里按合适程度排序。返回 [{worker_id, name, team_id, score, equipment, part, similar,
    kind, avg_hours, last_date, busy, assigned, total}]。"""
    if not candidate_ids:
        return []
    workers = {w.id: w for w in db.scalars(select(Worker).where(Worker.id.in_(candidate_ids)))}
    since = today - timedelta(days=HISTORY_DAYS)
    rows = db.scalars(
        select(Task).options(selectinload(Task.workers))
        .where(Task.shift_date >= since, Task.workers.any(Worker.id.in_(candidate_ids)))
    ).all()
    query_grams = _bigrams(text)
    periods = work_periods.load(db, [t.id for t in rows if t.equipment_id == equipment_id and equipment_id])
    stat = {wid: defaultdict(float) for wid in workers}
    last = {}
    eq_hours = defaultdict(list)
    for t in rows:
        if t.id == exclude_task_id:
            continue
        members = [w.id for w in t.workers if w.id in stat]
        if not members:
            continue
        if t.status in OPEN and t.shift_date >= today - timedelta(days=1):
            for wid in members:
                if t.status == "in_progress" and t.end_at is None:
                    stat[wid]["busy"] = 1
                else:
                    stat[wid]["assigned"] += 1
        if t.status not in DONE:
            continue
        same_eq = equipment_id is not None and t.equipment_id == equipment_id
        same_part = part_id is not None and t.equipment_part_id == part_id
        sim = max((similarity(query_grams, g) for g in _task_grams(t)), default=0) if query_grams else 0
        for wid in members:
            s = stat[wid]
            s["total"] += 1
            if same_eq:
                s["equipment"] += 1
                h = work_periods.person_hours(t, periods.get(t.id, {}).get(wid))
                if h is not None and t.status != "in_progress":
                    eq_hours[wid].append(h)
            if same_part:
                s["part"] += 1
            if sim >= 0.5:
                s["similar"] += 1
            if kind and t.kind == kind:
                s["kind"] += 1
            if same_eq or same_part or sim >= 0.5:
                last[wid] = max(last.get(wid, t.shift_date), t.shift_date)
    out = []
    for wid, w in workers.items():
        s = stat[wid]
        score = (3 * s["part"] + 2 * s["equipment"] + 2 * s["similar"] + 0.3 * min(s["kind"], 20)
                 + 0.05 * min(s["total"], 100) - (3 if s["busy"] else 0) - min(s["assigned"], 3))
        hours = eq_hours.get(wid)
        out.append({
            "worker_id": wid, "name": w.name, "team_id": w.team_id, "score": round(score, 2),
            "equipment": int(s["equipment"]), "part": int(s["part"]), "similar": int(s["similar"]),
            "kind": int(s["kind"]), "total": int(s["total"]),
            "avg_hours": round(sum(hours) / len(hours), 1) if hours else None,
            "last_date": last[wid].isoformat() if wid in last else None,
            "busy": bool(s["busy"]), "assigned": int(s["assigned"]),
        })
    out.sort(key=lambda r: (-r["score"], r["busy"], r["name"]))
    return out[:limit]

"""某个班次谁算在岗：统一规则（用户 2026-11-30 定的），这些地方都用这里，不要各写一套：
  - 首页人员状态（routers/duty.py）
  - 新建 / 修改任务时能选的人（routers/tasks.py 的 assignable_ids）
  - 录任务归哪个班（entry_slot）、预订归哪个班（task_plan_service.plan_slot）
  - 班组权限里「这个班在岗的人也算这个班那一组」（permissions.who）

规则：
  - 班次 (d, k) 的在岗 = 本车间这个班次所有在岗的人，不分班组：按出勤这天上这个班（含顶班、支援、个人循环；
    自定义时间段里午休、还没到点的「休息中」也算），以及算在别的班、但自定义时间段有一段落在这个班次里的人
  - 请假、休息、不在这个班的不算；别的车间的不算（借调 = 出勤里顶本车间的班组，按被顶的班组算）
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import attendance_service as att
from .models import Worker
from .work_hours import overlap, working_now


@dataclass
class Presence:
    row: "att.DayAttendance"  # 让他算在这个班次的那一天的出勤
    how: str  # shift = 这天就上这个班 / now = 时间段现在正跨进这个班 / overlap = 算在别的班、有一段落在这个班次里
    team_id: int | None  # 这个班次里算哪个班组（顶班、支援的按被支援的班组）
    start: datetime | None = None  # overlap：在这个班次里从几点到几点（本地 naive）
    until: datetime | None = None


def presence(sched, row: dict, w: Worker, d: date, k: str, start: datetime, end: datetime,
             now: datetime | None = None) -> Presence | None:
    """这个人算不算班次 (d, k) 在岗。row = {日期: 出勤}（要有 d 前后各一天）。
    now 给了 = 看「现在」（当前班次）：时间段已经结束的部分不算，时间段现在跨进这个班的也算。"""
    a = row.get(d)
    if a is not None and a.status == "present" and a.shift_kind == k:
        return Presence(a, "shift", a.team_id or w.team_id)
    if now is not None and start <= now < end and (x := working_now(sched, row, d, now)) is not None:
        return Presence(x, "now", x.team_id or w.team_id)
    if (x := overlap(sched, row, d, k, start, end, now)) is not None:
        return Presence(x[0], "overlap", x[0].team_id or w.team_id, x[1], x[2])
    return None


def dept_of(sched, p: Presence, w: Worker):
    """在这个班次里算哪个车间：按算的班组；没有班组（管理人员按个人排班）按名册的车间。"""
    team = sched.team(p.team_id) if p.team_id is not None else None
    return team.dept if team is not None else w.department_id


def on_duty(db: Session, sched, d: date, k: str, dept, now: datetime | None = None) -> dict[int, Presence]:
    """班次 (d, k) 本车间在岗的人：{员工 id: Presence}。"""
    start, end = sched.shift_window(d, k)
    workers = list(db.scalars(select(Worker).where(Worker.is_active.is_(True))))
    eff = att.effective(db, workers, d - timedelta(days=1), d + timedelta(days=1), sched)
    out = {}
    for w in workers:
        p = presence(sched, eff[w.id], w, d, k, start, end, now)
        if p is not None and dept_of(sched, p, w) == dept:
            out[w.id] = p
    return out


def current(db: Session, sched, w: Worker, now: datetime) -> tuple[date, str, Presence] | None:
    """这个人此刻在不在当前班次在岗：(班次日, 班次, Presence)；不在返回 None。"""
    d, k = sched.shift_at(now)
    start, end = sched.shift_window(d, k)
    row = att.effective(db, [w], d - timedelta(days=1), d + timedelta(days=1), sched)[w.id]
    p = presence(sched, row, w, d, k, start, end, now)
    return (d, k, p) if p is not None else None


def slot_team(sched, p: Presence, w: Worker, d: date, k: str) -> int | None:
    """在班次 (d, k) 录的任务放进哪个班组：他算的那个班组上这个班就是它；不上（例如常白班的人时间段跨进中班）
    → 这个班次本车间的主班组（任务出现在那个班的交接班里）。"""
    team = sched.team(p.team_id) if p.team_id is not None else None
    if team is not None and sched.is_on(team, d, k):
        return team.id
    main = sched.main_team_on(d, k, dept_of(sched, p, w))
    return main.id if main is not None else p.team_id


def entry_slot(db: Session, sched, w: Worker | None, team, now: datetime) -> tuple[int, date, str]:
    """录任务（不是预订）归哪个班组、哪个班（规则 A）：
    录的人此刻在当前班次在岗 → 当前班次（班组见 slot_team）；
    否则按班组：在班 → 当前班；下班 2 小时内补录 → 刚结束的班；再往后 → 它的下一个班（shifts.recording_slot）。"""
    if w is not None and (cur := current(db, sched, w, now)) is not None:
        d, k, p = cur
        tid = slot_team(sched, p, w, d, k)
        if tid is not None:
            return tid, d, k
    d, k = sched.recording_slot(team, now) if team is not None else sched.shift_at(now)
    return (team.id if team is not None else None), d, k

"""预订任务：算归属的班（计划时间那一刻），以及「到时在班的主班组」到出现时间时按最新排班重新归属。"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit
from .config import get_settings
from .db import SessionLocal
from .models import Task, utcnow
from .schedule_service import load_schedule
from .shifts import Schedule
from .work_hours import in_hours


@dataclass
class PlanSlot:
    team_id: int | None
    shift_date: date
    shift_kind: str
    on_duty: bool
    note_code: Literal["no_main_team"] | None = None


def plan_slot(sched: Schedule, at: datetime, team_id: int | None, dept: int | None,
              db: Session | None = None, worker=None) -> PlanSlot:
    """计划时间 at（UTC）归哪个班（统一规则：归计划开工那个班，见 app/roster.py）。
    team_id 为空 = 那一刻在班的主班组。固定班组：
      - 那一刻班组在上这个班 → 这个班
      - 班组没上这个班，但那时还在上班（自定义时间段跨进这个班，例如常白班 14:00-19:00 的 16:00），
        或者预订的人自己那时在这个班在岗（worker 给了、是这个班组的人）→ 这个班，交给这个班的主班组
      - 都不是 → 班组之后的第一个班（和项目计划开始一样）"""
    local = at.astimezone(get_settings().tz).replace(tzinfo=None)
    day, kind = sched.shift_at(local)
    if team_id is None:
        main = sched.main_team_on(day, kind, dept=dept)
        return PlanSlot(main.id if main else None, day, kind, main is not None,
                        None if main else "no_main_team")
    team = sched.team(team_id)
    if team is None:
        raise HTTPException(400, "team not found")
    if sched.is_on(team, day, kind):
        return PlanSlot(team_id, day, kind, True)
    nearby_days = (day - timedelta(days=1), day, day + timedelta(days=1))
    working = any(in_hours(sched, sched.team_entry(team, d), d, local) for d in nearby_days)
    if not working and db is not None and worker is not None and worker.team_id == team_id:
        from . import roster
        cur = roster.current(db, sched, worker, local)
        working = cur is not None and cur[:2] == (day, kind)
    if working:
        main = sched.main_team_on(day, kind, dept=team.dept)
        if main is not None:
            return PlanSlot(main.id, day, kind, True)
    day, kind = sched.receiving_slot(team, local)
    return PlanSlot(team_id, day, kind, False)


def activate_due(db: Session, now: datetime | None = None) -> int:
    """「到时在班的主班组」的预订，到出现时间（visible_from）时按最新排班重新算一次班组（中间可能调过班），只算一次。调用方 commit。"""
    now = now or utcnow()
    tasks = list(db.scalars(select(Task).where(
        Task.plan_auto.is_(True), Task.status == "not_started",
        Task.handover_count == 0, Task.visible_from <= now,
    ).order_by(Task.id).with_for_update(of=Task)))
    if not tasks:
        return 0
    sched = load_schedule(db)
    for task in tasks:
        team = sched.team(task.team_id)
        changes = {"plan_auto": False}
        if team is not None:
            at = task.chain_started_at
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)
            slot = plan_slot(sched, at, None, team.dept)
            if slot.team_id is not None:
                changes.update(team_id=slot.team_id, origin_team_id=slot.team_id,
                               shift_date=slot.shift_date, shift_kind=slot.shift_kind)
        audit.log_changes(db, task, changes, user_id=None, entity="task", entity_id=task.id,
                          action="auto_update")
        task.updated_at = now
    return len(tasks)


def activation_job() -> None:
    """定时任务（每分钟，translation_service.start_scheduler）。"""
    with SessionLocal() as db:
        if activate_due(db):
            db.commit()

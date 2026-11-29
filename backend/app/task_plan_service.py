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


def plan_slot(sched: Schedule, at: datetime, team_id: int | None, dept: int | None) -> PlanSlot:
    """计划时间 at（UTC）归哪个班。team_id 为空 = 那一刻在班的主班组；固定班组那时不在班 → 它之后的第一个班（和项目计划开始一样）。"""
    local = at.astimezone(get_settings().tz).replace(tzinfo=None)
    day, kind = sched.shift_at(local)
    if team_id is None:
        main = sched.main_team_on(day, kind, dept=dept)
        return PlanSlot(main.id if main else None, day, kind, main is not None,
                        None if main else "no_main_team")
    team = sched.team(team_id)
    if team is None:
        raise HTTPException(400, "team not found")
    nearby_days = (day - timedelta(days=1), day, day + timedelta(days=1))
    on_duty = any(in_hours(sched, sched.team_entry(team, d), d, local) for d in nearby_days)
    day, kind = sched.receiving_slot(team, local)
    return PlanSlot(team_id, day, kind, on_duty)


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

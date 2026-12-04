"""任务 / 项目共用工期、检修日期和统一的警示判定。

工期按工厂自然日算，月度检修按精确起止时间。计划属于整条链，不会在移交或接着干时重计。
"""

from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from . import audit
from .config import get_settings
from .models import MaintenanceWindow, Task, WorkPlan, utcnow
from .schemas import WorkPlanIn, WorkPlanOut

OPEN = ("not_started", "in_progress")
MAINTENANCE = ("monthly",)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, get_settings().tz).astimezone(timezone.utc)


def window_times(window: MaintenanceWindow) -> tuple[datetime, datetime]:
    return aware(window.starts_at), aware(window.ends_at)


def duration_due(starts_at: datetime, days: int) -> datetime:
    return midnight(aware(starts_at).astimezone(get_settings().tz).date() + timedelta(days=days))


def waiting(plan: WorkPlan | None, now: datetime) -> bool:
    return bool(plan and plan.mode in MAINTENANCE and
                (plan.starts_at is None or aware(plan.starts_at) > aware(now)))


def out(plan: WorkPlan | None, now: datetime | None = None) -> WorkPlanOut | None:
    if plan is None or plan.mode == "normal":
        return None
    tz = get_settings().tz
    starts_on = aware(plan.starts_at).astimezone(tz).date() if plan.starts_at else None
    due_on = (aware(plan.due_at) - timedelta(microseconds=1)).astimezone(tz).date() if plan.due_at else None
    starts_local = aware(plan.starts_at).astimezone(tz).strftime("%Y-%m-%dT%H:%M") if plan.starts_at else None
    due_local = aware(plan.due_at).astimezone(tz).strftime("%Y-%m-%dT%H:%M") if plan.due_at else None
    return WorkPlanOut(mode=plan.mode, days=plan.days, starts_at=plan.starts_at, due_at=plan.due_at,
                       starts_on=starts_on, due_on=due_on, starts_local=starts_local, due_local=due_local,
                       maintenance_window_id=plan.maintenance_window_id, waiting=waiting(plan, now or utcnow()))


def snapshot(plan: WorkPlan | None) -> dict | None:
    value = out(plan)
    return value.model_dump(mode="json") if value else None


def next_window(db: Session, department_id: int, kind: str, now: datetime, *, lock: bool = True) -> MaintenanceWindow | None:
    query = select(MaintenanceWindow).where(
        MaintenanceWindow.department_id == department_id, MaintenanceWindow.kind == kind,
        MaintenanceWindow.ends_at > aware(now),
    ).order_by(MaintenanceWindow.starts_at, MaintenanceWindow.id).limit(1)
    return db.scalar(query.with_for_update() if lock else query)


def assign_window(plan: WorkPlan, window: MaintenanceWindow | None) -> None:
    plan.maintenance_window_id = window.id if window else None
    plan.starts_at, plan.due_at = window_times(window) if window else (None, None)


def save_plan(db: Session, value: WorkPlanIn | None, existing: WorkPlan | None, *, department_id: int | None,
              user_id: int, anchor: datetime | None = None, started: bool = False,
              allow_past_anchor: bool = False) -> WorkPlan | None:
    """更新共享计划，不提交事务。normal 保留共享记录但按普通任务输出、判定。"""
    mode = value.mode if value else "normal"
    if mode in MAINTENANCE and started and (existing is None or existing.mode != mode):
        raise HTTPException(400, "maintenance work has already started")
    if mode == "duration" and (value is None or value.days is None):
        raise HTTPException(400, "duration days required")
    if existing is None and mode == "normal":
        return None
    if department_id is None:
        raise HTTPException(400, "department required")
    old = snapshot(existing)
    now = utcnow()
    plan = existing or WorkPlan(department_id=department_id, mode=mode)
    previous_mode = plan.mode if existing else None
    plan.mode = mode
    if mode == "duration":
        plan.days = value.days
        plan.maintenance_window_id = None
        if previous_mode != "duration" or plan.starts_at is None:
            start = aware(anchor or now)
            plan.starts_at = start if allow_past_anchor else max(start, now)
        plan.due_at = duration_due(plan.starts_at, plan.days)
    elif mode in MAINTENANCE:
        plan.days = None
        if previous_mode != mode or plan.maintenance_window_id is None:
            assign_window(plan, next_window(db, plan.department_id, mode, now))
    else:
        plan.days, plan.starts_at, plan.due_at, plan.maintenance_window_id = None, None, None, None
    db.add(plan)
    db.flush()
    new = snapshot(plan)
    if old != new:
        audit.log(db, user_id=user_id, action="update" if existing else "create", entity="work_plan",
                  entity_id=plan.id, old=old, new=new)
    return plan


def visible_clause(now: datetime):
    """与等待判定一致；已开始的工作在修订日历时也不能消失。"""
    return or_(Task.status == "in_progress", ~Task.work_plan.has(and_(
        WorkPlan.mode.in_(MAINTENANCE), or_(WorkPlan.starts_at.is_(None), WorkPlan.starts_at > now),
    )))


def overdue_clause(now: datetime, overdue_hours: int, overdue_handovers: int):
    normal = or_(Task.work_plan_id.is_(None), Task.work_plan.has(WorkPlan.mode == "normal"))
    default = or_(Task.chain_started_at <= now - timedelta(hours=overdue_hours),
                  Task.handover_count >= overdue_handovers,
                  and_(Task.status == "not_started", Task.visible_from.is_not(None), Task.chain_started_at <= now))
    planned = Task.work_plan.has(and_(WorkPlan.mode != "normal", WorkPlan.due_at.is_not(None), WorkPlan.due_at <= now))
    return and_(Task.status.in_(OPEN), or_(and_(normal, default), planned))


def is_overdue(task: Task, now: datetime, overdue_hours: int, overdue_handovers: int) -> bool:
    if task.status not in OPEN:
        return False
    plan = task.work_plan
    if plan and plan.mode != "normal":
        return plan.due_at is not None and aware(plan.due_at) <= aware(now)
    age = (aware(now) - aware(task.chain_started_at)).total_seconds() / 3600
    return (age >= overdue_hours or task.handover_count >= overdue_handovers or
            (task.status == "not_started" and task.visible_from is not None and age >= 0))


def require_started(plan: WorkPlan | None, now: datetime) -> None:
    if waiting(plan, now):
        raise HTTPException(400, "maintenance has not started")


def has_started(db: Session, plan_id: int) -> bool:
    return db.scalar(select(Task.id).where(Task.work_plan_id == plan_id, Task.start_at.is_not(None)).limit(1)) is not None


def bind_pending(db: Session, window: MaintenanceWindow, user_id: int) -> None:
    for plan in db.scalars(select(WorkPlan).where(
        WorkPlan.department_id == window.department_id, WorkPlan.mode == window.kind,
        WorkPlan.maintenance_window_id.is_(None),
    ).with_for_update()):
        old = snapshot(plan)
        assign_window(plan, next_window(db, plan.department_id, plan.mode, utcnow(), lock=False))
        audit.log(db, user_id=user_id, action="update", entity="work_plan", entity_id=plan.id, old=old, new=snapshot(plan))


def move_duration_start(db: Session, plan: WorkPlan, anchor: datetime, user_id: int) -> None:
    """显式改未开工的预订 / 项目日期时，工期跟着计划日期移动；普通编辑不调用。"""
    old = snapshot(plan)
    plan.starts_at = aware(anchor)
    plan.due_at = duration_due(plan.starts_at, plan.days)
    audit.log(db, user_id=user_id, action="update", entity="work_plan", entity_id=plan.id,
              old=old, new=snapshot(plan))

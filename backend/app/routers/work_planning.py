"""车间检修日期与个人可见的长期工作提醒。"""

from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, model_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import audit, departments, permissions, planning_service, task_service
from ..db import get_db
from ..departments import get_dept
from ..models import MaintenanceWindow, Task, User, WorkPlan, Worker, utcnow
from ..schemas import TaskOut, UTCDateTime
from ..security import get_current_user

router = APIRouter(prefix="/api/work-planning", tags=["work-planning"])


class WindowIn(BaseModel):
    kind: Literal["monthly"] = "monthly"
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    # 已打开的旧网页、旧客户端仍可发送整日日期范围。
    start_date: date | None = None
    end_date: date | None = None

    @model_validator(mode="before")
    @classmethod
    def legacy_annual(cls, value):
        if isinstance(value, dict) and value.get("kind") == "annual":
            return {**value, "kind": "monthly"}
        return value


class WindowOut(BaseModel):
    id: int
    kind: Literal["monthly"] = "monthly"
    department_id: int
    start_date: date
    end_date: date
    starts_at: UTCDateTime
    ends_at: UTCDateTime
    starts_local: str
    ends_local: str
    can_manage: bool
    created_at: UTCDateTime
    updated_at: UTCDateTime


class Reminders(BaseModel):
    active: list[TaskOut]
    waiting: list[TaskOut]


def _out(window: MaintenanceWindow, who) -> WindowOut:
    start, end = planning_service.window_times(window)
    tz = planning_service.get_settings().tz
    return WindowOut(id=window.id, kind=window.kind, department_id=window.department_id,
                     start_date=window.start_date, end_date=window.end_date,
                     starts_at=start, ends_at=end,
                     starts_local=start.astimezone(tz).strftime("%Y-%m-%dT%H:%M"),
                     ends_local=end.astimezone(tz).strftime("%Y-%m-%dT%H:%M"),
                     created_at=window.created_at, updated_at=window.updated_at,
                     can_manage=who.dept_ok("project.manage", window.department_id))


def _get(db: Session, window_id: int, dept: int | None) -> MaintenanceWindow:
    window = db.scalar(select(MaintenanceWindow).where(
        MaintenanceWindow.id == window_id, MaintenanceWindow.department_id == dept,
    ).with_for_update())
    if window is None:
        raise HTTPException(404)
    return window


def _utc_minute(value: datetime) -> datetime:
    value = value.replace(second=0, microsecond=0)
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc)
    tz = planning_service.get_settings().tz
    local = value.replace(tzinfo=tz, fold=0)
    result = local.astimezone(timezone.utc)
    # 例如春季跳时日的02:30不存在，不能默默改成03:30。
    if result.astimezone(tz).replace(tzinfo=None) != value:
        raise HTTPException(400, "maintenance time invalid")
    return result


def _period(body: WindowIn, *, creating: bool = False) -> dict:
    try:
        if body.model_fields_set & {"starts_at", "ends_at"}:
            if body.starts_at is None or body.ends_at is None:
                raise HTTPException(400, "maintenance time range required")
            start, end = _utc_minute(body.starts_at), _utc_minute(body.ends_at)
        else:
            if body.start_date is None or body.end_date is None:
                raise HTTPException(400, "maintenance time range required")
            if body.start_date > body.end_date or body.end_date == date.max:
                raise HTTPException(400, "maintenance date range invalid")
            start = planning_service.midnight(body.start_date)
            end = planning_service.midnight(body.end_date + timedelta(days=1))
    except (ValueError, OverflowError):
        raise HTTPException(400, "maintenance date range invalid") from None
    if end <= start:
        raise HTTPException(400, "maintenance date range invalid")
    if creating and end <= utcnow():
        raise HTTPException(400, "maintenance window is in the past")
    tz = planning_service.get_settings().tz
    return {"kind": "monthly", "starts_at": start, "ends_at": end,
            "start_date": start.astimezone(tz).date(),
            "end_date": (end - timedelta(microseconds=1)).astimezone(tz).date()}


@router.get("/windows", response_model=list[WindowOut])
def windows(db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    permissions.require(who.has("task.view") or who.has("project.manage"))
    rows = db.scalars(select(MaintenanceWindow).where(MaintenanceWindow.department_id == dept)
                      .order_by(MaintenanceWindow.starts_at.desc(), MaintenanceWindow.id.desc()).limit(200))
    return [_out(window, who) for window in rows]


@router.post("/windows", response_model=WindowOut, status_code=201)
def create_window(body: WindowIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    permissions.require(who.dept_ok("project.manage", dept))
    if dept is None:
        raise HTTPException(400, "department required")
    period = _period(body, creating=True)
    now = utcnow()
    window = MaintenanceWindow(**period, department_id=dept, created_by=user.id, updated_by=user.id,
                               created_at=now, updated_at=now)
    db.add(window)
    db.flush()
    audit.log(db, user_id=user.id, action="create", entity="maintenance_window", entity_id=window.id,
              new=period)
    planning_service.bind_pending(db, window, user.id)
    db.commit()
    return _out(window, who)


@router.put("/windows/{window_id}", response_model=WindowOut)
def update_window(window_id: int, body: WindowIn, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    window = _get(db, window_id, dept)
    who = permissions.who(db, user)
    permissions.require(who.dept_ok("project.manage", window.department_id))
    period = _period(body)
    plans = list(db.scalars(select(WorkPlan).where(WorkPlan.maintenance_window_id == window.id).with_for_update()))
    new_start = period["starts_at"]
    if new_start > utcnow() and any(planning_service.has_started(db, plan.id) for plan in plans):
        raise HTTPException(400, "maintenance window already has started work")
    audit.log_changes(db, window, period, user_id=user.id, entity="maintenance_window", entity_id=window.id)
    window.updated_by, window.updated_at = user.id, utcnow()
    for plan in plans:
        old = planning_service.snapshot(plan)
        planning_service.assign_window(plan, window)
        audit.log(db, user_id=user.id, action="update", entity="work_plan", entity_id=plan.id,
                  old=old, new=planning_service.snapshot(plan))
    db.flush()
    planning_service.bind_pending(db, window, user.id)
    db.commit()
    return _out(window, who)


@router.delete("/windows/{window_id}", status_code=204)
def delete_window(window_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    window = _get(db, window_id, dept)
    permissions.require(permissions.who(db, user).dept_ok("project.manage", window.department_id))
    plans = list(db.scalars(select(WorkPlan).where(WorkPlan.maintenance_window_id == window.id).with_for_update()))
    if any(planning_service.has_started(db, plan.id) for plan in plans):
        raise HTTPException(400, "maintenance window already has started work")
    for plan in plans:
        old = planning_service.snapshot(plan)
        planning_service.assign_window(plan, None)
        audit.log(db, user_id=user.id, action="update", entity="work_plan", entity_id=plan.id,
                  old=old, new=planning_service.snapshot(plan))
    db.flush()
    audit.log(db, user_id=user.id, action="delete", entity="maintenance_window", entity_id=window.id,
              old={"kind": window.kind, "starts_at": planning_service.aware(window.starts_at),
                   "ends_at": planning_service.aware(window.ends_at)})
    db.delete(window)
    db.flush()
    # 删除尚未开工的安排后，仍有其他已确定的同类日期就接上最近一次。
    for plan in plans:
        old = planning_service.snapshot(plan)
        replacement = planning_service.next_window(db, plan.department_id, plan.mode, utcnow(), lock=False)
        planning_service.assign_window(plan, replacement)
        if replacement is not None:
            audit.log(db, user_id=user.id, action="update", entity="work_plan", entity_id=plan.id,
                      old=old, new=planning_service.snapshot(plan))
    db.commit()


@router.get("/reminders", response_model=Reminders)
def reminders(db: Session = Depends(get_db), user: User = Depends(get_current_user),
              dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    permissions.require(who.has("task.view") or who.has("project.manage"))
    query = select(Task).join(WorkPlan, Task.work_plan_id == WorkPlan.id).where(
        Task.status.in_(task_service.OPEN), WorkPlan.mode != "normal",
        Task.team_id.in_(departments.team_ids(db, dept)),
    )
    vis = who.visible_team_ids()
    if vis is not None:
        own = [Task.team_id.in_(vis)]
        if who.worker_id is not None:
            own.extend([Task.lead_worker_id == who.worker_id, Task.workers.any(Worker.id == who.worker_id)])
        query = query.where(or_(*own))
    rows = list(db.scalars(query.order_by(WorkPlan.due_at.is_(None), WorkPlan.due_at, Task.id).limit(200)))
    now = utcnow()
    active, waiting = [], []
    for value in task_service.tasks_out(db, rows, user, who=who):
        if value.work_plan and value.work_plan.waiting:
            waiting.append(value)
        elif value.visible_from is None or planning_service.aware(value.visible_from) <= now:
            active.append(value)
    return Reminders(active=active, waiting=waiting)

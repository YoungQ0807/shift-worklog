"""任务：增删改、参与人员、状态流转、图片。所有改动写留痕。

权限：所有登录用户可查看全部任务；班长只能新建/修改本班组任务，管理员可改全部。
已移交 / 已废弃的任务不可再修改（移交、废弃见 handover.py）。
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from .. import audit, departments, permissions, planning_service, project_service, roster
from .. import task_equipment, task_service, translation_service, work_periods
from ..departments import get_dept
from ..experience import reopen
from ..task_plan_service import PlanSlot, plan_slot
from ..config import get_settings
from ..db import get_db
from ..images import InvalidImage, parse_exif_datetime, process_upload
from ..models import Attachment, AuditLog, Task, TaskHandover, User, Worker, utcnow
from ..schedule_service import load_schedule, local_now
from ..schemas import (
    AttachmentOut,
    AuditOut,
    HistoryOut,
    SegmentEdit,
    SegmentWorker,
    TaskCreate,
    TaskDeviceIn,
    TaskDevicesIn,
    TaskOut,
    TaskPage,
    TaskSegment,
    TaskSegments,
    TaskStatusChange,
    TaskPause,
    TaskContinue,
    TaskTakeover,
    TaskUpdate,
    WorkPeriodIO,
)
from ..security import get_current_user, verify_file_token

router = APIRouter(prefix="/api", tags=["tasks"])

TRANSITIONS = {
    "not_started": {"in_progress", "done"},
    "in_progress": {"not_started", "done"},
    "done": {"in_progress"},  # 重新打开
}


# ---------------- 工具 ----------------
def _upload_root() -> Path:
    return Path(get_settings().upload_dir)


def _load_workers(db: Session, ids: list[int]) -> list[Worker]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    ws = db.scalars(select(Worker).where(Worker.id.in_(ids))).all()
    if len(ws) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unknown worker")
    by_id = {w.id: w for w in ws}
    return [by_id[i] for i in ids]


def _set_workers(db: Session, task: Task, user: User, w: "permissions.Who", new_lead: int | None,
                 new_members: list[int], *, check_all: bool = False) -> bool:
    """改带队人 / 参与人员（带队人也放进 workers，按「参与」统计时自动算上），写留痕。新加的人要在这个班次在岗
    （check_all = 全部重新查，预订改时间时用）。返回有没有改。"""
    old_lead = task.lead_worker_id
    old_members = [x.id for x in task.workers if x.id != old_lead]
    new_members = [i for i in dict.fromkeys(new_members) if i != new_lead]
    new_workers = _load_workers(db, new_members + ([new_lead] if new_lead else []))
    added = {x.id for x in new_workers}
    if not check_all:
        added -= {x.id for x in task.workers}
    if added and not task_service.unrestricted(w):
        sched = w.sched or load_schedule(db)
        slot = task_service.assignment_slot(task, sched, utcnow())
        task_service.check_assignable(db, w, sched, task.team_id, slot, added)
    names = dict(db.execute(select(Worker.id, Worker.name)).all())
    changed = False
    if new_lead != old_lead:
        audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                  field="lead_worker", old=names.get(old_lead), new=names.get(new_lead),
                  extra={"old_id": old_lead, "new_id": new_lead})
        task.lead_worker_id = new_lead
        changed = True
    if sorted(old_members) != sorted(new_members):
        audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                  field="workers", old=[names[i] for i in old_members], new=[names[i] for i in new_members],
                  extra={"old_ids": old_members, "new_ids": new_members})
        changed = True
    if sorted(x.id for x in task.workers) != sorted(x.id for x in new_workers):
        task.workers = new_workers
    return changed


def _check_times(start: datetime | None, end: datetime | None) -> None:
    if start and end and task_service.to_utc(end) < task_service.to_utc(start):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "end_at before start_at")


END_SLACK = timedelta(minutes=5)  # 手机和服务器的钟可能差几分钟（手机上点「现在」），差这点按现在记，不算将来


def _end_not_future(end: datetime | None, now: datetime) -> datetime | None:
    """完成时间不能晚于现在（用户 2026-12-01 要求）：晚 5 分钟以内按现在记，再晚就报错。"""
    end = task_service.to_utc(end)
    if end is None or end <= now:
        return end
    if end > now + END_SLACK:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "end_at in the future")
    return now


def _text_changes(prefix: str, task: Task, text: str | None, lang: str, retranslate: bool) -> tuple[dict, bool]:
    """修改某段文字。返回 (要写的列, 是否需要重新翻译)。

    retranslate=True：写入该语言列，其余两种语言清空待重新翻译（含人工校对过的）。
    retranslate=False：只改原文那一列，保留现有译文（换了原文语言时仍强制重新翻译）。
    """
    src_field = "source_lang" if prefix == "content" else "leftover_source_lang"
    text = (text or "").strip() or None
    if text is None:  # 只有遗留问题允许清空
        return {f"{prefix}_{l}": None for l in task_service.LANGS} | {src_field: None}, False
    if getattr(task, f"{prefix}_{lang}") == text and getattr(task, src_field) == lang:
        return {}, False
    if not retranslate and getattr(task, src_field) == lang:
        return {f"{prefix}_{lang}": text}, False
    changes = {f"{prefix}_{l}": None for l in task_service.LANGS if l != lang}
    changes[f"{prefix}_{lang}"] = text
    changes[src_field] = lang
    return changes, True


def _worker(db: Session, user: User) -> Worker | None:
    return db.get(Worker, user.worker_id) if user.worker_id else None


def _entry_slot(db: Session, sched, w: permissions.Who, local: datetime, team_id: int | None,
                chosen: bool, shift_date: date | None, shift_kind: str | None, *, creating: bool):
    """预览和创建共用班组权限、默认班次和候选。过期选择在预览时回到默认，保存时提示冲突。"""
    user = w.user
    if team_id is None or not w.team_ok("task.create", team_id):
        team_id, chosen = None if w.is_admin else user.team_id, False
    team = sched.team(team_id)
    if team is None:
        raise HTTPException(400, "team_id required")
    worker = _worker(db, user)
    if chosen:
        options = roster.entry_options(sched, team, local)
        slot = roster.team_slot(db, sched, worker, team, local, options)
    else:
        if worker is not None and worker.team_id != team.id:
            worker = None
        team_id, d, k = roster.entry_slot(db, sched, worker, team, local)
        slot = (d, k)
        options = roster.entry_options(sched, sched.team(team_id), local)
        if slot not in options.values():
            options["current"] = slot
    if (shift_date, shift_kind) in options.values():
        slot = (shift_date, shift_kind)
    elif creating and shift_date is not None:
        raise HTTPException(409, "shift no longer available")
    return team_id, *slot, options


class SlotOption(BaseModel):
    key: Literal["current", "ended", "next"]
    shift_date: date
    shift_kind: str


class AssignableOut(BaseModel):
    team_id: int | None = None  # 任务会放进哪个班组（录的人在当前班在岗时可能是这个班的主班组）
    shift_date: date
    shift_kind: str
    restricted: bool  # True = 只能选 worker_ids 里的人（班长）；False = 谁都能选（管理员等）
    worker_ids: list[int]
    options: list[SlotOption] = []


@router.get("/assignable", response_model=AssignableOut)
def assignable(team_id: int | None = None, task_id: int | None = None, at: datetime | None = None,
               team_chosen: bool = False, shift_date: date | None = None, shift_kind: str | None = None,
               db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """新建 / 编辑任务时可以分配的人：同一班次在岗的人（本班组 + 合并显示的班组 + 来支援的人）；
    新建时也说明任务会归哪个班组、哪个班（表单「归属班次」）。"""
    return assignment_options(db, permissions.who(db, user), team_id, task_id, at=at,
                              team_chosen=team_chosen, shift_date=shift_date, shift_kind=shift_kind)


def assignment_options(db: Session, w: permissions.Who, team_id: int | None, task_id: int | None, *,
                       team_chosen: bool, shift_date: date | None, shift_kind: str | None,
                       at: datetime | None = None) -> AssignableOut:
    user = w.user
    sched = w.sched or load_schedule(db)
    options: list[SlotOption] = []
    if at is not None:
        team_id = team_id if team_id is not None else user.team_id
        if team_id is None:
            raise HTTPException(400, "team_id required")
        _check_plan_permission(w, team_id, None)
        slot = plan_slot(sched, task_service.to_utc(at), team_id, None, db, _worker(db, user))
        team_id, d, k = slot.team_id, slot.shift_date, slot.shift_kind
    elif task_id:
        task = task_service.get_task_or_404(db, task_id)
        team_id = task.team_id
        d, k = task_service.assignment_slot(task, sched, utcnow())
    else:
        team_id, d, k, found = _entry_slot(db, sched, w, local_now(), team_id, team_chosen,
                                           shift_date, shift_kind, creating=False)
        options = [SlotOption(key=key, shift_date=x, shift_kind=y) for key, (x, y) in found.items()]
    restricted = not task_service.unrestricted(w)
    return AssignableOut(team_id=team_id, shift_date=d, shift_kind=k, restricted=restricted, options=options,
                         worker_ids=sorted(task_service.assignable_ids(db, sched, team_id, d, k)))


# ---------------- 任务 ----------------
@router.get("/tasks", response_model=TaskPage)
def list_tasks(
    team_id: int | None = None,
    all_departments: bool = False,  # 不限当前车间（能看全厂的人用）
    status_: list[str] | None = Query(default=None, alias="status"),
    date_from: str | None = None,
    date_to: str | None = None,
    worker_id: int | None = None,
    equipment_id: int | None = None,
    q: str | None = Query(default=None, max_length=100),
    overdue: bool = False,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    dept: int | None = Depends(get_dept),
):
    query = select(Task)
    w = permissions.who(db, user)
    vis = w.visible_team_ids()
    if vis is not None:  # 只能看本班组（和合并班组）/ 本车间的任务，外加自己参与的
        mine = Task.workers.any(Worker.id == w.worker_id) if w.worker_id else False
        query = query.where(or_(Task.team_id.in_(vis), mine) if w.worker_id else Task.team_id.in_(vis))
    elif not team_id and not all_departments:  # 能看全厂的人：默认只列当前车间
        query = query.where(Task.team_id.in_(departments.team_ids(db, dept)))
    if team_id:
        query = query.where(Task.team_id == team_id)
    if status_:
        query = query.where(Task.status.in_(status_))
    if date_from:
        query = query.where(Task.shift_date >= date_from)
    if date_to:
        query = query.where(Task.shift_date <= date_to)
    if worker_id:
        query = query.where(Task.workers.any(Worker.id == worker_id))
    if equipment_id:
        query = query.where(task_equipment.matches([equipment_id]))
    if overdue:
        query = query.where(task_service.overdue_clause(db, utcnow()))
    if q:
        like = f"%{q}%"
        query = query.where(or_(*[getattr(Task, f"{p}_{l}").ilike(like)
                                  for p in ("content", "leftover") for l in task_service.LANGS]))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.options(selectinload(Task.workers), selectinload(Task.attachments))
        .order_by(Task.shift_date.desc(), Task.created_at.desc())
        .limit(limit).offset(offset)
    ).all()
    return TaskPage(items=task_service.tasks_out(db, list(rows), user, who=w), total=total)


def _check_plan_time(at: datetime, now: datetime) -> None:
    if not now < at <= now + timedelta(days=60):
        raise HTTPException(400, "planned time must be within the next 60 days")


def _check_plan_permission(w: permissions.Who, team_id: int | None, dept: int | None) -> None:
    if team_id is None:
        # 「到时在班的主班组」：能给全车间新建任务的人，以及班长、在班能新建任务的人（新建范围是本班组）
        # 都能用，只能预订自己车间的（用户 2026-11-30 要求）
        sc = w.scope("task.create")
        ok = (sc in ("dept", "all") and w.dept_ok("task.create", dept)) or (
            sc == "team" and (dept is None or w.dept_id is None or dept == w.dept_id))
        permissions.require(ok, "automatic booking requires task creation permission")
    else:
        permissions.require(w.team_ok("task.create", team_id))


def _booking_slot(db: Session, sched, w: permissions.Who, at: datetime, team_id: int | None, dept: int | None) -> PlanSlot:
    _check_plan_permission(w, team_id, dept)
    if team_id is None and dept is None:
        dept = w.dept_id
    slot = plan_slot(sched, at, team_id, dept, db, _worker(db, w.user))
    if slot.team_id is None:
        raise HTTPException(400, "no main team at planned time; select a fixed team")
    return slot


def _check_booking_times(status_: str, start_at, end_at) -> None:
    if status_ != "not_started" or start_at is not None or end_at is not None:
        raise HTTPException(400, "booked task must be not started without start or end times")


@router.get("/tasks/plan-preview", response_model=PlanSlot)
def plan_preview(at: datetime, team_id: int | None = None, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    w = permissions.who(db, user)
    _check_plan_permission(w, team_id, dept)
    return plan_slot(load_schedule(db), task_service.to_utc(at), team_id, dept if dept is not None or team_id is not None else w.dept_id,
                     db, _worker(db, user))


@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _detail(db, task_service.get_task_or_404(db, task_id), user)


def _detail(db: Session, task: Task, user: User) -> TaskOut:
    w = permissions.who(db, user)
    now = utcnow()
    sched = task_service.require_detail(db, task, w, now)
    return task_service.tasks_out(db, [task], user, who=w, sched=sched, now=now)[0]


def _segment_editable(w: "permissions.Who", task: Task) -> bool:
    """「修改这一段」：已移交 / 已完成的段要「修改已完成任务」权限（用户 2026-12-01 定的，和改已完成的任务一样）；
    进行中的段和平时修改任务一样；未开始（还没有时间）和已废弃的不能。"""
    if task.status in ("handed_over", "done"):
        return w.task_ok("task.edit_done", task)
    if task.status == "in_progress":
        return task_service.task_perms(w, task)["edit"]
    return False


@router.get("/tasks/{task_id}/segments", response_model=TaskSegments)
def get_task_segments(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = task_service.get_task_or_404(db, task_id)
    w = permissions.who(db, user)
    task_service.require_detail(db, task, w, utcnow())

    ids = task_service.chain_task_ids(db, task)
    rows = {row.id: row for row in db.scalars(select(Task).where(Task.id.in_(ids))
                                             .options(selectinload(Task.lead), selectinload(Task.workers)))}
    edges = list(db.scalars(select(TaskHandover).where(TaskHandover.to_task_id.in_(ids))))
    incoming = {h.to_task_id: h for h in edges}
    outgoing = {h.from_task_id: h for h in edges}
    rounds = task_service.round_numbers(incoming, outgoing, ids)
    periods = work_periods.load(db, ids)
    segments = []
    total = person_total = 0.0
    for tid in ids:
        row = rows[tid]
        hours = task_service.segment_hours(row)
        total += hours or 0.0
        mine = periods.get(tid, {})
        people = []
        for x in sorted(row.workers, key=lambda x: (x.id != row.lead_worker_id, x.id)):
            ph = work_periods.person_hours(row, mine.get(x.id))
            people.append(SegmentWorker(
                id=x.id, name=x.name, lead=x.id == row.lead_worker_id,
                periods=[WorkPeriodIO(start_at=p.start, end_at=p.end) for p in mine[x.id]] if x.id in mine else None,
                hours=round(ph, 2) if ph is not None else None))
        known = [p.hours for p in people if p.hours is not None]
        seg_person = sum(known) if known else None
        person_total += seg_person or 0.0
        segments.append(TaskSegment(
            kind=incoming[tid].kind if tid in incoming else None,
            continued=tid in outgoing and outgoing[tid].kind == "continue",
            paused=task_service.is_paused(row), round_no=rounds.get(tid),
            id=row.id, shift_date=row.shift_date, shift_kind=row.shift_kind, team_id=row.team_id,
            lead=row.lead.name if row.lead else None,
            participants=[x.name for x in row.workers if x.id != row.lead_worker_id],
            start_at=task_service.aware(row.start_at) if row.start_at else None,
            end_at=task_service.aware(row.end_at) if row.end_at else None,
            hours=round(hours, 2) if hours is not None else None,
            person_hours=round(seg_person, 2) if seg_person is not None else None,
            workers=people, can_edit=_segment_editable(w, row), status=row.status,
        ))
    return TaskSegments(segments=segments, total_hours=round(total, 2), total_person_hours=round(person_total, 2))


@router.put("/tasks/{task_id}/segment", response_model=TaskSegments)
def edit_segment(task_id: int, body: SegmentEdit, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """修改移交链里的一段：起止时间、带队人、参与人员、每个人单独设的时间。都写留痕。"""
    task = task_service.get_task_or_404(db, task_id, lock=True)
    w = permissions.who(db, user)
    if task.status in ("not_started", "discarded"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"task is {task.status}")
    if not _segment_editable(w, task):
        if task.status in ("handed_over", "done"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "task is done; only admin can edit it")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your team's task")

    now = utcnow()
    start = task_service.to_utc(body.start_at)
    if start > now + END_SLACK:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "start_at in the future")
    active = task.status == "in_progress" and not task_service.is_paused(task)
    if active:
        if body.end_at is not None:  # 进行中的段没有结束时间；要结束就点「完成」或移交
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "segment in progress has no end time")
        end = None
    else:
        if body.end_at is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "end time required")
        end = _end_not_future(body.end_at, now)
    _check_times(start, end)

    changes = {"start_at": min(start, now)}
    if not active:
        changes["end_at"] = end
    changed = audit.log_changes(db, task, changes, user_id=user.id, entity="task", entity_id=task.id,
                                action="segment")
    changed |= _set_workers(db, task, user, w, body.lead_worker_id, body.worker_ids)

    members = {x.id for x in task.workers}
    if set(body.periods) - members:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "work periods for someone not in this segment")
    old = work_periods.load(db, [task.id]).get(task.id, {})
    tz = get_settings().tz
    names = {x.id: x.name for x in task.workers}
    for wid in members:
        ranges = body.periods.get(wid)
        new = work_periods.check([(p.start_at, p.end_at) for p in ranges], task.start_at, task.end_at, now) \
            if ranges else None
        before = old.get(wid)
        if (before or None) != (new or None):
            work_periods.save(db, task.id, wid, new)
            audit.log(db, user_id=user.id, action="segment", entity="task", entity_id=task.id,
                      field="work_periods", old=f"{names[wid]}: {work_periods.describe(before, tz)}",
                      new=f"{names[wid]}: {work_periods.describe(new, tz)}", extra={"worker_id": wid})
            changed = True
    work_periods.fit(db, task)  # 去掉的人留下的单独时间
    if changed:
        task.updated_by = user.id
        task.updated_at = now
    db.commit()
    return get_task_segments(task_id, db, user)


@router.post("/tasks", response_model=TaskOut, status_code=201)
def create_task(body: TaskCreate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    # 离线草稿可能重复提交：同一个 client_id 直接返回已有任务
    existing = db.scalar(select(Task).where(Task.client_id == body.client_id))
    if existing is not None:
        # 真正的重试内容一定相同；内容不同说明客户端出错，拒绝而不是悄悄返回别的任务
        # 翻译后原文可能被挪到模型判断的那一列，所以三列都比
        same = existing.created_by == user.id and body.content.strip() in \
            {existing.content_zh, existing.content_sr, existing.content_en}
        if not same:
            raise HTTPException(status.HTTP_409_CONFLICT, "client_id already used")
        return task_service.one_out(db, task_service.get_task_or_404(db, existing.id), user)

    w = permissions.who(db, user)
    permissions.require(w.has("task.create"))
    now = utcnow()
    planned = task_service.to_utc(body.planned_at)
    recorded = now if planned is not None else (task_service.to_utc(body.recorded_at) or now)
    if not (now - timedelta(days=30) <= recorded <= now + timedelta(minutes=5)):
        recorded = now
    sched = w.sched or load_schedule(db)
    plan_auto = planned is not None and body.plan_auto
    if planned is not None:
        _check_plan_time(planned, now)
        _check_booking_times(body.status, body.start_at, body.end_at)
        fixed = None if plan_auto else (body.team_id if body.team_id is not None else user.team_id)
        if not plan_auto and fixed is None:
            raise HTTPException(400, "team_id required")
        slot = _booking_slot(db, sched, w, planned, fixed, dept)
        if plan_auto and (body.worker_ids or body.lead_worker_id is not None):
            raise HTTPException(400, "automatic booking cannot have assigned workers")
        team_id, shift_date, shift_kind = slot.team_id, slot.shift_date, slot.shift_kind
    else:
        local = recorded.astimezone(get_settings().tz).replace(tzinfo=None)
        team_id, shift_date, shift_kind, _ = _entry_slot(
            db, sched, w, local, body.team_id, body.team_chosen, body.shift_date, body.shift_kind, creating=True)

    departments.require_active(db, sched.team(team_id).dept)
    _check_times(body.start_at, body.end_at)
    start_at, end_at = task_service.to_utc(body.start_at), _end_not_future(body.end_at, now)
    if body.status in ("in_progress", "done") and start_at is None:
        start_at = recorded
    if body.status == "done" and end_at is None:
        end_at = max(recorded, start_at)

    task = Task(
        client_id=body.client_id, source_lang=body.lang, team_id=team_id, origin_team_id=team_id,
        status=body.status, shift_date=shift_date, shift_kind=shift_kind,
        start_at=start_at, end_at=end_at,
        confirmed_by=user.id if body.status == "done" else None,
        confirmed_at=now if body.status == "done" else None,
        experience_at=now if body.status == "done" else None,
        created_by=user.id, updated_by=user.id, recorded_at=recorded, created_at=now, updated_at=now,
        translation_status="pending", chain_started_at=planned or recorded, handover_count=0, kind=body.kind,
        visible_from=planned - timedelta(minutes=body.lead_minutes) if planned is not None else None,
        plan_auto=plan_auto,
    )
    setattr(task, f"content_{body.lang}", body.content.strip())
    if body.leftover and body.leftover.strip():
        setattr(task, f"leftover_{body.lang}", body.leftover.strip())
        task.leftover_source_lang = body.lang
    lead_id = body.lead_worker_id
    member_ids = [i for i in body.worker_ids if i != lead_id]
    task_service.check_assignable(db, w, sched, team_id, (shift_date, shift_kind),
                                  set(member_ids) | ({lead_id} if lead_id else set()))
    task.workers = _load_workers(db, member_ids + ([lead_id] if lead_id else []))
    task.lead_worker_id = lead_id
    selected = task_equipment.selection(db, body, [])
    task.equipment_id = selected[0] if selected else None
    if not selected and _classification_given(body):
        raise HTTPException(400, "classification requires equipment")
    task.transferable = body.transferable
    if body.work_plan and body.work_plan.mode in planning_service.MAINTENANCE and planned is not None:
        raise HTTPException(400, "maintenance plan cannot use booking")
    task.work_plan = planning_service.save_plan(
        db, body.work_plan, None, department_id=departments.dept_of_team(db, team_id), user_id=user.id,
        anchor=planned or recorded, allow_past_anchor=True,
    )
    if body.status != "not_started" or start_at is not None or end_at is not None:
        planning_service.require_started(task.work_plan, now)
    db.add(task)
    db.flush()
    rows = task_equipment.save(db, task, selected)
    task_equipment.apply(db, rows, body.kind, _device_inputs(body, selected), reset_ai=False)
    audit.log(db, user_id=user.id, action="create", entity="task", entity_id=task.id, new={
        "content": body.content.strip(), "lang": body.lang, "team_id": team_id,
        "status": body.status, "worker_ids": member_ids, "lead_worker_id": lead_id, "equipment_id": task.equipment_id,
        "equipment_ids": selected, **({"devices": task_equipment.snapshot(rows)} if body.devices else {}),
        "kind": body.kind,
        "transferable": body.transferable,
        "work_plan": planning_service.snapshot(task.work_plan),
        "start_at": start_at, "end_at": end_at, "leftover": task.leftover_source_lang and body.leftover.strip(),
        "recorded_at": recorded, "shift": f"{shift_date} {shift_kind}",
        **({"planned_at": planned, "lead_minutes": body.lead_minutes, "plan_auto": plan_auto} if planned else {}),
    })
    task.manual_fields = []
    db.commit()
    translation_service.enqueue(task.id)  # 放进翻译队列，由后台线程翻译
    return task_service.one_out(db, task_service.get_task_or_404(db, task.id), user)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, db: Session = Depends(get_db),
                user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    task = task_service.get_task_or_404(db, task_id, lock=True)
    data = body.model_dump(exclude_unset=True)
    editing_plan = bool(data.keys() & {"planned_at", "lead_minutes", "plan_auto"})
    w = permissions.who(db, user)
    if editing_plan:
        permissions.require(task_service.visible(w, task))
    if editing_plan and (task.status != "not_started" or task.source_task_id is not None or task.handover_count or
                         task.project_id is not None or task.inspection_id is not None):
        raise HTTPException(400, "this task cannot change its booking")
    if not task_service.task_perms(w, task)["edit"]:
        edge = None
        if data and data.keys() <= {"lead_worker_id", "worker_ids"} and task.source_task_id is not None:
            edge = db.scalar(select(TaskHandover).where(TaskHandover.to_task_id == task.id))
        if not task_service.can_assign_round(w, task, edge):
            task_service.require(db, task, user, "edit")
    if "work_plan" in data and task.project_id is not None:
        raise HTTPException(400, "change work plan on project")
    lang = body.lang or user.lang
    changes: dict = {}
    text_changed: dict[str, bool] = {}  # 字段 → 是否重新翻译
    if "content" in data:
        if not data["content"] or not data["content"].strip():
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "content required")
        c, rt = _text_changes("content", task, data["content"], lang, body.retranslate)
        if c:
            changes |= c
            text_changed["content"] = rt
    if "leftover" in data:
        c, rt = _text_changes("leftover", task, data["leftover"], body.leftover_lang or lang, body.retranslate)
        if c:
            changes |= c
            text_changed["leftover"] = rt
    for f in ("start_at", "end_at"):
        if f in data:
            changes[f] = task_service.to_utc(data[f])
    if "end_at" in changes:
        changes["end_at"] = _end_not_future(changes["end_at"], utcnow())
        if changes["end_at"] is None and task_service.is_paused(task):  # 清掉结束时间 = 取消暂停
            _check_shift_start(db, task, utcnow())
    if data.get("transferable") is not None:
        changes["transferable"] = data["transferable"]
    if data.get("kind") is not None:
        changes["kind"] = data["kind"]
    kind = changes.get("kind", task.kind)
    previous_rows = task_equipment.rows(db, [task])[task.id]
    previous = [r.equipment_id for r in previous_rows]
    before = task_equipment.snapshot(previous_rows)
    selected = previous
    if {"equipment_id", "equipment_ids", "devices"} & data.keys():
        selected = task_equipment.selection(db, body, previous)
    if not selected and _classification_given(body):
        raise HTTPException(400, "classification requires equipment")
    rows = task_equipment.save(db, task, selected) if selected != previous else previous_rows
    if selected != previous:
        changes["equipment_id"] = task.equipment_id  # save() 已经改了，这里只为留痕
        task.equipment_id = previous[0] if previous else None
        audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                  field="equipment_ids", old=previous, new=selected)
    # 内容或类型变了：模型猜的部件 / 故障类别作废，后台重新判断（人改过的不动）
    task_equipment.apply(db, rows, kind, _device_inputs(body, selected),
                         reset_ai=kind != task.kind or any(text_changed.values()))
    after = task_equipment.snapshot(rows)
    devices_changed = before != after and [d["equipment_id"] for d in before] == [d["equipment_id"] for d in after]
    if devices_changed or (selected != previous and any(d["result"] or d["part_id"] for d in before + after)):
        audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                  field="devices", old=before, new=after)
    selection_changed = selected != previous or before != after
    planned = task_service.aware(task.chain_started_at) if task.visible_from is not None else None
    plan_auto = task.plan_auto
    if editing_plan:
        previous_plan = planned
        if "planned_at" in data:
            planned = task_service.to_utc(body.planned_at)
        sched = w.sched or load_schedule(db)
        team = sched.team(task.team_id)
        if planned is None:
            _check_plan_permission(w, task.team_id, team.dept)
            local = task_service.aware(task.recorded_at).astimezone(get_settings().tz).replace(tzinfo=None)
            day, kind = sched.recording_slot(team, local)
            plan_auto = False
            changes.update(visible_from=None, chain_started_at=task.recorded_at, plan_auto=False,
                           shift_date=day, shift_kind=kind)
        else:
            if "planned_at" in data:
                _check_plan_time(planned, utcnow())
            plan_auto = data.get("plan_auto", task.plan_auto)
            slot = _booking_slot(db, sched, w, planned, None if plan_auto else task.team_id, dept)
            lead = data.get("lead_minutes", (previous_plan - task_service.aware(task.visible_from)) // timedelta(minutes=1)
                            if previous_plan else body.lead_minutes)
            changes.update(visible_from=planned - timedelta(minutes=lead), chain_started_at=planned,
                           plan_auto=plan_auto, team_id=slot.team_id, origin_team_id=slot.team_id,
                           shift_date=slot.shift_date, shift_kind=slot.shift_kind)

    if (planned is not None and task.status == "not_started" and
            task.project_id is None and task.inspection_id is None):
        _check_booking_times(task.status, changes.get("start_at", task.start_at),
                             changes.get("end_at", task.end_at))
        members = task.workers if body.worker_ids is None else body.worker_ids
        if plan_auto and (members or
                          data.get("lead_worker_id", task.lead_worker_id) is not None):
            raise HTTPException(400, "automatic booking cannot have assigned workers")

    start = changes.get("start_at", task.start_at)
    end = changes.get("end_at", task.end_at)
    _check_times(task_service.aware(start) if start else None, task_service.aware(end) if end else None)

    changed_plan = False
    if "work_plan" in data:
        value = body.work_plan
        if value and value.mode in planning_service.MAINTENANCE and planned is not None:
            raise HTTPException(400, "maintenance plan cannot use booking")
        chain = task_service.chain_task_ids(db, task)
        started = db.scalar(select(Task.id).where(Task.id.in_(chain), Task.start_at.is_not(None)).limit(1)) is not None
        old_plan = planning_service.snapshot(task.work_plan)
        plan = planning_service.save_plan(db, value, task.work_plan,
            department_id=departments.dept_of_team(db, task.team_id), user_id=user.id,
            anchor=planned or utcnow(), started=started)
        task.work_plan = plan
        # 给已有的跨班段第一次设工期时，也把整条链接到同一份计划。
        if plan is not None:
            for segment in db.scalars(select(Task).where(Task.id.in_(chain))):
                segment.work_plan = plan
        new_plan = planning_service.snapshot(plan)
        changed_plan = old_plan != new_plan
        if changed_plan:
            audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                      field="work_plan", old=old_plan, new=new_plan)
    if start is not None:
        planning_service.require_started(task.work_plan, utcnow())
    if (editing_plan and "planned_at" in data and task.work_plan and task.work_plan.mode == "duration"
            and task.status == "not_started" and task.start_at is None):
        planning_service.move_duration_start(db, task.work_plan, planned or utcnow(), user.id)
        changed_plan = True
    changed = audit.log_changes(db, task, changes, user_id=user.id, entity="task", entity_id=task.id)
    changed |= changed_plan or selection_changed
    for field, rt in text_changed.items():
        translation_service.mark_text_changed(task, field, retranslate=rt)

    # 带队人员 / 参与人员（带队人也放进 workers，按「参与」统计时自动算上）
    if editing_plan or data.get("worker_ids") is not None or "lead_worker_id" in data:
        old_lead = task.lead_worker_id
        old_members = [w.id for w in task.workers if w.id != old_lead]
        new_lead = data["lead_worker_id"] if "lead_worker_id" in data else old_lead
        new_members = data["worker_ids"] if data.get("worker_ids") is not None else old_members
        changed |= _set_workers(db, task, user, w, new_lead, new_members,
                                check_all=editing_plan and planned is not None)
    if changed:
        work_periods.fit(db, task)  # 起止时间、人员改了：单独设的时间跟着剪
        task.updated_by = user.id
        task.updated_at = utcnow()
    db.commit()
    if task.translation_status == "pending" or translation_service.needs_classify(db, task):
        translation_service.enqueue(task.id)
        db.expire_all()
    return task_service.tasks_out(db, [task_service.get_task_or_404(db, task.id)], user, who=w)[0]


def _classification_given(body) -> bool:
    legacy = {"equipment_part_id", "fault_category"} & body.model_fields_set
    return bool(legacy) or any({"result", "part_id", "fault_category"} & d.model_fields_set for d in body.devices or [])


def _device_inputs(body, selected: list[int]) -> dict:
    """{设备 id: 这台要改的}。旧客户端顶层的 equipment_part_id / fault_category 算第一台的。"""
    inputs = {d.equipment_id: d for d in body.devices or []}
    legacy = {"equipment_part_id", "fault_category"} & body.model_fields_set
    if legacy and selected:
        first = inputs.get(selected[0])
        values = first.model_dump(exclude_unset=True) if first else {"equipment_id": selected[0]}
        if "equipment_part_id" in legacy:
            values["part_id"] = body.equipment_part_id
        if "fault_category" in legacy:
            values["fault_category"] = body.fault_category
        inputs[selected[0]] = TaskDeviceIn(**values)
    return inputs


@router.put("/tasks/{task_id}/devices", response_model=TaskOut)
def set_devices(task_id: int, body: TaskDevicesIn, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    """在任务详情里填每台设备的检查结果 / 部件 / 故障类别（不增删设备）。能开始 / 完成或修改这条任务的人能填。"""
    task = task_service.get_task_or_404(db, task_id, lock=True)
    perms = task_service.task_perms(permissions.who(db, user), task)
    permissions.require(perms["edit"] or perms["status"])
    rows = task_equipment.rows(db, [task])[task.id]
    linked = {r.equipment_id for r in rows}
    if any(d.equipment_id not in linked for d in body.devices):
        raise HTTPException(400, "unknown equipment")
    before = task_equipment.snapshot(rows)
    task_equipment.apply(db, rows, task.kind, {d.equipment_id: d for d in body.devices}, reset_ai=False)
    after = task_equipment.snapshot(rows)
    if before != after:
        audit.log(db, user_id=user.id, action="update", entity="task", entity_id=task.id,
                  field="devices", old=before, new=after)
        task.updated_by = user.id
        task.updated_at = utcnow()
    db.commit()
    if translation_service.needs_classify(db, task):
        translation_service.enqueue(task.id)
        db.expire_all()
    return task_service.one_out(db, task_service.get_task_or_404(db, task.id), user)


@router.post("/tasks/{task_id}/takeover", response_model=TaskOut)
def takeover(task_id: int, body: TaskTakeover, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    from .handover import perform_handover

    task = task_service.get_task_or_404(db, task_id, lock=True)
    if task.status not in task_service.OPEN:
        raise HTTPException(409, f"task is {task.status}")
    now = utcnow()
    sched = load_schedule(db)
    target = project_service.handover_target(task, sched, now)
    if not target or target.phase != "ready":
        raise HTTPException(409, "task is not ready for takeover")
    w = permissions.who(db, user)
    permissions.require(task_service.can_takeover(w, target), "not your team's task")
    created, = perform_handover(db, [task], target.team_id, None, body.lang or user.lang, user.id,
                                receiving_slot=target.slot, now=now, now_local=project_service.to_local(now), sched=sched)
    start = min(now, max(target.end, task_service.to_utc(body.start_at) or now))
    audit.log_changes(db, created, {"status": "in_progress", "start_at": start},
                      user_id=user.id, entity="task", entity_id=created.id, action="status")
    db.commit()
    if created.translation_status == "pending":
        translation_service.enqueue(created.id)
    return task_service.tasks_out(db, [created], user, who=w, sched=sched, now=now)[0]


def _check_shift_start(db, task, now, at=None):
    """下班后原班不能再开工：从下班起，到自动移交为止（ready 含 AUTO_LAG）；定时任务坏了没移交的，过后原班照常能干。"""
    if not project_service.handover_candidate(task, now):
        return
    target = project_service.handover_target(task, load_schedule(db), now)
    if target and target.phase == "ready" and (at is None or task_service.to_utc(at) >= target.end):
        raise HTTPException(409, "shift is over; take over the task instead")


@router.post("/tasks/{task_id}/status", response_model=TaskOut)
def change_status(task_id: int, body: TaskStatusChange, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    task = task_service.get_task_or_404(db, task_id, lock=True)
    new = body.status
    if new == task.status and body.expect is not None:
        return _detail(db, task, user)  # 离线发件箱重发（上次其实已经成功，只是没收到回应）
    w = task_service.require(db, task, user, "status")
    if new == task.status:
        return task_service.one_out(db, task, user)
    if body.expect is not None and body.expect != task.status:
        # 离线期间别人已经改了这条任务的状态
        raise HTTPException(status.HTTP_409_CONFLICT, f"task status changed meanwhile ({task.status})")
    if new not in TRANSITIONS.get(task.status, set()):
        raise HTTPException(status.HTTP_409_CONFLICT, f"cannot go from {task.status} to {new}")
    server_now = now = utcnow()
    if task.status == "not_started" and new == "in_progress":
        # 离线补报：点的时间和自己选的开始时间都要在下班前
        _check_shift_start(db, task, now, body.at and max(task_service.to_utc(x) for x in (body.at, body.start_at) if x))
    if new in ("in_progress", "done"):
        planning_service.require_started(task.work_plan, now)
    if body.at is not None:  # 离线时点的：按点的时间记，但不能晚于现在、不早于 3 天前 / 任务录入时间
        at = task_service.to_utc(body.at)
        created = task.created_at
        if created is not None and created.tzinfo is None:  # SQLite 读出来没有时区，存的是 UTC
            created = created.replace(tzinfo=timezone.utc)
        lo = max(now - timedelta(days=3), created or now - timedelta(days=3))
        now = min(max(at, lo), now)
    changes: dict = {"status": new}
    chosen_start = None
    if body.start_at is not None and task.start_at is None and new in ("in_progress", "done"):
        # 自己选的开始时间：不早于这一段录入 / 移交过来的时间，不晚于现在
        created = task_service.aware(task.created_at) if task.created_at else None
        chosen_start = min(task_service.to_utc(body.start_at), server_now)
        if created is not None:
            chosen_start = max(chosen_start, created)
    if new == "in_progress" and task.start_at is None:
        changes["start_at"] = chosen_start or now
    if new == "done":
        if chosen_start is not None:
            changes["start_at"] = chosen_start
        if body.end_at is not None:
            end = _end_not_future(body.end_at, server_now)
            _check_times(chosen_start or (task_service.aware(task.start_at) if task.start_at else None), end)
            changes["end_at"] = end
        elif task.end_at is None:
            begun = chosen_start or (task_service.aware(task.start_at) if task.start_at else None)
            changes["end_at"] = max(now, begun) if begun else now
        if task.start_at is None and chosen_start is None:
            changes["start_at"] = changes.get("end_at", task.end_at)
        changes["confirmed_by"] = user.id
        changes["confirmed_at"] = now
        task.experience_at = server_now
    if task.status == "done":  # 重新打开：清除完成信息
        task.experience_at = None
        reopen(db, task.id, server_now)
        changes |= {"end_at": None, "confirmed_by": None, "confirmed_at": None}
    if new == "not_started":
        changes.update(start_at=None, end_at=None)
    sched = w.sched
    if task.status == "not_started" and new in ("in_progress", "done") and task_service.stays_with_team(task, now):
        # 使用最终写入的时间（含离线点按、手填或编辑时已填的时间），与状态一起留痕。
        at = changes.get("start_at", task.start_at) or changes.get("end_at", task.end_at) or now
        sched = sched or load_schedule(db)
        day, kind = task_service.start_slot(task, sched, task_service.aware(at))
        changes.update(shift_date=day, shift_kind=kind)
    audit.log_changes(db, task, changes, user_id=user.id, entity="task", entity_id=task.id,
                      action="status")
    work_periods.fit(db, task)  # 起止时间变了（完成、重新打开、退回未开始），单独设的时间跟着剪
    task.updated_by = user.id
    task.updated_at = now
    db.commit()
    return task_service.tasks_out(db, [task], user, who=w, sched=sched, now=server_now)[0]


@router.post("/tasks/{task_id}/pause", response_model=TaskOut)
def pause_task(task_id: int, body: TaskPause, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    task = task_service.get_task_or_404(db, task_id, lock=True)
    task_service.require(db, task, user, "status")
    if task.status != "in_progress":
        raise HTTPException(409, f"task is {task.status}")
    now = utcnow()
    end = None
    if body.action == "pause":
        end = _end_not_future(body.end_at, now) or now
        if task.end_at is not None and end == now:
            # 未指定时间或客户端时钟略快，重发沿用首次暂停时间。仍可显式修正历史时间。
            return task_service.one_out(db, task, user)
        if task.start_at is None:
            raise HTTPException(400, "segment has no start time")
        _check_times(task_service.aware(task.start_at), end)
    else:
        _check_shift_start(db, task, now)
    if audit.log_changes(db, task, {"end_at": end}, user_id=user.id, entity="task",
                         entity_id=task.id, action=body.action):
        work_periods.fit(db, task)
        task.updated_by = user.id
        task.updated_at = now
    db.commit()
    return task_service.one_out(db, task, user)


@router.post("/tasks/{task_id}/continue", response_model=TaskOut)
def continue_task(task_id: int, body: TaskContinue, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    from .handover import perform_handover

    task = task_service.get_task_or_404(db, task_id, lock=True)
    w = permissions.who(db, user)
    perms = task_service.task_perms(w, task)
    permissions.require(perms["status"] or perms["edit"] or task_service.visible(w, task), "not your team's task")
    if task.status != "in_progress":
        raise HTTPException(409, f"task is {task.status}")
    _check_shift_start(db, task, utcnow())
    sched = load_schedule(db)
    if not (perms["status"] or perms["edit"]) and project_service.handover_target(task, sched, utcnow()):
        raise HTTPException(409, "task is not ready for takeover")  # 提前到岗的接班人：换班前只能看
    now = local_now()
    (target, d, k), on_duty = task_service.continuation_slot(db, sched, w, now)
    if body.team_id is not None:
        if sched.team(body.team_id) is None:
            raise HTTPException(400, "team not found")
        permissions.require(body.team_id in task_service.continuation_teams(w, sched))
        target = body.team_id
        d, k = sched.receiving_slot(sched.team(target), now)
    permissions.require(task_service.can_continue(w, task, target, on_duty), "not your team's task")
    if target is None:
        raise HTTPException(400, "no continuation team; select a team")
    if db.scalar(select(TaskHandover.id).where(TaskHandover.from_task_id == task.id)) is not None:
        raise HTTPException(409, "task already has a following segment")
    created, = perform_handover(db, [task], target, None, user.lang, user.id, end_at=body.end_at,
                                now_local=now, kind="continue", receiving_slot=(d, k), now=utcnow())
    db.commit()
    if created.translation_status == "pending":
        translation_service.enqueue(created.id)
    return task_service.one_out(db, created, user)


@router.get("/tasks/{task_id}/history", response_model=list[HistoryOut])
def task_history(task_id: int, lang: str = Query(default="zh", pattern="^(zh|sr|en)$"),
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = task_service.get_task_or_404(db, task_id)
    task_service.require_detail(db, task, permissions.who(db, user), utcnow())
    names = task_service.names(db)
    rows = db.scalars(select(AuditLog).where(AuditLog.entity == "task", AuditLog.entity_id == str(task_id))
                      .order_by(AuditLog.id)).all()
    devices = audit.DeviceNames(db, rows, lang)
    return [HistoryOut(**AuditOut.model_validate(r).model_dump(), user_name=names.get(r.user_id),
                       **devices.for_row(r))
            for r in rows]


# ---------------- 图片 ----------------
@router.post("/tasks/{task_id}/attachments", response_model=AttachmentOut, status_code=201)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    client_id: str = Form(..., pattern=r"^[0-9a-fA-F-]{36}$"),
    last_modified: int | None = Form(default=None),  # 浏览器 File.lastModified（毫秒）
    exif_datetime: str | None = Form(default=None, max_length=40),  # 手机压缩前读出的 EXIF 拍摄时间
    exif_offset: str | None = Form(default=None, max_length=10),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    s = get_settings()
    names = task_service.names(db)
    existing = db.scalar(select(Attachment).where(Attachment.client_id == client_id))
    if existing is not None:
        if existing.task_id != task_id:
            raise HTTPException(status.HTTP_409_CONFLICT, "client_id already used")
        return task_service.att_out(existing, names)

    task = task_service.get_task_or_404(db, task_id)
    task_service.require(db, task, user, "photo")
    if len(task.attachments) >= s.max_photos_per_task:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "too many photos")
    data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "file too large")

    now = utcnow()
    mtime = datetime.fromtimestamp(last_modified / 1000, timezone.utc) if last_modified else None
    try:
        p = process_upload(data, _upload_root(), s.tz, mtime, now,
                           client_exif=parse_exif_datetime(exif_datetime, exif_offset, s.tz))
    except InvalidImage:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "not a supported image")

    a = Attachment(
        client_id=client_id, task_id=task.id, filename=(file.filename or "photo")[:255],
        content_type=p.content_type, size=len(data), width=p.width, height=p.height,
        path_original=p.original_rel, path_view=p.view_rel, path_thumb=p.thumb_rel,
        taken_at=p.taken_at.astimezone(timezone.utc), taken_at_source=p.taken_at_source,
        uploaded_by=user.id, uploaded_at=now,
    )
    db.add(a)
    db.flush()
    audit.log(db, user_id=user.id, action="attach", entity="task", entity_id=task.id,
              field="attachments", new=a.filename,
              extra={"attachment_id": a.id, "taken_at": a.taken_at.isoformat(),
                     "taken_at_source": a.taken_at_source, "size": a.size})
    task.updated_by = user.id
    task.updated_at = now
    db.commit()
    return task_service.att_out(a, names)


@router.delete("/attachments/{att_id}", status_code=204)
def delete_attachment(att_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    a = db.get(Attachment, att_id)
    if a is None or a.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    task = task_service.get_task_or_404(db, a.task_id)
    permissions.require(task_service.photo_delete_ok(permissions.who(db, user), task, a), "not your team's task")
    a.deleted_at = utcnow()
    a.deleted_by = user.id
    audit.log(db, user_id=user.id, action="detach", entity="task", entity_id=task.id,
              field="attachments", old=a.filename, extra={"attachment_id": a.id})
    task.updated_by = user.id
    task.updated_at = a.deleted_at
    db.commit()


@router.get("/files/{att_id}/{variant}", include_in_schema=False)
def get_file(att_id: int, variant: str, t: str, db: Session = Depends(get_db)):
    if variant not in ("thumb", "view", "original") or not verify_file_token(t, att_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    a = db.get(Attachment, att_id)
    if a is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    headers = {"Cache-Control": "private, max-age=43200"}
    if variant == "original":
        from .. import storage_service

        path = storage_service.original_file(a)
        if path is None or not path.is_file():  # 原图已归档、归档盘没接上 → 先给浏览图
            path = _upload_root() / a.path_view
            if not path.is_file():
                raise HTTPException(status.HTTP_404_NOT_FOUND)
            return FileResponse(path, media_type="image/jpeg", headers=headers | {"X-Original-Archived": "1"})
        return FileResponse(path, media_type=a.content_type, filename=a.filename, headers=headers)
    path = _upload_root() / (a.path_thumb if variant == "thumb" else a.path_view)
    if not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return FileResponse(path, media_type="image/jpeg", headers=headers)

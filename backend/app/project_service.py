"""项目和子项目。

子项目就是普通任务（tasks.project_id）。一个子项目移交后，原任务变「已移交」、接班班组得到一条新任务（也带 project_id），
所以统计时只看「没被移交出去」的那条（链条的最新一条）。
项目完成 = 每个子项目都已完成或已废弃。
可移交的项目：子项目所在班次结束 AUTO_GRACE 分钟后还没做完、而且那个班组现在不在班，系统自动移交给此刻在班的班组。
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager

from . import attendance_service as att
from . import audit, departments, planning_service, translation_service
from .db import SessionLocal
from .models import Project, Task, Worker, utcnow
from .schedule_service import load_schedule, local_now
from .schemas import TakeoverInfo
from .shifts import Schedule
from .worker_history import Timelines

OPEN = ("not_started", "in_progress")


def _aware(d: datetime | None) -> datetime | None:
    if d is not None and d.tzinfo is None:
        return d.replace(tzinfo=timezone.utc)
    return d


def to_local(d: datetime) -> datetime:
    """UTC → 工厂当地时间（naive，和排班引擎一致）。"""
    from .config import get_settings

    return _aware(d).astimezone(get_settings().tz).replace(tzinfo=None)


PREVIEW = timedelta(minutes=15)
AUTO_GRACE = timedelta(minutes=30)
AUTO_LAG = timedelta(minutes=2)  # 定时任务每分钟才跑一次：到点后、真的转走之前仍算「可接班」，免得两边都看不到


@dataclass
class Progress:
    total: int = 0
    done: int = 0
    discarded: int = 0

    @property
    def open(self) -> int:
        return self.total - self.done - self.discarded

    @property
    def closed(self) -> bool:
        return self.total > 0 and self.open == 0


def progress(db: Session, project_ids: list[int]) -> dict[int, Progress]:
    out = {pid: Progress() for pid in project_ids}
    if not project_ids:
        return out
    rows = db.execute(select(Task.project_id, Task.status, func.count()).where(
        Task.project_id.in_(project_ids), Task.status != "handed_over").group_by(Task.project_id, Task.status)).all()
    for pid, st, n in rows:
        p = out[pid]
        p.total += n
        if st == "done":
            p.done += n
        elif st == "discarded":
            p.discarded += n
    return out


def refresh_closed(db: Session, project: Project, prog: Progress | None = None) -> bool:
    """按子项目状态更新项目的完成时间。返回是否有变化。"""
    prog = prog or progress(db, [project.id])[project.id]
    if project.closed_empty and prog.total == 0:
        return False  # 当班自己加小项目的项目，下班时一个都没有 → 已关闭为「本班无」
    if prog.closed and project.closed_at is None:
        project.closed_at = utcnow()
        audit.log(db, user_id=None, action="close", entity="project", entity_id=project.id,
                  new={"done": prog.done, "discarded": prog.discarded})
        return True
    if not prog.closed and project.closed_at is not None:
        project.closed_at = None  # 又加了子项目 / 重新打开了
        return True
    return False


def next_slot_of_worker(db: Session, sched, worker: Worker, now_local: datetime, days: int = 21) -> tuple[date, str] | None:
    """这个人从现在起下一个（或正在上的）班：按出勤算（含个人排班、调班、请假）。"""
    d0, _k = sched.shift_at(now_local)
    eff = att.effective(db, [worker], d0 - timedelta(days=1), d0 + timedelta(days=days), sched)[worker.id]
    for d in sorted(eff):
        a = eff[d]
        if a.status == "present" and a.shift_kind and sched.shift_window(d, a.shift_kind)[1] > now_local:
            return d, a.shift_kind
    return None


def create_sub(db: Session, project: Project, content: str, lang: str, user_id: int, *, team_id: int | None = None,
               worker: Worker | None = None, slot: tuple[date, str] | None = None, recorded_at: datetime | None = None,
               inspection_id: int | None = None, log_user: int | None | bool = True) -> Task:
    """加一个子项目（不 commit）：分给班组（班长再安排人），或直接分给某个人（带队人 = 这个人）。
    项目有还没到的计划开始时间：归属开始时间那个班，到「开始时间 - 提前分钟」才出现在待办里（visible_from）。
    「小项目由当班自己添加」的项目：归属项目的那个班。"""
    sched = load_schedule(db)
    now = utcnow()
    start = _aware(project.start_at)
    future = start is not None and start > now
    now_local = to_local(start) if future else local_now()
    if project.open_items and project.shift_date and slot is None and worker is None:
        slot = (project.shift_date, project.shift_kind)
    if worker is not None:
        team_id = Timelines(db, [worker]).on(worker.id, now_local.date()).team_id or worker.team_id
        from . import roster
        if (cur := roster.current(db, sched, worker, now_local)) is not None:
            # 他此刻在当前班次在岗（含时间段跨进这个班的）：归这个班，和录任务同一个规则（app/roster.py）
            d, k, p = cur
            team_id, slot = roster.slot_team(sched, p, worker, d, k) or team_id, (d, k)
        else:
            slot = next_slot_of_worker(db, sched, worker, now_local) or slot
    team = sched.team(team_id)
    if team:
        departments.require_active(db, team.dept)
    if slot is None:
        try:
            slot = sched.receiving_slot(team, now_local) if team else sched.shift_at(now_local)
        except ValueError:  # 不固定班组没安排班：先挂在当前班次
            slot = sched.shift_at(now_local)
    t = Task(
        client_id=str(uuid.uuid4()), source_lang=lang, team_id=team_id, origin_team_id=team_id,
        project_id=project.id, inspection_id=inspection_id, status="not_started", shift_date=slot[0], shift_kind=slot[1],
        work_plan_id=project.work_plan_id, equipment_id=project.equipment_id,
        created_by=user_id, updated_by=user_id, recorded_at=recorded_at or now, created_at=now, updated_at=now,
        translation_status="pending", chain_started_at=start if future else (recorded_at or now), handover_count=0,
        manual_fields=[], kind="inspection" if inspection_id else "other",
        visible_from=start - timedelta(minutes=project.lead_minutes or 0) if future else None,
    )
    setattr(t, f"content_{lang}", content.strip())
    if worker is not None:
        t.workers = [worker]
        t.lead_worker_id = worker.id
    db.add(t)
    db.flush()
    if project.equipment_id:
        from . import task_equipment

        task_equipment.save(db, t, [project.equipment_id])
    audit.log(db, user_id=user_id if log_user is True else log_user, action="create" if log_user is not None else "auto_create",
              entity="task", entity_id=t.id, new={
        "content": content.strip(), "lang": lang, "team_id": team_id, "project_id": project.id,
        "equipment_id": project.equipment_id,
        "lead_worker_id": worker.id if worker else None, "shift": f"{slot[0]} {slot[1]}"})
    return t


def reschedule_subs(db: Session, project: Project) -> None:
    """改了计划开始时间 / 提前分钟：还没开始的子项目重新算归属的班和出现时间（已经开始的不动）。"""
    sched = load_schedule(db)
    now = utcnow()
    start = _aware(project.start_at)
    future = start is not None and start > now
    at = to_local(start) if future else local_now()
    for t in db.scalars(select(Task).where(Task.project_id == project.id, Task.status == "not_started",
                                           Task.source_task_id.is_(None), Task.handover_count == 0)):
        team = sched.team(t.team_id)
        worker = db.get(Worker, t.lead_worker_id) if t.lead_worker_id else None
        slot = next_slot_of_worker(db, sched, worker, at) if worker else None
        if slot is None:
            try:
                slot = sched.receiving_slot(team, at) if team else sched.shift_at(at)
            except ValueError:
                slot = sched.shift_at(at)
        t.shift_date, t.shift_kind = slot
        t.visible_from = start - timedelta(minutes=project.lead_minutes or 0) if future else None
        t.chain_started_at = start if future else t.recorded_at


# ---------------- 自动移交 ----------------
def handover_candidate(task: Task, now: datetime) -> bool:
    from .task_service import can_transfer

    return bool(task.project_id and task.status in OPEN and can_transfer(task) and task.project
                and not planning_service.waiting(task.work_plan, now)
                and (task.visible_from is None or _aware(task.visible_from) <= now))


def handover_phase(end: datetime, now: datetime, *, auto: bool = False) -> str | None:
    """都用 UTC，按实际经过的分钟数算。"""
    if now < end - PREVIEW:
        return None
    if now < end:
        return "preview"
    return "ready" if now < end + AUTO_GRACE + (timedelta(0) if auto else AUTO_LAG) else "auto"


@dataclass
class HandoverTarget:
    phase: str
    team_id: int
    slot: tuple[date, str]
    end: datetime

    def info(self) -> TakeoverInfo:
        return TakeoverInfo(phase=self.phase, to_team_id=self.team_id, shift_date=self.slot[0],
                            shift_kind=self.slot[1], auto_at=self.end + AUTO_GRACE)


def handover_target(task: Task, sched: Schedule, now: datetime, *, auto: bool = False) -> HandoverTarget | None:
    """班前预览、人工接班和自动移交共用同一套目标判定。"""
    from .task_service import to_utc

    if not handover_candidate(task, now):
        return None
    end = to_utc(sched.shift_window(task.shift_date, task.shift_kind)[1])
    phase = handover_phase(end, now, auto=auto)
    if phase is None or (phase == "auto") != auto:
        return None
    team = sched.team(task.team_id)
    if team is None:
        return None
    slot = sched.next_shift(task.shift_date, task.shift_kind) if phase == "preview" else sched.shift_at(to_local(now))
    if sched.is_on(team, *slot):
        return None
    target = sched.main_team_on(*slot, team.dept)
    if target is None or target.id == team.id:
        return None
    return HandoverTarget(phase, target.id, slot, end)


def due_for_auto_handover(db: Session, now_local: datetime, *, sched: Schedule | None = None) -> list[Task]:
    """暂停的子项目也照样移交，上一段按暂停时间结束。"""
    from .task_service import to_utc, visible_now

    now = to_utc(now_local)
    rows = db.scalars(select(Task).join(Task.project).options(contains_eager(Task.project)).where(
        Task.status.in_(OPEN), Project.transferable.is_(True), Task.transferable.is_(True),
        visible_now(now))).all()
    if not rows:
        return []
    sched = sched or load_schedule(db)
    return [t for t in rows if handover_target(t, sched, now, auto=True)]


def auto_handover(db: Session, now_local: datetime | None = None) -> list[Task]:
    """锁定后重新判定，已接班或补完成的任务不会再次移交。"""
    from .routers.handover import perform_handover
    from .task_service import to_utc

    now_local = now_local or local_now()
    now = to_utc(now_local)
    sched = load_schedule(db)
    created = []
    for candidate in due_for_auto_handover(db, now_local, sched=sched):
        t = db.get(Task, candidate.id, with_for_update={"of": Task}, populate_existing=True)
        target = handover_target(t, sched, now, auto=True) if t else None
        if target:
            created += perform_handover(db, [t], target.team_id, None, t.source_lang, t.project.updated_by,
                                        auto=True, now_local=now_local, receiving_slot=target.slot, sched=sched)
    return created


def close_empty_open_projects(db: Session, now_local: datetime | None = None) -> list[Project]:
    """「小项目由当班自己添加」的项目：所属的班下班 AUTO_GRACE 以后一个小项目都没有 → 关闭为「本班无」。"""
    now_local = now_local or local_now()
    sched = load_schedule(db)
    rows = db.scalars(select(Project).where(Project.open_items.is_(True), Project.closed_at.is_(None),
                                            Project.shift_date.is_not(None))).all()
    prog = progress(db, [p.id for p in rows])
    out = []
    for p in rows:
        if prog[p.id].total:
            continue
        if now_local >= sched.shift_window(p.shift_date, p.shift_kind)[1] + AUTO_GRACE:
            p.closed_at, p.closed_empty = utcnow(), True
            audit.log(db, user_id=None, action="close", entity="project", entity_id=p.id, new={"empty": True})
            out.append(p)
    return out


def auto_handover_job() -> None:
    """定时任务（每分钟）。"""
    import logging

    try:
        with SessionLocal() as db:
            if close_empty_open_projects(db):
                db.commit()
            created = auto_handover(db)
            if created:
                db.commit()
                for t in created:
                    if t.translation_status == "pending":
                        translation_service.enqueue(t.id)
    except Exception:  # noqa: BLE001 —— 定时任务出错不能把调度器弄停
        logging.getLogger("projects").exception("auto handover failed")

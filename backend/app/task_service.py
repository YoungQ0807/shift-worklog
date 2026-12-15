"""任务查询、权限、可分配人员和响应数据。"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from . import app_settings, permissions, planning_service, roster
from .config import get_settings
from .models import Attachment, InspectionTemplate, Task, TaskHandover, User, Worker, utcnow
from .schemas import AttachmentOut, EquipmentBrief, HandoverInfo, ProjectBrief, TaskOut, Trilingual, WorkerOut
from .security import file_token
from .shifts import Schedule


LANGS = ("zh", "sr", "en")
TERMINAL = {"handed_over", "discarded"}
OPEN = ("not_started", "in_progress")


def to_utc(d: datetime | None) -> datetime | None:
    """无时区的输入按工厂时区理解，统一转成 UTC。"""
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=get_settings().tz)
    return d.astimezone(timezone.utc)


def names(db: Session) -> dict[int, str]:
    return dict(db.execute(select(User.id, User.full_name)).all())


def att_out(a: Attachment, names: dict[int, str], can_delete: bool = False) -> AttachmentOut:
    t = file_token(a.id)
    base = f"/api/files/{a.id}"
    return AttachmentOut(
        id=a.id, client_id=a.client_id, filename=a.filename, width=a.width, height=a.height,
        taken_at=a.taken_at, taken_at_source=a.taken_at_source, uploaded_by=a.uploaded_by,
        uploaded_by_name=names.get(a.uploaded_by, ""), uploaded_at=a.uploaded_at,
        url_thumb=f"{base}/thumb?t={t}", url_view=f"{base}/view?t={t}",
        url_original=f"{base}/original?t={t}", can_delete=can_delete,
    )


def editable_team_ids(db: Session, user: User) -> set[int] | None:
    """本班组 + 合并显示的班组。None = 管理员（全部）。"""
    if user.role == "admin":
        return None
    team_id = permissions.who(db, user).group
    return set(team_id or set())


def task_perms(w: "permissions.Who | None", task: Task) -> dict[str, bool]:
    """当前用户对这条任务能做什么（按角色权限）。已完成的任务要有「改已完成的任务」权限；已移交 / 已废弃的不能再改
    （校对译文除外）。"""
    keys = ("edit", "status", "handover", "discard", "photo", "correct", "log", "project")
    if w is None:
        return dict.fromkeys(keys, False)
    live = task.status not in TERMINAL
    open_ = task.status in OPEN
    done_ok = task.status != "done" or w.task_ok("task.edit_done", task)
    return {
        "edit": live and done_ok and w.task_ok("task.edit", task),
        "status": live and done_ok and w.task_ok("task.status", task),
        # 不可移交的任务、不可移交的项目的子项目不能移交
        "handover": open_ and w.task_ok("task.handover", task) and can_transfer(task),
        "discard": open_ and w.task_ok("task.discard", task),
        "photo": live and done_ok and w.task_ok("photo.upload", task),
        "correct": done_ok and w.task_ok("translation.correct", task),
        # 班次日志：能开始 / 完成或修改这条任务的人
        "log": live and done_ok and (w.task_ok("task.status", task) or w.task_ok("task.edit", task)),
    }


def chain_task_ids(db: Session, task: Task) -> list[int]:
    """整条移交链上各段的任务 id，从第一段到最后一段。"""
    ids = [task.id]
    parent_id = task.source_task_id
    while parent_id is not None and parent_id not in ids:
        ids.append(parent_id)
        parent_id = db.scalar(select(Task.source_task_id).where(Task.id == parent_id))
    ids.reverse()
    while True:
        child_id = db.scalar(select(TaskHandover.to_task_id).where(TaskHandover.from_task_id == ids[-1]))
        if child_id is None or child_id in ids:
            break
        ids.append(child_id)
    return ids


def is_booked(task: Task) -> bool:
    """预订的普通任务（还没开工、有计划时间；项目子项目的 visible_from 是项目计划开始，不算）。"""
    return task.status == "not_started" and task.visible_from is not None and task.project_id is None


def can_transfer(task: Task) -> bool:
    """任务自己可移交，并且（是项目子项目时）项目也可移交。"""
    return bool(task.transferable) and not (task.project_id and task.project and not task.project.transferable)


def photo_delete_ok(w: "permissions.Who | None", task: Task, a: Attachment) -> bool:
    if w is None or task.status in TERMINAL:
        return False
    if task.status == "done" and not w.task_ok("task.edit_done", task):
        return False
    s = w.scope("photo.delete")
    if s == "self":
        return a.uploaded_by == w.user.id
    return w.task_ok("photo.delete", task)


def aware(d: datetime) -> datetime:
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def is_paused(task: Task) -> bool:
    return task.status == "in_progress" and task.end_at is not None


def segment_end(sched, task: Task, now: datetime) -> datetime:
    """默认结束时间：暂停时间，或现在与下班时间中较早的一个。"""
    if is_paused(task):
        return aware(task.end_at)
    shift_end = to_utc(sched.shift_window(task.shift_date, task.shift_kind)[1])
    if task.start_at is not None and aware(task.start_at) >= shift_end:
        return now
    return min(now, shift_end)


def continuation_teams(w: "permissions.Who | None", sched: Schedule) -> list[int]:
    if w is None or w.scope("task.create") not in ("dept", "all"):
        return []
    return [team.id for team in sched.teams if w.team_ok("task.create", team.id)]


def continuation_slot(db: Session, sched: Schedule, w: "permissions.Who", local: datetime):
    """按录任务的归属规则找接续班次，同时返回录入人此刻是否在岗。"""
    worker = db.get(Worker, w.worker_id) if w.worker_id else None
    team = sched.team(w.user.team_id) if w.user.team_id is not None else None
    slot = roster.entry_slot(db, sched, worker, team, local)
    current = roster.current(db, sched, worker, local) if worker is not None else None
    return slot, current is not None


def can_continue(w: "permissions.Who | None", task: Task, team_id: int | None, on_duty: bool) -> bool:
    if task.status != "in_progress" or w is None:
        return False
    perms = task_perms(w, task)
    return perms["status"] or perms["edit"] or (on_duty and w.team_ok("task.create", team_id) and visible(w, task))


def can_assign_round(w: "permissions.Who | None", task: Task, edge: TaskHandover | None) -> bool:
    return bool(w and task.created_by == w.user.id and task.status == "not_started"
                and edge and edge.kind == "continue")


def round_numbers(incoming: dict, outgoing: dict, ids) -> dict[int, int]:
    rounds = {}
    for tid in ids:
        cur = tid
        n = 1
        while (edge := incoming.get(cur)) is not None and edge.kind == "continue":
            n += 1
            cur = edge.from_task_id
        if n > 1 or ((edge := outgoing.get(tid)) is not None and edge.kind == "continue"):
            rounds[tid] = n
    return rounds


def segment_hours(task: Task) -> float | None:
    if task.start_at is not None and task.end_at is not None:
        return (aware(task.end_at) - aware(task.start_at)).total_seconds() / 3600
    return None


@dataclass
class OutCtx:
    """把一批任务转成 TaskOut 时需要的附加数据（一次查询，避免逐条查）。"""

    names: dict[int, str]
    ho_from: dict[int, TaskHandover]  # from_task_id → 移交记录
    ho_to: dict[int, TaskHandover]  # to_task_id → 移交记录
    overdue_hours: int
    overdue_handovers: int
    now: datetime
    inspections: dict[int, str]  # 巡查项 id → 名称
    who: "permissions.Who | None"  # 当前用户的权限
    projects: dict  # 项目 id → ProjectBrief
    equipment: dict  # 设备 id → EquipmentBrief
    parts: dict
    rounds: dict[int, int]
    sched: Schedule | None
    continue_slot: tuple[int | None, bool]
    continue_targets: list[int]
    log_counts: dict = None  # 任务 id → 整条移交链上的班次日志条数
    taken_over: set = None  # 移交过来、前面的段已经开始干过的「未开始」段（显示为进行中）


def project_briefs(db: Session, ids: set[int]) -> dict:
    from . import project_service
    from .models import Project

    if not ids:
        return {}
    prog = project_service.progress(db, list(ids))
    return {p.id: ProjectBrief(id=p.id, name=Trilingual(zh=p.name_zh, sr=p.name_sr, en=p.name_en),
                               source_lang=p.source_lang, transferable=p.transferable,
                               done=prog[p.id].done + prog[p.id].discarded, total=prog[p.id].total)
            for p in db.scalars(select(Project).where(Project.id.in_(ids)))}


def equipment_briefs(db: Session, ids: set[int]) -> dict:
    from .models import Equipment

    if not ids:
        return {}
    return {e.id: EquipmentBrief(id=e.id, code=e.code, name=Trilingual(zh=e.name_zh, sr=e.name_sr, en=e.name_en),
                                 source_lang=e.source_lang)
            for e in db.scalars(select(Equipment).where(Equipment.id.in_(ids)))}


def log_counts(db: Session, tasks: list[Task]) -> dict[int, int]:
    """每条任务整条移交链（自己 + 移交前的各条）上的班次日志条数（卡片上的「📝 N」，接班的人能看出上一班写了日志）。
    往上找祖先是一层一层批量查，日志按任务一次分组计数，不会每条任务查一次。"""
    from .models import TaskLog

    parent = {t.id: t.source_task_id for t in tasks}
    todo = {p for p in parent.values() if p and p not in parent}
    while todo:
        rows = db.execute(select(Task.id, Task.source_task_id).where(Task.id.in_(todo))).all()
        parent.update(dict(rows))
        todo = {s for _i, s in rows if s and s not in parent}
    cnt = dict(db.execute(select(TaskLog.task_id, func.count()).where(
        TaskLog.task_id.in_(list(parent)), TaskLog.deleted_at.is_(None)).group_by(TaskLog.task_id)).all()) if parent else {}
    out = {}
    for t in tasks:
        n, cur, seen = 0, t.id, set()
        while cur and cur not in seen:
            seen.add(cur)
            n += cnt.get(cur, 0)
            cur = parent.get(cur)
        out[t.id] = n
    return out


def taken_over_ids(db: Session, tasks: list[Task], incoming: dict[int, TaskHandover]) -> set[int]:
    """移交过来、还没人点开始的段里，整条链前面已经有段开始干过的（用户 2026-12-15：
    已经开始的活移交过来照样算「进行中」，开始时间等接手的人点「开始」或完成时再选）。
    状态在库里仍是未开始：忙碌、自动移交、工时都不变。"""
    todo = {t.id: incoming[t.id].from_task_id for t in tasks
            if t.status == "not_started" and t.id in incoming}
    out: set[int] = set()
    seen: set[int] = set()
    while todo:  # 一层一层往前找，链一般只有几段
        srcs = set(todo.values()) - seen
        seen |= srcs
        rows = db.execute(select(Task.id, Task.start_at).where(Task.id.in_(srcs))).all() if srcs else []
        started = {i for i, s in rows if s is not None}
        prev = dict(db.execute(select(TaskHandover.to_task_id, TaskHandover.from_task_id)
                               .where(TaskHandover.to_task_id.in_(srcs - started))).all()) if srcs - started else {}
        nxt = {}
        for tid, src in todo.items():
            if src in started:
                out.add(tid)
            elif src in prev and prev[src] not in seen:
                nxt[tid] = prev[src]
        todo = nxt
    return out


def make_ctx(db: Session, tasks: list[Task], user: User | None = None,
             *, who: "permissions.Who | None" = None) -> OutCtx:
    ids = [t.id for t in tasks]
    hos = db.scalars(select(TaskHandover).where(
        or_(TaskHandover.from_task_id.in_(ids), TaskHandover.to_task_id.in_(ids)))).all() if ids else []
    incoming = {h.to_task_id: h for h in hos}
    outgoing = {h.from_task_id: h for h in hos}
    parents = {h.from_task_id for h in incoming.values() if h.kind == "continue"} - set(ids)
    if parents:
        ancestors = select(TaskHandover.from_task_id, TaskHandover.to_task_id).where(
            TaskHandover.to_task_id.in_(parents), TaskHandover.kind == "continue",
        ).cte(recursive=True)
        ancestors = ancestors.union(select(TaskHandover.from_task_id, TaskHandover.to_task_id)
                                    .join(ancestors, TaskHandover.to_task_id == ancestors.c.from_task_id)
                                    .where(TaskHandover.kind == "continue"))
        incoming.update({h.to_task_id: h for h in db.scalars(
            select(TaskHandover).join(ancestors, TaskHandover.to_task_id == ancestors.c.to_task_id)
        )})
    cfg = app_settings.get_all(db)
    insp_ids = {t.inspection_id for t in tasks if t.inspection_id}
    inspections = dict(db.execute(select(InspectionTemplate.id, InspectionTemplate.name)
                                  .where(InspectionTemplate.id.in_(insp_ids))).all()) if insp_ids else {}
    from .equipment_parts import briefs

    if who is None and user is not None:
        who = permissions.who(db, user)
    from .schedule_service import load_schedule, local_now

    sched = load_schedule(db) if any(t.status == "in_progress" for t in tasks) else None
    slot, on_duty = continuation_slot(db, sched, who, local_now()) if sched and who else ((None, None, None), False)
    return OutCtx(
        rounds=round_numbers(incoming, outgoing, ids),
        sched=sched,
        continue_slot=(slot[0], on_duty),
        continue_targets=continuation_teams(who, sched) if sched else [],
        inspections=inspections,
        who=who,
        projects=project_briefs(db, {t.project_id for t in tasks if t.project_id}),
        parts=briefs(db, {t.equipment_part_id for t in tasks if t.equipment_part_id}),
        equipment=equipment_briefs(db, {t.equipment_id for t in tasks if t.equipment_id}),
        log_counts=log_counts(db, tasks),
        taken_over=taken_over_ids(db, tasks, {h.to_task_id: h for h in hos}),
        names=names(db),
        ho_from={h.from_task_id: h for h in hos},
        ho_to={h.to_task_id: h for h in hos},
        overdue_hours=cfg["overdue_hours"],
        overdue_handovers=cfg["overdue_handovers"],
        now=utcnow(),
    )


def visible_now(now: datetime | None = None):
    """还没到显示时间的预订和计划子项目不显示（待办、人员状态忙碌）。"""
    now = now or utcnow()
    return or_(Task.visible_from.is_(None), Task.visible_from <= now) & planning_service.visible_clause(now)


def overdue_clause(db: Session, now: datetime):
    """SQL 条件：未完成且达到时长、移交次数或计划开工警示。"""
    cfg = app_settings.get_all(db)
    return planning_service.overdue_clause(now, cfg["overdue_hours"], cfg["overdue_handovers"])


def ho_info(h: TaskHandover | None, incoming: bool, names: dict[int, str]) -> HandoverInfo | None:
    if h is None:
        return None
    return HandoverInfo(
        kind=h.kind,
        team_id=h.from_team_id if incoming else h.to_team_id,
        task_id=h.from_task_id if incoming else h.to_task_id,
        default_team_id=h.default_team_id, note=h.note, note_lang=h.note_lang,
        by_name=names.get(h.by_user_id, ""), at=h.at,
    )


def task_out(task: Task, user: User, ctx: OutCtx) -> TaskOut:
    names = ctx.names
    perms = task_perms(ctx.who, task)
    age = (ctx.now - aware(task.chain_started_at)).total_seconds() / 3600
    late_start = (task.work_plan is None or task.work_plan.mode == "normal") and task.status == "not_started" and task.visible_from is not None and age >= 0
    overdue = planning_service.is_overdue(task, ctx.now, ctx.overdue_hours, ctx.overdue_handovers)
    return TaskOut(
        work_plan=planning_service.out(task.work_plan, ctx.now),
        id=task.id, client_id=task.client_id,
        paused=is_paused(task),
        taken_over=task.id in (ctx.taken_over or ()),
        continued=ctx.ho_from.get(task.id) is not None and ctx.ho_from[task.id].kind == "continue",
        round_no=ctx.rounds.get(task.id),
        can_continue=can_continue(ctx.who, task, *ctx.continue_slot),
        continuation_teams=ctx.continue_targets if task.status == "in_progress" else [],
        can_assign_round=can_assign_round(ctx.who, task, ctx.ho_to.get(task.id)),
        continue_end_default=segment_end(ctx.sched, task, ctx.now) if task.status == "in_progress" else None,
        shift_over=bool(task.status == "in_progress" and ctx.sched is not None
                        and to_utc(ctx.sched.shift_window(task.shift_date, task.shift_kind)[1]) <= ctx.now),
        content=Trilingual(zh=task.content_zh, sr=task.content_sr, en=task.content_en),
        source_lang=task.source_lang,
        leftover=Trilingual(zh=task.leftover_zh, sr=task.leftover_sr, en=task.leftover_en),
        leftover_source_lang=task.leftover_source_lang,
        translation_status=task.translation_status,
        translation_error=task.translation_error if user.role == "admin" else None,
        manual_fields=list(task.manual_fields or []),
        team_id=task.team_id, origin_team_id=task.origin_team_id, source_task_id=task.source_task_id,
        inspection_id=task.inspection_id, inspection_name=ctx.inspections.get(task.inspection_id),
        status=task.status, shift_date=task.shift_date, shift_kind=task.shift_kind,
        start_at=task.start_at, end_at=task.end_at,
        confirmed_by=task.confirmed_by,
        confirmed_by_name=names.get(task.confirmed_by) if task.confirmed_by else None,
        confirmed_at=task.confirmed_at,
        created_by=task.created_by, created_by_name=names.get(task.created_by, ""),
        updated_by=task.updated_by, updated_by_name=names.get(task.updated_by, ""),
        recorded_at=task.recorded_at, created_at=task.created_at, updated_at=task.updated_at,
        lead=WorkerOut.model_validate(task.lead) if task.lead_worker_id and task.lead else None,
        workers=[WorkerOut.model_validate(w) for w in task.workers if w.id != task.lead_worker_id],
        attachments=[att_out(a, names, photo_delete_ok(ctx.who, task, a)) for a in task.attachments],
        can_edit=perms["edit"],
        can_correct=perms["correct"],
        perms=perms,
        project=ctx.projects.get(task.project_id),
        equipment_part_id=task.equipment_part_id, equipment_part=ctx.parts.get(task.equipment_part_id),
        fault_category=task.fault_category, classify_source=task.classify_source,
        equipment=ctx.equipment.get(task.equipment_id), transferable=can_transfer(task), kind=task.kind or "other",
        log_count=(ctx.log_counts or {}).get(task.id, 0),
        chain_started_at=task.chain_started_at, visible_from=task.visible_from, handover_count=task.handover_count,
        age_hours=round(age, 1), overdue=overdue, late_start=late_start, plan_auto=task.plan_auto,
        handover_in=ho_info(ctx.ho_to.get(task.id), True, names),
        handover_out=ho_info(ctx.ho_from.get(task.id), False, names),
        discard_reason=Trilingual(zh=task.discard_reason_zh, sr=task.discard_reason_sr, en=task.discard_reason_en),
        discard_reason_lang=task.discard_reason_lang,
        discarded_by_name=names.get(task.discarded_by) if task.discarded_by else None,
        discarded_at=task.discarded_at,
    )


def tasks_out(db: Session, tasks: list[Task], user: User,
              *, who: "permissions.Who | None" = None) -> list[TaskOut]:
    ctx = make_ctx(db, tasks, user, who=who)
    return [task_out(t, user, ctx) for t in tasks]


def one_out(db: Session, task: Task, user: User) -> TaskOut:
    return tasks_out(db, [task], user)[0]


def get_task_or_404(db: Session, task_id: int, *, lock: bool = False) -> Task:
    task = db.get(Task, task_id, options=[selectinload(Task.workers), selectinload(Task.attachments)],
                  with_for_update={"of": Task} if lock else None, populate_existing=lock)
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return task


def require(db: Session, task: Task, user: User, key: str = "edit") -> "permissions.Who":
    """检查对这条任务能不能做 key（edit / status / handover / discard / photo / correct），不能就抛错。"""
    if task.status in TERMINAL and key != "correct":
        raise HTTPException(status.HTTP_409_CONFLICT, f"task is {task.status}")
    w = permissions.who(db, user)
    if not task_perms(w, task)[key]:
        if task.status == "done" and not w.task_ok("task.edit_done", task):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "task is done; only admin can edit it")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your team's task")
    return w


def visible(w: "permissions.Who", task: Task) -> bool:
    vis = w.visible_team_ids()
    return vis is None or task.team_id in vis or w.task_ok("task.view", task) or (
        w.worker_id is not None and (task.lead_worker_id == w.worker_id or any(x.id == w.worker_id for x in task.workers)))


def assignable_ids(db: Session, sched, team_id: int, d, k: str) -> set[int]:
    """班次 (d, k) 里可以分配的人 = 本车间这个班次所有在岗的人，不分班组（统一规则，见 app/roster.py）。
    team_id 只用来定车间（任务所属班组的车间）。"""
    team = sched.team(team_id)
    dept = team.dept if team else sched.depts()[0]
    return set(roster.on_duty(db, sched, d, k, dept))


def unrestricted(w: "permissions.Who") -> bool:
    """管理员、车间管理员（新建和修改任务的范围都是本车间或全厂）可以把任务分给任何人。"""
    return w.scope("task.edit") in ("dept", "all") and w.scope("task.create") in ("dept", "all")

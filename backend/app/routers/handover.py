"""交接班：移交、废弃、早班会视图、未闭环警示设置。

移交：原任务状态改为「已移交」（不可再改），在接收班组生成一条新任务，
source_task_id 指回原任务；内容、译文、图片带过去，参与人员不带（换了班组）。
交接说明作为新任务的「遗留问题」，没填就沿用原任务的遗留问题。
"""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from .. import app_settings, audit, departments, inspection_service, translation_service, work_periods
from ..departments import get_dept
from ..experience import move_cards
from ..db import get_db
from ..models import Attachment, AppSetting, Task, TaskHandover, Team, User, utcnow
from ..schedule_service import load_schedule, local_now
from ..schemas import (
    BoardOut,
    DiscardRequest,
    HandoverDefault,
    HandoverRequest,
    SettingsIO,
    TaskOut,
)
from ..security import get_current_user, require_admin
from ..shifts import ORDER, Schedule, TeamInfo
from .. import permissions, project_service, task_service
from ..task_service import LANGS, OPEN, aware, can_transfer, get_task_or_404, overdue_clause, require, tasks_out, to_utc, visible_now

router = APIRouter(prefix="/api", tags=["handover"])


def _team_info(sched, team_id: int) -> TeamInfo:
    for t in sched.teams:
        if t.id == team_id:
            return t
    raise HTTPException(status.HTTP_400_BAD_REQUEST, "team not found")


_segment_end = task_service.segment_end


@router.get("/handover/default", response_model=HandoverDefault)
def handover_default(team_id: int, task_ids: list[int] = Query(default=[], max_length=200),
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    sched = load_schedule(db)
    now = utcnow()
    tgt = sched.default_handover_target(_team_info(sched, team_id), local_now())
    ends = []
    for tid in dict.fromkeys(task_ids):
        task = get_task_or_404(db, tid)
        require(db, task, user, "handover")
        if task.status == "in_progress":
            ends.append(_segment_end(sched, task, now))
    return HandoverDefault(team_id=team_id, to_team_id=tgt.id if tgt else None,
                           segment_end_default=max(ends, default=None))


@router.post("/handover", response_model=list[TaskOut])
def handover(body: HandoverRequest, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    lang = body.lang or user.lang
    note = (body.note or "").strip() or None
    if body.to_team_id is not None and db.get(Team, body.to_team_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "team not found")

    task_ids = dict.fromkeys(body.task_ids)
    locked_tasks = {tid: get_task_or_404(db, tid, lock=True) for tid in sorted(task_ids)}
    tasks = [locked_tasks[tid] for tid in task_ids]
    for t in tasks:
        if t.status not in OPEN:
            raise HTTPException(status.HTTP_409_CONFLICT, f"task {t.id} is {t.status}")
        if not can_transfer(t):
            raise HTTPException(status.HTTP_409_CONFLICT, "this task cannot be handed over")
        require(db, t, user, "handover")

    created = perform_handover(db, tasks, body.to_team_id, note, lang, user.id, end_at=body.end_at)
    db.commit()
    for t in created:
        if t.translation_status == "pending":
            translation_service.enqueue(t.id)
    return tasks_out(db, [get_task_or_404(db, t.id) for t in created], user)


def perform_handover(db: Session, tasks: list[Task], to_team_id: int | None, note: str | None, lang: str,
                     actor_id: int, auto: bool = False, *, end_at: datetime | None = None,
                     now_local: datetime | None = None,
                     kind: str = "handover", receiving_slot: tuple | None = None,
                     now: datetime | None = None, sched: Schedule | None = None) -> list[Task]:
    """把一批未完成的任务移交出去（不 commit）。to_team_id 为空 = 按交接顺序的默认接班班组。
    auto=True：系统自动移交（项目子项目下班没做完），留痕的操作人记为「系统」，移交记录的操作人记为 actor_id。"""
    sched = sched or load_schedule(db)
    if now is None:
        now = to_utc(now_local) if now_local is not None else utcnow()
    now_local = now_local if now_local is not None else local_now()
    end_at = to_utc(end_at)
    log_user = None if auto else actor_id
    created: list[Task] = []
    from .. import task_equipment

    for src in tasks:
        default = sched.default_handover_target(_team_info(sched, src.team_id), now_local) if kind == "handover" else None
        target = to_team_id or (default.id if default else None)
        if target is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "no target team")
        team = _team_info(sched, target)
        if not auto:
            departments.require_active(db, team.dept)
        rd, rk = receiving_slot if receiving_slot is not None else sched.receiving_slot(team, now_local)
        # 离班后 receiving_slot 已经是最近下一班；仅当前班（含查无排班的回退）需再前进。
        if (kind == "handover" and target == src.team_id and receiving_slot is None
                and (rd, rk) == sched.shift_at(now_local)):
            try:
                rd, rk = sched.next_shift_of_team(team, rd, rk)
            except ValueError:  # 不固定班组没安排班：至少放到下一个班次
                rd, rk = sched.next_shift(rd, rk)

        changes = {"status": "handed_over", "end_at": None}
        if src.status == "in_progress":
            start = aware(src.start_at) if src.start_at is not None else None
            end = end_at if end_at is not None else _segment_end(sched, src, now)
            if (end_at is not None or kind == "continue") and (end > now or (start is not None and end < start)):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid handover end time")
            # 手动填的结束时间可以晚于下班时间（留下来加班干的那段也算），最晚到现在
            changes["end_at"] = end

        new = Task(
            client_id=str(uuid.uuid4()),
            content_zh=src.content_zh, content_sr=src.content_sr, content_en=src.content_en,
            source_lang=src.source_lang, translation_status=src.translation_status,
            team_id=target, origin_team_id=src.origin_team_id, source_task_id=src.id,
            work_plan_id=src.work_plan_id,
            inspection_id=src.inspection_id, project_id=src.project_id, equipment_id=src.equipment_id, kind=src.kind,
            status="not_started", shift_date=rd, shift_kind=rk,
            created_by=actor_id, updated_by=actor_id, recorded_at=now, created_at=now, updated_at=now,
            chain_started_at=src.chain_started_at, handover_count=src.handover_count + (kind == "handover"),
            transferable=src.transferable,
            manual_fields=[m for m in (src.manual_fields or []) if not m.startswith("leftover_")]
            if note else list(src.manual_fields or []),
        )
        if note:
            setattr(new, f"leftover_{lang}", note)
            new.leftover_source_lang = lang
        else:
            for l in LANGS:
                setattr(new, f"leftover_{l}", getattr(src, f"leftover_{l}"))
            new.leftover_source_lang = src.leftover_source_lang
        translation_service.refresh_status(new)
        db.add(new)
        db.flush()
        task_equipment.copy(db, src.id, new.id)  # 每台设备的检查结果、部件、类别一起带过去
        move_cards(db, src.id, new.id)

        # 图片带过去：新建记录指向同一批文件
        for a in src.attachments:
            db.add(Attachment(
                client_id=str(uuid.uuid4()), task_id=new.id, filename=a.filename,
                content_type=a.content_type, size=a.size, width=a.width, height=a.height,
                path_original=a.path_original, path_view=a.path_view, path_thumb=a.path_thumb,
                taken_at=a.taken_at, taken_at_source=a.taken_at_source,
                uploaded_by=a.uploaded_by, uploaded_at=a.uploaded_at,
            ))

        db.add(TaskHandover(
            from_task_id=src.id, to_task_id=new.id, from_team_id=src.team_id, to_team_id=target,
            default_team_id=default.id if default else None, note=note, note_lang=lang if note else None,
            by_user_id=actor_id, at=now, kind=kind,
        ))
        extra = {"to_task_id": new.id, "to_team_id": target,
                 "default_team_id": default.id if default else None, "note": note, "auto": auto, "kind": kind}
        audit.log_changes(db, src, changes, user_id=log_user, entity="task",
                          entity_id=src.id, action=kind)
        work_periods.fit(db, src)  # 这一段结束了：单独设的「到结束」有了结束时间，超出的剪掉
        audit.log(db, user_id=log_user, action=kind, entity="task", entity_id=src.id,
                  field="to_team", new=target, extra=extra)
        src.updated_by = actor_id
        src.updated_at = now
        audit.log(db, user_id=log_user, action="receive" if kind == "handover" else kind, entity="task", entity_id=new.id,
                  new={"from_task_id": src.id, "from_team_id": src.team_id, "to_team_id": target,
                       "shift": f"{rd} {rk}", "note": note},
                  extra={"handover_count": new.handover_count, "auto": auto, "kind": kind})
        created.append(new)
    return created


@router.post("/tasks/{task_id}/discard", response_model=TaskOut)
def discard(task_id: int, body: DiscardRequest, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    task = get_task_or_404(db, task_id, lock=True)
    if task.status not in OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, f"task is {task.status}")
    require(db, task, user, "discard")
    if task.status not in OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, f"task is {task.status}")
    reason = body.reason.strip()
    if not reason:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "reason required")
    lang = body.lang or user.lang
    now = utcnow()
    changes = {"status": "discarded", f"discard_reason_{lang}": reason, "discard_reason_lang": lang,
               "discarded_by": user.id, "discarded_at": now}
    audit.log_changes(db, task, changes, user_id=user.id, entity="task", entity_id=task.id, action="discard")
    translation_service.mark_text_changed(task, "discard_reason")
    task.updated_by = user.id
    task.updated_at = now
    db.commit()
    translation_service.enqueue(task.id)
    return tasks_out(db, [get_task_or_404(db, task.id)], user)[0]


def board_teams(sched, team, d, kind=None) -> list:
    """交接班合并：这个班次里和 team 合并显示的班组（主班组在前）。"""
    return sched.group_of(team, d, kind)


@router.get("/board", response_model=BoardOut)
def board(team_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(get_current_user),
          dept: int | None = Depends(get_dept)):
    """首页交接班：上一班移交过来的、本班待办、本班完成（不在班时显示它上一个班完成的）。

    不指定班组时：有班组的人看本班组；管理员、车间管理员看当前车间此刻在班的主班组。
    常白班上班的日子，常白班和当天白班的倒班班组合并显示（两边班长都能操作）。
    """
    sched = load_schedule(db)
    now_local = local_now()
    d, k = sched.shift_at(now_local)
    if team_id is None:
        own_team = sched.team(user.team_id) if user.role != "admin" and user.team_id else None
        if own_team is not None and own_team.dept == dept:
            team_id = own_team.id
        else:
            rot = sched.main_team_on(d, k, dept)
            dept_teams = [t for t in sched.teams if t.dept == dept]
            if rot is None and not dept_teams:
                raise HTTPException(status.HTTP_404_NOT_FOUND, "no teams in this department")
            team_id = rot.id if rot else dept_teams[0].id
    w = permissions.who(db, user, sched=sched)
    vis = w.visible_team_ids()
    if vis is not None and team_id not in vis:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your team")
    team = _team_info(sched, team_id)
    # 显示这个班组当前在上的班；不在班就显示它的下一个班。合并同一班次的其他班组
    try:
        sd, sk = (d, k) if sched.is_on(team, d, k) else sched.next_shift_of_team(team, d, k)
    except ValueError:  # 不固定班组没安排班：只显示它自己
        sd, sk = d, k
    group = board_teams(sched, team, sd, sk)
    main = group[0]
    ids = [t.id for t in group]
    on_duty = any(sched.is_on(t, d, k) for t in group)
    pd, pk = sched.prev_shift(sd, sk)
    prev_ids = [t.id for t in sched.teams_on(pd, pk, main.dept) if t.id not in ids]
    nxt = sched.default_handover_target(main, now_local)

    opts = [selectinload(Task.workers), selectinload(Task.attachments), selectinload(Task.lead)]
    now = to_utc(now_local)
    # 和本班待办一起查。班次很短时，半小时内可能有多个班刚下班。
    scope = Task.team_id.in_(ids)
    phase = project_service.handover_phase(to_utc(sched.shift_start(sd, sk)), now)
    if phase in ("preview", "ready"):
        dept_ids = [t.id for t in sched.teams if t.dept == main.dept]
        source_slots = [(pd, pk)]
        while phase == "ready":
            start = sched.shift_start(*source_slots[-1])
            phase = project_service.handover_phase(to_utc(start), now)
            if phase == "ready":
                source_slots.append(sched.prev_shift(*source_slots[-1]))
        slots = or_(*[(Task.shift_date == day) & (Task.shift_kind == kind) for day, kind in source_slots])
        scope = scope | (Task.team_id.in_(dept_ids) & slots & Task.project.has(transferable=True)
                         & Task.transferable.is_(True))
    open_tasks = db.scalars(select(Task).options(*opts).where(scope, Task.status.in_(OPEN), visible_now(now))
                            .order_by(Task.chain_started_at)).all()
    # 归后面某个班的（例如移交给本班组的下一个班、明天接着做）：到那个班再出现，现在这个班不列出来，免得今天又被点开始
    slot_key = lambda day, kind: (day, ORDER.index(kind))
    open_tasks = [t for t in open_tasks if slot_key(t.shift_date, t.shift_kind) <= slot_key(sd, sk)]
    # 本班完成：在班 → 这个班次开始以来；不在班 → 它最近一个已经上过的班次
    dd, dk = d, k
    if not on_duty:
        dd, dk = sched.prev_shift(d, k)
        for _ in range(30 * 3):
            if any(sched.is_on(t, dd, dk) for t in group):
                break
            dd, dk = sched.prev_shift(dd, dk)
    w0, w1 = sched.shift_window(dd, dk)
    done = db.scalars(select(Task).options(*opts).where(
        Task.team_id.in_(ids), Task.status == "done",
        Task.confirmed_at >= inspection_service.to_utc(w0), Task.confirmed_at < inspection_service.to_utc(w1))
        .order_by(Task.confirmed_at.desc())).all()

    # The immediately preceding time slot of the board being viewed, not yesterday
    # and not the selected team's previous working day.
    previous_team_ids = [t.id for t in sched.teams_on(pd, pk, main.dept)]
    previous_start, previous_end = sched.shift_window(pd, pk)
    previous_w0, previous_w1 = inspection_service.to_utc(previous_start), inspection_service.to_utc(previous_end)
    previous_done = list(db.scalars(select(Task).options(*opts).where(
        Task.team_id.in_(previous_team_ids), Task.status == "done",
        Task.confirmed_at >= previous_w0, Task.confirmed_at < previous_w1,
    ).order_by(Task.confirmed_at.desc(), Task.id.desc())))
    previous_done = [task for task in previous_done if task_service.visible(w, task)]

    planned = db.scalars(select(Task).options(*opts).where(
        Task.team_id.in_(ids), Task.status == "not_started", Task.visible_from > now,
    ).order_by(Task.chain_started_at, Task.id).limit(50)).all()
    all_out = tasks_out(db, [*open_tasks, *done, *planned, *previous_done], user, who=w, sched=sched, now=now)
    by_id = {t.id: t for t in all_out}
    incoming = [t for t in all_out if t.takeover and t.takeover.to_team_id in ids
                and (t.takeover.shift_date, t.takeover.shift_kind) == (sd, sk)]
    open_out = [by_id[t.id] for t in open_tasks if t.team_id in ids]
    key = lambda t: (not t.late_start, not t.overdue, t.chain_started_at)  # 超时的排最前
    # 「小项目由当班自己添加」的项目（例如停送电）：这个班的，本班往里加小项目
    from ..models import Project
    from ..schemas import BoardProject, Trilingual

    # 这个班的；刚下班 2 小时内（补录期）的也还显示
    sd_start = sched.shift_window(sd, sk)[0]
    # 项目像一个文件夹放在「本班待办」里（全做完了放「本班完成」），它的小项目不再一条条出现在交接班里
    projs = [p for p in db.scalars(select(Project).where(Project.open_items.is_(True), Project.closed_empty.is_(False),
                                                         Project.team_id.in_(ids), Project.shift_date.is_not(None))
                                   .order_by(Project.id))
             if (p.shift_date, p.shift_kind) == (sd, sk)
             or (p.closed_at is None and sched.shift_window(p.shift_date, p.shift_kind)[0] < sd_start
                 and sched.shift_window(p.shift_date, p.shift_kind)[1] + timedelta(hours=2) >= now_local)]
    prog = project_service.progress(db, [p.id for p in projs])
    board_projects = [BoardProject(
        id=p.id, name=Trilingual(zh=p.name_zh, sr=p.name_sr, en=p.name_en), source_lang=p.source_lang, team_id=p.team_id,
        shift_date=p.shift_date, shift_kind=p.shift_kind, total=prog[p.id].total, done=prog[p.id].done,
        open=prog[p.id].open, closed=p.closed_at is not None,
        can_add=p.closed_at is None and (w.team_ok("project.manage", p.team_id) or w.team_ok("task.create", p.team_id)))
        for p in projs]
    in_folder = {p.id for p in projs}
    open_out = [t for t in open_out if not (t.project and t.project.id in in_folder)]
    done_out = [by_id[t.id] for t in done if not (t.project_id and t.project_id in in_folder)]

    previous_project_ids = {task.project_id for task in previous_done if task.project_id}
    previous_projs = list(db.scalars(select(Project).where(
        Project.closed_at >= previous_w0, Project.closed_at < previous_w1,
        Project.closed_empty.is_(False),
        or_(Project.team_id.in_(previous_team_ids), Project.id.in_(previous_project_ids)),
    ).order_by(Project.closed_at.desc(), Project.id.desc())))
    if vis is not None:
        visible_project_ids = set(db.scalars(select(Task.project_id).where(
            Task.project_id.in_([p.id for p in previous_projs]), Task.status != "handed_over",
            Task.team_id.in_(vis),
        )))
        previous_projs = [p for p in previous_projs if p.team_id in vis or p.id in visible_project_ids]
    previous_prog = project_service.progress(db, [p.id for p in previous_projs])
    previous_projects = [BoardProject(
        id=p.id, name=Trilingual(zh=p.name_zh, sr=p.name_sr, en=p.name_en), source_lang=p.source_lang,
        team_id=p.team_id, shift_date=pd, shift_kind=pk,
        total=previous_prog[p.id].total, done=previous_prog[p.id].done,
        open=previous_prog[p.id].open, closed=True, can_add=False,
    ) for p in previous_projs]
    previous_folders = {p.id for p in previous_projs}
    previous_out = [by_id[task.id] for task in previous_done if task.project_id not in previous_folders]

    def received(t: TaskOut) -> bool:
        return bool(t.handover_in and t.handover_in.kind == "handover" and t.handover_in.team_id not in ids)

    return BoardOut(
        projects=board_projects, incoming=sorted(incoming, key=key),
        team_id=main.id, team_ids=ids, shift_date=sd, shift_kind=sk, on_duty=on_duty,
        prev_team_ids=prev_ids, next_team_id=nxt.id if nxt else None,
        received=sorted([t for t in open_out if received(t)], key=key),
        todo=sorted([t for t in open_out if not received(t)], key=key),
        planned=[by_id[t.id] for t in planned],
        done_recent=done_out, done_shift_date=dd, done_shift_kind=dk,
        previous_done=previous_out, previous_projects=previous_projects,
        previous_shift_date=pd, previous_shift_kind=pk, previous_team_ids=previous_team_ids,
    )


@router.get("/overdue", response_model=list[TaskOut])
def overdue(db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    """首页未闭环警示：当前车间所有班组的超时任务，本班组的排最前。"""
    rows = db.scalars(select(Task).options(selectinload(Task.workers), selectinload(Task.attachments))
                      .where(overdue_clause(db, utcnow()), Task.team_id.in_(departments.team_ids(db, dept)))
                      .order_by(Task.chain_started_at).limit(200)).all()
    who = permissions.who(db, user)
    vis = who.visible_team_ids()
    if vis is not None:  # 只能看本班组的，只显示本班组（和合并班组）的超时任务
        rows = [t for t in rows if t.team_id in vis]
    rows = sorted(rows, key=lambda t: t.team_id != user.team_id)
    return tasks_out(db, rows, user, who=who)


@router.get("/settings", response_model=SettingsIO)
def get_app_settings(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return app_settings.get_all(db)


@router.put("/settings", response_model=SettingsIO)
def put_app_settings(body: SettingsIO, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    current = app_settings.get_all(db)
    for key, value in body.model_dump().items():
        if current[key] == value:
            continue
        row = db.get(AppSetting, key)
        if row is None:
            db.add(AppSetting(key=key, value=value))
        else:
            row.value = value
        audit.log(db, user_id=admin.id, action="update", entity="setting", entity_id=key,
                  field=key, old=current[key], new=value)
    db.commit()
    return app_settings.get_all(db)

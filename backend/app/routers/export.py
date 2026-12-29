"""Excel 导出：按时间段 / 班组 / 人员，三个工作表（任务明细、人员工作量、出勤表），可选中 / 塞 / 英。

时间段按班次日期（夜班归属下班那天）。任务明细按结束时间减开始时间算。
个人工时按单独设置的时段计算，未设置时按整段计算。同一人多项任务重叠的时间只计一次。
"""

import io
from collections import defaultdict
from datetime import date, datetime, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .. import attendance_service as att
from .. import audit, overtime_service, permissions, work_periods
from ..config import get_settings
from ..db import get_db
from ..models import Task, TaskHandover, Team, User, Worker
from ..schedule_service import load_schedule
from ..departments import get_dept
from .. import departments
from ..security import get_current_user

router = APIRouter(prefix="/api", tags=["export"])

L = {
    "zh": {
        "continue": "接着干",
        "sheet_tasks": "任务明细", "sheet_devices": "设备检查", "device": "设备", "sheet_load": "人员工作量", "sheet_att": "出勤", "sheet_logs": "班次日志",
        "logs": ["任务编号", "记录时间", "班次日期", "班次", "班组", "记录人", "内容", "原文", "工作内容"],
        "tasks": ["编号", "班次日期", "班次", "班组", "状态", "工作内容", "原文", "遗留问题", "带队人员", "参与人员", "开始时间",
                  "完成时间", "工时(小时)", "发布人", "最后修改人", "完成确认人", "移交", "废弃原因", "图片数", "已移交次数", "设备", "类型"],
        "load": ["姓名", "工号", "班组", "排班班次", "实际出勤", "请假", "病假", "缺勤", "参与任务", "已完成", "未完成",
                 "任务工时合计(小时)", "加班(小时)"],
        "att": ["姓名", "工号", "班组"],
        "status": {"not_started": "未开始", "in_progress": "进行中", "done": "已完成", "handed_over": "已移交", "continued": "已接续", "discarded": "已废弃"},
        "shift": {"day": "白班", "middle": "中班", "night": "夜班", "off": "休息"},
        "kind": {"fault": "故障维修", "maintenance": "计划检修", "inspection": "巡查", "other": "其他"},
        "code": {"day": "白", "middle": "中", "night": "夜", "off": "休", "leave": "假", "sick": "病", "absent": "缺", None: ""},
        "from": "来自", "to": "交给", "title": "工作记录导出", "range": "时间段",
        "note_hours": "个人工时按单独设置的时段计算，未设置时按整段计算。同一人多项任务重叠的时间只计一次。",
        "legend": "白/中/夜 = 出勤班次，休 = 休息，假 = 请假，病 = 病假，缺 = 缺勤；斜体 = 手工修改或导入",
    },
    "sr": {
        "continue": "Nastavi rad",
        "sheet_tasks": "Zadaci", "sheet_devices": "Provera opreme", "device": "Oprema", "sheet_load": "Opterećenje", "sheet_att": "Prisustvo", "sheet_logs": "Dnevnik smene",
        "logs": ["Br. zadatka", "Vreme", "Datum smene", "Smena", "Ekipa", "Upisao", "Sadržaj", "Original", "Opis posla"],
        "tasks": ["Br.", "Datum smene", "Smena", "Ekipa", "Status", "Opis posla", "Original", "Preostali problemi",
                  "Vođa ekipe", "Učesnici", "Početak", "Završetak", "Sati", "Uneo", "Poslednja izmena", "Potvrdio", "Predaja",
                  "Razlog odbacivanja", "Slike", "Broj predaja", "Oprema", "Vrsta"],
        "load": ["Ime", "Matični br.", "Ekipa", "Smene po rasporedu", "Prisutan", "Odsustvo", "Bolovanje", "Izostanak",
                 "Zadaci", "Završeno", "Nezavršeno", "Ukupno sati", "Prekovremeno (h)"],
        "att": ["Ime", "Matični br.", "Ekipa"],
        "status": {"not_started": "Nije započeto", "in_progress": "U toku", "done": "Završeno", "handed_over": "Predato", "continued": "Nastavljeno", "discarded": "Odbačeno"},
        "shift": {"day": "Prva", "middle": "Druga", "night": "Treća", "off": "Slobodno"},
        "kind": {"fault": "Kvar", "maintenance": "Planirano održavanje", "inspection": "Obilazak", "other": "Ostalo"},
        "code": {"day": "P", "middle": "D", "night": "T", "off": "S", "leave": "O", "sick": "B", "absent": "I", None: ""},
        "from": "od", "to": "za", "title": "Izvoz radnog dnevnika", "range": "Period",
        "note_hours": "Za svakog radnika računaju se njegovi uneti intervali ili, ako ih nema, celo trajanje zadatka. Vreme preklapanja zadataka računa se samo jednom po radniku.",
        "legend": "P/D/T = prva/druga/treća smena, S = slobodno, O = odsustvo, B = bolovanje, I = izostanak; kurziv = ručno ili uvezeno",
    },
    "en": {
        "continue": "Continue work",
        "sheet_tasks": "Tasks", "sheet_devices": "Equipment checks", "device": "Equipment", "sheet_load": "Workload", "sheet_att": "Attendance", "sheet_logs": "Shift log",
        "logs": ["Task no.", "Time", "Shift date", "Shift", "Team", "Written by", "Note", "Original", "Work"],
        "tasks": ["No.", "Shift date", "Shift", "Team", "Status", "Work", "Original", "Open issues", "Lead", "Workers", "Start",
                  "Finish", "Hours", "Posted by", "Last edited by", "Confirmed by", "Handover", "Discard reason", "Photos",
                  "Handovers", "Equipment", "Type"],
        "load": ["Name", "Employee no.", "Team", "Scheduled shifts", "Present", "Leave", "Sick", "Absent", "Tasks",
                 "Done", "Open", "Task hours", "Overtime (h)"],
        "att": ["Name", "Employee no.", "Team"],
        "status": {"not_started": "Not started", "in_progress": "In progress", "done": "Done", "handed_over": "Handed over", "continued": "Continued", "discarded": "Discarded"},
        "shift": {"day": "Day", "middle": "Middle", "night": "Night", "off": "Off"},
        "kind": {"fault": "Breakdown repair", "maintenance": "Planned maintenance", "inspection": "Inspection", "other": "Other"},
        "code": {"day": "D", "middle": "M", "night": "N", "off": "O", "leave": "L", "sick": "S", "absent": "A", None: ""},
        "from": "from", "to": "to", "title": "Work log export", "range": "Period",
        "note_hours": "Each worker’s hours use their recorded periods or the full task duration by default. Overlapping time counts once per worker.",
        "legend": "D/M/N = day/middle/night shift, O = off, L = leave, S = sick, A = absent; italic = edited or imported",
    },
}

HEAD = PatternFill("solid", fgColor="DDEBF7")
HEAD_FONT = Font(bold=True)
HEAD_ALIGNMENT = Alignment(vertical="center", wrap_text=True)
WRAP_TOP = Alignment(wrap_text=True, vertical="top")


def _local(d: datetime | None) -> datetime | None:
    if d is None:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(get_settings().tz).replace(tzinfo=None)


def _text(task: Task, field: str, src_col: str, lang: str) -> tuple[str, str]:
    """返回 (导出语言的文字, 原文)。没有该语言译文时用原文。"""
    src = getattr(task, src_col)
    orig = getattr(task, f"{field}_{src}") if src else None
    return getattr(task, f"{field}_{lang}") or orig or "", orig or ""


def _hours(t: Task) -> float | None:
    if t.start_at and t.end_at:
        # 用 UTC 相减 = 真实经过的时间（本地时间相减在夏令时那一夜会差 1 小时）
        utc = lambda d: d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        return round((utc(t.end_at) - utc(t.start_at)).total_seconds() / 3600, 2)
    return None


def _header(ws, row: list[str]) -> None:
    ws.append(row)
    for c in ws[ws.max_row]:
        c.font = HEAD_FONT
        c.fill = HEAD
        c.alignment = HEAD_ALIGNMENT


def build_workbook(db: Session, start: date, end: date, team_id: int | None, worker_id: int | None,
                   lang: str, dept_id: int | None = None) -> Workbook:
    """dept_id：没选班组时只导出这个车间（空 = 全厂）。"""
    T = L[lang]
    teams = {t.id: t for t in db.scalars(select(Team))}
    tname = lambda tid: getattr(teams[tid], f"name_{lang}") if tid in teams else ""
    names = dict(db.execute(select(User.id, User.full_name)).all())

    q = select(Task).options(selectinload(Task.workers), selectinload(Task.attachments)) \
        .where(Task.shift_date >= start, Task.shift_date <= end)
    if team_id:
        q = q.where(Task.team_id == team_id)
    elif dept_id is not None:
        q = q.where(Task.team_id.in_(departments.team_ids(db, dept_id)))
    if worker_id:
        q = q.where(Task.workers.any(Worker.id == worker_id))
    tasks = list(db.scalars(q.order_by(Task.shift_date, Task.created_at)))
    ids = [t.id for t in tasks]
    hos = list(db.scalars(select(TaskHandover).where(
        (TaskHandover.from_task_id.in_(ids)) | (TaskHandover.to_task_id.in_(ids))))) if ids else []
    ho_out = {h.from_task_id: h for h in hos}
    ho_in = {h.to_task_id: h for h in hos}

    from .. import equipment_parts, task_equipment
    from ..models import Equipment, EquipmentPart

    devices = task_equipment.rows(db, tasks)
    selected = {tid: [r.equipment_id for r in rs] for tid, rs in devices.items()}
    eq_ids = {eid for group in selected.values() for eid in group}
    eq = {e.id: f"{e.code} {getattr(e, f'name_{lang}') or e.name_zh or e.name_sr or e.name_en or ''}".strip()
          for e in db.scalars(select(Equipment).where(Equipment.id.in_(eq_ids)))} if eq_ids else {}
    part_ids = {r.equipment_part_id for rs in devices.values() for r in rs if r.equipment_part_id}
    parts = {p.id: equipment_parts.name(p, lang) for p in db.scalars(
        select(EquipmentPart).where(EquipmentPart.id.in_(part_ids)))} if part_ids else {}
    i = equipment_parts.LANGS.index(lang)
    wb = Workbook()
    # ---- 任务明细 ----
    ws = wb.active
    ws.title = T["sheet_tasks"]
    _header(ws, [*T["tasks"], equipment_parts.PART_LABEL[i], equipment_parts.CATEGORY_LABEL[i]])
    for t in tasks:
        content, orig = _text(t, "content", "source_lang", lang)
        leftover, _ = _text(t, "leftover", "leftover_source_lang", lang)
        reason, _ = _text(t, "discard_reason", "discard_reason_lang", lang)
        ho = []
        if t.id in ho_in:
            edge = ho_in[t.id]
            label = T["continue"] if edge.kind == "continue" else T["from"]
            ho.append(f"{label} {tname(edge.from_team_id)} (#{edge.from_task_id})")
        if t.id in ho_out:
            edge = ho_out[t.id]
            label = T["continue"] if edge.kind == "continue" else T["to"]
            ho.append(f"{label} {tname(edge.to_team_id)} (#{edge.to_task_id})")
        stage = "continued" if t.id in ho_out and ho_out[t.id].kind == "continue" else t.status
        ws.append([
            t.id, t.shift_date, T["shift"].get(t.shift_kind, t.shift_kind), tname(t.team_id),
            T["status"].get(stage, stage), content, orig if orig != content else "", leftover,
            next((w.name for w in t.workers if w.id == t.lead_worker_id), ""),
            ", ".join(w.name for w in t.workers if w.id != t.lead_worker_id),
            _local(t.start_at), _local(t.end_at), _hours(t),
            names.get(t.created_by, ""), names.get(t.updated_by, ""), names.get(t.confirmed_by, "") if t.confirmed_by else "",
            "; ".join(ho), reason, len(t.attachments), t.handover_count, "; ".join(eq[eid] for eid in selected[t.id] if eid in eq),
            T["kind"].get(t.kind or "other", ""),
            "; ".join(parts[r.equipment_part_id] for r in devices[t.id] if r.equipment_part_id in parts),
            "; ".join(equipment_parts.CATEGORIES[r.fault_category][i] for r in devices[t.id]
                      if r.fault_category in equipment_parts.CATEGORIES),
        ])
    widths = [7, 12, 8, 10, 10, 50, 40, 35, 14, 25, 16, 16, 9, 12, 12, 12, 22, 30, 7, 8, 22, 12, 22, 22]
    for i, wdt in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = wdt
    for row in ws.iter_rows(min_row=2):
        row[1].number_format = "yyyy-mm-dd"
        row[10].number_format = row[11].number_format = "yyyy-mm-dd hh:mm"
        for c in (row[5], row[6], row[7], row[17]):
            c.alignment = WRAP_TOP
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions

    # ---- 人员：范围内的员工 ----
    if worker_id:
        workers = [w for w in [db.get(Worker, worker_id)] if w]
    else:
        q = select(Worker).where(Worker.is_active.is_(True))
        if team_id:
            q = q.where(Worker.team_id == team_id)
        elif dept_id is not None:
            q = q.where(Worker.department_id == dept_id)
        workers = list(db.scalars(q))
    seen = {w.id for w in workers}
    tasks_by_worker = defaultdict(list)
    for t in tasks:
        for w in t.workers:
            tasks_by_worker[w.id].append(t)
            if not worker_id and not team_id and w.id not in seen:  # 来帮忙的其他班组员工也算进来
                workers.append(w)
                seen.add(w.id)
    workers.sort(key=lambda w: (w.team_id or 999, w.name))
    sched = load_schedule(db)
    eff = att.effective(db, workers, start, end, sched)
    ot_hours = overtime_service.hours_by_worker(db, start, end, workers)
    periods = work_periods.load(db, ids)
    planned = att.scheduled_counts(db, workers, start, end, sched)

    # ---- 人员工作量 ----
    ws2 = wb.create_sheet(T["sheet_load"])
    _header(ws2, T["load"])
    for w in workers:
        sched_n = planned[w.id]  # 按排班应上的班次
        present = sum(1 for a in eff[w.id].values() if a.status == "present")
        mine = tasks_by_worker.get(w.id, ())
        hours = work_periods.person_total_hours(mine, w.id, periods)
        ws2.append([
            w.name, w.employee_no or "", tname(w.team_id), sched_n, present,
            sum(1 for a in eff[w.id].values() if a.status == "leave"),
            sum(1 for a in eff[w.id].values() if a.status == "sick"),
            sum(1 for a in eff[w.id].values() if a.status == "absent"),
            len(mine), sum(1 for t in mine if t.status == "done"),
            sum(1 for t in mine if t.status in ("not_started", "in_progress")), round(hours, 2),
            ot_hours.get(w.id, 0),
        ])
    for i, wdt in enumerate([20, 12, 10, 10, 10, 8, 8, 8, 9, 9, 9, 14, 12], start=1):
        ws2.column_dimensions[get_column_letter(i)].width = wdt
    ws2.append([])
    ws2.append([T["note_hours"]])
    ws2.freeze_panes = "B2"

    # ---- 出勤：工厂的出勤月表格式（和「出勤 → 下载出勤月表」一样），每个月一张；时间段以外的日子留空 ----
    from .. import attendance_sheet as sheet

    team_order = sorted(teams.values(), key=lambda t: (t.sort_order, t.id))
    groups = sheet.group_by_team(workers, team_order)
    for y, m in sheet.months_between(start, end):
        ws3 = wb.create_sheet(f"{T['sheet_att']} {m:02d}-{y}"[:31])
        sheet.write_month(ws3, y, m, groups, eff)

    # ---- 班次日志（导出的这些任务上写的）----
    from ..models import TaskLog

    ws4 = wb.create_sheet(T["sheet_logs"])
    _header(ws4, T["logs"])
    logs = list(db.scalars(select(TaskLog).where(TaskLog.task_id.in_(ids), TaskLog.deleted_at.is_(None))
                           .order_by(TaskLog.recorded_at, TaskLog.id))) if ids else []
    wnames = dict(db.execute(select(Worker.id, Worker.name)).all()) if logs else {}
    by_id = {t.id: t for t in tasks}
    for x in logs:
        orig = getattr(x, f"content_{x.source_lang}") or ""
        text = getattr(x, f"content_{lang}") or orig
        ws4.append([x.task_id, _local(x.recorded_at), x.shift_date, T["shift"].get(x.shift_kind, x.shift_kind),
                    tname(x.team_id), wnames.get(x.worker_id) or names.get(x.created_by, ""), text,
                    orig if orig != text else "", _text(by_id[x.task_id], "content", "source_lang", lang)[0]])
    for i, wdt in enumerate([9, 16, 12, 8, 10, 14, 60, 45, 40], start=1):
        ws4.column_dimensions[get_column_letter(i)].width = wdt
        if i in (7, 8, 9):
            for c in ws4[get_column_letter(i)]:
                c.alignment = WRAP_TOP
    ws4.freeze_panes = "A2"

    # ---- 设备检查：每条任务的每台设备一行 ----
    li = equipment_parts.LANGS.index(lang)
    ws5 = wb.create_sheet(T["sheet_devices"])
    _header(ws5, [T["tasks"][0], T["tasks"][1], T["tasks"][3], T["tasks"][4], T["device"],
                  equipment_parts.RESULT_LABEL[li], equipment_parts.PART_LABEL[li], equipment_parts.CATEGORY_LABEL[li]])
    for t in tasks:
        stage = "continued" if t.id in ho_out and ho_out[t.id].kind == "continue" else t.status
        for r in devices[t.id]:
            ws5.append([t.id, t.shift_date, tname(t.team_id), T["status"].get(stage, stage), eq.get(r.equipment_id, ""),
                        equipment_parts.RESULTS[r.result][li] if r.result in equipment_parts.RESULTS else "",
                        parts.get(r.equipment_part_id, ""),
                        equipment_parts.CATEGORIES[r.fault_category][li] if r.fault_category in equipment_parts.CATEGORIES else ""])
    for c in ws5["B"][1:]:
        c.number_format = "yyyy-mm-dd"
    for n, wdt in enumerate([7, 12, 10, 10, 30, 14, 22, 14], start=1):
        ws5.column_dimensions[get_column_letter(n)].width = wdt
    ws5.freeze_panes = "A2"
    ws5.auto_filter.ref = ws5.dimensions
    return wb


@router.get("/export/tasks")
def export_tasks(
    start: date,
    end: date,
    team_id: int | None = None,
    worker_id: int | None = None,
    lang: str = Query(default="zh", pattern="^(zh|sr|en)$"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    dept: int | None = Depends(get_dept),
):
    """没选班组时导出当前车间。"""
    if end < start or (end - start).days > 366:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "range must be 0..366 days")
    who = permissions.who(db, user)
    scope = who.scope("export")
    permissions.require(scope != "none")
    if team_id is not None and not who.team_ok("export", team_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "own team only")
    if scope == "team":  # 只能导出本班组（含合并显示的班组）
        team_id = team_id or user.team_id
        permissions.require(team_id is not None, "own team only")  # 没有班组的人：不能变成导出整个车间
    elif scope == "dept":
        dept = who.dept_id
    if worker_id is not None:
        worker = db.get(Worker, worker_id)
        permissions.require(worker is not None and departments.sees(who, worker.department_id), "not your department")
        if team_id is None:  # 只选员工：任务和工作量都按该员工的车间，不能扩大导出权限。
            permissions.require(who.dept_ok("export", worker.department_id), "not your department")
            dept = worker.department_id
    wb = build_workbook(db, start, end, team_id, worker_id, lang, dept)
    audit.log(db, user_id=user.id, action="export", entity="export", entity_id="tasks",
              new={"start": start, "end": end, "team_id": team_id, "worker_id": worker_id, "lang": lang,
                   "department_id": dept})
    db.commit()
    buf = io.BytesIO()
    wb.save(buf)
    fname = f"worklog_{start}_{end}.xlsx"
    return Response(buf.getvalue(),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(fname)}"})

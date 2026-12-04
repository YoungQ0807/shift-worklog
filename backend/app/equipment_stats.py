"""设备统计：按设备汇总一段时间里的任务。

计数单位是「移交链」，不是任务条数：一件事移交了两次会有 3 条任务，只算 1 次。
链从第一条任务（source_task_id 为空）开始，它的班次日期落在时间段里才算；状态、类型、完成时间看链上最新的一条。
「处理用时」为链上各段有起止时间的任务工时之和。

指标：
  fault / maintenance / inspection / other  各类型的次数（任务类型 tasks.kind）
  open      还没完成的（未开始 / 进行中）；overdue 其中超过「未闭环警示」小时数的
  avg_hours 平均从录入到完成（小时，不算巡查）
  work_hours 各段处理用时合计（开始 → 完成或移交）
  handovers 移交次数合计；logs 班次日志条数
  repeat    30 天内故障 ≥ REPEAT_N 次；repeat_max 任意 30 天里最多几次故障
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import app_settings, equipment_parts
from .models import Equipment, EquipmentPart, Task, TaskLog
from .task_service import segment_hours

REPEAT_DAYS = 30
REPEAT_N = 3
OPEN = ("not_started", "in_progress")


def _aware(d: datetime | None) -> datetime | None:
    if d is not None and d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


@dataclass
class Chain:
    root: Task
    tasks: list[Task]

    @property
    def last(self) -> Task:
        return self.tasks[-1]

    @property
    def kind(self) -> str:
        return self.last.kind or "other"

    @property
    def started(self) -> datetime:
        return _aware(self.root.chain_started_at or self.root.recorded_at)

    @property
    def done_at(self) -> datetime | None:
        return _aware(self.last.end_at) if self.last.status == "done" else None


def chains(db: Session, equipment_ids: list[int], start: date, end: date) -> dict[int, list[Chain]]:
    """{设备 id: [移交链]}，链的第一条任务班次日期在 [start, end] 里。"""
    if not equipment_ids:
        return {}
    chain_ids = select(Task.id).where(
        Task.equipment_id.in_(equipment_ids), Task.source_task_id.is_(None),
        Task.shift_date.between(start, end),
    ).cte(recursive=True)
    chain_ids = chain_ids.union_all(select(Task.id).join(chain_ids, Task.source_task_id == chain_ids.c.id))
    rows = list(db.scalars(select(Task).join(chain_ids, Task.id == chain_ids.c.id)))
    child = {t.source_task_id: t for t in rows if t.source_task_id}
    out: dict[int, list[Chain]] = defaultdict(list)
    for t in rows:
        if t.source_task_id is not None:
            continue
        seq = [t]
        while seq[-1].id in child:
            seq.append(child[seq[-1].id])
        out[t.equipment_id].append(Chain(t, seq))
    return out


@dataclass
class Row:
    equipment: Equipment
    counts: dict = field(default_factory=lambda: dict.fromkeys(("fault", "maintenance", "inspection", "other"), 0))
    total: int = 0
    open: int = 0
    overdue: int = 0
    avg_hours: float | None = None
    work_hours: float = 0.0
    handovers: int = 0
    logs: int = 0
    last_at: datetime | None = None
    repeat_max: int = 0

    @property
    def repeat(self) -> bool:
        return self.repeat_max >= REPEAT_N


def build(db: Session, equipment: list[Equipment], start: date, end: date, now: datetime) -> list[Row]:
    ids = [e.id for e in equipment]
    by_eq = chains(db, ids, start, end)
    all_ids = [t.id for cs in by_eq.values() for c in cs for t in c.tasks]
    log_counts: dict[int, int] = {}
    if all_ids:
        log_counts = dict(db.execute(select(TaskLog.task_id, func.count()).where(
            TaskLog.task_id.in_(all_ids), TaskLog.deleted_at.is_(None)).group_by(TaskLog.task_id)).all())
    from . import planning_service

    cfg = app_settings.get_all(db)
    rows = []
    for e in equipment:
        cs = by_eq.get(e.id, [])
        if not cs:
            continue
        r = Row(e)
        durations = []
        faults = []
        for c in cs:
            r.counts[c.kind] = r.counts.get(c.kind, 0) + 1
            r.total += 1
            r.handovers += c.last.handover_count - c.root.handover_count
            r.logs += sum(log_counts.get(t.id, 0) for t in c.tasks)
            r.last_at = max(r.last_at or c.started, c.started)
            if c.last.status in OPEN:
                r.open += 1
                if planning_service.is_overdue(c.last, now, cfg["overdue_hours"], cfg["overdue_handovers"]):
                    r.overdue += 1
            if c.done_at:
                if c.kind != "inspection":
                    durations.append((c.done_at - c.started).total_seconds() / 3600)
            r.work_hours += sum(segment_hours(t) or 0.0 for t in c.tasks)
            if c.kind == "fault":
                faults.append(c.started)
        if durations:
            r.avg_hours = round(sum(durations) / len(durations), 1)
        r.work_hours = round(r.work_hours, 1)
        r.repeat_max = repeat_max(faults)
        rows.append(r)
    rows.sort(key=lambda r: (-r.counts["fault"], -r.total, r.equipment.code))
    return rows


def repeat_max(faults: list[datetime]) -> int:
    faults = sorted(faults)
    j = maximum = 0
    for i, fault in enumerate(faults):
        while fault - faults[j] > timedelta(days=REPEAT_DAYS):
            j += 1
        maximum = max(maximum, i - j + 1)
    return maximum


def breakdown(db: Session, eid: int, cs: list[Chain]) -> dict:
    parts = {p.id: p for p in db.scalars(equipment_parts.parts_query().where(EquipmentPart.equipment_id == eid))}
    groups = defaultdict(list)
    categories = dict.fromkeys(equipment_parts.CATEGORIES, 0)
    categories["unclassified"] = 0
    for c in cs:
        pid = c.last.equipment_part_id
        groups[pid if pid in parts else None].append(c)
        if c.kind == "fault":
            category = c.last.fault_category if c.last.equipment_id == eid else None
            categories[category if category in equipment_parts.CATEGORIES else "unclassified"] += 1
    rows = []
    for pid in [*parts, None]:
        if pid is not None and not parts[pid].is_active and pid not in groups:
            continue
        group = groups[pid]
        faults = [c.started for c in group if c.kind == "fault"]
        rows.append({
            "part_id": pid,
            "part": equipment_parts.brief(parts[pid]) if pid is not None else None,
            "fault": len(faults),
            "maintenance": sum(c.kind == "maintenance" for c in group),
            "total": len(group),
            "open": sum(c.last.status in OPEN for c in group),
            "repeat": repeat_max(faults) >= REPEAT_N,
        })
    return {"parts": rows, "categories": categories}

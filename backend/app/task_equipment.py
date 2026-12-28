"""任务关联的设备（task_equipment，迁移 0045）：一台一行，各自记检查结果、部件、故障类别。

- 顺序 = 选的顺序；第一台同时写在 tasks.equipment_id（筛选、项目、旧接口用）。
- 检查结果：None 未填 / normal 正常 / fixed 有问题已处理 / pending 有问题待处理。
- 故障类别只在「故障维修」任务、或这台设备结果是有问题时能填（`category_allowed`）。
- 部件 / 类别人工填过（classify_source = manual）机器不再覆盖；None = 还没判断，翻译时让模型猜（translation_service）。
- 所有读写都走这里；移交用 `copy` 整份带到新的一段。
"""

from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import Equipment, EquipmentPart, Task, TaskEquipment as Row

RESULTS = ("normal", "fixed", "pending")
PROBLEM = ("fixed", "pending")


def category_allowed(kind: str | None, result: str | None) -> bool:
    return kind == "fault" or result in PROBLEM


def is_fault(kind: str | None, row: Row | None) -> bool:
    """这台设备在这件事里算不算一次故障：故障维修（这台没标「正常」）或这台查出了问题。"""
    result = row.result if row is not None else None
    return (kind == "fault" and result != "normal") or result in PROBLEM


def rows(db: Session, tasks: list[Task]) -> dict[int, list[Row]]:
    out: dict[int, list[Row]] = {t.id: [] for t in tasks}
    if out:
        for r in db.scalars(select(Row).where(Row.task_id.in_(list(out))).order_by(Row.task_id, Row.position)):
            out[r.task_id].append(r)
    return out


def grouped(db: Session, tasks: list[Task]) -> dict[int, list[int]]:
    return {tid: [r.equipment_id for r in rs] for tid, rs in rows(db, tasks).items()}


def selection(db: Session, body, previous: list[int]) -> list[int]:
    """请求里选的设备（按顺序）。`devices` / `equipment_ids` / 旧客户端的 `equipment_id` 三种写法，互相矛盾 → 400。"""
    fields = body.model_fields_set
    lists = []
    if "devices" in fields and body.devices is not None:
        ids = [d.equipment_id for d in body.devices]
        if len(set(ids)) != len(ids):
            raise HTTPException(400, "unknown equipment")
        lists.append(ids)
    if "equipment_ids" in fields:
        lists.append(list(dict.fromkeys(body.equipment_ids)))
    if not lists:
        if previous and body.equipment_id == previous[0]:
            return previous  # 旧客户端原样送回了第一台
        ids = [] if body.equipment_id is None else [body.equipment_id]
    else:
        ids = lists[0]
        if any(other != ids for other in lists[1:]):
            raise HTTPException(400, "unknown equipment")
        if "equipment_id" in fields and body.equipment_id != (ids[0] if ids else None):
            raise HTTPException(400, "unknown equipment")
    added = set(ids).difference(previous)
    if added:
        found = db.scalars(select(Equipment.id).where(
            Equipment.id.in_(added), Equipment.is_active.is_(True)).order_by(Equipment.id).with_for_update())
        if set(found) != added:
            raise HTTPException(400, "unknown equipment")
    return ids


def save(db: Session, task: Task, ids: list[int]) -> list[Row]:
    """把任务的设备改成 ids（按顺序）：留下的设备保留各自的结果和部件，去掉的删除，新加的空白。"""
    current = {r.equipment_id: r for r in db.scalars(select(Row).where(Row.task_id == task.id))}
    for eid, r in current.items():
        if eid not in ids:
            db.delete(r)
    out = []
    for pos, eid in enumerate(ids):
        r = current.get(eid)
        if r is None:
            r = Row(task_id=task.id, equipment_id=eid)
            db.add(r)
        r.position = pos
        out.append(r)
    task.equipment_id = ids[0] if ids else None
    db.flush()
    return out


def copy(db: Session, src_id: int, new_id: int) -> None:
    for r in db.scalars(select(Row).where(Row.task_id == src_id).order_by(Row.position)):
        db.add(Row(task_id=new_id, equipment_id=r.equipment_id, position=r.position, result=r.result,
                   equipment_part_id=r.equipment_part_id, fault_category=r.fault_category,
                   classify_source=r.classify_source))


def snapshot(rs: list[Row]) -> list[dict]:
    """留痕用：每台设备的结果、部件、类别。"""
    return [{"equipment_id": r.equipment_id, "result": r.result, "part_id": r.equipment_part_id,
             "fault_category": r.fault_category} for r in rs]


def apply(db: Session, rs: list[Row], kind: str, inputs: dict[int, object], *, reset_ai: bool) -> None:
    """改每台设备的结果 / 部件 / 类别。inputs = {设备 id: 请求里的这台（只看传了的字段）}。
    reset_ai：内容或类型变了，模型猜的作废，重新判断（人工填的不动）。"""
    for r in rs:
        inp = inputs.get(r.equipment_id)
        fields = inp.model_fields_set if inp is not None else set()
        allowed_before = category_allowed(kind, r.result)
        if "result" in fields:
            r.result = inp.result
        manual = {"part_id", "fault_category"} & fields
        newly_allowed = category_allowed(kind, r.result) and not allowed_before
        if not manual and r.classify_source != "manual" and (reset_ai or (newly_allowed and r.classify_source)):
            r.equipment_part_id = r.fault_category = r.classify_source = None
        if "part_id" in manual:
            pid = inp.part_id
            if pid is not None:
                part = db.get(EquipmentPart, pid, with_for_update=True)
                if (part is None or part.equipment_id != r.equipment_id
                        or (not part.is_active and pid != r.equipment_part_id)):
                    raise HTTPException(400, "invalid equipment part")
            r.equipment_part_id = pid
        if "fault_category" in manual:
            if inp.fault_category is not None and not category_allowed(kind, r.result):
                raise HTTPException(400, "fault category requires a fault task")
            r.fault_category = inp.fault_category
        if manual:
            r.classify_source = "manual"
        if not category_allowed(kind, r.result):
            r.fault_category = None


def part_used(db: Session, part_id: int) -> bool:
    return db.scalar(select(Row.task_id).where(Row.equipment_part_id == part_id).limit(1)) is not None


def used_parts(db: Session, equipment_id: int) -> set[int]:
    return set(db.scalars(select(Row.equipment_part_id).where(
        Row.equipment_id == equipment_id, Row.equipment_part_id.is_not(None)).distinct()))


def matches(ids: list[int]):
    return or_(Task.equipment_id.in_(ids), Task.id.in_(select(Row.task_id).where(Row.equipment_id.in_(ids))))


def links():
    return select(Row.task_id, Row.equipment_id).subquery()


def linked_faults(db: Session, tasks: list[Task]) -> list[Row]:
    """仅取这批末段中已经关联测点的设备，故障判断与设备统计共用。"""
    from .models import EquipmentPoint

    kinds = {t.id: t.kind for t in tasks if t.status not in ("discarded", "handed_over")}
    linked = select(EquipmentPoint.point_id).where(EquipmentPoint.equipment_id == Row.equipment_id).exists()
    query = select(Row).where(Row.task_id.in_(kinds), linked).order_by(Row.task_id.desc(), Row.position)
    return [r for r in db.scalars(query) if is_fault(kinds[r.task_id], r)] if kinds else []


def completed_faults():
    """经验卡首页计数、相关推荐与起草共用的末段故障条件，对应 is_fault。"""
    return (select(Row.task_id, Row.equipment_id, Row.equipment_part_id, Task.team_id, Task.end_at)
            .join(Task, Task.id == Row.task_id)
            .where(Task.status == "done", or_(Row.result.in_(PROBLEM),
                   (Task.kind == "fault") & (Row.result.is_(None) | (Row.result != "normal"))))
            .subquery())

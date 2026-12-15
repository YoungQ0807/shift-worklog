"""设备部件 ↔ 备件：型号规格 + 厂家一样就算同一种（用户 2026-12-15）。

- 比较时不分大小写、去掉所有空白；「-」「待确认」这类占位词（`spare_service.is_blank`）不参与匹配。
- 部件没填厂家 → 只比型号；部件填了厂家 → 型号和厂家都要一样。
- 部件找备件：本车间在用的备件；全厂共用的设备（不属于车间）找所有车间的。
- 备件找部件：在用设备（本车间或全厂共用）上在用的部件。
只读，不写库；自检、部件列表、备件台账共用这一套。
"""
from collections import defaultdict
import re

from sqlalchemy import select

from .models import Equipment, EquipmentPart, SparePart
from .spare_service import is_blank

_SPACE = re.compile(r"\s+")


def norm(value):
    if is_blank(value):
        return None
    return _SPACE.sub("", str(value)).casefold() or None


def same(part_model, part_mfr, spare_model, spare_mfr):
    model = norm(part_model)
    if model is None or model != norm(spare_model):
        return False
    mfr = norm(part_mfr)
    return mfr is None or mfr == norm(spare_mfr)


def spares_by_part(db, parts, equipment):
    """{part_id: [SparePart]}；equipment = 这些部件所属的设备（同一台）。"""
    models = {norm(p.model) for p in parts} - {None}
    if not models:
        return {}
    q = select(SparePart).where(SparePart.is_active.is_(True))
    if equipment.department_id is not None:
        q = q.where(SparePart.department_id == equipment.department_id)
    by_model = defaultdict(list)
    for spare in db.scalars(q.order_by(SparePart.code, SparePart.id)):
        key = norm(spare.model)
        if key in models:
            by_model[key].append(spare)
    return {p.id: [s for s in by_model.get(norm(p.model), []) if same(p.model, p.manufacturer, s.model, s.manufacturer)]
            for p in parts if norm(p.model)}


def active_parts(db, dept):
    """本车间和全厂共用的在用设备上的在用部件：[(part, equipment)]。"""
    rows = db.execute(select(EquipmentPart, Equipment).join(Equipment, Equipment.id == EquipmentPart.equipment_id)
                      .where(EquipmentPart.is_active.is_(True), Equipment.is_active.is_(True),
                             (Equipment.department_id == dept) | Equipment.department_id.is_(None))
                      .order_by(Equipment.code, EquipmentPart.sort_order, EquipmentPart.id)).all()
    return [(p, e) for p, e in rows]


def parts_by_spare(spares, pairs):
    """{spare_id: [(part, equipment)]}，pairs 来自 active_parts。"""
    by_model = defaultdict(list)
    for part, machine in pairs:
        key = norm(part.model)
        if key:
            by_model[key].append((part, machine))
    return {s.id: [(p, e) for p, e in by_model.get(norm(s.model), []) if same(p.model, p.manufacturer, s.model, s.manufacturer)]
            for s in spares}

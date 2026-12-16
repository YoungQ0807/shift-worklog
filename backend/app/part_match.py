"""Match equipment models to spare models or complete order numbers in the same scope.

A manufacturer on the equipment part must match. Preserve the equipment/model
ordering and do not duplicate links if both spare fields contain the same code.
"""
from collections import defaultdict

from sqlalchemy import select

from . import spare_identity
from .models import Equipment, EquipmentPart, SparePart


def norm(value):
    return spare_identity.compact(value) or None


def _models(spare):
    return {norm(spare.model), norm(spare.order_number)} - {None}


def _maker_matches(part, spare):
    maker = spare_identity.maker(part.manufacturer)
    return not maker or maker == spare_identity.maker(spare.manufacturer)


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
        for key in _models(spare) & models:
            by_model[key].append(spare)
    return {p.id: [s for s in by_model.get(norm(p.model), []) if _maker_matches(p, s)]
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
    for index, (part, machine) in enumerate(pairs):
        key = norm(part.model)
        if key:
            by_model[key].append((index, part, machine))
    result = {}
    for spare in spares:
        matches = [entry for key in _models(spare) for entry in by_model.get(key, [])]
        result[spare.id] = [(p, e) for _, p, e in sorted(matches) if _maker_matches(p, spare)]
    return result

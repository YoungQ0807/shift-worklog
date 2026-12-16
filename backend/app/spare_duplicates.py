"""Deterministic, workshop-local spare comparisons. Empty fields never prove identity."""

import hashlib
import json
from collections import defaultdict

from . import spare_identity as ident
from .spare_service import LANGS, is_blank


def key(value):
    return "" if is_blank(value) else " ".join(value.casefold().split())


def names(part):
    return {key(getattr(part, "name_" + lang)) for lang in LANGS} - {""}


def order(part):
    return ident.effective_order(part.model, part.manufacturer, part.order_number)


def basis(a, b):
    maker = ident.maker(a.manufacturer)
    same_maker = maker and maker == ident.maker(b.manufacturer)
    if same_maker and ident.same_order(a.model, order(a), b.model, order(b)):
        return "order"
    if not ident.model_key(a.model) or ident.model_key(a.model) != ident.model_key(b.model):
        return None
    if names(a) & names(b):
        if same_maker:
            params = key(a.technical_parameters)
            return "exact" if params and params == key(b.technical_parameters) else "identity"
        return "partial"
    if maker and ident.maker(b.manufacturer) and not same_maker:
        return "model"
    return None


def conflicts(a, b):
    blocked = []
    if a.unit != b.unit:
        blocked.append("unit")
    if (order(a) and order(b) and order(a) != order(b)) or any(
            ident.conflicting_order(p.model, p.manufacturer, p.order_number) for p in (a, b)):
        blocked.append("order")
    x, y = ident.maker(a.manufacturer), ident.maker(b.manufacturer)
    if x and y and x != y:
        blocked.append("maker")
    return blocked


def _pairs(parts):
    # Link each group to a stable representative, avoiding n² findings for
    # a common model. Rebuild after merging, even if the representative changed.
    groups = {}
    manufacturers = defaultdict(dict)
    by_number, by_model = {}, {}
    for p in sorted(parts, key=lambda item: item.id):
        if not p.is_active:
            continue
        maker, model = ident.maker(p.manufacturer), ident.model_key(p.model)
        keys = []
        # With a number, look up both declared numbers and model-only rows.
        # Without one, only a declared number can prove a cross-field match.
        candidates = {}
        if maker:
            number = order(p)
            token = (maker, number or ident.compact(model))
            for index in (by_number, by_model) if number else (by_number,):
                other = index.get(token)
                if other:
                    candidates[other.id] = other
            if token[1]:
                index = by_number if number else by_model
                index.setdefault(token, p)
        if model:
            for name in sorted(names(p)):
                keys.append(("name", model, name))
                if maker:
                    keys.append(("identity", maker, model, name))
        for k in keys:
            prev = groups.setdefault(k, p)
            if prev.id != p.id:
                candidates[prev.id] = prev
        if model and maker:
            reps = manufacturers[model]
            first = next(iter(reps.values()), None)
            if first and maker not in reps and not candidates:
                candidates[first.id] = first
            reps.setdefault(maker, p)
        for other in candidates.values():
            yield other, p


def findings(parts):
    for a, b in _pairs(parts):
        reason = basis(a, b)
        if not reason:
            continue
        codes = [a.code, b.code]
        # A manual "different items" decision only covers these identifying details.
        identity = [[p.code, sorted(names(p)), key(p.model), key(p.manufacturer), order(p),
                     key(p.technical_parameters), p.unit] for p in (a, b)]
        digest = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
        ident = f"{a.id}-{b.id}"
        raw = {"module": "spares", "object_type": "part", "object_id": ident,
               "check_code": "duplicate", "ids": [a.id, b.id], "codes": codes,
               "basis": reason, "conflicts": conflicts(a, b), "identity": digest}
        yield {"source_key": f"check:spares:part:{ident}:duplicate", "category": "data",
               "problem": f"疑似重复备件 {a.code} / {b.code}", "origin": "self_check",
               "visibility": "department", "spare_id": a.id, "raw": raw}

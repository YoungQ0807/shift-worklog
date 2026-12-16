"""Deterministic, workshop-local spare comparisons. Empty fields never prove identity."""

import hashlib
import json
from collections import defaultdict

from .spare_service import LANGS, is_blank


def key(value):
    return "" if is_blank(value) else " ".join(value.casefold().split())


def names(part):
    return {key(getattr(part, "name_" + lang)) for lang in LANGS} - {""}


def order(part):
    # Siemens, for example, prints a space after 6GK7. Preserve zeros and punctuation.
    return "".join(key(part.order_number).split())


def basis(a, b):
    maker = key(a.manufacturer)
    same_maker = maker and maker == key(b.manufacturer)
    if same_maker and order(a) and order(a) == order(b):
        return "order"
    if not key(a.model) or key(a.model) != key(b.model):
        return None
    if names(a) & names(b):
        if same_maker:
            params = key(a.technical_parameters)
            return "exact" if params and params == key(b.technical_parameters) else "identity"
        return "partial"
    if maker and key(b.manufacturer) and maker != key(b.manufacturer):
        return "model"
    return None


def conflicts(a, b):
    blocked = []
    if a.unit != b.unit:
        blocked.append("unit")
    if order(a) and order(b) and order(a) != order(b):
        blocked.append("order")
    x, y = key(a.manufacturer), key(b.manufacturer)
    if x and y and x != y:
        blocked.append("maker")
    return blocked


def _pairs(parts):
    # Link each group to a stable representative, avoiding n² findings for
    # a common model. Rebuild after merging, even if the representative changed.
    groups = {}
    manufacturers = defaultdict(dict)
    for p in sorted(parts, key=lambda item: item.id):
        if not p.is_active:
            continue
        maker, model = key(p.manufacturer), key(p.model)
        keys = []
        if maker and order(p):
            keys.append(("order", maker, order(p)))
        if model:
            for name in sorted(names(p)):
                keys.append(("name", model, name))
                if maker:
                    keys.append(("identity", maker, model, name))
        candidates = {}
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

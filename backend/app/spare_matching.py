"""Resolve spare catalog rows within a workshop, before allocating any new code."""

import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from uuid import uuid4

from . import spare_identity as identity
from .spare_service import INTEGER_UNITS


def _identity(data):
    names = frozenset(identity.key(n) for n in data.get("name", {}).values() if not identity.is_blank(n))
    model, maker = data.get("model"), data.get("manufacturer")
    return (names, identity.model_key(model), identity.maker(maker),
            identity.effective_order(model, maker, data.get("order_number")))


def _review_note(data):
    # An explicit review flag may stop creation. Free text never proves identity.
    markers = ("疑似重复", "possible duplicate", "potential duplicate", "mogući duplikat")
    return any(line.strip().casefold().startswith(markers)
               for value in data.get("note", {}).values() for line in (value or "").splitlines())


def _details(part):
    return {"code": part.code, "name": {l: getattr(part, "name_" + l) for l in ("zh", "sr", "en")},
            "model": part.model, "manufacturer": part.manufacturer, "order_number": part.order_number}


def fingerprint(parts, models, orders):
    """Changes to other models, quantities or notes do not invalidate the preview."""
    keys = set(models) | set(orders)
    items = [(p.id, p.is_active, _details(p)) for p in parts
             if identity.candidate_keys(p.model, p.order_number) & keys]
    return hashlib.sha256(json.dumps(["cross-field-v1", sorted(items)], sort_keys=True).encode()).hexdigest()


class Candidates:
    def __init__(self):
        self.by_key = defaultdict(dict)

    def add(self, data, key, active=True):
        item = {k: data.get(k) for k in ("code", "name", "model", "manufacturer", "order_number")}
        item.update(key=key, active=active)
        for token in identity.candidate_keys(item["model"], item["order_number"]):
            self.by_key[token][key] = item

    def stage(self, row, part):
        """Make an order supplied by an earlier row visible to the rest of this file."""
        data = row["data"]
        if not part:
            self.add(data, f"row:{row['row']}")
            return
        details = _details(part)
        key = f"part:{part.id}"
        for token in identity.candidate_keys(part.model, part.order_number):
            self.by_key[token].pop(key, None)
        for field in ("model", "manufacturer", "order_number"):
            if data.get(field) and (not row["generated"] or not details[field]):
                details[field] = data[field]
        for lang, name in data.get("name", {}).items():
            if not row["generated"] or not details["name"].get(lang):
                details["name"][lang] = name
        self.add(details, key, part.is_active)

    def lookup(self, data, previous):
        names, model, maker, order = _identity(data)
        related = {}
        for token in sorted(identity.candidate_keys(model, order)):
            related.update(self.by_key.get(token, {}))
        exact_order, exact_name = [], []
        for item in related.values():
            ns, m, brand, number = _identity(item)
            if identity.conflicting_order(m, brand, item["order_number"]):
                continue
            if maker and maker == brand:
                if identity.same_order(model, order, m, number):
                    exact_order.append(item)
                if model == m and names & ns and not (order and number and order != number):
                    exact_name.append(item)
        strong = exact_order or exact_name
        if len(strong) == 1 and strong[0]["active"]:
            return strong[0], "order" if exact_order else "identity", []
        if not strong and len(related) == 1:
            item = next(iter(related.values()))
            ns, m, brand, number = _identity(item)
            if (item["active"] and item["code"] == previous and model == m and names & ns
                    and (maker, order) == (brand, number)):
                return item, "replay", []
        return None, "review" if related else "new", list(related.values())


def _combine(target, incoming):
    """Merge compatible nonempty cells. Never silently choose between conflicting values."""
    for field, value in incoming.items():
        if field == "equipment_ids":
            target.setdefault(field, set()).update(value)
        elif field in ("name", "note"):
            if not _combine(target.setdefault(field, {}), value):
                return False
        elif field not in target:
            target[field] = value
        elif field == "minimum_qty":
            if Decimal(target[field]) != Decimal(value):
                return False
        elif field == "model" and identity.model_key(target[field]) != identity.model_key(value):
            # Same item twice in this batch, once with its number in the model
            # and once with a separate commercial model and number.
            incoming_order = identity.compact(incoming.get("order_number"))
            target_order = identity.compact(target.get("order_number"))
            if incoming_order and identity.compact(target[field]) == incoming_order:
                target[field] = value
            elif not target_order or identity.compact(value) != target_order:
                return False
        else:
            compare = {"manufacturer": identity.maker, "order_number": identity.compact,
                       "model": identity.model_key}.get(field, identity.key)
            if compare(target[field]) != compare(value):
                return False
    return True


def _filter_fields(data, part, coded):
    for field in list(data):
        if field in ("code", "lang", "equipment_ids"):
            continue
        if field in ("name", "note"):
            for lang, value in list(data[field].items()):
                old = getattr(part, field + "_" + lang) or ""
                if old == value or (old.strip() and not coded):
                    del data[field][lang]
            if not data[field]:
                del data[field]
        elif field == "minimum_qty":
            if not coded or Decimal(data[field]) == part.minimum_qty:
                del data[field]
        else:
            old = getattr(part, field)
            if old == data[field] or (not coded and identity.key(old)):
                del data[field]


def _changes(data, part, coded, replace):
    before = {e.id: e.code for e in part.equipment} if part else {}
    after = data.pop("equipment_ids", set())
    if not after or not replace:
        after.update(before)
    if part:
        _filter_fields(data, part, coded)
        if not coded:
            data["lang"] = part.source_lang
    if after != before.keys():
        data["equipment_ids"] = sorted(after)
    return after - before.keys(), [before[i] for i in before.keys() - after]


def plan(rows, public, parts, equipment, previous, choices, replace, err, stamp):
    index = Candidates()
    equipment_codes = {e.id: e.code for e in equipment.values()}
    targets, decisions = {}, {}
    models, orders = set(), set()
    for part in parts.values():
        index.add(_details(part), f"part:{part.id}", part.is_active)

    # Resolve explicit codes first, then declared orders before model-only rows.
    def priority(pair):
        row = pair[0]
        return row["generated"], not row["data"].get("order_number")

    for row, view in sorted(zip(rows, public), key=priority):
        data, number, code = row["data"], row["row"], row["code"]
        part = parts.get(code)
        maker = data.get("manufacturer") or (part and part.manufacturer)
        model = data.get("model") or (part and part.model)
        supplied = data.get("order_number") or (part and part.order_number)
        if data.get("model") and not supplied:
            inferred = identity.infer(model, maker)
            if inferred:
                data["order_number"] = inferred
                view["inferred_order"] = inferred
        elif ("model" in data or "order_number" in data) and identity.conflicting_order(model, maker, supplied):
            row["errors"].append(err("order_conflict"))
        view["source"] = {k: data.get(k) for k in ("model", "manufacturer", "order_number")}
        view["source"]["name"] = dict(data.get("name", {}))
        if row["errors"]:
            view["action"] = "error"
            continue
        reason = "code"
        if row["generated"]:
            signature = _identity(data)
            _, model, _, order = signature
            models.update(identity.candidate_keys(model, None))
            orders.update(identity.candidate_keys(None, order))
            if signature in decisions:
                code, reason, first = decisions[signature]
                if not code:
                    view.update(action="merged", merged_into=first, reason=reason)
                    continue
            else:
                match, reason, options = index.lookup(data, previous.get(number))
                flagged = reason == "new" and _review_note(data)
                if flagged:
                    reason = "review"
                if options or flagged:
                    choice = choices.get(str(number))
                    match = next((c for c in options if c["active"] and c["key"] == choice), None)
                    # Limit the response for very common model strings. A typed
                    # spare code in the workbook can always disambiguate a row.
                    view["candidates"] = options[:50]
                    view["candidate_count"] = len(options)
                    if not match and choice != "new":
                        decisions[signature] = ("", reason, number)
                        view.update(action="review", reason=reason)
                        row["errors"].append(err("review_note" if flagged else "review"))
                        continue
                    reason = "manual"
                code = match["code"] if match else "SP-" + uuid4().hex[:12].upper()
                decisions[signature] = (code, reason, number)
            data["code"] = code
        part = parts.get(code)
        view.update(code=code, reason=reason, generated_code=not part and row["generated"])
        if part and data.get("unit", part.unit) != part.unit:
            row["errors"].append(err("unit_change"))
        if code in targets:
            target, _ = targets[code]
            if part and row["generated"] and not target["generated"]:
                # An explicit row elsewhere in this file must not turn an
                # uncoded row into permission to overwrite existing fields.
                _filter_fields(data, part, coded=False)
            if not _combine(target["data"], data):
                row["errors"].append(err("conflict"))
            else:
                index.stage(target, part)
            target["source_rows"].append(number)
            view.update(action="merged", merged_into=target["row"])
            continue
        row.update(code=code, part_id=part.id if part else None, part_stamp=stamp(part.updated_at) if part else None,
                   source_rows=[number], reason=reason)
        if "equipment_ids" in data:
            data["equipment_ids"] = set(data["equipment_ids"])
        targets[code] = row, view
        index.stage(row, part)

    for code, (row, view) in targets.items():
        data, part = row["data"], parts.get(code)
        unit = data.get("unit", part.unit if part else "piece")
        minimum = Decimal(data.get("minimum_qty", "0"))
        if unit in INTEGER_UNITS and minimum != minimum.to_integral_value():
            row["errors"].append(err("integer"))
        added, removed = _changes(data, part, not row["generated"], replace)
        action = "create" if not part else "update" if data.keys() - {"code", "lang"} else "unchanged"
        row["action"] = action
        view.update(action=action, target=_details(part) if part else None, source_rows=sorted(row["source_rows"]),
                    added=sorted(equipment_codes[i] for i in added), removed=sorted(removed),
                    fields=sorted(data.keys() - {"code", "lang", "equipment_ids"}))
    scope = {"models": sorted(models), "orders": sorted(orders)}
    return [row for row, _ in targets.values()], dict(scope, digest=fingerprint(parts.values(), **scope))

"""Explicit, transactional catalog consolidation. Discovery never writes stock."""

from collections import defaultdict
from decimal import Decimal
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import or_, select, update

from . import audit, spare_duplicates, spare_issue_service, spare_service
from .models import (Department, SpareBalance, SpareIssue, SpareMerge, SpareMovement,
                     SparePart, SpareUsage, utcnow)


def _stale():
    raise HTTPException(409, "spare merge changed")


def _describe(p):
    return {
        "id": p.id, "code": p.code, "source_lang": p.source_lang, "name": spare_service.tri(p, "name"),
        "model": p.model, "manufacturer": p.manufacturer, "order_number": p.order_number,
        "technical_parameters": p.technical_parameters, "no_part_note": p.no_part_note,
        "unit": p.unit, "note": spare_service.tri(p, "note"),
        "minimum_qty": str(p.minimum_qty), "updated_at": p.updated_at.isoformat(),
        "aliases": sorted(m.source_code for m in p.merged_codes),
        "equipment": sorted(e.code for e in p.equipment),
        "quantity": str(sum((b.quantity for b in p.balances), Decimal(0))),
        "reserved": str(sum((b.reserved_qty for b in p.balances), Decimal(0))),
    }


def _check_ledger(dept, balances, usages, movements):
    """Refuse to consolidate inconsistent history, even if errors offset each other."""
    owners = {b.id: b.spare_id for b in balances}
    totals, reserved = defaultdict(Decimal), defaultdict(Decimal)
    issued, returned = defaultdict(list), defaultdict(Decimal)
    usage_ids = {u.id for u in usages}
    for row in [*usages, *movements]:
        if row.department_id != dept or owners.get(row.balance_id) != row.spare_id:
            return False
    for m in movements:
        totals[m.balance_id] += m.quantity
        if m.usage_id is not None and m.usage_id not in usage_ids:
            return False
        if m.kind == "issue":
            issued[m.usage_id].append((m.spare_id, m.balance_id, -m.quantity))
        if m.kind == "return":
            returned[m.usage_id] += m.quantity
    for u in usages:
        if u.status == "pending":
            reserved[u.balance_id] += u.quantity
        if u.status not in ("pending", "confirmed", "cancelled"):
            return False
        expected = [(u.spare_id, u.balance_id, u.quantity)] if u.status == "confirmed" else []
        if issued[u.id] != expected or returned[u.id] != u.returned_qty:
            return False
    return all(b.quantity == totals[b.id] and b.reserved_qty == reserved[b.id]
               and 0 <= b.reserved_qty <= b.quantity for b in balances)


def _locations(keep, source):
    rows = {}
    for part, side in ((keep, "keep"), (source, "source")):
        for b in part.balances:
            row = rows.setdefault(b.location, {"location": b.location, "keep": 0, "source": 0, "reserved": 0})
            row[side] = b.quantity
            row["reserved"] += b.reserved_qty
    for location in sorted(rows):
        row = rows[location]
        row["total"] = row["keep"] + row["source"]
        yield {k: str(v) for k, v in row.items()}


def reconcile(db, user, dept, issue_id, keep_id, *, token=None):
    """Calculate the same plan for both endpoints. Only a matching confirmation can write."""
    applying = token is not None
    if applying:
        db.scalar(select(Department.id).where(Department.id == dept).with_for_update())
        # SQLite ignores FOR UPDATE. Acquire the write lock before reading the pair.
        if db.get_bind().dialect.name == "sqlite":
            db.execute(update(SpareIssue).where(SpareIssue.id == issue_id,
                       SpareIssue.department_id == dept).values(updated_at=SpareIssue.updated_at))
    query = select(SpareIssue).where(SpareIssue.id == issue_id, SpareIssue.department_id == dept,
                                     SpareIssue.origin == "self_check", SpareIssue.visibility == "department")
    issue = db.scalar(query.with_for_update() if applying else query)
    if not issue or issue.raw.get("check_code") != "duplicate":
        raise HTTPException(404)
    ids = issue.raw["ids"]
    if issue.status != "open" or keep_id not in ids or len(set(ids)) != 2:
        _stale()

    def read(query):
        return list(db.scalars(query.with_for_update() if applying else query))

    # Match the reservation workflow's usage-before-part lock order.
    balance_ids = select(SpareBalance.id).where(SpareBalance.spare_id.in_(ids))
    usages = read(select(SpareUsage).where(or_(SpareUsage.spare_id.in_(ids),
                  SpareUsage.balance_id.in_(balance_ids))).order_by(SpareUsage.id))
    movements = read(select(SpareMovement).where(or_(SpareMovement.spare_id.in_(ids),
                     SpareMovement.balance_id.in_(balance_ids))).order_by(SpareMovement.id))
    parts = read(select(SparePart).where(SparePart.department_id == dept, SparePart.id.in_(ids),
                 SparePart.is_active.is_(True), spare_service.current_catalog()).order_by(SparePart.id))
    if len(parts) != 2 or not spare_duplicates.basis(*parts):
        _stale()
    keep, source = parts if parts[0].id == keep_id else parts[::-1]
    balances = [b for p in parts for b in p.balances]
    reasons = spare_duplicates.conflicts(keep, source)
    if any(e.department_id != dept or not e.is_active for p in parts for e in p.equipment):
        reasons.append("equipment")
    if not _check_ledger(dept, balances, usages, movements):
        reasons.append("ledger")
    locations = list(_locations(keep, source))
    if any(Decimal(row["total"]) > Decimal("999999999999.999") for row in locations):
        reasons.append("overflow")
    plan = {"issue_id": issue_id, "keep": _describe(keep), "source": _describe(source),
            "basis": spare_duplicates.basis(keep, source), "blocked": reasons,
            "locations": locations, "equipment": sorted({e.code for p in parts for e in p.equipment}),
            "quantity": str(sum((b.quantity for b in balances), Decimal(0))),
            "reserved": str(sum((b.reserved_qty for b in balances), Decimal(0))),
            "movements": len(movements), "usages": len(usages)}
    snapshot = [user.id, dept, plan,
                sorted((b.id, b.spare_id, b.version, str(b.quantity), str(b.reserved_qty)) for b in balances),
                [(u.id, u.status, u.active_key, str(u.returned_qty)) for u in usages],
                [(m.id, m.balance_id, str(m.quantity)) for m in movements]]
    digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    if not applying:
        return {**plan, "token": digest if not reasons else None}
    if reasons or token != digest:
        _stale()
    _apply(db, user, dept, keep, source, usages, movements)
    db.flush()
    db.expire_all()
    spare_issue_service.refresh_duplicates(db, user, dept)
    audit.log(db, user_id=user.id, action="merge", entity="spare_part", entity_id=keep_id,
              old=plan, new={"code": keep.code, "archived": source.code, "issue_id": issue_id})
    return {"kept_id": keep_id, "archived_id": source.id, "quantity": plan["quantity"]}


def _apply(db, user, dept, keep, source, usages, movements):
    # Maintain one balance per location. An old count sheet must never validate
    # against a newly consolidated location, even if its quantity did not change.
    existing = {b.location: b for b in keep.balances}
    destinations, redundant = {}, []
    for b in list(source.balances):
        dest = existing.get(b.location)
        if dest is None:
            b.spare_id = keep.id
            b.version += 1
            destinations[b.id] = b.id
        else:
            dest.quantity += b.quantity
            dest.reserved_qty += b.reserved_qty
            dest.initialized = dest.initialized or b.initialized
            dest.version += 1
            destinations[b.id] = dest.id
            redundant.append(b)

    active_keys = {u.active_key for u in usages if u.spare_id == keep.id and u.active_key}
    for row in [*usages, *movements]:
        if row.spare_id != source.id:
            continue
        row.original_code = row.original_code or source.code
        row.spare_id = keep.id
        row.balance_id = destinations[row.balance_id]
        if isinstance(row, SpareUsage) and row.active_key:
            # Two existing requests for the same task remain separate. One
            # identity key is enough to guard subsequent non-additional requests.
            key = f"{row.task_root_id}:{keep.id}"
            row.active_key = None if key in active_keys else key
            active_keys.add(key)
    db.flush()
    for b in redundant:
        db.delete(b)

    known = {e.id for e in keep.equipment}
    keep.equipment.extend(e for e in source.equipment if e.id not in known)
    source.equipment.clear()
    for field in ("model", "manufacturer", "order_number", "technical_parameters",
                  "name_zh", "name_en", "name_sr", "note_zh", "note_en", "note_sr"):
        if spare_service.is_blank(getattr(keep, field)) and not spare_service.is_blank(getattr(source, field)):
            setattr(keep, field, getattr(source, field))
    now = utcnow()
    keep.updated_at = source.updated_at = now
    keep.updated_by = source.updated_by = user.id
    source.is_active = False
    for alias in source.merged_codes:
        alias.target_id = keep.id
    db.add(SpareMerge(source_id=source.id, target_id=keep.id, source_code=source.code,
                      merged_by=user.id, merged_at=now))
    # Checks tied to the archived row no longer describe a live spare.
    # Preserve import and manual issues, including their original text.
    for item in db.scalars(select(SpareIssue).where(
            SpareIssue.department_id == dept, SpareIssue.origin == "self_check",
            SpareIssue.source_key.like(f"check:spares:part:{source.id}:%"),
            SpareIssue.status == "open").with_for_update()):
        audit.log_changes(db, item, {"status": "resolved", "resolved_by": user.id, "resolved_at": now,
                                     "ack_signature": None}, user_id=user.id, entity="spare_issue", entity_id=item.id)
        item.updated_by, item.updated_at = user.id, now
    db.flush()
    db.execute(update(SpareIssue).where(SpareIssue.department_id == dept, SpareIssue.spare_id == source.id)
               .values(spare_id=keep.id))

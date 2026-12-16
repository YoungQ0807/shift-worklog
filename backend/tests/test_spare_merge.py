"""Exercise self-check, review and explicit spare consolidation against real ledgers."""

from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.models import AuditLog, SpareBalance, SpareMerge, SpareMovement, SparePart, SpareUsage
from .test_spare_issues import check, issues, quiet_health, user_headers  # noqa: F401
from .test_spares import BASE, amounts, api_part, api_receive, api_stock, spare_workshop  # noqa: F401
from .test_spares_excel import commit, preview


def pairs(client, w):
    return [row for row in issues(client, w) if row["raw"].get("check_code") == "duplicate"
            and row["status"] == "open"]


def inspect(client, w, issue, keep, status=200):
    response = client.post(BASE + "/merge/preview", headers=w["h"],
                           json={"issue_id": issue["id"], "keep_id": keep["id"]})
    assert response.status_code == status, response.text
    return response.json()


def apply(client, w, plan, **override):
    body = dict(keep_id=plan["keep"]["id"], issue_id=plan["issue_id"], token=plan["token"], confirm=True)
    return client.post(BASE + "/merge/confirm", headers=w["h"], json=body | override)


def reserve(client, w, p, qty):
    response = client.post(BASE + "/usages", headers=w["h"],
                           json={"client_id": str(uuid4()), "quantity": qty, "spare_id": p["id"]})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("left,right,expected", [
    ({}, {}, "partial"),
    ({"model": "PN-001", "manufacturer": "西门子 Siemens"},
     {"manufacturer": "Siemens", "order_number": "PN-001", "model": "Drive"}, "order"),
    ({"model": "Drive", "manufacturer": "Siemens", "order_number": "PN-001"},
     {"manufacturer": "西门子", "model": "PN-001"}, "order"),
    ({"manufacturer": "SKF"}, {"manufacturer": "skf"}, "identity"),
    ({"manufacturer": "SKF", "technical_parameters": "2 RS"},
     {"manufacturer": "SKF", "technical_parameters": "2 RS"}, "exact"),
    ({"manufacturer": "SKF", "order_number": "001 234"},
     {"manufacturer": "skf", "order_number": "001234", "model": "Alias"}, "order"),
])
def test_review_without_required_order_number(client, spare_workshop, left, right, expected):
    w = spare_workshop
    p = api_part(client, w, **left)
    other = api_part(client, w, **right)
    check(client, w)
    issue, = pairs(client, w)
    filtered = client.get(BASE + "/issues", headers=w["h"], params={"duplicates_only": True}).json()
    assert filtered["total"] == 1 and filtered["items"][0]["id"] == issue["id"]
    assert issue["raw"]["basis"] == expected
    check(client, w)
    assert [r["id"] for r in pairs(client, w)] == [issue["id"]]
    proposal = inspect(client, w, issue, other)
    assert proposal["keep"]["id"] == other["id"] and proposal["source"]["id"] == p["id"]
    assert apply(client, w, proposal, confirm=False).status_code == 422
    assert apply(client, w, proposal, keep_id=p["id"]).status_code == 409
    assert client.get(BASE, headers=w["h"]).json()["total"] == 2
    response = apply(client, w, proposal)
    assert response.status_code == 200, response.text
    assert apply(client, w, proposal).status_code == 409
    assert not pairs(client, w)
    check(client, w)
    assert not pairs(client, w)
    assert api_stock(client, w, other)["merged_codes"] == [p["code"]]


def test_merge_balances_links_reservations_and_old_codes(client, spare_workshop):
    w = spare_workshop
    machine = client.post("/api/equipment", headers=w["h"], json={
        "code": f"Motor-{uuid4().hex[:8]}", "name": {"zh": "2号电机"}, "lang": "zh",
    }).json()
    # Use a commercial model here so the keeper genuinely has an empty order field.
    keep = api_part(client, w, code="SP-0001", model="SM 532 AQ", manufacturer="SIEMENS", minimum_qty=2)
    source = api_part(client, w, code="SP-0082", model="SM 532 AQ", manufacturer="Siemens", order_number="00123",
                      equipment_ids=[w["equipment"]["id"], machine["id"]], technical_parameters="24V")
    api_receive(client, w, keep, 3, location="A")
    api_receive(client, w, source, 4, location="A")
    pending = reserve(client, w, source, 2)
    api_receive(client, w, source, 1, location="B")
    pending_sheet = preview(client, w, [["备件编码", "规格型号"], ["SP-0082", "New"]])
    check(client, w)
    issue, = pairs(client, w)
    plan = inspect(client, w, issue, keep)
    assert plan["blocked"] == [] and Decimal(plan["quantity"]) == 8 and Decimal(plan["reserved"]) == 2
    assert amounts(api_stock(client, w, keep)) == (3, 0, 3)
    assert amounts(api_stock(client, w, source)) == (5, 2, 3)
    result = apply(client, w, plan)
    assert result.status_code == 200, result.text
    saved = api_stock(client, w, keep)
    assert amounts(saved) == (8, 2, 6)
    assert saved["order_number"] == "00123" and saved["technical_parameters"] == "24V"
    assert Decimal(saved["minimum_qty"]) == 2
    assert set(saved["equipment_ids"]) == {machine["id"], w["equipment"]["id"]}
    assert {b["location"]: Decimal(b["quantity"]) for b in saved["balances"]} == {"A": 7, "B": 1}
    assert not pairs(client, w)
    with SessionLocal() as db:
        assert db.get(SpareMerge, source["id"]).target_id == keep["id"]
        assert not db.get(SparePart, source["id"]).is_active
        assert db.get(SpareUsage, pending["id"]).original_code == source["code"]
        assert db.scalar(select(AuditLog).where(AuditLog.entity == "spare_part", AuditLog.action == "merge",
                                                AuditLog.entity_id == str(keep["id"])))
        moved = list(db.scalars(select(SpareMovement).where(SpareMovement.spare_id == keep["id"])))
        assert len(moved) == 3 and sum(m.original_code == source["code"] for m in moved) == 2
        assert all(db.get(SpareBalance, m.balance_id).spare_id == keep["id"] for m in moved)
    found = client.get(BASE, headers=w["h"], params={"q": source["code"], "include_inactive": True}).json()
    assert [p["id"] for p in found["items"]] == [keep["id"]]
    assert client.patch(f"{BASE}/{source['id']}", headers=w["h"], json={"is_active": True}).status_code == 409
    assert commit(client, w, pending_sheet).status_code == 409
    assert not preview(client, w, [["备件编码", "名称", "规格型号"], ["SP-0082", "旧档", "X"]])["valid"]
    assert preview(client, w, [["名称", "型号", "厂家"],
                               [keep["name"]["zh"], keep["model"], "Siemens"]])["valid"]
    url = f"{BASE}/usages/{pending['id']}"
    assert client.post(url + "/confirm", headers=w["h"]).status_code == 200
    assert amounts(api_stock(client, w, keep)) == (6, 0, 6)
    assert client.post(url + "/return", headers=w["h"],
                       json={"client_id": str(uuid4()), "quantity": 1}).status_code == 200
    assert amounts(api_stock(client, w, keep)) == (7, 0, 7)
    check(client, w)
    assert not [r for r in issues(client, w) if r["category"] == "stock" and r["status"] == "open"]


@pytest.mark.parametrize("a,b,reason", [
    ({"manufacturer": "西门子"}, {"manufacturer": "Siemens", "order_number": "00123"}, "order"),
    ({"order_number": "001"}, {"order_number": "01"}, "order"),
    ({"unit": "kg"}, {"unit": "piece"}, "unit"),
    ({"manufacturer": "A"}, {"manufacturer": "B"}, "maker"),
])
def test_conflicts_cannot_be_forced(client, spare_workshop, a, b, reason):
    w = spare_workshop
    p = api_part(client, w, **a)
    api_part(client, w, **b)
    check(client, w)
    issue, = pairs(client, w)
    plan = inspect(client, w, issue, p)
    assert reason in plan["blocked"] and not plan["token"]
    assert apply(client, w, plan, token="a"*64).status_code == 409
    assert client.get(BASE, headers=w["h"]).json()["total"] == 2


def test_stale_preview_and_inconsistent_ledger_are_rejected(client, spare_workshop):
    w = spare_workshop
    p, other = api_part(client, w), api_part(client, w)
    check(client, w)
    issue, = pairs(client, w)
    plan = inspect(client, w, issue, p)
    api_receive(client, w, other, 1)
    assert apply(client, w, plan).status_code == 409
    assert amounts(api_stock(client, w, other)) == (1, 0, 1)
    with SessionLocal() as db:
        db.scalar(select(SpareBalance).where(SpareBalance.spare_id == other["id"])).quantity = 3
        db.commit()
    plan = inspect(client, w, issue, p)
    assert "ledger" in plan["blocked"] and not plan["token"]


def test_guards_and_chained_merges(client, spare_workshop, admin_h):
    w = spare_workshop
    a, b, c = [api_part(client, w) for _ in range(3)]
    check(client, w)
    found = pairs(client, w)
    assert len(found) == 2
    first = next(i for i in found if b["id"] in i["raw"]["ids"])
    inspect(client, {"h": admin_h}, first, a, 404)
    inspect(client, w, first, c, 409)
    manager = {"h": user_headers(client, w, admin_h, manage=True)}
    plan = inspect(client, manager, first, b)
    assert apply(client, manager, plan).status_code == 403
    assert apply(client, w, plan).status_code == 409
    assert apply(client, w, inspect(client, w, first, b)).status_code == 200
    second, = pairs(client, w)
    assert apply(client, w, inspect(client, w, second, c)).status_code == 200
    assert not pairs(client, w)
    assert api_stock(client, w, c)["merged_codes"] == sorted([a["code"], b["code"]])
    assert client.delete(f"{BASE}/{c['id']}", headers=w["h"]).status_code == 409


def test_completion_can_raise_and_resolve_findings_without_deleting_parts(client, spare_workshop):
    w = spare_workshop
    a = api_part(client, w, manufacturer="SKF", technical_parameters="P6")
    b = api_part(client, w, model="other")
    check(client, w)
    assert not pairs(client, w)
    url = f"{BASE}/{b['id']}"
    patch = {"model": a["model"], "manufacturer": "SKF", "technical_parameters": "P6"}
    assert client.patch(url, headers=w["h"], json=patch).status_code == 200
    check(client, w)
    row, = pairs(client, w)
    assert row["raw"]["basis"] == "exact"
    response = client.patch(f"{BASE}/issues/{row['id']}", headers=w["h"],
                            json={"status": "resolved", "note": "Different items"})
    assert response.status_code == 200, response.text
    check(client, w)
    assert not pairs(client, w)
    assert client.patch(url, headers=w["h"], json={"order_number": "123"}).status_code == 200
    check(client, w)
    assert pairs(client, w)[0]["id"] == row["id"]
    assert client.patch(url, headers=w["h"], json={"model": "other"}).status_code == 200
    check(client, w)
    assert not pairs(client, w)
    assert client.get(BASE, headers=w["h"]).json()["total"] == 2


def test_failure_rolls_back_balance_history_and_archiving(client, spare_workshop, monkeypatch):
    from app import spare_issue_service

    w = spare_workshop
    a, b = api_part(client, w), api_part(client, w)
    api_receive(client, w, a, 3)
    api_receive(client, w, b, 5)
    check(client, w)
    issue, = pairs(client, w)
    plan = inspect(client, w, issue, a)
    def fail(*_args):
        raise RuntimeError("injected failure")
    monkeypatch.setattr(spare_issue_service, "refresh_duplicates", fail)
    with pytest.raises(RuntimeError, match="injected failure"):
        apply(client, w, plan)
    assert amounts(api_stock(client, w, a)) == (3, 0, 3)
    assert amounts(api_stock(client, w, b)) == (5, 0, 5)
    assert pairs(client, w)[0]["id"] == issue["id"]
    with SessionLocal() as db:
        assert db.get(SpareMerge, b["id"]) is None
        assert db.scalar(select(SpareMovement).where(SpareMovement.spare_id == b["id"])).quantity == 5


def test_confirmed_usage_stays_returnable_and_unrelated_issue_stays_open(client, spare_workshop):
    w = spare_workshop
    a, b = api_part(client, w), api_part(client, w)
    api_receive(client, w, b, 7)
    u = reserve(client, w, b, 3)
    url = f"{BASE}/usages/{u['id']}"
    assert client.post(url + "/confirm", headers=w["h"]).status_code == 200
    note = client.post(BASE + "/issues", headers=w["h"], json={
        "category": "other", "problem": "Verify shelf", "spare_id": b["id"],
    })
    assert note.status_code == 201, note.text
    check(client, w)
    issue, = pairs(client, w)
    assert apply(client, w, inspect(client, w, issue, a)).status_code == 200
    manual = next(i for i in issues(client, w) if i["problem"] == "Verify shelf")
    assert manual["status"] == "open" and manual["spare_id"] == a["id"]
    assert client.post(url + "/return", headers=w["h"],
                       json={"client_id": str(uuid4()), "quantity": 2}).status_code == 200
    assert amounts(api_stock(client, w, a)) == (6, 0, 6)
    check(client, w)
    assert not [i for i in issues(client, w) if i["category"] == "stock" and i["status"] == "open"]


def test_two_reservations_for_same_task_remain_individually_traceable(client, spare_workshop):
    from .test_spares import api_task, api_usage

    w = spare_workshop
    a, b = api_part(client, w), api_part(client, w)
    api_receive(client, w, a, 3)
    api_receive(client, w, b, 5)
    task = api_task(client, w)
    left = api_usage(client, w, a, task=task, quantity=1)
    right = api_usage(client, w, b, task=task, quantity=2)
    check(client, w)
    row, = pairs(client, w)
    assert apply(client, w, inspect(client, w, row, a)).status_code == 200
    assert amounts(api_stock(client, w, a)) == (8, 3, 5)
    with SessionLocal() as db:
        reservations = list(db.scalars(select(SpareUsage).where(SpareUsage.task_id == task["id"])))
        assert {r.id for r in reservations} == {left["id"], right["id"]}
        assert all(r.spare_id == a["id"] for r in reservations)
        assert len({r.balance_id for r in reservations}) == 1
        assert sum(r.active_key is not None for r in reservations) == 1
    assert api_usage(client, w, a, task=task)["id"] == left["id"]
    assert client.post(f"{BASE}/usages/{left['id']}/cancel", headers=w["h"]).status_code == 200
    assert client.post(f"{BASE}/usages/{right['id']}/confirm", headers=w["h"]).status_code == 200
    assert amounts(api_stock(client, w, a)) == (6, 0, 6)
    check(client, w)
    assert not [i for i in issues(client, w) if i["category"] == "stock" and i["status"] == "open"]

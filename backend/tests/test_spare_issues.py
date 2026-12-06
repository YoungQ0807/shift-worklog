"""Durable source remarks and read-only, scoped consistency checks."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import alerts, migrate
from app.db import SessionLocal
from app.models import Role, SpareBalance, SpareIssue, SpareMovement, SpareUsage, Task, User
from .test_spares import api_part, api_receive, api_stock, api_task, api_usage, spare_workshop


BASE = "/api/spares"


@pytest.fixture(autouse=True)
def quiet_health(monkeypatch):
    monkeypatch.setattr(alerts, "current", lambda _now: [])


def check(client, w, headers=None):
    response = client.post(BASE + "/self-check", headers=headers or w["h"])
    assert response.status_code == 200, response.text
    return response.json()


def issues(client, w, headers=None):
    response = client.get(BASE + "/issues", headers=headers or w["h"], params={"status": "all", "page_size": 200})
    assert response.status_code == 200, response.text
    return response.json()["items"]


def complete_part(client, w, **values):
    return api_part(client, w, manufacturer="Synthetic maker", technical_parameters="24 V DC; 8 outputs", **values)


def user_headers(client, w, admin_h, manage=False):
    suffix = uuid4().hex[:10]
    response = client.post("/api/roles", headers=admin_h, json={
        "name_en": "Issue user " + suffix, "login_mode": "password",
        "permissions": {"task.view": "dept", "spare.view": "dept", "spare.manage": "dept" if manage else "none"},
    })
    assert response.status_code == 201, response.text
    role_id = response.json()["id"]
    worker = client.post("/api/workers", headers=w["h"], json={"name": "Issue " + suffix, "team_id": w["team"]}).json()
    assert client.patch(f"/api/workers/{worker['id']}", headers=w["h"], json={"role_id": role_id}).status_code == 200
    username = "issue-" + suffix
    account = client.put(f"/api/workers/{worker['id']}/account", headers=w["h"], json={"username": username, "password": "IssueTest2026"})
    assert account.status_code == 200, account.text
    with SessionLocal() as db:
        db.get(User, account.json()["user_id"]).must_change_password = False
        db.commit()
    login = client.post("/api/auth/login", data={"username": username, "password": "IssueTest2026"})
    assert login.status_code == 200, login.text
    return {"Authorization": "Bearer " + login.json()["access_token"]}


def test_primary_technical_fields_are_saved_separately_and_searchable(client, spare_workshop):
    w = spare_workshop
    part = complete_part(client, w)
    assert part["manufacturer"] == "Synthetic maker"
    assert part["technical_parameters"] == "24 V DC; 8 outputs"
    assert "area" in part["equipment"][0] and part["equipment"][0]["department_id"] == w["id"]
    changed = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"manufacturer": "Updated maker"})
    assert changed.status_code == 200
    assert changed.json()["technical_parameters"] == part["technical_parameters"]
    found = client.get(BASE, headers=w["h"], params={"q": "Updated maker"}).json()
    assert part["id"] in {item["id"] for item in found["items"]}
    assert api_stock(client, w, part)["quantity"] == 0


def test_issue_identity_notes_status_and_department_permission(client, spare_workshop, admin_h):
    w = spare_workshop
    part = complete_part(client, w)
    body = {"client_id": str(uuid4()), "category": "model", "problem": "型号需要核对", "spare_id": part["id"],
            "source_file": "C:\\private\\synthetic.xlsx", "source_sheet": "PLC", "source_row": 4,
            "raw": {"model": "ORIGINAL-MODEL"}}
    response = client.post(BASE + "/issues", headers=w["h"], json=body)
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["source_file"] == "synthetic.xlsx"
    updated = client.patch(f"{BASE}/issues/{item['id']}", headers=w["h"], json={"note": "保留人工核对说明", "status": "resolved"})
    assert updated.status_code == 200 and updated.json()["resolved_at"]
    retry = client.post(BASE + "/issues", headers=w["h"], json=body).json()
    assert retry["id"] == item["id"] and retry["note"] == "保留人工核对说明" and retry["status"] == "resolved"
    member = user_headers(client, w, admin_h)
    assert any(row["id"] == item["id"] for row in issues(client, w, member))
    assert client.post(BASE + "/issues", headers=member, json=body).status_code == 403
    assert client.post(BASE + "/self-check", headers=member).status_code == 403
    assert client.patch(f"{BASE}/issues/{item['id']}", headers=member, json={"note": "forbidden"}).status_code == 403
    other = client.post("/api/departments", headers=admin_h, json={"name_zh": "Another issue " + uuid4().hex[:8]}).json()
    foreign = {**admin_h, "X-Department": str(other["id"])}
    assert client.get(BASE + "/issues", headers=foreign).json()["total"] == 0
    assert client.patch(f"{BASE}/issues/{item['id']}", headers=foreign, json={"note": "wrong workshop"}).status_code == 404
    assert client.post(BASE + "/issues", headers=foreign, json=body).status_code == 400
    assert client.delete(f"{BASE}/{part['id']}", headers=w["h"]).status_code == 409


def test_self_check_reopens_real_problems_and_closes_only_fixed_system_findings(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = api_part(client, w, model="", equipment_ids=[])
    first = check(client, w, manager)
    assert first["created"] == 1 and "stock" in first["modules_checked"] and "roles" not in first["modules_checked"]
    row = next(row for row in issues(client, w) if row["spare_id"] == part["id"])
    assert row["origin"] == "self_check" and row["raw"]["check_code"] == "missing_fields"
    assert check(client, w, manager)["created"] == 0
    client.patch(f"{BASE}/issues/{row['id']}", headers=manager, json={"note": "待核实，保留原文", "status": "resolved"})
    repeated = check(client, w, manager)
    reopened = next(item for item in issues(client, w) if item["id"] == row["id"])
    assert repeated["updated"] == 1 and reopened["status"] == "open" and reopened["note"] == "待核实，保留原文"
    manual = client.post(BASE + "/issues", headers=manager, json={"problem": "人工问题仍待处理"}).json()
    fixed = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"model": "VALID-01", "manufacturer": "Maker",
        "technical_parameters": "24 V DC", "equipment_ids": [w["equipment"]["id"]]})
    assert fixed.status_code == 200
    assert check(client, w, manager)["resolved"] == 1
    states = {item["id"]: item["status"] for item in issues(client, w)}
    assert states[row["id"]] == "resolved" and states[manual["id"]] == "open"
    assert api_stock(client, w, part)["quantity"] == 0


def test_stock_checks_detect_discrepancies_without_repairing_stock(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = complete_part(client, w)
    api_receive(client, w, part, 5)
    usage = api_usage(client, w, part)
    with SessionLocal() as db:
        balance = db.get(SpareBalance, usage["balance_id"])
        balance.quantity, balance.reserved_qty = 6, 0  # Legal SQL values, inconsistent with the ledger and pending request.
        db.commit()
        before = (balance.quantity, balance.reserved_qty, balance.version,
                  len(list(db.scalars(select(SpareMovement).where(SpareMovement.spare_id == part["id"])))) )
    result = check(client, w, manager)
    codes = {row["raw"]["check_code"] for row in issues(client, w) if row["origin"] == "self_check"}
    assert {"ledger_total", "reservation_total"} <= codes and result["created"] == 2
    with SessionLocal() as db:
        balance = db.get(SpareBalance, usage["balance_id"])
        after = (balance.quantity, balance.reserved_qty, balance.version,
                 len(list(db.scalars(select(SpareMovement).where(SpareMovement.spare_id == part["id"])))) )
        assert before == after
        assert db.get(SpareUsage, usage["id"]).status == "pending"


def test_duplicate_confirmed_issue_is_reported_without_another_deduction(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = complete_part(client, w)
    api_receive(client, w, part, 5)
    usage = api_usage(client, w, part)
    assert client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=w["h"]).status_code == 200
    with SessionLocal() as db:
        db.add(SpareMovement(client_id=str(uuid4()), group_id=str(uuid4()), department_id=w["id"], spare_id=part["id"],
            balance_id=usage["balance_id"], kind="issue", quantity=-1, before_qty=4, after_qty=3,
            usage_id=usage["id"], user_id=1, note="Synthetic corrupt duplicate"))
        db.commit()
    check(client, w, manager)
    assert any(row["raw"].get("check_code") == "confirmed_issue" for row in issues(client, w))
    assert api_stock(client, w, part)["quantity"] == 4


def test_legitimate_pause_is_not_a_state_error_but_broken_task_is(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    item = api_task(client, w)
    with SessionLocal() as db:
        task = db.get(Task, item["id"])
        task.status, task.start_at, task.end_at = "in_progress", datetime.now(timezone.utc) - timedelta(hours=1), datetime.now(timezone.utc)
        db.commit()
    check(client, w, manager)
    assert not any(row["raw"].get("check_code") == "state_time" for row in issues(client, w))
    with SessionLocal() as db:
        task = db.get(Task, item["id"])
        task.status, task.start_at, task.end_at = "done", None, None
        db.commit()
    check(client, w, manager)
    assert any(row["raw"].get("check_code") == "state_time" for row in issues(client, w))


def test_global_health_is_admin_only_and_unchecked_modules_do_not_auto_close(client, spare_workshop, admin_h, monkeypatch):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    monkeypatch.setattr(alerts, "current", lambda _now: [{"code": "disk_low", "path": "SYNTHETIC GLOBAL PATH", "free_gb": 1.0, "free_pct": 2.0}])
    result = check(client, w)
    assert {"roles", "accounts", "configuration", "storage"} <= set(result["modules_checked"])
    item = next(row for row in issues(client, w) if row["raw"].get("module") == "storage")
    assert item["visibility"] == "admin"
    assert "SYNTHETIC GLOBAL PATH" not in str(issues(client, w, manager))
    assert client.patch(f"{BASE}/issues/{item['id']}", headers=manager, json={"note": "not allowed"}).status_code == 404
    monkeypatch.setattr(alerts, "current", lambda _now: [])
    check(client, w, manager)
    assert next(row for row in issues(client, w) if row["id"] == item["id"])["status"] == "open"
    check(client, w)
    assert next(row for row in issues(client, w) if row["id"] == item["id"])["status"] == "resolved"


def test_admin_checks_invalid_role_account_and_migration_without_changing_them(client, spare_workshop, admin_h, monkeypatch):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    role = client.post("/api/roles", headers=admin_h, json={"name_en": "Synthetic global " + uuid4().hex[:8]}).json()
    with SessionLocal() as db:
        db.get(Role, role["id"]).permissions = {"spare.view": "invalid-scope"}
        account = User(username="bad-link-" + uuid4().hex[:8], password_hash="SYNTHETIC-NOT-A-REAL-PASSWORD",
                       full_name="Synthetic unlinked account", role="staff", worker_id=None, is_active=True)
        db.add(account)
        db.commit()
        account_id = account.id
    head = migrate.head_revision
    monkeypatch.setattr(migrate, "head_revision", lambda *_args: "9999")
    result = check(client, w)
    rows = issues(client, w)
    selected = [row for row in rows if (row["raw"].get("module") == "roles" and row["raw"].get("object_id") == role["id"]) or
                (row["raw"].get("module") == "accounts" and row["raw"].get("object_id") == account_id) or
                row["raw"].get("check_code") == "migration_head"]
    assert len(selected) == 3 and all(row["visibility"] == "admin" for row in selected)
    assert "configuration" in result["counts"]
    assert "SYNTHETIC-NOT-A-REAL-PASSWORD" not in str(rows)
    assert not ({row["id"] for row in selected} & {row["id"] for row in issues(client, w, manager)})
    with SessionLocal() as db:
        assert db.get(Role, role["id"]).permissions["spare.view"] == "invalid-scope"
        assert db.get(User, account_id).worker_id is None
        db.get(Role, role["id"]).permissions = {}
        db.delete(db.get(User, account_id))
        db.commit()
    monkeypatch.setattr(migrate, "head_revision", head)
    check(client, w)
    states = {row["id"]: row["status"] for row in issues(client, w)}
    assert all(states[row["id"]] == "resolved" for row in selected)

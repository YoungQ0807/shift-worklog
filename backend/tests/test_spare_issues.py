"""Durable source remarks and read-only, scoped consistency checks."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import alerts, migrate
from app.db import SessionLocal
from app.models import Role, SpareBalance, SpareIssue, SpareMovement, SparePart, SpareUsage, Task, User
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
    part = api_part(client, w, manufacturer="Synthetic maker", technical_parameters="24 V DC; 8 outputs", **values)
    # 设备上有型号、厂家一样的部件：自检不报「找不到对应的设备部件」
    response = client.post(f"/api/equipment/{w['equipment']['id']}/parts", headers=w["h"], json={
        "name": {"zh": "部件 " + uuid4().hex[:6]}, "model": part["model"], "manufacturer": part["manufacturer"]})
    assert response.status_code == 201, response.text
    return part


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


def _row_for(client, w, part_id, code="missing_fields"):
    return next(row for row in issues(client, w) if row["spare_id"] == part_id and row["raw"].get("check_code") == code)


def test_self_check_reopens_real_problems_and_closes_only_fixed_system_findings(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = api_part(client, w, model="", equipment_ids=[])
    first = check(client, w, manager)
    assert first["created"] == 1 and "stock" in first["modules_checked"] and "roles" not in first["modules_checked"]
    row = _row_for(client, w, part["id"])
    assert row["origin"] == "self_check" and row["raw"]["missing_fields"] == ["规格型号"]
    assert check(client, w, manager)["created"] == 0
    # 人工标「已处理」：同样的问题下次自检不再重新打开
    client.patch(f"{BASE}/issues/{row['id']}", headers=manager, json={"note": "待核实，保留原文", "status": "resolved"})
    repeated = check(client, w, manager)
    kept = _row_for(client, w, part["id"])
    assert repeated["updated"] == 0 and kept["status"] == "resolved" and kept["note"] == "待核实，保留原文"
    # 问题变了（又缺了名称）→ 重新打开，人工备注保留
    with SessionLocal() as db:
        item = db.get(SparePart, part["id"])
        item.name_zh = item.name_sr = item.name_en = ""
        db.commit()
    changed = check(client, w, manager)
    reopened = _row_for(client, w, part["id"])
    assert changed["updated"] == 1 and reopened["status"] == "open" and reopened["note"] == "待核实，保留原文"
    assert reopened["raw"]["missing_fields"] == ["名称", "规格型号"]
    manual = client.post(BASE + "/issues", headers=manager, json={"problem": "人工问题仍待处理"}).json()
    fixed = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"model": "VALID-01", "name": {"zh": "模拟量模块"}, "lang": "zh"})
    assert fixed.status_code == 200
    assert check(client, w, manager)["resolved"] == 1
    states = {item["id"]: item["status"] for item in issues(client, w)}
    assert states[row["id"]] == "resolved" and states[manual["id"]] == "open"
    # 修好后同样的问题又出现 → 重新提醒（自动关闭不记指纹）
    assert client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"model": ""}).status_code == 200
    again = check(client, w, manager)
    assert again["updated"] == 1 and _row_for(client, w, part["id"])["status"] == "open"
    assert api_stock(client, w, part)["quantity"] == 0


def test_only_name_and_model_are_required_by_self_check(client, spare_workshop, admin_h):
    """厂家、技术参数、编码、适用设备可以空着；以前按这些报的「资料缺少」再自检时自动关掉。"""
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = api_part(client, w, equipment_ids=[])  # 有名称和型号，没有厂家、参数、适用设备
    with SessionLocal() as db:  # 旧规则留下的「资料缺少：生产厂家、主要技术参数、适用设备」
        db.add(SpareIssue(department_id=w["id"], source_key=f"check:spares:part:{part['id']}:missing_fields",
                          origin="self_check", category="data", problem="备件资料缺少：生产厂家、主要技术参数、适用设备",
                          raw={"module": "spares", "check_code": "missing_fields"}, spare_id=part["id"],
                          status="open", created_by=1, updated_by=1))
        db.commit()
    result = check(client, w, manager)
    assert result["resolved"] >= 1
    assert result["open_count"] == client.get(BASE + "/issues", headers=manager).json()["open_count"]
    assert _row_for(client, w, part["id"])["status"] == "resolved"
    # 只剩「找不到对应的设备部件」（这个备件确实没有部件对得上），没有资料缺少
    assert not any(row["spare_id"] == part["id"] and row["status"] == "open" and row["raw"].get("check_code") != "no_part"
                   for row in issues(client, w))


def test_manual_reopen_and_reresolve_tracks_latest_finding(client, spare_workshop, admin_h):
    w = spare_workshop
    manager = user_headers(client, w, admin_h, manage=True)
    part = api_part(client, w, model="")
    check(client, w, manager)
    row = _row_for(client, w, part["id"])
    client.patch(f"{BASE}/issues/{row['id']}", headers=manager, json={"status": "resolved"})
    # 人工改回「待核对」再关：仍按当时的问题记，自检不打开
    client.patch(f"{BASE}/issues/{row['id']}", headers=manager, json={"status": "open"})
    with SessionLocal() as db:
        assert db.get(SpareIssue, row["id"]).ack_signature is None
    client.patch(f"{BASE}/issues/{row['id']}", headers=manager, json={"status": "resolved"})
    assert check(client, w, manager)["updated"] == 0
    assert _row_for(client, w, part["id"])["status"] == "resolved"
    # 人工记的问题不受影响（不是自检的，不记指纹）
    manual = client.post(BASE + "/issues", headers=manager, json={"problem": "人工记录"}).json()
    client.patch(f"{BASE}/issues/{manual['id']}", headers=manager, json={"status": "resolved"})
    with SessionLocal() as db:
        assert db.get(SpareIssue, manual["id"]).ack_signature is None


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


def test_every_self_check_finding_has_trilingual_text():
    """异常提醒按问题代码显示当前语言：自检新加的问题要在 spareMessages.js 的 alert.checks 里补三语。"""
    import json, re
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    source = (root / "backend/app/spare_issue_service.py").read_text(encoding="utf-8")
    text = (root / "frontend/src/spareMessages.js").read_text(encoding="utf-8")
    messages = json.loads(text[text.index("{"):text.rindex("}") + 1])
    pairs = {pair for pair in re.findall(r'finding\("\w+", "(\w+)", [^,]+, "(\w+)"', source) if pair[1] != "missing_"}
    pairs |= {(kind, "missing_ref") for kind in re.findall(r'finding\("\w+", "(\w+)", [^,]+, "missing_" \+ key', source)}
    health = re.search(r"descriptions = (\{.*?\})", source, re.S).group(1)
    pairs |= {("health", code) for code in re.findall(r'"(\w+)":', health)} | {("health", "other")}
    assert len(pairs) > 25
    for lang in ("zh", "sr", "en"):
        checks = messages[lang]["alert"]["checks"]
        missing = sorted(f"{kind}.{code}" for kind, code in pairs if code not in checks.get(kind, {}))
        assert not missing, (lang, missing)


def test_imported_missing_fields_rechecked_without_losing_source(client, spare_workshop):
    w = spare_workshop
    complete = api_part(client, w)
    incomplete = api_part(client, w, model="")
    message = "资料待补：生产厂家、主要技术参数"

    def add(**changes):
        body = {"origin": "import", "category": "data", "spare_id": complete["id"],
                "problem": message, "note": "保留备注", "raw": {"row": 7}, **changes}
        response = client.post(BASE + "/issues", headers=w["h"], json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    legacy = add()
    mixed = add(spare_id=incomplete["id"], problem="资料待补：规格型号、生产厂家")
    protected = [add(origin="manual"), add(spare_id=None), add(category="equipment"),
                 add(problem="资料待补：生产厂家、设备未唯一匹配"), add(problem="资料待补：")]
    assert check(client, w)["resolved"] >= 2
    rows = {row["id"]: row for row in issues(client, w)}
    assert rows[legacy]["status"] == rows[mixed]["status"] == "resolved"
    assert rows[legacy]["problem"] == message and rows[legacy]["note"] == "保留备注"
    assert rows[legacy]["raw"] == {"row": 7} and rows[legacy]["resolved_at"]
    assert all(rows[key]["status"] == "open" for key in protected)
    assert _row_for(client, w, incomplete["id"])["raw"]["missing_fields"] == ["规格型号"]
    assert check(client, w)["resolved"] == 0

"""Real maintenance use requests reserve once and confirm one stock issue."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest

from app.db import SessionLocal
from app.models import User

BASE = "/api/spares"


@pytest.fixture
def spare_workshop(client, admin_h):
    suffix = uuid4().hex[:9]
    response = client.post("/api/departments", headers=admin_h, json={
        "name_zh": "备件测试 " + suffix, "name_sr": "Delovi " + suffix, "name_en": "Spares " + suffix,
    })
    assert response.status_code == 201, response.text
    dept = response.json()["id"]
    headers = {**admin_h, "X-Department": str(dept)}
    response = client.post("/api/teams", headers=headers, json={
        "name_en": "Spare team " + suffix, "kind": "cycle", "is_main": True,
        "pattern": ["day"], "cycle_start": "2026-01-01",
    })
    assert response.status_code == 201, response.text
    team = response.json()["id"]
    response = client.post("/api/equipment", headers=headers, json={
        "code": "BM-" + suffix, "name": {"zh": "球磨机"}, "lang": "zh",
    })
    assert response.status_code == 201, response.text
    return {"id": dept, "h": headers, "team": team, "equipment": response.json()}


def api_part(client, workshop, **fields):
    response = client.post(BASE, headers=workshop["h"], json={
        "code": "SP-" + uuid4().hex[:10], "name": {"zh": "模拟量模块"}, "lang": "zh",
        "model": "6ES7532-5HF00-0AB0", "unit": "piece", "equipment_ids": [workshop["equipment"]["id"]],
        **fields,
    })
    assert response.status_code == 201, response.text
    return response.json()


def api_stock(client, workshop, part):
    response = client.get(f"{BASE}/{part['id']}", headers=workshop["h"])
    assert response.status_code == 200, response.text
    return response.json()


def api_receive(client, workshop, part, quantity=5, location="A-02", **fields):
    response = client.post(f"{BASE}/{part['id']}/receive", headers=workshop["h"], json={
        "client_id": str(uuid4()), "location": location, "quantity": quantity, **fields,
    })
    assert response.status_code == 200, response.text
    return response.json()


def api_task(client, workshop, **fields):
    response = client.post("/api/tasks", headers=workshop["h"], json={
        "client_id": str(uuid4()), "content": "更换球磨机模块", "lang": "zh", "team_id": workshop["team"],
        "equipment_id": workshop["equipment"]["id"], **fields,
    })
    assert response.status_code == 201, response.text
    return response.json()


def api_usage(client, workshop, part, task=None, **fields):
    response = client.post(BASE + "/usages", headers=workshop["h"], json={
        "client_id": str(uuid4()), "spare_id": part["id"], "quantity": 1,
        **({"task_id": task["id"]} if task else {}), **fields,
    })
    assert response.status_code in (200, 201), response.text
    return response.json()


def amounts(part):
    return tuple(Decimal(str(part[key])) for key in ("quantity", "reserved_qty", "available_qty"))


def test_project_recommends_machine_parts_and_children_inherit_equipment(client, spare_workshop):
    w = spare_workshop
    match = api_part(client, w)
    other = api_part(client, w, equipment_ids=[])
    response = client.post("/api/projects", headers=w["h"], json={
        "name": "球磨机检修", "lang": "zh", "team_id": w["team"], "equipment_id": w["equipment"]["id"],
        "subs": [{"content": "更换模块", "team_id": w["team"]}],
    })
    assert response.status_code == 201, response.text
    project = response.json()
    assert project["equipment_id"] == w["equipment"]["id"]
    assert project["subs"][0]["equipment"]["id"] == w["equipment"]["id"]
    response = client.get(BASE, headers=w["h"], params={"equipment_id": project["equipment_id"]})
    assert response.status_code == 200, response.text
    assert {p["id"] for p in response.json()["items"]} == {match["id"]}
    assert other["id"] != match["id"]
    assert amounts(api_stock(client, w, match)) == (0, 0, 0)


def test_task_and_warehouse_confirm_the_same_issue_once(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 5)
    task = api_task(client, w)
    usage = api_usage(client, w, part, task)
    assert usage["status"] == "pending"
    assert amounts(api_stock(client, w, part)) == (5, 1, 4)
    second_screen = api_usage(client, w, part, task)
    assert second_screen["id"] == usage["id"]
    assert amounts(api_stock(client, w, part)) == (5, 1, 4)
    for _ in range(3):
        confirmed = client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=w["h"], json={})
        assert confirmed.status_code == 200, confirmed.text
        assert confirmed.json()["status"] == "confirmed"
    assert amounts(api_stock(client, w, part)) == (4, 0, 4)
    assert api_usage(client, w, part, task)["id"] == usage["id"]
    entries = client.get(BASE + "/movements", headers=w["h"], params={"spare_id": part["id"]}).json()["items"]
    assert sum(entry["kind"] == "issue" for entry in entries) == 1


def test_additional_use_requires_an_explicit_reason_and_reserves_remaining_stock(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 2)
    task = api_task(client, w)
    first = api_usage(client, w, part, task)
    response = client.post(BASE + "/usages", headers=w["h"], json={
        "client_id": str(uuid4()), "spare_id": part["id"], "quantity": 1, "task_id": task["id"], "additional": True,
    })
    assert response.status_code == 400
    second = api_usage(client, w, part, task, additional=True, note="第二个模块也需要更换")
    assert second["id"] != first["id"]
    assert amounts(api_stock(client, w, part)) == (2, 2, 0)
    response = client.post(f"{BASE}/{part['id']}/transfer", headers=w["h"], json={
        "client_id": str(uuid4()), "from_balance_id": first["balance_id"], "location": "B-01", "quantity": 1,
    })
    assert response.status_code == 409


def test_cancel_and_return_are_repeatable_and_cannot_over_return(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 3)
    usage = api_usage(client, w, part)
    for _ in range(2):
        response = client.post(f"{BASE}/usages/{usage['id']}/cancel", headers=w["h"], json={})
        assert response.status_code == 200, response.text
    assert amounts(api_stock(client, w, part)) == (3, 0, 3)
    usage = api_usage(client, w, part, quantity=2)
    assert client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=w["h"], json={}).status_code == 200
    body = {"client_id": str(uuid4()), "quantity": 1, "note": "未使用余料退回"}
    for _ in range(2):
        response = client.post(f"{BASE}/usages/{usage['id']}/return", headers=w["h"], json=body)
        assert response.status_code == 200, response.text
    assert amounts(api_stock(client, w, part)) == (2, 0, 2)
    response = client.post(f"{BASE}/usages/{usage['id']}/return", headers=w["h"], json={
        "client_id": str(uuid4()), "quantity": 2, "note": "超过原领用余量",
    })
    assert response.status_code == 409
    assert amounts(api_stock(client, w, part)) == (2, 0, 2)


def test_two_people_cannot_reserve_the_same_last_piece(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 1)
    balance = api_stock(client, w, part)["balances"][0]["id"]
    def reserve(_):
        return client.post(BASE + "/usages", headers=w["h"], json={
            "client_id": str(uuid4()), "spare_id": part["id"], "balance_id": balance, "quantity": 1,
        })
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(reserve, range(2)))
    assert sorted(r.status_code for r in responses) == [201, 409], [r.text for r in responses]
    assert amounts(api_stock(client, w, part)) == (1, 1, 0)


def test_receipt_transfer_and_count_preserve_trace_and_reject_stale_counts(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, unit="m")
    key = str(uuid4())
    for _ in range(2):
        api_receive(client, w, part, "5.125", client_id=key)
    assert amounts(api_stock(client, w, part)) == (Decimal("5.125"), 0, Decimal("5.125"))
    balance = api_stock(client, w, part)["balances"][0]
    transferred = client.post(f"{BASE}/{part['id']}/transfer", headers=w["h"], json={
        "client_id": str(uuid4()), "from_balance_id": balance["id"], "location": "B-01", "quantity": "1.125",
    })
    assert transferred.status_code == 200, transferred.text
    after = api_stock(client, w, part)
    assert amounts(after)[0] == Decimal("5.125")
    stale = client.post(f"{BASE}/{part['id']}/count", headers=w["h"], json={
        "client_id": str(uuid4()), "balance_id": balance["id"], "quantity": "3.5", "expected_version": balance["version"], "note": "盘点",
    })
    assert stale.status_code == 409
    current = next(b for b in after["balances"] if b["id"] == balance["id"])
    counted = client.post(f"{BASE}/{part['id']}/count", headers=w["h"], json={
        "client_id": str(uuid4()), "balance_id": current["id"], "quantity": "3.5", "expected_version": current["version"], "note": "实盘少0.5米",
    })
    assert counted.status_code == 200, counted.text
    assert amounts(api_stock(client, w, part))[0] == Decimal("4.625")


def test_cross_workshop_and_default_member_permissions_do_not_allow_stock_changes(client, spare_workshop, admin_h, leader_h):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 2)
    assert client.get(f"{BASE}/{part['id']}", headers=leader_h).status_code == 404
    response = client.post("/api/workers", headers=w["h"], json={"name": "Spare member", "team_id": w["team"]})
    worker_id = response.json()["id"]
    account = client.put(f"/api/workers/{worker_id}/account", headers=w["h"], json={"password": "Spare2026"}).json()
    with SessionLocal() as db:
        db.get(User, account["user_id"]).must_change_password = False
        db.commit()
    response = client.post("/api/auth/pin", json={"user_id": account["user_id"], "pin": "Spare2026"})
    headers = {"Authorization": "Bearer " + response.json()["access_token"]}
    own_task = api_task(client, w, worker_ids=[worker_id])
    response = client.post(BASE + "/usages", headers=headers, json={
        "client_id": str(uuid4()), "spare_id": part["id"], "task_id": own_task["id"], "quantity": 1,
    })
    assert response.status_code == 201, response.text
    usage = response.json()
    assert client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=headers, json={}).status_code == 403
    assert client.post(BASE, headers=headers, json={"name": {"zh": "越权新增"}}).status_code == 403
    other_task = api_task(client, w)
    response = client.post(BASE + "/usages", headers=headers, json={
        "client_id": str(uuid4()), "spare_id": part["id"], "task_id": other_task["id"], "quantity": 1,
    })
    assert response.status_code == 403
    assert client.get(BASE + "/export", headers=headers).status_code == 403


def test_decimal_stock_reservation_and_returns_do_not_drift(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w, unit="m")
    api_receive(client, w, part, "0.3")
    first = api_usage(client, w, part, quantity="0.1")
    second = api_usage(client, w, part, quantity="0.2")
    assert amounts(api_stock(client, w, part)) == (Decimal("0.3"), Decimal("0.3"), 0)
    for usage in (first, second):
        response = client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=w["h"], json={})
        assert response.status_code == 200, response.text
    assert amounts(api_stock(client, w, part)) == (0, 0, 0)
    response = client.post(f"{BASE}/usages/{first['id']}/return", headers=w["h"], json={
        "client_id": str(uuid4()), "quantity": "0.1", "note": "Unused cable",
    })
    assert response.status_code == 200, response.text
    third = api_usage(client, w, part, quantity="0.1")
    assert client.post(f"{BASE}/usages/{third['id']}/confirm", headers=w["h"], json={}).status_code == 200
    assert amounts(api_stock(client, w, part)) == (0, 0, 0)
    api_receive(client, w, part, "0.3")
    whole = api_usage(client, w, part, quantity="0.3")
    assert client.post(f"{BASE}/usages/{whole['id']}/confirm", headers=w["h"], json={}).status_code == 200
    for quantity in ("0.1", "0.2"):
        response = client.post(f"{BASE}/usages/{whole['id']}/return", headers=w["h"], json={
            "client_id": str(uuid4()), "quantity": quantity, "note": "Partial cable return",
        })
        assert response.status_code == 200, response.text
    assert amounts(api_stock(client, w, part)) == (Decimal("0.3"), 0, Decimal("0.3"))


def test_concurrent_confirm_and_cancel_leave_one_consistent_result(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 1)
    usage = api_usage(client, w, part)
    def act(action):
        return client.post(f"{BASE}/usages/{usage['id']}/{action}", headers=w["h"], json={})
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(act, ("confirm", "cancel")))
    assert all(r.status_code in (200, 409) for r in responses), [r.text for r in responses]
    assert any(r.status_code == 200 for r in responses)
    after = api_stock(client, w, part)
    assert amounts(after) in ((0, 0, 0), (1, 0, 1))
    items = client.get(BASE + "/usages", headers=w["h"]).json()["items"]
    current = next(item for item in items if item["id"] == usage["id"])
    assert current["status"] in ("confirmed", "cancelled")
    assert (current["status"] == "confirmed") == (amounts(after)[0] == 0)


def test_project_device_changes_leave_started_and_material_history_unchanged(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 2)
    project_response = client.post("/api/projects", headers=w["h"], json={
        "name": "Ball mill stages", "lang": "en", "team_id": w["team"], "equipment_id": w["equipment"]["id"],
        "subs": [{"content": str(i), "team_id": w["team"]} for i in range(3)],
    })
    assert project_response.status_code == 201, project_response.text
    project = project_response.json()
    first, second, third = project["subs"]
    response = client.post(f"/api/tasks/{first['id']}/status", headers=w["h"], json={"status": "in_progress"})
    assert response.status_code == 200, response.text
    api_usage(client, w, part, second)
    other = client.post("/api/equipment", headers=w["h"], json={
        "code": "ALT-" + uuid4().hex[:10], "name": {"en": "Other mill"}, "lang": "en",
    }).json()
    changed = client.patch(f"/api/projects/{project['id']}", headers=w["h"], json={"equipment_id": other["id"]})
    assert changed.status_code == 200, changed.text
    rows = {item["id"]: item for item in changed.json()["subs"]}
    assert rows[first["id"]]["equipment"]["id"] == w["equipment"]["id"]
    assert rows[second["id"]]["equipment"]["id"] == w["equipment"]["id"]
    assert rows[third["id"]]["equipment"]["id"] == other["id"]


def test_handover_keeps_one_usage_history_and_does_not_deduct_again(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 3)
    task = api_task(client, w)
    usage = api_usage(client, w, part, task)
    assert client.post(f"{BASE}/usages/{usage['id']}/confirm", headers=w["h"], json={}).status_code == 200
    response = client.post("/api/teams", headers=w["h"], json={
        "name_en": "Receiving team " + uuid4().hex[:8], "kind": "cycle", "is_main": False,
        "pattern": ["day"], "cycle_start": "2026-01-01",
    })
    assert response.status_code == 201, response.text
    target = response.json()["id"]
    moved = client.post("/api/handover", headers=w["h"], json={"task_ids": [task["id"]], "to_team_id": target})
    assert moved.status_code == 200, moved.text
    following = moved.json()[0]
    entries = client.get(BASE + "/usages", headers=w["h"], params={"task_id": following["id"]})
    assert entries.status_code == 200, entries.text
    assert [entry["id"] for entry in entries.json()["items"]] == [usage["id"]]
    assert api_usage(client, w, part, following)["id"] == usage["id"]
    assert amounts(api_stock(client, w, part)) == (2, 0, 2)


def test_equipment_with_spare_mapping_cannot_be_deleted_until_unused_mapping_is_removed(client, spare_workshop):
    w = spare_workshop
    part = api_part(client, w)
    response = client.delete(f"/api/equipment/{w['equipment']['id']}", headers=w["h"])
    assert response.status_code == 409, response.text
    assert client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"equipment_ids": []}).status_code == 200
    response = client.delete(f"/api/equipment/{w['equipment']['id']}", headers=w["h"])
    assert response.status_code == 204, response.text


def test_spare_photo_preserves_the_module_shape(client, spare_workshop):
    import io
    from PIL import Image

    w = spare_workshop
    part = api_part(client, w)
    image = io.BytesIO()
    Image.new("RGB", (800, 200), "navy").save(image, format="PNG")
    response = client.post(f"{BASE}/{part['id']}/photo", headers=w["h"], files={
        "file": ("module.png", image.getvalue(), "image/png"),
    })
    assert response.status_code == 200, response.text
    photo_url = response.json()["photo_url"]
    downloaded = client.get(photo_url)
    assert downloaded.status_code == 200, downloaded.text
    with Image.open(io.BytesIO(downloaded.content)) as photo:
        assert photo.width == 4 * photo.height


def test_explicit_team_request_permission_works_without_task_edit_or_status(client, spare_workshop, admin_h):
    w = spare_workshop
    suffix = uuid4().hex[:10]
    role_response = client.post("/api/roles", headers=w["h"], json={
        "name_en": "Material requester " + suffix, "login_mode": "password",
        "permissions": {"task.view": "team", "task.edit": "none", "task.status": "none",
                        "spare.view": "dept", "spare.request": "team"},
    })
    assert role_response.status_code == 201, role_response.text
    worker_response = client.post("/api/workers", headers=w["h"], json={
        "name": "Requester " + suffix, "team_id": w["team"], "role_id": role_response.json()["id"],
    })
    worker_id = worker_response.json()["id"]
    assigned = client.patch(f"/api/workers/{worker_id}", headers=w["h"], json={"role_id": role_response.json()["id"]})
    assert assigned.status_code == 200, assigned.text
    username = "material-" + suffix
    account = client.put(f"/api/workers/{worker_id}/account", headers=w["h"], json={
        "username": username, "password": "Materials2026",
    })
    assert account.status_code == 200, account.text
    with SessionLocal() as db:
        db.get(User, account.json()["user_id"]).must_change_password = False
        db.commit()
    login = client.post("/api/auth/login", data={"username": username, "password": "Materials2026"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    part = api_part(client, w)
    api_receive(client, w, part, 1)
    task = api_task(client, w)
    response = client.get(f"/api/tasks/{task['id']}", headers=headers)
    assert response.status_code == 200 and not response.json()["can_edit"] and not response.json()["perms"]["status"]
    usage = client.post(BASE + "/usages", headers=headers, json={
        "client_id": str(uuid4()), "spare_id": part["id"], "task_id": task["id"], "quantity": 1,
    })
    assert usage.status_code == 201, usage.text
    assert amounts(api_stock(client, w, part)) == (1, 1, 0)


def test_cross_workshop_handover_exposes_only_read_only_material_history(client, spare_workshop, admin_h):
    w = spare_workshop
    part = api_part(client, w)
    api_receive(client, w, part, 5, location="Original workshop private bin")
    original = api_task(client, w)
    issued = api_usage(client, w, part, original)
    assert client.post(f"{BASE}/usages/{issued['id']}/confirm", headers=w["h"], json={}).status_code == 200
    pending = api_usage(client, w, part, original, additional=True, note="Additional module awaiting confirmation")
    expected_ids = {issued["id"], pending["id"]}

    suffix = uuid4().hex[:8]
    department = client.post("/api/departments", headers=admin_h, json={
        "name_zh": "接收车间 " + suffix, "name_sr": "Prijem " + suffix, "name_en": "Receiving " + suffix,
    })
    assert department.status_code == 201, department.text
    receiving_h = {**admin_h, "X-Department": str(department.json()["id"])}
    team_response = client.post("/api/teams", headers=receiving_h, json={
        "name_en": "Receiving " + suffix, "kind": "cycle", "is_main": True,
        "pattern": ["day"], "cycle_start": "2026-01-01",
    })
    assert team_response.status_code == 201, team_response.text
    team = team_response.json()["id"]
    moved = client.post("/api/handover", headers=w["h"], json={"task_ids": [original["id"]], "to_team_id": team})
    assert moved.status_code == 200, moved.text
    received = moved.json()[0]

    worker = client.post("/api/workers", headers=receiving_h, json={"name": "Receiving member " + suffix, "team_id": team})
    assert worker.status_code == 201, worker.text
    account = client.put(f"/api/workers/{worker.json()['id']}/account", headers=receiving_h, json={"password": "Receiving2026"})
    assert account.status_code == 200, account.text
    user_id = account.json()["user_id"]
    with SessionLocal() as db:
        db.get(User, user_id).must_change_password = False
        db.commit()
    login = client.post("/api/auth/pin", json={"user_id": user_id, "pin": "Receiving2026"})
    assert login.status_code == 200, login.text
    member_h = {"Authorization": "Bearer " + login.json()["access_token"]}

    for headers in (receiving_h, member_h):
        history = client.get(BASE + "/usages", headers=headers, params={"task_id": received["id"]})
        assert history.status_code == 200, history.text
        records = history.json()["items"]
        assert {row["id"] for row in records} == expected_ids
        for row in records:
            assert row["spare"]["code"] == part["code"] and row["spare"]["model"] == part["model"]
            assert Decimal(str(row["quantity"])) == 1
            assert not {"quantity", "reserved_qty", "available_qty", "balances", "photo_url", "equipment", "minimum_qty"} & row["spare"].keys()
            assert "location" not in row and "balance_id" not in row
            assert not row["can_confirm"] and not row["can_cancel"] and not row["can_return"]
        warehouse = client.get(BASE + "/usages", headers=headers)
        assert warehouse.status_code == 200, warehouse.text
        assert not expected_ids & {row["id"] for row in warehouse.json()["items"]}
        assert client.get(f"{BASE}/{part['id']}", headers=headers).status_code == 404
        for usage_id in expected_ids:
            response = client.post(f"{BASE}/usages/{usage_id}/confirm", headers=headers, json={})
            assert response.status_code in (403, 404), response.text
    assert amounts(api_stock(client, w, part)) == (4, 1, 3)


def test_device_unit_is_whole_numbers_and_can_change_only_before_first_receipt(client, spare_workshop):
    """用户 2026-12-10：单位加「台」；没入过库的备件可以改单位，入库后不能改。"""
    w = spare_workshop
    part = api_part(client, w)
    response = client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"unit": "device"})
    assert response.status_code == 200 and response.json()["unit"] == "device"
    bad = client.post(f"{BASE}/{part['id']}/receive", headers=w["h"],
                      json={"client_id": str(uuid4()), "location": "主仓库 / A / 12", "quantity": "1.5"})
    assert bad.status_code == 400
    api_receive(client, w, part, 2, location="主仓库 / A / 12")
    assert client.patch(f"{BASE}/{part['id']}", headers=w["h"], json={"unit": "set"}).status_code == 409


def test_locations_lists_this_workshops_distinct_locations(client, spare_workshop, admin_h):
    w = spare_workshop
    a, b = api_part(client, w), api_part(client, w)
    api_receive(client, w, a, 1, location="主仓库 / A / 12")
    api_receive(client, w, b, 1, location="主仓库 / A / 12")
    api_receive(client, w, b, 1, location="二号库")
    response = client.get(f"{BASE}/locations", headers=w["h"])
    assert response.status_code == 200 and response.json() == sorted(["二号库", "主仓库 / A / 12"])
    other = client.get(f"{BASE}/locations", headers=admin_h)
    assert "二号库" not in other.json()

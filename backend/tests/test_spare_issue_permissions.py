"""异常说明、重查、撤销、防覆盖按车间和权限拆开：只有管库存的权限不算，别的车间的人看不到也改不了。"""
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import alerts
from app.db import SessionLocal
from app.models import Role
from .test_change_undo import edit, edit_item, refused, undo
from .test_spare_issue_explain import add_item, explain, row_of
from .test_spare_issues import BASE, check, user_headers
from .test_spares import api_part, api_stock, spare_workshop  # noqa: F401


@pytest.fixture(autouse=True)
def quiet_health(monkeypatch):
    monkeypatch.setattr(alerts, "current", lambda _now: [])


def workshop(client, admin_h):
    """另一个车间，名字和设备都是虚构的。"""
    tag = uuid4().hex[:9]
    dept = client.post("/api/departments", headers=admin_h, json={"name_zh": "虚构车间 " + tag}).json()["id"]
    h = {**admin_h, "X-Department": str(dept)}
    team = client.post("/api/teams", headers=h, json={"name_en": "Team " + tag, "kind": "cycle", "is_main": True,
                                                      "pattern": ["day"], "cycle_start": "2026-01-01"}).json()["id"]
    machine = client.post("/api/equipment", headers=h, json={"code": "FK-" + tag, "name": {"zh": "虚构设备"}, "lang": "zh"})
    assert machine.status_code == 201, machine.text
    return {"id": dept, "h": h, "team": team, "equipment": machine.json()}


def role_headers(client, w, admin_h, **perms):
    """本车间的一个账号，只有给出的权限。"""
    h = user_headers(client, w, admin_h)
    with SessionLocal() as db:
        role = db.scalar(select(Role).order_by(Role.id.desc()).limit(1))  # user_headers 刚建的那个角色
        role.permissions = {**role.permissions, **perms}
        db.commit()
    return h


def test_stock_permission_alone_cannot_edit_recheck_or_undo(client, spare_workshop, admin_h):  # noqa: F811
    w = spare_workshop
    part = api_part(client, w, model="QX-1", equipment_ids=[])
    check(client, w)
    row = row_of(client, w, "no_part", object_id=part["id"])
    change, _ = edit(client, w, part, model="QX-2")
    keeper = role_headers(client, w, admin_h, **{"spare.receive": "dept", "spare.issue": "dept", "spare.adjust": "dept"})
    assert explain(client, w, row, keeper)["can_manage"] is False
    refused(client.post(f"{BASE}/issues/{row['id']}/recheck", headers=keeper), 403)
    refused(client.patch(f"{BASE}/{part['id']}", headers=keeper, json={"model": "QX-3", "expected": {"model": "QX-2"}}), 403)
    for method in ("get", "post"):
        refused(undo(client, keeper, "spare", part["id"], change, method), 403)
    assert api_stock(client, w, part)["model"] == "QX-2"


def test_spare_and_equipment_permissions_are_separate(client, spare_workshop, admin_h):  # noqa: F811
    """管备件的人不能改设备部件，管设备的人不能改备件；页面按 can_manage 决定给不给按钮。"""
    w = spare_workshop
    part = api_part(client, w, model="KM-1000", manufacturer="Acme", equipment_ids=[])
    item = add_item(client, w, "部件", model="KM-1001", manufacturer="Acme")
    check(client, w)
    row = row_of(client, w, "no_part", object_id=part["id"])
    spares = role_headers(client, w, admin_h, **{"spare.manage": "dept"})
    machines = role_headers(client, w, admin_h, **{"equipment.manage": "dept"})
    seen = explain(client, w, row, spares)
    assert seen["can_manage"] is True and seen["candidates"][0]["part"]["can_manage"] is False
    seen = explain(client, w, row, machines)
    assert seen["can_manage"] is False and seen["candidates"][0]["part"]["can_manage"] is True

    refused(client.patch(f"/api/equipment/{w['equipment']['id']}/parts/{item['id']}", headers=spares, json={"model": "X"}), 403)
    refused(client.patch(f"{BASE}/{part['id']}", headers=machines, json={"model": "X"}), 403)
    change, _ = edit_item(client, w, item, headers=machines, model="KM-1002")
    refused(undo(client, spares, "part", item["id"], change), 403)
    assert undo(client, machines, "part", item["id"], change).status_code == 200
    change, _ = edit(client, w, part, headers=spares, model="KM-1003")
    refused(undo(client, machines, "spare", part["id"], change), 403)
    assert undo(client, spares, "spare", part["id"], change).status_code == 200


def test_manager_of_another_workshop_sees_and_changes_nothing(client, spare_workshop, admin_h):  # noqa: F811
    w, other = spare_workshop, workshop(client, admin_h)
    tag = "ZX" + uuid4().hex[:8]
    part = api_part(client, w, model=tag, equipment_ids=[])
    item = add_item(client, w, "部件", model=tag + "-1")
    # 对方车间里有一样型号的部件：不算对上，也不列进相近型号
    add_item(client, other, "对方部件", model=tag)
    check(client, w)
    row = row_of(client, w, "no_part", object_id=part["id"])
    assert [c["part"]["id"] for c in explain(client, w, row)["candidates"]] == [item["id"]]
    change, _ = edit(client, w, part, manufacturer="Acme")
    item_change, _ = edit_item(client, w, item, manufacturer="Acme")
    stranger = role_headers(client, other, admin_h, **{"spare.manage": "dept", "equipment.manage": "dept"})
    # 自己车间的身份，以及硬写成对方车间的编号，都不行
    for h in (stranger, {**stranger, "X-Department": str(w["id"])}):
        refused(client.get(f"{BASE}/issues/{row['id']}/explain", headers=h), 404)
        refused(client.post(f"{BASE}/issues/{row['id']}/recheck", headers=h), 404)
        refused(client.get(f"{BASE}/{part['id']}/equipment-links", headers=h), 404)
        refused(client.patch(f"{BASE}/{part['id']}", headers=h, json={"model": "X", "expected": {"model": tag}}), 404)
        refused(undo(client, h, "spare", part["id"], change), 404)
        assert undo(client, h, "part", item["id"], item_change).status_code in (403, 404)
        found = client.get(f"{BASE}/issues", headers=h, params={"q": tag, "status": "all"}).json()
        assert found["total"] == 0 and found["items"] == []
        assert client.get(f"{BASE}/issues/kinds", headers=h, params={"q": tag}).json() == []
        batch = client.post(f"{BASE}/issues/batch", headers=h, json={"ids": [row["id"]], "action": "resolve"})
        assert batch.status_code == 200 and batch.json()["changed"] == 0, batch.text
    assert row_of(client, w, "no_part", object_id=part["id"])["status"] == "open"
    now = api_stock(client, w, part)
    assert (now["model"], now["manufacturer"]) == (tag, "Acme")

"""分级管理：厂部管理员、车间管理员（管组织结构）、班组管理员（管本班组角色，不超过自己的权限）。"""
from uuid import uuid4

from app import permissions
from app.db import SessionLocal
from app.models import User
from .conftest import login


def account(client, admin_h, role_code="dept_admin", team=None):
    team = team or client.get("/api/teams", headers=admin_h).json()[0]["id"]
    role = next(r for r in client.get("/api/roles", headers=admin_h).json() if r["code"] == role_code)
    w = client.post("/api/workers", headers=admin_h, json={"name": uuid4().hex[:8], "team_id": team}).json()
    assert client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": role["id"]}).status_code == 200
    name = uuid4().hex[:12]
    r = client.put(f"/api/workers/{w['id']}/account", headers=admin_h, json={"username": name, "password": "pass1234"})
    assert r.status_code == 200, r.text
    with SessionLocal.begin() as db:
        db.get(User, r.json()["user_id"]).must_change_password = False
    return r.json()["user_id"], login(client, name, "pass1234"), w


def body(name, **extra):
    return {"name_zh": name, "name_sr": name, "name_en": name, **extra}


def test_plant_and_workshop_admins(client, admin_h, rollback_case):
    uid, h, _ = account(client, admin_h)
    plants = {p["code"]: p for p in client.get("/api/departments").json()["plants"]}
    mine = client.post("/api/workshops", headers=admin_h, json=body("A", plant="mining")).json()
    other = client.post("/api/workshops", headers=admin_h, json=body("B", plant="market")).json()
    assert client.post("/api/workshops", headers=h, json=body("C", plant="mining")).status_code == 403
    assert client.get("/api/area-admins", headers=h, params={"plant_id": plants["mining"]["id"]}).status_code == 403
    assert client.post("/api/area-admins", headers=h,
                       json={"user_id": uid, "plant_id": plants["mining"]["id"]}).status_code == 403

    # 车间管理员：只管本车间的班组，不能动车间本身
    r = client.post("/api/area-admins", headers=admin_h, json={"user_id": uid, "workshop_id": mine["id"]})
    assert r.status_code == 201, r.text
    assert client.post("/api/area-admins", headers=admin_h,
                       json={"user_id": uid, "workshop_id": mine["id"]}).status_code == 409
    me = client.get("/api/auth/me", headers=h).json()
    assert me["manage_workshops"] == [mine["id"]] and me["manage_plants"] == []
    group = client.post("/api/departments", headers=h, json=body("G", workshop_id=mine["id"]))
    assert group.status_code == 201, group.text
    gid = group.json()["id"]
    for shop in (other["id"], None):
        assert client.post("/api/departments", headers=h, json=body("X", workshop_id=shop)).status_code == 403
        assert client.put(f"/api/departments/{gid}", headers=h, json=body("G", workshop_id=shop)).status_code == 403
    assert client.put(f"/api/departments/{gid}", headers=h, json=body("G2")).status_code == 200
    assert client.put(f"/api/workshops/{mine['id']}", headers=h, json=body("Z", plant="mining")).status_code == 403
    assert client.delete(f"/api/departments/{gid}", headers=h).status_code == 204

    # 厂部管理员：本厂部的车间和班组
    area = client.post("/api/area-admins", headers=admin_h,
                       json={"user_id": uid, "plant_id": plants["mining"]["id"]}).json()["id"]
    new = client.post("/api/workshops", headers=h, json=body("D", plant="mining"))
    assert new.status_code == 201, new.text
    assert client.put("/api/workshops/order", headers=h, json={"ids": [new.json()["id"], mine["id"]]}).status_code == 204
    assert client.put(f"/api/workshops/{mine['id']}", headers=h, json=body("A", plant="market")).status_code == 403
    for call in (client.put(f"/api/workshops/{other['id']}", headers=h, json=body("B", plant="mining")),
                 client.delete(f"/api/workshops/{other['id']}", headers=h),
                 client.post("/api/plants", headers=h, json=body("P"))):
        assert call.status_code == 403
    assert client.delete(f"/api/workshops/{new.json()['id']}", headers=h).status_code == 204
    assert client.delete(f"/api/area-admins/{area}", headers=admin_h).status_code == 204
    assert client.post("/api/workshops", headers=h, json=body("E", plant="mining")).status_code == 403


def test_pin_account_cannot_be_area_admin(client, admin_h, rollback_case):
    uid, _, w = account(client, admin_h)
    shop = client.post("/api/workshops", headers=admin_h, json=body("A", plant="mining")).json()
    member = next(r for r in client.get("/api/roles", headers=admin_h).json() if r["code"] == "member")
    client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": member["id"]})
    r = client.post("/api/area-admins", headers=admin_h, json={"user_id": uid, "workshop_id": shop["id"]})
    assert r.status_code == 400


def test_group_admin_manages_own_roles_within_own(client, admin_h, rollback_case):
    _, h, w = account(client, admin_h)
    dept = client.get("/api/auth/me", headers=h).json()["department_id"]
    new = {"name_zh": "组内角色", "login_mode": "password", "permissions": {"task.create": "dept"}}
    r = client.post("/api/roles", headers=h, json=new)
    assert r.status_code == 201, r.text
    role = r.json()
    assert role["department_id"] == dept
    url = f"/api/roles/{role['id']}"

    def patch(**changes):
        return client.patch(url, headers=h, json={"revision": role["revision"], **changes})

    for perm in ({"overview.view": "all"}, {"ai.import": "dept"}, {"task.view": "all"}):
        assert client.post("/api/roles", headers=h, json=new | {"permissions": perm}).status_code == 403
        assert patch(permissions=perm).status_code == 403
    assert client.post("/api/roles", headers=h, json=new | {"login_mode": "pin",
                       "permissions": {"role.manage": "dept"}}).status_code == 403
    assert patch(department_id=None).status_code == 403
    assert patch(permissions={"task.edit": "team"}).status_code == 200
    # 内置角色、自己正在用的角色不能改
    roles = {x["code"]: x for x in client.get("/api/roles", headers=h).json()}
    leader = roles["leader"]
    assert client.patch(f"/api/roles/{leader['id']}", headers=h,
                        json={"revision": leader["revision"], "show_on_top": False}).status_code == 403
    assert client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": role["id"]}).status_code == 200
    assert "role.manage" in permissions.PERMS
    assert client.delete(url, headers=h).status_code == 403


def test_group_admin_cannot_assign_more_than_own(client, admin_h, rollback_case):
    _, h, _ = account(client, admin_h)
    me = client.get("/api/auth/me", headers=h).json()
    big = client.post("/api/roles", headers=admin_h, json={"name_zh": "大", "department_id": me["department_id"],
                      "permissions": {"ai.import": "dept"}}).json()
    w = client.post("/api/workers", headers=h, json={"name": "Novi"}).json()
    r = client.patch(f"/api/workers/{w['id']}", headers=h, json={"role_id": big["id"]})
    assert r.status_code == 403


def test_grant_limits_include_views(client, admin_h, rollback_case):
    """只读的全厂权限（看 WinCC）同样受「不超过自己」限制；点头像角色不能管角色。"""
    _, unit, unit_w = account(client, admin_h)
    dept = client.get("/api/auth/me", headers=unit).json()["department_id"]

    def role(**fields):
        r = client.post("/api/roles", headers=admin_h, json={"name_zh": uuid4().hex[:6], "department_id": dept, **fields})
        assert r.status_code == 201, r.text
        return r.json()

    big = role(permissions={"wincc.view": "all"})
    w = client.post("/api/workers", headers=unit, json={"name": uuid4().hex[:6]}).json()
    assert client.patch(f"/api/workers/{w['id']}", headers=unit, json={"role_id": big["id"]}).status_code == 403
    assert client.post("/api/roles", headers=unit, json={"name_zh": "x", "permissions": {"wincc.view": "all"}}).status_code == 403
    pin = role(login_mode="pin", permissions={"role.manage": "dept"})
    client.patch(f"/api/workers/{unit_w['id']}", headers=admin_h, json={"role_id": pin["id"]})
    assert client.post("/api/roles", headers=unit, json={"name_zh": "y"}).status_code == 403


def test_group_admin_cannot_pass_on_plant_wide_rights(client, admin_h, rollback_case):
    _, h, me = account(client, admin_h)
    dept = client.get("/api/auth/me", headers=h).json()["department_id"]
    perms = {"role.manage": "dept", "worker.assign_role": "all"}
    r = client.post("/api/roles", headers=admin_h, json={"name_zh": "厂级分角色", "department_id": dept,
                    "login_mode": "password", "permissions": perms})
    client.patch(f"/api/workers/{me['id']}", headers=admin_h, json={"role_id": r.json()["id"]})
    again = client.post("/api/roles", headers=h, json={"name_zh": "x", "permissions": {"worker.assign_role": "all"}})
    assert again.status_code == 403, again.text

"""四级名册：公司 / 厂部 / 车间直属人员，厂部、车间管理员管自己范围内的人和账号。"""
from uuid import uuid4

from .conftest import login
from .test_area_admins import account, body


def role_id(client, admin_h, code):
    return next(r for r in client.get("/api/roles", headers=admin_h).json() if r["code"] == code)["id"]


def setup(client, admin_h, level="plant"):
    """采矿厂下一个车间一个班组；返回一个厂部 / 车间管理员（本人是选矿厂某班组的班组管理员）。"""
    uid, h, w = account(client, admin_h)
    plant = next(p for p in client.get("/api/departments").json()["plants"] if p["code"] == "mining")
    shop = client.post("/api/workshops", headers=admin_h, json=body("A", plant="mining")).json()
    group = client.post("/api/departments", headers=admin_h, json=body("G", workshop_id=shop["id"])).json()
    where = {"plant_id": plant["id"]} if level == "plant" else {"workshop_id": shop["id"]}
    assert client.post("/api/area-admins", headers=admin_h, json={"user_id": uid, **where}).status_code == 201
    return h, plant, shop, group, w


def person(client, h, **place):
    return client.post("/api/workers", headers=h, json={"name": uuid4().hex[:8], **place})


def test_plant_admin_manages_roster_and_accounts_in_own_plant(client, admin_h, rollback_case):
    h, plant, shop, group, _ = setup(client, admin_h)
    leader = role_id(client, admin_h, "dept_admin")
    boss = person(client, h, direct=True, plant_id=plant["id"])
    assert boss.status_code == 201, boss.text
    in_shop = person(client, h, direct=True, workshop_id=shop["id"]).json()
    in_group = person(client, h, department_id=group["id"]).json()
    assert (boss.json()["department_id"], in_shop["workshop_id"]) == (None, shop["id"])
    assert client.patch(f"/api/workers/{in_group['id']}", headers=h, json={"role_id": leader}).status_code == 200

    # 直属人员没有班组可点：个人账号登录
    name = uuid4().hex[:12]
    wid = boss.json()["id"]
    r = client.put(f"/api/workers/{wid}/account", headers=h, json={"username": name, "password": "pass1234"})
    assert r.status_code == 200, r.text
    assert r.json()["login_mode"] == "password"
    bh = login(client, name, "pass1234")
    assert client.get("/api/auth/me", headers=bh).json()["department_id"] is None
    assert client.get("/api/area-roster", headers=bh, params={"plant": "mining"}).status_code == 403

    data = client.get("/api/area-roster", headers=h, params={"plant": "mining"}).json()
    assert {w["id"] for w in data["workers"]} == {wid, in_shop["id"], in_group["id"]}
    assert [u["key"] for u in data["units"]] == [f"p{plant['id']}", f"w{shop['id']}", f"d{group['id']}"]

    # 调动只能在范围内
    moved = client.patch(f"/api/workers/{in_group['id']}", headers=h, json={"direct": True, "workshop_id": shop["id"]})
    assert moved.status_code == 200 and moved.json()["department_id"] is None, moved.text
    back = client.patch(f"/api/workers/{in_group['id']}", headers=h, json={"department_id": group["id"]})
    assert back.status_code == 200 and back.json()["workshop_id"] is None, back.text
    assert client.patch(f"/api/workers/{wid}", headers=h, json={"direct": True}).status_code == 403
    assert client.delete(f"/api/workers/{in_shop['id']}", headers=h).status_code == 204


def test_area_admin_cannot_reach_outside(client, admin_h, rollback_case):
    h, plant, shop, group, _ = setup(client, admin_h, "workshop")
    outside = person(client, admin_h, direct=True, plant_id=plant["id"]).json()
    company = person(client, admin_h, direct=True).json()
    assert person(client, h, direct=True, plant_id=plant["id"]).status_code == 403
    assert person(client, h, direct=True).status_code == 403
    for w in (outside, company):
        assert client.patch(f"/api/workers/{w['id']}", headers=h, json={"name": "x"}).status_code == 403
        assert client.put(f"/api/workers/{w['id']}/account", headers=h,
                          json={"username": uuid4().hex[:9], "password": "pass1234"}).status_code == 403
    mine = person(client, h, direct=True, workshop_id=shop["id"]).json()
    assert client.patch(f"/api/workers/{mine['id']}", headers=h,
                        json={"direct": True, "plant_id": plant["id"]}).status_code == 403
    for params in ({}, {"plant": "mining"}):
        assert client.get("/api/area-roster", headers=h, params=params).status_code == 403
    assert client.get("/api/area-roster", headers=h, params={"workshop": shop["id"]}).status_code == 200


def test_area_admin_grant_limit_and_protected_accounts(client, admin_h, rollback_case):
    h, plant, shop, group, me = setup(client, admin_h)
    big = client.post("/api/roles", headers=admin_h, json={"name_zh": "厂长", "name_sr": "d", "name_en": "d",
                      "login_mode": "password", "permissions": {"task.view": "all"}, "department_id": None}).json()
    mine = person(client, h, department_id=group["id"]).json()
    assert client.patch(f"/api/workers/{mine['id']}", headers=h, json={"role_id": big["id"]}).status_code == 403
    assert person(client, h, direct=True, plant_id=plant["id"], role_id=big["id"]).status_code == 403
    assert client.patch(f"/api/workers/{mine['id']}", headers=admin_h, json={"role_id": big["id"]}).status_code == 200
    assert client.patch(f"/api/workers/{mine['id']}", headers=h, json={"name": "x"}).status_code == 403
    assert client.put(f"/api/workers/{mine['id']}/account", headers=h, json={"password": "pass9999"}).status_code == 403

    # 班组管理员不能动厂部管理员的账号（即使他在本班组）
    _, other_h, _ = account(client, admin_h, team=me["team_id"])
    for call in (client.put(f"/api/workers/{me['id']}/account", headers=other_h, json={"password": "pass9999"}),
                 client.patch(f"/api/workers/{me['id']}", headers=other_h, json={"name": "x"}),
                 client.delete(f"/api/workers/{me['id']}", headers=other_h)):
        assert call.status_code == 403, call.text


def test_place_with_direct_staff_cannot_be_deleted(client, admin_h, rollback_case):
    shop = client.post("/api/workshops", headers=admin_h, json=body("S", plant="market")).json()
    w = person(client, admin_h, direct=True, workshop_id=shop["id"]).json()
    assert client.delete(f"/api/workshops/{shop['id']}", headers=admin_h).status_code == 409
    assert client.delete(f"/api/workers/{w['id']}", headers=admin_h).status_code == 204
    assert client.delete(f"/api/workshops/{shop['id']}", headers=admin_h).status_code == 204


def test_area_admin_cannot_change_own_role_even_as_group_admin(client, admin_h, rollback_case):
    h, _, _, _, me = setup(client, admin_h)
    leader = role_id(client, admin_h, "leader")
    assert client.patch(f"/api/workers/{me['id']}", headers=h, json={"role_id": leader}).status_code == 403


def test_import_cannot_change_a_manager(client, admin_h, rollback_case):
    from io import BytesIO

    from openpyxl import Workbook

    _, _, _, _, me = setup(client, admin_h)
    _, other_h, _ = account(client, admin_h, team=me["team_id"])
    wb = Workbook()
    wb.active.append(["姓名", "在职"])
    wb.active.append(["导入的新人", "是"])
    wb.active.append([me["name"], "否"])
    data = BytesIO()
    wb.save(data)
    r = client.post("/api/workers/import", headers=other_h, files={"file": ("a.xlsx", data.getvalue())})
    assert r.status_code == 200 and r.json()["errors"], r.text
    names = {w["name"]: w["is_active"] for w in client.get("/api/workers", headers=admin_h).json()}
    assert names[me["name"]] and "导入的新人" not in names


def test_area_admin_is_group_admin_inside_own_area_only(client, admin_h, rollback_case):
    """进下属班组相当于班组管理员：任务、排班、出勤；范围外、别人的权限不变。"""
    h, _, shop, group, me = setup(client, admin_h, "workshop")
    outside = client.post("/api/departments", headers=admin_h, json=body("别的班组")).json()
    team = client.post("/api/teams", headers={**admin_h, "X-Department": str(group["id"])},
                       json={"name_zh": "下属1班", "name_sr": "s1", "name_en": "s1", "kind": "manual"})
    assert team.status_code == 201, team.text

    here = {**h, "X-Department": str(group["id"])}
    info = client.get("/api/auth/me", headers=here).json()
    assert info["department_id"] == group["id"] and info["area_departments"] == [group["id"]]
    assert info["home_department"] != group["id"] and info["group_team_ids"] == []
    for perm in ("task.create", "task.edit", "attendance.edit", "schedule.team_shift", "worker.schedule"):
        assert info["perms"][perm] == "dept", perm
    assert info["perms"]["overview.view"] == "none"
    assert team.json()["id"] in [t["id"] for t in client.get("/api/teams", headers=here).json()]

    # 任务、排班、出勤：真的能做
    tid = team.json()["id"]
    member = client.post("/api/workers", headers=here, json={"name": "下属员工", "team_id": tid})
    assert member.status_code == 201, member.text
    made = client.post("/api/tasks", headers=here, json={"client_id": str(uuid4()), "team_id": tid, "team_chosen": True, "content": "下属任务", "lang": "zh"})
    assert made.status_code == 201, made.text
    day = client.get(f"/api/workers/{member.json()['id']}/day", headers=here, params={"day": "2026-11-21"})
    assert day.status_code == 200, day.text
    assert made.json()["team_id"] == tid
    # 不带下属班组的请求头时够不到下属班组：任务只会记到自己班组
    r = client.post("/api/tasks", headers=h, json={"client_id": str(uuid4()), "team_id": tid, "team_chosen": True,
                                                   "content": "x", "lang": "zh"})
    assert r.status_code != 201 or r.json()["team_id"] != tid, r.text
    assert client.patch(f"/api/tasks/{made.json()['id']}", headers=h, json={"status": "done"}).status_code in (403, 404)
    there = {**h, "X-Department": str(outside["id"])}
    assert client.get("/api/auth/me", headers=there).json()["department_id"] == info["home_department"]
    # 不带请求头 = 自己的班组，权限照旧
    assert client.get("/api/auth/me", headers=h).json()["department_id"] == info["home_department"]


def test_plain_member_area_admin_gets_nothing_at_home(client, admin_h, rollback_case):
    uid, h, w = account(client, admin_h, "leader")
    shop = client.post("/api/workshops", headers=admin_h, json=body("A", plant="mining")).json()
    group = client.post("/api/departments", headers=admin_h, json=body("G", workshop_id=shop["id"])).json()
    client.post("/api/area-admins", headers=admin_h, json={"user_id": uid, "workshop_id": shop["id"]})
    home = client.get("/api/auth/me", headers=h).json()
    away = client.get("/api/auth/me", headers={**h, "X-Department": str(group["id"])}).json()
    assert home["perms"]["team.manage"] == "none" and away["perms"]["team.manage"] == "dept"
    assert home["perms"]["task.create"] == "team"

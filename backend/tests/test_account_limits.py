"""账号和名册的权限上限；A 厂的班组管理员碰不到 B 厂的数据（用户 2026-12-31）。"""
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from openpyxl import Workbook

from app import permissions
from app.db import SessionLocal
from app.models import Role, User, Worker
from .conftest import login

DAY = "2026-11-21"


def ok(r):
    assert r.status_code < 300, r.text
    return r.json() if r.content else None


def names(name, **extra):
    return {"name_zh": name, "name_sr": name, "name_en": name, **extra}


def role_id(client, h, code):
    return next(r["id"] for r in ok(client.get("/api/roles", headers=h)) if r["code"] == code)


def custom(client, h, mode="password", **perms):
    return ok(client.post("/api/roles", headers=h, json=names(uuid4().hex[:6], permissions=perms, login_mode=mode,
                                                            department_id=None)))["id"]


def person(client, h, role, team):
    """名册里加一个人、分角色、设密码。返回 (员工, 用户名, 登录头)；点头像登录的没有登录头。"""
    w = ok(client.post("/api/workers", headers=h, json={"name": uuid4().hex[:8], "employee_no": uuid4().hex[:8], "team_id": team}))
    ok(client.patch(f"/api/workers/{w['id']}", headers=h, json={"role_id": role}))
    name = uuid4().hex[:10]
    acc = ok(client.put(f"/api/workers/{w['id']}/account", headers=h, json={"username": name, "password": "pass1234"}))
    with SessionLocal.begin() as db:
        db.get(User, acc["user_id"]).must_change_password = False
    return w, name, login(client, name, "pass1234") if acc["login_mode"] == "password" else None


def site(client, admin_h, plant):
    shop = ok(client.post("/api/workshops", headers=admin_h, json=names("车间", plant=plant)))["id"]
    dept = ok(client.post("/api/departments", headers=admin_h, json=names("班组", workshop_id=shop)))["id"]
    h = admin_h | {"X-Department": str(dept)}
    team = ok(client.post("/api/teams", headers=h, json=names("1班", kind="cycle", pattern=["day"], cycle_start=DAY, is_main=True)))["id"]
    return SimpleNamespace(dept=dept, h=h, team=team)


@pytest.fixture
def a(client, admin_h, rollback_case):
    return site(client, admin_h, "mining")


def upload(client, h, *rows, **params):
    wb = Workbook()
    for r in rows:
        wb.active.append(r)
    data = BytesIO()
    wb.save(data)
    return ok(client.post("/api/workers/import", headers=h, params=params, files={"file": ("a.xlsx", data.getvalue())}))


HEAD = ["工号", "姓名", "在职"]


def test_import_leaver_disables_account(client, admin_h, a):
    w, name, h = person(client, admin_h, role_id(client, admin_h, "leader"), a.team)
    row = [w["employee_no"], w["name"]]
    assert upload(client, a.h, HEAD, [*row, "否"], dry_run=True)["updated"] == 1
    assert client.get("/api/auth/me", headers=h).status_code == 200  # 只是预览
    for updated in (1, 0):  # 再导一次没有变化
        r = upload(client, a.h, HEAD, [*row, "否"])
        assert (r["errors"], r["updated"]) == ([], updated)
        assert client.get("/api/auth/me", headers=h).status_code == 401
        assert client.post("/api/auth/login", data={"username": name, "password": "pass1234"}).status_code == 401
    upload(client, a.h, HEAD, [*row, "是"])  # 复职不自动恢复账号
    assert client.post("/api/auth/login", data={"username": name, "password": "pass1234"}).status_code == 401


def test_account_only_within_own_permissions(client, admin_h, a):
    boss, boss_name, boss_h = person(client, admin_h, role_id(client, admin_h, "dept_admin"), a.team)
    leader, _, leader_h = person(client, admin_h, role_id(client, admin_h, "leader"), a.team)
    member, _, _ = person(client, admin_h, role_id(client, admin_h, "member"), a.team)
    strong_pin, _, _ = person(client, admin_h, custom(client, admin_h, "pin", **{"spare.adjust": "dept"}), a.team)
    # 成员的权限现场可以改大：只管账号的人照样能管成员
    with SessionLocal.begin() as db:
        r = db.get(Role, role_id(client, admin_h, "member"))
        r.permissions = r.permissions | {"ai.ask": "dept"}

    def put(h, w):
        return client.put(f"/api/workers/{w['id']}/account", headers=h, json={"password": "new12345"}).status_code

    for scope in ("dept", "all"):
        clerk, _, clerk_h = person(client, admin_h, custom(client, admin_h, **{"worker.account": scope}), a.team)
        assert [put(clerk_h, w) for w in (boss, leader, strong_pin, member)] == [403, 403, 403, 200]
        assert client.get(f"/api/workers/{boss['id']}/account", headers=clerk_h).status_code == 403
        flags = {r["code"]: r["account_ok"] for r in ok(client.get("/api/roles", headers=clerk_h))}
        assert (flags["dept_admin"], flags["leader"], flags["member"]) == (False, False, True)
        assert put(clerk_h, clerk) == 200  # 自己的
    login(client, boss_name, "pass1234")  # 密码没被改
    assert [put(leader_h, w) for w in (member, strong_pin, boss)] == [200, 403, 403]
    assert [put(boss_h, w) for w in (member, leader, strong_pin)] == [200, 200, 200]
    assert [put(admin_h, w) for w in (boss, leader, strong_pin)] == [200, 200, 200]


def test_builtin_roles_still_manage_below():
    who = permissions.Who(User(role="staff"), permissions.DEPT_ADMIN_PERMS, None, set())
    assert permissions.within(who, permissions.LEADER_PERMS)
    assert permissions.within(permissions.Who(User(role="staff"), permissions.LEADER_PERMS, None, set()), permissions.MEMBER_PERMS)


def test_import_same_limits_as_page(client, admin_h, a):
    wide, _, _ = person(client, admin_h, custom(client, admin_h, **{"task.view": "all"}), a.team)
    other, _, _ = person(client, admin_h, role_id(client, admin_h, "leader"), a.team)
    _, _, h = person(client, admin_h, role_id(client, admin_h, "dept_admin"), a.team)
    assert client.patch(f"/api/workers/{wide['id']}", headers=h, json={"name": "改名"}).status_code == 403
    same = [wide["employee_no"], wide["name"], "是"]
    edited = [other["employee_no"], other["name"] + "2", "是"]
    for bad in ([same[0], "改名", "是"], [same[0], same[1], "否"]):
        r = upload(client, h, HEAD, edited, bad)
        assert r["updated"] == 0 and r["errors"] == [f"3: {bad[1]}: cannot edit a factory-wide account"]
    # 导出后只改别人、他那行没动：照常导入
    r = upload(client, h, HEAD, edited, same)
    assert (r["errors"], r["updated"], r["unchanged"]) == ([], 1, 1)
    # 网页上导出的整张表（含班组、自定义列）原样导回来
    ok(client.post("/api/workers/fields", headers=admin_h, json={"label": "手机" + uuid4().hex[:4]}))
    data = client.get("/api/workers/export.xlsx", headers=h).content
    r = ok(client.post("/api/workers/import", headers=h, files={"file": ("a.xlsx", data)}))
    assert (r["errors"], r["updated"], r["unchanged"]) == ([], 0, 3)
    assert upload(client, a.h, HEAD, [same[0], "改名", "是"])["updated"] == 1  # 系统管理员


def test_other_plant_is_out_of_reach(client, admin_h, a):
    b = site(client, admin_h, "market")

    def make(path, **body):
        return ok(client.post("/api/" + path, headers=b.h, json=body))["id"]

    worker, _, b_leader = person(client, admin_h, role_id(client, admin_h, "leader"), b.team)
    task = make("tasks", client_id=str(uuid4()), content="B", lang="zh", team_id=b.team, team_chosen=True)
    project = make("projects", name="p", content="p", lang="zh", team_id=b.team)
    inspection = make("inspections", name="x", content="y", kind="daily", start_date="2026-11-01", assign="fixed", team_id=b.team)
    equipment = make("equipment", code=uuid4().hex[:8], lang="zh", name={"zh": "泵"})
    spare = make("spares", code="S1", name={"zh": "轴承"}, unit="piece", lang="zh")
    assert client.get(f"/api/inspections/{inspection}/runs", headers=b_leader).status_code == 200
    assert client.get(f"/api/spares/{spare}", headers=b.h).status_code == 200

    _, _, h = person(client, admin_h, role_id(client, admin_h, "dept_admin"), a.team)
    days = f"team_id={b.team}&start={DAY}&end={DAY}"
    calls = [("GET", f"tasks/{task}", None), ("GET", f"tasks/{task}/logs", None), ("GET", f"tasks/{task}/history", None),
             ("PATCH", f"tasks/{task}", {"content": "z", "lang": "zh"}), ("GET", f"projects/{project}", None),
             ("GET", f"inspections/{inspection}/runs", None), ("POST", f"inspections/{inspection}/run-now", None),
             ("PATCH", f"equipment/{equipment}", {"model": "q", "lang": "zh"}),
             ("GET", f"spares/{spare}", None), ("DELETE", f"spares/{spare}", None),
             ("GET", f"attendance?{days}", None), ("GET", f"overtime?{days}", None),
             ("GET", f"workers/{worker['id']}/schedule", None), ("PATCH", f"workers/{worker['id']}", {"name": "z"}),
             ("PUT", f"workers/{worker['id']}/account", {"password": "new12345"}),
             ("PUT", "team-shifts", {"team_id": b.team, "start": DAY, "end": DAY, "shift_kind": "off"})]
    for headers in (h, h | {"X-Department": str(b.dept)}):  # 自己把请求头改成 B 厂也不行
        got = {f"{m} {p}": client.request(m, "/api/" + p, headers=headers, json=j).status_code for m, p, j in calls}
        assert all(code in (403, 404) for code in got.values()), got


def test_open_all_and_lowered_member(client, admin_h, a):
    """批量开户跳过权限比自己高的人；现场把成员权限收回后，内置的成员权限不再垫底。"""
    _, _, h = person(client, admin_h, custom(client, admin_h, **{"worker.account": "dept"}), a.team)
    viewer, _, _ = person(client, admin_h, custom(client, admin_h, **{"topology.view": "all", "task.view": "team"}), a.team)
    with SessionLocal.begin() as db:
        low = db.get(Role, role_id(client, admin_h, "member"))
        low.permissions = low.permissions | {"topology.view": "none"}
        db.add_all([Worker(name="没账号的成员", team_id=a.team), Worker(name="没账号的班长", team_id=a.team,
                                                              role_id=role_id(client, admin_h, "leader"))])
    assert client.get(f"/api/workers/{viewer['id']}/account", headers=h).status_code == 403
    assert ok(client.post("/api/workers/accounts/open-all", headers=h))["created"] == 1
    assert ok(client.post("/api/workers/accounts/open-all", headers=a.h))["created"] == 1  # 剩下的班长由系统管理员开

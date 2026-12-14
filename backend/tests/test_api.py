
import pytest
from sqlalchemy.exc import DBAPIError

from app.db import engine
from sqlalchemy import text

from .conftest import login


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", data={"username": "admin", "password": "x"})
    assert r.status_code == 401


def test_requires_auth(client):
    assert client.get("/api/teams").status_code == 401


def test_teams(client, leader_h):
    teams = client.get("/api/teams", headers=leader_h).json()
    assert [t["code"] for t in teams] == ["T1", "T2", "T3", "T4", "DAY"]


def test_leader_cannot_manage_users(client, leader_h):
    assert client.get("/api/users", headers=leader_h).status_code == 403
    assert client.get("/api/audit", headers=leader_h).status_code == 403


def test_admin_creates_leader_and_audit(client, admin_h):
    """班长账号在员工名册里开：名册里的人 → 角色设为班长 → 用户名 + 密码。"""
    teams = {t["code"]: t["id"] for t in client.get("/api/teams", headers=admin_h).json()}
    roles = {r["code"]: r["id"] for r in client.get("/api/roles", headers=admin_h).json()}
    w = client.post("/api/workers", headers=admin_h, json={"name": "Marko", "team_id": teams["T1"]}).json()
    client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": roles["leader"]})
    r = client.put(f"/api/workers/{w['id']}/account", headers=admin_h, json={"username": "t1_leader2", "password": "secret1"})
    assert r.status_code == 200, r.text
    uid = r.json()["user_id"]
    # 名字以名册为准：名册改名，账号跟着变
    client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"name": "Marko P."})
    u = next(x for x in client.get("/api/users", headers=admin_h).json() if x["id"] == uid)
    assert u["full_name"] == "Marko P." and u["worker_id"] == w["id"] and u["team_id"] == teams["T1"]
    logs = client.get("/api/audit", headers=admin_h, params={"entity": "user", "entity_id": str(uid)}).json()["items"]
    assert {l["action"] for l in logs} >= {"create", "reset_password"}
    me = client.get("/api/auth/me", headers=login(client, "t1_leader2", "secret1")).json()
    assert me["role_info"]["code"] == "leader" and me["perms"]["task.edit"] == "team"


def test_admin_account_and_password_rules(client, admin_h):
    assert client.post("/api/users", headers=admin_h, json={
        "username": "admin2", "password": "secret1", "full_name": "x", "role": "leader"}).status_code == 422
    r = client.post("/api/users", headers=admin_h, json={"username": "admin2", "password": "secret1", "full_name": "Admin 2"})
    assert r.status_code == 201 and r.json()["role"] == "admin"
    assert client.get("/api/auth/me", headers=login(client, "admin2", "secret1")).json()["perms"]["export"] == "all"


def test_admin_cannot_disable_self(client, admin_h):
    me = client.get("/api/auth/me", headers=admin_h).json()
    r = client.patch(f"/api/users/{me['id']}", headers=admin_h, json={"is_active": False})
    assert r.status_code == 400


def test_calendar(client, leader_h):
    days = client.get("/api/shifts/calendar", headers=leader_h,
                      params={"start": "2026-11-21", "end": "2026-11-21"}).json()
    teams = {t["code"]: str(t["id"]) for t in client.get("/api/teams", headers=leader_h).json()}
    s = days[0]["shifts"]
    assert (s[teams["T1"]], s[teams["T2"]], s[teams["T3"]], s[teams["T4"]], s[teams["DAY"]]) == \
        ("day", "middle", "off", "night", "off")


def test_shifts_now(client, leader_h):
    r = client.get("/api/shifts/now", headers=leader_h)
    assert r.status_code == 200
    body = r.json()
    assert body["current"]["team_ids"] and body["next"]["team_ids"]


def test_config_validation(client, admin_h):
    bad = {"day_start": "15:00", "middle_start": "07:00", "night_start": "23:00"}  # 班次时间要从早到晚
    assert client.put("/api/shifts/config", headers=admin_h, json=bad).status_code == 400
    ok = {"day_start": "07:00", "middle_start": "15:00", "night_start": "23:00"}
    assert client.put("/api/shifts/config", headers=admin_h, json=ok).status_code == 200


def test_holiday_crud(client, admin_h, leader_h):
    assert client.put("/api/holidays/2026-12-25", headers=leader_h, json={"day": "2026-12-25"}).status_code == 403
    assert client.put("/api/holidays/2026-12-25", headers=admin_h,
                      json={"day": "2026-12-25", "name": "Christmas"}).status_code == 200
    assert client.get("/api/holidays", headers=admin_h, params={"year": 2026}).json()[0]["name"] == "Christmas"
    assert client.delete("/api/holidays/2026-12-25", headers=admin_h).status_code == 204


def test_audit_log_is_append_only(client, admin_h):
    with engine.connect() as conn:
        with pytest.raises(DBAPIError):
            conn.execute(text("UPDATE audit_log SET action='x'"))
        conn.rollback()
        with pytest.raises(DBAPIError):
            conn.execute(text("DELETE FROM audit_log"))


def test_audit_labels_and_filters(client, admin_h):
    """操作记录：带操作人姓名和对象名称；可按账号筛选；登录记录默认不显示。"""
    leader = login(client, "t3_leader1", "t3_leader1")
    t = client.post("/api/tasks", headers=leader, json={"client_id": "aaaaaaaa-1111-2222-3333-444444444444",
                                                         "content": "检查 5# 浮选机", "lang": "zh"}).json()
    users = client.get("/api/audit/users", headers=admin_h).json()
    me = next(u for u in users if u["username"] == "t3_leader1")
    assert me["count"] >= 1 and users[0]["user_id"] is None  # 第一项是「系统自动」
    page = client.get("/api/audit", headers=admin_h, params={"user_id": me["user_id"], "lang": "zh"}).json()
    assert page["total"] >= 1 and all(i["user_id"] == me["user_id"] for i in page["items"])
    created = next(i for i in page["items"] if i["entity"] == "task" and i["entity_id"] == str(t["id"]))
    assert created["user_name"] == "t3_leader1" and created["label"] == "检查 5# 浮选机"
    assert all(i["action"] != "login" for i in page["items"])
    assert any(i["action"] == "login" for i in
               client.get("/api/audit", headers=admin_h, params={"user_id": me["user_id"], "entity": "user"}).json()["items"])
    sysp = client.get("/api/audit", headers=admin_h, params={"user_id": -1}).json()
    assert all(i["user_id"] is None for i in sysp["items"])


def test_switching_language_is_saved_but_not_audited(client, admin_h):
    """界面语言是个人偏好：保存，但不写操作记录（用户 2026-12-14）。"""
    def lang_rows():
        rows = client.get("/api/audit", headers=admin_h, params={"entity": "user", "page_size": 500}).json()
        items = rows["items"] if isinstance(rows, dict) else rows
        return [r for r in items if r.get("field") == "lang"]
    before = len(lang_rows())
    assert client.patch("/api/auth/me", headers=admin_h, json={"lang": "sr"}).status_code == 200
    assert client.get("/api/auth/me", headers=admin_h).json()["lang"] == "sr"
    assert client.patch("/api/auth/me", headers=admin_h, json={"lang": "zh"}).status_code == 200
    assert client.get("/api/auth/me", headers=admin_h).json()["lang"] == "zh"
    assert len(lang_rows()) == before

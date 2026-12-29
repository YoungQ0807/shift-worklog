"""角色的适用车间、分配权限与调动时的自动回退。"""
from datetime import timedelta

import pytest
import sqlalchemy as sa
from alembic import command

from app import migrate, permissions, worker_history
from app.db import SessionLocal
from app.models import AuditLog, Role, User, Worker
from app.schedule_service import local_now
from .test_migrations import engine


def test_0084_keeps_existing_roles_and_workers(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0083")
        roles = sa.Table("roles", sa.MetaData(), autoload_with=c)
        c.execute(roles.insert().values(code="custom", name_zh="旧角色", name_sr="X", name_en="X",
                  login_mode="pin", sort_order=5, permissions={"task.view": "dept"}, is_builtin=False))
        before = c.execute(sa.select(roles).order_by(roles.c.id)).all()
        c.execute(sa.text("INSERT INTO workers (name, role_id, department_id, is_active, created_at) "
                          "SELECT 'X', id, 1, true, CURRENT_TIMESTAMP FROM roles WHERE code='custom'"))
    for revision in ("0084", "0083"):
        with engine.begin() as c:
            cfg.attributes["connection"] = c
            if revision == "0084":
                command.upgrade(cfg, revision)
                assert not c.scalar(sa.select(sa.func.count(Role.department_id)))
                fk, = sa.inspect(c).get_foreign_keys("roles")
                assert (fk["name"], fk["referred_table"]) == ("fk_roles_department_id_departments", "departments")
                c.execute(sa.text("UPDATE roles SET department_id=1 WHERE code='custom'"))
            else:
                command.downgrade(cfg, revision)
                assert "department_id" not in {col["name"] for col in sa.inspect(c).get_columns("roles")}
            assert c.execute(sa.select(roles).order_by(roles.c.id)).all() == before
            assert c.scalar(sa.text("SELECT code FROM roles JOIN workers ON roles.id=workers.role_id")) == "custom"


@pytest.fixture
def other(client, admin_h, leader_h, monkeypatch):
    """整个用例（包括接口内的 commit、排班和留痕）回滚，不污染其他文件共用的名册。"""
    with SessionLocal.kw["bind"].connect() as conn:
        tx = conn.begin()
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN")
        monkeypatch.setitem(SessionLocal.kw, "bind", conn)
        monkeypatch.setitem(SessionLocal.kw, "join_transaction_mode", "create_savepoint")
        try:
            yield client.post("/api/departments", headers=admin_h, json={"name_zh": "角色测试车间"}).json()["id"]
        finally:
            tx.rollback()


def create(client, h, **fields):
    r = client.post("/api/roles", headers=h, json={"name_zh": "测试角色", **fields})
    assert r.status_code == 201, r.text
    return r.json()


def roles(client, h, all_roles=False):
    return {r["code"]: r for r in client.get("/api/roles", headers=h, params={"all": all_roles}).json()}


def error(response, status, detail):
    assert (response.status_code, response.json()["detail"]) == (status, detail)


def test_list_create_copy_and_delete(client, admin_h, other):
    h = admin_h | {"X-Department": str(other)}
    local = create(client, h, permissions={"task.view": "dept"})
    shared = create(client, h, department_id=None, copy_from_role_id=local["id"])
    assert local["department_id"] == other and shared["department_id"] is None
    assert not shared["is_builtin"] and shared["permissions"] == local["permissions"]
    assert local["code"] not in roles(client, admin_h) and shared["code"] in roles(client, admin_h)
    assert local["code"] in roles(client, h)
    assert roles(client, admin_h, True)[local["code"]]["permissions"] == local["permissions"]
    error(client.post("/api/roles", headers=h, json={"name_en": "X", "department_id": -1}),
          400, "department not found")
    assert client.delete(f"/api/departments/{other}", headers=h).status_code == 409
    for r in (shared, local):
        assert client.delete(f"/api/roles/{r['id']}", headers=h).status_code == 204
    assert client.delete(f"/api/departments/{other}", headers=h).status_code == 204


def test_dept_admin_cannot_bypass_scope(client, admin_h, leader_h, other):
    leader = client.get("/api/auth/me", headers=leader_h).json()["worker_id"]
    rid = roles(client, admin_h)["dept_admin"]["id"]
    assert client.patch(f"/api/workers/{leader}", headers=admin_h, json={"role_id": rid}).status_code == 200
    h = leader_h | {"X-Department": str(other)}
    mine = create(client, admin_h)
    foreign = create(client, admin_h, department_id=other)
    assert foreign["code"] not in roles(client, h)
    visible = roles(client, h, True)
    assert visible[foreign["code"]]["permissions"] == {} and visible[foreign["code"]]["name_zh"]
    assert visible[mine["code"]]["permissions"] == mine["permissions"] and visible["member"]["permissions"]
    url = f"/api/roles/{foreign['id']}"
    assert client.post("/api/roles", headers=h, json={"name_en": "X"}).status_code == 403
    assert client.patch(url, headers=h, json={"revision": 1, "department_id": None}).status_code == 403
    assert client.delete(url, headers=h).status_code == 403
    w = client.post("/api/workers", headers=h, json={"name": "Local"}).json()
    url = f"/api/workers/{w['id']}"
    assert client.patch(url, headers=h, json={"role_id": mine["id"]}).status_code == 200
    error(client.patch(url, headers=h, json={"role_id": foreign["id"]}), 400, "role belongs to another department")
    assert client.patch(url, headers=h, json={"role_id": foreign["id"], "department_id": other}).status_code == 403


def test_standard_roles(client, admin_h, other):
    with SessionLocal.begin() as db:  # 别的测试文件可能在其他车间留下了班长
        db.execute(sa.update(Worker).values(department_id=1))
    existing = roles(client, admin_h)
    for code in ("member", "leader", "deputy", "dept_admin"):
        role = existing[code]
        url = f"/api/roles/{role['id']}"
        assert role["is_builtin"] and role["department_id"] is None
        assert client.delete(url, headers=admin_h).status_code == 400
        r = client.patch(url, headers=admin_h, json={"revision": role["revision"], "department_id": 1})
        if code == "member":
            error(r, 400, "member role must stay shared")
        else:
            assert r.json()["department_id"] == 1 and r.json()["is_builtin"]
    with SessionLocal() as db:
        permissions.ensure_builtin_roles(db)
        assert db.get(Role, existing["leader"]["id"]).department_id == 1
        assert permissions.role_of(db, Worker()).code == "member"


@pytest.mark.parametrize("dept,active", [(1, True), (1, False), (None, True)])
def test_scope_conflicts_and_revision(client, admin_h, other, dept, active):
    role = create(client, admin_h, department_id=None)
    url = f"/api/roles/{role['id']}"
    with SessionLocal.begin() as db:
        w = Worker(name="X", department_id=dept, is_active=active, role_id=role["id"])
        db.add(w)

    def patch(target, revision=1):
        return client.patch(url, headers=admin_h, json={"department_id": target, "revision": revision})

    error(patch(-1), 400, "department not found")
    error(patch(other), 409, "role used by another department")
    assert client.delete(url, headers=admin_h).status_code == 409
    with SessionLocal.begin() as db:
        db.get(Worker, w.id).department_id = other
    assert patch(other).json()["revision"] == 2
    error(patch(1), 409, "role changed by someone else")
    assert patch(None, 2).json()["department_id"] is None
    with SessionLocal() as db:
        changes = db.execute(sa.select(AuditLog.old_value, AuditLog.new_value).where(
            AuditLog.entity == "role", AuditLog.entity_id == str(role["id"]),
            AuditLog.field == "department_id").order_by(AuditLog.id)).all()
        assert changes[-2:] == [(None, str(other)), (str(other), None)]


def test_assign_for_destination_department(client, admin_h, other):
    dest = create(client, admin_h, department_id=other)["id"]
    local = create(client, admin_h)["id"]
    team = client.post("/api/teams", headers=admin_h,
                       json={"name_en": "X", "department_id": other, "kind": "manual"}).json()["id"]
    w = client.post("/api/workers", headers=admin_h, json={"name": "X", "team_id": 1}).json()
    url = f"/api/workers/{w['id']}"

    def patch(**fields):
        return client.patch(url, headers=admin_h, json=fields)

    error(patch(role_id=dest), 400, "role belongs to another department")
    assert patch(role_id=local).json()["role_id"] == local
    error(patch(team_id=team, role_id=local), 400, "role belongs to another department")
    moved = patch(team_id=team, role_id=dest).json()
    assert moved["role_id"] == dest and moved["department_id"] == other
    assert patch(team_id=None, department_id=1, role_id=local).json()["role_id"] == local
    assert patch(department_id=other).json()["role_id"] is None


def test_transfer_checks_latest_assignment(client, admin_h, other):
    """排班读完名册、写入新班组前，管理员刚为员工分配了原车间的角色。"""
    role = create(client, admin_h, department_id=other)
    wid = client.post("/api/workers", headers=admin_h, json={"name": "X", "department_id": other}).json()["id"]
    with SessionLocal.begin() as db:
        w = db.get(Worker, wid)
        db.execute(sa.update(Worker).where(Worker.id == wid).values(role_id=role["id"]),
                   execution_options={"synchronize_session": False})
        w.team_id = 1
    with SessionLocal() as db:
        assert db.get(Worker, wid).role_id is None


@pytest.mark.parametrize("move", ["worker", "schedule", "team"])
def test_transfer_resets_only_local_role(client, admin_h, other, move):
    body = {"name_en": "Transfer", "kind": "manual"}
    team = client.post("/api/teams", headers=admin_h, json=body | {"department_id": other}).json()["id"]
    local = create(client, admin_h, department_id=other, login_mode="password")["id"]
    shared = create(client, admin_h, department_id=None)["id"]

    def worker(role_id):
        w = client.post("/api/workers", headers=admin_h, json={"name": "X", "team_id": team}).json()
        assert client.patch(f"/api/workers/{w['id']}", headers=admin_h, json={"role_id": role_id}).status_code == 200
        return w["id"]

    def account(db):
        return db.execute(sa.select(User.id, User.username, User.password_hash).where(User.worker_id == wid)).one()

    wid, keep = worker(local), worker(shared)
    with SessionLocal() as db:
        before = account(db)
    if move == "team":
        assert client.put(f"/api/teams/{team}", headers=admin_h, json=body | {"department_id": 1}).status_code == 200
    elif move == "worker":
        for i in (wid, keep):
            assert client.patch(f"/api/workers/{i}", headers=admin_h, json={"team_id": 1}).status_code == 200
    else:
        tomorrow = local_now().date() + timedelta(days=1)
        for i in (wid, keep):
            r = client.put(f"/api/workers/{i}/schedule", headers=admin_h,
                           json={"team_id": 1, "effective_from": str(tomorrow)})
            assert r.status_code == 200
        with SessionLocal() as db:
            assert db.get(Worker, wid).role_id == local
            worker_history.sync_current(db, tomorrow)
    with SessionLocal() as db:
        assert account(db) == before
        for i, expected in ((wid, None), (keep, shared)):
            w = db.get(Worker, i)
            assert (w.department_id, w.role_id) == (1, expected)
        log = db.scalars(sa.select(AuditLog).where(AuditLog.entity == "worker", AuditLog.entity_id == str(wid),
                         AuditLog.field == "role_id", AuditLog.old_value == str(local))).one()
        assert log.new_value is None and log.extra == {"reason": "department changed", "from": other, "to": 1}


def test_self_check_flags_cross_department_role(client, admin_h, other):
    role = create(client, admin_h, department_id=other)
    w = client.post("/api/workers", headers=admin_h, json={"name": "X"}).json()
    with SessionLocal.begin() as db:
        db.execute(sa.update(Worker).where(Worker.id == w["id"]).values(role_id=role["id"]))
    assert client.post("/api/spares/self-check", headers=admin_h).status_code == 200
    issues = client.get("/api/spares/issues", headers=admin_h, params={"page_size": 200}).json()["items"]
    assert any(i["raw"].get("check_code") == "role_missing" and i["raw"]["object_id"] == w["id"] for i in issues)

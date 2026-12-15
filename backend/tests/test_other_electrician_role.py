"""The other-electrician role starts with member settings but stays independent."""
import importlib.util

from alembic import command
from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app import migrate
from app.models import Role, Worker
from app.permissions import MEMBER_PERMS, ensure_builtin_roles
from .test_migrations import engine


def _roles(db):
    return {role.code: role for role in db.scalars(sa.select(Role))}


def _snapshot(role):
    return {column.name: getattr(role, column.name) for column in Role.__table__.columns}


def test_fresh_builtin_roles_are_separate_and_reruns_preserve_customizations(engine):
    Role.__table__.create(engine)
    with Session(engine) as db:
        ensure_builtin_roles(db)
        roles = _roles(db)
        member, other = roles["member"], roles["other_electrician"]
        assert other.name_zh == "其他电工" and other.name_sr and other.name_en
        assert other.is_builtin and other.login_mode == "pin" and not other.show_on_top
        assert other.permissions == member.permissions == MEMBER_PERMS
        assert other.permissions is not member.permissions
        before = _snapshot(member)
        other.permissions = other.permissions | {"task.create": "team"}
        other.name_zh, other.login_mode, other.show_on_top = "现场其他电工", "password", True
        expected = _snapshot(other)
        db.commit()
        ensure_builtin_roles(db)
        assert _snapshot(member) == before
        assert _snapshot(other) == expected
        member.permissions = member.permissions | {"spare.stock": "dept"}
        db.commit()
        ensure_builtin_roles(db)
        assert _snapshot(other) == expected  # No live coupling after the initial copy.
        assert db.scalar(sa.select(sa.func.count()).select_from(Role).where(Role.code == "other_electrician")) == 1


def test_startup_fallback_copies_existing_member_settings_without_resetting_roles(engine):
    Role.__table__.create(engine)
    with Session(engine) as db:
        member = Role(code="member", name_zh="普通电工", name_sr="Električar", name_en="Electrician",
                      permissions=MEMBER_PERMS | {"task.create": "team", "spare.manage": "dept"},
                      login_mode="password", show_on_top=True, sort_order=9, is_builtin=True)
        db.add(member)
        db.commit()
        before = _snapshot(member)
        ensure_builtin_roles(db)
        other = _roles(db)["other_electrician"]
        assert other.permissions == member.permissions and other.permissions is not member.permissions
        assert other.login_mode == "password" and other.show_on_top
        assert other.sort_order > member.sort_order
        assert _snapshot(member) == before


@pytest.mark.parametrize("already_present", [False, True])
def test_0034_preserves_existing_roles_workers_and_independent_settings(engine, already_present):
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0033")
    with Session(engine) as db:
        member = _roles(db)["member"]
        member.permissions = MEMBER_PERMS | {"task.create": "team", "spare.manage": "dept"}
        member.name_zh, member.login_mode, member.show_on_top = "普通电工", "password", True
        db.add(Worker(name="Synthetic existing worker", role_id=member.id, department_id=1))
        if already_present:
            db.add(Role(code="other_electrician", name_zh="现场专用角色", name_sr="Lokalna uloga", name_en="Local role",
                        permissions=MEMBER_PERMS | {"task.edit": "dept"}, login_mode="pin", show_on_top=False,
                        sort_order=21, is_builtin=False))
        db.commit()
        before = {code: _snapshot(role) for code, role in _roles(db).items()}
        workers = list(db.execute(sa.select(Worker.id, Worker.role_id)))
    with engine.begin() as connection:  # 只升到 0034：后面的迁移（例如 0039 加 ai.ask）本来就会给角色加新权限
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0034")
    with Session(engine) as db:
        roles = _roles(db)
        assert all(_snapshot(roles[code]) == old for code, old in before.items())
        assert list(db.execute(sa.select(Worker.id, Worker.role_id))) == workers
        if not already_present:
            other, member = roles["other_electrician"], roles["member"]
            assert other.is_builtin and other.name_zh == "其他电工"
            assert other.permissions == member.permissions and other.permissions is not member.permissions
            assert other.login_mode == member.login_mode == "password"
            assert other.show_on_top == member.show_on_top is True
        expected = {code: _snapshot(role) for code, role in roles.items()}
    spec = importlib.util.spec_from_file_location("migration_0034", migrate.BACKEND / "migrations/versions/0034_other_electrician_role.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()  # Even an explicit rerun must leave local changes untouched.
    with Session(engine) as db:
        assert {code: _snapshot(role) for code, role in _roles(db).items()} == expected
        assert list(db.execute(sa.select(Worker.id, Worker.role_id))) == workers


def test_0034_missing_member_uses_frozen_defaults(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0033")
        connection.execute(sa.delete(Role).where(Role.code == "member"))
    migrate.upgrade(engine)
    with Session(engine) as db:
        other = _roles(db)["other_electrician"]
        assert other.permissions == MEMBER_PERMS
        assert other.login_mode == "pin" and not other.show_on_top and other.is_builtin


def test_other_electrician_is_available_to_roster_login_and_role_editor(client, admin_h):
    roles = {role["code"]: role for role in client.get("/api/roles", headers=admin_h).json()}
    other, member = roles["other_electrician"], roles["member"]
    assert other["permissions"] == member["permissions"]
    assert other["login_mode"] == member["login_mode"] == "pin"
    assert other["is_builtin"] and not other["show_on_top"]
    before_workers = {worker["id"]: worker["role_id"] for worker in client.get("/api/workers", headers=admin_h).json()}
    team_id = client.get("/api/teams", headers=admin_h).json()[0]["id"]
    created = client.post("/api/workers", headers=admin_h, json={
        "name": "Synthetic other electrician", "team_id": team_id,
    })
    assert created.status_code == 201, created.text
    assigned = client.patch(f"/api/workers/{created.json()['id']}", headers=admin_h, json={"role_id": other["id"]})
    assert assigned.status_code == 200, assigned.text
    worker = assigned.json()
    assert worker["role_id"] == other["id"]
    account = client.put(f"/api/workers/{worker['id']}/account", headers=admin_h, json={"password": "Other2026"}).json()
    assert account["login_mode"] == "pin"
    response = client.post("/api/auth/pin", json={"user_id": account["user_id"], "pin": "Other2026"})
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role_info"]["code"] == "other_electrician"
    assert response.json()["user"]["perms"] == other["permissions"]
    try:
        changed = client.put(f"/api/roles/{other['id']}", headers=admin_h, json=other | {
            "permissions": other["permissions"] | {"task.create": "team"},
            "login_mode": "password", "show_on_top": True,
        })
        assert changed.status_code == 200, changed.text
        fresh = {role["code"]: role for role in client.get("/api/roles", headers=admin_h).json()}
        assert fresh["member"] == member
        assert fresh["other_electrician"]["permissions"]["task.create"] == "team"
        assert fresh["other_electrician"]["login_mode"] == "password"
        assert fresh["other_electrician"]["show_on_top"] is True
        workers = {entry["id"]: entry["role_id"] for entry in client.get("/api/workers", headers=admin_h).json()}
        assert all(workers[ident] == role_id for ident, role_id in before_workers.items())
        assert workers[worker["id"]] == other["id"]
    finally:
        restored = client.put(f"/api/roles/{other['id']}", headers=admin_h, json=other)
        assert restored.status_code == 200

"""「其他电工」：0034 建成内置角色，0062 起是普通自定义角色。"""
from datetime import datetime
import importlib.util

from alembic import command
from alembic.migration import MigrationContext
from alembic.operations import Operations
import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app import migrate
from app.db import SessionLocal
from app.models import Department, Role, Worker
from app.permissions import MEMBER_PERMS, ensure_builtin_roles
from .test_migrations import engine


def _roles(db):
    return {role.code: role for role in db.scalars(sa.select(Role))}


def _snapshot(role):
    return {column.name: getattr(role, column.name) for column in role.__table__.columns}


@pytest.mark.parametrize("already_present", [False, True])
def test_0034_preserves_existing_roles_workers_and_independent_settings(engine, already_present, monkeypatch):
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0033")
    # Map the historical schema, before roles.revision was introduced.
    class HistoricalRole(sa.orm.DeclarativeBase):
        pass

    class Role0033(HistoricalRole):
        __table__ = sa.Table("roles", HistoricalRole.metadata, autoload_with=engine)

    class Worker0033(HistoricalRole):
        __table__ = sa.Table("workers", HistoricalRole.metadata, autoload_with=engine)

    monkeypatch.setitem(globals(), "Role", Role0033)
    monkeypatch.setitem(globals(), "Worker", Worker0033)
    with Session(engine) as db:
        member = _roles(db)["member"]
        member.permissions = MEMBER_PERMS | {"task.create": "team", "spare.manage": "dept"}
        member.name_zh, member.login_mode, member.show_on_top = "普通电工", "password", True
        db.add(Worker(name="Synthetic existing worker", role_id=member.id, department_id=1,
                      is_active=True, created_at=datetime(2026, 1, 1)))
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


def _upgrade(engine, revision):
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, revision)


OTHER = sa.text("SELECT id, name_zh, login_mode, is_builtin FROM roles WHERE code = 'other_electrician'")


def test_0062_keeps_the_role_and_people_but_makes_it_custom(engine):
    """用着的系统：角色、名称、权限、人员都不变，只是不再是内置；拓扑图菜单名称复制到车间。"""
    _upgrade(engine, "0061")
    with engine.begin() as c:
        roles = sa.Table("roles", sa.MetaData(), autoload_with=c)
        settings = sa.Table("app_settings", sa.MetaData(), autoload_with=c)
        c.execute(roles.update().where(roles.c.code == "other_electrician").values(name_zh="现场其他电工", login_mode="password"))
        c.execute(settings.insert().values(key="menu_names", value={
            "topology": {"zh": "全厂网络图", "sr": "", "en": ""}, "topo_menu": {"zh": "", "sr": "", "en": ""}}))
        role_id = c.execute(OTHER).one().id
        c.execute(sa.text("INSERT INTO workers (name, role_id, department_id, is_active, extra, created_at) "
                          "VALUES ('Synthetic', :r, 1, true, '{}', CURRENT_TIMESTAMP)"), {"r": role_id})
        perms = dict(c.execute(sa.select(roles.c.code, roles.c.permissions)).all())
    migrate.upgrade(engine)
    with engine.connect() as c:
        row = c.execute(OTHER).one()
        assert (row.id, row.name_zh, row.login_mode, bool(row.is_builtin)) == (role_id, "现场其他电工", "password", False)
        assert c.scalar(sa.text("SELECT role_id FROM workers WHERE name = 'Synthetic'")) == role_id
        after = dict(c.execute(sa.select(roles.c.code, roles.c.permissions)).all())
        assert after == {k: v | dict.fromkeys(("menu.manage", "exam.scores"), "dept" if k == "dept_admin" else "none")
                         | dict.fromkeys(("wincc.view", "wincc.edit", "wincc.link", "wincc.snapshot", "wincc.snapshot_edit"), "none")  # 0073、0077、0078
                         | dict.fromkeys(("equipment.export", "equipment.docs_download", "topology.export",
                                          "topology.import", "wincc.export", "wincc.import"), "none")  # 0094
                         | {"experience.confirm": {"leader": "team", "deputy": "team", "dept_admin": "dept"}.get(k, "none")}
                         for k, v in perms.items()}  # exam.scores 是 0069 加的
        assert c.scalar(sa.select(Department.menu).limit(1)) == {"topology": {"zh": "全厂网络图", "sr": "", "en": ""}}
        assert c.scalar(sa.select(settings.c.key).where(settings.c.key == "menu_names")) is None
    cfg = migrate.alembic_config()
    with engine.begin() as c:
        cfg.attributes["connection"] = c
        command.downgrade(cfg, "0061")
        assert c.execute(OTHER).one().is_builtin
        assert dict(c.execute(sa.select(roles.c.code, roles.c.permissions)).all()) == perms
        assert c.scalar(sa.select(settings.c.value).where(settings.c.key == "menu_names"))["topology"]["zh"] == "全厂网络图"


def test_fresh_install_has_no_other_electrician(engine):
    migrate.upgrade(engine)
    with Session(engine) as db:
        ensure_builtin_roles(db)
        assert {r.code for r in db.scalars(sa.select(Role))} == {"leader", "deputy", "member", "dept_admin"}


def test_former_builtin_can_be_renamed_and_deleted_for_good(client, admin_h):
    with SessionLocal() as db:
        db.add(Role(code="other_electrician", name_zh="其他电工", name_sr="Ostali električari", name_en="Other electricians",
                    permissions=dict(MEMBER_PERMS), login_mode="pin", sort_order=9, is_builtin=False))
        db.commit()
    role = next(r for r in client.get("/api/roles", headers=admin_h).json() if r["code"] == "other_electrician")
    url = f"/api/roles/{role['id']}"
    names = {"name_zh": "外协电工", "name_sr": "Spoljni", "name_en": "Contractors"}
    assert client.patch(url, headers=admin_h, json=names | {"revision": role["revision"]}).json()["name_zh"] == "外协电工"
    assert client.delete(url, headers=admin_h).status_code == 204
    with SessionLocal() as db:
        ensure_builtin_roles(db)  # 重启时不会又补回来
        assert db.scalar(sa.select(Role).where(Role.code == "other_electrician")) is None

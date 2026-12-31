"""0057 权限拆分、角色编辑及独立授权。"""
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from io import BytesIO
from uuid import uuid4

import sqlalchemy as sa
from alembic import command
from openpyxl import Workbook

from app import migrate, permissions
from app.db import SessionLocal
from app.models import User
from .conftest import login
from .test_migrations import engine
from .test_spares import api_part, api_usage, spare_workshop

migration = import_module("migrations.versions.0057_role_permissions")


ADDED_AFTER_0057 = {
    "equipment.export", "equipment.docs_download", "topology.export", "topology.import", "wincc.export", "wincc.import",
    "experience.confirm", "overview.view", "role.manage",
    "exam.manage", "exam.assign", "exam.grade", "exam.scores", "menu.manage",
    "wincc.view", "wincc.edit", "wincc.link", "wincc.snapshot", "wincc.snapshot_edit",
}


def test_upgrade(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0056")
        roles = sa.Table("roles", sa.MetaData(), autoload_with=conn)
        for code, _, _, _, defaults, *_ in permissions.BUILTIN_ROLES:
            defaults = {k: v for k, v in defaults.items() if k not in ADDED_AFTER_0057}
            # Old defaults reconstructed independently of the migration map.
            old = {k: v for k, v in defaults.items() if k in migration.OLD}
            old.update({"equipment.docs": defaults["equipment.manage"],
                        "spare.stock": defaults["spare.manage"], "spare.import_export": defaults["spare.manage"]})
            assert migration.expand(old) == defaults
            if not conn.execute(roles.update().where(roles.c.code == code).values(permissions=old)).rowcount:
                conn.execute(roles.insert().values(code=code, name_zh=code, name_sr=code, name_en=code,
                    login_mode="password", show_on_top=False, sort_order=9, is_builtin=True, permissions=old))
        conn.execute(roles.insert().values(code="custom", name_zh="x", name_sr="x", name_en="x",
            login_mode="pin", show_on_top=False, sort_order=8, is_builtin=False,
            permissions={"ai.import": "all", "ai.ask": "dept", "project.manage": "team",
                         "equipment.docs": "all", "equipment.docs_delete": "none",
                         "worker.manage": "invalid", "spare.stock": "dept"}))
        command.upgrade(cfg, "0057")
        rows = dict(conn.execute(sa.select(roles.c.code, roles.c.permissions)).all())
        for code, _, _, _, defaults, *_ in permissions.BUILTIN_ROLES:
            defaults = {k: v for k, v in defaults.items() if k not in ADDED_AFTER_0057}
            assert rows[code] == defaults
        p = rows["custom"]
        assert p["task.view"] == "team" and p["planning.manage"] == p["worker.account"] == "none"
        assert p["equipment.docs_upload"] == "all" and p["equipment.docs_delete"] == "none"
        assert p["spare.issue"] == p["spare.receive"] == p["ai.import"] == "dept"
        assert conn.execute(sa.text("SELECT user_id,old_value,new_value FROM audit_log WHERE field='perm:ai.import'")).one() == (None, "all", "dept")
        assert migration.expand({"ai.import": "all"})["ai.import"] == "none"
        command.downgrade(cfg, "0056")
        assert conn.scalar(sa.select(roles.c.permissions).where(roles.c.code == "custom"))["equipment.docs"] == "none"


def test_roles_contract(client, admin_h):
    base = "/api/roles"
    defs = client.get(base + "/perms", headers=admin_h).json()
    assert [k for keys in permissions.GROUPS.values() for k in keys] == list(permissions.PERMS)
    assert [d["key"] for d in defs] == list(permissions.PERMS) and len(defs) == 64
    presets = client.get(base + "/presets", headers=admin_h).json()
    assert presets.keys() == permissions.GROUPS.keys()
    snapshot_edit = next(d for d in defs if d["key"] == "wincc.snapshot_edit")
    assert snapshot_edit["sensitive"] and snapshot_edit["needs"] == ["wincc.snapshot"]
    for choice in presets["wincc"]:
        assert choice["permissions"]["wincc.snapshot"] == choice["permissions"]["wincc.snapshot_edit"] == "none"
    for group, choices in presets.items():
        for choice in choices:
            for k, v in choice["permissions"].items():
                assert k in permissions.GROUPS[group] and v in permissions.PERMS[k]
                assert group in ("topology", "wincc", "overview") or v != "all"
                assert k != "ai.import" or choice["key"] == "off"
    source = next(r for r in client.get(base, headers=admin_h).json() if r["code"] == "leader")
    body = {"name_zh": "copy", "permissions": {"equipment.retire": "none"}}
    assert client.post(base, headers=admin_h, json=body | {"copy_from_role_id": -1}).status_code == 404
    role = client.post(base, headers=admin_h, json=body | {"copy_from_role_id": source["id"]}).json()
    assert role["permissions"] == source["permissions"] | body["permissions"]
    assert role["login_mode"] == "pin" and not role["show_on_top"]
    url = f"{base}/{role['id']}"
    assert client.put(url, headers=admin_h, json=source).status_code == 409

    def patch(**changes):
        return client.patch(url, headers=admin_h, json={"revision": 1, **changes})

    assert patch().json()["revision"] == 1
    assert patch(name_zh="", name_en="", name_sr="").status_code == 400
    for invalid in ({"equipment.docs": "dept"}, {"equipment.manage": "team"}):
        assert patch(permissions=invalid).json()["detail"] == "invalid permission"
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda k: patch(permissions={k: "all"}), ["worker.pin", "worker.avatar"]))
    assert sorted(r.status_code for r in results) == [200, 409]
    saved = next(r.json() for r in results if r.status_code == 200)
    assert saved["revision"] == 2 and saved["permissions"]["equipment.retire"] == "none"
    assert patch(show_on_top=True).status_code == 409
    assert client.delete(url, headers=admin_h).status_code == 204


def test_business_grants(client, admin_h, spare_workshop):
    shop = spare_workshop
    team = shop["team"]
    role = client.post("/api/roles", headers=shop["h"], json={"name_zh": "split", "login_mode": "password"}).json()
    worker = client.post("/api/workers", headers=admin_h, json={"name": "Tester", "team_id": team}).json()
    assert client.patch(f"/api/workers/{worker['id']}", headers=admin_h, json={"role_id": role["id"]}).status_code == 200
    username = uuid4().hex[:12]
    acc = client.put(f"/api/workers/{worker['id']}/account", headers=admin_h,
                     json={"username": username, "password": "pass1234"}).json()
    with SessionLocal() as db:
        db.get(User, acc["user_id"]).must_change_password = False
        db.commit()
    h = login(client, username, "pass1234")

    def grant(*keys, wide=()):
        nonlocal role
        perms = {k: "dept" if k in keys else "none" for k in permissions.PERMS if k != "task.view"}
        perms.update(dict.fromkeys(wide, "all"))
        role = client.patch(f"/api/roles/{role['id']}", headers=admin_h,
                            json={"revision": role["revision"], "permissions": perms}).json()

    eq = shop["equipment"]
    url = f"/api/equipment/{eq['id']}"
    wb = Workbook()
    wb.active.append(["code", "active"])
    wb.active.append([eq["code"], "no"])
    data = BytesIO()
    wb.save(data)

    def upload(dry):
        return client.post("/api/equipment/import/xlsx", headers=h, data={"dry_run": dry},
                           files={"file": ("test.xlsx", data.getvalue())})

    grant("equipment.manage")
    assert upload(True).status_code == 403
    assert client.patch(url, headers=h, json={"name": {"zh": "新设备"}}).status_code == 200
    assert client.patch(url, headers=h, json={"is_active": False}).status_code == 403
    grant("equipment.manage", "equipment.import")
    for dry in (True, False):
        assert upload(dry).json()["errors"][0]["row"] == 2
    grant("equipment.manage", "equipment.import", "equipment.retire")
    assert not upload(True).json()["errors"]
    grant("equipment.retire")
    assert client.patch(url, headers=h, json={"name": {"zh": "禁止改名"}}).status_code == 403
    assert client.patch(url, headers=h, json={"is_active": False}).json()["can_retire"]
    assert client.patch(url, headers=h, json={"is_active": True}).status_code == 200
    files = {"file": ("manual.txt", b"test")}
    assert client.post(url + "/docs", headers=h, files=files).status_code == 403
    grant("equipment.docs_upload")
    assert client.get("/api/assistant/imports", headers=h).status_code == 403
    doc = client.post(url + "/docs", headers=h, files=files).json()
    assert not doc["can_delete"]
    path = f"/api/equipment/docs/{doc['id']}"
    assert client.delete(path, headers=h).status_code == 403
    grant("equipment.docs_upload", "ai.import")
    assert client.get("/api/assistant/imports", headers=h).status_code == 200
    grant("equipment.docs_delete")
    assert client.post(url + "/docs", headers=h, files=files).status_code == 403
    assert client.delete(path, headers=h).status_code == 204
    part = api_part(client, shop)
    receive = f"/api/spares/{part['id']}/receive"
    payload = {"client_id": str(uuid4()), "location": "A", "quantity": 3}
    assert client.post(receive, headers=h, json=payload).status_code == 403
    grant("spare.receive")
    assert client.post(receive, headers=h, json=payload).status_code == 200
    usage = api_usage(client, shop, part)
    confirm = f"/api/spares/usages/{usage['id']}/confirm"
    assert client.post(confirm, headers=h, json={}).status_code == 403
    grant("spare.receive", "spare.view")
    info = client.get(f"/api/spares/{part['id']}", headers=h).json()
    assert info["can_receive"] and not info["can_issue"] and "can_stock" not in info
    assert not info["can_manage"] and not info["can_adjust"]
    grant("spare.import")
    assert client.get("/api/spares/template", headers=h).status_code == 200
    assert client.get("/api/spares/export", headers=h).status_code == 403
    grant("spare.issue")
    assert client.post(receive, headers=h, json=payload | {"client_id": str(uuid4())}).status_code == 403
    assert client.post(confirm, headers=h, json={}).status_code == 200
    grant("spare.export")
    assert client.get("/api/spares/template", headers=h).status_code == 403
    assert client.get("/api/spares/export", headers=h).status_code == 200
    win = "/api/work-planning/windows"
    dates = {"start_date": "2099-01-01", "end_date": "2099-01-02"}
    assert client.post(win, headers=h, json=dates).status_code == 403
    grant("planning.manage")
    assert client.post(win, headers=h, json=dates).json()["can_manage"]
    grant("worker.manage")
    payload = {"name": "Worker", "team_id": team, "role_id": role["id"]}
    target = client.post("/api/workers", headers=h, json=payload).json()
    path = f"/api/workers/{target['id']}"
    schedule = {"effective_from": "2099-01-01", "team_id": team}
    assert client.get(path + "/account", headers=h).status_code == 403
    assert client.put(path + "/schedule", headers=h, json=schedule).status_code == 403
    assert target["role_id"] is None
    change = {"role_id": role["id"]}
    both = change | {"name": "updated"}
    assert client.patch(path, headers=h, json=change).status_code == 403
    assert client.patch(path, headers=h, json=both).status_code == 403
    grant("worker.assign_role")
    assert client.patch(path, headers=h, json=both).status_code == 403
    assert client.patch(path, headers=h, json=change).status_code == 200
    grant("worker.manage", "worker.assign_role")
    assert client.patch(path, headers=h, json={"name": "updated", "role_id": None}).status_code == 200
    boss = client.post("/api/roles", headers=shop["h"], json={
        "name_zh": "wide", "permissions": {"task.view": "all"}}).json()
    promote = {"role_id": boss["id"]}
    grant("worker.assign_role", wide=["worker.manage"])
    assert client.patch(path, headers=h, json=promote).status_code == 403
    grant("worker.manage", wide=["worker.assign_role"])
    assert client.patch(path, headers=h, json=promote).status_code == 200
    assert client.patch(path, headers=h, json={"name": "restricted"}).status_code == 403
    assert client.delete(path, headers=h).status_code == 403
    grant("worker.assign_role", wide=["worker.manage"])
    assert client.patch(path, headers=h, json={"role_id": None}).status_code == 403
    grant(wide=["worker.assign_role"])
    assert client.patch(path, headers=h, json={"role_id": None}).status_code == 200
    grant("worker.account", "worker.schedule")
    assert client.get(path + "/account", headers=h).status_code == 200
    assert client.put(path + "/schedule", headers=h, json=schedule).status_code == 200


def test_role_patch_translation(client, admin_h, monkeypatch):
    from app import translation_service

    role = client.post("/api/roles", headers=admin_h, json={"name_zh": "旧名称"}).json()
    url = f"/api/roles/{role['id']}"
    calls = []

    def translate(names):
        calls.append(names)
        return names | {"en": "x" * 60, "sr": "Novo"}

    monkeypatch.setattr(translation_service, "fill_names", translate)
    result = client.patch(url, headers=admin_h, json={"revision": 1, "show_on_top": True}).json()
    assert result["revision"] == 2 and not calls
    result = client.patch(url, headers=admin_h, json={
        "revision": 2, "name_zh": "新名称", "name_sr": "", "name_en": " "}).json()
    assert calls == [{"zh": "新名称", "sr": "", "en": ""}]
    assert result["name_en"] == "x" * 50 and result["name_sr"] == "Novo"
    assert client.delete(url, headers=admin_h).status_code == 204

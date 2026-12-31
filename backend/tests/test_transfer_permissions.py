"""0094：导入、导出和资料下载单独授权。"""

import pytest
import sqlalchemy as sa
from alembic import command

from app import areas, knowledge, migrate, permissions
from app.db import SessionLocal
from app.models import AuditLog, Department, DrawingTranslation, Equipment, Role, User, WinccPoint
from .test_assistant import _pdf, equip
from .test_migrations import engine
from .test_wincc_parts import item

EQUIPMENT = {"equipment.export", "equipment.docs_download"}
GLOBAL = {"topology.export", "topology.import", "wincc.export", "wincc.import"}
NEW = EQUIPMENT | GLOBAL


def test_0094(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0093")
        roles = sa.Table("roles", sa.MetaData(), autoload_with=conn)
        # 班组管理员由应用启动时补建，不是 0093 以前的迁移建的。
        conn.execute(roles.insert().values(code="dept_admin", name_zh="班组管理员", name_sr="Test", name_en="Test",
                                          login_mode="password", sort_order=3, is_builtin=True,
                                          permissions={"equipment.manage": "dept", "role.manage": "dept"}))
        conn.execute(roles.insert().values(code="custom", name_zh="自定义", name_sr="Test", name_en="Test",
                                          login_mode="password", sort_order=10, is_builtin=False,
                                          permissions={"wincc.edit": "all", "equipment.import": "dept", "legacy": "all"}))

        def snapshot():
            return dict(conn.execute(sa.select(roles.c.code, roles.c.permissions)).all())

        before = snapshot()
        assert {"leader", "member", "dept_admin", "custom"} <= before.keys()
        command.upgrade(cfg, "0094")
        assert snapshot() == {code: perms | dict.fromkeys(NEW, "none") for code, perms in before.items()}
        conn.execute(roles.update().where(roles.c.code == "custom").values(
            permissions=before["custom"] | dict.fromkeys(NEW, "all")))
        command.downgrade(cfg, "0093")
        assert snapshot() == before


def test_defaults_and_presets(client, admin_h):
    for _, _, _, _, perms, *_ in permissions.BUILTIN_ROLES:
        assert all(perms[k] == "none" for k in NEW)
    assert NEW & permissions.NO_DEPT == GLOBAL
    defs = {p["key"]: p for p in client.get("/api/roles/perms", headers=admin_h).json()}
    needs = {"wincc.export": ["wincc.view"], "wincc.import": ["wincc.edit"]}
    for key in NEW:
        assert defs[key]["group"] == key.split(".")[0] and defs[key]["sensitive"]
        assert defs[key]["needs"] == needs.get(key, [])
        assert defs[key]["scopes"] == (["none", "dept", "all"] if key in EQUIPMENT else ["none", "all"])
    presets = client.get("/api/roles/presets", headers=admin_h).json()
    for group, options in presets.items():
        for option in options:
            values = option["permissions"]
            assert all(values.get(k, "none") == "none" for k in NEW)
            if group == "topology" and option["key"] == "edit":
                assert values["topology.edit"] == values["camera.edit"] == "all"
            if option["key"] != "off":
                assert NEW.isdisjoint(values)


def test_partial_presets_keep_grants(client, admin_h, rollback_case):
    url = "/api/roles"
    presets = client.get(url + "/presets", headers=admin_h).json()
    assigned = dict.fromkeys(GLOBAL, "all") | dict.fromkeys(EQUIPMENT, "dept")
    role = client.post(url, headers=admin_h, json={"name_en": "Demo", "permissions": assigned}).json()
    for group, key in [("equipment", "full"), ("equipment", "daily"), ("wincc", "edit"),
                       ("wincc", "view"), ("topology", "view"), ("topology", "edit")]:
        patch = next(x["permissions"] for x in presets[group] if x["key"] == key)
        response = client.patch(f"{url}/{role['id']}", headers=admin_h,
                                json={"revision": role["revision"], "permissions": patch})
        assert response.status_code == 200
        role = response.json()
        assert assigned.items() <= role["permissions"].items()


def grant(changes, code="leader"):
    with SessionLocal.begin() as db:
        role = db.scalar(sa.select(Role).filter_by(code=code))
        role.permissions = role.permissions | changes


def logs(entity, action="export"):
    with SessionLocal() as db:
        return db.scalars(sa.select(AuditLog).filter_by(entity=entity, action=action).order_by(AuditLog.id)).all()


def other_dept():
    with SessionLocal.begin() as db:
        dept = Department(code="OTHER", name_zh="测试", name_sr="Test", name_en="Test")
        db.add(dept)
        db.flush()
        return dept.id


def test_equipment_excel(client, admin_h, leader_h, rollback_case):
    other = leader_h | {"X-Department": str(other_dept())}
    ledger, stats = "/api/equipment/export/xlsx", "/api/equipment-stats/xlsx"
    for url in ["/api/equipment", "/api/equipment-stats"]:
        assert client.get(url, headers=leader_h).status_code == 200
    for url in [ledger, stats]:
        assert client.get(url, headers=leader_h).status_code == 403
        assert client.get(url, headers=admin_h).status_code == 200
    grant({"equipment.export": "dept", "task.view": "all"})
    for url in [ledger, stats]:
        assert client.get(url, headers=leader_h).status_code == 200
        assert client.get(url, headers=other).status_code == 403
    grant({"equipment.export": "all"})
    for url in [ledger, stats]:
        assert client.get(url, headers=other).status_code == 200
    grant({"task.view": "team", "equipment.manage": "none"})
    assert client.get(ledger, headers=leader_h).status_code == 200
    assert client.get(stats, headers=leader_h).status_code == 403
    assert len(logs("equipment")) == 4
    assert [row.entity_id for row in logs("export")] == ["equipment-stats"] * 3


def test_docs_and_preview(client, admin_h, leader_h, rollback_case, equip):
    eid = equip["id"]
    path = f"/api/equipment/{eid}/docs"
    raw = _pdf("Demo")
    assert client.get(path, headers=leader_h).json()["can_download"] is False
    doc = client.post(path, headers=admin_h, files={"file": ("demo.pdf", raw, "application/pdf")}).json()
    root = f"/api/equipment/docs/{doc['id']}"
    (knowledge.root() / "translated.pdf").write_bytes(_pdf("Translated"))
    with SessionLocal.begin() as db:
        db.add(DrawingTranslation(doc_id=doc["id"], lang="en", status="done", path="translated.pdf"))

    def check(headers, allowed):
        result = client.get(path, headers=headers).json()
        assert result["can_download"] is allowed and result["items"][0]["id"] == doc["id"]
        response = client.get(root + "/file", headers=headers)
        assert response.status_code == (200 if allowed else 403)
        if allowed:
            assert response.content == raw

    check(leader_h, False)
    assert client.get(root + "/file?lang=en", headers=leader_h).status_code == 403
    preview = client.post(root + "/preview", headers=leader_h).json()
    assert preview["can_download"] is False
    assert client.get(preview["url"], headers=leader_h).content == raw
    assert client.post(root + "/preview?tab=true", headers=leader_h).status_code == 403  # 新标签页能另存，等于下载
    assert not logs("equipment_doc")
    assert client.post(root + "/preview?tab=true", headers=admin_h).status_code == 200
    grant({"equipment.docs_download": "dept"})
    check(leader_h, True)
    assert client.get(root + "/file?lang=en", headers=leader_h).content == _pdf("Translated")
    assert client.get(root + "/file?lang=sr", headers=leader_h).status_code == 404
    other = other_dept()
    with SessionLocal.begin() as db:
        db.get(Equipment, eid).department_id = other
    check(leader_h, False)
    check(admin_h, True)
    grant({"equipment.docs_download": "all"})
    check(leader_h, True)
    with SessionLocal.begin() as db:
        db.get(Equipment, eid).department_id = None
    grant({"equipment.docs_download": "none"})
    check(leader_h, False)
    grant({"equipment.docs_download": "dept"})
    check(leader_h, True)
    rows = logs("equipment_doc")
    assert [r.entity_id for r in rows] == [str(doc["id"])] * 6
    assert [(r.extra["filename"], r.extra["lang"]) for r in rows] == [
        ("demo.pdf", None), ("demo.pdf", None), ("demo.en.pdf", "en"), ("demo.pdf", None), ("demo.pdf", None), ("demo.pdf", None)]


def flags(client, h, url, export, can_import):
    r = client.get(url, headers=h)
    assert r.status_code == 200
    assert r.json()["can_export"] is export and r.json()["can_import"] is can_import


def test_wincc(client, leader_h, admin_h, rollback_case):
    with SessionLocal.begin() as db:
        point = WinccPoint(source="B", item_id="DEMO_TEMP", kind="number")
        db.add(point)
        db.flush()
        pid = point.id
    csv = f"/api/wincc/export.csv?points={pid}&start=1000&end=4000&step=1"
    meta = "/api/wincc/meta"
    screen = {"items": [{"name_en": "Demo", "data": {}, "tags": {}}]}
    imports = [
        ("points", {"items": [{"id": pid, "unit": "A"}]}),
        ("parts", {"items": [item(uid="demo12345678")], "replace": False}),
        ("screens", screen | {"dry_run": True}),
        ("screens", screen | {"dry_run": False}),
    ]

    def check_imports(h, status):
        for path, body in imports:
            r = client.post(f"/api/wincc/{path}/import", headers=h, json=body)
            assert r.status_code == status, (path, r.text)

    grant({"wincc.edit": "all"})
    flags(client, leader_h, meta, False, False)
    assert client.get(csv, headers=leader_h).status_code == 403
    check_imports(leader_h, 403)
    grant({"wincc.edit": "none", "wincc.export": "all", "wincc.import": "all"})
    assert client.get(csv, headers=leader_h).status_code == 403
    grant({"wincc.view": "all"})
    flags(client, leader_h, meta, True, False)
    assert client.get(csv, headers=leader_h).status_code == 200
    check_imports(leader_h, 403)
    grant({"wincc.edit": "all", "wincc.view": "none", "wincc.export": "none"})
    flags(client, leader_h, meta, False, True)
    check_imports(leader_h, 200)
    flags(client, admin_h, meta, True, True)
    assert client.get(csv, headers=admin_h).status_code == 200
    check_imports(admin_h, 200)
    assert len(logs("wincc_history")) == 2


@pytest.mark.parametrize("module,entity,url,exports", [
    ("wincc", "wincc", "/api/wincc/meta", ["wincc_points", "wincc_html", "wincc_screens", "wincc_parts", "wincc_checks"]),
    ("topology", "topology", "/api/topology", ["topology_xlsx", "topology_html", "topology_dxf", "topology_svg"]),
    ("camera", "camera_topology", "/api/camera-topology", ["camera_json", "camera_html", "camera_cad", "camera_ips"]),
])
def test_browser_transfers(client, admin_h, leader_h, rollback_case, module, entity, url, exports):
    prefix = "wincc" if module == "wincc" else "topology"
    imports = [module + "_import"]
    backups = [] if module == "topology" else [module + "_backup"]
    view, edit = module + ".view", module + ".edit"
    export_key, import_key = prefix + ".export", prefix + ".import"
    all_kinds = exports + imports + backups
    expected = []

    def check(kinds, status, headers=leader_h):
        for kind in kinds:
            r = client.post("/api/transfers", headers=headers, json={"kind": kind})
            assert r.status_code == status, (kind, r.text)
            if status == 204:
                assert r.content == b""
                expected.append((kind, "import" if kind in imports else "export", headers == admin_h))
            else:
                assert r.json()["detail"] == "permission denied"

    # 另一张图能看、能改，仍不能代替这一张的权限。
    other = "camera" if module == "topology" else "topology"
    grant({view: "none", other + ".edit": "all", export_key: "all", import_key: "all"})
    assert client.get(url, headers=leader_h).status_code == 403
    check(all_kinds, 403)
    grant({view: "all"})
    flags(client, leader_h, url, True, False)
    check(exports, 204)
    check(imports + backups, 403)
    grant({edit: "all", view: "none", export_key: "none", import_key: "none"})
    flags(client, leader_h, url, False, False)
    check(exports + imports, 403)
    check(backups, 204)
    grant({import_key: "all"})
    flags(client, leader_h, url, False, True)
    check(imports, 204)
    check(exports, 403)
    grant({export_key: "all"})
    flags(client, leader_h, url, True, True)
    check(exports, 204)
    flags(client, admin_h, url, True, True)
    check(all_kinds, 204, admin_h)

    with SessionLocal() as db:
        users = dict(db.execute(sa.select(User.username, User.id)).all())
        rows = db.scalars(sa.select(AuditLog).filter_by(entity=entity).order_by(AuditLog.id))
        assert [(r.entity_id, r.action, r.user_id) for r in rows] == [
            (kind, action, users["admin" if admin else "t1_leader1"]) for kind, action, admin in expected]


def test_transfer_schema(client, admin_h, rollback_case):
    for body in [{}, {"kind": 1}, {"kind": "wincc_restore"}, {"kind": "camera_backup", "data": {}},
                 {"kind": "topology_backup"}, {"kind": "camera_xlsx"}, {"kind": "WINCC_POINTS"}]:
        assert client.post("/api/transfers", headers=admin_h, json=body).status_code == 422
    assert client.post("/api/transfers", json={"kind": "wincc_backup"}).status_code == 401
    assert not logs("camera_topology")


def test_attendance_and_glossary(client, admin_h, leader_h, rollback_case):
    url = "/api/attendance/template?month=2026-12"
    me = client.get("/api/auth/me", headers=leader_h).json()
    assert client.get(url, headers=leader_h).status_code == 403
    grant({"attendance.edit": "dept"})
    assert client.get(url, headers=leader_h).status_code == 200
    other = admin_h | {"X-Department": str(other_dept())}
    assert client.get(url + f"&team_id={me['team_id']}", headers=other).status_code == 200
    assert [r.extra for r in logs("attendance")] == [
        {"month": "2026-12", "team_id": team, "department_id": me["department_id"]} for team in (None, me["team_id"])]
    grant(dict.fromkeys(NEW, "all"))
    assert client.get("/api/glossary", headers=leader_h).status_code == 200
    assert client.get("/api/glossary/export", headers=leader_h).status_code == 403
    assert client.get("/api/glossary/export", headers=admin_h).status_code == 200
    row, = logs("glossary")
    assert row.entity_id == "all" and row.user_id == client.get("/api/auth/me", headers=admin_h).json()["id"]


def test_grant_and_account_limits(client, leader_h, rollback_case):
    grant({"role.manage": "dept", "worker.account": "dept"})
    url = "/api/roles"

    def create(perms):
        return client.post(url, headers=leader_h, json={"name_en": "Test", "permissions": perms})

    ordinary = create({"equipment.manage": "dept"})
    assert ordinary.status_code == 201
    for key in NEW:
        scope = "dept" if key in EQUIPMENT else "all"
        assert create({key: scope}).status_code == 403
        with SessionLocal() as db:
            w = permissions.who(db, db.scalar(sa.select(User).filter_by(username="t1_leader1")))
            role = Role(code="demo", permissions={key: scope})
            assert not permissions.within(w, role.permissions)
            assert not permissions.controls(db, w, role)
            assert not areas.role_within_limit(db, role.permissions)
            assert not permissions.factory_wide(role.permissions)
            assert permissions.factory_wide({key: "all"}) == (key in EQUIPMENT)
            assert permissions.controls(db, w, db.get(Role, ordinary.json()["id"]))

    grant(dict.fromkeys(GLOBAL, "all") | dict.fromkeys(EQUIPMENT, "dept"))
    assert create(dict.fromkeys(EQUIPMENT, "dept")).status_code == 201
    for key in NEW:  # 即使自己有全厂范围也不能转授
        assert create({key: "all"}).status_code == 403
    with SessionLocal() as db:
        w = permissions.who(db, db.scalar(sa.select(User).filter_by(username="t1_leader1")))
        role = Role(code="demo", permissions=dict.fromkeys(GLOBAL, "all"))
        assert permissions.within(w, role.permissions) and permissions.controls(db, w, role)


@pytest.mark.parametrize("area", ["plant", "workshop"])
def test_acting_admin(client, admin_h, leader_h, rollback_case, area):
    me = client.get("/api/auth/me", headers=leader_h).json()
    plant = next(p for p in client.get("/api/departments").json()["plants"] if p["code"] == "concentrator")
    workshop = client.post("/api/workshops", headers=admin_h, json={
        "name_zh": "测试", "name_sr": "Test", "name_en": "Test", "plant": plant["code"]}).json()
    dept = other_dept()
    with SessionLocal.begin() as db:
        db.get(Department, dept).workshop_id = workshop["id"]
    target = {"workshop_id": workshop["id"]} if area == "workshop" else {"plant_id": plant["id"]}
    assert client.post("/api/area-admins", headers=admin_h, json={"user_id": me["id"], **target}).status_code == 201
    acting = leader_h | {"X-Department": str(dept)}
    url = "/api/equipment/export/xlsx"
    assert client.get(url, headers=acting).status_code == 403
    grant(dict.fromkeys(NEW, "all"), "dept_admin")
    here = client.get("/api/auth/me", headers=acting).json()
    assert here["department_id"] == dept
    assert all(here["perms"][key] == "none" for key in GLOBAL)
    assert all(here["perms"][key] == "dept" for key in EQUIPMENT)
    assert client.get(url, headers=acting).status_code == 200
    assert client.get(url, headers=leader_h).status_code == 403
    assert client.post("/api/transfers", headers=acting, json={"kind": "camera_json"}).status_code == 403
    grant(dict.fromkeys(GLOBAL, "all"))
    here = client.get("/api/auth/me", headers=acting).json()
    assert all(here["perms"][key] == "all" for key in GLOBAL)
    assert client.post("/api/transfers", headers=acting, json={"kind": "camera_json"}).status_code == 204

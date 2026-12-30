import pytest
from sqlalchemy import select

from app import permissions
from app.db import SessionLocal
from app.models import AuditLog, Department, Role, User, WinccScreen, WinccScreenCheck, Worker, Workshop
from app.wincc import texts, views

URL = "/api/wincc"
pytestmark = pytest.mark.usefixtures("rollback_case")


@pytest.fixture
def shop():
    with SessionLocal.begin() as db:
        role = db.scalar(select(Role).filter_by(code="leader"))
        role.permissions = role.permissions | {"wincc.view": "all"}
        user = db.scalar(select(User).filter_by(username="t1_leader1"))
        dept = db.get(Department, permissions.who(db, user).dept_id)
        row = Workshop(name_zh="演示", name_sr="Demo", name_en="Demo")
        db.add(row)
        db.flush()
        dept.workshop_id = row.id
        return views.shop_info(row), dept.id


def test_views(client, admin_h, leader_h, shop):
    info, dept_id = shop
    assert client.get(URL + "/views", headers=leader_h).status_code == 403
    assert client.get(URL + "/view", headers=leader_h).json() == dict(shop=info, settings={})
    result = client.get(URL + "/views", headers=admin_h).json()
    assert info in result["shops"]
    default = dict(hide_prefix=True, screens=[], tabs=["list", "flow"], point_name="both", show_labels=True)
    override = dict(hide_prefix=False, screens=None, columns=["value", "name"], span=3600)
    body = dict(rev=result["rev"], items={"default": default, str(info["id"]): override})
    r = client.put(URL + "/views", json=body, headers=admin_h)
    assert r.json() == result | dict(rev=body["rev"] + 1, items=body["items"])
    assert client.get(URL + "/views", headers=admin_h).json() == r.json()
    assert client.get(URL + "/view", headers=leader_h).json() == dict(shop=info, settings=default | override)
    r = client.put(URL + "/views", json=body, headers=admin_h)
    assert r.status_code == 409 and r.json()["detail"] == "wincc view settings were changed"
    with SessionLocal.begin() as db:
        assert db.scalar(select(AuditLog).filter_by(entity="wincc_view"))
        db.get(Department, dept_id).workshop_id = None
    assert client.get(URL + "/view", headers=leader_h).json() == dict(shop=None, settings=default)
    assert client.get(URL + "/screens", headers=leader_h).json() == []


def test_validation(client, admin_h):
    rev = client.get(URL + "/views", headers=admin_h).json()["rev"]
    for entry in [dict(unknown=True), dict(show_unit=1), dict(hide_suffix=None), dict(point_name="id"),
                  dict(tabs=[]), dict(tabs=["flow", "flow"]), dict(tabs=["screen"]), dict(span=60),
                  dict(columns=["name"]), dict(columns=["name", "value", "value"]), dict(screens=[True])]:
        body = dict(rev=rev, items={"default": entry})
        assert client.put(URL + "/views", json=body, headers=admin_h).status_code == 422, entry
    body = dict(rev=rev, items={"2147483647": {}})
    assert client.put(URL + "/views", json=body, headers=admin_h).status_code == 422


def test_screen_access(client, admin_h, leader_h, shop):
    info, _ = shop
    with SessionLocal.begin() as db:
        uid = db.scalar(select(User.id).filter_by(username="admin"))
        screens = [WinccScreen(name_en=name, html=name, data=dict(items=[dict(id="p")]))
                   for name in ("Demo visible", "Demo hidden")]
        db.add_all(screens)
        db.flush()
        texts.register(db, screens)
        a, b = [s.id for s in screens]
        for sid in (a, b):
            db.add(WinccScreenCheck(screen_id=sid, item_id="p", result="bad", sig="x", user_id=uid, at=100))
    rev = client.get(URL + "/views", headers=admin_h).json()["rev"]
    key = str(info["id"])
    body = dict(rev=rev, items={key: dict(screens=[a, 2147483647])})
    assert client.put(URL + "/views", json=body, headers=admin_h).json()["items"][key] == {"screens": [a]}

    def get(path, headers=leader_h):
        return client.get(URL + path, headers=headers)

    assert [s["id"] for s in get("/screens").json()] == [a]
    assert [c["screen_id"] for c in get("/screens/checks").json()] == [a]
    assert get(f"/screens/{a}/html").json()["html"] == "Demo visible"
    assert get(f"/screens/{b}/html").status_code == 404
    assert get(f"/screens/{b}/html").json() == get("/screens/2147483647/html").json()
    assert [t["text"] for t in get("/texts").json()["items"]] == ["Demo visible"]
    assert get(f"/screens/{b}/html", admin_h).json()["html"] == "Demo hidden"
    assert {a, b} <= {s["id"] for s in get("/screens", admin_h).json()}
    assert {a, b} <= {s["screen_id"] for s in get("/screens/checks", admin_h).json()}
    assert client.delete(URL + f"/screens/{a}", headers=admin_h).is_success
    with SessionLocal.begin() as db:
        db.add(WinccScreen(id=a, data={}))
    assert get("/screens").json() == []


def test_direct_workshop_staff():
    """车间直属人员（没有单位）按自己的车间生效；公司直属的用全厂默认。"""
    with SessionLocal() as db:
        row = Workshop(name_zh="直属", name_sr="Direktno", name_en="Direct")
        worker = Worker(name="DEMO direct")
        db.add_all([row, worker])
        db.flush()
        worker.workshop_id = row.id
        db.flush()
        who = permissions.Who(User(role="staff"), {}, worker.id, set())
        assert views.effective(db, who)["shop"] == views.shop_info(row)
        worker.workshop_id = None
        db.flush()
        assert views.effective(db, who)["shop"] is None
        db.rollback()

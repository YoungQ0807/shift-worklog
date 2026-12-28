import base64
import hashlib
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event

import pytest
from PIL import Image
from sqlalchemy import event, select

from app.db import SessionLocal, engine
from app.models import AuditLog, Role, WinccPartImage, WinccPartVersion
from app.wincc.receiver import millis

URL = "/api/wincc/parts"
SCREENS = "/api/wincc/screens"
RECT = dict(t="rect", x=0, y=0, w=40, h=30)
SHAPE = dict(w=100, h=100, can=["run"], kind="shape", shapes=[RECT])
IMAGE = dict(w=100, h=100, can=["level"], kind="image", frame=False)


def item(d=SHAPE, **kw):
    return {"name_en": "DEMO", "def": d, **kw}


def picture(fmt="png", width=2):
    buf = io.BytesIO()
    Image.new("RGB", (width, 3), "red").save(buf, format=fmt)
    raw = buf.getvalue()
    return f"data:image/{fmt};base64," + base64.b64encode(raw).decode(), raw


@pytest.fixture
def api(client, admin_h):
    created = set()

    def request(method="GET", path="", body=None, status=200):
        response = client.request(method, URL + path, json=body, headers=admin_h)
        assert response.status_code == status, response.text[:300]
        data = response.json()
        if status == 200 and method == "POST":
            if path == "":
                created.add(data["uid"])
            elif path == "/import":
                created.update(r["uid"] for r in data["results"] if r["result"] == "new")
        elif status == 200 and method == "DELETE":
            created.discard(path[1:])
        return data

    yield request
    for uid in created.copy():
        request("DELETE", "/" + uid)


def test_permissions(client, leader_h, api):
    uid = api("POST", body=item())["uid"]
    path = URL + "/" + uid
    with SessionLocal() as db:
        role = db.scalar(select(Role).filter_by(code="leader"))
        old = role.permissions
        try:
            for url in (URL, path + "/versions", URL + "/images/" + "a" * 64):
                assert client.get(url, headers=leader_h).status_code == 403
            role.permissions = old | {"wincc.view": "all"}
            db.commit()
            assert client.get(path + "/versions", headers=leader_h).status_code == 200
            for method, url in [("POST", URL), ("POST", URL + "/import"), ("PUT", path),
                                ("POST", path + "/restore"), ("DELETE", path)]:
                assert client.request(method, url, json={}, headers=leader_h).status_code == 403
            role.permissions = old | {"wincc.edit": "all"}
            db.commit()
            assert client.get(URL, headers=leader_h).status_code == 200
            assert client.put(path, json=item(active=False, base_version=1), headers=leader_h).status_code == 200
        finally:
            role.permissions = old
            db.commit()


def test_shapes(api, client, admin_h):
    path = "M0 0L1e-1 20Z"
    liquid = dict(t="liquid", d=path, top=0, bottom=20)
    group = dict(t="group", anim="move", dx=-4, cy=20, dur=0.1, show=["na", "fault"],
                 shapes=[RECT | dict(role="steel"), liquid])
    shapes = [group, dict(t="circle", x=1, y=2, r=3, fill="#aaBB00", stroke="none", sw=1),
              dict(t="ellipse", x=0, y=0, rx=3, ry=4), dict(t="line", pts=[[1, 2]] * 2),
              dict(t="poly", pts=[[1, 2]] * 3), dict(t="path", d=path),
              dict(t="text", x=-1, y=2, text="DEMO_LABEL", size=14)]
    d = SHAPE | dict(can=["level"], shapes=shapes, words="open")
    assert api("POST", body=item(d))["def"] == d
    deep = RECT
    for _ in range(20):
        deep = dict(t="group", shapes=[deep])
    for bad in [dict(w=True), dict(h="20"), dict(can=["run", "run"]), dict(kind="svg"),
                dict(can=[{}]), dict(words=None), dict(script="alert(1)"), dict(shapes=[]),
                dict(shapes=[RECT] * 401), dict(shapes=[dict(t="path", d="M" * 4000)] * 52),
                dict(shapes=[liquid]), dict(shapes=[group, liquid], can=["level"])]:
        api("POST", body=item(SHAPE | bad), status=422)
    for bad in [deep, dict(t="script"), dict(t="path", d="M1 1<script>"), dict(t="path", d="url(https://x)"),
                RECT | dict(fill="url(#x)"), RECT | dict(stroke="red"), RECT | dict(onload="x"),
                RECT | dict(opacity=False), RECT | dict(sw=41), RECT | dict(x=-4001), RECT | dict(r=-1),
                group | dict(show=["stop", "evil"]), group | dict(anim="js"), group | dict(dur=0),
                dict(t="line", pts=[[False, 2]] * 2), dict(t="poly", pts=[[0, 0]] * 2),
                shapes[-1] | dict(text="x" * 41), shapes[-1] | dict(text="\0")]:
        api("POST", body=item(d | dict(shapes=[bad])), status=422)
    for token in ("NaN", "1e999", "-Infinity"):
        raw = json.dumps(item(SHAPE | dict(w="BAD"))).replace('"BAD"', token)
        assert client.post(URL, content=raw, headers=admin_h | {"Content-Type": "application/json"}).status_code == 422
    api("POST", body=item(name_en=" "), status=422)


def test_bad_images(api):
    png, raw = picture()
    prefix = "data:image/png;base64,"
    for value in ["a" * 64, "https://x", "data:image/svg+xml;base64,AAAA", picture("gif")[0],
                  picture("gif")[0].replace("gif", "png"), png.replace("png", "jpeg"), picture(width=2001)[0],
                  prefix + "!", prefix + base64.b64encode(raw[:30]).decode(),
                  prefix + base64.b64encode(raw + bytes(512 * 1024)).decode()]:
        api("POST", body=item(IMAGE | dict(images={"base": value})), status=422)
    d = IMAGE | dict(images={"base": png})
    for bad in [dict(images={"stop": png}), dict(frame=1), dict(images={"base": png, "src": png}),
                dict(level=dict(x=99, y=1, w=2, h=4)), dict(level=dict(x=0, y=0, w=True, h=4))]:
        api("POST", body=item(d | bad), status=422)


@pytest.mark.parametrize("fmt", ["jpeg", "webp", "png"])
def test_images(api, client, admin_h, fmt):
    value, raw = picture(fmt)
    key = hashlib.sha256(raw).hexdigest()
    d = IMAGE | dict(images=dict(base=value, run=value), level=dict(x=0, y=0, w=100, h=100))
    a = api("POST", body=item(d))
    assert a["def"]["images"] == dict(base=key, run=key)
    b = api("POST", body=item(a["def"]))
    url = URL + "/images/" + key
    response = client.get(url, headers=admin_h)
    assert response.content == raw
    assert response.headers["content-type"] == "image/" + fmt
    assert response.headers["cache-control"] == "private, max-age=31536000, immutable"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-security-policy"] == "default-src 'none'"
    api("DELETE", "/" + a["uid"])
    assert client.get(url, headers=admin_h).content == raw
    api("DELETE", "/" + b["uid"])
    assert client.get(url, headers=admin_h).status_code == 404
    with SessionLocal() as db:
        assert db.scalar(select(WinccPartVersion)) is None
        assert db.scalar(select(WinccPartImage)) is None


def test_history(api):
    start = millis()
    value, raw = picture()
    key = hashlib.sha256(raw).hexdigest()
    first = api("POST", body=item(IMAGE | dict(images=dict(base=value))))
    assert first["name_zh"] == first["name_sr"] == "DEMO"
    assert first["def"]["words"] == "run" and first["active"] and first["used"] == 0
    uid = first["uid"]
    assert re.fullmatch("[a-z0-9]{12}", uid)
    path = "/" + uid
    update = item(active=False, base_version=1, name_en="SECOND")
    api("PUT", path, update)
    assert api("PUT", path, update, 409)["detail"] == "wincc part was changed by someone else"
    api("POST", path + "/restore", dict(version=1, base_version=1), 409)
    restored = api("POST", path + "/restore", dict(version=1, base_version=2))
    assert restored["version"] == 3 and restored["def"] == first["def"] and not restored["active"]
    assert restored["name_en"] == "DEMO"
    for i in range(3, 22):
        api("PUT", path, update | dict(base_version=i))
    versions = api(path=path + "/versions")
    assert [r["version"] for r in versions] == list(range(22, 2, -1))
    assert all(start <= r["at"] <= millis() and r["by"] for r in versions)
    api("POST", path + "/restore", dict(version=1, base_version=22), 404)
    with SessionLocal() as db:
        assert db.get(WinccPartImage, key)
    api("PUT", path, update | dict(base_version=22))
    with SessionLocal() as db:
        assert not db.get(WinccPartImage, key)
        logs = list(db.scalars(select(AuditLog).filter_by(entity="wincc_part", entity_id=uid)))
        assert len(logs) == 23 and all(key not in str(vars(r)) and "rect" not in str(vars(r)) for r in logs)


def test_import(api):
    a, b = item(uid="a1234567890z"), item(uid="b1234567890z")

    def batch(*items, replace=False, status=200):
        return api("POST", "/import", dict(replace=replace, items=items), status).get("results")

    batch(a, a, status=422)
    batch(a, item(IMAGE | dict(images=dict(base="0" * 64)), uid=b["uid"]), status=422)
    assert not api()
    assert batch(a) == [dict(uid=a["uid"], result="new", version=1)]
    assert [r["result"] for r in batch(a, b)] == ["same", "new"]
    assert [r["uid"] for r in api()] == [a["uid"], b["uid"]]
    changed = item(IMAGE | dict(images=dict(base=picture()[0])), uid=a["uid"])
    assert batch(changed)[0]["result"] == "kept"
    with SessionLocal() as db:
        assert db.scalar(select(WinccPartImage)) is None
    batch(changed | dict(base_version=9), replace=True, status=409)
    api("DELETE", "/" + a["uid"] + "?base_version=9", status=409)  # 别人刚改过：不能覆盖，也不能删
    batch(changed | dict(name_en="x" * 81), status=422)
    assert batch(changed, replace=True) == [dict(uid=a["uid"], result="updated", version=2)]
    assert batch(changed)[0]["result"] == "same"


def test_concurrent_edits(api, client, admin_h):
    uid = api("POST", body=item())["uid"]
    gate = Barrier(2)

    def write(i):
        gate.wait(timeout=10)
        return client.put(URL + "/" + uid, headers=admin_h,
                          json=item(base_version=1, active=True, name_en=str(i))).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(write, [1, 2])) == [200, 409]
    assert len(api(path="/" + uid + "/versions")) == 2


@pytest.mark.parametrize("mode", ["create", "update", "import"])
def test_screen_lock(api, client, admin_h, mode):
    uid = api("POST", body=item())["uid"]
    data = dict(items=[dict(type="part_" + uid)] * 2 + [dict(type="part_missing12345")])
    entered, release, deleting = Event(), Event(), Event()
    sid = None

    def hold(conn, cursor, statement, *args):
        if statement.startswith(("INSERT INTO wincc_screens ", "UPDATE wincc_screens SET")):
            entered.set()
            assert release.wait(10)

    def attempted(conn, cursor, statement, *args):
        if statement.startswith(("BEGIN IMMEDIATE", "LOCK TABLE wincc_parts")):
            deleting.set()

    if mode == "update":
        sid = client.post(SCREENS, json=dict(data={}), headers=admin_h).json()["id"]
    event.listen(engine, "after_cursor_execute", hold)
    try:
        with ThreadPoolExecutor(2) as pool:
            if mode == "import":
                body = dict(dry_run=False, items=[dict(data=data, tags={}, name_en="DEMO")])
                save = pool.submit(client.post, SCREENS + "/import", json=body, headers=admin_h)
            elif mode == "update":
                save = pool.submit(client.put, f"{SCREENS}/{sid}", json=dict(data=data, base_version=1), headers=admin_h)
            else:
                save = pool.submit(client.post, SCREENS, json=dict(data=data), headers=admin_h)
            assert entered.wait(10)
            event.listen(engine, "before_cursor_execute", attempted)
            try:
                remove = pool.submit(client.delete, URL + "/" + uid, headers=admin_h)
                assert deleting.wait(10)
                assert not remove.done()
            finally:
                release.set()
                event.remove(engine, "before_cursor_execute", attempted)
            response = save.result().json()
            sid = (response["results"][0] if mode == "import" else response)["id"]
            assert remove.result().status_code == 409
            assert remove.result().json()["detail"] == "wincc part is in use"
            assert next(r for r in api() if r["uid"] == uid)["used"] == 2
    finally:
        event.remove(engine, "after_cursor_execute", hold)
        if sid:
            client.delete(f"{SCREENS}/{sid}", headers=admin_h)


def test_capacity(api):
    items = [item(uid=f"demo{i:08d}") for i in range(301)]
    api("POST", "/import", dict(replace=False, items=items[:51]), 422)
    for start in range(0, 300, 50):
        api("POST", "/import", dict(replace=False, items=items[start:start + 50]))
    api("POST", body=item(), status=409)
    api("POST", "/import", dict(replace=True, items=items[-2:]), 409)
    assert len(api()) == 300
    assert api("POST", "/import", dict(replace=True, items=items[:1]))["results"][0]["result"] == "same"


def test_image_total(api, monkeypatch):
    from app.wincc import parts

    d = lambda p: item(IMAGE | dict(images=dict(base=p)))
    api("POST", body=d(picture()[0]))
    monkeypatch.setattr(parts, "TOTAL", 1)
    api("POST", body=d(picture()[0]))  # 同一张图不重复占地方
    api("POST", body=d(picture(width=3)[0]), status=409)

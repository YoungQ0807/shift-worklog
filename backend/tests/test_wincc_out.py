import asyncio
import csv
import hashlib
import hmac
import io
import json
import socket
from collections import OrderedDict

import httpx
import pytest
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from app import secretbox
from app.db import SessionLocal
from app.models import (
    AuditLog, WinccAlarm, WinccAlarmLog, WinccEvent, WinccOutClient, WinccOutPush, WinccPoint, WinccSource,
)
from app.routers import wincc_out
from app.wincc import output, push, store
from app.wincc.receiver import millis, source_version

API = "/api/wincc-out/v1"
ADMIN = "/api/wincc/out"
CLIENTS = ADMIN + "/clients"
PUSHES = ADMIN + "/pushes"
CLIENT = dict(name="Demo", scopes=["points", "latest", "status", "history", "faults", "events"],
              all_points=True, sources=["J"], enabled=True, allowed_ips=[], expires_at=None, point_ids=[])
PUSH = dict(name="Demo", url="https://192.0.2.10/demo", interval_s=5, sources=["J"], all_points=True)


@pytest.fixture(autouse=True)
def isolated(rollback_case, monkeypatch):
    monkeypatch.setattr(output, "_cached", None)
    monkeypatch.setattr(wincc_out, "_failures", OrderedDict())
    monkeypatch.setattr(wincc_out, "_requests", OrderedDict())


@pytest.fixture
def data(monkeypatch):
    with SessionLocal.begin() as db:
        for code in "JKLM":
            db.merge(WinccSource(code=code, name="Demo", enabled=code != "L", deleted=code == "M",
                                 allowed_ip="192.0.2.1", key_enc=secretbox.encrypt("demo")))
        points = [WinccPoint(source=c, item_id=f"=DEMO_OUT_{i}", alias="  +DEMO", unit="@demo",
                             name_en="\tDEMO", kind="number", active=i != 3)
                  for i, c in enumerate("JJJJKLM")]
        db.add_all(points)
        db.flush()
        ids = [p.id for p in points]
    now = millis()
    samples = dict(zip(map(str, ids), [[0, 192, now], [1, 192, now - 5001], [2, 64, now], [3, 192, now + 6000]]))
    samples["2147483647"] = [1, 192, now + 10000]  # 已不在点表中的旧记录
    raw = {"J": dict(last_at=now, sample_at=now, values=samples, alarms={str(i): "hi" for i in ids})}
    calls = []
    monkeypatch.setattr(store.history(), "live", lambda: calls.append(1) or raw)
    monkeypatch.setattr(output, "millis", lambda: now)
    return ids, raw, calls


def bearer(token):
    return {"Authorization": "Bearer " + token}


@pytest.fixture
def issue(client, admin_h):
    def create(**kw):
        response = client.post(CLIENTS, json=CLIENT | kw, headers=admin_h)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        return response.json()
    return create


def test_admin_and_auth(client, admin_h, leader_h, issue):
    for path in (CLIENTS, PUSHES):
        assert client.get(path, headers=leader_h).status_code == 403
    row = issue(scopes=["points"])
    token = row.pop("token")
    assert token.startswith("mwo_") and row["hint"] == token[-4:]
    assert row in client.get(CLIENTS, headers=admin_h).json()
    log = client.get("/api/audit?entity=wincc_out_client", headers=admin_h).json()
    assert log["items"][0]["label"] == row["name"]
    url = f"{CLIENTS}/{row['id']}"
    with SessionLocal() as db:
        assert db.get(WinccOutClient, row["id"]).digest == hashlib.sha256(token.encode()).hexdigest()
    headers = bearer(token)
    assert client.get("/api/wincc/points", headers=headers).status_code == 401
    assert client.get(API + "/latest", headers=headers).status_code == 403
    assert client.get(API + "/points", headers=headers).status_code == 200
    first = client.get(CLIENTS, headers=admin_h).json()[0]
    assert first["last_ip"] == "testclient" and first["last_used_at"]
    assert client.get(API + "/points", headers=headers).status_code == 200
    assert first == client.get(CLIENTS, headers=admin_h).json()[0]

    def denied(h):
        r = client.get(API + "/points", headers=h)
        assert r.status_code == 401 and r.json() == {"detail": "invalid token"}

    for h in ({}, admin_h, bearer("mwo_" + "X" * 43), {"Authorization": "Basic " + token}):
        denied(h)
    for change in (dict(enabled=False), dict(expires_at=1), dict(allowed_ips=["192.0.2.0/24"])):
        r = client.put(url, headers=admin_h, json=CLIENT | change)
        assert r.is_success and "token" not in r.json()
        denied(headers)
    assert wincc_out._ip_ok("192.0.2.5", ["192.0.2.0/24"])
    assert wincc_out._ip_ok("192.0.2.5", ["192.0.2.5"])
    client.put(url, headers=admin_h, json=CLIENT)
    response = client.post(url + "/rotate", headers=admin_h)
    assert response.headers["cache-control"] == "no-store"
    new = response.json()["token"]
    denied(headers)
    assert client.get(API + "/points", headers=bearer(new)).is_success
    assert client.delete(url, headers=admin_h).status_code == 204
    denied(bearer(new))
    assert token not in _audit() and new not in _audit()


def _audit():
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.entity.in_(["wincc_out_client", "wincc_out_push"])))
        return str([vars(r) for r in rows])


def test_validation_and_caps(client, admin_h, issue):
    for change in (dict(scopes=[]), dict(scopes=["edit"]), dict(allowed_ips=["::1"]), dict(allowed_ips=["bad"]),
                   dict(sources=["ABC"]), dict(point_ids=[False])):
        assert client.post(CLIENTS, headers=admin_h, json=CLIENT | change).status_code == 422
    for n in (4, 3601):
        assert client.post(PUSHES, headers=admin_h, json=PUSH | dict(interval_s=n)).status_code == 422
    for _ in range(20):
        issue()
        assert client.post(PUSHES, headers=admin_h, json=PUSH).is_success
    assert client.post(CLIENTS, headers=admin_h, json=CLIENT).status_code == 409
    assert client.post(PUSHES, headers=admin_h, json=PUSH).status_code == 409


def test_latest_and_cache(client, data, issue, monkeypatch):
    ids, raw, calls = data
    headers = bearer(issue()["token"])
    other = bearer(issue(point_ids=[ids[1]], all_points=False)["token"])
    status = client.get(API + "/status", headers=headers).json()
    assert [s["code"] for s in status["sources"]] == ["J"]
    assert status["sources"][0]["state"] == "online"
    rows = client.get(API + "/latest?source=J", headers=headers).json()
    assert [r["id"] for r in rows] == ids[:3]
    assert rows[0]["fresh"] and rows[0]["value"] == 0 and rows[0]["alarm"] == "hi"
    assert rows[1]["good"] and not rows[2]["good"]
    assert all(not r["fresh"] and r["value"] is None and r["alarm"] is None for r in rows[1:])
    assert client.get(API + "/latest", headers=other).json() == [rows[1]]
    assert len(calls) == 1
    for path in ("latest", "points", "history"):
        for pid in (ids[0], *ids[3:], 2147483647):
            r = client.get(f"{API}/{path}?points={pid}&start=0&end=1000", headers=other)
            assert r.status_code == 404, r.text
    for path in ("latest", "points"):
        r = client.get(f"{API}/{path}?format=csv", headers=headers)
        csv_rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
        assert csv_rows[0]["item_id"].startswith("'=") and csv_rows[0]["unit"] == "'@demo"
        if path == "points":
            assert csv_rows[0]["alias"].startswith("' ") and csv_rows[0]["name_en"].startswith("'\t")
    now = raw["J"]["sample_at"]
    monkeypatch.setattr(output, "millis", lambda: now + 16000)
    assert client.get(API + "/latest", headers=headers).json()[0]["value"] is None
    with SessionLocal.begin() as db:
        db.get(WinccSource, "J").enabled = False
    assert client.get(API + "/latest", headers=headers).json() == []
    assert client.get(API + "/status", headers=headers).json()["sources"] == []


def test_history_and_limits(client, data, issue):
    ids, _, _ = data
    h = bearer(issue()["token"])
    pid = ids[0]
    start = store.minute_of(millis() // 1000) - 180
    store.history().merge({start: {pid: {0: 0.0, 1: 4.0}}})
    params = dict(points=pid, start=start * 1000, end=start * 1000 + 4000, step=2)

    def read(**kw):
        return client.get(API + "/history", headers=h, params=params | kw)

    s = read().json()["series"][0]
    assert s["avg"] == [2, None] and s["min"] == [0, None] and s["max"] == [4, None]
    assert read(format="csv").content.decode("utf-8-sig").splitlines()[-1].endswith(",,,")
    assert read(end=params["start"] + 3001000).status_code == 422
    assert read(step=1001, end=params["start"] + 1001000000).status_code == 422
    assert read(points="1,2,3,4,5,6,7,8,9").status_code == 422
    with wincc_out._history_slot(), wincc_out._history_slot():
        r = read()
        assert r.status_code == 429 and r.headers["retry-after"] == "1"
    r = read()
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert client.get(API + "/points", headers=h).is_success


def test_rate_limits(client, issue):
    row = issue()
    h = bearer(row["token"])
    for _ in range(89):
        wincc_out._limit(wincc_out._requests, (hashlib.sha256(row["token"].encode()).hexdigest(), False), 90)
    assert client.get(API + "/points", headers=h).is_success
    assert client.get(API + "/events", headers=h).status_code == 429
    for _ in range(30):
        assert client.get(API + "/points").status_code == 401
    r = client.get(API + "/points")
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    for n in range(3000):
        wincc_out._limit(wincc_out._failures, str(n), 30)
    assert len(wincc_out._failures) <= 2048


def test_faults_and_events(client, data, issue):
    ids, _, _ = data
    with SessionLocal.begin() as db:
        for code in "JKLM":
            content = dict(source=code, at=900, text="DEMO", sev=1, acked=False, src="", cond="", cls="", typ="", area="")
            db.add(WinccAlarm(**content, key="a" * 16, since=900, started=900, packet_order=bytes(16),
                              version=source_version(db.get(WinccSource, code))))
            db.add(WinccAlarmLog(**content, kind="in", eid="a" * 16))
            db.add(WinccEvent(source=code, at=900, kind="offline"))
        for pid in ids[:4]:
            db.add(WinccEvent(source="J", at=901, kind="hi", point_id=pid))
    h = bearer(issue(sources=["J", "L", "M"], point_ids=[ids[0], ids[3]], all_points=False)["token"])
    for path in ("faults", "faults/history?from=900&to=901"):
        r = client.get(f"{API}/{path}", headers=h).json()
        assert [i["source"] for i in r["items"]] == ["J"]
    assert not client.get(API + "/faults/history?to=900", headers=h).json()["items"]
    unrestricted = bearer(issue(sources=[])["token"])
    assert {f["source"] for f in client.get(API + "/faults", headers=unrestricted).json()["items"]} == {"J", "K"}
    rows = client.get(API + "/events", headers=h).json()
    assert [(e["source"], e["point_id"]) for e in rows] == [("J", ids[0]), ("J", None)]


def test_push(client, admin_h, data, monkeypatch):
    ids, _, _ = data
    secret = "DEMO-secret"
    body = PUSH | dict(url="https://demo.invalid:8443/values?key=DEMO-extra", secret=secret)
    address = "192.168.0.2"
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (address, 8443))])
    requests = []

    async def receive(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(200)
        return httpx.Response(302, headers={"Location": "https://localhost/"}, content=b"DEMO-body")

    factory = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: factory(transport=httpx.MockTransport(receive), **kw))
    r = client.post(PUSHES, headers=admin_h, json=body)
    assert r.is_success and "secret" not in r.json() and r.json()["has_secret"] and not r.json()["enabled"]
    assert r.json()["url"] == body["url"]
    ident = r.json()["id"]
    url = f"{PUSHES}/{ident}"
    with SessionLocal() as db:
        stored = db.get(WinccOutPush, ident)
        assert secret not in stored.secret_enc and "DEMO-extra" not in stored.url_enc
    del body["secret"]
    assert client.put(url, headers=admin_h, json=body).json()["has_secret"]

    def send():
        return client.post(url + "/test", headers=admin_h).json()

    assert send() == dict(ok=True, error=None)
    req = requests[0]
    assert req.method == "POST" and req.url.host == address and req.headers["host"] == "demo.invalid:8443"
    assert req.extensions["sni_hostname"] == "demo.invalid"
    payload = json.loads(req.content)
    assert payload["schema"] == "mica-wincc-out/1" and payload["push_id"] == ident
    assert [v["id"] for v in payload["values"]] == ids[:3]
    stamp = req.headers["X-MICA-Timestamp"]
    assert stamp == str(payload["sent_at"])
    sig = hmac.new(secret.encode(), stamp.encode() + b"." + req.content, hashlib.sha256)
    assert req.headers["X-MICA-Signature"] == "sha256=" + sig.hexdigest()
    assert not client.put(url, headers=admin_h, json=body | dict(secret="")).json()["has_secret"]
    assert send() == dict(ok=False, error="redirect")
    assert len(requests) == 2 and "X-MICA-Signature" not in requests[1].headers
    row = client.get(PUSHES, headers=admin_h).json()[0]
    assert row["last_error"] == "redirect" and row["last_try_at"] and row["last_ok_at"]
    address = "127.0.0.1"
    assert send() == dict(ok=False, error="address") and len(requests) == 2
    assert client.delete(url, headers=admin_h).status_code == 204
    assert not any(s in _audit() for s in (secret, "DEMO-extra", "DEMO-body"))


def test_blocked_urls(client, admin_h, monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", ("169.254.0.2", 80))])
    for url in ["ftp://192.0.2.1", "http://user:pw@192.0.2.1", "http://localhost.", "http://127.1.2.3",
                "http://[::1]", "http://[::ffff:127.0.0.1]", "http://[fe80::1]", "http://0.0.0.0",
                "http://224.0.0.1", "https://demo.invalid", "https://[::]", "http://[ff02::1]"]:
        r = client.post(PUSHES, headers=admin_h, json=PUSH | dict(url=url))
        assert r.status_code == 422, url


def test_scheduler(client, admin_h, data, monkeypatch):
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.start(paused=True)
    try:
        push.start(scheduler)
        assert not scheduler.get_jobs()
        body = PUSH | dict(enabled=True)
        ident = client.post(PUSHES, headers=admin_h, json=body).json()["id"]
        assert len(scheduler.get_jobs()) == 1

        def fail(row, values, at):
            assert push.run(row.id) == "busy"
            return "timeout"

        monkeypatch.setattr(push, "send", fail)
        for delay in [10, 20, 40, 80, 160, 300, 300]:
            assert push.run(ident) == "timeout"
            assert scheduler.get_jobs()[0].trigger.interval.total_seconds() == delay
        monkeypatch.setattr(push, "send", lambda *_: None)
        assert push.run(ident) is None
        assert scheduler.get_jobs()[0].trigger.interval.total_seconds() == 5
        assert client.put(f"{PUSHES}/{ident}", headers=admin_h, json=PUSH).is_success
        assert not scheduler.get_jobs()
    finally:
        push.stop()
        scheduler.shutdown()


def test_push_deadline(client, admin_h, data, monkeypatch):
    async def slow(*args):
        await asyncio.sleep(2)
        return 200

    monkeypatch.setattr(push, "_post", slow)
    monkeypatch.setattr(push, "_TIMEOUT", 0.05)
    ident = client.post(PUSHES, headers=admin_h, json=PUSH).json()["id"]
    result = client.post(f"{PUSHES}/{ident}/test", headers=admin_h).json()
    assert result == dict(ok=False, error="timeout")
    assert client.get(PUSHES, headers=admin_h).json()[0]["last_error"] == "timeout"


def test_receiver_starts_alone():
    """接收服务是单独的进程，只从 receiver 进来：输出、推送模块不能和它循环引用。"""
    import subprocess
    import sys
    from pathlib import Path

    subprocess.run([sys.executable, "-c", "import app.wincc.receiver"], cwd=Path(__file__).parents[1], check=True, timeout=60)

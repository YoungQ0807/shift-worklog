import hashlib
import json
import queue
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import httpx
import pytest
from sqlalchemy import delete, select

from app import translation_service as service
from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, Role, WinccScreen, Translation
from app.wincc import texts

URL = "/api/wincc/texts"
SCREENS = "/api/wincc/screens"
EDIT = dict(zh=" 泵 ", sr=" Пумпа ", en=" Pump ")


@pytest.mark.parametrize("values, expected", [
    (("", None, " "), None), ((" 泵 ", "泵", "泵"), "泵"), (("", "", " Mill "), "Mill"),
    (("泵", "Pumpa", "Pump"), None), (("泵", "Pump", "Pump"), None),
    (("泵", "泵", "Pump"), "泵"), (("泵", "Pumpa", "1㐀"), "泵"),
    (("泵", "", "Pump"), "泵"), ((" ", " Čep ", "Plug"), "Čep"),
    (("", "Млин", ""), "Млин"), (("→ 123 P-01", "", ""), None), (("ab12čđ", "", ""), None),
    (("PUMP-101A", "", ""), None), (("PUMP-101A stopped", "", ""), "PUMP-101A stopped"),
    (("鿿", "", ""), "鿿"), (("一\n二", "", ""), None), (("字" * 201, "", ""), None),
])
def test_source(values, expected):
    assert texts.source(*values) == expected


@pytest.fixture
def api(client, admin_h):
    with SessionLocal.begin() as db:
        db.execute(delete(Translation))
    created = []

    def request(method="GET", path=URL, body=None, status=200):
        r = client.request(method, path, headers=admin_h, json=body)
        assert r.status_code == status, r.text
        if method == "POST" and path == SCREENS:
            created.append(r.json()["id"])
        if path == SCREENS + "/import" and not body["dry_run"]:
            created.extend(i["id"] for i in r.json()["results"])
        return r.json()

    yield request
    for sid in created:
        client.delete(f"{SCREENS}/{sid}", headers=admin_h)
    with SessionLocal.begin() as db:
        db.execute(delete(Translation))


@pytest.fixture
def model(monkeypatch):
    state = {"calls": [], "bad": {}}

    def answer(request):
        messages = json.loads(request.content)["messages"]
        assert "球磨机 | " in messages[0]["content"]
        items = json.loads(messages[-1]["content"])["items"]
        state["calls"].append([i["text"] for i in items])
        if state.get("down"):
            return httpx.Response(503)
        if "during" in state:
            state.pop("during")()
        rows = []
        for item in reversed(items):
            text = item["text"]
            change = state["bad"].get(text, {})
            if change is not None:
                rows.append(dict(id=item["id"], source_lang="zh", zh="copy", sr="Пумпа", en="Pump") | change)
        content = json.dumps({"items": rows})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(get_settings(), "deepseek_api_key", "test")
    monkeypatch.setattr(get_settings(), "translate_retries", 0)
    monkeypatch.setattr(service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(answer)))
    return state


def test_save_import_and_translate(api, model, monkeypatch):
    queued = []
    monkeypatch.setattr(service, "enqueue_translations", lambda: queued.append(api()["pending"]))
    label = dict(label_zh=" 泵 ", label_sr="泵", label_en="泵", extra="unchanged")
    layout = dict(items=[label, label], pipes=[dict(label_zh="矿浆")])
    a = api("POST", SCREENS, dict(name_zh="磨矿", data=layout))
    sid = a["id"]
    assert a["version"] == 1 and a["data"] == layout
    layout["items"].append(dict(label_zh="水"))
    b = api("PUT", f"{SCREENS}/{sid}", dict(data=layout, base_version=1))
    assert b["version"] == 2 and b["data"] == layout
    item = dict(name_en="Mill", data=layout, tags={})
    for dry in (True, False):
        api("POST", SCREENS + "/import", dict(items=[item, item], dry_run=dry))
        assert api()["pending"] == (4 if dry else 5)
    assert queued == [3, 4, 5] and not model["calls"]
    model["bad"]["Mill"] = dict(source_lang="en", zh="磨机", en="copy")
    service.translate_translations()
    result = api()
    assert result["ready"] and result["pending"] == 0
    rows = result["items"]
    assert [i["id"] for i in rows] == sorted(i["id"] for i in rows)
    assert len(rows) == 5 and {i["text"] for i in rows} == {"磨矿", "泵", "矿浆", "水", "Mill"}
    assert all(i["status"] == "done" and not i["manual"] for i in rows)
    assert all(i["sr"] == ("pulpa" if i["text"] == "矿浆" else "Pumpa") for i in rows)
    assert "矿浆" not in model["calls"][0]
    assert all(i["en"] == "Mill" if i["text"] == "Mill" else i["zh"] == i["text"] for i in rows)
    assert next(r for r in api(path=SCREENS) if r["id"] == sid) == b


def test_registration_rollback(api, monkeypatch):
    before = api(path=SCREENS)
    register = texts.register

    def fail(db, screens):
        register(db, screens)
        raise RuntimeError("rollback")

    monkeypatch.setattr(texts, "register", fail)
    monkeypatch.setattr(service, "enqueue_translations", lambda: pytest.fail("未提交不能排队"))
    with pytest.raises(RuntimeError, match="rollback"):
        api("POST", SCREENS, dict(name_zh="回滚", data={}))
    assert not api()["items"] and api(path=SCREENS) == before


def test_manual_during_request(api, model):
    api("POST", SCREENS, dict(name_zh="给矿泵", data={}))
    row = api()["items"][0]
    path = f'{URL}/{row["id"]}'
    for value in ("  ", "a\0b", "a" * 201, "Љ" * 101):
        api("PUT", path, EDIT | {"sr": value}, 422)
    assert api("PUT", URL + "/0", EDIT, 404)["detail"] == "wincc text not found"
    model["during"] = lambda: api("PUT", path, EDIT | {"en": "Feed pump"})
    service.translate_translations()
    assert api()["items"] == [row | dict(zh="泵", sr="Pumpa", en="Feed pump", manual=True, status="done")]
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).filter_by(entity="translation", entity_id=str(row["id"]), action="update"))


def test_bad_answers_and_retry(api, model, monkeypatch):
    monkeypatch.setattr(get_settings(), "translate_max_attempts", 2)
    model["bad"] = {"漏答": None, "外文": dict(sr="泵"), "英文": dict(en="泵"), "数字 1": dict(en="Pump 2", sr="Pumpa 1"),
                    "泵 P-4": dict(sr="Pumpa P-4", en="Pump Z-4"), "超长": dict(en="x" * 201), "空白": dict(sr=" ")}
    labels = [dict(label_zh=t) for t in [*model["bad"], "合格"]]
    api("POST", SCREENS, dict(data=dict(items=labels)))
    model["down"] = True
    service.translate_translations()
    with SessionLocal() as db:
        assert all(r.attempts == 0 for r in db.scalars(select(Translation)))
    model["down"] = False
    service.translate_translations()
    assert api()["pending"] == len(model["bad"])
    service.translate_translations()
    rows = {i["text"]: i for i in api()["items"]}
    assert rows["合格"]["status"] == "done"
    assert all(rows[t]["status"] == "failed" and not rows[t]["en"] for t in model["bad"])
    with SessionLocal.begin() as db:
        db.get(Translation, rows["外文"]["id"]).manual = True
    queued = []
    monkeypatch.setattr(service, "enqueue_translations", lambda: queued.append(True))
    assert api("POST", URL + "/retry") == {"queued": len(model["bad"]) - 1}
    assert queued == [True]
    with SessionLocal() as db:
        assert db.scalar(select(AuditLog).filter_by(entity="translation", action="retry"))
        assert db.get(Translation, rows["外文"]["id"]).status == "failed"
        assert all(r.attempts == 0 for r in db.scalars(select(Translation).filter_by(status="pending")))
    model["bad"] = {"数字 1": dict(sr="Pumpa 1", en="Pump 1"), "泵 P-4": dict(sr="Pumpa P-4", en="Pump P-4")}
    service.translate_translations()
    assert api()["pending"] == 0
    assert all(i["status"] == "done" for i in api()["items"] if not i["manual"])


def test_long_source_and_serbian(api, model, monkeypatch):
    monkeypatch.setattr(get_settings(), "translate_max_attempts", 1)
    model["bad"]["Млин"] = dict(source_lang="sr", zh="磨机", en="Mill")
    api("POST", SCREENS, dict(name_zh="长" * 201, data={"pipes": [{"label_sr": "Млин"}]}))
    service.translate_translations()
    assert model["calls"] == [["Млин"]]
    rows = {i["text"]: i for i in api()["items"]}
    assert rows["Млин"]["sr"] == "Mlin" and rows["Млин"]["status"] == "done"
    assert "长" * 201 not in rows


def test_queue_batches(api, model, monkeypatch):
    monkeypatch.setattr(service, "_threads", [True])
    monkeypatch.setattr(service, "_queue", queue.Queue())
    monkeypatch.setattr(service, "_translations_queued", False)
    labels = [dict(label_zh="球" * 80 + chr(0x4e00 + n)) for n in range(70)]
    api("POST", SCREENS, dict(data=dict(items=labels)))
    service.enqueue_translations()
    service._queue.put(("doc", 42))
    assert service._queue.get_nowait() == ("translations", 0)
    service.translate_translations()
    assert service._queue.get_nowait() == ("doc", 42)
    while not service._queue.empty():
        kind, after = service._queue.get_nowait()
        assert kind == "translations"
        service.translate_translations(after)
    assert [len(batch) for batch in model["calls"]] == [30, 30, 10]
    assert api()["pending"] == 0


def test_backfill_and_concurrent_registration(api):
    screen = WinccScreen(name_zh="旧画面", data={"pipes": [{"label_sr": "Voda"}]}, version=9)
    with SessionLocal.begin() as db:
        db.add(screen)
    try:
        assert not api()["ready"] and not api()["items"]
        texts.backfill()
        texts.backfill()
        with SessionLocal() as db:
            row = db.get(WinccScreen, screen.id)
            assert row.version == 9 and row.data == screen.data
        assert {"旧画面", "Voda"} <= {i["text"] for i in api()["items"]}
    finally:
        api("DELETE", f"{SCREENS}/{screen.id}")

    barrier = Barrier(4)

    def save(_):
        with SessionLocal.begin() as db:
            barrier.wait(timeout=10)
            texts.register(db, [WinccScreen(name_zh="并发登记", data={})])

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, range(4)))
    with SessionLocal() as db:
        assert db.scalars(select(Translation).filter_by(text="并发登记")).one().key == hashlib.sha256("并发登记".encode()).hexdigest()


def test_permissions(client, leader_h):
    assert client.get(URL, headers=leader_h).status_code == 403
    with SessionLocal() as db:
        role = db.scalar(select(Role).filter_by(code="leader"))
        old = role.permissions
        try:
            role.permissions = old | {"wincc.view": "all"}
            db.commit()
            assert client.get(URL, headers=leader_h).status_code == 200
            assert client.put(URL + "/1", headers=leader_h, json=EDIT).status_code == 403
            assert client.post(URL + "/retry", headers=leader_h).status_code == 403
        finally:
            role.permissions = old
            db.commit()

"""统一的飞书机器人设置与原有两个入口、三条发送路径共用同一份数据。"""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Event, get_ident

import httpx
import pytest
from alembic import command
from sqlalchemy import select, text

from app import feishu, migrate, report_schedule, secretbox, translation_service
from app.db import SessionLocal, make_engine
from app.models import AiReport, AppSetting, AuditLog, WinccBot, WinccPoint, WinccReport, WinccSource
from app.wincc import reports, store

BOTS = "/api/feishu/bots"
OLD = "/api/wincc/bots"
SHARED = "/api/analysis/feishu"
SCHEDULE = "/api/analysis/schedule"
SETTINGS = "/api/wincc/settings"
HOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/DEMO_private_token_1234"
SECRET = "DEMO_signing_secret"
BODY = dict(name="一组", enabled=True, lang="en", topics=["daily"], kinds=[], sources=[])


@pytest.fixture
def api(rollback_case, client, admin_h):
    def request(method="GET", url=BOTS, body=None, status=200):
        r = client.request(method, url, headers=admin_h, json=body)
        assert r.status_code == status, r.text
        assert "private_token" not in r.text and SECRET not in r.text
        if r.content:
            return r.json()

    return request


def add(api, **fields):
    return api("POST", BOTS, BODY | dict(rev=api()["rev"], url=HOOK) | fields, 201)["items"][-1]


def test_admin_only(client, leader_h):
    for method, path in [("GET", ""), ("POST", ""), ("PUT", "/0"), ("DELETE", "/0?rev=0"), ("POST", "/0/test")]:
        r = client.request(method, BOTS + path, headers=leader_h, json=BODY | dict(rev=0, url=HOOK))
        assert r.status_code == 403


def test_crud_and_legacy_replace(api, monkeypatch):
    before = api()
    assert before["max"] == 10 and before["items"] == []
    assert not any(before["active"].values())
    topics = ["daily", "monthly"]
    bot = add(api, topics=topics, secret=SECRET)
    assert bot["url_hint"] == "…1234" and bot["has_secret"] and bot["last"] is None
    assert not bot["shared"] and api("GET", SCHEDULE)["feishu_others"] == 1
    url = f"{BOTS}/{bot['id']}"
    stale = BODY | dict(rev=before["rev"])
    assert api("PUT", url, stale, 409)["detail"] == "feishu bots were changed by someone else"
    api("DELETE", url + "?rev=" + str(before["rev"]), status=409)
    old = api("GET", OLD)
    assert old["items"][0].pop("topics") == topics
    old["items"][0]["name"] = "改名"
    api("PUT", OLD, old)
    current = api()
    assert current["rev"] == before["rev"] + 2
    assert current["items"] == [bot | dict(name="改名")]
    off = BODY | dict(rev=current["rev"], enabled=False, url=None, secret=None)
    updated = api("PUT", url, off)
    assert not updated["items"][0]["enabled"] and api("GET", SCHEDULE)["feishu_others"] == 0
    calls = []
    monkeypatch.setattr(feishu, "post_message", lambda *a: calls.append(a))
    assert api("POST", url + "/test") == {"ok": True}
    assert calls[0][:2] == (HOOK, SECRET) and "test message" in str(calls[0])
    assert api()["items"][0]["last"]["ok"] and api()["rev"] == updated["rev"]
    new = api("PUT", url, BODY | dict(rev=updated["rev"], secret="", url=HOOK + "abcd"))
    assert not new["items"][0]["has_secret"] and new["items"][0]["url_hint"] == "…abcd"
    api("POST", f"{OLD}/{bot['id']}/test")
    assert calls[-1][:2] == (HOOK + "abcd", None)
    assert api("DELETE", url + "?rev=" + str(new["rev"]))["items"] == []
    assert api("POST", url + "/test", status=404)["detail"] == "feishu bot not found"
    with SessionLocal() as db:
        for row in db.scalars(select(AuditLog).where(AuditLog.entity == "wincc_bot")):
            assert "private_token" not in str(vars(row)) and SECRET not in str(vars(row))


def test_input_and_capacity(api):
    data = BODY | dict(rev=api()["rev"], url=HOOK)
    for change, reason in [
        (dict(url=""), "invalid feishu webhook"),
        (dict(url=None), "invalid feishu webhook"),
        (dict(secret=SECRET * 20), "invalid feishu webhook"),
        (dict(url="https://example.org"), "invalid feishu webhook"),
        (dict(topics=[]), "feishu bot has nothing to send"),
        (dict(sources=["?"]), "invalid feishu bot sources"),
    ]:
        assert api("POST", BOTS, data | change, 422)["detail"] == reason
    for change in [dict(kinds=["other"]), dict(topics=["other"]), dict(topics=["daily"] * 2), dict(name=" ")]:
        api("POST", BOTS, data | change, 422)
    assert api()["rev"] == data["rev"]
    api("PUT", SHARED, dict(url=HOOK))
    for i in range(10):
        add(api, name=str(i))
    assert len(api()["items"]) == 11
    assert api("POST", BOTS, data | dict(rev=api()["rev"]), 422)["detail"] == "too many feishu bots"


def test_shared_defaults_alarm_switch_and_revisions(api, monkeypatch):
    start = api()["rev"]
    api("PUT", SHARED, dict(url=HOOK, secret=SECRET))
    initial = api()
    assert initial["rev"] == start + 1
    assert initial["items"] == [dict(
        id=0, shared=True, name=None, enabled=True, lang="zh", topics=["daily", "weekly", "monthly", "wincc_report"],
        kinds=[], sources=[], url_hint="…1234", has_secret=True, last=None,
    )]
    settings = api("GET", SETTINGS)
    settings = api("PUT", SETTINGS, settings | dict(alarm_days=settings["alarm_days"] + 1))
    assert api()["rev"] == initial["rev"]
    changed = api("PUT", SETTINGS, settings | dict(alarm_feishu=True, alarm_lang="sr"))
    assert api()["items"][0]["kinds"] == ["limit", "offline", "disk"]
    assert api()["rev"] == start + 2
    url = BOTS + "/0"
    api("PUT", url, BODY | dict(rev=initial["rev"]), 409)
    api("PUT", url, BODY | dict(rev=api()["rev"], url=""), 422)
    api("PUT", url, BODY | dict(rev=api()["rev"], kinds=["offline"]))
    api("PUT", SETTINGS, changed, 409)
    assert api("GET", SETTINGS)["alarm_lang"] == "en"
    api("PUT", url, BODY | dict(rev=api()["rev"], enabled=False))
    off = api("GET", SETTINGS)
    assert not off["alarm_feishu"] and api()["items"][0]["kinds"] == []
    api("PUT", SETTINGS, off | dict(alarm_feishu=True))
    api("PUT", SHARED, dict(url=HOOK + "abcd"))
    shared = api()["items"][0]
    assert shared["kinds"] == ["offline"] and not shared["enabled"] and shared["topics"] == ["daily"]
    assert shared["has_secret"] and shared["url_hint"] == "…abcd"
    monkeypatch.setattr(feishu, "post_message", lambda *a: None)
    api("POST", SHARED + "/test", {}, 204)
    result = api()
    assert result["items"][0]["last"]["ok"]
    assert api("DELETE", url + "?rev=" + str(result["rev"]))["items"] == []
    assert api("GET", SETTINGS)["alarm_feishu"]
    api("PUT", SHARED, dict(url=HOOK))
    restored = api()["items"][0]
    assert restored["name"] is None and restored["enabled"] and restored["last"] is None
    assert not restored["has_secret"] and len(restored["topics"]) == 4


def test_report_targets_and_results(api, monkeypatch):
    api("PUT", SHARED, dict(url=HOOK, secret=SECRET))
    add(api, name="周报群", topics=["weekly"])
    add(api, name="日报群", url=HOOK + "good")
    add(api, name="停用", enabled=False)
    calls = []

    def post(url, *args):
        calls.append(url)
        if url == HOOK:
            raise feishu.FeishuError(f"{HOOK} {SECRET}")

    monkeypatch.setattr(feishu, "post_message", post)
    with SessionLocal() as db:
        day = date(2026, 1, 1)
        rep = AiReport(kind="daily", start=day, end=day, lang="zh", status="done", report_json={"summary": "OK"})
        db.add(rep)
        db.commit()
        report_schedule.after_run(db, rep)
        assert not calls and rep.feishu_status is None
        # 自动发送关着，管理员仍可从历史报告手动重发。
        result = api("POST", f"/api/analysis/{rep.id}/feishu")
        assert "共用机器人" in result["feishu_status"]
        assert sorted(calls) == [HOOK, HOOK + "good"]
        calls.clear()
        report_schedule.save(db, dict(daily=dict(feishu=True, enabled=True), weekly=dict(feishu=True)))
        db.commit()
        report_schedule.after_run(db, rep)
        db.commit()
        assert sorted(calls) == [HOOK, HOOK + "good"]
        assert "共用机器人" in rep.feishu_status and len(rep.feishu_status) <= 300
        assert "private_token" not in rep.feishu_status and SECRET not in rep.feishu_status
    data = api()
    assert data["active"] == dict(daily=True, weekly=False, monthly=False, wincc_report=False)
    bad, weekly, good, off = data["items"]
    assert not bad["last"]["ok"] and bad["last"]["error"] and bad["last"]["at"]
    assert good["last"]["ok"] and good["last"]["error"] is None
    assert weekly["last"] is None and off["last"] is None
    url = f"/api/analysis/{rep.id}/feishu"
    monkeypatch.setattr(feishu, "post_message", lambda url, *args: calls.append(url))
    assert api("POST", url)["feishu_status"] == "sent"
    assert sorted(calls) == [HOOK] * 2 + [HOOK + "good"] * 2
    api("PUT", SHARED, dict(url=""))
    api("DELETE", f"{BOTS}/{good['id']}?rev={api()['rev']}")
    assert api("POST", url)["feishu_status"] == "not configured"


def test_manual_analysis_targets(api, monkeypatch):
    calls = []
    monkeypatch.setattr(feishu, "post_message", lambda url, *a: calls.append(url))
    with SessionLocal.begin() as db:
        day = date(2026, 1, 1)
        rep = AiReport(kind="manual", start=day, end=day, lang="en", status="done", report_json={"summary": "OK"})
        db.add(rep)
    send = f"/api/analysis/{rep.id}/feishu"
    add(api, topics=["wincc_report"])
    add(api, topics=["daily"], enabled=False)
    assert api("POST", send)["feishu_status"] == "not configured"
    add(api, topics=["weekly", "daily"], url=HOOK + "1")
    add(api, topics=["monthly"], url=HOOK + "2")
    assert api("POST", send)["feishu_status"] == "sent"
    assert sorted(calls) == [HOOK + "1", HOOK + "2"]
    calls.clear()
    api("PUT", SHARED, dict(url=HOOK))
    body = BODY | dict(topics=["wincc_report"])
    api("PUT", BOTS + "/0", body | dict(rev=api()["rev"]))
    assert api("POST", send)["feishu_status"] == "sent"
    assert calls == [HOOK]
    calls.clear()
    api("PUT", BOTS + "/0", body | dict(rev=api()["rev"], enabled=False))
    assert api("POST", send)["feishu_status"] == "sent"
    assert sorted(calls) == [HOOK + "1", HOOK + "2"]


def test_parallel_delivery_keeps_order_and_serializes_writes(api, monkeypatch):
    api("PUT", SHARED, dict(url=HOOK))
    other = add(api, name="B", url=HOOK + "2")
    with SessionLocal() as db:
        bots = feishu.targets(db, "daily")
    caller = get_ident()
    second_done = Event()
    writes, sent = [], []
    record = feishu.record_result

    def save(bot_id, error):
        writes.append((bot_id, get_ident()))
        record(bot_id, error)
        if bot_id == other["id"]:
            second_done.set()

    def fail(config):
        if config[0] == HOOK and not second_done.wait(3):
            return  # 串行发送会超时，下面的失败名单和写入顺序都会不符
        raise feishu.FeishuError(SECRET)

    monkeypatch.setattr(feishu, "record_result", save)
    assert feishu.broadcast(bots, fail, "sr") == [("Zajednički bot", "delivery failed"), ("B", "delivery failed")]
    assert writes == [(other["id"], caller), (0, caller)]
    assert all(not b["last"]["ok"] for b in api()["items"])
    assert feishu.broadcast(bots[:1], lambda c: sent.append(get_ident())) == []
    assert sent == [caller]


@pytest.mark.parametrize("code, reason", [
    (19021, "sign match fail"), (19024, "keywords not found"), (19001, "invalid token"),
    (19022, "ip not allowed"), (11232, "delivery failed"), (9499, "delivery failed"),
])
def test_error_code_only(monkeypatch, code, reason):
    reply = dict(code=code, msg=f"Key Words Not Found {HOOK} {SECRET}")
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=reply))
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=transport))
    with pytest.raises(feishu.FeishuError) as exc:
        feishu.post_message(HOOK, SECRET, "test", [])
    assert str(exc.value) == f"feishu 200 code={code}: {reason}"


def test_decrypt_failure(api, monkeypatch):
    api("PUT", SHARED, dict(url=HOOK, secret=SECRET))
    other = add(api, secret=SECRET)
    with SessionLocal.begin() as db:
        row = db.get(AppSetting, feishu.KEY)
        row.value = row.value | dict(url_enc="bad")
        db.get(WinccBot, other["id"]).secret_enc = "bad"
    monkeypatch.setattr(feishu, "post_message", lambda *a: pytest.fail("解不开不能发"))
    for item in api()["items"]:
        assert item["url_hint"] is None
        api("POST", f"{BOTS}/{item['id']}/test", status=502)
    assert all("decrypt" in b["last"]["error"] for b in api()["items"])


def test_upstream_echo_and_legacy_test(api, monkeypatch):
    other = add(api, secret=SECRET)
    response = dict(code=19021, msg=f"{HOOK} {SECRET}")
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=response))
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=transport))
    api("POST", f"{OLD}/{other['id']}/test", status=502)
    assert "19021" in api()["items"][0]["last"]["error"]
    response["code"] = SECRET
    assert api("POST", f"{BOTS}/{other['id']}/test", status=502)["detail"].startswith("feishu: ")
    assert not api()["items"][0]["last"]["ok"]


def test_wincc_partial_and_one_summary(api, monkeypatch):
    def ready():
        return api("GET", "/api/wincc/meta")["feishu_ready"]

    add(api, name="停用群", enabled=False, topics=["wincc_report"])
    add(api, name="只收日报")
    assert not ready()
    for name, suffix in [("甲", "bad1"), ("乙", "good"), ("丙", "bad2")]:
        add(api, name=name, url=HOOK + suffix, topics=["wincc_report"])
    assert ready()
    with SessionLocal.begin() as db:
        p = WinccPoint(source="Z", item_id="DEMO_READ", kind="number")
        db.add(p)
        db.flush()
        report = WinccReport(name="测试", kind="daily", time="00:00", lang="en",
                             enabled=True, feishu=True, ai=True, point_ids=[p.id])
        db.add(report)
    assert api()["active"]["wincc_report"]
    summaries, calls = [], []

    def summarize(*args):
        summaries.append(args)
        return ["总结"], True

    def post(url, secret, title, lines):
        calls.append((url, lines))
        if "bad" in url:
            raise RuntimeError(url)

    monkeypatch.setattr(reports, "ai_input", lambda *a: ({}, {"P1": "测试"}))
    monkeypatch.setattr(reports.ai, "scheduled", summarize)
    monkeypatch.setattr(feishu, "post_message", post)
    send = f"/api/wincc/reports/{report.id}/send"
    assert api("POST", send, status=502)["detail"] == "feishu: some bots failed: 甲, 丙"
    assert len(summaries) == 1 and len(calls) == 3
    assert all("总结" in str(lines) for _, lines in calls)
    assert [b["last"]["ok"] for b in api()["items"][2:]] == [False, True, False]
    with SessionLocal() as db:
        row = db.scalar(select(AuditLog).where(AuditLog.entity == "wincc_report").order_by(AuditLog.id.desc()))
        assert json.loads(row.new_value)["result"] == "partial"
    api("PUT", SHARED, dict(url=HOOK + "bad"))
    assert api("POST", send, status=502)["detail"] == "feishu: some bots failed: Shared bot, 甲, 丙"
    monkeypatch.setattr(reports, "_post", lambda *a: post("bad", None, "", []))
    assert api("POST", send, status=502)["detail"] == "feishu: delivery failed"


def test_shared_alarm_filter_and_delivery_worker(api, monkeypatch):
    with SessionLocal.begin() as db:
        db.add(WinccSource(code="Z", name="来源甲", allowed_ip=""))
    api("PUT", SHARED, dict(url=HOOK))
    body = BODY | dict(rev=api()["rev"], topics=[], kinds=["offline"], sources=["Z"])
    data = api("PUT", BOTS + "/0", body)
    assert dict(code="Z", name="来源甲") in data["sources"]
    with SessionLocal() as db:
        cfg = store.settings(db)
    events = [dict(kind="online", source="Z"), dict(kind="offline", source="Y"),
              dict(kind="disk", source="MICA"), dict(kind="normal", source="Z")]
    calls = []
    monkeypatch.setattr(feishu, "post_message", lambda *a: calls.append(a))
    with ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(reports, "ALARM_POOL", pool)
        reports.notify(events, cfg)
    assert len(calls) == 1 and calls[0][-1] == [[dict(tag="text", text="来源甲 · Connection restored")]]
    assert api()["items"][0]["last"]["ok"]
    api("PUT", BOTS + "/0", body | dict(rev=data["rev"], enabled=False))
    monkeypatch.setattr(reports, "_enqueue", lambda *a: pytest.fail("停用后不应入队"))
    reports.notify(events, cfg)


def test_result_write_failure_does_not_break_delivery(api, monkeypatch):
    bot = add(api)
    calls = []

    def broken(*a):
        raise RuntimeError("unavailable")

    monkeypatch.setattr(feishu, "record_result", broken)
    monkeypatch.setattr(feishu, "post_message", lambda *a: calls.append(a))
    assert api("POST", f"{BOTS}/{bot['id']}/test") == {"ok": True}
    assert len(calls) == 1


def test_upgrade_and_legacy_inserts(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/migration.db")
    cfg = migrate.alembic_config()
    insert = text(
        "INSERT INTO wincc_bots (name, url_enc, enabled, lang, sources, kinds) "
        """VALUES (:name, :url, true, 'zh', '[]', '["offline"]')"""
    )
    url = secretbox.encrypt(HOOK)
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "0091")
        conn.execute(insert, dict(name="旧机器人", url=url))
        conn.execute(AppSetting.__table__.insert(), dict(key=feishu.KEY, value=dict(url_enc=url)))
        command.upgrade(cfg, "0092")
        conn.execute(insert, dict(name="退回旧程序后新增", url=url))
    migrate.upgrade(engine)
    with SessionLocal(bind=engine) as db:
        rows = db.scalars(select(WinccBot)).all()
        assert len(rows) == 2
        assert all(r.topics == [] and r.kinds == ["offline"] and r.last_at is None for r in rows)
        assert all([b.id for b in feishu.targets(db, topic)] == [0] for topic in feishu.TOPICS)
        assert feishu.config(db) == (HOOK, None)
    with engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.downgrade(cfg, "0091")
        assert conn.scalar(text("SELECT count(*) FROM wincc_bots WHERE url_enc=:url"), dict(url=url)) == 2
    engine.dispose()


def test_only_shared_bot_can_have_no_name(api):
    api("PUT", SHARED, dict(url=HOOK))
    body = BODY | dict(name=None, enabled=False)
    assert api("PUT", BOTS + "/0", body | dict(rev=api()["rev"]))["items"][0]["name"] is None
    api("POST", BOTS, body | dict(rev=api()["rev"], url=HOOK), 422)

"""维修经验卡。所有接口写入（含操作记录）都跟随测试外层事务回滚。"""
import json
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import experience as exp, translation_service as ts, translator
from app.db import SessionLocal, engine
from app.models import AppSetting, AuditLog, ExperienceCard as Card, Role, Task, TaskLog, Team, User, Worker, utcnow
from .test_equipment_stats import eq, task

URL = "/api/experience-cards"


@pytest.fixture
def case(client, admin_h, leader_h, monkeypatch):
    with engine.connect() as conn:
        tx = conn.begin()
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN")
        monkeypatch.setitem(SessionLocal.kw, "bind", conn)
        monkeypatch.setitem(SessionLocal.kw, "join_transaction_mode", "create_savepoint")
        monkeypatch.setattr(exp, "_cursor", None)
        monkeypatch.setattr(exp, "enqueue", lambda ident: None)
        try:
            with SessionLocal.begin() as db:
                db.get(AppSetting, exp.SINCE).value = utcnow().isoformat()
            eid = eq(client, admin_h, "CARD-" + uuid4().hex, "水泵")
            t = task(client, leader_h, eid, "fault", "P-12 停机", status="done")
            yield eid, t["id"]
        finally:
            tx.rollback()


def fake_ai(monkeypatch, call):
    monkeypatch.setattr(exp.llm_config, "current", lambda: SimpleNamespace(configured=True))
    monkeypatch.setattr(exp.analysis, "call_model", call)


def answer():
    return {k: dict(zh="P-12 停机", sr="P-12 стоји", en="P-12 stopped", refs=[1]) for k in exp.FIELDS}


def test_validate():
    data = {"materials": [{"text": "P-12 停机 PERSON_01"}]}
    def check(obj):
        return exp.validate(json.dumps(obj), data, [{"id": 3}])[0]

    assert check(answer())["action"]["sr"] == "P-12 stoji"
    for lang in exp.LANGS:
        for bad in ("P-13", "P-1", "12", "12.0", "PERSON_01", "Q-12", "7", "P-12A"):
            obj = answer()
            obj["result"][lang] = bad
            assert set(check(obj)) == set(exp.FIELDS) - {"result"}
    for refs in ([], [0], [1, 999], [-1]):
        obj = answer()
        obj["cause"]["refs"] = refs
        assert "cause" not in check(obj)
    for bad in ([], None, {}, answer() | {"extra": {}}, answer() | {"cause": []}):
        with pytest.raises(ValueError):
            check(bad)
    for patch in ({"refs": [True]}, {"refs": "1"}, {"extra": 1}, {"zh": []}, {"en": "a"*2001}, {"sr": "\0"}):
        obj = answer()
        obj["action"].update(patch)
        with pytest.raises(ValueError):
            check(obj)


def test_manual(client, admin_h, leader_h, case, monkeypatch):
    eid, tid = case
    def detail():
        return client.get(URL, params=dict(task_id=tid), headers=leader_h).json()
    assert detail()["can_draft"][0]["id"] == eid
    payload = dict(task_id=tid, equipment_id=eid)
    c = client.post(URL, json=payload, headers=leader_h).json()
    assert c["status"] == "draft" and c["done_at"].endswith("Z")
    assert not detail()["can_draft"]
    assert client.post(URL, json=payload, headers=leader_h).status_code == 409
    url = f"{URL}/{c['id']}"
    def put(action, rev, **kw):
        return client.put(url, headers=leader_h, json=dict(action=action, rev=rev, **kw))
    assert put("confirm", 1).json()["detail"] == "experience card is empty"
    assert put("save", 1, lang="en", fields={"cause": "a"*2001}).status_code == 422
    assert put("dismiss", 1).json()["status"] == "dismissed"
    assert detail()["items"][0]["status"] == "dismissed"
    assert put("restore", 2).json()["status"] == "draft"
    assert put("save", 1).status_code == 409
    c = put("confirm", 3, lang="sr", fields=dict(action="Рад", cause="Квар")).json()
    assert c["fields"]["action"] == dict(zh=None, sr="Rad", en=None)
    assert c["edited"] and c["translation_status"] == "pending" and c["confirmed_by_name"]
    assert client.post(url + "/redraft", headers=leader_h, json={"rev": 4}).status_code == 400
    monkeypatch.setattr(ts, "translate_text", lambda s: translator.Translation("sr", "处理", "不可覆盖", "work"))
    ts.translate_experience(c["id"])
    c = put("save", 4, lang="en", fields=dict(action="work", cause="failure")).json()
    assert c["status"] == "confirmed" and c["fields"]["action"]["sr"] == "Rad"
    assert c["fields"]["cause"]["sr"] is None
    assert client.get(URL + "/pending", headers=leader_h).json()["count"] == 0
    other = task(client, leader_h, eid, "other")
    assert client.get(URL, params=dict(task_id=other["id"]), headers=leader_h).json()["related"][0]["id"] == c["id"]
    assert client.post(f"/api/tasks/{tid}/status", headers=admin_h, json={"status": "in_progress"}).is_success
    reopened = detail()["items"][0]
    assert reopened["reopened"] and reopened["status"] == "draft" and not reopened["can_confirm"]
    assert put("confirm", reopened["rev"]).json()["detail"] == "task is not done"
    with SessionLocal() as db:
        team = db.scalar(select(Team.id).where(Team.code == "T2"))
    new = client.post("/api/handover", headers=admin_h, json={"task_ids": [tid], "to_team_id": team}).json()[0]
    assert client.post(f"/api/tasks/{new['id']}/status", headers=admin_h, json={"status": "done"}).is_success
    moved = detail()["items"][0]
    assert moved["last_task_id"] == new["id"] and moved["team_id"] == team
    assert moved["fields"] == c["fields"]
    assert client.get(URL + "/pending", headers=admin_h).json()["count"] == 1
    again = client.put(url, headers=admin_h, json=dict(action="confirm", rev=moved["rev"])).json()
    assert not again["reopened"] and again["status"] == "confirmed"


def test_scan(client, case, monkeypatch, leader_h, admin_h):
    _, tid = case
    with SessionLocal.begin() as db:
        name = "张伟"
        db.scalar(select(Worker).limit(1)).name = name
    r = client.post(f"/api/tasks/{tid}/logs", headers=admin_h, json={"content": name + " 更换轴承", "lang": "zh"})
    assert r.is_success
    now = utcnow()
    with SessionLocal.begin() as db:
        db.get(TaskLog, r.json()["id"]).created_at = now + timedelta(minutes=2)
    calls = []
    def model(messages, parse, attempts, feature):
        calls.append(messages)
        assert attempts == 1
        assert feature == "experience"
        return parse(json.dumps(answer())), {}, "mock"
    fake_ai(monkeypatch, model)
    assert exp.run_due(now + exp.QUIET) == 0
    assert exp.run_due(now + timedelta(minutes=8)) == 1
    assert exp.run_due(now + timedelta(minutes=9)) == 0
    prompt = calls[0][1]["content"]
    assert "PERSON_" in prompt and name not in prompt and "更换轴承" in prompt
    c = client.get(URL + "/pending?limit=1", headers=leader_h).json()["items"][0]
    assert c["fields"]["cause"]["sr"] == "P-12 stoji"
    assert c["evidence"]["cause"][0]["type"] == "content"
    with SessionLocal.begin() as db:
        card = db.get(Card, c["id"])
        assert card.field_langs == dict.fromkeys(card.fields, card.source_lang)
        role = db.scalar(select(Role).where(Role.code == "leader"))
        role.permissions = role.permissions | {exp.PERM: "none"}
    assert client.get(URL + "/pending", headers=leader_h).json() == dict(count=0, items=[])
    assert client.put(f"{URL}/{c['id']}", headers=leader_h, json=dict(action="confirm", rev=1)).status_code == 403


def test_fail_retry_and_race(client, case, monkeypatch, admin_h):
    eid, tid = case
    def fail(*args, **kwargs):
        raise ValueError("模型失败")
    fake_ai(monkeypatch, fail)
    c = client.post(URL, headers=admin_h, json=dict(task_id=tid, equipment_id=eid)).json()
    assert c["status"] == "queued"
    now = utcnow()
    for minute in (0, 1, 5, 10):
        assert exp.run_due(now + timedelta(minutes=minute)) == int(minute != 1)
    url = f"{URL}/{c['id']}"
    with SessionLocal() as db:
        card = db.get(Card, c["id"])
        assert card.status == "failed" and card.attempts == 3
    c = client.post(url + "/redraft", headers=admin_h, json={"rev": 1}).json()
    def race(messages, parse, attempts, feature):
        r = client.put(url, headers=admin_h, json=dict(action="save", rev=c["rev"], lang="zh", fields=dict(action="人工")))
        assert r.is_success
        return parse(json.dumps(answer())), {}, "mock"
    monkeypatch.setattr(ts, "enqueue_experience", lambda ident: None)
    fake_ai(monkeypatch, race)
    exp.run_due()
    with SessionLocal() as db:
        card = db.get(Card, c["id"])
        assert card.fields["action"]["zh"] == "人工" and card.status == "draft"


def test_switch(client, case, monkeypatch, admin_h, leader_h):
    eid, _ = case
    url = URL + "/settings"
    assert client.get(url, headers=leader_h).status_code == 403
    assert client.get(url, headers=admin_h).json() == dict(enabled=True, configured=False)
    assert client.put(url, headers=admin_h, json={"enabled": False}).is_success
    new = task(client, leader_h, eid, "fault", status="done")
    fake_ai(monkeypatch, None)
    assert exp.run_due(utcnow()+exp.QUIET) == 0
    assert client.put(url, headers=admin_h, json={"enabled": True}).is_success
    assert exp.run_due(utcnow()+exp.QUIET) == 0
    assert client.post(URL, headers=leader_h, json=dict(task_id=new["id"], equipment_id=eid)).json()["status"] == "queued"


def test_related_and_visibility(client, case, leader_h, admin_h):
    from app import permissions
    from .test_equipment_parts import part

    eid, tid = case
    pump = part(client, admin_h, eid, {"zh": "轴承"})["id"]
    with SessionLocal.begin() as db:
        role = db.scalar(select(Role).where(Role.code == "leader"))
        role.permissions = role.permissions | {"task.view": "team"}
        w = permissions.who(db, db.scalar(select(User).where(User.username == "t1_leader1")))
        other = db.scalar(select(Team.id).where(Team.id.not_in(w.group)))
    def devices(tid, result="fixed"):
        r = client.put(f"/api/tasks/{tid}/devices", headers=admin_h,
                       json={"devices": [dict(equipment_id=eid, result=result, part_id=pump)]})
        assert r.is_success
    devices(tid)
    prev = []
    for i in range(6):
        t = task(client, admin_h, eid, "fault", team_id=other, team_chosen=True, status="done")
        prev.append(t["id"])
        with SessionLocal.begin() as db:
            db.add(Card(task_id=t["id"], last_task_id=t["id"], equipment_id=eid, status="confirmed",
                        fields={"cause": {"zh": "原因"}}, field_langs={"cause": "zh"},
                        evidence={"cause": [{"type": "content", "id": t["id"]}]}))
    devices(prev[0])
    assert client.get(URL, headers=leader_h, params={"task_id": prev[0]}).status_code == 403
    cards = client.get(URL, headers=leader_h, params={"task_id": tid}).json()["related"]
    assert [c["task_id"] for c in cards] == [prev[0], *prev[:1:-1]]
    assert all(not c["can_open"] and not c["can_confirm"] and not any(c["evidence"].values()) for c in cards)
    assert cards[0]["fields"]["cause"]["zh"] == "原因"
    devices(prev[0], "normal")
    cards = client.get(URL, headers=leader_h, params={"task_id": tid}).json()["related"]
    assert [c["task_id"] for c in cards] == prev[:0:-1]


def test_offline_reopen_and_discard(client, case, monkeypatch, admin_h):
    _, tid = case
    def status(value, **kw):
        resp = client.post(f"/api/tasks/{tid}/status", headers=admin_h, json=dict(status=value, **kw))
        assert resp.is_success, resp.text

    with SessionLocal.begin() as db:
        db.get(Task, tid).created_at = utcnow() - timedelta(days=2)
    status("in_progress")
    with SessionLocal() as db:
        assert db.get(Task, tid).experience_at is None
    # 离线完成按到达时间等五分钟，即使原任务很早就已录入。
    status("done", at=(utcnow() - timedelta(hours=1)).isoformat())
    calls = []
    def model(messages, parse, attempts, feature):
        calls.append(1)
        return parse(json.dumps(answer())), {}, "mock"
    fake_ai(monkeypatch, model)
    monkeypatch.setattr(ts, "enqueue", lambda tid: None)
    assert exp.run_due(utcnow() + timedelta(minutes=4)) == 0
    assert exp.run_due(utcnow() + exp.QUIET) == 1
    status("in_progress")
    assert not client.get(URL + "/pending", headers=admin_h).json()["count"]
    with SessionLocal() as db:
        assert not db.scalar(select(Card).where(Card.task_id == tid)).reopened
    status("done")
    assert exp.run_due(utcnow() + exp.QUIET) == 1
    c = client.get(URL + "/pending", headers=admin_h).json()["items"][0]
    assert client.put(f"{URL}/{c['id']}", headers=admin_h, json=dict(rev=c["rev"], action="confirm")).is_success
    status("in_progress")
    status("done")
    assert exp.run_due(utcnow() + exp.QUIET) == 0 and len(calls) == 2
    status("in_progress")
    assert client.post(f"/api/tasks/{tid}/discard", headers=admin_h, json=dict(reason="取消")).is_success
    assert client.get(URL + "/pending", headers=admin_h).json()["count"] == 0


def test_material_limit_and_batch(case, client, admin_h, leader_h, monkeypatch):
    eid, tid = case
    devices = [eid] + [eq(client, admin_h, uuid4().hex, "电机") for _ in range(4)]
    with SessionLocal.begin() as db:
        t = db.get(Task, tid)
        t.content_zh = "首段" + "长" * 4500
        t.experience_at = None  # 迁移前的旧任务
    t = task(client, leader_h, eid, "fault", status="done", equipment_ids=devices)
    with SessionLocal.begin() as db:
        row = db.get(Task, t["id"])
        for n in range(50):
            db.add(TaskLog(task_id=row.id, source_lang="zh", content_zh=f"日志{n}" + "长" * 2000,
                           created_by=row.created_by, shift_date=row.shift_date, shift_kind=row.shift_kind,
                           recorded_at=utcnow(), deleted_at=utcnow() if n == 49 else None))
    calls = []
    def model(messages, parse, attempts, feature):
        calls.append(messages[1]["content"])
        return parse(json.dumps(answer())), {}, "mock"
    fake_ai(monkeypatch, model)
    assert exp.run_due(utcnow()+exp.QUIET) == 3
    assert exp.run_due(utcnow()+exp.QUIET) == 2
    assert len(calls) == 5
    for prompt in calls:
        assert len(prompt) <= exp.MAX_INPUT and "日志48" in prompt and "日志49" not in prompt
        assert "首段" not in prompt


def test_queue_restart_and_concurrency(case, client, admin_h, monkeypatch):
    from threading import Event
    eid, tid = case
    entered, release = Event(), Event()
    called = []

    def model(messages, parse, attempts, feature):
        # 外层隔离事务仍在，起草使用的数据库会话已经释放。
        called.append(SessionLocal.kw["bind"].in_nested_transaction())
        entered.set()
        release.wait(timeout=10)
        return parse(json.dumps(answer())), {}, "mock"

    fake_ai(monkeypatch, model)
    c = client.post(URL, headers=admin_h, json=dict(task_id=tid, equipment_id=eid)).json()
    exp.schedule()
    try:
        assert entered.wait(5)
        exp._draft(c["id"])
        exp.schedule()
        assert called == [False]
    finally:
        release.set()
        exp._pool.submit(lambda: None).result(timeout=10)
    with SessionLocal() as db:
        result = db.get(Card, c["id"])
        assert result.status == "draft" and result.rev == c["rev"]


def test_spare_and_evidence(client, case, admin_h):
    from .test_spares import api_part, api_receive, api_usage

    eid, tid = case
    with SessionLocal() as db:
        dept = db.get(Team, db.get(Task, tid).team_id).department_id
    headers = {**admin_h, "X-Department": str(dept)}
    workshop = {"h": headers, "equipment": {"id": eid}}
    for code in ("USED-81", "WAIT-82"):
        part = api_part(client, workshop, code=code)
        api_receive(client, workshop, part)
        usage = api_usage(client, workshop, part, {"id": tid})
        if code == "USED-81":
            assert client.post(f"/api/spares/usages/{usage['id']}/confirm", headers=headers, json={}).is_success
    with SessionLocal() as db:
        data, refs, _ = exp.materials(db, Card(task_id=tid, equipment_id=eid))
        spares = [m for m in data["materials"] if m["type"] == "spare"]
        assert len(spares) == 1 and "USED-81" in spares[0]["text"]
        ref = refs[spares[0]["ref"] - 1]
        assert ref["type"] == "spare"
    from app.models import SparePart, SpareUsage
    with SessionLocal.begin() as db:
        usage = db.get(SpareUsage, ref["id"])
        db.get(SparePart, usage.spare_id).name_zh = "新名称"
        db.add(Card(task_id=tid, last_task_id=tid, equipment_id=eid, status="draft", evidence={"action": [ref]}))
    def read():
        return client.get(URL, headers=admin_h, params={"task_id": tid}).json()["items"][0]["evidence"]["action"]
    assert read()[0]["text"]["zh"].startswith("新名称 USED-81")
    with SessionLocal.begin() as db:
        row = db.get(SpareUsage, ref["id"])
        row.returned_qty = row.quantity
    assert not read()


@pytest.mark.parametrize("source,output", [
    ("5mm", "5 mm"), ("2小时", "2h"), ("12.5A", "12,5 A"), ("12,5A", "12.5 A"),
    ("1号泵", "No.1"), ("1号泵", "br. 1"), ("1号泵", "#1"), ("两个", "2"),
    ("5mm，2h", "5 mm, 2 h"), ("三台", "3"), ("十个", "10"), ("7kW 9°C 4bar 6min", "7 kW 9 °C 4 bar 6 min"),
])
def test_equivalent_numbers(source, output):
    obj = answer()
    obj["cause"] = dict(zh=source, sr=output, en=output, refs=[1])
    fields, _ = exp.validate(json.dumps(obj), {"materials": [{"text": source}]}, [{}])
    assert fields["cause"]["en"] == output


@pytest.mark.parametrize("source,bad", [
    ("P-12", "12"), ("P-1", "No.1"), ("6205-2RS", "6205"), ("6205-2RS", "2"),
    ("12,5A", "12"), ("P-12A", "P-12"), ("-12mm", "12"), ("十二台", "2"), ("一直运行", "1"),
])
def test_distinct_numbers(source, bad):
    assert not exp._tokens(bad) <= exp._tokens(source)


def test_person_variants(case):
    eid, tid = case
    with SessionLocal.begin() as db:
        db.scalar(select(User).where(User.username == "admin")).full_name = "1班"
        account = db.scalar(select(User).where(User.worker_id.is_not(None)))
        account.full_name = "sloboda"
        db.get(Worker, account.worker_id).name = "Vera"
        db.get(Task, tid).content_zh = "1班更换轴承 vera sloboda Vera VERA Sloboda SLOBODA"
    with SessionLocal() as db:
        data, refs, ps = exp.materials(db, Card(task_id=tid, equipment_id=eid))
        line = data["materials"][0]["text"]
        assert line.startswith("1班更换轴承 vera sloboda ") and line.count("PERSON_") == 4
        obj = answer()
        for name in ("vera sloboda", "Vera", "SLOBODA"):
            obj["action"] = dict(zh="更换", en="changed", sr=name, refs=[1])
            fields, _ = exp.validate(json.dumps(obj), data, refs, ps)
            assert ("action" in fields) == name.islower()


@pytest.mark.parametrize("immediate", [True, False])
def test_lost_config(case, client, admin_h, monkeypatch, immediate):
    eid, tid = case
    fake_ai(monkeypatch, None)
    card = client.post(URL, headers=admin_h, json=dict(task_id=tid, equipment_id=eid)).json()
    with SessionLocal.begin() as db:
        row = db.get(Card, card["id"])
        row.fields = {"action": {"zh": "保留"}}
        row.field_langs = {"action": "zh"}
        row.next_at = utcnow() + exp.QUIET
        row.needs_draft = True
    monkeypatch.setattr(exp.llm_config, "current", lambda: SimpleNamespace(configured=False))
    if immediate:
        exp._draft(card["id"])
    else:
        exp.run_due()
    with SessionLocal() as db:
        row = db.get(Card, card["id"])
        assert row.status == "draft" and row.next_at is None and not row.needs_draft
        assert row.fields["action"]["zh"] == "保留"


def test_audit_originals(case, client, admin_h, monkeypatch):
    eid, tid = case
    c = client.post(URL, headers=admin_h, json=dict(task_id=tid, equipment_id=eid)).json()
    url = f"{URL}/{c['id']}"
    monkeypatch.setattr(ts, "enqueue_experience", lambda ident: None)
    for rev, lang, fields in [(1, "zh", {"cause": "磨损"}), (2, "en", {"action": "replace"}),
                              (3, "sr", {"cause": "kvar"})]:
        action = "confirm" if rev == 3 else "save"
        assert client.put(url, headers=admin_h, json=dict(rev=rev, lang=lang, fields=fields, action=action)).is_success
        if rev == 1:
            monkeypatch.setattr(ts, "translate_text", lambda s: translator.Translation("zh", s, "habanje", "wear"))
            ts.translate_experience(c["id"])
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog).where(AuditLog.entity == "experience_card",
                          AuditLog.entity_id == str(c["id"])).order_by(AuditLog.id))
        assert [(r.field, r.old_value, r.new_value) for r in rows] == [
            ("card_status", None, "draft"), ("cause", None, "磨损"), ("action", None, "replace"),
            ("card_status", "draft", "confirmed"), ("cause", "磨损", "kvar")]


def test_live_evidence(case, client, admin_h):
    from app.models import EquipmentPart, TaskEquipment
    from .test_equipment_parts import part

    eid, tid = case
    pid = part(client, admin_h, eid, {"zh": "轴承"})["id"]
    lid = client.post(f"/api/tasks/{tid}/logs", headers=admin_h,
                      json={"content": "旧日志", "lang": "zh"}).json()["id"]
    with SessionLocal.begin() as db:
        t = db.get(Task, tid)
        t.leftover_zh = "旧遗留"
        link = db.get(TaskEquipment, (tid, eid))
        link.equipment_part_id, link.result, link.fault_category = pid, "fixed", "mechanical"
        db.flush()
        c = Card(task_id=tid, last_task_id=tid, equipment_id=eid, status="draft")
        _, refs, _ = exp.materials(db, c)
        assert all("text" not in ref for ref in refs)
        c.evidence = {"action": refs}
        db.add(c)
        t.content_zh, t.leftover_zh = "张伟处理", "新遗留"
        db.get(EquipmentPart, pid).name_zh = "新轴承"
        db.get(TaskLog, lid).content_zh = "新日志"
        link.result, link.fault_category = "pending", "other"

    def references():
        card = client.get(URL, headers=admin_h, params={"task_id": tid}).json()["items"][0]
        return {r["type"]: r["text"] for r in card["evidence"]["action"]}

    live = references()
    assert live["result"] == dict.fromkeys(exp.LANGS, "pending")
    assert live["category"] == dict.fromkeys(exp.LANGS, "other")
    assert [live[k]["zh"] for k in ("content", "leftover", "part", "log")] == [
        "张伟处理", "新遗留", "新轴承", "新日志"]
    with SessionLocal.begin() as db:
        db.get(TaskLog, lid).deleted_at = utcnow()
        db.get(Task, tid).leftover_zh = None
    assert not {"log", "leftover"}.intersection(references())


def test_completion_paths(case, client, admin_h):
    from .test_inspections import _mk

    eid, tid = case
    with SessionLocal() as db:
        t = db.get(Task, tid)
        team = t.team_id
        assert t.experience_at == t.created_at
    uploaded = task(client, admin_h, eid, "fault", team_id=team, team_chosen=True, status="done",
                    recorded_at=(utcnow() - timedelta(days=1)).isoformat())
    with SessionLocal() as db:
        saved = db.get(Task, uploaded["id"])
        assert saved.experience_at == saved.created_at > saved.recorded_at
    project = client.post("/api/projects", headers=admin_h, json=dict(
        name="项目", lang="zh", team_id=team, subs=[dict(content="子项目", team_id=team)])).json()
    ids = [project["subs"][0]["id"]]
    for subs in ([], [{"content": "巡查子项"}]):
        tpl = _mk(client, admin_h, assign="fixed", team_id=team, sub_items=subs).json()
        run = client.post(f"/api/inspections/{tpl['id']}/run-now", headers=admin_h).json()
        if subs:
            p = client.get(f"/api/projects/{run['project_id']}", headers=admin_h).json()
            ids.append(p["subs"][0]["id"])
        else:
            ids.append(run["task_id"])
    for ident in ids:
        path = f"/api/tasks/{ident}/status"
        with SessionLocal() as db:
            assert db.get(Task, ident).experience_at is None
        payload = {"status": "done", "expect": "not_started"}
        assert client.post(path, headers=admin_h, json=payload).is_success
        with SessionLocal() as db:
            at = db.get(Task, ident).experience_at
            assert at
        assert client.post(path, headers=admin_h, json=payload).is_success
        with SessionLocal() as db:
            assert db.get(Task, ident).experience_at == at
        assert client.post(path, headers=admin_h, json={"status": "in_progress"}).is_success
        with SessionLocal() as db:
            assert db.get(Task, ident).experience_at is None


def test_batch_evidence_queries(client, case, admin_h):
    from sqlalchemy import event

    eid, tid = case
    with SessionLocal() as db:
        team = db.get(Task, tid).team_id
    tids = [tid] + [task(client, admin_h, eid, "fault", status="done", team_id=team,
                         team_chosen=True)["id"] for _ in range(4)]
    with SessionLocal.begin() as db:
        for ident in tids:
            t = db.get(Task, ident)
            log = TaskLog(task_id=t.id, source_lang="zh", content_zh="现场", created_by=t.created_by,
                          shift_date=t.shift_date, shift_kind=t.shift_kind, recorded_at=utcnow())
            db.add(log)
            db.flush()
            refs = [dict(type="content", id=t.id), dict(type="log", id=log.id)]
            db.add(Card(task_id=t.id, last_task_id=t.id, equipment_id=eid, status="draft",
                        evidence=dict.fromkeys(exp.FIELDS, refs)))

    def queries(limit):
        statements = []
        def record(conn, cursor, statement, *args):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)
        event.listen(engine, "before_cursor_execute", record)
        try:
            items = client.get(URL + "/pending", headers=admin_h, params={"limit": limit}).json()["items"]
            assert len(items) == limit
            assert all(c["evidence"]["cause"][1]["text"]["zh"] == "现场" for c in items)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    assert queries(1) == queries(5)


def test_config_removed_during_generation(case, client, admin_h, monkeypatch):
    eid, tid = case
    def model(messages, parse, attempts, feature):
        monkeypatch.setattr(exp.llm_config, "current", lambda: SimpleNamespace(configured=False))
        return parse(json.dumps(answer())), {}, "mock"

    fake_ai(monkeypatch, model)
    card = client.post(URL, headers=admin_h, json={"task_id": tid, "equipment_id": eid}).json()
    exp._draft(card["id"])
    with SessionLocal() as db:
        row = db.get(Card, card["id"])
        assert row.status == "draft" and row.next_at is None and not row.fields

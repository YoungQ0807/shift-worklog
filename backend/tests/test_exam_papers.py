"""合成试题，时钟可控；不依赖调度线程或实际等待。"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic import command

from app import exam_papers, migrate, security, translation_service, translator, usage
from app.db import SessionLocal
from app.models import AuditLog, Exam, ExamAnswer, ExamAssignment, ExamItem, Role, Team, User, Worker
from .test_exam_bank import BASE, CHOICE, QUESTIONS, create, shop, upload
from .test_migrations import _seed, engine

PAPERS, MINE = BASE + "/papers", BASE + "/mine"
NOW = datetime(2031, 4, 1, 12, tzinfo=timezone.utc)


def clean(value):
    if isinstance(value, dict):
        assert not value.keys() & {"answer", "explanation", "note", "warnings", "option_order", "question_order",
                                   "answer_in_options"}
        for v in value.values():
            clean(v)
    elif isinstance(value, list):
        for v in value:
            clean(v)
    return value


def ok(response):
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return clean(response.json())


def error(response, detail, code=409):
    assert response.status_code == code, response.text
    assert response.json()["detail"] == detail


def approved(client, shop, data=CHOICE, langs=("en",), picture=False):
    q = create(client, shop, data | dict(note="private", explanation={"en": "secret"}))
    if picture:
        q = upload(client, shop, q).json()
    res = client.post(f"{QUESTIONS}/{q['id']}/approve", headers=shop,
                      json=dict(version=q["version"], langs=langs))
    assert res.status_code == 200, res.text
    return res.json()


@pytest.fixture
def room(client, shop, monkeypatch):
    r = SimpleNamespace(now=NOW, dept=int(shop["X-Department"]))
    monkeypatch.setattr(exam_papers, "utcnow", lambda: r.now)
    with SessionLocal() as db:
        team = Team(department_id=r.dept, code=uuid4().hex[:12], name_en="Day", name_sr="Dan", name_zh="白", kind="manual")
        role = Role(code=uuid4().hex[:12], name_zh="发", name_en="Assign", name_sr="Test",
                    permissions={"exam.assign": "dept"}, login_mode="password")
        db.add_all([team, role])
        db.flush()
        r.team, r.role = team.id, role.id
        for name in ("issuer", "one", "two", "other", "disabled", "none", "left", "manager"):
            role_id = role.id if name == "issuer" else None
            if name == "manager":
                role_id = db.scalar(sa.select(Role.id).where(Role.code == "dept_admin"))
            w = Worker(name=name, department_id=r.dept, team_id=None if name == "other" else team.id,
                       role_id=role_id, is_active=name != "left")
            db.add(w)
            db.flush()
            setattr(r, name + "_id", w.id)
            if name == "none":
                continue
            u = User(username=uuid4().hex, full_name=name, password_hash="unused", role="staff",
                     worker_id=w.id, team_id=w.team_id, is_active=name != "disabled")
            db.add(u)
            db.flush()
            setattr(r, name, {"Authorization": "Bearer " + security.create_token(u)})
        db.commit()
    r.body = dict(title={"en": "Quiz", "sr": "Kviz", "zh": "测试"}, duration_min=10, pass_percent=70,
                  closes_at=(NOW + timedelta(hours=1)).isoformat(), team_ids=[team.id], worker_ids=[r.one_id])
    return r


def draft(client, room, *ids, **changes):
    data = ok(client.post(PAPERS, headers=room.issuer, json=room.body | dict(question_ids=ids) | changes))
    return f"{PAPERS}/{data['id']}", data


def publish(client, room, *ids, **changes):
    url, d = draft(client, room, *ids, **changes)
    return url, ok(client.post(url + "/publish", headers=room.issuer, json=dict(revision=d["revision"])))


def assignment(client, user):
    row, = ok(client.get(MINE, headers=user))
    return f"{MINE}/{row['id']}"


def test_migration(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "0058")
        roles = sa.Table("roles", sa.MetaData(), autoload_with=db)
        for code in ("dept_admin", "other"):
            if not db.scalar(sa.select(roles.c.id).where(roles.c.code == code)):
                db.execute(roles.insert().values(code=code, name_zh="x", name_sr="x", name_en="x",
                    login_mode="pin", show_on_top=False, sort_order=9, is_builtin=False, permissions={"x": "team"}))
        stmt = sa.select(roles.c.code, roles.c.permissions)
        before = dict(db.execute(stmt).all())
        command.upgrade(cfg, "0059")
        assert dict(db.execute(stmt).all()) == {
            k: v | {"exam.assign": "dept" if k == "dept_admin" else "none"} for k, v in before.items()}
        command.downgrade(cfg, "0058")
        assert "exams" not in sa.inspect(db).get_table_names()
        assert before == dict(db.execute(stmt).all())


def test_shuffle_migration(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "0065")
        _seed(db)
        db.execute(sa.text("INSERT INTO exams (id, department_id, title, status, duration_min, pass_percent, "
                           "team_ids, worker_ids, langs, created_by) VALUES (1, 1, '{}', 'published', 10, 70, "
                           "'[]', '[1]', '[\"en\"]', 1)"))
        db.execute(sa.text("INSERT INTO exam_assignments (exam_id, worker_id, status, option_order) "
                           """VALUES (1, 1, 'in_progress', '{"3":["B","A"]}')"""))
        command.upgrade(cfg, "0066")
        assert db.execute(sa.select(Exam.shuffle_options, Exam.shuffle_questions)).one() == (True, False)
        a = ExamAssignment
        assert db.execute(sa.select(a.option_order, a.question_order)).one() == ({"3": ["B", "A"]}, None)
        command.downgrade(cfg, "0065")
        assert not {"shuffle_options", "shuffle_questions"} & {c["name"] for c in sa.inspect(db).get_columns("exams")}
        assert "question_order" not in {c["name"] for c in sa.inspect(db).get_columns("exam_assignments")}
        assert db.scalar(sa.select(a.option_order)) == {"3": ["B", "A"]}


def test_hidden_migration(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        columns = lambda: {c["name"] for c in sa.inspect(db).get_columns("exams")}
        command.upgrade(cfg, "0068")
        assert "hidden_at" in columns()
        command.downgrade(cfg, "0067")
        assert "hidden_at" not in columns()


def test_shuffle_draft(client, room, shop):
    r, h = room, room.issuer
    q = approved(client, shop)
    url, d = draft(client, r, q["id"])
    assert d["shuffle_options"] is True and d["shuffle_questions"] is False
    body = r.body | dict(question_ids=[q["id"]], revision=d["revision"])
    for key in ("shuffle_options", "shuffle_questions"):
        assert client.post(PAPERS, headers=h, json=r.body | {key: 1}).status_code == 422
        assert client.put(url, headers=h, json=body | {key: "false"}).status_code == 422
    edited = ok(client.put(url, headers=h, json=dict(body, shuffle_options=False, shuffle_questions=True)))
    published = ok(client.post(url + "/publish", headers=h, json=dict(revision=edited["revision"])))
    error(client.put(url, headers=h, json=dict(body, revision=published["revision"])), "exam already published")
    for row in (edited, published, ok(client.get(PAPERS, headers=h))[0], ok(client.get(url, headers=h))):
        assert row["shuffle_options"] is False and row["shuffle_questions"] is True


def test_scope_filters_and_draft(client, room, shop, admin_h):
    r, h = room, room.issuer
    presets = client.get("/api/roles/presets", headers=h).json()["exam"]
    assert presets[1]["permissions"] == {"exam.manage": "none", "exam.assign": "dept", "exam.grade": "none", "exam.scores": "dept"}
    assert presets[2]["permissions"]["exam.grade"] == "dept"
    q = approved(client, shop, picture=True)
    q2 = approved(client, shop, CHOICE | dict(code="second", difficulty="hard"))
    unapproved = create(client, shop, CHOICE | dict(code="draft"))
    assert client.get(QUESTIONS, headers=h).status_code == 404
    assert client.get(q["image_url"], headers=h).status_code == 404
    assert client.get(PAPERS, headers=r.one).status_code == 404
    assert client.get(PAPERS, headers=h | {"X-Department": "1"}).status_code == 404
    assert ok(client.get(MINE + "/summary", headers=admin_h)) == {"open": 0, "total": 0}
    items = ok(client.get(PAPERS + "/questions", headers=h, params={"size": 1, "q": "pick"}))
    assert items["total"] == items["types"]["single"] == 2 and len(items["items"]) == 1
    assert items["categories"][0]["en"] == "Shapes"
    params = dict(image="true", category="Shapes", exclude=str(q2["id"]), type="single")
    item, = ok(client.get(PAPERS + "/questions", headers=h, params=params))["items"]
    assert item["question_id"] == q["id"] and client.get(item["image_url"]).status_code == 200
    rules = [dict(count=1, difficulty="hard"), dict(count=2, type="")]
    draw = ok(client.post(PAPERS + "/random", headers=h, json=dict(rules=rules)))
    assert [x["question_id"] for x in draw["items"]] == [q2["id"], q["id"]]
    assert draw["short"] == [{"index": 1, "missing": 1}]
    body = dict(title={"sr": "   "}, duration_min=1, pass_percent=0)
    error(client.post(PAPERS, headers=h, json=body), "exam title required", 400)
    d = ok(client.post(PAPERS, headers=h, json=body | {"title": {"zh": "考"}}))
    assert d["status"] == "draft" and d["closes_at"] is None and not d["items"]
    url = f"{PAPERS}/{d['id']}"
    assert client.get(url, headers=admin_h).status_code == 404
    assert client.post(PAPERS, headers=admin_h, json=r.body).status_code == 404
    body = r.body | dict(revision=1, question_ids=[unapproved["id"], q["id"]])
    d = ok(client.put(url, headers=h, json=body))
    assert d["revision"] == 2 and [i["usable"] for i in d["items"]] == [False, True]
    error(client.put(url, headers=h, json=body), "exam paper changed")
    assert client.delete(url, headers=h).status_code == 405  # 草稿也只隐藏，不删
    assert ok(client.get(PAPERS, headers=h))[0]["hidden"] is False


def hidden(client, user, url, value, revision):
    return client.put(url + "/hidden", headers=user, json=dict(hidden=value, revision=revision))


def test_hide(client, room, shop, admin_h):
    r, h = room, room.issuer
    q = approved(client, shop)
    url, d = draft(client, r, q["id"])
    assert client.put(url + "/hidden", headers=h, json=dict(hidden=1, revision=1)).status_code == 422
    error(hidden(client, h, url, True, 99), "exam paper changed")
    error(hidden(client, r.one, url, True, 1), "exam not found", 404)
    error(hidden(client, admin_h, url, True, 1), "exam not found", 404)  # 别的车间
    d = ok(hidden(client, h, url, True, d["revision"]))
    assert d["hidden"] is True and ok(client.get(PAPERS, headers=h))[0]["hidden"] is True
    assert ok(hidden(client, h, url, True, d["revision"]))["revision"] == d["revision"]  # 重复点不再记一次
    # 隐藏的草稿发布后自动回到列表；没结束的不能隐藏
    d = ok(client.post(url + "/publish", headers=h, json=dict(revision=d["revision"])))
    assert d["hidden"] is False
    error(hidden(client, h, url, True, d["revision"]), "exam not closed")
    mine = assignment(client, r.one)
    ok(client.post(mine + "/start", headers=r.one, json={}))
    # 截止时间一到就算结束，不等每分钟的定时任务
    r.now += timedelta(hours=2)
    before = ok(client.get(MINE, headers=r.one))
    results = client.get(url + "/results", headers=h).json()
    d = ok(hidden(client, h, url, True, d["revision"]))
    assert d["hidden"] is True and d["status"] == "closed"
    # 考生的列表、成绩和管理端的成绩都不变
    assert ok(client.get(MINE, headers=r.one)) == before and before[0]["score"]
    assert client.get(mine + "/result", headers=r.one).status_code == 200
    assert client.get(url + "/results", headers=h).json() == results
    exam_papers.run_due(r.now)
    d = ok(client.get(url, headers=h))
    assert d["hidden"] is True
    d = ok(hidden(client, h, url, False, d["revision"]))
    assert d["hidden"] is False
    with SessionLocal() as db:
        actions = db.scalars(sa.select(AuditLog.action).where(AuditLog.entity == "exam_paper", AuditLog.entity_id == str(d["id"]),
                                                             AuditLog.action.in_(("hide", "unhide"))).order_by(AuditLog.id)).all()
    assert actions == ["hide", "hide", "unhide"]


def test_publish_checks(client, room, shop):
    r, h = room, room.issuer
    q = approved(client, shop)
    q2 = approved(client, shop, CHOICE | dict(code="second"), langs=["sr"])
    draft_q = create(client, shop, CHOICE | dict(code="unchecked"))
    for ids, changes, message in [
        ([], {}, "exam needs questions"),
        ([q["id"]], {"closes_at": None}, "exam time invalid"),
        ([q["id"]], {"closes_at": NOW.isoformat()}, "exam time invalid"),
        ([q["id"]], {"opens_at": r.body["closes_at"]}, "exam time invalid"),
        ([q["id"], draft_q["id"]], {}, "exam has unchecked questions"),
        ([q["id"], q2["id"]], {}, "exam has no common language"),
        ([q["id"]], dict(team_ids=[], worker_ids=[r.issuer_id, r.disabled_id]), "exam needs people"),
    ]:
        url, d = draft(client, r, *ids, **changes)
        error(client.post(url + "/publish", headers=h, json={"revision": d["revision"]}), message, 400)
        assert ok(client.get(url, headers=h))["status"] == "draft"
    url, d = draft(client, r, q["id"])
    client.post(f"{QUESTIONS}/{q['id']}/disable", headers=shop, json={"version": q["version"]})
    assert not ok(client.get(url, headers=h))["items"][0]["usable"]
    error(client.post(url + "/publish", headers=h, json={"revision": 1}), "exam has unchecked questions", 400)


def test_people_withdraw_and_blocked(client, room, shop):
    r, h = room, room.issuer
    teams = ok(client.get(PAPERS + "/people", headers=h))["teams"]
    flags = {w["name"]: w["blocked"] for t in teams for w in t["workers"]}
    assert flags == {"issuer": "answers", "manager": "answers", "disabled": "no_account", "none": "no_account",
                     "one": None, "two": None, "other": None}
    url, d = publish(client, r, approved(client, shop)["id"])
    assert d["people"]["total"] == d["people"]["assigned"] == 2
    assert {p["name"]: p["blocked"] for p in d["skipped"]} == {k: v for k, v in flags.items() if v}
    assert d["people_list"][0]["team"] == {"en": "Day", "sr": "Dan", "zh": "白"}
    error(client.put(url, headers=h, json=r.body | dict(revision=1)), "exam already published")
    old = assignment(client, r.two)
    person = url + f"/people/{r.two_id}"
    error(client.delete(person, headers=h, params={"reason": " "}), "exam reason required", 400)
    d = ok(client.delete(person, headers=h, params={"reason": "off"}))
    assert d["people"]["total"] == 1 and d["people_list"][1]["withdraw_reason"] == "off"
    assert ok(client.get(MINE, headers=r.two)) == []
    assert client.post(old + "/start", headers=r.two).status_code == 404
    d = ok(client.post(url + "/people", headers=h, json=dict(worker_ids=[
        r.two_id, r.two_id, r.one_id, r.other_id, r.none_id])))
    assert d["people"]["total"] == 3 and d["skipped"][0]["blocked"] == "no_account"
    assert assignment(client, r.two) == old
    ok(client.post(old + "/start", headers=r.two))
    error(client.delete(person, headers=h, params={"reason": "late"}), "exam already started")
    with SessionLocal() as db:
        assert usage.worker_refs(db, r.one_id)["exam_assignments"] == 1
        for wid in (r.one_id, r.two_id):
            w = db.get(Worker, wid)
            w.team_id, w.role_id = None, r.role
        db.commit()
    assert ok(client.get(MINE + "/summary", headers=r.one)) == {"open": 0, "total": 1}
    error(client.post(assignment(client, r.one) + "/start", headers=r.one), "exam taker saw answers", 403)
    ok(client.post(old + "/start", headers=r.two))
    assert ok(client.get(MINE + "/summary", headers=r.two)) == {"open": 1, "total": 1}


def test_mapping_freeze_session_and_submit(client, room, shop, monkeypatch):
    r, h = room, room.one | {"X-Department": "9999"}
    options = [dict(o, key=k) for o, k in zip(CHOICE["options"], "XZ")]
    single = approved(client, shop, CHOICE | dict(options=options, answer="X"), ["sr", "en"], picture=True)
    multi = approved(client, shop, CHOICE | dict(code="M", type="multi", options=options, answer=["Z"]))
    tf = approved(client, shop, CHOICE | dict(code="T", type="tf", answer=True))
    blank = approved(client, shop, CHOICE | dict(code="B", type="blank", answer=[["one"], ["two"]]))
    url, d = publish(client, r, *(q["id"] for q in [single, multi, tf, blank]))
    assert d["langs"] == ["en"] and d["items"][0]["langs"] == ["en", "sr"]
    assert client.put(f"{QUESTIONS}/{single['id']}", headers=shop,
                      json=single | dict(stem={"en": "edited"})).status_code == 200
    frozen = ok(client.get(url, headers=r.issuer))
    assert frozen["items"][0]["stem"]["en"] == "Pick"
    assert client.get(frozen["items"][0]["image_url"]).status_code == 200
    mine = assignment(client, h)
    assert client.post(mine + "/start", headers=r.two).status_code == 404
    monkeypatch.setattr("app.routers.exam_mine.SystemRandom.shuffle", lambda self, keys: keys.reverse())
    p = ok(client.post(mine + "/start", headers=h))
    one, judge, many, fill = p["items"]
    # 列表可用完整标题；开考响应只返回全卷都核对过的语言。
    title = ok(client.get(MINE, headers=h))[0]["title"]
    assert title["en"] == "Quiz" and title["zh"] == "测试"
    assert p["title"] == title and one["stem"] == {"en": "Pick"}
    assert one["options"] == [{"key": "A", "en": "Two"}, {"key": "B", "en": "One"}]
    assert judge["options"] == [] and fill["blanks"] == 2
    img = one["image_url"]
    assert client.get(img).headers["cache-control"] == "no-store" and client.get(img).status_code == 200
    assert client.get(img, headers=r.two).status_code == 404
    assert client.get(img.replace(mine, assignment(client, r.two))).status_code == 404
    assert client.get(img.replace(f"/items/{one['id']}", f"/items/{many['id']}")).status_code == 404

    def put(it, value, seq=1, session=p["session"], headers=h):
        return client.put(mine + f"/answers/{it['id']}", headers=headers, json=dict(session=session, seq=seq, value=value))

    assert put(one, "A", headers=r.two).status_code == 404
    for it, value in ((one, "Z"), (one, []), (many, ["B", "B"]), (many, [{}]), (judge, 0),
                      (fill, ["one"]), (fill, ["a" * 201, ""])):
        error(put(it, value), "exam value invalid", 400)
    assert ok(put(one, "A", 4)) == ok(put(one, "B", 4)) == ok(put(one, None, 3)) == {"seq": 4}
    ok(put(many, ["B"]))
    ok(put(judge, False))
    ok(put(fill, ["private input", ""]))
    ok(put(fill, None, 2))
    assert ok(put(fill, ["x", "y"], 1)) == {"seq": 2}
    with SessionLocal() as db:
        values = dict(db.execute(sa.select(ExamAnswer.item_id, ExamAnswer.value)
                                 .where(ExamAnswer.assignment_id == p["id"])).all())
        assert values == {one["id"]: "Z", many["id"]: ["X"], judge["id"]: False, fill["id"]: None}
    r.now += timedelta(minutes=1)
    monkeypatch.setattr("app.routers.exam_mine.SystemRandom.shuffle", lambda self, keys: pytest.fail("reshuffled"))
    again = ok(client.post(mine + "/start", headers=h))
    assert again["deadline_at"] == p["deadline_at"] and again["session"] != p["session"]
    assert again["items"][0]["options"] == one["options"]
    assert [i["value"] for i in again["items"]] == ["A", False, ["B"], None]
    assert [i["seq"] for i in again["items"]] == [4, 1, 1, 2]
    error(put(one, "B", 5), "exam opened elsewhere")
    submit = mine + "/submit"
    error(client.post(submit, headers=h, json=dict(session=p["session"])), "exam opened elsewhere")
    body = dict(session=again["session"])
    assert client.post(submit, headers=r.two, json=body).status_code == 404
    result = ok(client.post(submit, headers=h, json=body))
    assert result["answered"] == 3 and result["total"] == 4
    assert ok(client.post(submit, headers=h, json=body)) == result
    assert client.get(img).status_code == 404
    error(client.post(mine + "/start", headers=h), "exam finished")
    error(put(one, "B", 5, **body), "exam finished")
    person = ok(client.get(url, headers=r.issuer))["people_list"][0]
    assert person["answered"] == 3 and person["submit_kind"] == "manual"
    with SessionLocal() as db:
        logs = db.scalars(sa.select(AuditLog).where(AuditLog.entity == "exam_paper",
                           AuditLog.entity_id == str(d["id"]))).all()
        assert [x.action for x in logs].count("submit") == 1
        assert all("private input" not in str(x.extra) for x in logs)


def test_due_and_absent(client, room, shop):
    r = room
    start = NOW + timedelta(minutes=1)
    url, d = publish(client, r, approved(client, shop, picture=True)["id"], opens_at=start.isoformat())
    assert d["status"] == "scheduled"
    mine = assignment(client, r.one)
    error(client.post(mine + "/start", headers=r.one), "exam not open")
    assert ok(client.get(MINE + "/summary", headers=r.one)) == {"open": 0, "total": 1}
    r.now = start
    assert ok(client.get(MINE + "/summary", headers=r.one)) == {"open": 1, "total": 1}
    p = ok(client.post(mine + "/start", headers=r.one))
    deadline = start + timedelta(minutes=10)
    assert datetime.fromisoformat(p["deadline_at"]) == deadline
    r.now = deadline
    row, = ok(client.get(MINE, headers=r.one))
    assert row["status"] == "submitted" and row["submit_kind"] == "auto"
    assert row["submitted_at"] == p["deadline_at"] and row["exam_status"] == "open"
    assert client.get(p["items"][0]["image_url"]).status_code == 404
    assert ok(client.get(PAPERS, headers=r.issuer))[0]["people"]["submitted"] == 1
    assert ok(client.get(MINE + "/summary", headers=r.one))["open"] == 0
    with SessionLocal() as db:
        assert db.get(ExamAssignment, p["id"]).status == "in_progress"
    exam_papers.run_due(r.now + timedelta(seconds=40))
    with SessionLocal() as db:
        a = db.get(ExamAssignment, p["id"])
        assert a.status == "submitted" and exam_papers.utc(a.submitted_at) == deadline
    r.now = NOW + timedelta(hours=1)
    assert ok(client.get(MINE, headers=r.two))[0]["status"] == "absent"
    closed = ok(client.get(url, headers=r.issuer))
    assert closed["status"] == "closed" and closed["people"]["absent"] == 1
    exam_papers.run_due()
    assert ok(client.get(url, headers=r.issuer))["people"] == closed["people"]
    with SessionLocal() as db:
        assert db.scalar(sa.select(ExamAssignment.status).where(ExamAssignment.worker_id == r.two_id)) == "absent"
    writes = []

    def record(conn, cursor, statement, *args):
        if statement.startswith(("INSERT", "UPDATE", "DELETE")):
            writes.append(statement)

    sa.event.listen(SessionLocal.kw["bind"], "before_cursor_execute", record)
    try:
        exam_papers.run_due()
    finally:
        sa.event.remove(SessionLocal.kw["bind"], "before_cursor_execute", record)
    assert not writes


def test_late_save_and_early_close(client, room, shop):
    r = room
    url, d = publish(client, r, approved(client, shop)["id"], duration_min=600)
    mine = assignment(client, r.one)
    p = ok(client.post(mine + "/start", headers=r.one))
    assert p["deadline_at"] == d["closes_at"]
    r.now += timedelta(hours=1)
    body = dict(session=p["session"], seq=1, value="A")
    error(client.put(mine + f"/answers/{p['items'][0]['id']}", json=body, headers=r.one), "exam time over")
    with SessionLocal() as db:
        assert db.get(ExamAssignment, p["id"]).submit_kind == "auto"
    r.now = NOW
    url, d = publish(client, r, approved(client, shop, CHOICE | dict(code="next"))["id"])
    newest, old = ok(client.get(MINE, headers=r.one))
    mine = f"{MINE}/{newest['id']}"
    ok(client.post(mine + "/start", headers=r.one))
    r.now += timedelta(seconds=30)
    error(client.post(url + "/close", headers=r.issuer, json={"revision": 1}), "exam paper changed")
    closed = ok(client.post(url + "/close", headers=r.issuer, json={"revision": d["revision"]}))
    assert closed["status"] == "closed"
    assert closed["people"] == dict(total=2, submitted=1, absent=1, in_progress=0, assigned=0)
    one, two = closed["people_list"]
    assert one["submit_kind"] == "auto" and datetime.fromisoformat(one["submitted_at"]) == r.now
    assert two["status"] == "absent" and two["submitted_at"] is None
    error(client.post(url + "/people", headers=r.issuer, json={"worker_ids": [r.other_id]}), "exam not open")
    error(client.post(mine + "/start", headers=r.one), "exam finished")


def test_concurrent_save_and_submit(client, room, shop):
    r = room
    url, d = publish(client, r, approved(client, shop)["id"])
    mine = assignment(client, r.one)
    p = ok(client.post(mine + "/start", headers=r.one))
    path = mine + f"/answers/{p['items'][0]['id']}"
    body = dict(session=p["session"])

    def save(seq):
        return client.put(path, headers=r.one, json=dict(body, seq=seq, value="A" if seq < 4 else None))

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(save, [2, 3, 1, 3]))
        assert max(ok(res)["seq"] for res in results) == 3
        late = pool.submit(save, 4)
        submits = [pool.submit(client.post, mine + "/submit", headers=r.one, json=body) for _ in range(2)]
        submitted, duplicate = (ok(f.result()) for f in submits)
    assert submitted == duplicate
    res = late.result()
    if res.status_code == 409:
        error(res, "exam finished")
        assert submitted["answered"] == 1
    else:
        assert ok(res)["seq"] == 4 and submitted["answered"] == 0
    with SessionLocal() as db:
        answer = db.scalars(sa.select(ExamAnswer).where(ExamAnswer.assignment_id == p["id"])).one()
        assert (answer.value is not None) == bool(submitted["answered"])
        assert db.scalar(sa.select(sa.func.count(AuditLog.id)).where(AuditLog.entity == "exam_paper",
                         AuditLog.entity_id == str(d["id"]), AuditLog.action == "submit")) == 1


def test_close_and_timer_race(client, room, shop):
    r = room
    url, d = publish(client, r, approved(client, shop)["id"])
    mine = assignment(client, r.one)
    p = ok(client.post(mine + "/start", headers=r.one))
    r.now += timedelta(minutes=11)
    with ThreadPoolExecutor(3) as pool:
        timer = pool.submit(exam_papers.run_due, r.now)
        close = pool.submit(client.post, url + "/close", headers=r.issuer, json={"revision": d["revision"]})
        submit = pool.submit(client.post, mine + "/submit", headers=r.one, json={"session": p["session"]})
        timer.result()
        assert ok(close.result())["people"]["absent"] == 1
        assert ok(submit.result())["submitted_at"] == p["deadline_at"]
    with SessionLocal() as db:
        assert db.get(ExamAssignment, p["id"]).submit_kind == "auto"
        assert db.scalar(sa.select(sa.func.count(AuditLog.id)).where(AuditLog.entity == "exam_paper",
                         AuditLog.entity_id == str(d["id"]), AuditLog.action == "submit")) == 1


@pytest.mark.parametrize("options,questions", [(True, False), (False, False), (True, True), (False, True)])
def test_publish_orders_types(client, room, shop, monkeypatch, options, questions):
    make = lambda code, **kw: approved(client, shop, CHOICE | dict(code=code, **kw))["id"]
    ids = [make("O1", type="blank", options=[], stem={"en": "a ___"}, answer=[["x"]]),
           make("O2", type="multi", answer=["A"]), make("O3"),
           make("O4", type="tf", options=[], answer=True), make("O5"),
           make("O6", type="blank", options=[], stem={"en": "b ___"}, answer=[["x"]])]
    url, d = draft(client, room, *ids, shuffle_options=options, shuffle_questions=questions)
    assert [i["code"] for i in d["items"]] == ["O1", "O2", "O3", "O4", "O5", "O6"]
    d = ok(client.post(url + "/publish", headers=room.issuer, json=dict(revision=d["revision"])))
    assert [i["code"] for i in d["items"]] == ["O3", "O5", "O4", "O2", "O1", "O6"]
    paper = [i["id"] for i in d["items"]]
    expected = [paper[i] for i in (1, 0, 2, 3, 5, 4)] if questions else paper
    shuffle = "app.routers.exam_mine.SystemRandom.shuffle"
    monkeypatch.setattr(shuffle, lambda self, keys: keys.reverse())
    start = assignment(client, room.one) + "/start"
    taken = ok(client.post(start, headers=room.one))
    assert [i["id"] for i in taken["items"]] == expected
    for i in (0, 1, 3):
        assert [o["en"] for o in taken["items"][i]["options"]] == (["Two", "One"] if options else ["One", "Two"])
    monkeypatch.setattr(shuffle, lambda self, keys: None)
    other = ok(client.post(assignment(client, room.two) + "/start", headers=room.two))
    assert [i["id"] for i in other["items"]] == paper
    monkeypatch.setattr(shuffle, lambda self, keys: pytest.fail("reshuffled"))
    again = ok(client.post(start, headers=room.one))
    assert again["session"] != taken["session"] and again["items"] == taken["items"]
    assert [i["id"] for i in ok(client.get(url, headers=room.issuer))["items"]] == paper
    with SessionLocal() as db:
        assert db.get(ExamAssignment, taken["id"]).question_order == (expected if questions else None)
        assert db.get(ExamAssignment, other["id"]).question_order == (paper if questions else None)
        assert sorted(db.scalars(sa.select(ExamItem.position).where(ExamItem.exam_id == d["id"]))) == [1, 2, 3, 4, 5, 6]


def test_title_translation(client, room, monkeypatch):
    calls = []

    def translate(text, *, shared, sync):
        assert shared and sync
        calls.append(text)
        if len(calls) > 2:
            raise translator.TranslationError("down")
        return translator.Translation(source_lang="zh", zh="季度考试", sr="Kvartalni test", en="Quarterly exam")

    monkeypatch.setattr(translation_service, "translate_text", translate)
    url, d = draft(client, room, title={"zh": "电工考试"})
    assert d["title"] == {"zh": "电工考试", "sr": "Kvartalni test", "en": "Quarterly exam"}

    def edit(title):
        nonlocal d
        d = ok(client.put(url, headers=room.issuer, json=room.body | dict(title=title, revision=d["revision"])))
        return d["title"]

    # 填过的不动；全填了不调用；翻译不了就空着，不拿原文顶替
    assert edit(d["title"] | {"sr": "Moj test", "en": ""}) == {"zh": "电工考试", "sr": "Moj test", "en": "Quarterly exam"}
    assert edit(d["title"]) == d["title"] and len(calls) == 2
    assert edit({"en": "Only"}) == {"zh": "", "sr": "", "en": "Only"}

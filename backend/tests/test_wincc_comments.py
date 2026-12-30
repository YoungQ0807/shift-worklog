"""测点备注导入、共用译文和后台补译。"""

import pytest
from sqlalchemy import delete, event, select

from app import translation_service as service, translations, translator
from app.db import SessionLocal
from app.models import AuditLog, Role, Translation, WinccPoint, WinccSource
from app.wincc import texts

POINTS = "/api/wincc/points"
URL = POINTS + "/import"
ZH = "给矿泵电流"
ANSWER = dict(zh=ZH, sr="Struja pumpe", en="Feed pump current")


@pytest.fixture
def ids(rollback_case):
    with SessionLocal.begin() as db:
        db.execute(delete(Translation))
        points = [WinccPoint(source="B", item_id=f"DemoComment{i}", kind="number") for i in range(4)]
        db.add_all(points)
        db.flush()
        return [p.id for p in points]


@pytest.fixture
def post(client, admin_h):
    def send(*items, status=200):
        r = client.post(URL, headers=admin_h, json={"items": items})
        assert r.status_code == status, r.text
        return r.json()

    return send


def names(ident):
    with SessionLocal() as db:
        return texts.point_names(db.get(WinccPoint, ident))


def test_import_and_translate(ids, post, client, admin_h, monkeypatch):
    a, b, c, d = ids
    calls = []
    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator, "translate_phrases", lambda jobs, *args, **kw: calls.append(jobs) or [ANSWER])
    monkeypatch.setattr(service, "fill_names", lambda *args: pytest.fail("导入不能等模型"))
    assert post(dict(id=a, text=ZH), dict(id=b, text=ZH), dict(id=c, text="DemoComment2"),
                dict(id=d, text="PUMP-101A")) == {"updated": 4}
    assert names(a) == names(b) == (ZH,) * 3 and not calls
    with SessionLocal() as db:
        row = db.scalars(select(Translation)).one()
        assert row.text == ZH and not row.wincc and row.status == "pending"
    assert not client.get("/api/wincc/texts", headers=admin_h).json()["items"]
    service.translate_translations()
    assert calls == [[ZH]] and names(a) == names(b) == tuple(ANSWER.values())
    post(dict(id=a, text=ZH, base=[ZH] * 3), status=409)  # 预览后译文刚到，即使原文相同也要重新核对
    assert post(dict(id=a, text=ZH), dict(id=b, text=ANSWER["en"])) == {"updated": 0}
    assert names(a) == names(b) == tuple(ANSWER.values())
    with SessionLocal() as db:
        logs = db.scalars(select(AuditLog).filter_by(entity="wincc_point", entity_id=str(a))).all()
        assert {r.field for r in logs if r.action == "update" and r.user_id} == {"name_zh", "name_sr", "name_en"}
        assert {r.field for r in logs if r.action == "translate" and r.user_id is None} == {"name_sr", "name_en"}


def test_import_base(ids, post):
    a, b, *_ = ids
    empty = ["", "", ""]
    base = [ZH, "Ručno", "Manual"]
    post(dict(id=a, base=empty, name_zh=ZH, name_sr="Ručno", name_en="Manual"))
    for stale in [[ZH + " ", "Ručno", "Manual"], [ZH, "Ручно", "Manual"], [ZH, "Ručno", "manual"]]:
        result = post(dict(id=b, text="回滚", unit="A"), dict(id=a, base=stale, name_en=""), status=409)
        assert result["detail"] == "wincc point was changed by someone else"
    assert names(a) == tuple(base) and names(b) == tuple(empty)
    assert post(dict(id=a, base=empty, unit="V")) == {"updated": 1}
    assert post(dict(id=a, base=base, text="新备注")) == {"updated": 1}
    assert names(a) == ("新备注",) * 3
    with SessionLocal() as db:
        assert not db.get(WinccPoint, b).unit
        assert not db.scalar(select(Translation.id).filter_by(text="回滚"))
        assert not db.scalar(select(AuditLog.id).filter_by(entity="wincc_point", field="base"))


def test_invalid_base(ids, post):
    for base in [None, "abc", [], ["", ""], [""] * 4, ["", 0, ""], ["", "", None]]:
        post(dict(id=ids[0], base=base, unit="A"), status=422)


def test_two_languages_and_immediate_lookup(ids, post):
    a, b, c, d = ids
    with SessionLocal.begin() as db:
        translations.remember(db, ZH, ANSWER)
        translations.register_wincc(db, [ZH])
        translations.remember(db, "Pumpa", dict(zh="泵", sr="Pumpa", en="Pump"))
    post(dict(id=a, name_zh=ZH, name_sr="Ручно"), dict(id=b, name_sr="Пумпа", name_en="My pump"),
         dict(id=c, name_zh=ZH, name_en="Manual"), dict(id=d, text="球磨机"))
    assert names(a) == (ZH, "Ručno", ANSWER["en"])
    assert names(b) == ("泵", "Pumpa", "My pump")
    assert names(c) == (ZH, ANSWER["sr"], "Manual")
    assert names(d)[2] == "ball mill"  # 术语表
    with SessionLocal() as db:
        assert set(db.scalars(select(Translation.text).where(Translation.wincc))) == {ZH}
    post(dict(id=a, name_en="Changed"), dict(id=b, name_zh="", name_sr="", name_en=""))
    assert names(a) == (ZH, "Ručno", "Changed") and names(b) == ("", "", "")


def test_partial_and_manual_edit_during_translation(ids, post, client, admin_h, monkeypatch):
    a, b, c, d = ids
    with SessionLocal.begin() as db:
        translations.remember(db, ZH, {"zh": ZH})
    post(dict(id=a, text=ZH), dict(id=b, text=ZH), dict(id=c, text=ZH))
    with SessionLocal.begin() as db:
        translations.remember(db, ZH, {"en": ANSWER["en"]})
    with SessionLocal() as db:
        assert db.scalars(select(Translation)).one().status == "pending"

    def during(jobs, glossary, **kw):
        assert jobs == [ZH]
        r = client.put(POINTS, headers=admin_h, json=[
            dict(id=a, name_en="Hand edit"), dict(id=b, name_zh="另一个点"), dict(id=c, name_sr="人工填写")])
        assert r.is_success
        post(dict(id=d, text=ZH))  # 请求发出以后才导入的也不能漏
        return [ANSWER]

    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator, "translate_phrases", during)
    service.translate_translations()
    assert names(a) == (ZH, ANSWER["sr"], "Hand edit")
    assert names(b) == ("另一个点", ZH, ZH)
    assert names(c) == (ZH, "人工填写", ANSWER["en"])
    assert names(d) == tuple(ANSWER.values())


def test_put_retry_and_latin(ids, post, client, admin_h, monkeypatch):
    a, b, c, d = ids
    queued = []
    monkeypatch.setattr(service, "enqueue_translations", lambda: queued.append(True))
    r = client.put(POINTS, headers=admin_h, json=[dict(id=a, name_zh=ZH)])
    assert r.is_success and names(a) == (ZH,) * 3 and queued == [True]
    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator, "translate_phrases", lambda *args, **kw: [ANSWER])
    service.translate_translations()
    assert names(a) == tuple(ANSWER.values())
    post(dict(id=b, text="  Струја \n\t  пумпе  "), dict(id=c, name_sr="Млин"), dict(id=d, text="长" * 1024))
    assert names(b) == ("Struja pumpe",) * 3 and names(c) == ("Mlin",) * 3
    assert names(d) == ("长" * 1024,) * 3


def test_put_unavailable(ids, client, admin_h, monkeypatch):
    def offline(*args, **kwargs):
        raise translator.TranslationError("offline")

    monkeypatch.setattr(service, "translate_text", offline)
    r = client.put(POINTS, headers=admin_h, json=[dict(id=ids[0], name_sr="Струја пумпе")])
    assert r.is_success and names(ids[0]) == ("Struja pumpe",) * 3
    with SessionLocal() as db:
        row = db.scalars(select(Translation)).one()
        assert row.text == "Struja pumpe" and row.status == "pending" and not row.wincc
    body = [dict(id=ids[1], name_zh="球磨机", name_sr="球磨机", name_en="球磨机")]
    r = client.put(POINTS, headers=admin_h, json=body)
    assert r.json()[0]["name_en"] == names(ids[1])[2] == "ball mill"


def test_registration_rollback(ids, post, monkeypatch):
    register = translations.register_wincc

    def fail(db, *args, **kwargs):
        register(db, *args, **kwargs)
        db.flush()
        raise RuntimeError("rollback")

    monkeypatch.setattr(translations, "register_wincc", fail)
    with pytest.raises(RuntimeError, match="rollback"):
        post(dict(id=ids[0], text=ZH, unit="A"))
    with SessionLocal() as db:
        point = db.get(WinccPoint, ids[0])
        assert not point.name_zh and not point.unit and not db.scalar(select(Translation.id))
        assert not db.scalar(select(AuditLog.id).filter_by(entity="wincc_point", entity_id=str(point.id)))


def test_fields_and_rollback(ids, post, client, admin_h, leader_h):
    a, b, *_ = ids
    fields = dict(unit="A", decimals=3, lo=1, hi=2, lo_delay=0, hi_delay=3600, alarm=True, active=False)
    assert post(dict(id=a, **fields)) == {"updated": 1}
    assert post(dict(id=a, **fields)) == {"updated": 0}
    with SessionLocal.begin() as db:
        row = db.get(WinccPoint, a)
        assert all(getattr(row, k) == v for k, v in fields.items())
        role = db.scalar(select(Role).filter_by(code="leader"))
        role.permissions = role.permissions | {"wincc.view": "all"}
        db.merge(WinccSource(code="Z", name="DEMO", allowed_ip="", deleted=True))
        db.get(WinccPoint, ids[-1]).source = "Z"
    first = dict(id=b, text=ZH)
    assert client.post(URL, json={"items": [first]}, headers=leader_h).status_code == 403
    post(first, dict(id=-1), status=404)
    assert post(first, dict(id=ids[-1]), status=409)["detail"] == "wincc point source is retired"
    post(status=422)
    post(first, first, status=422)
    assert client.post(URL, headers=admin_h, json={"items": [first], "bad": 0}).status_code == 422
    for bad in [dict(hi=1), dict(lo=None, hi=None), dict(decimals=16), dict(hi_delay=True), dict(lo_delay=3601),
                dict(alias="x"), dict(extra=True), dict(text=ZH, name_en=""), dict(text=None), dict(text=" \n"),
                dict(text="\0"), dict(text="长" * 1025), dict(text="Љ" * 513)]:
        post(first, dict(id=a, **bad), status=422)
    assert names(b) == ("", "", "")
    with SessionLocal() as db:
        assert db.get(WinccPoint, a).hi == 2 and not db.scalar(select(Translation.id))
    post(dict(id=a, lo=None))
    with SessionLocal() as db:
        row = db.get(WinccPoint, a)
        assert row.lo is None and row.hi == 2 and row.alarm


def test_large_import_and_queue_continues(ids, post, monkeypatch):
    with SessionLocal.begin() as db:
        db.add_all(WinccPoint(source="B", item_id=f"DEMO_BULK_{i}", kind="number") for i in range(5000))
        db.flush()
        query = select(WinccPoint.id).where(WinccPoint.item_id.startswith("DEMO_BULK_"))
        items = [dict(id=i, text=f"测点备注 {i}") for i in db.scalars(query)]
    post(*items, dict(id=ids[0]), status=422)
    queries = []

    def count(conn, cursor, sql, *args):
        if sql.startswith("SELECT"):
            queries.append(sql)

    conn = SessionLocal.kw["bind"]
    event.listen(conn, "before_cursor_execute", count)
    try:
        assert post(*items) == {"updated": 5000}
        assert len(queries) < 60
    finally:
        event.remove(conn, "before_cursor_execute", count)
    queued, batches = [], []

    def fail(batch, *args):
        batches.append(batch)
        raise RuntimeError("回填失败")

    monkeypatch.setattr(service, "enqueue_translations", queued.append)
    monkeypatch.setattr(texts, "fill_points", fail)
    service.translate_translations()
    assert len(queued) == len(batches) == 1 and len(batches[0]) == 40

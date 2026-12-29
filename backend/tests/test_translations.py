"""名称、画面、图纸共用译文，录入内容和试译不共用。"""

import hashlib
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from sqlalchemy import delete, inspect, select, text

from app import drawing_translate as drawing, migrate, translation_service as service, translations, translator
from app.db import SessionLocal, make_engine
from app.models import Department, DrawingText, Equipment, GlossaryTerm, SparePart, Translation, User, WinccPoint, WinccScreen
from app.wincc import texts
from .test_translation import fake, new_task  # noqa: F401

URL = "/api/translations"
WINCC = "/api/wincc/texts"
TERM = dict(zh="试用阀", sr="Čelični ventil", en="Test valve")


@pytest.fixture
def clean(client):
    with SessionLocal.begin() as db:
        db.execute(delete(Translation))
    yield
    with SessionLocal.begin() as db:
        db.execute(delete(Translation))
        db.execute(delete(GlossaryTerm).where(GlossaryTerm.zh.in_(["试用阀", "另一阀"])))
        db.execute(delete(DrawingText).where(DrawingText.text.like("试图%")))


def row_of(source):
    with SessionLocal() as db:
        return db.scalars(select(Translation).filter_by(text=source)).one()


def test_glossary_priority_conflict_and_sync(clean, client, admin_h):
    with SessionLocal.begin() as db:
        translations.remember(db, "试用阀", {"zh": "试用阀", "en": "Old"})
        translations.remember(db, "test valve", {"en": "Fallback"})
    res = client.post("/api/glossary", headers=admin_h, json=TERM)
    assert res.status_code == 201
    url = f'/api/glossary/{res.json()["id"]}'
    assert row_of("试用阀").status == "done"
    with SessionLocal() as db:
        inputs = ["试用阀", " ČELIČNI VENTIL ", "test valve"]
        assert translations.lookup(db, inputs) == dict.fromkeys(inputs, TERM)
    r = service.translate_text("TEST VALVE", shared=True)
    assert isinstance(r, translator.Translation) and (r.source_lang, r.en) == ("en", "TEST VALVE")
    assert client.put(url, headers=admin_h, json=TERM | {"sr": "Ventil"}).is_success
    assert row_of("试用阀").sr == "Ventil"
    file = "zh,sr,en\n试用阀,Kontrola,Test valve\n另一阀,Drugi,Test valve"
    assert client.post("/api/glossary/import", headers=admin_h, files={"file": ("t.csv", file)}).is_success
    row = row_of("试用阀")
    assert row.sr == "Kontrola"
    with SessionLocal() as db:
        assert translations.lookup(db, ["test valve"])["test valve"]["en"] == "Fallback"
        assert not translations.lookup(db, ["TEST VALVE"])
    edit = client.put(f"{URL}/{row.id}", headers=admin_h, json=TERM | {"sr": "Ручно"}).json()
    assert edit["manual"] and edit["sr"] == "Ručno" and not edit["wincc"]
    assert client.put(url, headers=admin_h, json=TERM).is_success
    with SessionLocal.begin() as db:
        translations.remember(db, "试用阀", TERM)
        assert translations.lookup(db, ["试用阀"])["试用阀"] == TERM
    assert row_of("试用阀").sr == "Ručno"


def test_equipment_reuse_and_store(clean, client, admin_h, fake):
    with SessionLocal.begin() as db:
        translations.remember(db, TERM["zh"], TERM)

    def create(name, lang="zh"):
        response = client.post("/api/equipment", headers=admin_h, json={
            "code": uuid.uuid4().hex[:10], "name": {lang: name}, "lang": lang})
        assert response.status_code == 201
        return client.get(f'/api/equipment/{response.json()["id"]}', headers=admin_h).json()["name"]

    assert create(TERM["zh"]) == TERM and not fake.calls
    assert create("Makeup tank", "en")["zh"] == "[zh]Makeup tank"
    assert row_of("Makeup tank").status == "done"
    assert create("Makeup tank", "en")["sr"] == "[sr]Makeup tank" and len(fake.calls) == 1
    with SessionLocal.begin() as db:
        point = WinccPoint(source="B", item_id="TEST_NAME", kind="number")
        db.add(point)
    res = client.put("/api/wincc/points", headers=admin_h, json=[dict(id=point.id, name_zh="测试测点")])
    assert res.json()[0]["name_en"] == "[en]测试测点"
    assert translations.values(row_of("测试测点")) == dict(zh="测试测点", sr="", en="")


@pytest.mark.parametrize("note", [TERM["zh"], "张师傅已检查"])
def test_notes_bypass_shared_translations(clean, fake, note):
    with SessionLocal.begin() as db:
        translations.remember(db, TERM["zh"], TERM)
        uid = db.scalar(select(User.id).filter_by(username="admin"))
        fields = dict(code=uuid.uuid4().hex, source_lang="zh", name_zh=TERM["zh"], note_zh=note,
                      created_by=uid, updated_by=uid)
        equipment = Equipment(**fields, area_zh="测试区域")
        spare = SparePart(**fields, department_id=db.scalar(select(Department.id).limit(1)))
        db.add_all([equipment, spare])

    assert service.translate_equipment(equipment.id) == service.translate_spare(spare.id) == "done"
    with SessionLocal() as db:
        for row in (db.get(Equipment, equipment.id), db.get(SparePart, spare.id)):
            assert row.name_en == TERM["en"] and row.note_en == "[en]" + note
        assert set(db.scalars(select(Translation.text))) == {TERM["zh"], "测试区域"}


def test_task_person_preview_and_limits(clean, client, admin_h, leader_h, fake):
    with SessionLocal.begin() as db:
        translations.remember(db, TERM["zh"], TERM)
    task = new_task(client, leader_h, content=TERM["zh"])
    assert task["content"]["en"] == "[en]试用阀"
    new_task(client, leader_h, content="紧固阀体")
    assert client.post("/api/workers", headers=admin_h, json={"name": "张小明", "team_id": 1}).is_success
    assert client.post("/api/translate", headers=admin_h, json={"text": "张小明"}).is_success
    service.translate_text("临时段落")
    for value in ("行一\n行二", "甲\r乙", "长" * 201):
        service.translate_text(value, shared=True)
    with SessionLocal() as db:
        assert db.scalars(select(Translation.text)).all() == [TERM["zh"]]


@pytest.mark.parametrize("lang, bad", [
    ("sr", "泵 P-4"), ("en", "Pump 泵 P-4"), ("en", "Pump Z-4"),
    ("sr", "Pumpa P-4 2"), ("zh", "泵 P-5"), ("en", 4),
])
def test_remember_filters_each_language(clean, lang, bad):
    good = dict(zh="泵 P-4", sr="Pumpa P-4", en="Pump P-4")
    source = good["zh"]
    answer = good | {lang: bad}
    assert not translations.valid(source, answer)
    with SessionLocal.begin() as db:
        translations.remember(db, source, answer)
    row = row_of(source)
    assert row.status == "partial" and translations.values(row) == good | {lang: ""}
    with SessionLocal.begin() as db:
        translations.remember(db, source, {lang: good[lang]})
    row = row_of(source)
    assert row.status == "done" and translations.values(row) == good


def test_concurrent_remember(clean):
    barrier = Barrier(2)

    def save(lang):
        with SessionLocal.begin() as db:
            barrier.wait(timeout=10)
            translations.remember(db, TERM["zh"], {"zh": TERM["zh"], lang: TERM[lang]})

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(save, ["en", "sr"]))
    with SessionLocal.begin() as db:
        translations.remember(db, TERM["zh"], {"en": "Other"})
    row = row_of(TERM["zh"])
    assert translations.values(row) == TERM and row.status == "done"


def test_translate_phrases_omitted_source(monkeypatch):
    def answer(messages, parse, **kwargs):
        return parse('{"items":[{"id":0,"source_lang":"zh","sr":"Struja","en":"Current"}]}')

    monkeypatch.setattr(translator, "_ask", answer)
    assert translator.translate_phrases(["电流"], []) == [dict(zh="电流", sr="Struja", en="Current")]


def test_partial_to_pending_and_fill_only_missing(clean, monkeypatch):
    with SessionLocal.begin() as db:
        translations.remember(db, "补水", dict(zh="补水", en="Makeup water"))
    assert row_of("补水").status == "partial"
    with SessionLocal.begin() as db:
        texts.register(db, [WinccScreen(name_zh="补水", data={"items": [{"label_zh": "球磨机"}]})])
    assert row_of("补水").status == "pending" and row_of("补水").wincc
    calls = []

    def answer(messages, parse, **kwargs):
        prompt = messages[0]["content"]
        assert "sentence case" in prompt and "Slurry pump" in prompt and "Muljna pumpa" in prompt
        assert "abbreviations" in prompt and "PLC" in prompt
        calls.extend(json.loads(messages[-1]["content"])["items"])
        return parse(json.dumps({"items": [dict(id=0, source_lang="zh", sr="Допуна")]}))

    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator, "_ask", answer)
    service.translate_translations()
    assert calls == [dict(id=0, text="补水", missing=["sr"])]
    assert translations.values(row_of("补水")) == dict(zh="补水", en="Makeup water", sr="Dopuna")
    assert row_of("球磨机").en == "ball mill"


def test_drawings_lookup_store_and_redo(clean, monkeypatch, client, admin_h):
    calls = []

    def labels(items, lang, glossary, **kwargs):
        calls.extend(items)
        return [dict(full="New", short="N", skip=False) for _ in items]

    monkeypatch.setattr(translator, "translate_labels", labels)
    with SessionLocal.begin() as db:
        translations.remember(db, "试图甲", dict(zh="试图甲", en="Old"))
        translations.remember(db, "试图乙", dict(zh="试图乙", sr="Proba"))
        translations.remember(db, "试图 7", dict(zh="试图 7"))
    # 人工编辑允许改编号，图纸复用时仍要自行校验。
    edit = dict(zh="试图 7", sr="试图 7", en="Wrong 8")
    assert client.put(f'{URL}/{row_of("试图 7").id}', headers=admin_h, json=edit).is_success
    assert translations.values(row_of("试图 7")) == edit
    items = [("试图甲", ""), ("试图乙", ""), ("试图甲", "near"), ("试图 7", "")]
    ids = drawing.request("en", items)
    assert drawing.translate_round("en", ids) == 4
    assert set(calls) == {("试图乙", ""), ("试图甲", "near")}
    with SessionLocal() as db:
        rows = drawing.fetch(db, "en", items)
        assert rows[items[0]].short == rows[items[0]].full == "Old"
        assert rows[items[3]].full == "" and rows[items[3]].attempts == 1
    row = row_of("试图乙")
    assert row.en == "New" and row.sr == "Proba" and row.status == "done"
    assert client.put(f"{URL}/{row.id}", headers=admin_h, json=TERM).is_success
    calls.clear()
    redo = items[:2] + [("球磨机", "")]
    drawing.translate_round("en", drawing.request("en", redo, redo=True))
    assert calls == [items[0]]
    with SessionLocal() as db:
        rows = drawing.fetch(db, "en", redo)
        assert [rows[i].full for i in redo] == ["New", TERM["en"], "ball mill"]
    assert row_of("试图甲").en == "Old"  # 图纸自己的重翻不改共用表已有的译文


def test_list_edit_retry_and_permissions(clean, client, admin_h, leader_h):
    with SessionLocal.begin() as db:
        for n, state in enumerate(["partial", "done", "done", "pending", "failed", "failed"]):
            db.add(Translation(text=f"短语{n}", key=translations.key_of(f"短语{n}"), status=state,
                               zh=f"中文{n}", en="AB%_" if n == 0 else "abXY", sr="Čep", attempts=2,
                               wincc=n == 5, manual=n == 2))

    def get(**params):
        return client.get(URL, headers=admin_h, params=params).json()

    data = get()
    assert (data["total"], data["pending"], data["failed"]) == (6, 1, 2)
    assert [i["text"] for i in data["items"]] == [f"短语{n}" for n in range(5, -1, -1)]
    assert get(state="auto", size=1, page=2)["items"] == data["items"][-1:]
    assert get(state="manual")["total"] == get(state="pending")["total"] == 1
    assert get(state="failed")["total"] == 2
    assert get(q="aB%_")["total"] == get(q="中文0")["total"] == get(q="短语1")["total"] == 1
    assert get(q="čEP")["total"] == 6
    assert client.get(URL + "?size=201", headers=admin_h).status_code == 422
    assert client.get(URL, headers=leader_h).status_code == 403
    assert client.put(URL + "/1", json=TERM, headers=leader_h).status_code == 403
    assert client.post(URL + "/retry", headers=leader_h).status_code == 403
    assert client.put(URL + "/0", headers=admin_h, json=TERM).json()["detail"] == "translation not found"
    assert len(client.get(WINCC, headers=admin_h).json()["items"]) == 1
    assert client.put(f'{WINCC}/{data["items"][1]["id"]}', headers=admin_h, json=TERM).status_code == 404
    assert client.post(WINCC + "/retry", headers=admin_h).json() == {"queued": 1}
    assert row_of("短语4").status == "failed"
    assert client.post(URL + "/retry", headers=admin_h).json() == {"queued": 1}
    assert row_of("短语4").attempts == 0 and get()["pending"] == 3


def test_migration_merges_drawings(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/translations.db")
    cfg = migrate.alembic_config()
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "0081")
        rows = [(f"文字{i}", "", "ok", "en", "Caption") for i in range(510)]
        rows += [("文字0", "", "ok", "sr", "Natpis"), ("文字1", "near", "ok", "sr", "Other"),
                 ("跳过", "", "failed", "en", "Old"), ("甲\n乙", "", "ok", "sr", "No"),
                 ("甲" * 201, "", "ok", "en", "Long"), ("乙" * 200, "", "ok", "en", "Ok"),
                 ("文字1", "", "ok", "sr", "a" * 201)]
        db.execute(text('INSERT INTO drawing_texts (text, near, status, lang, "full", key, created_at) '
                        'VALUES (:t, :near, :status, :lang, :v, :key, CURRENT_TIMESTAMP)'),
                   [dict(t=t, near=n, status=s, lang=l, v=v, key=drawing.key_of(t, n)) for t, n, s, l, v in rows])
        command.upgrade(cfg, "0082")
        result = {r.text: r for r in db.execute(select(Translation))}
        assert len(result) == 511 and result["文字1"].status == "partial" and result["文字1"].sr == ""
        row = result["文字0"]
        assert row.key == hashlib.sha256(row.text.encode()).hexdigest()
        assert (row.zh, row.sr, row.en, row.status, row.wincc) == ("文字0", "Natpis", "Caption", "done", False)
        command.downgrade(cfg, "0081")
        assert not inspect(db).has_table("translations")
        assert db.scalar(text("SELECT count(*) FROM drawing_texts")) == len(rows)
    engine.dispose()


def test_wincc_and_foreign_term_refresh(clean, client, admin_h):
    sources = [TERM["zh"], TERM["en"], TERM["sr"], "ČELIČNI VENTIL", "TEST VALVE"]
    with SessionLocal.begin() as db:
        db.add(GlossaryTerm(**TERM))
        for text in sources:
            db.add(Translation(key=translations.key_of(text), text=text, status="done", zh="旧", en="Old", sr="Star",
                               wincc=text == TERM["zh"], manual=text == "TEST VALVE"))
    with SessionLocal.begin() as db:
        translations.register_wincc(db, sources)
    for text in sources[:-1]:
        assert translations.values(row_of(text)) == TERM and row_of(text).wincc
    assert row_of("TEST VALVE").en == "Old"
    with SessionLocal.begin() as db:
        db.add(GlossaryTerm(zh="另一阀", sr="Drugi", en="Test valve"))
    with SessionLocal.begin() as db:
        term = db.scalar(select(GlossaryTerm).filter_by(zh=TERM["zh"]))
        row = db.scalar(select(Translation).filter_by(text=TERM["en"]))
        row.sr = "Ambiguous"
        db.flush()
        translations.sync_terms(db, [term], None)
        translations.register_wincc(db, sources)
    assert row_of(TERM["en"]).sr == "Ambiguous"
    url = f"/api/glossary/{term.id}"
    assert client.put(url, headers=admin_h, json=TERM | {"en": "New valve"}).is_success
    assert row_of(TERM["sr"]).en == row_of("ČELIČNI VENTIL").en == "New valve"
    assert row_of("TEST VALVE").en == "Old"


@pytest.mark.parametrize("part", [False, True])
def test_equipment_translation_locks_before_reread(clean, monkeypatch, part):
    from sqlalchemy.orm import Session
    from app.models import EquipmentPart

    with SessionLocal.begin() as db:
        uid = db.scalar(select(User.id).filter_by(username="admin"))
        row = Equipment(code=uuid.uuid4().hex, name_zh="球磨机", source_lang="zh", created_by=uid, updated_by=uid)
        db.add(row)
        db.flush()
        if part:
            row = EquipmentPart(equipment_id=row.id, name_zh="球磨机")
            db.add(row)
    original = Session.get
    locked = []

    def observe(db, model, ident, **kwargs):
        if model == type(row) and kwargs.get("with_for_update"):
            locked.append(db.get_bind().dialect.name != "sqlite" or
                          db.connection().connection.driver_connection.in_transaction)
        return original(db, model, ident, **kwargs)

    monkeypatch.setattr(Session, "get", observe)
    assert service.translate_equipment(row.id, part=part) == "done"
    assert locked == [True]

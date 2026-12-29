"""图纸翻译：查重（中英分开的图纸不重复翻译）、核对编号、PDF 原位换字、CAD 文字接口。"""
import json
import re
import uuid
from pathlib import Path
from types import SimpleNamespace

import httpx
import pymupdf
import pytest

from app import drawing_pdf, drawing_translate as dt, knowledge, translation_service, translator
from app.db import SessionLocal
from app.models import DrawingText, DrawingTranslation, EquipmentDoc, Translation, utcnow

TAGS = ["QF1", "KM1", "FR1", "M1", "X1:3", "KVV-2", "101", "103", "DQ-03"]
ZH = ["主断路器", "主接触器", "热继电器", "主电机 200kW"]
EN = ["Main breaker", "Main contactor", "Thermal relay", "Main motor 200kW", "Terminal wiring table"]


def make_pdf(*pages, rotate=0):
    doc = pymupdf.open()
    for texts in pages:
        page = doc.new_page(width=600, height=400)
        for n, text in enumerate(texts):
            page.insert_text((40 + n % 3 * 180, 40 + n // 3 * 50), text, fontname="china-s", fontsize=11)
        page.draw_line((20, 390), (580, 390))
        page.set_rotation(rotate)
    doc.set_metadata({"title": uuid.uuid4().hex})
    return doc.tobytes()


@pytest.fixture
def equip(client, admin_h):
    return client.post("/api/equipment", headers=admin_h, json={
        "code": "DT-" + uuid.uuid4().hex[:8], "name": {"en": "Mill"}, "lang": "en"}).json()


@pytest.fixture
def model(monkeypatch):
    """假的 DeepSeek：译文 = 固定前缀 + 原文里的编号。"""
    calls = []
    state = {"mode": "ok"}

    def answer(request):
        body = json.loads(request.content)
        items = json.loads(body["messages"][-1]["content"]).get("items")
        calls.append(items)
        if state["mode"] == "down":
            return httpx.Response(402, text="no credit")
        rows = []
        for it in items:
            tags = " ".join(re.findall(r"[A-Za-z0-9.:-]*\d[\w.:-]*", it["text"]))
            text = f"Word{uuid.uuid4().hex[:4].translate(str.maketrans('0123456789', 'ghijklmnop'))} {tags}".strip()
            if "word" in state:
                text = f"{state['word']} {tags}".strip()
            if state["mode"] == "wrong":
                text += " 999"
            rows.append({"id": it["id"], "skip": bool(it.get("near")), "full": text, "short": text})
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"items": rows})}}]})

    monkeypatch.setattr(translator, "is_configured", lambda: True)
    monkeypatch.setattr(translator.llm_config, "current", lambda: translator.llm_config.LLMConfig(
        provider="deepseek", base_url="https://api.deepseek.com", api_key="t", translate_model="m", analysis_model="m"))
    monkeypatch.setattr(translation_service, "client_factory", lambda: httpx.Client(transport=httpx.MockTransport(answer)))
    monkeypatch.setattr(translation_service, "enqueue_doc", lambda *_: None)
    with SessionLocal() as db:
        db.query(DrawingText).delete()
        db.query(Translation).delete()
        db.commit()
    state["calls"] = calls
    return state


def upload(client, h, equip, name, content, kind="manual"):
    r = client.post(f"/api/equipment/{equip['id']}/docs", headers=h, files={"file": (name, content)}, data={"kind": kind})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def ask(client, h, doc, lang="en", **more):
    path = f"/api/equipment/docs/{doc}/translation"
    assert client.post(path, headers=h, json={"lang": lang, **more}).status_code == 200
    return client.get(path, headers=h, params={"lang": lang}).json()


def text_of(content):
    with pymupdf.open(stream=content) as doc:
        return "\n".join(p.get_text() for p in doc)


@pytest.mark.parametrize("rotate", [0, 90])
def test_pdf_replaced_in_place(client, admin_h, equip, model, rotate):
    content = make_pdf(ZH + TAGS, rotate=rotate)
    doc = upload(client, admin_h, equip, "a.pdf", content)
    state = ask(client, admin_h, doc)
    assert (state["status"], state["info"]["replaced"], state["info"]["kept"]) == ("done", 4, 0)
    path = f"/api/equipment/docs/{doc}"
    new = text_of(client.get(path + "/file?lang=en", headers=admin_h).content).replace("\xa0", " ")
    assert not drawing_pdf.CJK.search(new) and "Machine translation" in new and "200kW" in new
    assert all(t in new for t in TAGS)
    assert client.get(path + "/file", headers=admin_h).content == content  # 原文件不动
    assert client.post(path + "/preview?lang=sr", headers=admin_h).status_code == 404  # 塞语还没做
    url = client.post(path + "/preview?lang=en", headers=admin_h).json()["url"]
    assert text_of(client.get(url).content).replace("\xa0", " ") == new
    asked = len(model["calls"])  # 另一份图上同样的字不再问模型
    other = upload(client, admin_h, equip, "b.pdf", make_pdf(ZH))
    assert ask(client, admin_h, other)["status"] == "done" and len(model["calls"]) == asked


def test_twins_are_not_translated_again(client, admin_h, equip, model):
    # 一个 PDF 里一页中文、一页英文
    doc = upload(client, admin_h, equip, "both.pdf", make_pdf(ZH + TAGS, EN + TAGS))
    state = ask(client, admin_h, doc)
    assert state["status"] == "skipped" and (state["twin"]["id"], state["twin"]["page"]) == (doc, 2)
    assert not model["calls"]
    assert ask(client, admin_h, doc, lang="sr")["status"] == "done"  # 英文版不算塞语版
    assert ask(client, admin_h, doc, anyway=True)["status"] == "done"


def test_twin_in_another_file(client, admin_h, equip, model):
    zh = upload(client, admin_h, equip, "主回路.pdf", make_pdf(ZH + TAGS))
    en = upload(client, admin_h, equip, "circuit.pdf", make_pdf(["Notes page"], EN + TAGS))
    state = ask(client, admin_h, zh)
    assert (state["status"], state["twin"]["id"], state["twin"]["page"]) == ("skipped", en, 2)
    assert client.delete(f"/api/equipment/docs/{en}", headers=admin_h).status_code == 204
    assert ask(client, admin_h, zh)["status"] == "done"  # 外文版删了：重新翻译


def test_text_with_translation_beside(client, admin_h, equip, model):
    doc = pymupdf.open()
    page = doc.new_page()
    for y, t in ((50, "启动按钮"), (64, "Start button"), (200, "停止按钮")):
        page.insert_text((50, y), t, fontname="china-s", fontsize=11)
    state = ask(client, admin_h, upload(client, admin_h, equip, "c.pdf", doc.tobytes()))
    assert (state["info"]["already"], state["info"]["replaced"]) == (1, 1)
    assert [i.get("near") for i in model["calls"][0]] == ["Start button", None]


def test_wrong_numbers_kept_and_ai_down(client, admin_h, equip, model):
    model["mode"] = "wrong"
    doc = upload(client, admin_h, equip, "d.pdf", make_pdf(ZH))
    assert ask(client, admin_h, doc)["status"] == "failed"  # 每条的编号都对不上：一条都不用
    model["mode"] = "down"
    state = ask(client, admin_h, doc)
    assert (state["status"], state["reason"]) == ("failed", "ai")
    model["mode"] = "ok"
    assert ask(client, admin_h, doc)["status"] == "done"


def test_not_translatable(client, admin_h, equip, model):
    assert ask(client, admin_h, upload(client, admin_h, equip, "e.pdf", make_pdf(EN)))["status"] == "none"
    many = upload(client, admin_h, equip, "f.pdf", make_pdf(*[ZH] * (dt.MAX_PAGES + 1)))
    assert ask(client, admin_h, many)["reason"] == "tooManyPages"
    word = upload(client, admin_h, equip, "g.txt", b"abc")
    assert client.post(f"/api/equipment/docs/{word}/translation", headers=admin_h, json={"lang": "en"}).status_code == 404


def test_drawings_translated_after_upload(client, admin_h, leader_h, equip, model):
    doc = upload(client, admin_h, equip, "h.pdf", make_pdf(ZH), kind="drawing")
    path = f"/api/equipment/docs/{doc}/translation"
    dt.kick()
    assert client.get(path, headers=admin_h, params={"lang": "en"}).json()["status"] == "pending"  # 先等同一批的外文版
    with SessionLocal() as db:
        db.query(DrawingTranslation).filter_by(doc_id=doc).update({"not_before": utcnow()})
        db.commit()
    dt.kick()
    assert client.get(path, headers=admin_h, params={"lang": "en"}).json()["status"] == "done"
    with SessionLocal() as db:
        folder = knowledge.file_path(db.get(EquipmentDoc, doc)).parent
    ask(client, admin_h, doc, redo=True)
    assert len(list(folder.glob("tr-*.pdf"))) == 1  # 重新翻译后旧的译文文件删掉
    manual = upload(client, admin_h, equip, "i.pdf", make_pdf(ZH))
    assert client.get(path.replace(str(doc), str(manual)), headers=admin_h, params={"lang": "en"}).json()["status"] == "new"


def test_redo_needs_upload_permission(client, admin_h, leader_h, equip, model):
    from .test_assistant import _set_perm

    doc = upload(client, admin_h, equip, "j.pdf", make_pdf(ZH))
    _set_perm(client, admin_h, "leader", "equipment.docs_upload", "none")
    try:
        assert ask(client, leader_h, doc)["status"] == "done"  # 能看的人都能要译文
        path = f"/api/equipment/docs/{doc}/translation"
        assert client.post(path, headers=leader_h, json={"lang": "en", "redo": True}).status_code == 403
    finally:
        _set_perm(client, admin_h, "leader", "equipment.docs_upload", "dept")


def test_cad_texts(client, admin_h, equip, model):
    doc = upload(client, admin_h, equip, "泵房配电 CN.dwg", uuid.uuid4().hex.encode())
    path = f"/api/equipment/docs/{doc}/texts"
    items = [["急停按钮 SB0", ""], ["启动", "Start"]]
    first = client.post(path, headers=admin_h, json={"lang": "en", "first": True, "items": items}).json()
    assert first["error"] is None and first["twin"] is None
    got = client.post(path, headers=admin_h, json={"lang": "en", "items": items}).json()["results"]
    assert got[0][0] == "ok" and "SB0" in got[0][1] and got[1][0] == "skip"
    twin = upload(client, admin_h, equip, "泵房配电_EN.dwg", uuid.uuid4().hex.encode())
    again = client.post(path, headers=admin_h, json={"lang": "en", "first": True, "items": items}).json()
    assert again["twin"]["id"] == twin
    model["mode"] = "down"
    down = [["新的文字", ""]]
    client.post(path, headers=admin_h, json={"lang": "sr", "first": True, "items": down})
    assert client.post(path, headers=admin_h, json={"lang": "sr", "items": down}).json()["error"] == "ai"
    big = [["字", ""]] * (dt.MAX_CAD_TEXTS + 1)
    assert client.post(path, headers=admin_h, json={"lang": "en", "items": big}).status_code == 400


def test_small_rules():
    assert dt._name("泵房配电图-中文版.dwg") == dt._name("泵房配电图 zh.dwg") == ("泵房配电图", "zh")
    assert dt._name("Screen 12.dwg") == ("screen12", None)
    assert dt.same_codes("断开 QF1，8s", "Open QF1, 8s") and not dt.same_codes("断开 QF1", "Open QF2")
    assert dt._points("不低于 0.15MPa", "ne ispod 0,15MPa") == "ne ispod 0.15MPa"
    assert dt.language(["Glavni prekidač", "Termički relej", "Nulti provodnik"]) == "sr"
    assert dt.language(EN) == "en" and dt.language(TAGS) is None and dt.language(ZH + EN) is None
    assert drawing_pdf.has_words("Start") and not drawing_pdf.has_words("QF1 KVV-2 ABB")


def test_failed_redo_keeps_old_translation(client, admin_h, equip, model):
    doc = upload(client, admin_h, equip, "k.pdf", make_pdf(ZH))
    path = f"/api/equipment/docs/{doc}/file?lang=en"
    assert ask(client, admin_h, doc)["status"] == "done"
    old = client.get(path, headers=admin_h).content
    model["mode"] = "down"  # AI 接口不通
    state = ask(client, admin_h, doc, redo=True)
    assert (state["status"], state["info"]["redo_failed"], state["info"]["replaced"]) == ("done", "ai", 4)
    assert client.get(path, headers=admin_h).content == old
    model["mode"] = "wrong"  # 新译文编号不对：用以前的
    state = ask(client, admin_h, doc, redo=True)
    assert (state["status"], state["info"]["replaced"], state["info"]["kept"]) == ("done", 4, 0)
    model["mode"] = "ok"
    state = ask(client, admin_h, doc, redo=True)
    assert state["status"] == "done" and "redo_failed" not in state["info"]


def test_damaged_pdf(tmp_path):
    """MuPDF 修复损坏的 PDF 时会输出提示，不能混进子进程的结果。"""
    f = tmp_path / "damaged.pdf"
    f.write_bytes(make_pdf(ZH)[:-400] + b"garbage")
    assert "主断路器" in [t for t, _ in dt._pdf(do="extract", path=str(f), max_pages=60)["pages"][0]]


def test_subprocess_gets_search_path(monkeypatch):
    """Windows 服务用基础 Python 启动，.venv 是 run_server.py 加进 sys.path 的：子进程也要拿到。"""
    monkeypatch.setattr(dt.sys, "path", [*dt.sys.path, "only-in-this-process"])
    seen = {}
    real = dt.subprocess.run
    monkeypatch.setattr(dt.subprocess, "run", lambda *a, **k: seen.update(k["env"]) or real([dt.sys.executable, "-c", "print('{}')"], capture_output=True))
    dt._pdf(do="extract")
    assert "only-in-this-process" in seen["PYTHONPATH"].split(dt.os.pathsep)


def test_automatic_limit_and_manual_takeover(client, admin_h, equip, model, monkeypatch):
    assert (dt.AUTO_PAGES, dt.MAX_PAGES) == (60, 500)

    def schedule(n):
        doc = upload(client, admin_h, equip, f"{n}.pdf", make_pdf(*[["泵"]] * n), "drawing")
        with SessionLocal() as db:
            db.query(DrawingTranslation).filter_by(doc_id=doc).update({"not_before": utcnow()})
            db.get(EquipmentDoc, doc).pages = None  # 上传时还不知道页数
            db.commit()
        return doc

    def state(doc):
        return client.get(f"/api/equipment/docs/{doc}/translation?lang=en", headers=admin_h).json()

    doc = schedule(61)
    assert state(doc)["progress"] == {"stage": "queued", "done": None, "total": None}
    dt.kick()
    assert state(doc) == {"status": "new", "reason": None, "info": {}, "twin": None, "progress": None}
    with SessionLocal() as db:
        assert not db.query(DrawingTranslation).filter_by(doc_id=doc).count()
        # 升级前已自动排队的图纸也不能直接按 500 页翻。
        now = utcnow()
        db.add(DrawingTranslation(doc_id=doc, lang="en", not_before=now, updated_at=now - dt.AUTO_DELAY))
        db.commit()
    dt.kick()
    assert state(doc)["status"] == "new"
    assert not model["calls"]
    assert ask(client, admin_h, doc, anyway=True)["info"]["pages"] == 61
    doc = schedule(60)
    dt.kick()
    assert state(doc)["status"] == "done"
    doc = schedule(62)
    assert ask(client, admin_h, doc)["info"]["pages"] == 62
    doc = schedule(63)
    real = dt._pdf

    def click_while_extracting(**job):
        if job.get("max_pages") == 60:
            with SessionLocal() as db:
                dt.ask(db, db.get(EquipmentDoc, doc), "en")
                db.commit()
        return real(**job)

    monkeypatch.setattr(dt, "_pdf", click_while_extracting)
    dt.kick()
    assert state(doc)["info"]["pages"] == 63


def test_pdf_500_and_retry_old_limit(client, admin_h, equip, model):
    doc = upload(client, admin_h, equip, "manual.pdf", make_pdf(["开关"], *[[]] * 498, ["电机"]))
    with SessionLocal() as db:
        db.add(DrawingTranslation(doc_id=doc, lang="en", status="failed", reason="tooManyPages"))
        db.commit()
    state = ask(client, admin_h, doc)
    assert state["status"] == "done" and state["progress"] is None
    assert state["info"]["pages"] == 500 and state["info"]["replaced"] == 2


def test_small_jobs_between_rounds(client, admin_h, equip, model, monkeypatch):
    large = upload(client, admin_h, equip, "big.pdf", make_pdf(*[[f"电机 {i}"] for i in range(61)]))
    small = [upload(client, admin_h, equip, f"s{i}.pdf", make_pdf([f"泵 {i}"])) for i in range(3)]
    with SessionLocal() as db:
        jobs = [dt.ask(db, db.get(EquipmentDoc, doc), "en", anyway=True) for doc in [large, *small]]
        jobs[0].status, jobs[0].attempts = "running", 1  # 上次停在中途
        db.commit()
    monkeypatch.setattr(dt, "BATCH", 5)
    original, steps = dt.translate_round, []

    def watch(lang, ids):
        active = [j for j in jobs if j.id in dt._progress]
        assert len(active) <= 2
        current = active[-1]
        if not steps:
            state = client.get(f"/api/equipment/docs/{large}/translation?lang=en", headers=admin_h).json()
            assert state["progress"] == {"stage": "translating", "done": 0, "total": 61}
        steps.append((current.doc_id, dt._progress[jobs[0].id]["done"]))
        if current.doc_id == small[0]:
            raise dt.Unavailable
        if current.doc_id == small[1]:
            raise RuntimeError("broken drawing")
        return original(lang, ids)

    monkeypatch.setattr(dt, "translate_round", watch)
    dt.kick()
    assert steps[:6] == [(large, 0), (small[0], 15), (large, 15), (small[1], 30), (large, 30), (small[2], 45)]
    assert not dt._progress
    with SessionLocal() as db:
        rows = [db.get(DrawingTranslation, j.id) for j in jobs]
        assert [(r.status, r.reason, r.attempts) for r in rows] == [
            ("done", None, 2), ("failed", "ai", 1), ("failed", "error", 1), ("done", None, 1)]
        assert rows[0].info["replaced"] == 61


@pytest.mark.parametrize("successes, outages, expected", [(0, 1, "failed"), (1, 3, "done"), (1, 4, "failed")])
def test_pdf_retries_same_round(client, admin_h, equip, model, monkeypatch, successes, outages, expected):
    doc = upload(client, admin_h, equip, "retry.pdf", make_pdf(ZH))
    monkeypatch.setattr(dt, "BATCH", 1)
    monkeypatch.setattr(dt, "PARALLEL", 1)
    monkeypatch.setattr(dt, "RETRY_DELAY", 0)
    original, calls = dt.translate_round, []

    def intermittent(lang, ids):
        calls.append(tuple(ids))
        if successes < len(calls) <= successes + outages:
            raise dt.Unavailable
        return original(lang, ids)

    monkeypatch.setattr(dt, "translate_round", intermittent)
    state = ask(client, admin_h, doc)
    assert state["status"] == expected
    if not successes:
        assert len(calls) == 1
    else:
        assert len(calls) >= 5 and calls[1:5] == [calls[1]] * 4
    if expected == "done":
        assert state["info"]["replaced"] == len(ZH) == len(set(calls))
    else:
        assert state["reason"] == "ai"


def test_twin_scores_and_ties():
    # 同分时取第一张外文页，同一外文页可以是多张中文页的最佳匹配。
    pages = [ZH + TAGS, ZH + TAGS, ZH + TAGS[:6], ZH + TAGS[:3], ZH + TAGS + ["X2"]]
    others = [EN + TAGS, EN + TAGS, EN + TAGS[:7]]
    assert dt.twin_pages(pages, others, "en") == {0: 0, 1: 0, 2: 2}


def test_twin_file_budget(monkeypatch):
    doc = EquipmentDoc(id=1, filename="zh.pdf")
    others = [EquipmentDoc(id=i, filename=f"{i}.pdf", path=f"{i}.pdf", content_type="application/pdf", pages=n)
              for i, n in enumerate([1, 500, 450, 499, None], 2)]
    monkeypatch.setattr(dt, "_siblings", lambda *_: others)
    tried = []

    def extract(path, max_pages, **kwargs):
        candidate = next(o for o in others if Path(path).name == o.path)
        tried.append(candidate.pages)
        if candidate.pages is None:
            return {"pages": [[]] * 499 + [[[t, ""] for t in EN + TAGS]]}
        return {"pages": [[]] * candidate.pages}

    monkeypatch.setattr(dt, "_pdf", extract)
    with SessionLocal() as db:
        assert dt.twin_file(db, doc, [ZH] * 400, "en") is None
    assert tried == [450, 499]
    tried.clear()
    with SessionLocal() as db:
        assert dt.twin_file(db, doc, [ZH + TAGS] * 500, "en") == (others[-1].id, 500)
    assert tried == [500, None]


@pytest.mark.parametrize("pages, limit", [(1, 60), (40, 80), (300, 500)])
def test_twin_file_page_limit(monkeypatch, pages, limit):
    doc = EquipmentDoc(id=1, filename="drawing.pdf")
    others = [EquipmentDoc(id=i, filename=f"{i}.pdf", path=f"{i}.pdf", content_type="application/pdf", pages=n)
              for i, n in enumerate([limit, limit + 1, None], 2)]
    monkeypatch.setattr(dt, "_siblings", lambda *_: others)
    tried = []

    def extract(path, max_pages, **kwargs):
        tried.append((Path(path).name, max_pages))
        return {"error": "tooManyPages"}

    monkeypatch.setattr(dt, "_pdf", extract)
    with SessionLocal() as db:
        assert dt.twin_file(db, doc, [ZH] + [EN] * (pages - 1), "en") is None
    assert tried == [("2.pdf", limit), ("4.pdf", limit)]


def test_render_timeout_keeps_old_file(client, admin_h, equip, model, monkeypatch):
    doc = upload(client, admin_h, equip, "timeout.pdf", make_pdf(ZH))
    assert ask(client, admin_h, doc)["status"] == "done"
    real = dt._pdf
    targets = []

    def timeout(**job):
        if job["do"] == "render":
            target = Path(job["target"])
            targets.append(target)
            target.write_bytes(b"partial")
            raise dt.subprocess.TimeoutExpired("pdf", 900)
        return real(**job)

    monkeypatch.setattr(dt, "_pdf", timeout)
    state = ask(client, admin_h, doc, redo=True)
    assert state["status"] == "done" and state["info"]["redo_failed"] == "error"
    assert not targets[0].exists() and state["progress"] is None


def find(client, h, equip, word):
    items = client.get(f"/api/equipment/{equip['id']}/docs/search", headers=h, params={"q": word}).json()["items"]
    return sum(i["total_pages_matched"] for i in items)


def test_search_reads_chinese_fonts_and_comments(client, admin_h, equip, model):
    """标准中文字体（国产 CAD、WPS 常用）以前读成乱码；SHX 字常在批注里；连字符有几种写法。"""
    doc = pymupdf.open(stream=make_pdf(["主断路器", "急停按钮", "KM1"], rotate=90))
    doc[0].add_rect_annot((50, 200, 150, 230)).set_info(content="热继电器 FR9 KVV\u00ad7")
    upload(client, admin_h, equip, "gb.pdf", doc.tobytes())
    for word in ("主断路器", "急停按钮", "km1", "KVV-7", "热继电器", "FR9"):
        assert find(client, admin_h, equip, word) == 1, word
    items = client.get(f"/api/equipment/{equip['id']}/docs/search", headers=admin_h, params={"q": "FR9"}).json()["items"]
    assert "KVV-7" in items[0]["hits"][0]["snippet"]


def test_reread_pdf(client, admin_h, equip, model):
    """升级后重新读一遍：乱码换掉；扫描件的 OCR 文字、读不了的文件保留原来的。"""
    good = upload(client, admin_h, equip, "good.pdf", make_pdf(ZH))
    scan = upload(client, admin_h, equip, "scan.pdf", make_pdf([]))
    gone = upload(client, admin_h, equip, "gone.pdf", make_pdf(TAGS))
    old = {good: "N;e乱码", scan: "识别的文字 " * 20, gone: "原来的文字"}
    with SessionLocal() as db:
        for doc_id, text in old.items():
            db.query(knowledge.EquipmentDocChunk).filter_by(doc_id=doc_id).delete()
            row = db.get(EquipmentDoc, doc_id)
            row.text_chars = 0
            knowledge._add_chunks(db, row, [(1, text)])
            row.text_status = "pending"
        knowledge.file_path(db.get(EquipmentDoc, gone)).unlink()
        db.commit()
    assert find(client, admin_h, equip, "识别的文字") == 1  # 还没重新读到时照样能搜
    knowledge.index_pending()
    assert find(client, admin_h, equip, "主断路器") == 1 and find(client, admin_h, equip, "乱码") == 0
    assert find(client, admin_h, equip, "识别的文字") == 1 and find(client, admin_h, equip, "原来的文字") == 1
    with SessionLocal() as db:
        assert {db.get(EquipmentDoc, d).text_status for d in old} == {"ok"}


def test_translation_search_and_redo(client, admin_h, equip, model):
    doc = upload(client, admin_h, equip, "switch.pdf", make_pdf(["主断路器"]))
    model["word"] = "Breaker"
    assert ask(client, admin_h, doc)["status"] == "done"
    assert find(client, admin_h, equip, "breaker") == 1
    with SessionLocal() as db:
        assert not knowledge.search(db, "breaker", [equip["id"]], lang="en")
        assert knowledge.search(db, "主断路器", [equip["id"]])
        row = db.get(EquipmentDoc, doc)
        row.text_status = "pending"
        db.commit()
    knowledge.index_pending(doc)
    assert find(client, admin_h, equip, "breaker") == 1
    model["mode"] = "down"
    assert ask(client, admin_h, doc, redo=True)["status"] == "done"
    assert find(client, admin_h, equip, "breaker") == 1
    model.update(mode="ok", word="Contactor")
    assert ask(client, admin_h, doc, redo=True)["status"] == "done"
    assert find(client, admin_h, equip, "breaker") == 0
    assert find(client, admin_h, equip, "contactor") == 1
    with SessionLocal() as db:
        tid = db.query(DrawingTranslation).filter_by(doc_id=doc).one().id
    dt._finish(tid, "skipped")
    assert find(client, admin_h, equip, "contactor") == 0
    assert find(client, admin_h, equip, "主断路器") == 1


def test_backfill_translations(client, admin_h, equip, model, monkeypatch):
    doc = upload(client, admin_h, equip, "before.pdf", make_pdf(ZH))
    with SessionLocal() as db:
        for lang, text in [("en", "Breaker"), ("sr", "Prekidac")]:
            path = f"{uuid.uuid4().hex}.pdf"
            (knowledge.root() / path).write_bytes(make_pdf([text]))
            db.add(DrawingTranslation(doc_id=doc, lang=lang, path=path, status="done"))
        db.commit()
    real = knowledge.extract
    reads = []

    def read(src, ext, **kwargs):
        reads.append(src)
        return real(src, ext, **kwargs)

    monkeypatch.setattr(knowledge, "extract", read)

    def pending():
        return client.get(f"/api/equipment/{equip['id']}/docs/search", headers=admin_h,
                          params={"q": "breaker", "doc_id": doc, "lang": "en"}).json()["pending"]

    assert pending()  # 页面据此提示「还在提取文字」并自动再找
    knowledge.index_pending()
    knowledge.index_pending()
    assert not pending()
    assert len(reads) == 2 and not model["calls"]
    for word in ("breaker", "prekidac"):
        assert find(client, admin_h, equip, word) == 1


def test_translation_read_failure(client, admin_h, equip, model, monkeypatch):
    doc = upload(client, admin_h, equip, "unreadable.pdf", make_pdf(ZH))
    reads = []

    def broken(src, ext, **kwargs):
        reads.append(src)
        raise knowledge.DocError("bad PDF")

    monkeypatch.setattr(knowledge, "extract", broken)
    assert ask(client, admin_h, doc)["status"] == "done"
    knowledge.index_pending()
    knowledge.index_pending()
    assert len(reads) == 1
    assert client.get(f"/api/equipment/docs/{doc}/file?lang=en", headers=admin_h).status_code == 200


def test_replaced_during_backfill(client, admin_h, equip, model, monkeypatch):
    doc = upload(client, admin_h, equip, "race.pdf", make_pdf(ZH))
    old, new = [f"{uuid.uuid4().hex}.pdf" for _ in range(2)]
    (knowledge.root() / old).touch()
    with SessionLocal() as db:
        row = DrawingTranslation(doc_id=doc, lang="en", path=old, status="done")
        db.add(row)
        db.commit()

    def read(src, ext, **kwargs):
        if src.name == old:
            # 模拟补读旧版未结束时，翻译线程已经提交并读完新版。
            assert not knowledge.index_translation(row.id)
            dt._finish(row.id, "done", path=new)
            assert src.exists()
            return [(1, "obsolete")], 1
        assert src.name == new
        return [(1, "latest")], 1

    monkeypatch.setattr(knowledge, "extract", read)
    knowledge.index_pending()
    assert not (knowledge.root() / old).exists()
    assert find(client, admin_h, equip, "obsolete") == 0
    assert find(client, admin_h, equip, "latest") == 1


def test_backfill_shares_time_budget(client, admin_h, equip, model, monkeypatch):
    doc = upload(client, admin_h, equip, "slow.pdf", make_pdf(ZH))
    with SessionLocal() as db:
        for lang in ("en", "sr"):
            db.add(DrawingTranslation(doc_id=doc, lang=lang, path=f"{lang}.pdf", status="done"))
        db.commit()
    now, reads = 0, []

    def read(src, ext, *, timeout):
        nonlocal now
        reads.append((src.name, timeout))
        if src.name == "en.pdf":
            now += 42
            return [(1, "motor")], 1
        now += timeout
        raise dt.subprocess.TimeoutExpired("pdf", timeout)

    # 不改其他模块用的系统时钟。
    monkeypatch.setattr(knowledge, "time", SimpleNamespace(monotonic=lambda: now))
    monkeypatch.setattr(knowledge, "extract", read)
    knowledge.index_pending()
    assert reads == [("en.pdf", 45), ("sr.pdf", 3)]
    knowledge.index_pending()
    knowledge.index_pending()
    assert reads == [("en.pdf", 45), ("sr.pdf", 3), ("sr.pdf", 45)]


def test_cad_search_translations(client, admin_h, equip, model, monkeypatch):
    from app.models import EquipmentDocChunk

    doc = upload(client, admin_h, equip, "pump.dxf", uuid.uuid4().hex.encode())
    items = [("水泵", ""), ("编号", "No."), ("接线", ""), ("P-398", "")]
    url = f"/api/equipment/docs/{doc}/cad-text"

    def submit(data=items):
        r = client.put(url, headers=admin_h, json={"items": data, "en": "FakeTranslation"})
        assert r.status_code == 200 and r.json()["text_status"] == "ok"
        return r.json()["langs"]

    def search(q, **params):
        result = client.get(f"/api/equipment/{equip['id']}/docs/search", headers=admin_h,
                            params={"q": q, "doc_id": doc, **params}).json()
        assert result["pending"] is False
        return [(h["lang"], h["page"]) for item in result["items"] for h in item["hits"]]

    def set_text(lang, i, status, full="", short=""):
        text, near = items[i]
        with SessionLocal() as db:
            row = dt.fetch(db, lang, [items[i]]).get(items[i])
            if not row:
                row = DrawingText(lang=lang, key=dt.key_of(text, near), text=text, near=near)
                db.add(row)
            row.status, row.full, row.short = status, full, short
            db.commit()

    for lang in ("en", "sr"):
        set_text(lang, 1, "skip")
        set_text(lang, 2, "failed")
    set_text("en", 0, "ok", "Water pump", "WP")
    set_text("sr", 0, "pending")
    assert submit() == ["en"]
    assert search("WP") == search("Water pump") == [("en", None)]
    assert search("P-398") == [(None, None)]
    assert not search("FakeTranslation") and not search("pump", lang="sr")
    with SessionLocal() as db:
        part = db.query(EquipmentDocChunk).filter_by(doc_id=doc, lang="en").one()
        assert part.text == "Water pump\nWP\n编号\n接线\nP-398"
        assert not knowledge.search(db, "Water", [equip["id"]])
    with monkeypatch.context() as m:
        m.setattr(knowledge, "_store_chunks", lambda *_: pytest.fail("相同的原文和译文不重写"))
        assert submit() == ["en"]

    set_text("sr", 0, "failed")
    assert submit() == ["en"]  # 没有一条 ok
    set_text("sr", 0, "ok", "Pumpa", "Pumpa")
    set_text("en", 0, "ok", "SparePump", "SparePump")
    assert submit(items[:-1]) == ["en"] and search("WP")  # 原文不同，连译文也不更新
    set_text("en", 2, "pending")
    assert submit() == ["en", "sr"] and search("WP") and not search("SparePump")
    assert search("Pumpa") == [("sr", None)]
    set_text("en", 2, "failed")
    assert submit() == ["en", "sr"] and not search("WP")
    assert search("SparePump") == [("en", None)]
    with SessionLocal() as db:
        assert db.query(EquipmentDocChunk).filter_by(doc_id=doc, lang="en").one().text == "SparePump\n编号\n接线\nP-398"
        db.delete(dt.fetch(db, "en", items)[items[2]])
        db.commit()
    set_text("en", 0, "ok", "Incomplete")
    assert submit() == ["en", "sr"] and search("SparePump") and not search("Incomplete")
    assert not model["calls"]


def test_complete_code_counts():
    assert not dt.same_codes("泵 P-1、P-10", "Pumps Q-1, P-10")
    assert not dt.same_codes("P-1 P-1", "P-1 Q-1")
    assert not dt.same_codes("泵 P-1", "Pump XP-1")
    assert not dt.same_codes("泵 P-1", "Pump P-1A")
    assert dt.same_codes("泵 P-1、P-10", "Pumps p - 10 and p- 1")
    assert dt.same_codes("断开 QF1", "Open q f 1")
    assert dt.same_codes("泵 P-10", "Pump p - 1 0")
    assert dt.same_codes("泵 1", "Pump 1")

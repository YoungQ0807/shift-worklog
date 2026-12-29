"""图纸翻译（用户 2026-12-24）：把图上的中文在原位置换成英语 / 塞语，原文件不动。

- **PDF**：服务器取文字和坐标 → 查重 → 翻译 → 写一份译文 PDF（`drawing_pdf.py`，在单独的子进程里跑）。
  「图纸」类上传后几分钟自动做英语；其他资料、塞语在有人点的时候做。
- **DXF / DWG**：服务器读不了 DWG，由看图人的浏览器取文字，来这里要译文，在浏览器里换字（前端 `cadTranslate.js`）。
- **不重复翻译**（中英分开的图纸）：
  1. 中文旁边紧挨着外文（上下两行、左右两处）→ 连外文一起给模型看，已经是译文的保留原样；
  2. 同一个 PDF 里一页中文一页外文 → 按图上的编号、线号对页，对得上的中文页不翻；
  3. 中文、外文各一个文件 → 同一台设备的资料里按编号对，或者文件名只差「中文 / 英文 / CN / EN」→ 不翻，直接指给那一份。
- 同样的文字全厂只翻一次（`drawing_texts`）。译文里的编号、数字和原文对不上的，不用，保留原文。
- 排队都存在库里，重启后接着做；只有一个后台线程，不和录入的翻译抢。
"""

import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import uuid
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from . import knowledge, translation_service, translations, translator
from .db import SessionLocal
from .drawing_pdf import CJK, WORD, has_words
from .models import DrawingText, DrawingTranslation, EquipmentDoc, utcnow

log = logging.getLogger(__name__)

LANGS = ("en", "sr")  # 目前只从中文翻出去
AUTO_PAGES = 60  # 上传后自动做英语
MAX_PAGES = 500  # 有人点了才翻大文件
MAX_CAD_TEXTS = 5000
MAX_TEXT = 1000
BATCH = 40  # 一次给模型几条
BATCH_CHARS = 2500
PARALLEL = 3  # 同时几个请求
TRIES = 3
RETRY_DELAY = 20  # 已经开翻的 PDF 遇到接口暂时不通，等几秒再试
AUTO_DELAY = timedelta(minutes=3)  # 等同一批的外文版也传上来，再判断要不要翻译


class Unavailable(Exception):
    """AI 接口连不上、没额度、没配置：不是内容的问题，整件事先停。"""


# ---------------- 文字：查以前的译文、翻译没翻过的 ----------------
def key_of(text: str, near: str) -> str:
    return hashlib.sha256(f"{text}\0{near}".encode()).hexdigest()


def fetch(db: Session, lang: str, items) -> dict[tuple[str, str], DrawingText]:
    """items：[(文字, 旁边的外文)]。返回已经有记录的（包括还没翻好的）。"""
    keys = {key_of(t, n): (t, n) for t, n in items}
    names, out = list(keys), {}
    for i in range(0, len(names), 500):
        for row in db.scalars(select(DrawingText).where(DrawingText.lang == lang, DrawingText.key.in_(names[i:i + 500]))):
            out[keys[row.key]] = row
    return out


_insert_lock = threading.Lock()


def request(lang: str, items, *, redo: bool = False) -> list[int]:
    """登记要翻译的文字：没有的新建，以前失败的（redo 时全部）重新排队。"""
    items = list(dict.fromkeys(items))
    waiting = []
    for start in range(0, len(items), 500):
        batch = items[start:start + 500]
        with _insert_lock, SessionLocal() as db:
            have = fetch(db, lang, batch)
            for t, n in batch:
                row = have.get((t, n))
                if row is None:
                    have[t, n] = DrawingText(lang=lang, key=key_of(t, n), text=t, near=n, redo=redo)
                    db.add(have[t, n])
                elif redo or row.status == "failed":
                    row.status, row.attempts, row.redo = "pending", 0, redo
            db.commit()
            waiting.extend(r.id for r in have.values() if r.status == "pending")
    return waiting


def _numbers(text: str) -> Counter:
    return Counter(re.findall(r"\d+(?:\.\d+)?", text))


def same_codes(source: str, target: str) -> bool:
    """编号、数字一个不多一个不少：接线图上错一个线号就会出事。"""
    def codes(text):
        return Counter(re.findall(r"[A-Z]+-?\d[\w-]*", text))

    source = CJK.sub(" ", source.upper())
    target = CJK.sub(" ", target.upper())
    tags = codes(source)
    if tags and tags != codes(target):
        # 只合并原编号内部的空白，不能把 Pump 1 当成 Pump1，或用 P-10 抵 P-1。
        for tag in sorted(tags, key=len, reverse=True):
            pattern = r"(?<![A-Z0-9_-])" + r"\s*".join(map(re.escape, tag)) + r"(?![A-Z0-9_-])"
            target = re.sub(pattern, tag, target)
        if tags != codes(target):
            return False
    return _numbers(source) == _numbers(target)


def _points(source: str, target: str) -> str:
    """塞语爱把 0.15 写成 0,15：按原文改回小数点。"""
    for number in set(re.findall(r"\d+\.\d+", source)):
        target = re.sub(rf"(?<![\d.,]){number.replace('.', ',')}(?!\d)", number, target)
    return target


def _store(row: DrawingText, answer: dict | None) -> bool:
    """只有这次通过校验的新译文才可存回共用表。"""
    row.attempts += 1
    if answer:
        answer = answer | {k: _points(row.text, answer[k]) for k in ("full", "short")}
    if answer and answer["skip"] and (row.near or has_words(row.text)):
        row.status, row.full, row.short = "skip", "", ""
        return False
    full = answer["full"] if answer else ""
    if full and not CJK.search(full) and same_codes(row.text, full):
        short = answer["short"]
        row.status, row.full = "ok", full
        row.short = short if not CJK.search(short) and same_codes(row.text, short) else full
        return True
    if row.attempts >= TRIES:
        row.status = "ok" if row.full else "failed"  # 重新翻译没成功的用以前的译文；没有的图上保留原文
    return False


_round = threading.Lock()


def translate_round(lang: str, ids: list[int] | None = None) -> int:
    """翻译一轮（最多 PARALLEL 批），返回处理了几条；没有要做的返回 0。接口不通抛 Unavailable。"""
    with _round, SessionLocal() as db:  # 两边同时要同一条时，后来的等一下就有了
        query = select(DrawingText).where(DrawingText.lang == lang, DrawingText.status == "pending")
        if ids is not None:
            query = query.where(DrawingText.id.in_(ids[:BATCH * PARALLEL * 4]))
        rows = list(db.scalars(query.order_by(DrawingText.id).limit(BATCH * PARALLEL)))
        if not rows:
            return 0
        glossary = translation_service.load_glossary(db)
        cached = {}
        for redo in (False, True):
            texts = [r.text for r in rows if not r.near and r.redo == redo]
            cached.update(translations.lookup(db, texts, manual_only=redo, glossary=glossary))
        hits = 0
        batches: list[list[DrawingText]] = []
        for row in rows:
            if not row.near and (full := cached.get(row.text, {}).get(lang)):
                _store(row, dict(full=full, short=full, skip=False))
                hits += 1
                continue
            if not batches:
                batches.append([])
            if batches[-1] and (len(batches[-1]) >= BATCH or sum(len(r.text) for r in batches[-1]) + len(row.text) > BATCH_CHARS):
                batches.append([])
            batches[-1].append(row)
        batches = batches[:PARALLEL]
        jobs = [[(r.text, r.near) for r in b] for b in batches]
        db.commit()  # 先保存命中的译文，等模型回答时不占着数据库
        if not jobs:
            return hits

        def call(job):
            with translation_service.client_factory() as client:
                return translator.translate_labels(job, lang, glossary, client=client)

        with ThreadPoolExecutor(PARALLEL) as pool:
            futures = [pool.submit(call, job) for job in jobs]
        errors = 0
        fresh = {}
        for batch, future in zip(batches, futures):
            try:
                answers = future.result()
            except translator.BadAnswer:
                answers = [None] * len(batch)  # 回答不合格：算一次失败，下次再试
            except translator.TranslationError as e:
                log.warning("drawing texts failed: %s", e)
                errors += 1
                continue
            for row, answer in zip(batch, answers):
                if _store(row, answer) and not row.near:
                    fresh[row.text] = row.full
        for text in sorted(fresh, key=translations.key_of):
            translations.remember(db, text, {"zh": text, lang: fresh[text]})
        db.commit()
        if errors == len(batches):
            raise Unavailable
        return hits + sum(map(len, batches))


# ---------------- 查重：有没有现成的外文版 ----------------
_SR_WORDS = {"za", "sa", "od", "do", "na", "iz", "motora", "napajanje", "ulja", "broj", "crtež", "crtez", "glavni", "pumpa",
             "strana", "razmera", "datum", "naziv", "prekidač", "kabl", "ormar", "relej", "upravljanje", "zaštita"}


def language(texts: list[str]) -> str | None:
    """一页外文是英语还是塞语；中文页、只有编号的页返回 None。"""
    joined = " ".join(texts)
    words = [w for t in texts if has_words(t) for w in WORD.findall(t)]
    if len(words) < 5 or len(CJK.findall(joined)) * 20 > sum(map(len, words)):
        return None
    small = Counter(w.lower() for w in re.findall(r"[^\W\d_]+", joined))
    hits = sum(n for w, n in small.items() if w in _SR_WORDS)
    return "sr" if re.search(r"[čćđšžČĆĐŠŽ]", joined) or hits * 12 > len(words) else "en"


def codes(texts: list[str]) -> set[str]:
    """一页上所有带数字的编号、线号、参数。中文版和外文版的这些是一样的。"""
    plain = re.sub(CJK, " ", " ".join(texts))
    return {w.strip(".,;:-/").upper() for w in re.findall(r"[A-Za-z0-9][\w./-]*", plain) if re.search(r"\d", w)}


def alike(a: set[str], b: set[str]) -> float:
    both = a & b
    tags = [c for c in both if re.search(r"[A-Z]", c)]
    if len(both) < 6 or len(tags) < 3:  # 编号太少，说明不了什么
        return 0
    return len(both) / len(a | b)


def twin_pages(pages: list[list[str]], other: list[list[str]], lang: str) -> dict[int, int]:
    """{中文页: 对应的外文页}。编号至少七成五相同，而且互为最像的一页。"""
    mine = {n: codes(p) for n, p in enumerate(pages) if any(CJK.search(t) for t in p)}
    theirs = {n: codes(p) for n, p in enumerate(other) if language(p) == lang}
    if not mine or not theirs:
        return {}
    best, reverse = {}, {}
    for a, x in mine.items():
        for b, y in theirs.items():
            # 交集最多和较小的集合一样大。只记各自的最高分，同分仍取第一张外文页。
            if min(len(x), len(y)) * 4 < max(len(x), len(y)) * 3:
                continue
            score = alike(x, y)
            if score >= 0.75:
                if a not in best or score > best[a][1]:
                    best[a] = b, score
                reverse[b] = max(score, reverse.get(b, 0))
    return {a: b for a, (b, score) in best.items() if score == reverse[b]}


_MARKS = {
    "zh": r"中文版?|中文图|汉语|chinese|chn|cn|zh|ch",
    "en": r"英文版?|英文图|英语|english|eng|en",
    "sr": r"塞文版?|塞语版?|塞尔维亚语|serbian|srpski|srb|sr",
}


def _name(filename: str) -> tuple[str, str | None]:
    """文件名去掉语言记号：('泵房配电图', 'en')。字母记号前后不能连着别的字母（SCREEN 里的 EN 不算）。"""
    stem, mark = Path(filename).stem.lower(), None
    for lang, words in _MARKS.items():
        def cut(m):
            nonlocal mark
            mark = lang
            return " "
        stem = re.sub(rf"(?<![a-z])(?:{words})(?![a-z])", cut, stem)
    return re.sub(r"[\W_]+", "", stem), mark


def twin_by_name(db: Session, doc: EquipmentDoc, lang: str) -> EquipmentDoc | None:
    stem, mark = _name(doc.filename)
    if not stem or mark not in (None, "zh"):
        return None
    for other in _siblings(db, doc):
        if _name(other.filename) == (stem, lang):
            return other
    return None


def _siblings(db: Session, doc: EquipmentDoc) -> list[EquipmentDoc]:
    return list(db.scalars(select(EquipmentDoc).where(
        EquipmentDoc.equipment_id == doc.equipment_id, EquipmentDoc.id != doc.id, EquipmentDoc.is_active.is_(True))
        .order_by(EquipmentDoc.id.desc()).limit(200)))


def twin_file(db: Session, doc: EquipmentDoc, pages: list[list[str]], lang: str) -> tuple[int, int] | None:
    """同一台设备的资料里有没有这份图纸的外文版：（资料 id, 从第几页开始）。每一张中文页都对得上才算。"""
    chinese = [n for n, p in enumerate(pages) if any(CJK.search(t) for t in p)]
    if named := twin_by_name(db, doc, lang):
        return named.id, 1
    # 小图纸查重时别把同设备的整本说明书都读一遍。
    max_pages = min(MAX_PAGES, max(AUTO_PAGES, 2 * len(pages)))
    others = [(o.id, knowledge.file_path(o), o.pages) for o in _siblings(db, doc)
              if o.content_type == "application/pdf" and (o.pages is None or len(chinese) <= o.pages <= max_pages)]
    others.sort(key=lambda o: o[2] - len(chinese) if o[2] is not None else MAX_PAGES)
    db.rollback()  # 下面要读文件，不占着数据库
    budget = 1000
    for oid, path, page_count in others[:30]:
        if budget < len(chinese):
            break
        if page_count and page_count > budget:
            continue
        limit = min(max_pages, budget)
        try:
            got = _pdf(do="extract", path=str(path), max_pages=limit, page_count=page_count)
        except (OSError, RuntimeError, subprocess.SubprocessError):
            budget -= page_count or limit
            continue
        if "error" in got:
            continue
        other = got["pages"]
        budget -= len(other)
        found = twin_pages(pages, [[t for t, _ in p] for p in other], lang)
        if chinese and len(found) == len(chinese):
            return oid, min(found.values()) + 1
    return None


# ---------------- PDF ----------------
def _pdf(*, page_count: int | None = None, timeout: float | None = None, **job) -> dict:
    """在低优先级的子进程里处理 PDF：大图不会卡住网站，处理崩了也不影响服务。"""
    flags = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == "win32" else {}
    # Windows 服务直接用基础 Python 跑（run_server.py），它自己找不到 .venv 里的包：把现在用的搜索路径带过去
    env = os.environ | {"PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    timeout = timeout or max(900, 8 * (page_count or job.get("max_pages", AUTO_PAGES)))
    done = subprocess.run([sys.executable, "-m", "app.drawing_pdf"], input=json.dumps(job).encode(), capture_output=True,
                          timeout=timeout, cwd=Path(__file__).resolve().parent.parent, env=env, **flags)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace")[-800:])
    return json.loads(done.stdout)


queue_lock = threading.RLock()  # 手动点翻译和领取、撤销、完成自动任务不能交错写 info


def _finish(tid: int, status: str, reason: str | None = None, info: dict | None = None, path: str | None = None) -> None:
    with queue_lock, SessionLocal() as db:
        row = db.get(DrawingTranslation, tid)
        old = row.path
        if status == "failed" and old and (knowledge.root() / old).is_file():  # 重新翻译没成功：接着用以前那份
            status, reason, info, path = "done", None, row.info | {"redo_failed": reason}, old
        row.status, row.reason, row.info = status, reason, info or {}
        row.path, row.redo = path, False
        if old != path:
            # 换文件和撤下旧文字一起提交，重启后也不会搜到上一版。
            knowledge.clear_chunks(db, row.doc_id, row.lang)
            row.indexed_path = None
        db.commit()
        if old and old != path:
            knowledge.remove_translation_file(old)
    if status == "done" and path:
        try:
            knowledge.index_translation(tid)
        except Exception:  # 译文已提交，索引写库失败由定时任务接着做
            log.exception("译文 %s 文字存储失败", tid)


# 单进程，只在内存里报进度。重启后按已经存好的词条重新算。
_progress: dict[int, dict] = {}


def progress(row: DrawingTranslation) -> dict | None:
    if row.status in ("pending", "running"):
        return _progress.get(row.id, {"stage": "queued", "done": None, "total": None})
    return None


def _report(tid: int, stage: str, done: int | None = None, total: int | None = None) -> None:
    _progress[tid] = {"stage": stage, "done": done, "total": total}


def translate_doc(tid: int, seen: set[int] | None = None) -> None:
    """做一份 PDF 的译文。"""
    with queue_lock, SessionLocal() as db:
        row = db.get(DrawingTranslation, tid)
        doc = db.get(EquipmentDoc, row.doc_id)
        if not doc.is_active:
            db.delete(row)
            db.commit()
            return
        if row.attempts >= TRIES:  # 做到一半服务就停了，连着三次：不再试
            db.rollback()
            return _finish(tid, "failed", "error")
        # 升级前已排队的任务没有 auto 标记，只有上传后自动翻译会延迟启动。
        if doc.kind == "drawing" and row.lang == "en" and not row.info and row.not_before > row.updated_at:
            row.info = {"auto": True}
        row.status, row.attempts = "running", row.attempts + 1
        doc_id = doc.id
        lang, anyway, redo, source = row.lang, row.anyway, row.redo, knowledge.file_path(doc)
        auto, page_count = row.info.get("auto"), doc.pages
        folder = Path(doc.path).parent
        db.commit()
    _report(tid, "extracting")
    if auto:
        got = _pdf(do="extract", path=str(source), max_pages=AUTO_PAGES)
        if got.get("error") == "tooManyPages":
            with queue_lock, SessionLocal() as db:
                row = db.get(DrawingTranslation, tid)
                if row.info.get("auto"):
                    db.delete(row)
                    db.commit()
                    return
            auto = False  # 读页数时有人点了翻译
    if not translator.is_configured():
        return _finish(tid, "failed", "config")
    if not auto:
        got = _pdf(do="extract", path=str(source), max_pages=MAX_PAGES, page_count=page_count)
    if "error" in got:
        return _finish(tid, "failed", got["error"])
    _report(tid, "checking")
    pages = [[(t[:MAX_TEXT], near) for t, near in p] for p in got["pages"]]
    del got
    chinese = [n for n, p in enumerate(pages) if any(CJK.search(t) for t, _ in p)]
    if not chinese:
        return _finish(tid, "none")
    twins: dict[int, int] = {}
    if not anyway:
        plain = [[t for t, _ in p] for p in pages]
        twins = twin_pages(plain, plain, lang)
        if len(twins) == len(chinese):
            return _finish(tid, "skipped", info={"twin": doc_id, "page": min(twins.values()) + 1})
        with SessionLocal() as db:
            if found := twin_file(db, db.get(EquipmentDoc, doc_id), plain, lang):
                return _finish(tid, "skipped", info={"twin": found[0], "page": found[1]})
        del plain
    total = len(pages)
    items = list(dict.fromkeys(i for n, p in enumerate(pages) if n not in twins for i in p if CJK.search(i[0])))
    del pages
    waiting = deque(request(lang, items, redo=redo))
    with SessionLocal() as db:  # 重启后接着做时不要再重翻一遍
        db.execute(update(DrawingTranslation).where(DrawingTranslation.id == tid).values(redo=False))
        db.commit()
    _report(tid, "translating", len(items) - len(waiting), len(items))
    succeeded = False
    while waiting:
        # 只查本轮的词条，浏览器或插队的小文件也可能已经翻好一部分。
        ids = [waiting.popleft() for _ in range(min(len(waiting), BATCH * PARALLEL))]
        # 第一轮就不通立即报错。中途断网，保留本轮的 id，最多重试三次。
        for retry in range(TRIES + 1):
            try:
                if translate_round(lang, ids):
                    succeeded = True
                break
            except Unavailable:
                if not succeeded or retry == TRIES:
                    raise
                if _stop.wait(RETRY_DELAY):
                    return  # 保持 running，重启时接着做
        with SessionLocal() as db:
            waiting.extend(db.scalars(select(DrawingText.id).where(
                DrawingText.id.in_(ids), DrawingText.status == "pending")))
        _report(tid, "translating", len(items) - len(waiting), len(items))
        if total > AUTO_PAGES and seen is not None and not _stop.is_set():
            _run_next(seen, small=True)
    texts, count = [], Counter()
    with SessionLocal() as db:
        for i in range(0, len(items), 500):
            for r in fetch(db, lang, items[i:i + 500]).values():
                count[r.status] += 1
                if r.status == "ok":
                    texts.append([r.text, r.near, r.full, r.short])
    info = {"pages": total, "twin_pages": len(twins), "already": count["skip"], "kept": count["failed"]}
    if not texts:
        return _finish(tid, "failed" if count["failed"] else "skipped", "error" if count["failed"] else None, info)
    target = folder / f"tr-{uuid.uuid4().hex}.pdf"
    _report(tid, "rendering")
    try:
        info |= _pdf(do="render", path=str(source), target=str(knowledge.root() / target), lang=lang, texts=texts,
                     skip_pages=sorted(twins), page_count=total)
    except BaseException:
        (knowledge.root() / target).unlink(missing_ok=True)
        raise
    _finish(tid, "done", info=info, path=target.as_posix())


def ask(db: Session, doc: EquipmentDoc, lang: str, *, anyway: bool = False, redo: bool = False,
        auto: bool = False) -> DrawingTranslation:
    """要一份译文：没有就排队；已有的不动，除非失败过、要重新翻译或要「照样翻译」。调用者提交后 kick()。"""
    row = db.scalar(select(DrawingTranslation).where(DrawingTranslation.doc_id == doc.id, DrawingTranslation.lang == lang))
    if row is None:
        row = DrawingTranslation(doc_id=doc.id, lang=lang, info={"auto": True} if auto else {})
        db.add(row)
    elif auto:
        return row
    elif row.status in ("pending", "running"):
        if row.info.get("auto"):
            row.info = {}
        row.not_before = utcnow()  # 自动排着队的，有人点了就马上做
        return row
    elif not (redo or row.status == "failed" or anyway and not row.anyway):
        return row
    row.status, row.reason, row.attempts = "pending", None, 0
    row.anyway, row.redo = anyway or bool(row.anyway), redo
    row.not_before = utcnow() + AUTO_DELAY if auto else utcnow()
    return row


def after_upload(db: Session, doc: EquipmentDoc) -> None:
    """「图纸」类的 PDF 上传后自动翻成英语（几分钟后，见 AUTO_DELAY）。"""
    if doc.kind == "drawing" and doc.content_type == "application/pdf" and translator.is_configured():
        ask(db, doc, "en", auto=True)


# ---------------- 后台线程 ----------------
_wake = threading.Event()
_stop = threading.Event()
_threads: list[threading.Thread] = []


def _run_next(seen: set[int], *, small: bool = False) -> bool:
    with SessionLocal() as db:
        query = select(DrawingTranslation.id).where(
            DrawingTranslation.status.in_(("pending", "running")), DrawingTranslation.not_before <= utcnow(),
            DrawingTranslation.id.not_in(seen))
        if small:
            query = query.join(EquipmentDoc).where(EquipmentDoc.pages <= AUTO_PAGES)
        tid = db.scalar(query.order_by(DrawingTranslation.not_before, DrawingTranslation.id).limit(1))
    if tid is None:
        return False
    seen.add(tid)
    try:
        translate_doc(tid, None if small else seen)  # 插队的任务不再让别的任务插队
    except Unavailable:
        _finish(tid, "failed", "ai")
    except Exception:  # noqa: BLE001  一份出错不能让线程退出
        log.exception("drawing translation %s failed", tid)
        _finish(tid, "failed", "error")
    finally:
        _progress.pop(tid, None)
    return True


def run_docs() -> None:
    """把到时间的译文都做完。"""
    seen: set[int] = set()
    while not _stop.is_set() and _run_next(seen):
        pass


ai_down = False  # 上一次替浏览器翻译时接口不通（有人重新点时清掉）


def run_texts() -> None:
    """浏览器要的 CAD 文字。PDF 的也可能在里面，谁先翻都一样。"""
    for lang in LANGS:
        try:
            while not _stop.is_set() and translate_round(lang):
                pass
        except Unavailable:  # 留在队里，下次定时再试；正在看图的人会看到提示
            global ai_down
            ai_down = True
            return


def _loop(job, wake: threading.Event) -> None:
    while not _stop.is_set():
        wake.wait()
        wake.clear()
        if _stop.is_set():
            return
        try:
            job()
        except Exception:  # noqa: BLE001
            log.exception("drawing translation worker")


_wake_texts = threading.Event()


def start() -> None:
    if _threads:
        return
    _stop.clear()
    for job, wake in ((run_docs, _wake), (run_texts, _wake_texts)):
        t = threading.Thread(target=_loop, args=(job, wake), name="drawing-translate", daemon=True)
        t.start()
        _threads.append(t)


def stop() -> None:
    _stop.set()
    _wake.set()
    _wake_texts.set()
    _threads.clear()


def kick(texts: bool = False) -> None:
    """有新的要做。没有后台线程时（测试）当场做完。"""
    if _threads:
        (_wake_texts if texts else _wake).set()
        return
    _stop.clear()
    if texts:
        run_texts()
    else:
        run_docs()

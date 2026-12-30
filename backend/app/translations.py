"""共用短译文。术语表优先，机器只能补空，WinCC 画面和测点用到的缺译才排队。"""

import hashlib

from sqlalchemy import and_, case, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from . import audit
from .db import begin_sqlite_write
from .drawing_pdf import CJK
from .models import GlossaryTerm, Translation, utcnow
from .translator import LANGS, to_latin


def eligible(text: str) -> bool:
    return len(text) <= 200 and bool(text.strip()) and "\0" not in text and text.splitlines() == [text]


def key_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def values(row) -> dict[str, str]:
    return {lang: getattr(row, lang) for lang in LANGS}


def _terms(glossary):
    # Python 的 casefold 也能在 SQLite 下匹配 Č、Š 等字母。
    terms = {}
    for row in glossary:
        item = values(row)
        for v in item.values():
            k = v.strip().casefold()
            if terms.setdefault(k, item) != item:
                terms[k] = None  # 同一种写法指向不同词条，不能猜
    return terms


def lookup(db, texts, *, manual_only=False, glossary=None) -> dict[str, dict[str, str]]:
    texts = {t for t in texts if eligible(t)}
    if not texts:
        return {}
    terms = _terms(glossary if glossary is not None else db.scalars(select(GlossaryTerm)))
    out = {t: v for t in texts if (v := terms.get(t.strip().casefold()))}
    keys = [key_of(t) for t in texts - out.keys()]
    for i in range(0, len(keys), 500):
        query = select(Translation).where(Translation.key.in_(keys[i:i + 500]))
        if manual_only:
            query = query.where(Translation.manual)
        for row in db.scalars(query):
            out[row.text] = values(row)
    return out


def _insert(db, table):
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    return insert(table)


def _valid_value(text: str, lang: str, value: object) -> bool:
    from .drawing_translate import same_codes  # drawing_translate 也用翻译队列

    if not isinstance(value, str) or not value.strip() or len(value) > 200 or "\0" in value:
        return False
    return (lang == "zh" or not CJK.search(value)) and same_codes(text, value)


def remember(db, text, values):
    if not eligible(text):
        return
    data = {}
    for lang in LANGS:
        value = values.get(lang)
        if isinstance(value, str):
            value = value.strip()
            if lang == "sr":
                value = to_latin(value)
        data[lang] = value if _valid_value(text, lang, value) else ""
    if not any(data.values()):
        return
    # 用冲突发生时的值判断是否还缺译，避免并发的两种图纸译文互相覆盖。
    stmt = _insert(db, Translation).values(key=key_of(text), text=text, **data,
                                           status="done" if all(data.values()) else "partial")
    cols = Translation.__table__.c
    merged = {k: case((cols[k] == "", stmt.excluded[k]), else_=cols[k]) for k in LANGS}
    complete = and_(*(v != "" for v in merged.values()))
    status = case((complete, "done"), (or_(cols.wincc, cols.status == "pending"), cols.status), else_="partial")
    stmt = stmt.on_conflict_do_update(
        index_elements=["key"], set_=dict(merged, status=status, updated_at=utcnow()),
        where=and_(~cols.manual, or_(*(cols[k] == "" for k, v in data.items() if v))))
    row = db.scalar(stmt.returning(Translation), execution_options={"populate_existing": True})
    if row is not None:
        audit.log(db, user_id=None, action="translate", entity="translation", entity_id=row.id,
                  new={k: getattr(row, k) for k in LANGS})


def register_wincc(db, texts, *, wincc=True):
    """画面和测点共用队列，只有画面需要把译文发给所有看画面的人。"""
    by_key = {key_of(t): t for t in texts if eligible(t)}
    if not by_key:
        return
    terms = _terms(db.scalars(select(GlossaryTerm)))
    keys = sorted(by_key)
    cols = Translation.__table__.c
    status = case((cols.status == "partial", "pending"), else_=cols.status)
    stmt = _insert(db, Translation.__table__).on_conflict_do_update(
        index_elements=["key"], set_=dict(wincc=or_(cols.wincc, wincc), status=status, updated_at=utcnow()),
        where=or_(and_(wincc, ~cols.wincc), cols.status == "partial"))
    for i in range(0, len(keys), 500):
        batch = keys[i:i + 500]
        # 启动时跳过已经登记的，避免重复消耗 PostgreSQL 序列。
        existing = db.execute(select(cols.key, cols.wincc, cols.status,
                                     or_(*(cols[k] != "" for k in LANGS)).label("translated"))
                              .where(cols.key.in_(batch))).all()
        have = {r.key for r in existing if (r.wincc or not wincc) and r.status != "partial"}
        rows = [dict(key=k, text=by_key[k], wincc=wincc) for k in batch if k not in have]
        if rows:
            db.execute(stmt, rows)
        # 新原文仍由队列处理；已登记过的也可能留有旧机器译文。
        _refresh(db, {r.key: value for r in existing if r.translated
                      and (value := terms.get(by_key[r.key].strip().casefold()))}, None)


def sync_terms(db, terms, user_id):
    texts = {v for term in terms for v in values(term).values() if eligible(v)}
    if not texts:
        return
    db.flush()
    # 还要看本次导入之外的词条，避免外文重名时误改。
    glossary = _terms(db.scalars(select(GlossaryTerm)))
    matched, by_key = {}, {}
    for text in texts:
        folded = text.strip().casefold()
        if value := glossary.get(folded):
            matched[folded] = by_key[key_of(text)] = value
    # 画面登记按 casefold 匹配，改术语时同样覆盖原文大小写不同的画面。
    if matched:
        rows = db.execute(select(Translation.key, Translation.text).where(Translation.wincc, ~Translation.manual))
        for key, text in rows:
            if value := matched.get(text.strip().casefold()):
                by_key[key] = value
    _refresh(db, by_key, user_id)


def _refresh(db, by_key, user_id):
    keys = sorted(by_key)
    for i in range(0, len(keys), 500):
        begin_sqlite_write(db)
        query = select(Translation).where(Translation.key.in_(keys[i:i + 500]), ~Translation.manual)
        for row in db.scalars(query.order_by(Translation.key).with_for_update().execution_options(populate_existing=True)):
            term = by_key[row.key]
            if values(row) == term and row.status == "done":
                continue
            audit.log(db, user_id=user_id, action="update", entity="translation", entity_id=row.id,
                      old=values(row), new=term)
            row.zh, row.sr, row.en = term["zh"], term["sr"], term["en"]
            row.status, row.attempts = "done", 0


def valid(text: str, answer: dict) -> bool:
    return all(_valid_value(text, lang, answer.get(lang)) for lang in LANGS)

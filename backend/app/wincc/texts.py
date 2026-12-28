"""WinCC 画面只登记原文。人工填好的语言仍由前端直接显示。"""

import hashlib
import re

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from ..db import SessionLocal
from ..drawing_pdf import CJK
from ..models import WinccScreen, WinccText
from .screens import shapes


def source(zh, sr, en) -> str | None:
    """三种语言中只要有一处要查译文，查的就是同一个原文。"""
    zh, sr, en = (v.strip() if isinstance(v, str) else "" for v in (zh, sr, en))
    distinct = {zh, sr, en} - {""}
    if len(distinct) > 1 and zh and sr and en and not (CJK.search(sr) or CJK.search(en)):
        return None
    text = zh or sr or en
    if "\0" in text:
        return None
    if CJK.search(text):
        return text
    # 整段只是设备编号（如 PUMP-101A）时，即使前缀有三个字母也不用翻。
    if re.fullmatch(r"[A-Z._/-]*[0-9][A-Z0-9._/-]*", text):
        return None
    return text if any(text[i:i + 3].isalpha() for i in range(len(text) - 2)) else None


def collect(screen: WinccScreen) -> set[str]:
    result = {source(screen.name_zh, screen.name_sr, screen.name_en)}
    for item in shapes(screen.data):
        result.add(source(item.get("label_zh"), item.get("label_sr"), item.get("label_en")))
    return result - {None}


def register(db, screens):
    texts = {hashlib.sha256(t.encode()).hexdigest(): t for screen in screens for t in collect(screen)}
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(WinccText.__table__).on_conflict_do_nothing(index_elements=["key"])
    # 先排除已有的，避免每次启动都消耗 PostgreSQL 序列。并发插入按相同顺序取锁。
    keys = sorted(texts)
    for i in range(0, len(keys), 500):
        batch = keys[i:i + 500]
        have = set(db.scalars(select(WinccText.key).where(WinccText.key.in_(batch))))
        rows = [dict(key=k, text=texts[k]) for k in batch if k not in have]
        if rows:
            db.execute(stmt, rows)


def backfill():
    """启动时后台补登记旧画面，分批读，不取底图。"""
    from ..translation_service import enqueue_wincc_texts

    after = 0
    while True:
        with SessionLocal.begin() as db:
            rows = db.scalars(select(WinccScreen).where(WinccScreen.id > after)
                              .order_by(WinccScreen.id).limit(20)).all()
            if not rows:
                break
            register(db, rows)
            after = rows[-1].id
    enqueue_wincc_texts()


def valid(text: str, answer: dict | None) -> bool:
    from ..drawing_translate import same_codes  # drawing_translate 也用翻译队列

    if not answer:
        return False
    for lang in ("zh", "sr", "en"):
        value = answer.get(lang)
        if not isinstance(value, str) or not value.strip() or len(value) > 200 or "\0" in value:
            return False
        if (lang != "zh" and CJK.search(value)) or not same_codes(text, value):
            return False
    return True

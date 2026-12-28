"""WinCC 画面只登记原文。人工填好的语言仍由前端直接显示。"""

import re

from sqlalchemy import select

from .. import translations
from ..db import SessionLocal
from ..drawing_pdf import CJK
from ..models import WinccScreen
from .screens import shapes


def source(zh, sr, en) -> str | None:
    """三种语言中只要有一处要查译文，查的就是同一个原文。"""
    zh, sr, en = (v.strip() if isinstance(v, str) else "" for v in (zh, sr, en))
    distinct = {zh, sr, en} - {""}
    if len(distinct) > 1 and zh and sr and en and not (CJK.search(sr) or CJK.search(en)):
        return None
    text = zh or sr or en
    if not translations.eligible(text):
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
    translations.register_wincc(db, (t for screen in screens for t in collect(screen)))


def backfill():
    """启动时后台补登记旧画面，分批读，不取底图。"""
    from ..translation_service import enqueue_translations

    after = 0
    while True:
        with SessionLocal.begin() as db:
            rows = db.scalars(select(WinccScreen).where(WinccScreen.id > after)
                              .order_by(WinccScreen.id).limit(20)).all()
            if not rows:
                break
            register(db, rows)
            after = rows[-1].id
    enqueue_translations()

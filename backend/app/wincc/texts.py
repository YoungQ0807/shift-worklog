"""WinCC 画面只登记原文，测点的译文直接补到备注里。"""

import re

from sqlalchemy import func, select

from .. import audit, translations
from ..db import SessionLocal, begin_sqlite_write
from ..drawing_pdf import CJK
from ..models import WinccPoint, WinccScreen
from ..translator import LANGS
from .screens import shapes


def source(zh, sr, en, *, point=False) -> str | None:
    """三种语言中只要有一处要查译文，查的就是同一个原文。"""
    zh, sr, en = (v.strip() if isinstance(v, str) else "" for v in (zh, sr, en))
    distinct = {zh, sr, en} - {""}
    # 测点只填塞语、英语时，中文栏也会先放一份外文。
    missing_zh = point and zh in (sr, en) and not CJK.search(zh)
    if len(distinct) > 1 and zh and sr and en and not (missing_zh or CJK.search(sr) or CJK.search(en)):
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
        for var in item.get("vars") or []:
            result.add(source(var.get("label_zh"), var.get("label_sr"), var.get("label_en")))
        result.add(source(item.get("label_zh"), item.get("label_sr"), item.get("label_en")))
    return result - {None}


def register(db, screens):
    translations.register_wincc(db, (t for screen in screens for t in collect(screen)))


def point_names(row):
    return row.name_zh, row.name_sr, row.name_en


def point_source(row):
    text = source(*point_names(row), point=True)
    return text if text != row.item_id else None


def _matching(db, texts):
    # 与 source 一样按中、塞、英取第一个非空值。只取这一批，避免每轮读整张点表。
    trim = func.btrim if db.get_bind().dialect.name == "postgresql" else func.trim
    cols = WinccPoint.name_zh, WinccPoint.name_sr, WinccPoint.name_en
    first = func.coalesce(*(func.nullif(trim(col, " \t\r\n\u3000"), "") for col in cols))
    return first.in_(texts)


def point_snapshot(db, texts):
    p = WinccPoint
    query = select(p.id, p.name_zh, p.name_sr, p.name_en).where(_matching(db, texts))
    return {row.id: point_names(row) for row in db.execute(query)}


def fill_points(texts, before=None):
    """只补占位文字。等模型期间新导入的点也要查，不能只按之前的编号查。"""
    with SessionLocal.begin() as db:
        known = {t: v for t, v in translations.lookup(db, texts).items() if all(v.values())}
        if not known:
            return
        begin_sqlite_write(db)
        query = select(WinccPoint).where(_matching(db, known.keys())).order_by(WinccPoint.id).with_for_update()
        for row in db.scalars(query):
            text = point_source(row)
            if text not in known:
                continue
            names = point_names(row)
            saved = before.get(row.id, names) if before else names
            changes = {}
            for lang, value, old in zip(LANGS, names, saved):
                if value != old:  # 等翻译期间有人改过
                    continue
                if value.strip() in ("", text) or (lang != "zh" and CJK.search(value)):
                    changes["name_" + lang] = known[text][lang]
            audit.log_changes(db, row, changes, user_id=None, action="translate",
                              entity="wincc_point", entity_id=row.id)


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

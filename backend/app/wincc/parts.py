"""网页部件的白名单。只存可绘制的数据，图片按原始字节去重。"""

import base64
import hashlib
import io
import json
import re
from collections import Counter

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import delete, func, select, text

from .. import audit, translator
from ..db import begin_sqlite_write
from ..models import WinccPart, WinccPartImage, WinccPartVersion, WinccScreen
from .receiver import millis
from .screens import shapes

UID = re.compile("[a-z0-9]{12}")
HASH = re.compile("[a-f0-9]{64}")
PATH = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9 ,.+eE\s-]{1,4000}")
COLOR = re.compile("none|#[0-9a-fA-F]{6}")
ROLES = "body motor steel dark indicator hub blade inside shell rock roller mesh plate".split()
STYLE = " role fill stroke sw opacity"
NAMES = ("name_zh", "name_sr", "name_en")
LIMIT = 512 * 1024
TOTAL = 200 * 1024**2  # 图片随主库每天备份，连旧版一起最多这么大


def check(ok):
    if not ok:
        raise HTTPException(422, "invalid wincc part")


def fields(obj, required, optional=""):
    check(isinstance(obj, dict) and set(required.split()) <= obj.keys() <= set((required + " " + optional).split()))


def number(value, low=-4000, high=4000):
    # 双边界也拒绝 NaN 和无穷大，不把 bool 当整数。
    check(type(value) in (int, float) and low <= value <= high)


def string(value, limit):
    check(isinstance(value, str) and len(value) <= limit and "\0" not in value
          and not re.search(r"[\ud800-\udfff]", value))


def _shape(s, depth, counts):
    counts["total"] += 1
    check(depth <= 4 and counts["total"] <= 400 and isinstance(s, dict))
    t = s.get("t")
    if t == "group":
        fields(s, "t shapes", "anim cx cy dx dy dur show")
        if "anim" in s:
            check(s["anim"] in ("spin", "spinback", "flip", "shake", "slide", "blink", "move"))
        if "show" in s:
            states = s["show"] if isinstance(s["show"], list) else [s["show"]]
            check(all(v in ("run", "stop", "fault", "na") for v in states))
        number(s.get("dur", 1), 0.1, 60)
        check(isinstance(s["shapes"], list) and s["shapes"])
        for child in s["shapes"]:
            _shape(child, depth + 1, counts)
    elif t == "liquid":
        fields(s, "t d top bottom")
        counts["liquid"] += 1
        check(counts["liquid"] == 1)
    else:
        if t == "rect":
            fields(s, "t x y w h", "r" + STYLE)
        elif t == "circle":
            fields(s, "t x y r", STYLE)
        elif t == "ellipse":
            fields(s, "t x y rx ry", STYLE)
        elif t in ("line", "poly"):
            fields(s, "t pts", STYLE)
            pts = s["pts"]
            check(isinstance(pts, list) and (2 if t == "line" else 3) <= len(pts) <= 200)
            for pair in pts:
                check(isinstance(pair, list) and len(pair) == 2)
                for v in pair:
                    number(v)
        elif t == "path":
            fields(s, "t d", STYLE)
        elif t == "text":
            fields(s, "t x y text size", STYLE)
            string(s["text"], 40)
            check(s["text"])
            number(s["size"], 4, 200)
        else:
            raise HTTPException(422, "invalid wincc part")
        if "role" in s:
            check(s["role"] in ROLES)
        for key in ("fill", "stroke"):
            if key in s:
                check(isinstance(s[key], str) and COLOR.fullmatch(s[key]))
        number(s.get("sw", 0), 0, 40)
        number(s.get("opacity", 1), 0, 1)
    if "d" in s:
        check(isinstance(s["d"], str) and PATH.fullmatch(s["d"]))
    for key in ("x", "y", "cx", "cy", "dx", "dy", "top", "bottom"):
        if key in s:
            number(s[key])
    for key in ("w", "h", "r", "rx", "ry"):
        if key in s:
            number(s[key], 0)


def _image(value, uploads, references):
    check(isinstance(value, str))
    if HASH.fullmatch(value):
        references.add(value)
        return value
    check(len(value) <= 4 * ((LIMIT + 2) // 3) + 32)
    prefix, _, encoded = value.partition(",")
    check(prefix in ("data:image/png;base64", "data:image/jpeg;base64", "data:image/webp;base64"))
    mime = prefix[5:-7]
    try:
        raw = base64.b64decode(encoded, validate=True)
        check(0 < len(raw) <= LIMIT)
        digest = hashlib.sha256(raw).hexdigest()
        if digest in uploads:
            check(uploads[digest].mime == mime)
            return digest
        fmt = mime.split("/")[1].upper()
        with Image.open(io.BytesIO(raw), formats=[fmt]) as img:
            check(img.format == fmt and max(img.size) <= 2000)
            img.verify()
        with Image.open(io.BytesIO(raw), formats=[fmt]) as img:
            img.load()
    except HTTPException:
        raise
    except Exception as exc:
        # Pillow 各解码器对损坏文件抛出的异常种类不同。
        raise HTTPException(422, "invalid wincc part") from exc
    uploads[digest] = WinccPartImage(sha256=digest, mime=mime, content=raw)
    return digest


def size(data):
    return len(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode())


def content(item, uploads, references):
    names = {}
    for key in NAMES:
        value = item.get(key, "")
        string(value, 80)
        names[key] = value.strip()
    fallback = next((v for v in names.values() if v), None)
    check(fallback)
    names = {k: v or fallback for k, v in names.items()}
    names["name_sr"] = translator.to_latin(names["name_sr"])
    d = item["def"]
    check(isinstance(d, dict))
    common = "w h can kind "
    if d.get("kind") == "image":
        fields(d, common + "images frame", "words level")
    else:
        check(d.get("kind") == "shape")
        fields(d, common + "shapes", "words")
    for key in ("w", "h"):
        number(d[key], 20, 2000)
    can = d["can"]
    check(isinstance(can, list) and all(k in ("run", "level", "value") for k in can)
          and len(can) == len(set(can)))
    check(d.setdefault("words", "run") in ("run", "open"))
    if d["kind"] == "image":
        check(type(d["frame"]) is bool)
        fields(d["images"], "base", "run stop fault")
        d["images"] = {k: _image(v, uploads, references) for k, v in d["images"].items()}
        if "level" in d:
            box = d["level"]
            fields(box, "x y w h")
            for pos, dim in (("x", "w"), ("y", "h")):
                number(box[pos], 0, d[dim])
                number(box[dim], 0, d[dim])
                check(box[pos] + box[dim] <= d[dim])
    else:
        check(isinstance(d["shapes"], list) and d["shapes"])
        counts = Counter()
        for shape in d["shapes"]:
            _shape(shape, 1, counts)
        check(not counts["liquid"] or "level" in can)
    check(size(d) <= 200 * 1024)
    return dict(**names, definition=d)


def lock(db):
    # 总数、导入和共享图片回收都跨部件，空表也要串行。
    begin_sqlite_write(db)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("LOCK TABLE wincc_parts IN EXCLUSIVE MODE"))


def usage(db):
    query = select(WinccScreen.data).execution_options(yield_per=10)
    return Counter(s["type"][5:] for data in db.scalars(query)
                   for s in shapes(data) if (s.get("type") or "").startswith("part_"))


def get(db, uid, base=None):
    row = db.scalar(select(WinccPart).filter_by(uid=uid)) if UID.fullmatch(uid) else None
    if not row:
        raise HTTPException(404, "wincc part not found")
    if base is not None and row.version != base:
        raise HTTPException(409, "wincc part was changed by someone else")
    return row


def describe(row):
    return dict(version=row.version, **{k: getattr(row, k) for k in NAMES}, **{"def": row.definition})


def present(row, used):
    return dict(**describe(row), uid=row.uid, active=row.active, used=used[row.uid], updated_at=row.updated_at)


def images(db, uploads, references, definitions):
    # 导入选择保留原版时也检查哈希，但不写入被跳过的图片。
    needed = {key for d in definitions for key in d.get("images", {}).values()}
    if needed or references:
        existing = set(db.scalars(select(WinccPartImage.sha256).where(
            WinccPartImage.sha256.in_(needed | references))))
        check(references <= existing)
        new = [uploads[key] for key in needed - existing]
        if new:
            stored = db.scalar(select(func.coalesce(func.sum(func.length(WinccPartImage.content)), 0)))
            if stored + sum(len(i.content) for i in new) > TOTAL:
                raise HTTPException(409, "too many wincc parts")
        db.add_all(new)


def finish(db):
    db.flush()
    orphan = set(db.scalars(select(WinccPartImage.sha256)))
    # 只取 images，避免把所有历史的矢量图和图片正文装入内存。
    for model in (WinccPart, WinccPartVersion):
        if not orphan:
            break
        for refs in db.scalars(select(model.definition["images"])):
            if refs:
                orphan.difference_update(refs.values())
    keys = list(orphan)
    for i in range(0, len(keys), 500):
        db.execute(delete(WinccPartImage).where(WinccPartImage.sha256.in_(keys[i:i + 500])))
    db.commit()


def record(db, row, user_id, action, **extra):
    audit.log(db, user_id=user_id, entity="wincc_part", entity_id=row.uid, action=action,
              extra=dict(version=row.version, active=row.active, definition_bytes=size(row.definition),
                         images=len(row.definition.get("images", {})), **extra))


def save(db, row, data, user_id, action, **extra):
    values = dict(**data, user_id=user_id, updated_at=millis(), version=(row.version or 0) + 1)
    for key, value in values.items():
        setattr(row, key, value)
    db.add(row)
    db.flush()
    db.add(WinccPartVersion(part_id=row.id, **values))
    if row.version > 20:
        v = WinccPartVersion
        db.execute(delete(v).where(v.part_id == row.id, v.version <= row.version - 20))
    record(db, row, user_id, action, **extra)


def capacity(total):
    if total > 300:
        raise HTTPException(409, "too many wincc parts")

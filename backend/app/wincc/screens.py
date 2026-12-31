"""画面信号。文件编号只在一张画面的 tags 内有效，点编号在本库永久有效。"""

import hashlib
import json
from itertools import chain, islice

from sqlalchemy import select

from ..models import WinccPoint, WinccScreenCheck

PARAMS = {
    "run": ("runBit", "on", "inv"),
    "fault": ("faultBit", "invF"),
    "value": ("mul",),
    "level": ("min", "max"),
}


def shapes(data):
    return chain(data.get("items", []), data.get("pipes", []))


def waiting(data):
    return any(s.get("wait") or any(v.get("wait") for v in s.get("vars") or []) for s in shapes(data))


def indexed(data):
    return {str(s["id"]): s for s in shapes(data) if type(s.get("id")) in (str, int)}


def prune_checks(db, screen_id, data):
    ids = indexed(data)
    for check in db.scalars(select(WinccScreenCheck).filter_by(screen_id=screen_id)):
        if check.item_id not in ids:
            db.delete(check)


def point_ids(db):
    # 停用、隐藏都不撤销点的身份。不要按当前可见性筛选。
    p = WinccPoint
    return {(src, tag): pid for src, tag, pid in db.execute(select(p.source, p.item_id, p.id))}


def point_tags(db, ids=None):
    p = WinccPoint
    query = select(p.source, p.item_id, p.id)
    if ids is not None:
        query = query.where(p.id.in_(ids))
    return {pid: (src, tag) for src, tag, pid in db.execute(query)}


def resolve(data, points, tags=None):
    """原地处理请求数据或返回副本。只有导入时才把 bind 编号当作文件编号。"""
    bound = lost = 0
    waiting = set()
    for var in (v for s in shapes(data) for v in s.get("vars") or []):
        # 设备变量：导入时 point 是文件里的编号，和 bind 一样按来源、位号对上
        if var.get("point") is not None:
            var.pop("wait", None)
            if tags is None:
                continue
            pair = tags.get(str(var.pop("point")))
            if pair is None:
                lost += 1
                continue
            var["wait"] = list(pair)
        if var.get("wait"):
            pair = tuple(var["wait"])
            if pair in points:
                var["point"] = points[pair]
                del var["wait"]
                bound += 1
            else:
                waiting.add(pair)
    for shape in shapes(data):
        bind = shape.get("bind", {})
        wait = shape.get("wait", {})
        for key, params in PARAMS.items():
            if key in bind:
                wait.pop(key, None)
                if tags is None:
                    continue
                pair = tags.get(str(bind.pop(key)))
                if pair is None:
                    lost += 1
                    for param in params:
                        bind.pop(param, None)
                    continue
                wait[key] = list(pair)
            if key in wait:
                pair = tuple(wait[key])
                if pair in points:
                    bind[key] = points[pair]
                    del wait[key]
                    bound += 1
                else:
                    waiting.add(pair)
        if bind:
            shape["bind"] = bind
        if wait:
            shape["wait"] = wait
        else:
            shape.pop("wait", None)
    return dict(items=len(data.get("items", [])), pipes=len(data.get("pipes", [])),
                bound=bound, waiting=sorted(waiting), lost=lost)


def orebin_meters(shape):
    if shape.get("type") != "orebin":
        return ()
    return islice((v for v in shape.get("vars") or [] if v.get("show") is True), 12)


def _number(value):
    return int(value) if isinstance(value, float) and value.is_integer() else value


def signature(shape, by_id):
    # 用稳定的来源和位号表示同一个信号，使核对前后自动接点、再保存都不改变摘要。
    bind = shape.get("bind", {})
    wait = shape.get("wait", {})
    values = {}
    for key, params in PARAMS.items():
        if key in bind:
            values[key] = by_id.get(bind[key], bind[key])
        elif key in wait:
            values[key] = wait[key]
        for param in params:
            if param in bind:
                values[param] = _number(bind[param])
    if shape.get("type") == "orebin":
        high = shape.get("high")
        values["high"] = 9 if high is None else _number(high)
        values["vars"] = []
        for var in orebin_meters(shape):
            point = var.get("point")
            tag = by_id.get(point, point) if point is not None else var.get("wait")
            mul = var.get("mul")
            meter = [tag, 1 if mul is None else _number(mul)]
            if var.get("pos") is not None:  # 未设置位置时保留旧摘要
                meter.append(_number(var["pos"]))
            values["vars"].append(meter)
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()

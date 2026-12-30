"""外部读取和主动推送共用的点范围、实时快照。缓存不包含任何客户端权限。"""

import threading
import time

from sqlalchemy import select

from ..models import WinccPoint, WinccSource
from . import store
from .receiver import millis, source_version, state

_lock = threading.Lock()
_cached = None


def sources(db, selection):
    query = select(WinccSource).where(WinccSource.enabled, ~WinccSource.deleted)
    if selection.sources:
        query = query.where(WinccSource.code.in_(selection.sources))
    return {s.code: s for s in db.scalars(query.order_by(WinccSource.code))}


def point_query(selection, codes):
    p = WinccPoint
    query = select(p).where(p.active, p.source.in_(codes))
    if not selection.all_points:
        query = query.where(p.id.in_(selection.point_ids))
    return query


def _snapshot():
    global _cached
    with _lock:
        now = time.monotonic()
        if _cached is None or now - _cached[0] >= 1:
            _cached = now, store.history().live()
        return _cached[1]


def _live(db, configured):
    # 在借历史库连接前释放主库连接，避免并发请求占满同一个 PostgreSQL 连接池。
    db.commit()
    raw = _snapshot()
    now = millis()
    data = {}
    for code, s in configured.items():
        item = raw.get(code, {}) if s.key_enc else {}
        if "version" in item and item["version"] != source_version(s):
            item = {}
        data[code] = (state(item, now), item)
    return now, data


def status(db, selection):
    configured = sources(db, selection)
    now, data = _live(db, configured)
    return dict(now=now, sources=[
        dict(code=code, name=configured[code].name, state=st, last_at=item.get("last_at"),
             period_ms=item.get("period_ms", 1000))
        for code, (st, item) in data.items()
    ])


def latest(db, selection, ids=None, source=None):
    configured = sources(db, selection)
    if source:
        configured = {k: v for k, v in configured.items() if k == source}
    query = point_query(selection, configured)
    if ids is not None:
        query = query.where(WinccPoint.id.in_(ids))
    p = WinccPoint
    points = db.execute(query.with_only_columns(p.id, p.source, p.item_id, p.unit).order_by(p.id)).all()
    if ids is not None and len(points) != len(ids):
        return None
    # 与 app.js 的 newest() 一致，用同来源全部启用点的采样时钟（包括未授权输出的点）。
    if selection.all_points and ids is None:
        active = {str(point.id) for point in points}
    else:
        active = {str(i) for i in db.scalars(select(p.id).where(p.active, p.source.in_(configured)))}
    _, data = _live(db, configured)
    newest = {
        code: max((v[2] for pid, v in item.get("values", {}).items() if pid in active), default=0)
        for code, (_, item) in data.items()
    }
    rows = []
    for p in points:
        st, item = data[p.source]
        key = str(p.id)
        value, quality, at = item.get("values", {}).get(key, (None, None, None))
        good = quality is not None and quality & 192 == 192 and value is not None
        gap = max(5000, 3 * (item.get("period_ms") or 1000))
        fresh = good and st == "online" and at is not None and newest[p.source] - at <= gap
        alarm = item.get("alarms", {}).get(key)
        rows.append(dict(id=p.id, source=p.source, item_id=p.item_id, value=value if fresh else None,
                         quality=quality, good=good, fresh=fresh, at=at, unit=p.unit,
                         alarm=alarm if fresh and alarm in ("lo", "hi") else None))
    return rows

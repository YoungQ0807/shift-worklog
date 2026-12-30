"""只读的外部数据接口。独立令牌，不接受网页登录凭据。"""

import csv
import hashlib
import io
import math
import re
import threading
import time
from collections import OrderedDict, deque
from contextlib import contextmanager
from ipaddress import IPv4Address, IPv4Network
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select, update

from ..models import WinccAlarmLog, WinccEvent, WinccOutClient, WinccPoint
from ..wincc import output
from ..wincc.receiver import millis
from .wincc import DB, _current_faults, _fault_item, _range, _safe

router = APIRouter(prefix="/api/wincc-out/v1", tags=["wincc-out"])
_bearer = HTTPBearer(scheme_name="WinccOut", bearerFormat="mwo_…", auto_error=False)
Format = Literal["json", "csv"]
Source = Annotated[str | None, Query(pattern="^[A-Z]$")]
POINT_FIELDS = ("id", "source", "item_id", "alias", "name_zh", "name_sr", "name_en", "unit",
                "kind", "decimals", "lo", "hi")
VALUE_FIELDS = ("id", "source", "item_id", "value", "quality", "good", "fresh", "at", "unit", "alarm")

_lock = threading.Lock()
_requests = OrderedDict()
_failures = OrderedDict()
_history = threading.BoundedSemaphore(2)


def _busy(seconds):
    raise HTTPException(429, headers={"Retry-After": str(max(1, math.ceil(seconds)))})


def _limit(table, key, maximum):
    with _lock:
        now = time.monotonic()
        times = table.setdefault(key, deque())
        table.move_to_end(key)
        if len(table) > 2048:
            table.popitem(last=False)
        while times and times[0] <= now - 60:
            times.popleft()
        if len(times) >= maximum:
            _busy(times[0] + 60 - now)
        times.append(now)


@contextmanager
def _history_slot():
    if not _history.acquire(blocking=False):
        _busy(1)
    try:
        yield
    finally:
        _history.release()


def _ip_ok(ip, allowed):
    if not allowed:
        return True
    try:
        addr = IPv4Address(ip)
        return any(addr in IPv4Network(x, strict=False) for x in allowed)
    except ValueError:
        return False


def _access(scope):
    def authorize(request: Request, db: DB, auth: HTTPAuthorizationCredentials | None = Depends(_bearer)):
        ip = request.client.host if request.client else ""
        token = auth.credentials if auth else ""
        c = WinccOutClient
        row = None
        if re.fullmatch(r"mwo_[A-Za-z0-9_-]{43}", token):
            digest = hashlib.sha256(token.encode()).hexdigest()
            row = db.scalar(select(c).where(c.digest == digest))
        now = millis()
        if (not row or not row.enabled or row.expires_at is not None and row.expires_at <= now
                or not _ip_ok(ip, row.allowed_ips)):
            _limit(_failures, ip, 30)
            raise HTTPException(401, "invalid token", headers={"WWW-Authenticate": "Bearer"})
        history = scope == "history"
        _limit(_requests, (row.digest, history), 6 if history else 90)
        if scope not in row.scopes:
            raise HTTPException(403)
        if row.last_used_at is None or row.last_used_at <= now - 60000:
            db.execute(update(c).where(c.id == row.id, c.digest == row.digest,
                                      or_(c.last_used_at.is_(None), c.last_used_at <= now - 60000))
                       .values(last_used_at=now, last_ip=ip).execution_options(synchronize_session=False))
            db.commit()
        return row

    return Depends(authorize)


def _ids(points, maximum=5000):
    if points is None:
        return None
    try:
        ids = list(dict.fromkeys(map(int, points.split(","))))
    except ValueError:
        raise HTTPException(422) from None
    if not 1 <= len(ids) <= maximum or any(i <= 0 or i > 2147483647 for i in ids):
        raise HTTPException(422)
    return ids


def _csv(fields, rows):
    def chunks():
        out = io.StringIO(newline="")
        out.write("\ufeff")
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _safe(v) if isinstance(v, str) else v for k, v in row.items()})
            if out.tell() >= 65536:
                yield out.getvalue()
                out.seek(0)
                out.truncate()
        yield out.getvalue()

    return StreamingResponse(chunks(), media_type="text/csv")


@router.get("/status")
def status(db: DB, client: WinccOutClient = _access("status")):
    return output.status(db, client)


@router.get("/points")
def points(db: DB, client: WinccOutClient = _access("points"), format: Format = "json",
           source: Source = None, points: str | None = None):
    ids = _ids(points)
    query = output.point_query(client, output.sources(db, client))
    if source:
        query = query.where(WinccPoint.source == source)
    if ids is not None:
        query = query.where(WinccPoint.id.in_(ids))
    query = query.with_only_columns(*(getattr(WinccPoint, k) for k in POINT_FIELDS))
    rows = [dict(r) for r in db.execute(query.order_by(WinccPoint.id)).mappings()]
    if ids is not None and len(rows) != len(ids):
        raise HTTPException(404)
    return _csv(POINT_FIELDS, rows) if format == "csv" else JSONResponse(rows)


@router.get("/latest")
def latest(db: DB, client: WinccOutClient = _access("latest"), format: Format = "json",
           source: Source = None, points: str | None = None):
    rows = output.latest(db, client, _ids(points), source)
    if rows is None:
        raise HTTPException(404)
    return _csv(VALUE_FIELDS, rows) if format == "csv" else JSONResponse(rows)


@router.get("/history")
def history(db: DB, points: str, start: int, end: int, step: int | None = Query(None, ge=1),
            client: WinccOutClient = _access("history"), format: Format = "json"):
    ids = _ids(points, 8)
    with _history_slot():
        query = output.point_query(client, output.sources(db, client)).where(WinccPoint.id.in_(ids))
        if len(db.scalars(query).all()) != len(ids):
            raise HTTPException(404)
        result = _range(db, points, start, end, 1500, step, max_samples=500_000)
    if format == "json":
        return JSONResponse(result)
    rows = (dict(id=s["id"], at=t, avg=a, min=lo, max=hi) for s in result["series"]
            for t, a, lo, hi in zip(s["t"], s["avg"], s["min"], s["max"]))
    return _csv(("id", "at", "avg", "min", "max"), rows)


@router.get("/faults")
def faults(db: DB, client: WinccOutClient = _access("faults")):
    total, items = _current_faults(db, output.sources(db, client).values(), 500)
    return dict(now=millis(), total=total, items=items)


@router.get("/faults/history")
def fault_history(db: DB, client: WinccOutClient = _access("faults"),
                  start: int | None = Query(None, alias="from", ge=0, le=2**63 - 1),
                  end: int | None = Query(None, alias="to", ge=0, le=2**63 - 1),
                  limit: int = Query(100, ge=1, le=200)):
    h = WinccAlarmLog
    query = select(h).where(h.source.in_(output.sources(db, client)))
    if start is not None:
        query = query.where(h.at >= start)
    if end is not None:
        query = query.where(h.at < end)
    rows = db.scalars(query.order_by(h.at.desc(), h.id.desc()).limit(limit))
    return dict(items=[_fault_item(row) for row in rows])


@router.get("/events")
def events(db: DB, client: WinccOutClient = _access("events"), limit: int = Query(200, ge=1, le=1000)):
    e = WinccEvent
    codes = output.sources(db, client)
    match = output.point_query(client, codes).where(WinccPoint.source == e.source, WinccPoint.id == e.point_id)
    query = select(e).where(e.source.in_(codes), or_(e.point_id.is_(None), match.exists()))
    return db.scalars(query.order_by(e.at.desc(), e.id.desc()).limit(limit)).all()

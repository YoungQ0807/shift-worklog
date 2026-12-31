"""WinCC 网页接口。页面只能配置和读历史，不向采集机或 OPC 写值。"""

import base64
import csv
import io
import json
import math
import secrets
from copy import deepcopy
from datetime import datetime
from ipaddress import IPv4Address
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import (
    BaseModel, Field, FiniteFloat, StrictBool, StrictInt, StringConstraints, ValidationError, field_validator, model_validator,
)
from sqlalchemy import func, or_, select, text, tuple_, update
from sqlalchemy.orm import Session

from .. import analysis, audit, feishu, llm_config, permissions, secretbox, translation_service, translations, translator
from ..config import get_settings
from ..db import begin_sqlite_write, get_db
from ..models import (
    AppSetting,
    User,
    WinccAlarm,
    WinccAlarmLog,
    WinccBot,
    WinccEvent,
    WinccPart,
    WinccPartImage,
    WinccPartVersion,
    WinccPoint,
    WinccReport,
    WinccScreen,
    WinccScreenCheck,
    WinccSource,
    WinccTrendGroup,
)
from ..security import get_current_user, require_admin
from ..wincc import ai, parts, protocol, reports, screens as drawings, store, texts, views
from ..wincc.views import revision as _revision
from ..wincc.receiver import millis, source_version, state
from . import transfers, translation

router = APIRouter(prefix="/api/wincc", tags=["wincc"])
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
Language = Literal["zh", "sr", "en"]


def viewer(db: DB, user: User = Depends(get_current_user)):
    w = permissions.who(db, user)
    permissions.require(transfers.can_view(w, "wincc"))
    return w


View = Annotated[permissions.Who, Depends(viewer)]


def editor(w: View):
    permissions.require(w.has("wincc.edit"))
    return w.user.id


Edit = Annotated[int, Depends(editor)]


def importer(w: View):
    permissions.require(transfers.can_import(w, "wincc"))
    return w.user.id


Import = Annotated[int, Depends(importer)]


def _get(db, model, ident, lock=False):
    if lock:
        begin_sqlite_write(db)
    obj = db.get(model, ident, with_for_update=lock)
    if obj is None:
        if model is WinccScreen:
            raise HTTPException(404, "wincc screen not found")
        if model is WinccSource:
            raise HTTPException(404, "wincc source not found")
        raise HTTPException(404)
    return obj


def _sources(db):
    return db.scalars(select(WinccSource).where(~WinccSource.deleted).order_by(WinccSource.code)).all()


@router.get("/meta")
def meta(db: DB, w: View):
    return dict(
        can_edit=w.has("wincc.edit"),
        can_export=transfers.can_export(w, "wincc"),
        can_import=transfers.can_import(w, "wincc"),
        is_admin=w.is_admin,
        now=millis(),
        sources=[dict(code=s.code, name=s.name) for s in _sources(db)],
        feishu_ready=bool(feishu.targets(db, "wincc_report")),
        ai_ready=llm_config.current().configured,
    )


def _retired(db):
    return set(db.scalars(select(WinccSource.code).where(WinccSource.deleted)))


def _point(row, retired):
    return {c.name: getattr(row, c.name) for c in WinccPoint.__table__.columns} | dict(
        source_deleted=row.source in retired
    )


@router.get("/points")
def points(db: DB, w: View):
    retired = _retired(db)
    return [_point(p, retired) for p in db.scalars(select(WinccPoint).order_by(WinccPoint.id))]


class Names(BaseModel):
    name_zh: str = Field("", max_length=1024)
    name_sr: str = Field("", max_length=1024)
    name_en: str = Field("", max_length=1024)


class PointFields(Names):
    id: int
    unit: str = Field("", max_length=1024)
    decimals: int = Field(2, ge=0, le=15)
    lo: FiniteFloat | None = None
    hi: FiniteFloat | None = None
    alarm: bool = False
    active: bool = True
    lo_delay: int = 5
    hi_delay: int = 5

    @field_validator("lo_delay", "hi_delay", mode="before")
    @classmethod
    def delay(cls, v):
        if type(v) is not int or not 0 <= v <= 3600:
            raise HTTPException(422, "invalid wincc alarm delay")
        return v


class PointPatch(PointFields):
    alias: str = Field("", max_length=1024)


class ImportPoint(PointFields, extra="forbid"):
    text: str = Field("", min_length=1, max_length=1024)
    base: tuple[str, str, str] = ("", "", "")

    @field_validator("text", "name_zh", "name_sr", "name_en", "unit", mode="before")
    @classmethod
    def clean(cls, value, info):
        if not isinstance(value, str):
            return value
        if "\0" in value:
            raise ValueError("NUL")
        if info.field_name == "text":
            return translator.to_latin(" ".join(value.split()))
        return translator.to_latin(value) if info.field_name == "name_sr" else value

    @model_validator(mode="after")
    def one_format(self):
        if self.text and self.model_fields_set.intersection(Names.model_fields):
            raise ValueError("text and name")
        return self


class ImportPoints(BaseModel, extra="forbid"):
    items: list[ImportPoint] = Field(min_length=1, max_length=5000)

    @field_validator("items")
    @classmethod
    def unique_ids(cls, items):
        if len({p.id for p in items}) != len(items):
            raise ValueError("duplicate id")
        return items


def _lock_points(db, body):
    begin_sqlite_write(db)
    ids = {p.id for p in body}
    query = select(WinccPoint).where(WinccPoint.id.in_(ids)).order_by(WinccPoint.id).with_for_update()
    rows = {p.id: p for p in db.scalars(query)}
    if len(rows) != len(ids):
        raise HTTPException(404)
    retired = _retired(db)
    if any(p.source in retired for p in rows.values()):
        raise HTTPException(409, "wincc point source is retired")
    return rows, retired


def _update_point(db, uid, row, changes):
    changed = audit.log_changes(db, row, changes, user_id=uid, entity="wincc_point", entity_id=row.id)
    if changes.keys() & {"lo", "hi", "alarm"}:
        if row.lo is not None and row.hi is not None and row.lo >= row.hi:
            raise HTTPException(422, "wincc low limit must be below high limit")
        if row.alarm and row.lo is None and row.hi is None:
            raise HTTPException(422, "wincc alarm requires a limit")
    return changed


def _save_points(db, named):
    pending = {text for row in named if (text := texts.point_source(row))}
    translations.register_wincc(db, pending, wincc=False)
    db.commit()
    if pending:
        # 和翻译队列各自提交后都查一次，谁先提交都能补上。
        translation_service.fill_point_names(pending, {p.id: texts.point_names(p) for p in named})
        translation_service.enqueue_translations()


@router.post("/points/import")
def import_points(body: ImportPoints, db: DB, uid: Import):
    rows, _ = _lock_points(db, body.items)
    named, updated = [], 0
    for item in body.items:
        row = rows[item.id]
        changes = item.model_dump(exclude_unset=True, exclude={"id", "text", "base"})
        if item.text or item.model_fields_set.intersection(Names.model_fields):
            # 预览后译文刚写回来也算改过，整批重新核对。
            if "base" in item.model_fields_set and item.base != texts.point_names(row):
                raise HTTPException(409, "wincc point was changed by someone else")
            named.append(row)
            if item.text:
                if item.text not in texts.point_names(row):
                    changes.update(dict.fromkeys(Names.model_fields, item.text))
            else:
                names = {k: changes.get(k, getattr(row, k)) for k in Names.model_fields}
                original = next((v for v in names.values() if v.strip()), "")
                changes.update({k: v if v.strip() else original for k, v in names.items()})
        updated += _update_point(db, uid, row, changes)
    audit.log(db, user_id=uid, action="import", entity="wincc", entity_id="wincc_points",
              extra={"count": len(body.items), "updated": updated})
    _save_points(db, named)
    return {"updated": updated}


def _fill_point_names(fields, saved):
    if any(k.startswith("name_") for k in fields):
        # 先转写，翻译失败时三个栏位才能用同一段原文排队。
        if "name_sr" in fields:
            fields["name_sr"] = translator.to_latin(fields["name_sr"])
        names = translation_service.fill_names(
            {k: fields.get("name_" + k, saved["name_" + k]) for k in ("zh", "sr", "en")}
        )
        names["sr"] = translator.to_latin(names["sr"])
        fields.update({"name_" + k: v for k, v in names.items()})


@router.put("/points")
def put_points(body: list[PointPatch], db: DB, uid: Edit):
    # 翻译会单独写共用表，不能占着测点的写锁等模型。
    changesets = [p.model_dump(exclude_unset=True, exclude={"id"}) for p in body]
    named = [p.id for p in body if p.model_fields_set.intersection(Names.model_fields)]
    if named:
        saved = {r.id: {k: getattr(r, k) for k in Names.model_fields}
                 for r in db.scalars(select(WinccPoint).where(WinccPoint.id.in_(named)))}
        db.rollback()
        for patch, fields in zip(body, changesets):
            if patch.id in saved:
                _fill_point_names(fields, saved[patch.id])
    rows, retired = _lock_points(db, body)
    retry = []
    for patch, changes in zip(body, changesets):
        row = rows[patch.id]
        for key in changes.keys() - patch.model_fields_set:
            if getattr(row, key) != saved[patch.id][key]:
                del changes[key]  # 等翻译期间有人填过了
        old = texts.point_names(row)
        _update_point(db, uid, row, changes)
        if row.name_zh and row.name_zh == row.name_sr == row.name_en and old != texts.point_names(row):
            retry.append(row)
    _save_points(db, retry)
    if retry:
        # 命中已有译文时，回填在另一个事务里完成，返回前一起刷新。
        query = select(WinccPoint).where(WinccPoint.id.in_([p.id for p in retry]))
        db.scalars(query.execution_options(populate_existing=True)).all()
    return [_point(rows[p.id], retired) for p in body]


@router.get("/live")
def live(db: DB, w: View):
    now, sources, values = millis(), [], {}
    alarms = {}
    data = store.history().live()
    configured = _sources(db)
    statuses = []
    for s in configured:
        item = data.get(s.code, {}) if s.enabled and s.key_enc else {}
        if "version" in item and item["version"] != source_version(s):
            item = {}
        if status := item.get("fault_status"):
            status = dict(status, code=s.code)
            if now - status["status_at"] > 30000:
                status["state"] = "offline"
            statuses.append(status)
        sources.append(
            dict(
                code=s.code,
                state=state(item, now),
                last_at=item.get("last_at"),
                error=item.get("clock_error") or item.get("error", ""),
                clock_offset=item.get("clock_offset"),
                period_ms=item.get("period_ms", 1000),
                protocol=item.get("protocol", ""),
                points=item.get("points", len(item.get("values", {}))),
                good=item.get("good", 0),
                completeness=item.get("completeness", 0) if now - item.get("last_at", 0) < 3600000 else 0,
            )
        )
        values.update(item.get("values", {}))
        alarms.update({k: v for k, v in item.get("alarms", {}).items() if v in ("lo", "hi")})
    # 接收进程尚未重载或已停止时，也不能展示停用点的旧值。
    for pid in db.scalars(select(WinccPoint.id).where(~WinccPoint.active)):
        values.pop(str(pid), None)
        alarms.pop(str(pid), None)
    total, latest = _current_faults(db, configured, 1)
    faults = dict(total=total, latest=latest[0] if latest else None, sources=statuses)
    return dict(now=now, sources=sources, values=values, alarms=alarms, faults=faults)


def _fault_item(row):
    fields = ("id", "kind") if isinstance(row, WinccAlarmLog) else ("key", "since")
    return {k: getattr(row, k) for k in ("source", *fields, "at", "sev", "acked", "text", *protocol.ALARM_NAMES)}


def _current_faults(db, sources, limit):
    a = WinccAlarm
    enabled = [
        (a.source == s.code) & (a.version == source_version(s)) for s in sources if s.enabled and s.key_enc
    ]
    if not enabled:
        return 0, []
    # 只数未恢复的索引项，/live 最多取一条正文。
    where = (a.closed_at.is_(None), or_(*enabled))
    total = select(func.count()).select_from(a).where(*where).correlate(None).scalar_subquery()
    rows = db.execute(
        select(a, total).where(*where).order_by(a.started.desc(), a.source, a.key.desc()).limit(limit)
    ).all()
    return (rows[0][1] if rows else 0), [_fault_item(row) for row, _ in rows]


@router.get("/faults")
def faults(db: DB, w: View):
    total, items = _current_faults(db, _sources(db), 500)
    return dict(now=millis(), total=total, items=items)


@router.get("/faults/history")
def fault_history(
    db: DB, w: View,
    source: str = Query("", pattern="^[A-Z]?$"),
    q: str = Query("", pattern=r"^[^\x00]*$"),
    kind: Literal["", "in", "out", "ack", "event"] = "",
    start: int | None = Query(None, ge=0, le=2**63 - 1),
    end: int | None = Query(None, ge=0, le=2**63 - 1),
    before: str = Query("", pattern=r"^([0-9]{1,19}:[0-9]{1,19})?$"),
    limit: int = Query(100, ge=1, le=200),
):
    h = WinccAlarmLog
    query = select(h)
    if source:
        query = query.where(h.source == source)
    if kind:
        query = query.where(h.kind == kind)
    if start is not None:
        query = query.where(h.at >= start)
    if end is not None:
        query = query.where(h.at < end)
    if before:
        at, ident = map(int, before.split(":"))
        if at >= 2**63 or not 0 < ident < 2**63:
            raise HTTPException(422)
        query = query.where(tuple_(h.at, h.id) < tuple_(at, ident))
    if q:
        cols = (h.text, h.src, h.cond, h.cls, h.typ, h.area)
        if db.get_bind().dialect.name == "sqlite":  # SQLite 的 lower 只认 ASCII
            db.connection().connection.driver_connection.create_function("casefold", 1, str.casefold)
            query = query.where(or_(*(func.casefold(c).contains(q.casefold(), autoescape=True) for c in cols)))
        else:
            query = query.where(or_(*(c.icontains(q, autoescape=True) for c in cols)))
    rows = db.scalars(query.order_by(h.at.desc(), h.id.desc()).limit(limit + 1)).all()
    cursor = f"{rows[limit - 1].at}:{rows[limit - 1].id}" if len(rows) > limit else None
    return dict(items=[_fault_item(row) for row in rows[:limit]], next=cursor)


def _diagnosis(source, has_key, item, status, now, receiver_at):
    if not source.enabled:
        return "disabled", ""
    if not has_key:
        return "no_key", ""
    if status == "online":
        return None, ""
    if receiver_at is None or now - receiver_at > 30000:
        return "receiver", ""
    if (rejected := item.get("rejected")) and now - rejected[0] <= 60000:
        return rejected[1], rejected[2]
    if status in ("opc_error", "stale"):
        return "opc", item.get("error", "")
    return "none", ""


@router.get("/sources/diagnostics")
def diagnostics(db: DB, admin: Admin):
    now = millis()
    data = store.history().live()
    receiver_at = max((v["receiver_at"] for v in data.values() if "receiver_at" in v), default=None)
    result = []
    for source in _sources(db):
        item = data.get(source.code, {})
        if "version" in item and item["version"] != source_version(source):
            item = {}
        has_key = bool(source.key_enc and secretbox.decrypt(source.key_enc))
        if not source.enabled or not has_key:
            item = {"packet_at": data.get("", {}).get("arrivals", {}).get(source.allowed_ip)}
        status = state(item, now)
        reason, detail = _diagnosis(source, has_key, item, status, now, receiver_at)
        result.append(
            dict(
                code=source.code,
                state=status,
                last_at=item.get("last_at"),
                packet_at=item.get("packet_at"),
                reason=reason,
                detail=detail,
                receiver_at=receiver_at,
            )
        )
    return result


class TrendLast(BaseModel):
    point_ids: list[StrictInt] = Field(max_length=8)
    span: Literal[3600, 28800, 86400, 604800, 2592000]


class TrendGroup(TrendLast):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[^\x00]+$")]
    point_ids: list[StrictInt] = Field(min_length=1, max_length=8)


class TrendPatch(TrendGroup):
    # 只改名时不带点和时间，不覆盖同一账号在别的电脑上刚存的内容
    point_ids: list[StrictInt] | None = Field(None, min_length=1, max_length=8)
    span: Literal[3600, 28800, 86400, 604800, 2592000] | None = None


def _group(row):
    data = dict(point_ids=row.point_ids, span=row.span)
    if row.name:
        data.update(id=row.id, name=row.name)
    return data


@router.get("/trend-groups")
def trend_groups(db: DB, w: View):
    query = select(WinccTrendGroup).where(WinccTrendGroup.user_id == w.user.id).order_by(WinccTrendGroup.name)
    last, groups = None, []
    for row in db.scalars(query):
        if row.name:
            groups.append(_group(row))
        else:
            last = _group(row)
    return dict(last=last, groups=groups)


def _locked_groups(db, uid):
    # 锁账号，首次保存和检查数量上限时也能串行。
    begin_sqlite_write(db)
    db.scalar(select(User.id).where(User.id == uid).with_for_update())
    return db.scalars(select(WinccTrendGroup).where(WinccTrendGroup.user_id == uid)).all()


def _named_group(rows, ident):
    for row in rows:
        if row.name and row.id == ident:
            return row
    raise HTTPException(404, "wincc trend group not found")


def _save_group(db, uid, body, ident=None):
    rows = _locked_groups(db, uid)
    by_name = {r.name: r for r in rows}
    name = getattr(body, "name", "")
    if name:
        row = _named_group(rows, ident) if ident is not None else None
        if name in by_name and by_name[name] is not row:
            raise HTTPException(409, "duplicate wincc trend group")
        if row is None and len(by_name.keys() - {""}) >= 30:
            raise HTTPException(409, "too many wincc trend groups")
    else:
        row = by_name.get("")
    if body.point_ids is None:
        ids = row.point_ids
    else:
        ids = list(dict.fromkeys(body.point_ids))
        known = select(WinccPoint.id).where(WinccPoint.id.in_(ids))
        if any(i < 1 or i > 2147483647 for i in ids) or set(ids) != set(db.scalars(known)):
            raise HTTPException(404, "wincc point not found")
    fields = dict(name=name, point_ids=ids, span=body.span or row.span)
    if row is None:
        row = WinccTrendGroup(user_id=uid, **fields)
        db.add(row)
        db.flush()
        audit.log(db, user_id=uid, action="create", entity="wincc_trend_group", entity_id=row.id, new=fields)
    elif not audit.log_changes(db, row, fields, user_id=uid, entity="wincc_trend_group", entity_id=row.id):
        return _group(row)
    db.commit()
    return _group(row)


@router.put("/trend-groups/last")
def put_last(body: TrendLast, db: DB, w: View):
    return _save_group(db, w.user.id, body)


@router.post("/trend-groups")
def create_group(body: TrendGroup, db: DB, w: View):
    return _save_group(db, w.user.id, body)


@router.put("/trend-groups/{ident}")
def put_group(ident: int, body: TrendPatch, db: DB, w: View):
    return _save_group(db, w.user.id, body, ident)


@router.delete("/trend-groups/{ident}", status_code=204)
def delete_group(ident: int, db: DB, w: View):
    uid = w.user.id
    row = _named_group(_locked_groups(db, uid), ident)
    audit.log(db, user_id=uid, action="delete", entity="wincc_trend_group", entity_id=row.id, old=_group(row))
    db.delete(row)
    db.commit()


def _range(db, points, start, end, limit, step=None, *, max_samples=None):
    try:
        ids = list(dict.fromkeys(map(int, points.split(","))))
    except ValueError:
        raise HTTPException(422) from None
    if not 1 <= len(ids) <= 8 or any(i <= 0 or i > 2147483647 for i in ids) or not 0 <= start < end <= 253402300799999:
        raise HTTPException(422)
    start, end = (start + 999) // 1000, (end + 999) // 1000
    cfg = store.settings(db)
    age = millis() // 1000 - start
    minimum = 1
    if cfg["sec_days"] and age > cfg["sec_days"] * store.DAY:
        minimum = 60
    if cfg["minute_days"] and age > cfg["minute_days"] * store.DAY:
        minimum = 3600
    if step is None:
        desired = math.ceil((end - start) / limit)
        base = max(minimum, 3600 if desired >= 3600 else 60 if desired >= 60 else 1)
        step = max(1, math.ceil(desired / base)) * base
        if base == 1:
            sources = db.scalars(select(WinccPoint.source).where(WinccPoint.id.in_(ids)).distinct())
            changes = store.history().period_history()
            cycle = max(
                (seconds for src in sources for _, _, seconds in store.periods(changes[src], start, end)), default=1
            )
            step = math.ceil(step / cycle) * cycle
    else:
        base = 3600 if step % 3600 == 0 else 60 if step % 60 == 0 else 1
        if step < 1 or step > 2147483647 or (end - start) > step * limit or (end - start) // base > 2_000_000:
            raise HTTPException(422)
    if max_samples is not None and math.ceil((end - start) / base) * len(ids) > max_samples:
        raise HTTPException(422)
    # 桶以第一个可用的采样时间起算，不把范围之前的数据算进去。
    start = (start + base - 1) // base * base
    return store.history().trend(ids, start, end, step, base)


@router.get("/trend")
def trend(db: DB, w: View, points: str, start: int, end: int, max: int = Query(1500, ge=1, le=10000)):
    return _range(db, points, start, end, max)


def _safe(text):
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")) else text


@router.get("/export.csv")
def export(db: DB, w: View, points: str, start: int, end: int, step: int = Query(ge=1)):
    permissions.require(transfers.can_export(w, "wincc"))
    result = _range(db, points, start, end, 100000, step)
    ids = [s["id"] for s in result["series"]]
    tags = {p.id: p for p in db.scalars(select(WinccPoint).where(WinccPoint.id.in_(ids)))}
    # 每块最多约 64 KiB，避免长位号重复几十万次形成巨大的字符串。
    labels = {pid: [p.id, p.source, _safe(p.item_id), _safe(p.alias), _safe(p.unit)] for pid, p in tags.items()}

    def chunks():
        out = io.StringIO(newline="")
        out.write("\ufeff")
        writer = csv.writer(out)
        tz = get_settings().tz
        writer.writerow(["local_time", "utc_ms", "point_id", "source", "item_id", "alias", "unit", "avg", "min", "max"])
        for series in result["series"]:
            label = labels.get(series["id"])
            if label:
                for t, avg, low, high in zip(series["t"], series["avg"], series["min"], series["max"]):
                    local = datetime.fromtimestamp(t / 1000, tz).isoformat(sep=" ", timespec="seconds")
                    writer.writerow([local, t, *label, avg, low, high])
                    if out.tell() >= 65536:
                        yield out.getvalue()
                        out.seek(0)
                        out.truncate()
        yield out.getvalue()

    audit.log(
        db,
        user_id=w.user.id,
        action="export",
        entity="wincc_history",
        entity_id=0,
        new=dict(points=ids, start=start, end=end, step=step),
    )
    db.commit()
    return StreamingResponse(
        chunks(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=wincc.csv"}
    )


Num = Annotated[float, Field(strict=True, allow_inf_nan=False)]


Tag = tuple[
    Annotated[str, StringConstraints(pattern=r"^[A-Z]$")],
    Annotated[str, StringConstraints(min_length=1, max_length=1024, pattern=r"^[^\x00]+$")],
]


class Variable(BaseModel):
    """设备弹窗里的一个变量；show = 同时显示在画面上"""

    id: str = Field(max_length=40, pattern=r"^[\w-]+$")
    point: StrictInt | None = None
    wait: Tag | None = None
    label_zh: str = Field("", max_length=80)
    label_sr: str = Field("", max_length=80)
    label_en: str = Field("", max_length=80)
    unit: str = Field("", max_length=20)
    dec: StrictInt | None = Field(None, ge=0, le=6)
    mul: Num | None = None
    pos: Num | None = Field(None, ge=0, le=100)  # 物料计位置，占仓宽的百分比
    show: StrictBool = False


class Card(BaseModel):
    """画面上小面板相对设备左上角的位置"""

    dx: Num
    dy: Num


class Shape(BaseModel):
    """画面里的一台设备 / 一条管线。数值会拼进网页的 SVG，必须真的是数字；页面读取时按白名单再过一遍"""

    el: str | None = None
    type: str | None = Field(None, max_length=40, pattern=r"^\w+$")
    x: Num | None = None
    y: Num | None = None
    w: Num | None = None
    h: Num | None = None
    rot: Num | None = None
    neat: StrictBool = False  # 按新排法画（支腿竖直、名称让开），点过角度按钮才有
    rev: StrictBool = False  # 反向运行，只改动画方向
    size: Num | None = None
    thick: Num | None = None
    high: Num | None = Field(None, ge=0.1, le=10000)
    drop: Num | None = Field(None, ge=5, le=95)
    span: Num | None = Field(None, ge=0.5, le=1000)
    angle: Num | None = Field(None, ge=10, le=60)
    pts: list[tuple[Num, Num]] = []
    bind: dict[str, StrictBool | Num] = {}
    wait: dict[Literal["run", "fault", "value", "level"], Tag] = {}
    vars: list[Variable] = Field([], max_length=60)
    card: Card | None = None

    @field_validator("bind", mode="before")
    @classmethod
    def check_bind(cls, value):
        if isinstance(value, dict):
            for key, v in value.items():
                if isinstance(v, float) and not math.isfinite(v):
                    raise HTTPException(422)
                if key in drawings.PARAMS and type(v) is not int:
                    raise ValueError(key)
                if key in ("runBit", "faultBit") and (type(v) is not int or not 0 <= v <= 31):
                    raise ValueError(key)
                if key in ("on", "min", "max", "mul") and type(v) not in (int, float):
                    raise ValueError(key)
                if key in ("inv", "invF") and type(v) is not bool:
                    raise ValueError(key)
        return value


class Drawing(BaseModel):
    w: Num | None = None
    h: Num | None = None
    items: list[Shape] = []
    pipes: list[Shape] = []


class Screen(Names):
    sort: int = 0
    data: dict
    html: str = ""

    @field_validator("name_zh", "name_sr", "name_en")
    @classmethod
    def screen_name(cls, value, info):
        if "\0" in value:
            raise ValueError("name")
        return translator.to_latin(value.strip()) if info.field_name == "name_sr" else value.strip()

    @field_validator("html", mode="before")
    @classmethod
    def check_html(cls, value):
        if not isinstance(value, str) or chr(0) in value:
            raise HTTPException(422, "invalid wincc screen html")
        if len(value.encode()) > 3 * 1024**2:
            raise HTTPException(413, "wincc screen html exceeds 3 MB")
        return value

    @field_validator("data")
    @classmethod
    def drawing(cls, value):
        try:
            Drawing.model_validate(value)  # 保留前端扩展字段
        except ValidationError as exc:
            # 1e999 等会解析成无穷大，不能随校验错误原样写回 JSON。
            if any(e["type"] == "finite_number" for e in exc.errors()):
                raise HTTPException(422) from exc
            raise
        for shape in drawings.shapes(value):
            if "wait" in shape:
                for key in shape.get("bind", {}):
                    shape["wait"].pop(key, None)
                if not shape["wait"]:
                    del shape["wait"]
            for var in shape.get("vars", []):
                if var.get("point") is not None:
                    var.pop("wait", None)
        return value

    @model_validator(mode="after")
    def size(self):
        # 导入时同一长位号可以展开很多次，达到上限就停，避免一次拼出整个大字符串。
        encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        remaining = 1024**2
        for chunk in encoder.iterencode(self.data):
            remaining -= len(chunk.encode())
            if remaining < 0:
                raise ValueError("1 MB")
        return self


class Update(Screen):
    base_version: int


@router.get("/parts")
def list_parts(db: DB, w: View):
    used = parts.usage(db)
    return [parts.present(row, used) for row in db.scalars(select(WinccPart).order_by(WinccPart.id))]


@router.get("/parts/images/{sha256}")
def part_image(sha256: str, db: DB, w: View):
    image = db.get(WinccPartImage, sha256) if parts.HASH.fullmatch(sha256) else None
    if not image:
        raise HTTPException(404, "wincc part not found")
    return Response(image.content, media_type=image.mime, headers={
        "Cache-Control": "private, max-age=31536000, immutable",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'",
    })


@router.post("/parts")
def create_part(body: dict, db: DB, user_id: Edit):
    parts.fields(body, "def", "name_zh name_sr name_en")
    uploads, refs = {}, set()
    data = parts.content(body, uploads, refs)
    parts.lock(db)
    existing = set(db.scalars(select(WinccPart.uid)))
    parts.capacity(len(existing) + 1)
    uid = secrets.token_hex(6)
    while uid in existing:
        uid = secrets.token_hex(6)
    parts.images(db, uploads, refs, [data["definition"]])
    row = WinccPart(uid=uid, active=True)
    parts.save(db, row, data, user_id, "create")
    parts.finish(db)
    return parts.present(row, parts.usage(db))


@router.put("/parts/{uid}")
def update_part(uid: str, body: dict, db: DB, user_id: Edit):
    parts.fields(body, "def base_version active", "name_zh name_sr name_en")
    parts.check(type(body["active"]) is bool and type(body["base_version"]) is int)
    uploads, refs = {}, set()
    data = parts.content(body, uploads, refs)
    parts.lock(db)
    row = parts.get(db, uid, body["base_version"])
    parts.images(db, uploads, refs, [data["definition"]])
    row.active = body["active"]
    parts.save(db, row, data, user_id, "update")
    parts.finish(db)
    return parts.present(row, parts.usage(db))


@router.get("/parts/{uid}/versions")
def part_versions(uid: str, db: DB, w: View):
    row = parts.get(db, uid)
    v = WinccPartVersion
    query = (select(v, User.full_name, User.username).join(User, User.id == v.user_id)
             .where(v.part_id == row.id).order_by(v.version.desc()))
    return [dict(**parts.describe(item), at=item.updated_at, by=name or username)
            for item, name, username in db.execute(query)]


@router.post("/parts/{uid}/restore")
def restore_part(uid: str, body: dict, db: DB, user_id: Edit):
    parts.fields(body, "version base_version")
    parts.check(type(body["base_version"]) is int and type(body["version"]) is int
                and 1 <= body["version"] <= 2147483647)
    parts.lock(db)
    row = parts.get(db, uid, body["base_version"])
    old = db.scalar(select(WinccPartVersion).filter_by(part_id=row.id, version=body["version"]))
    if not old:
        raise HTTPException(404, "wincc part not found")
    data = {k: getattr(old, k) for k in (*parts.NAMES, "definition")}
    parts.save(db, row, data, user_id, "update", restored=old.version)
    parts.finish(db)
    return parts.present(row, parts.usage(db))


@router.delete("/parts/{uid}")
def delete_part(uid: str, db: DB, user_id: Edit, base_version: int | None = None):
    parts.lock(db)
    row = parts.get(db, uid, base_version)
    # 与 INSERT、SELECT FOR UPDATE 和整批画面导入互斥，持锁到删除提交。
    _lock_screens(db)
    if parts.usage(db)[uid]:
        raise HTTPException(409, "wincc part is in use")
    parts.record(db, row, user_id, "delete")
    db.delete(row)
    parts.finish(db)
    return {"ok": True}


@router.post("/parts/import")
def import_parts(body: dict, db: DB, user_id: Import):
    parts.fields(body, "items replace")
    items = body["items"]
    parts.check(type(body["replace"]) is bool and isinstance(items, list) and 1 <= len(items) <= 50)
    uploads, refs, incoming = {}, set(), {}
    for item in items:
        parts.fields(item, "uid def", "name_zh name_sr name_en base_version")
        parts.check(type(item.get("base_version", 1)) is int)
        uid = item["uid"]
        parts.check(isinstance(uid, str) and parts.UID.fullmatch(uid) and uid not in incoming)
        incoming[uid] = parts.content(item, uploads, refs)

    parts.lock(db)
    existing = set(db.scalars(select(WinccPart.uid)))
    parts.capacity(len(existing | incoming.keys()))
    definitions = []
    rows = {r.uid: r for r in db.scalars(select(WinccPart).where(WinccPart.uid.in_(list(incoming))))}
    results = []
    for uid, data in incoming.items():
        row = rows.get(uid)
        if row is None:
            row = WinccPart(uid=uid, active=True)
            result = "new"
        elif all(getattr(row, k) == v for k, v in data.items()):
            result = "same"
        else:
            result = "updated" if body["replace"] else "kept"
            if result == "updated":
                parts.get(db, uid, next(i for i in items if i["uid"] == uid).get("base_version"))
        if result in ("new", "updated"):
            definitions.append(data["definition"])
            parts.save(db, row, data, user_id, "import", result=result)
        results.append(dict(uid=uid, result=result, version=row.version))
    parts.images(db, uploads, refs, definitions)
    parts.finish(db)
    return {"results": results}


@router.get("/texts")
def list_texts(db: DB, w: View):
    return views.filter_texts(db, w, translation.list_rows(db, wincc=True))


@router.put("/texts/{id}")
def edit_text(id: int, body: translation.TextEdit, db: DB, uid: Edit):
    return translation.edit_row(db, id, body, uid, wincc=True)


@router.post("/texts/retry")
def retry_texts(db: DB, uid: Edit):
    return translation.retry_rows(db, uid, wincc=True)


@router.get("/screens")
def screens(db: DB, w: View):
    query = select(WinccScreen, WinccScreen.html.is_not(None)).order_by(WinccScreen.sort, WinccScreen.id)
    query = views.visible(db, w, query, WinccScreen.id)
    result = [_screen(row, present) for row, present in db.execute(query)]
    points = None
    for screen in result:
        if drawings.waiting(screen["data"]):
            if points is None:
                points = drawings.point_ids(db)
            screen["data"] = deepcopy(screen["data"])
            drawings.resolve(screen["data"], points)
    return result


def _screen(row, present):
    return {k: getattr(row, k) for k in ("id", "version", "sort", "name_zh", "name_sr", "name_en", "data")} | dict(
        has_html=present
    )


def _html_info(old, new):
    return dict(html_changed=old != new, html_bytes=len((new or "").encode()))


@router.get("/screens/{id}/html")
def screen_html(id: int, db: DB, w: View):
    query = select(WinccScreen.version, WinccScreen.html).where(WinccScreen.id == id)
    row = db.execute(views.visible(db, w, query, WinccScreen.id)).first()
    if not row:
        raise HTTPException(404, "wincc screen not found")
    return dict(id=id, version=row.version, html=row.html or "")


def _screen_counts(before, after):
    # data 是前端自定义对象。无编号的条目按位置比对，不向日志写入图形内容。
    def index(data, key):
        entries = data.get(key)
        if not isinstance(entries, list):
            return {}
        result = {}
        for pos, item in enumerate(entries):
            ident = item.get("id") if isinstance(item, dict) else None
            key = ("id", ident) if type(ident) in (str, int) else None
            if key is None or key in result:
                key = ("pos", pos)
            result[key] = item
        return result

    counts = {}
    for key in ("items", "pipes"):
        old, new = index(before, key), index(after, key)
        counts[key] = dict(
            added=len(new.keys() - old.keys()),
            removed=len(old.keys() - new.keys()),
            changed=sum(old[i] != new[i] for i in old.keys() & new.keys()),
        )
    return counts


def _save_screens(db, rows):
    texts.register(db, rows)
    db.commit()
    translation_service.enqueue_translations()


@router.post("/screens")
def create_screen(body: Screen, db: DB, uid: Edit):
    data = body.model_dump()
    data["html"] = body.html or None
    row = WinccScreen(**data)
    db.add(row)
    db.flush()
    audit.log(
        db,
        user_id=uid,
        action="create",
        entity="wincc_screen",
        entity_id=row.id,
        new={k: v for k, v in data.items() if k.startswith("name_")},
        extra=_screen_counts({}, row.data) | _html_info(None, row.html),
    )
    _save_screens(db, [row])
    return _screen(row, bool(row.html))


class ImportScreen(Screen):
    html: str | None = None
    tags: dict[Annotated[str, StringConstraints(pattern=r"^[0-9]+$")], Tag]
    target_id: StrictInt | None = None
    base_version: StrictInt | None = None

    @field_validator("html", mode="before")
    @classmethod
    def check_html(cls, value):
        return None if value is None else super().check_html(value)

    @model_validator(mode="after")
    def named(self):
        names = (self.name_zh, self.name_sr, self.name_en)
        if not any(names):
            raise ValueError("name")
        return self


class ScreenImport(BaseModel):
    dry_run: StrictBool
    items: list[ImportScreen] = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def distinct(self):
        ids = [item.target_id for item in self.items if item.target_id is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("target_id")
        return self


def _lock_screens(db):
    # 排序和批量追加都依赖完整集合，空表时也要防并发插入。普通读取不受影响。
    begin_sqlite_write(db)
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("LOCK TABLE wincc_screens IN EXCLUSIVE MODE"))


def _check_version(row, version):
    if row.version != version:
        raise HTTPException(409, "wincc screen was changed by someone else")


@router.post("/screens/import")
def import_screens(body: ScreenImport, db: DB, uid: Import):
    points = drawings.point_ids(db)
    results = []
    for item in body.items:
        counts = drawings.resolve(item.data, points, item.tags)
        # 一个长位号可能被多处引用，展开为 wait 后仍须满足 1 MB。
        try:
            item.size()
        except ValueError:
            raise HTTPException(422)
        results.append(counts)

    saved = []
    if not body.dry_run:
        _lock_screens(db)
    ids = [i.target_id for i in body.items if i.target_id is not None]
    targets = {}
    if ids:
        targets = {r.id: r for r in db.scalars(select(WinccScreen).where(WinccScreen.id.in_(ids)))}
        if len(targets) != len(ids):
            raise HTTPException(404, "wincc screen not found")
    last = db.scalar(select(func.max(WinccScreen.sort))) or 0
    for item, counts in zip(body.items, results):
        row = targets.get(item.target_id)
        if row is not None:
            _check_version(row, item.base_version)
        if not body.dry_run:
            if row is None:
                last += 1
                row = WinccScreen(sort=last)
                db.add(row)
            else:
                row.version += 1
                drawings.prune_checks(db, row.id, item.data)
            names = item.model_dump(include={"name_zh", "name_sr", "name_en"})
            for key, value in names.items():
                setattr(row, key, value)
            row.data = item.data
            row.html = item.html or None
            db.flush()
            audit.log(db, user_id=uid, action="import", entity="wincc_screen", entity_id=row.id,
                      new=names, extra=counts | {"waiting": len(counts["waiting"]), "html_bytes": len((item.html or "").encode())})
            saved.append(row)
        counts.update(id=row.id if row else None, version=row.version if row else None)
    if not body.dry_run:
        _save_screens(db, saved)
    return {"results": results}


class ScreenOrder(BaseModel):
    ids: list[StrictInt]


@router.put("/screens/order")
def order_screens(body: ScreenOrder, db: DB, uid: Edit):
    _lock_screens(db)
    ids = set(db.scalars(select(WinccScreen.id)))
    if len(body.ids) != len(ids) or set(body.ids) != ids:
        raise HTTPException(409, "wincc screen was changed by someone else")
    if ids:
        db.execute(update(WinccScreen), [dict(id=i, sort=n) for n, i in enumerate(body.ids, 1)])
    audit.log(db, user_id=uid, action="order", entity="wincc_screen", entity_id=0, extra={"count": len(ids)})
    db.commit()
    return {"ok": True}


class ScreenCheck(BaseModel):
    item_id: str = Field(min_length=1, max_length=80, pattern=r"^[^\x00]+$")
    version: StrictInt
    result: Literal["ok", "bad"] | None
    note: str = Field("", max_length=300, pattern=r"^[^\x00]*$")


@router.get("/screens/checks")
def screen_checks(db: DB, w: View):
    c = WinccScreenCheck
    query = select(c, User.full_name, User.username).join(User, c.user_id == User.id).order_by(c.screen_id, c.item_id)
    rows = db.execute(views.visible(db, w, query, c.screen_id)).all()
    result = []
    if rows:
        points = drawings.point_tags(db)
        query = select(WinccScreen.id, WinccScreen.data).where(WinccScreen.id.in_({r.screen_id for r, _, _ in rows}))
        shapes = {sid: drawings.indexed(data) for sid, data in db.execute(query)}
        for check, name, username in rows:
            shape = shapes.get(check.screen_id, {}).get(check.item_id)
            if shape is not None:
                result.append(dict(screen_id=check.screen_id, item_id=check.item_id, result=check.result,
                                   note=check.note, by=name or username, at=check.at,
                                   stale=check.sig != drawings.signature(shape, points)))
    return result


@router.put("/screens/{id}/checks")
def set_screen_check(id: int, body: ScreenCheck, db: DB, uid: Edit):
    screen = _get(db, WinccScreen, id, True)
    _check_version(screen, body.version)
    shape = drawings.indexed(screen.data).get(body.item_id)
    if shape is None:
        raise HTTPException(404)
    check = db.get(WinccScreenCheck, (id, body.item_id))
    old = check.result if check else None
    if body.result is None:
        if check:
            db.delete(check)
    else:
        if not check:
            check = WinccScreenCheck(screen_id=id, item_id=body.item_id)
            db.add(check)
        ids = [v for k, v in shape.get("bind", {}).items() if k in drawings.PARAMS]
        ids.extend(v["point"] for v in drawings.orebin_meters(shape) if v.get("point") is not None)
        check.sig = drawings.signature(shape, drawings.point_tags(db, ids) if ids else {})
        check.result = body.result
        check.note = body.note
        check.user_id = uid
        check.at = millis()
    audit.log(db, user_id=uid, action="delete" if body.result is None else "update",
              entity="wincc_screen_check", entity_id=id, old=old, new=body.result,
              extra={"item_id": body.item_id})
    db.commit()
    return {"ok": True}


@router.put("/screens/{id}")
def update_screen(id: int, body: Update, db: DB, uid: Edit):
    row = _get(db, WinccScreen, id, True)
    _check_version(row, body.base_version)
    data = body.model_dump(exclude={"base_version"}, exclude_unset=True)
    layout = data.pop("data")
    info = {}
    if "html" in data:
        html = data.pop("html") or None
        info = _html_info(row.html, html)
        row.html = html
    row.sort = data.pop("sort", row.sort)
    changed = {k: v for k, v in data.items() if getattr(row, k) != v}
    old = {k: getattr(row, k) for k in changed}
    new = dict(changed)
    # 数据面板隐藏 / 取消隐藏：图形没变，单独记一笔
    was, now = (d.get("hidden") is True for d in (row.data, layout))
    if was != now:
        old["panel_hidden"], new["panel_hidden"] = was, now
    audit.log(
        db,
        user_id=uid,
        action="update",
        entity="wincc_screen",
        entity_id=id,
        old=old,
        new=new,
        extra=_screen_counts(row.data, layout) | info,
    )
    for k, v in changed.items():
        setattr(row, k, v)
    drawings.prune_checks(db, id, layout)
    row.data = layout
    row.version += 1
    _save_screens(db, [row])
    return _screen(row, bool(row.html))


@router.delete("/screens/{id}")
def delete_screen(id: int, db: DB, uid: Edit):
    row = _get(db, WinccScreen, id, True)
    audit.log(
        db,
        user_id=uid,
        action="delete",
        entity="wincc_screen",
        entity_id=id,
        old=_screen(row, bool(row.html)),
        extra=_html_info(row.html, None),
    )
    views.discard(db, uid, screen=id)
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.get("/events")
def events(db: DB, w: View, limit: int = Query(200, ge=1, le=10000)):
    return db.scalars(select(WinccEvent).order_by(WinccEvent.at.desc(), WinccEvent.id.desc()).limit(limit)).all()


class Report(BaseModel):
    id: int | None = None
    name: str = Field(min_length=1, max_length=256)
    kind: Literal["shift", "daily", "weekly", "monthly"]
    time: str = Field("07:30", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    lang: Language = "zh"
    point_ids: list[int] = Field(min_length=1)
    feishu: bool = False
    enabled: bool = False
    ai: bool = False


class ReportList(BaseModel):
    rev: int
    items: list[Report]


@router.get("/reports", response_model=ReportList)
def list_reports(db: DB, w: View):
    rev = _revision(db, "wincc_reports_rev")
    return dict(rev=rev, items=db.scalars(select(WinccReport).order_by(WinccReport.id)).all())


@router.put("/reports", response_model=ReportList)
def put_reports(body: ReportList, db: DB, uid: Edit):
    if _revision(db, "wincc_reports_rev", lock=True) != body.rev:
        raise HTTPException(409, "wincc reports were changed by someone else")
    db.merge(AppSetting(key="wincc_reports_rev", value=body.rev + 1))
    remaining = {r.id: r for r in db.scalars(select(WinccReport).with_for_update())}
    points = set(db.scalars(select(WinccPoint.id)))
    result = []
    for item in body.items:
        if not set(item.point_ids) <= points:
            raise HTTPException(422)
        fields = item.model_dump(exclude={"id"})
        if item.id:
            row = remaining.pop(item.id, None)
            if row is None:
                raise HTTPException(404)
            if row.kind != item.kind:
                fields["last_period"] = None
            audit.log_changes(db, row, fields, user_id=uid, entity="wincc_report", entity_id=row.id)
        else:
            row = WinccReport(**fields)
            db.add(row)
            db.flush()
            audit.log(db, user_id=uid, action="create", entity="wincc_report", entity_id=row.id, new=fields)
        result.append(row)
    for row in remaining.values():
        audit.log(
            db,
            user_id=uid,
            action="delete",
            entity="wincc_report",
            entity_id=row.id,
            old=Report.model_validate(row, from_attributes=True).model_dump(),
        )
        db.delete(row)
    db.commit()
    return dict(rev=body.rev + 1, items=result)


@router.get("/reports/{id}/preview")
def preview(id: int, db: DB, w: View):
    return reports.preview(db, _get(db, WinccReport, id))


@router.post("/reports/{id}/ai")
def ai_summary(id: int, db: DB, uid: Edit):
    """预览里试写一段 AI 总结。sent = 实际发给 AI 的内容，页面上能看到"""
    if not llm_config.current().configured:
        raise HTTPException(400, "AI API not configured")
    report = _get(db, WinccReport, id)
    body = reports.preview(db, report)
    content, names = reports.ai_input(db, report, body)
    skipped = len(body["rows"]) - len(names)
    if not names:
        return dict(summary="", items=[], sent=None, skipped=skipped)
    lang = report.lang
    db.commit()  # 等 AI 时不占着数据库连接
    try:
        result = ai.summarize(content, names, lang, attempts=1)
    except analysis.AnalysisError:
        raise HTTPException(502, "wincc: AI summary failed") from None
    return result | dict(sent=content, skipped=skipped)


@router.post("/reports/{id}/send")
def send(id: int, db: DB, uid: Edit):
    failed = []
    result = reports.send(db, _get(db, WinccReport, id), uid, failed_names=failed)
    if result == "partial":
        raise HTTPException(502, f"feishu: some bots failed: {', '.join(failed)}")
    if result == "empty":
        raise HTTPException(400, "wincc report has no active points")
    if result == "unconfigured":
        raise HTTPException(400, "feishu is not configured")
    if result == "failed":
        raise HTTPException(502, "feishu: delivery failed")
    return {"ok": True}


class Source(BaseModel):
    code: str = Field(pattern="^[A-Z]$")
    name: str = Field("", max_length=256)
    allowed_ip: str = ""
    enabled: bool = False

    @model_validator(mode="after")
    def address(self):
        if self.allowed_ip or self.enabled:
            ip = IPv4Address(self.allowed_ip)
            if ip.is_unspecified or ip.is_multicast or int(ip) == 0xFFFFFFFF:
                raise ValueError("IPv4")
            self.allowed_ip = str(ip)
        return self


class Settings(BaseModel):
    rev: int
    port: int = Field(5100, ge=1, le=65535)
    sec_days: int = Field(7, ge=0)
    minute_days: int = Field(90, ge=0)
    hour_days: int = Field(0, ge=0)
    alarm_days: StrictInt = Field(180, ge=1, le=3650)
    alarm_feishu: bool = False
    alarm_lang: Language = "zh"
    sources: list[Source]
    restore_codes: list[str] = []


@router.get("/settings")
def settings(db: DB, admin: Admin):
    rev = _revision(db, "wincc_settings_rev")
    return store.settings(db) | dict(
        rev=rev,
        usage=store.history().usage(),
        retired_sources=[
            dict(code=s.code, name=s.name)
            for s in db.scalars(select(WinccSource).where(WinccSource.deleted).order_by(WinccSource.code))
        ],
        sources=[
            dict(
                code=s.code,
                name=s.name,
                allowed_ip=s.allowed_ip,
                enabled=s.enabled,
                has_key=bool(s.key_enc and secretbox.decrypt(s.key_enc)),
            )
            for s in _sources(db)
        ],
    )


@router.put("/settings")
def put_settings(body: Settings, db: DB, admin: Admin):
    if len({s.code for s in body.sources}) != len(body.sources):
        raise HTTPException(422, "duplicate wincc source code")
    if _revision(db, "wincc_settings_rev", lock=True) != body.rev:
        raise HTTPException(409, "wincc settings were changed by someone else")
    old = store.settings(db)
    new = body.model_dump(exclude={"sources", "rev", "restore_codes"})
    if "alarm_days" not in body.model_fields_set:
        new["alarm_days"] = old["alarm_days"]
    if any(new[k] != old[k] for k in ("alarm_feishu", "alarm_lang")):
        feishu.bump_revision(db)
    store.save_settings(db, admin.id, body.rev, old, new)
    remaining = {s.code: s for s in db.scalars(select(WinccSource).with_for_update())}
    restore = set(body.restore_codes)
    retired = {c for c, r in remaining.items() if r.deleted}
    requested = {s.code for s in body.sources}
    if len(restore) != len(body.restore_codes) or not restore <= retired & requested:
        raise HTTPException(422, "invalid wincc source restore")
    if (retired & requested) - restore:
        raise HTTPException(409, "wincc source code is retired")
    for src in body.sources:
        row = remaining.pop(src.code, None)
        if row:
            if row.deleted:
                row.key_enc = None
                row.deleted = False
                audit.log(db, user_id=admin.id, action="restore", entity="wincc_source", entity_id=row.code)
            audit.log_changes(
                db, row, src.model_dump(exclude={"code"}), user_id=admin.id, entity="wincc_source", entity_id=src.code
            )
        else:
            db.add(WinccSource(**src.model_dump()))
            audit.log(
                db, user_id=admin.id, action="create", entity="wincc_source", entity_id=src.code, new=src.model_dump()
            )
    for row in remaining.values():
        if row.deleted:
            continue
        audit.log(
            db,
            user_id=admin.id,
            action="delete",
            entity="wincc_source",
            entity_id=row.code,
            old=Source.model_validate(row, from_attributes=True).model_dump(),
        )
        row.deleted, row.enabled, row.key_enc = True, False, None
    db.commit()
    return settings(db, admin)


@router.post("/sources/{code}/key")
def key(code: str, db: DB, admin: Admin, response: Response):
    row = _get(db, WinccSource, code, True)
    if row.deleted:
        raise HTTPException(404, "wincc source not found")
    value = base64.b64encode(secrets.token_bytes(32)).decode()
    row.key_enc = secretbox.encrypt(value)
    audit.log(db, user_id=admin.id, action="rotate", entity="wincc_source", entity_id=code)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"key": value}


class Bot(BaseModel):
    id: int | None = None
    name: str
    enabled: bool = False
    lang: Language = "zh"
    sources: list[str] = []
    kinds: list[str]
    url: str | None = None
    secret: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if not 1 <= len(value.strip()) <= 80 or chr(0) in value:
            raise ValueError("name")
        return value.strip()


class Bots(BaseModel):
    rev: int
    items: list[Bot]


def _bot(row):
    url = secretbox.decrypt(row.url_enc)
    return dict(
        id=row.id,
        name=row.name,
        enabled=row.enabled,
        lang=row.lang,
        sources=row.sources,
        kinds=row.kinds,
        topics=row.topics,
        url_hint="…" + url[-4:] if url else None,
        has_secret=bool(row.secret_enc),
    )


@router.get("/bots")
def bots(db: DB, admin: Admin):
    rev = _revision(db, feishu.REV)
    return dict(rev=rev, items=[_bot(r) for r in db.scalars(select(WinccBot).order_by(WinccBot.id))])


@router.put("/bots")
def put_bots(body: Bots, db: DB, admin: Admin):
    if len(body.items) > feishu.MAX_BOTS:
        raise HTTPException(422, "too many wincc bots")
    if feishu.bump_revision(db) != body.rev:
        raise HTTPException(409, "wincc bots were changed by someone else")
    remaining = {r.id: r for r in db.scalars(select(WinccBot).with_for_update())}
    sources = set(db.scalars(select(WinccSource.code)))
    for item in body.items:
        if len(set(item.sources)) != len(item.sources) or not set(item.sources) <= sources:
            raise HTTPException(422, "invalid wincc bot sources")
        if (
            (not item.kinds and not (item.id in remaining and remaining[item.id].topics))
            or len(set(item.kinds)) != len(item.kinds)
            or not set(item.kinds) <= set(feishu.KINDS)
        ):
            raise HTTPException(422, "invalid wincc bot kinds")
        fields = item.model_dump(exclude={"id", "url", "secret"})
        if item.id is None:
            row = WinccBot(**fields)
            db.add(row)
        else:
            row = remaining.pop(item.id, None)
            if row is None:
                raise HTTPException(404, "wincc bot not found")
            audit.log_changes(db, row, fields, user_id=admin.id, entity="wincc_bot", entity_id=row.id)
        try:
            feishu.set_credentials(row, item.url, item.secret)
        except ValueError:
            raise HTTPException(422, "invalid feishu webhook") from None
        db.flush()
        if item.id is None or item.url is not None or item.secret is not None:
            audit.log(
                db,
                user_id=admin.id,
                entity="wincc_bot",
                entity_id=row.id,
                action="create" if item.id is None else "update",
                new=fields if item.id is None else None,
                extra=dict(url_changed=item.url is not None, secret_changed=item.secret is not None),
            )
    for row in remaining.values():
        audit.log(db, user_id=admin.id, entity="wincc_bot", entity_id=row.id, action="delete", old=dict(name=row.name))
        db.delete(row)
    db.commit()
    return bots(db, admin)


@router.post("/bots/{id}/test")
def test_bot(id: int, db: DB, admin: Admin):
    row = db.get(WinccBot, id)
    if row is None:
        raise HTTPException(404, "wincc bot not found")
    bot = feishu.bot(row)
    uid = admin.id
    db.commit()
    message = {"zh": "报警发送测试", "sr": "Proba slanja alarma", "en": "Alarm delivery test"}[bot.lang]
    ok = feishu.deliver(
        id, bot.config, lambda config: feishu.post_message(*config, "MICA · WinCC", [[dict(tag="text", text=message)]])
    ) is None
    audit.log(db, user_id=uid, entity="wincc_bot", entity_id=id, action="test", new=dict(ok=ok))
    db.commit()
    if not ok:
        raise HTTPException(502, "feishu: delivery failed")
    return {"ok": True}

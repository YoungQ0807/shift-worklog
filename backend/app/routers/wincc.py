"""WinCC 网页接口。页面只能配置和读历史，不向采集机或 OPC 写值。"""

import base64
import csv
import io
import json
import math
import secrets
from datetime import datetime
from ipaddress import IPv4Address
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, FiniteFloat, StrictInt, StringConstraints, field_validator, model_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import analysis, audit, feishu, llm_config, permissions, secretbox, translation_service, translator
from ..config import get_settings
from ..db import begin_sqlite_write, get_db
from ..models import (
    AppSetting,
    User,
    WinccBot,
    WinccEvent,
    WinccPoint,
    WinccReport,
    WinccScreen,
    WinccSource,
    WinccTrendGroup,
)
from ..security import get_current_user, require_admin
from ..wincc import ai, reports, store
from ..wincc.receiver import millis, source_version, state

router = APIRouter(prefix="/api/wincc", tags=["wincc"])
DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
Language = Literal["zh", "sr", "en"]


def viewer(db: DB, user: User = Depends(get_current_user)):
    w = permissions.who(db, user)
    permissions.require(w.has("wincc.view") or w.has("wincc.edit"))
    return w


View = Annotated[permissions.Who, Depends(viewer)]


def editor(w: View):
    permissions.require(w.has("wincc.edit"))
    return w.user.id


Edit = Annotated[int, Depends(editor)]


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
        is_admin=w.is_admin,
        now=millis(),
        sources=[dict(code=s.code, name=s.name) for s in _sources(db)],
        feishu_ready=bool(feishu.config(db)[0]),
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


class PointPatch(Names):
    id: int
    alias: str = Field("", max_length=1024)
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


def _names(fields, row=None):
    if any(k.startswith("name_") for k in fields):
        names = translation_service.fill_names(
            {k: fields.get("name_" + k, getattr(row, "name_" + k, "")) for k in ("zh", "sr", "en")}
        )
        names["sr"] = translator.to_latin(names["sr"])
        fields.update({"name_" + k: v for k, v in names.items()})
    return fields


@router.put("/points")
def put_points(body: list[PointPatch], db: DB, uid: Edit):
    begin_sqlite_write(db)
    rows = {
        p.id: p
        for p in db.scalars(
            select(WinccPoint).where(WinccPoint.id.in_([x.id for x in body])).order_by(WinccPoint.id).with_for_update()
        )
    }
    retired = _retired(db)
    for patch in body:
        row = rows.get(patch.id)
        if not row:
            raise HTTPException(404)
        if row.source in retired:
            raise HTTPException(409, "wincc point source is retired")
        changes = _names(patch.model_dump(exclude_unset=True, exclude={"id"}), row)
        audit.log_changes(db, row, changes, user_id=uid, entity="wincc_point", entity_id=row.id)
        if changes.keys() & {"lo", "hi", "alarm"}:
            if row.lo is not None and row.hi is not None and row.lo >= row.hi:
                raise HTTPException(422, "wincc low limit must be below high limit")
            if row.alarm and row.lo is None and row.hi is None:
                raise HTTPException(422, "wincc alarm requires a limit")
    db.commit()
    return [_point(rows[p.id], retired) for p in body]


@router.get("/live")
def live(db: DB, w: View):
    now, sources, values = millis(), [], {}
    alarms = {}
    data = store.history().live()
    for s in _sources(db):
        item = data.get(s.code, {}) if s.enabled and s.key_enc else {}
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
    return dict(now=now, sources=sources, values=values, alarms=alarms)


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


def _range(db, points, start, end, limit, step=None):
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


class Shape(BaseModel):
    """画面里的一台设备 / 一条管线。数值会拼进网页的 SVG，必须真的是数字；页面读取时按白名单再过一遍"""

    el: str | None = None
    type: str | None = Field(None, max_length=40, pattern=r"^\w+$")
    x: Num | None = None
    y: Num | None = None
    w: Num | None = None
    h: Num | None = None
    rot: Num | None = None
    size: Num | None = None
    thick: Num | None = None
    pts: list[tuple[Num, Num]] = []
    bind: dict[str, bool | Num] = {}


class Drawing(BaseModel):
    w: Num | None = None
    h: Num | None = None
    items: list[Shape] = []
    pipes: list[Shape] = []


class Screen(Names):
    sort: int = 0
    data: dict
    html: str = ""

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
        Drawing.model_validate(value)  # 只检查，不改写：原样存
        return value

    @model_validator(mode="after")
    def size(self):
        if len(json.dumps(self.data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()) > 1024**2:
            raise ValueError("1 MB")
        return self


class Update(Screen):
    base_version: int


@router.get("/screens")
def screens(db: DB, w: View):
    query = select(WinccScreen, WinccScreen.html.is_not(None)).order_by(WinccScreen.sort, WinccScreen.id)
    return [_screen(row, present) for row, present in db.execute(query)]


def _screen(row, present):
    return {k: getattr(row, k) for k in ("id", "version", "sort", "name_zh", "name_sr", "name_en", "data")} | dict(
        has_html=present
    )


def _html_info(old, new):
    return dict(html_changed=old != new, html_bytes=len((new or "").encode()))


@router.get("/screens/{id}/html")
def screen_html(id: int, db: DB, w: View):
    row = db.execute(select(WinccScreen.version, WinccScreen.html).where(WinccScreen.id == id)).first()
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


@router.post("/screens")
def create_screen(body: Screen, db: DB, uid: Edit):
    data = _names(body.model_dump())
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
    db.commit()
    return _screen(row, bool(row.html))


@router.put("/screens/{id}")
def update_screen(id: int, body: Update, db: DB, uid: Edit):
    row = _get(db, WinccScreen, id, True)
    if row.version != body.base_version:
        raise HTTPException(409, "wincc screen was changed by someone else")
    data = _names(body.model_dump(exclude={"base_version"}, exclude_unset=True), row)
    layout = data.pop("data")
    info = {}
    if "html" in data:
        html = data.pop("html") or None
        info = _html_info(row.html, html)
        row.html = html
    row.sort = data.pop("sort", row.sort)
    changed = {k: v for k, v in data.items() if getattr(row, k) != v}
    audit.log(
        db,
        user_id=uid,
        action="update",
        entity="wincc_screen",
        entity_id=id,
        old={k: getattr(row, k) for k in changed},
        new=changed,
        extra=_screen_counts(row.data, layout) | info,
    )
    for k, v in changed.items():
        setattr(row, k, v)
    row.data = layout
    row.version += 1
    db.commit()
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


def _revision(db, key, *, lock=False):
    # 整份替换必须锁同一行，空列表首次并发创建也不能同时通过版本检查。
    if lock:
        begin_sqlite_write(db)
        db.execute(
            text("INSERT INTO app_settings (key, value) VALUES (:key, '0') ON CONFLICT (key) DO NOTHING"),
            {"key": key},
        )
    row = db.get(AppSetting, key, with_for_update=lock)
    return row.value if row else 0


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
    content, names = reports.ai_input(db, report, reports.preview(db, report))
    lang = report.lang
    db.commit()  # 等 AI 时不占着数据库连接
    try:
        result = ai.summarize(content, names, lang, attempts=1)
    except analysis.AnalysisError:
        raise HTTPException(502, "wincc: AI summary failed") from None
    return result | dict(sent=content)


@router.post("/reports/{id}/send")
def send(id: int, db: DB, uid: Edit):
    result = reports.send(db, _get(db, WinccReport, id), uid)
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
    db.merge(AppSetting(key="wincc_settings_rev", value=body.rev + 1))
    old = store.settings(db)
    new = body.model_dump(exclude={"sources", "rev", "restore_codes"})
    db.merge(AppSetting(key="wincc", value=new))
    audit.log(db, user_id=admin.id, action="update", entity="wincc_settings", entity_id=0, old=old, new=new)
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
        url_hint="…" + url[-4:] if url else None,
        has_secret=bool(row.secret_enc),
    )


@router.get("/bots")
def bots(db: DB, admin: Admin):
    rev = _revision(db, "wincc_bots_rev")
    return dict(rev=rev, items=[_bot(r) for r in db.scalars(select(WinccBot).order_by(WinccBot.id))])


@router.put("/bots")
def put_bots(body: Bots, db: DB, admin: Admin):
    if len(body.items) > 10:
        raise HTTPException(422, "too many wincc bots")
    if _revision(db, "wincc_bots_rev", lock=True) != body.rev:
        raise HTTPException(409, "wincc bots were changed by someone else")
    db.merge(AppSetting(key="wincc_bots_rev", value=body.rev + 1))
    remaining = {r.id: r for r in db.scalars(select(WinccBot).with_for_update())}
    sources = set(db.scalars(select(WinccSource.code)))
    for item in body.items:
        if len(set(item.sources)) != len(item.sources) or not set(item.sources) <= sources:
            raise HTTPException(422, "invalid wincc bot sources")
        if (
            not item.kinds
            or len(set(item.kinds)) != len(item.kinds)
            or not set(item.kinds) <= {"limit", "offline", "disk"}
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
        if item.url is not None or item.id is None:
            try:
                row.url_enc = secretbox.encrypt(feishu.validate_url(item.url or ""))
            except ValueError:
                raise HTTPException(422, "invalid feishu webhook") from None
        if item.secret is not None:
            row.secret_enc = secretbox.encrypt(item.secret.strip()) if item.secret.strip() else None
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
    config = reports.bot_config(row)
    lang = row.lang
    uid = admin.id
    db.commit()
    ok = False
    try:
        if config:
            message = {"zh": "报警发送测试", "sr": "Proba slanja alarma", "en": "Alarm delivery test"}[lang]
            feishu.post_message(*config, "MICA · WinCC", [[dict(tag="text", text=message)]])
            ok = True
    except feishu.FeishuError:
        pass
    audit.log(db, user_id=uid, entity="wincc_bot", entity_id=id, action="test", new=dict(ok=ok))
    db.commit()
    if not ok:
        raise HTTPException(502, "feishu: delivery failed")
    return {"ok": True}

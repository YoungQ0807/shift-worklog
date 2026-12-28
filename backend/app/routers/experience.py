"""任务详情、首页待确认和系统设置共用的维修经验卡接口。"""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool, StrictInt
from sqlalchemy import case, func, select, tuple_
from sqlalchemy.orm import Session, raiseload, selectinload

from .. import audit, equipment_parts, permissions, task_equipment, task_service, translation_service
from .. import experience as exp
from ..db import begin_sqlite_write, get_db
from ..models import (AppSetting, Equipment, EquipmentPart, ExperienceCard as Card, SparePart, SpareUsage,
                      Task, TaskLog, User, utcnow)
from ..schemas import Lang, UTCDateTime
from ..security import get_current_user, require_admin
from ..translator import to_latin

router = APIRouter(prefix="/api/experience-cards", tags=["experience"])
DB = Annotated[Session, Depends(get_db)]
Actor = Annotated[User, Depends(get_current_user)]
Admin = Annotated[User, Depends(require_admin)]


class Item(BaseModel):
    id: int
    rev: int
    status: str
    reopened: bool
    edited: bool
    task_id: int
    last_task_id: int
    can_open: bool
    team_id: int
    equipment: dict
    part: dict | None
    fault_category: str | None
    done_at: UTCDateTime | None
    source_lang: Lang
    fields: dict
    evidence: dict
    translation_status: str
    confirmed_by_name: str | None
    confirmed_at: UTCDateTime | None
    updated_at: UTCDateTime
    can_confirm: bool


class Settings(BaseModel):
    enabled: StrictBool


class Create(BaseModel):
    task_id: StrictInt
    equipment_id: StrictInt


class Version(BaseModel):
    rev: StrictInt


class Edit(Version):
    action: Literal["save", "confirm", "dismiss", "restore"]
    lang: Lang | None = None
    fields: dict[Literal["phenomenon", "cause", "action", "result"],
                 Annotated[str, Field(max_length=2000)]] | None = None


@router.get("/settings")
def settings(db: DB, user: Admin):
    return dict(enabled=exp.enabled(db), configured=exp.llm_config.current().configured)


@router.put("/settings")
def configure(body: Settings, db: DB, user: Admin):
    begin_sqlite_write(db)
    since = db.get(AppSetting, exp.SINCE, with_for_update=True)
    old = exp.enabled(db)
    if body.enabled != old:
        if body.enabled:
            since.value = utcnow().isoformat()
        else:
            # 停用时保留已写的内容，让排队中的卡也能手动编辑、确认。
            exp.release_queue(db, utcnow())
        db.merge(AppSetting(key=exp.KEY, value=body.enabled))
        audit.log(db, user_id=user.id, entity="setting", entity_id=exp.KEY, action="update",
                  old=old, new=body.enabled)
        db.commit()
    return settings(db, user)


def equipment(e):
    return dict(id=e.id, code=e.code, name=equipment_parts.names(e), source_lang=e.source_lang)


def _visible(db, w, task):
    try:
        task_service.require_detail(db, task, w, utcnow())
        return True
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return False


def _items(db, w, cards):
    if not cards:
        return []
    # 依据只存引用。按类型一次加载整页的最新原文。
    ids = {}
    for card in cards:
        for entries in card.evidence.values():
            for e in entries:
                ids.setdefault(e["type"], set()).add(e["id"])
    logs = {r.id: r for r in db.scalars(select(TaskLog).where(
        TaskLog.id.in_(ids["log"]), TaskLog.deleted_at.is_(None)))} if ids.get("log") else {}
    spares = {}
    if ids.get("spare"):
        q = (select(SpareUsage, SparePart).options(raiseload("*"))
             .join(SparePart, SpareUsage.spare_id == SparePart.id)
             .where(SpareUsage.id.in_(ids["spare"]), SpareUsage.status == "confirmed",
                    SpareUsage.quantity > SpareUsage.returned_qty))
        spares = {u.id: (u.task_id or u.task_root_id, exp.spare_texts(u, p)) for u, p in db.execute(q)}
    tids = {c.last_task_id for c in cards} | {r.task_id for r in logs.values()}
    tids.update(tid for tid, _ in spares.values() if tid)
    for key in ("content", "leftover", "category", "result"):
        tids.update(ids.get(key, ()))
    tasks = {t.id: t for t in db.scalars(select(Task).options(selectinload(Task.workers), selectinload(Task.project))
                                         .where(Task.id.in_(tids)))}
    readable = {t.id for t in tasks.values() if _visible(db, w, t)}
    devices = {e.id: equipment(e) for e in db.scalars(select(Equipment).where(
        Equipment.id.in_({c.equipment_id for c in cards})))}
    rows = task_equipment.rows(db, list(tasks.values()))
    links = {(tid, r.equipment_id): r for tid, rs in rows.items() for r in rs}
    pids = {r.equipment_part_id for r in links.values() if r.equipment_part_id} | ids.get("part", set())
    parts = {p.id: equipment_parts.names(p) for p in db.scalars(
        select(EquipmentPart).where(EquipmentPart.id.in_(pids)))} if pids else {}
    users = {c.confirmed_by for c in cards if c.confirmed_by}
    names = dict(db.execute(select(User.id, User.full_name).where(User.id.in_(users))).all()) if users else {}

    def resolve(e, eid):
        kind, ident = e["type"], e["id"]
        value = None
        if kind == "part":
            value = parts.get(ident)
        elif kind == "log":
            row = logs.get(ident)
            if row and row.task_id in readable:
                value = exp.texts(row, "content")
        elif kind == "spare":
            tid, text = spares.get(ident, (None, None))
            if tid in readable:
                value = text
        elif ident in readable:
            if kind in ("content", "leftover"):
                value = exp.texts(tasks[ident], kind)
            elif kind in ("result", "category") and (link := links.get((ident, eid))):
                code = link.result if kind == "result" else link.fault_category
                value = dict.fromkeys(exp.LANGS, code)
        if value and any(value.values()):
            return e | {"text": value}

    out = []
    for c in cards:
        t = tasks[c.last_task_id]
        r = links.get((t.id, c.equipment_id))
        visible = t.id in readable
        valid = t.status == "done" and r is not None and task_equipment.is_fault(t.kind, r)
        evidence = {k: [ref for e in c.evidence.get(k, []) if (ref := resolve(e, c.equipment_id))]
                    if visible else [] for k in exp.FIELDS}
        out.append(Item(id=c.id, rev=c.rev, status=c.status, reopened=c.reopened, edited=c.edited,
                        task_id=c.task_id, last_task_id=t.id, can_open=visible, team_id=t.team_id,
                        equipment=devices[c.equipment_id], part=parts.get(r.equipment_part_id) if r else None,
                        fault_category=r.fault_category if r else None, done_at=t.end_at if t.status == "done" else None,
                        source_lang=c.source_lang, fields={k: c.fields.get(k) for k in exp.FIELDS}, evidence=evidence,
                        translation_status=c.translation_status,
                        confirmed_by_name=names.get(c.confirmed_by) if c.status == "confirmed" else None,
                        confirmed_at=c.confirmed_at if c.status == "confirmed" else None, updated_at=c.updated_at,
                        can_confirm=valid and w.team_ok(exp.PERM, t.team_id)))
    return out


@router.get("/pending")
def pending(db: DB, user: Actor, limit: int = Query(50, ge=1, le=200)):
    w = permissions.who(db, user)
    teams = w.teams_in(exp.PERM)
    if teams is not None and not teams:
        return dict(count=0, items=[])
    q, links = exp.valid_cards()
    q = q.where(Card.status.in_(("draft", "failed")))
    if teams is not None:
        q = q.where(links.c.team_id.in_(teams))
    count = db.scalar(q.with_only_columns(func.count(Card.id)))
    cards = db.scalars(q.order_by(links.c.end_at.desc(), Card.id.desc()).limit(limit)).all() if count else []
    return dict(count=count, items=_items(db, w, cards))


def _related(db, root, rows):
    if not rows:
        return []
    q, links = exp.valid_cards()
    parts = [(r.equipment_id, r.equipment_part_id) for r in rows if r.equipment_part_id]
    order = [links.c.end_at.desc(), Card.id.desc()]
    if parts:
        match = tuple_(Card.equipment_id, links.c.equipment_part_id).in_(parts)
        order.insert(0, case((match, 0), else_=1))
    # 数据库按设备各取五条，避免把整台设备的历史卡片正文加载进来。
    rank = func.row_number().over(partition_by=Card.equipment_id, order_by=order).label("n")
    ranked = (q.with_only_columns(Card.id, rank).where(Card.task_id != root, Card.status == "confirmed",
              Card.equipment_id.in_([r.equipment_id for r in rows])).subquery())
    return db.scalars(select(Card).join(ranked, Card.id == ranked.c.id).where(ranked.c.n <= 5)
                      .order_by(Card.equipment_id, ranked.c.n)).all()


def _chain(db, w, task_id, lock=False):
    t = task_service.get_task_or_404(db, task_id)
    task_service.require_detail(db, t, w, utcnow())
    root = exp.endpoints(db, [t.id], backwards=True)[t.id]
    last = exp.endpoints(db, [root])[root]
    return root, task_service.get_task_or_404(db, last, lock=lock)


@router.get("")
def detail(task_id: int, db: DB, user: Actor):
    w = permissions.who(db, user)
    root, last = _chain(db, w, task_id)
    cards = db.scalars(select(Card).where(Card.task_id == root).order_by(Card.id)).all()
    own = {c.equipment_id for c in cards}
    rows = task_equipment.rows(db, [last])[last.id]
    candidates = []
    if last.status == "done" and w.team_ok(exp.PERM, last.team_id):
        ids = [r.equipment_id for r in rows
               if r.equipment_id not in own and task_equipment.is_fault(last.kind, r)]
        if ids:
            available = {e.id: equipment(e) for e in db.scalars(select(Equipment).where(Equipment.id.in_(ids)))}
            candidates = [available[eid] for eid in ids]
    # 历史经验按当前打开的那一段匹配，避免泄露后续不可见班组另加设备的历史。
    viewed = rows if task_id == last.id else task_equipment.rows(db, [db.get(Task, task_id)])[task_id]
    return dict(items=_items(db, w, cards), related=_items(db, w, _related(db, root, viewed)), can_draft=candidates)


def _conflict():
    raise HTTPException(409, "experience card was changed by someone else")


def _require(db, w, t, eid):
    permissions.require(w.team_ok(exp.PERM, t.team_id))
    if t.status != "done":
        raise HTTPException(400, "task is not done")
    if not exp.fault(db, t, eid):
        _conflict()


def _locked(db, w, ident, rev):
    begin_sqlite_write(db)
    tid = db.scalar(select(Card.last_task_id).where(Card.id == ident))
    if tid is None:
        raise HTTPException(404, "experience card not found")
    task = task_service.get_task_or_404(db, tid, lock=True)
    c = db.get(Card, ident, with_for_update=True)
    _require(db, w, task, c.equipment_id)
    if c.rev != rev or c.last_task_id != tid:
        _conflict()
    return c


def _originals(c):
    values = {"card_status": c.status}
    for key, tri in c.fields.items():
        values[key] = tri[c.field_langs[key]]
    return values


def _finish(db, w, c, action, old=None):
    db.flush()
    old, new = old or {}, _originals(c)
    for key in ("card_status", *exp.FIELDS):
        if old.get(key) != new.get(key):
            audit.log(db, user_id=w.user.id, entity="experience_card", entity_id=c.id, action=action,
                      field=key, old=old.get(key), new=new.get(key))
    item = _items(db, w, [c])[0]
    db.commit()
    if c.status == "queued":
        exp.enqueue(c.id)
    if c.pending:
        translation_service.enqueue_experience(c.id)
    return item


def _start(db, c):
    # 无可用模型时也能手写。重试时先保留原稿，直到起草成功。
    c.status = "queued" if exp.enabled(db) and exp.llm_config.current().configured else "draft"
    c.next_at = c.updated_at = utcnow()
    c.attempts, c.needs_draft = 0, False


@router.post("")
def create(body: Create, db: DB, user: Actor):
    w = permissions.who(db, user)
    begin_sqlite_write(db)
    root, last = _chain(db, w, body.task_id, lock=True)
    _require(db, w, last, body.equipment_id)
    if db.scalar(select(Card.id).where(Card.task_id == root, Card.equipment_id == body.equipment_id)):
        _conflict()
    c = Card(task_id=root, last_task_id=last.id, equipment_id=body.equipment_id, source_lang=last.source_lang)
    db.add(c)
    _start(db, c)
    return _finish(db, w, c, "create")


@router.post("/{ident}/redraft")
def redraft(ident: int, body: Version, db: DB, user: Actor):
    w = permissions.who(db, user)
    c = _locked(db, w, ident, body.rev)
    if c.status == "confirmed":
        raise HTTPException(400, "experience card is already confirmed")
    old = _originals(c)
    c.rev += 1
    _start(db, c)
    return _finish(db, w, c, "redraft", old)


def _edit(c, body):
    fields, evidence, pending = dict(c.fields), dict(c.evidence), dict(c.pending)
    langs = dict(c.field_langs)
    lang = body.lang
    if body.fields and not lang:
        raise HTTPException(422)
    for k, raw in (body.fields or {}).items():
        text = (to_latin(raw) if lang == "sr" else raw).strip()
        if len(text) > 2000 or "\0" in text:
            raise HTTPException(422)
        current = fields.get(k) or {}
        shown = current.get(lang) or current.get(c.source_lang) or next((v for v in current.values() if v), "")
        if shown == text:
            continue
        c.source_lang, c.edited = lang, True
        evidence.pop(k, None)
        if text:
            fields[k] = dict.fromkeys(exp.LANGS) | {lang: text}
            langs[k] = pending[k] = lang
        else:
            fields.pop(k, None)
            pending.pop(k, None)
            langs.pop(k, None)
    c.field_langs = langs
    c.fields, c.evidence, c.pending = fields, evidence, pending
    c.translation_status = "pending" if pending else "done"


@router.put("/{ident}")
def edit(ident: int, body: Edit, db: DB, user: Actor):
    w = permissions.who(db, user)
    c = _locked(db, w, ident, body.rev)
    old = _originals(c)
    previous = c.fields
    _edit(c, body)
    if body.action == "restore":
        if c.status != "dismissed":
            _conflict()
        c.status = "draft"
    elif body.action == "dismiss":
        if c.status == "confirmed":
            _conflict()
        c.status = "dismissed"
    elif body.action == "confirm":
        if c.status == "dismissed":
            _conflict()
        c.reopened = False
        c.status, c.confirmed_by, c.confirmed_at = "confirmed", user.id, utcnow()
    elif c.status == "queued" and c.fields != previous:
        # save 保持状态；队列看到空的下次运行时间就直接交还手稿。
        c.next_at = None
    if c.status == "confirmed" and not c.fields:
        raise HTTPException(400, "experience card is empty")
    c.rev += 1
    if c.status != "queued" or c.next_at is None:
        c.needs_draft = False
    c.updated_at = utcnow()
    return _finish(db, w, c, body.action, old)

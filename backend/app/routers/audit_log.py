"""操作记录（管理员）：按账号 / 对象类型 / 日期筛选，并给每条记录配上「对象名称」，前端拼成一句话显示。"""

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import audit_read
from ..audit import DeviceNames
from ..config import get_settings
from ..db import get_db
from ..audit_read import labels as _labels
from ..models import AuditLog, User
from ..schemas import AuditOut
from ..security import require_admin

router = APIRouter(prefix="/api/audit", tags=["audit"])


class AuditItem(AuditOut):
    user_name: str | None
    via_ai: bool = False  # AI 提出、这个人确认的改动
    label: str | None  # 对象的可读名称：任务内容、人名、日期……


class AuditPage(BaseModel):
    items: list[AuditItem]
    total: int
    names: dict[str, dict[str, str]] = {}
    # 这一页用到的设备编号、部件名称
    equipment_codes: dict[int, str] = {}
    part_names: dict[int, str] = {}


class AuditUser(BaseModel):
    user_id: int | None  # None = 系统自动
    name: str
    username: str | None
    count: int


class DetailItem(AuditItem):
    extra: dict | None


@router.get("/detail")
def detail(ids: str = Query(max_length=2199), lang: str = Query(default="zh", pattern="^(zh|sr|en)$"),
           db: Session = Depends(get_db), _: User = Depends(require_admin)):
    keys = [audit_read.ident(v) for v in ids.split(",")]
    if len(keys) > 200 or None in keys:
        raise HTTPException(400)
    rows = db.scalars(select(AuditLog).where(AuditLog.id.in_(keys)).order_by(AuditLog.id.desc())).all()
    users = dict(db.execute(select(User.id, User.full_name).where(User.id.in_({r.user_id for r in rows}))).all())
    items = []
    for row in rows:
        data = AuditOut.model_validate(row).model_dump() | audit_read.detail_values(row)
        items.append(DetailItem(**data, user_name=users.get(row.user_id), label=None,
                                via_ai=bool((row.extra or {}).get("ai_question"))))
    labels = _labels(db, items, lang)
    for item in items:
        item.label = labels[item.id]
    names, codes = audit_read.references(db, rows, lang)
    return dict(items=items, names=names, equipment_codes=codes, part_names=names["part"],
                target=audit_read.target(db, rows[0], lang) if rows else None)


@router.get("", response_model=AuditPage)
def list_audit(
    user_id: int | None = Query(default=None, description="-1 = 系统自动"),
    entity: str | None = None,
    entity_id: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    lang: str = Query(default="zh", pattern="^(zh|sr|en)$"),
    limit: int = Query(default=100, le=1000),
    offset: int = 0,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    q = select(AuditLog)
    if user_id == -1:
        q = q.where(AuditLog.user_id.is_(None))
    elif user_id is not None:
        q = q.where(AuditLog.user_id == user_id)
    if entity:
        q = q.where(AuditLog.entity == entity)
    if entity_id:
        q = q.where(AuditLog.entity_id == entity_id)
    tz = get_settings().tz
    if date_from:
        q = q.where(AuditLog.at >= datetime.combine(date_from, time(0), tz))
    if date_to:
        q = q.where(AuditLog.at < datetime.combine(date_to + timedelta(days=1), time(0), tz))
    # 登录记录太多，只有专门筛「账号」类型时才显示；自动翻译只在筛「系统自动」时显示
    if entity != "user":
        q = q.where(AuditLog.action != "login")
    if user_id != -1:
        q = q.where(AuditLog.action != "translate")
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = list(db.scalars(q.order_by(AuditLog.id.desc()).limit(limit).offset(offset)))
    users = dict(db.execute(select(User.id, User.full_name)).all())
    labels = _labels(db, rows, lang)
    devices = DeviceNames(db, rows, lang)
    names, _ = audit_read.references(db, rows, lang)
    return AuditPage(total=total, names=names, equipment_codes=devices.codes, part_names=devices.parts, items=[
        AuditItem(**AuditOut.model_validate(r).model_dump(), user_name=users.get(r.user_id), label=labels.get(r.id),
                  via_ai=bool((r.extra or {}).get("ai_question")))
        for r in rows])


@router.get("/users", response_model=list[AuditUser])
def audit_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """左侧下拉：每个账号有多少条操作记录（不含登录）。"""
    counts = dict(db.execute(select(AuditLog.user_id, func.count()).where(AuditLog.action != "login")
                             .group_by(AuditLog.user_id)).all())
    out = [AuditUser(user_id=None, name="system", username=None, count=counts.get(None, 0))]
    for u in db.scalars(select(User).order_by(User.role, User.username)):
        out.append(AuditUser(user_id=u.id, name=u.full_name, username=u.username, count=counts.get(u.id, 0)))
    return out

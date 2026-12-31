"""Long-lived source remarks and explicit consistency checks."""
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from .. import audit, permissions, spare_issue_service as service, spare_merge, spare_service
from ..db import get_db
from ..departments import get_dept
from ..models import Equipment, EquipmentPart, SpareIssue, SparePart, User, utcnow
from ..schemas import UUIDStr
from ..security import get_current_user


class IssueRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            try:
                return await original(request)
            except IntegrityError:
                raise HTTPException(409, "spare issue changed") from None
            except OperationalError as error:
                if any(word in str(error).lower() for word in ("locked", "deadlock", "serialization")):
                    raise HTTPException(409, "spare issue changed") from None
                raise
        return handle


router = APIRouter(prefix="/api/spares", tags=["spare-issues"], route_class=IssueRoute)
Category = Literal["model", "equipment", "data", "import", "stock", "system", "other"]


class IssueIn(BaseModel):
    client_id: UUIDStr | None = None
    source_key: str | None = Field(default=None, max_length=128)
    origin: Literal["manual", "import"] = "manual"
    category: Category = "other"
    problem: str = Field(min_length=1, max_length=10000)
    note: str = Field(default="", max_length=10000)
    spare_id: int | None = None
    equipment_id: int | None = None
    source_file: str | None = Field(default=None, max_length=255)
    source_sheet: str | None = Field(default=None, max_length=128)
    source_row: int | None = Field(default=None, ge=1)
    raw: dict[str, Any] = Field(default_factory=dict)


class IssueUpdate(BaseModel):
    note: str | None = Field(default=None, max_length=10000)
    status: Literal["open", "resolved"] | None = None
    spare_id: int | None = None
    equipment_id: int | None = None


class IssueFilter(BaseModel):
    status: Literal["open", "resolved", "all"] = "open"
    q: str = ""
    kind: str = ""
    duplicates_only: bool = False


class BatchIn(BaseModel):
    """批量处理（用户 2026-12-16）：勾选的几条，或当前筛选出来的全部。"""
    ids: list[int] | None = Field(default=None, max_length=5000)
    filter: IssueFilter | None = None
    action: Literal["resolve", "reopen", "note", "unlink"]
    note: str = Field(default="", max_length=10000)


# 能「取消关联并备注」的自检问题（备件对不上设备部件 / 适用设备含停用设备）
UNLINK_CODES = ("no_part", "equipment_mapping")
BATCH_LIMIT = 5000


def _who(db, user, dept, perm):
    who = permissions.who(db, user)
    permissions.require(who.dept_ok(perm, dept))
    if dept is None:
        raise HTTPException(400, "department required")
    return who


def _obj():
    return SpareIssue.raw["object_type"].as_string()


def _code():
    return SpareIssue.raw["check_code"].as_string()


def _search(q, dept):
    """搜问题、备注、来源，和关联的备件（编号、名称、型号）、设备（编号、名称）；疑似重复的两个备件、设备部件也按名称找。
    % 和 _ 按普通字符处理。"""
    q = q.strip()

    def like(*columns):
        return [c.icontains(q, autoescape=True) for c in columns]

    def names(model):
        return [getattr(model, "name_" + lang) for lang in ("zh", "sr", "en")]

    raw = SpareIssue.raw
    spares = select(SparePart.id).where(SparePart.department_id == dept, or_(
        *like(SparePart.code, SparePart.model, *names(SparePart))))
    machines = select(Equipment.id).where(or_(*like(Equipment.code, *names(Equipment))))
    items = select(cast(EquipmentPart.id, String)).where(or_(*like(*names(EquipmentPart))))
    return or_(
        *like(SpareIssue.problem, SpareIssue.note, SpareIssue.source_file, SpareIssue.source_sheet),
        SpareIssue.spare_id.in_(spares), SpareIssue.equipment_id.in_(machines),
        # 疑似重复：spare_id 只是第一个，第二个在原始数据里
        (_code() == "duplicate") & cast(raw[("ids", 1)].as_string(), String).in_(
            spares.with_only_columns(cast(SparePart.id, String))),
        (_obj() == "equipment_part") & or_(
            cast(raw["object_id"].as_string(), String).in_(items),
            *like(raw["model"].as_string(), *(raw[("part_name", lang)].as_string() for lang in ("zh", "sr", "en")))))


def _filtered(user, dept, status="open", q="", kind="", duplicates_only=False):
    """状态 + 搜索 + 类型（+ 只看疑似重复）。类型：自检的 `check:<对象>.<问题代码>`，人工 / 导入的 `<来源>:<分类>`。"""
    query = service.visible_query(user, dept)
    if duplicates_only:
        query = query.where(SpareIssue.origin == "self_check",
                            SpareIssue.source_key.like("check:spares:part:%:duplicate"))
    if status != "all":
        query = query.where(SpareIssue.status == status)
    if q.strip():
        query = query.where(_search(q, dept))
    if kind:
        origin, _, rest = kind.partition(":")
        if origin == "check":
            obj, _, code = rest.partition(".")
            query = query.where(SpareIssue.origin == "self_check", _obj() == obj, _code() == code)
        else:
            query = query.where(SpareIssue.origin == origin, SpareIssue.category == rest,
                                SpareIssue.origin != "self_check")
    return query


@router.get("/issues/kinds")
def issue_kinds(status: Literal["open", "resolved", "all"] = "open", q: str = "", duplicates_only: bool = False,
                db: Session = Depends(get_db), user: User = Depends(get_current_user),
                dept: int | None = Depends(get_dept)):
    """同一种异常各有多少条（按当前状态和搜索），给「类型」筛选用。"""
    _who(db, user, dept, "spare.view")
    sub = _filtered(user, dept, status, q, duplicates_only=duplicates_only).subquery()
    raw = sub.c.raw
    obj, code = raw["object_type"].as_string(), raw["check_code"].as_string()
    rows = db.execute(select(sub.c.origin, sub.c.category, obj, code, func.count())
                      .group_by(sub.c.origin, sub.c.category, obj, code)).all()
    kinds = {}
    for origin, category, object_type, check_code, n in rows:
        if origin == "self_check" and object_type and check_code:
            key = f"check:{object_type}.{check_code}"
            item = {"kind": key, "origin": origin, "object_type": object_type, "check_code": check_code}
        else:
            key = f"{origin}:{category}"
            item = {"kind": key, "origin": origin, "category": category}
        kinds.setdefault(key, {**item, "count": 0})["count"] += n
    return sorted(kinds.values(), key=lambda k: (-k["count"], k["kind"]))


@router.get("/issues")
def issues(status: Literal["open", "resolved", "all"] = "open", q: str = "", kind: str = "", duplicates_only: bool = False,
           page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=200),
           db: Session = Depends(get_db), user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.view")
    query = _filtered(user, dept, status, q, kind, duplicates_only)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.order_by(SpareIssue.status, SpareIssue.updated_at.desc(), SpareIssue.id.desc())
                          .offset((page - 1) * page_size).limit(page_size)))
    return {"items": service.outputs(db, rows, user), "total": total, "open_count": service.open_count(db, user, dept)}


@router.post("/issues", status_code=201)
def create_issue(body: IssueIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                 dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.manage")
    service.validate_links(db, dept, body.spare_id, body.equipment_id)
    values = body.model_dump(exclude={"client_id", "source_key"})
    # A caller cannot masquerade as a system check or replace a check's note.
    key = body.origin + ":" + (body.source_key or body.client_id or str(uuid4()))
    issue, _ = service.upsert_issue(db, user, dept, source_key=key, **values)
    db.commit()
    return service.outputs(db, [issue], user)[0]


@router.patch("/issues/{issue_id:int}")
def update_issue(issue_id: int, body: IssueUpdate, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.manage")
    row = db.scalar(service.visible_query(user, dept).where(SpareIssue.id == issue_id).with_for_update())
    if row is None:
        raise HTTPException(404)
    changes = body.model_dump(exclude_unset=True)
    for key in ("note", "status"):
        if changes.get(key) is None:
            changes.pop(key, None)
    service.validate_links(db, dept, changes.get("spare_id", row.spare_id), changes.get("equipment_id", row.equipment_id))
    _apply(db, row, changes, user)
    db.commit()
    return service.outputs(db, [row], user)[0]


def _apply(db, row, changes, user):
    """改一条：状态变了记处理人；自检问题标已处理时记下指纹。返回改没改。"""
    if "status" in changes and changes["status"] != row.status:
        done = changes["status"] == "resolved"
        changes.update(resolved_by=user.id if done else None, resolved_at=utcnow() if done else None,
                       # 自检问题：记下确认的是哪一版，同样的问题下次自检不再重新打开
                       ack_signature=service.signature(row.category, row.problem, row.raw)
                       if done and row.origin == "self_check" else None)
    if audit.log_changes(db, row, changes, user_id=user.id, entity="spare_issue", entity_id=row.id):
        row.updated_by, row.updated_at = user.id, utcnow()
        return True
    return False


@router.post("/issues/batch")
def batch_issues(body: BatchIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                 dept: int | None = Depends(get_dept)):
    """批量：标已处理 / 重新打开 / 加备注（追加在原备注后面，不覆盖）/ 取消关联并备注。"""
    _who(db, user, dept, "spare.manage")
    if (body.ids is None) == (body.filter is None):
        raise HTTPException(400, "ids or filter required")
    note = body.note.strip()
    if body.action in ("note", "unlink") and not note:
        raise HTTPException(400, "note required")
    if body.ids is not None:
        query = service.visible_query(user, dept).where(SpareIssue.id.in_(set(body.ids)))
    else:
        f = body.filter
        query = _filtered(user, dept, f.status, f.q, f.kind, f.duplicates_only)
    rows = list(db.scalars(query.order_by(SpareIssue.id).limit(BATCH_LIMIT + 1).with_for_update()))
    if len(rows) > BATCH_LIMIT:
        raise HTTPException(400, "too many issues")
    # 系统级问题只有系统管理员能改（同单条）
    rows = [r for r in rows if r.visibility != "admin" or user.role == "admin"]
    changed = skipped = 0
    if body.action == "unlink":
        eligible = [r for r in rows if r.status == "open" and r.spare_id and r.origin == "self_check"
                    and (r.raw or {}).get("object_type") == "part" and (r.raw or {}).get("check_code") in UNLINK_CODES]
        done = set()
        for spare_id in sorted({r.spare_id for r in eligible}):
            part = db.get(SparePart, spare_id, with_for_update=True)
            if part is None or part.department_id != dept:
                continue
            spare_service.unlink(db, user, part, note)  # 同时把这个备件的这两种问题写上备注、关掉
            done.add(spare_id)
        db.flush()
        changed = sum(1 for r in eligible if r.spare_id in done)
        skipped = len(rows) - changed
    else:
        for row in rows:
            changes = {}
            if body.action == "resolve" and row.status != "resolved":
                changes["status"] = "resolved"
            elif body.action == "reopen" and row.status != "open":
                changes["status"] = "open"
            if note:
                changes["note"] = (row.note + "\n" if row.note else "") + note
            if changes and _apply(db, row, changes, user):
                changed += 1
            else:
                skipped += 1
    db.commit()
    return {"changed": changed, "skipped": skipped, "open_count": service.open_count(db, user, dept)}


@router.post("/self-check")
def self_check(db: Session = Depends(get_db), user: User = Depends(get_current_user),
               dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.manage")
    result = service.self_check(db, user, dept)
    db.commit()
    return result


class MergePreview(BaseModel):
    issue_id: int = Field(gt=0)
    keep_id: int = Field(gt=0)


class MergeConfirm(MergePreview):
    token: str = Field(min_length=64, max_length=64)
    confirm: Literal[True]


@router.post("/merge/preview")
def preview_merge(body: MergePreview, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.manage")
    return spare_merge.reconcile(db, user, dept, body.issue_id, body.keep_id)


@router.post("/merge/confirm")
def confirm_merge(body: MergeConfirm, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    who = _who(db, user, dept, "spare.manage")
    permissions.require(who.dept_ok("spare.adjust", dept))
    result = spare_merge.reconcile(db, user, dept, body.issue_id, body.keep_id, token=body.token)
    db.commit()
    return result

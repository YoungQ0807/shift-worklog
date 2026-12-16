"""Long-lived source remarks and explicit consistency checks."""
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from .. import audit, permissions, spare_issue_service as service, spare_merge
from ..db import get_db
from ..departments import get_dept
from ..models import SpareIssue, User, utcnow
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


def _who(db, user, dept, perm):
    who = permissions.who(db, user)
    permissions.require(who.dept_ok(perm, dept))
    if dept is None:
        raise HTTPException(400, "department required")
    return who


@router.get("/issues")
def issues(status: Literal["open", "resolved", "all"] = "open", q: str = "", duplicates_only: bool = False,
           page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=200),
           db: Session = Depends(get_db), user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _who(db, user, dept, "spare.view")
    query = service.visible_query(user, dept)
    if duplicates_only:
        query = query.where(SpareIssue.origin == "self_check",
                            SpareIssue.source_key.like("check:spares:part:%:duplicate"))
    if status != "all":
        query = query.where(SpareIssue.status == status)
    if q.strip():
        pattern = "%" + q.strip() + "%"
        query = query.where(or_(SpareIssue.problem.ilike(pattern), SpareIssue.note.ilike(pattern),
                               SpareIssue.source_file.ilike(pattern), SpareIssue.source_sheet.ilike(pattern)))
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
    if "status" in changes and changes["status"] != row.status:
        done = changes["status"] == "resolved"
        changes.update(resolved_by=user.id if done else None, resolved_at=utcnow() if done else None,
                       # 自检问题：记下确认的是哪一版，同样的问题下次自检不再重新打开
                       ack_signature=service.signature(row.category, row.problem, row.raw)
                       if done and row.origin == "self_check" else None)
    if audit.log_changes(db, row, changes, user_id=user.id, entity="spare_issue", entity_id=row.id):
        row.updated_by, row.updated_at = user.id, utcnow()
    db.commit()
    return service.outputs(db, [row], user)[0]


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

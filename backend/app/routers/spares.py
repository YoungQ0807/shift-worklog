"""Workshop spare catalog, reservations and a single confirmation ledger."""
from pathlib import Path
from typing import Literal
from uuid import uuid4
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from fastapi.routing import APIRoute
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from .. import audit, change_undo, permissions, spare_service as svc, task_service, translation_service
from ..config import get_settings
from ..db import get_db
from ..departments import get_dept
from ..images import InvalidImage, process_spare_photo
from ..models import SparePart, SpareBalance, SpareUsage, SpareMovement, SpareIssue, Task, User, utcnow
from ..security import get_current_user, verify_spare_photo_token
from ..spare_schemas import SpareIn, SpareUpdate, UnlinkIn, UsageIn, ReceiveIn, CountIn, TransferIn, ReturnIn, ReverseIn

class StockRoute(APIRoute):
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handle(request):
            try:
                return await original(request)
            except IntegrityError:
                # Includes a raced unique key raised by flush, before commit().
                raise HTTPException(409, "spare stock changed") from None
            except OperationalError as exc:
                if any(word in str(exc).lower() for word in ("locked", "deadlock", "serialization")):
                    raise HTTPException(409, "spare stock changed") from None
                raise
        return handle


router = APIRouter(prefix="/api/spares", tags=["spares"], route_class=StockRoute)


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "spare stock changed") from None


def _task_ids(db, user, dept, task_id):
    from ..departments import dept_of_team
    task = task_service.get_task_or_404(db, task_id)
    if dept_of_team(db, task.team_id) != dept:
        raise HTTPException(403, "spare task not allowed")
    task_service.require_detail(db, task, permissions.who(db, user), utcnow())
    return task_service.chain_task_ids(db, task)


def _page(db, q, page, page_size):
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery()))
    return list(db.scalars(q.offset((page - 1) * page_size).limit(page_size))), total


@router.get("")
def catalog(q: str = "", equipment_id: int | None = None, stock_status: Literal["all", "in_stock", "low"] = "all", page: int = Query(1, ge=1),
            page_size: int = Query(50, ge=1, le=200), include_inactive: bool = False,
            incomplete: Literal["all", "any", "model", "manufacturer", "technical_parameters", "equipment"] = "all",
            db: Session = Depends(get_db), user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.view", dept)
    query = select(SparePart).where(SparePart.department_id == dept, svc.current_catalog())
    if not include_inactive:
        query = query.where(SparePart.is_active.is_(True))
    if stock_status != "all":
        available = select(func.round(func.coalesce(func.sum(SpareBalance.quantity - SpareBalance.reserved_qty), 0), 3)).where(
            SpareBalance.spare_id == SparePart.id).scalar_subquery()
        query = query.where(available > 0 if stock_status == "in_stock" else available < SparePart.minimum_qty)
    if q.strip():
        text = "%" + q.strip() + "%"
        query = query.where(or_(SparePart.code.ilike(text), svc.alias_matches(text), SparePart.model.ilike(text),
             SparePart.technical_parameters.ilike(text), SparePart.manufacturer.ilike(text), SparePart.order_number.ilike(text),
             SparePart.name_zh.ilike(text), SparePart.name_sr.ilike(text), SparePart.name_en.ilike(text)))
    if equipment_id is not None:
        svc.check_equipment(db, equipment_id, dept)
        query = query.where(SparePart.equipment.any(id=equipment_id))
    query = svc.incomplete_filter(query, incomplete)
    rows, total = _page(db, query.order_by(SparePart.code, SparePart.id), page, page_size)
    where = svc.used_in(db, rows)
    return {"items": [svc.part_out(db, row, who, parts=where.get(row.id, [])) for row in rows], "total": total}


@router.post("", status_code=201)
def create_part(body: SpareIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.manage", dept)
    part = svc.save_part(db, user, dept, body.model_dump())
    commit(db)
    translation_service.enqueue_spare(part.id)
    return svc.part_out(db, part, who)


@router.get("/usages")
def usages(status: str | None = None, task_id: int | None = None, equipment_id: int | None = None,
           spare_id: int | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500),
           db: Session = Depends(get_db), user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.view", dept)
    if task_id is not None:
        chain_ids = _task_ids(db, user, dept, task_id)
        query = select(SpareUsage).where(SpareUsage.task_id.in_(chain_ids))
    else:
        query = select(SpareUsage).where(SpareUsage.department_id == dept)
    if status:
        query = query.where(SpareUsage.status == status)
    if equipment_id is not None:
        svc.check_equipment(db, equipment_id, dept)
        query = query.where(SpareUsage.equipment_id == equipment_id)
    if spare_id is not None:
        query = query.where(SpareUsage.spare_id == spare_id)
    rows, total = _page(db, query.order_by(SpareUsage.id.desc()), page, page_size)
    return {"items": [svc.usage_out(db, row, who, history_only=row.department_id != dept) for row in rows], "total": total}


@router.post("/usages", status_code=201)
def request_usage(body: UsageIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                  dept: int | None = Depends(get_dept)):
    usage = svc.request_usage(db, user, dept, body)
    commit(db)
    return svc.usage_out(db, usage, permissions.who(db, user))


@router.post("/usages/{usage_id:int}/confirm")
def confirm(usage_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.issue", dept)
    usage = svc.get_usage(db, usage_id, dept, lock=True)
    svc.confirm_usage(db, user, usage)
    commit(db)
    return svc.usage_out(db, usage, who)


@router.post("/usages/{usage_id:int}/cancel")
def cancel(usage_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
           dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.view", dept)
    usage = svc.get_usage(db, usage_id, dept, lock=True)
    permissions.require(usage.requested_by == user.id or who.dept_ok("spare.issue", dept))
    svc.cancel_usage(db, user, usage)
    commit(db)
    return svc.usage_out(db, usage, who)


@router.post("/usages/{usage_id:int}/return")
def return_stock(usage_id: int, body: ReturnIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                 dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.issue", dept)
    usage = svc.get_usage(db, usage_id, dept, lock=True)
    svc.return_usage(db, user, usage, **body.model_dump())
    commit(db)
    return svc.usage_out(db, usage, who)


@router.get("/locations")
def locations(db: Session = Depends(get_db), user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    """本车间用过的库位（入库 / 移库时选，避免同一个货架写成几种样子）。"""
    svc.require(permissions.who(db, user), "spare.view", dept)
    rows = db.scalars(select(SpareBalance.location).join(SparePart, SparePart.id == SpareBalance.spare_id)
                      .where(SparePart.department_id == dept).distinct())
    return sorted({r for r in rows if r})


@router.get("/movements")
def movements(spare_id: int | None = None, task_id: int | None = None, page: int = Query(1, ge=1),
              page_size: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
              user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.view", dept)
    query = select(SpareMovement).where(SpareMovement.department_id == dept)
    if spare_id is not None:
        query = query.where(SpareMovement.spare_id == spare_id)
    if task_id is not None:
        query = query.where(SpareMovement.task_id.in_(_task_ids(db, user, dept, task_id)))
    rows, total = _page(db, query.order_by(SpareMovement.id.desc()), page, page_size)
    return {"items": [svc.movement_out(db, row, who) for row in rows], "total": total}


@router.post("/movements/{movement_id:int}/reverse")
def reverse(movement_id: int, body: ReverseIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.adjust", dept)
    movement = db.scalar(select(SpareMovement).where(SpareMovement.id == movement_id,
                          SpareMovement.department_id == dept).with_for_update())
    if movement is None:
        raise HTTPException(404)
    result = svc.reverse_movement(db, user, movement, **body.model_dump())
    commit(db)
    return svc.movement_out(db, result, who)


@router.get("/{spare_id:int}")
def detail(spare_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
           dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.view", dept)
    return svc.part_out(db, svc.get_part(db, spare_id, dept), who)


@router.patch("/{spare_id:int}")
def edit(spare_id: int, body: SpareUpdate, response: Response, db: Session = Depends(get_db),
         user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.manage", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    data = body.model_dump(exclude_unset=True)
    expected, change = data.pop("expected", None), uuid4().hex
    change_undo.lock(db, part)
    before = svc.snapshot(part)
    if expected:
        change_undo.check_expected(db, change_undo.SPARE, part, expected, before)
    svc.save_part(db, user, dept, data, part=part, change=change)
    changed = change_undo.changed_fields(before, svc.snapshot(part))
    commit(db)
    if changed:
        response.headers[change_undo.HEADER] = change
    translation_service.enqueue_spare(part.id)
    return svc.part_out(db, part, who)


@router.post("/{spare_id:int}/unlink")
def unlink(spare_id: int, body: UnlinkIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
           dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.manage", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    svc.unlink(db, user, part, body.note)
    commit(db)
    return svc.part_out(db, part, who)


@router.delete("/{spare_id:int}", status_code=204)
def delete(spare_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
           dept: int | None = Depends(get_dept)):
    svc.require(permissions.who(db, user), "spare.manage", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    if part.merged_codes or db.scalar(select(SpareUsage.id).where(SpareUsage.spare_id == part.id).limit(1)) or db.scalar(
        select(SpareMovement.id).where(SpareMovement.spare_id == part.id).limit(1)) or db.scalar(
        select(SpareIssue.id).where(SpareIssue.spare_id == part.id).limit(1)) or any(b.quantity or b.reserved_qty for b in part.balances):
        raise HTTPException(409, "spare already used")
    audit.log(db, user_id=user.id, action="delete", entity="spare_part", entity_id=part.id, old={"code": part.code})
    part.equipment = []
    for balance in part.balances:
        db.delete(balance)
    db.delete(part)
    commit(db)


@router.post("/{spare_id:int}/receive")
def receive(spare_id: int, body: ReceiveIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.receive", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    if not part.is_active:
        raise HTTPException(400, "spare inactive")
    result = svc.receive(db, user, part, **body.model_dump())
    commit(db)
    return svc.movement_out(db, result, who)


@router.post("/{spare_id:int}/count")
def count(spare_id: int, body: CountIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
          dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.adjust", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    result = svc.count_stock(db, user, part, **body.model_dump())
    commit(db)
    return svc.movement_out(db, result, who)


@router.post("/{spare_id:int}/transfer")
def transfer(spare_id: int, body: TransferIn, db: Session = Depends(get_db), user: User = Depends(get_current_user),
             dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.receive", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    result = svc.transfer(db, user, part, **body.model_dump())
    commit(db)
    return svc.movement_out(db, result, who)


@router.post("/{spare_id:int}/photo")
async def upload_photo(spare_id: int, file: UploadFile = File(...), db: Session = Depends(get_db),
                       user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.manage", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    data = await file.read(20 * 1024 * 1024 + 1)
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "file too large")
    try:
        path = process_spare_photo(data, Path(get_settings().upload_dir))
    except InvalidImage:
        raise HTTPException(400, "not a supported image") from None
    audit.log(db, user_id=user.id, action="update", entity="spare_part", entity_id=part.id, field="photo", old=part.photo_path, new=path)
    part.photo_path = path
    commit(db)
    return svc.part_out(db, part, who)


@router.delete("/{spare_id:int}/photo")
def delete_photo(spare_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
                 dept: int | None = Depends(get_dept)):
    who = permissions.who(db, user)
    svc.require(who, "spare.manage", dept)
    part = svc.get_part(db, spare_id, dept, lock=True)
    audit.log(db, user_id=user.id, action="update", entity="spare_part", entity_id=part.id, field="photo", old=part.photo_path, new=None)
    part.photo_path = None
    commit(db)
    return svc.part_out(db, part, who)


@router.get("/{spare_id:int}/photo", include_in_schema=False)
def photo(spare_id: int, t: str, db: Session = Depends(get_db)):
    part = db.get(SparePart, spare_id)
    if part is None or not part.photo_path or not verify_spare_photo_token(t, spare_id):
        raise HTTPException(404)
    path = Path(get_settings().upload_dir) / part.photo_path
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=43200"})

"""指定厂部管理员、车间管理员（只有系统管理员）。"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import areas, audit
from ..db import get_db
from ..models import AreaAdmin, Plant, User, Workshop
from ..security import require_admin

router = APIRouter(prefix="/api/area-admins", tags=["departments"])


class AreaIn(BaseModel):
    user_id: int
    plant_id: int | None = None
    workshop_id: int | None = None


class AreaOut(AreaIn):
    id: int
    username: str
    full_name: str
    effective: bool  # 账号停用、或改成了点头像登录：指定还在，权限不生效


class Candidate(BaseModel):
    id: int
    username: str
    full_name: str


class AreaList(BaseModel):
    admins: list[AreaOut]
    candidates: list[Candidate]  # 能指定的账号


@router.get("", response_model=AreaList)
def list_areas(plant_id: int | None = None, workshop_id: int | None = None,
               db: Session = Depends(get_db), _: User = Depends(require_admin)):
    if (plant_id is None) == (workshop_id is None):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "choose a division or a workshop")
    where = AreaAdmin.plant_id == plant_id if plant_id is not None else AreaAdmin.workshop_id == workshop_id
    users = {u.id: u for u in db.scalars(select(User).order_by(User.full_name))}
    rows = db.scalars(select(AreaAdmin).where(where).order_by(AreaAdmin.id)).all()
    admins = [AreaOut(id=r.id, user_id=r.user_id, plant_id=r.plant_id, workshop_id=r.workshop_id,
                      username=users[r.user_id].username, full_name=users[r.user_id].full_name,
                      effective=users[r.user_id].is_active and areas.can_appoint(db, users[r.user_id]))
              for r in rows]
    taken = {r.user_id for r in rows}
    return AreaList(admins=admins, candidates=[
        Candidate(id=u.id, username=u.username, full_name=u.full_name)
        for u in users.values() if u.is_active and u.id not in taken and areas.can_appoint(db, u)])


def _new(row: AreaAdmin) -> dict:
    return {"user_id": row.user_id, "plant_id": row.plant_id, "workshop_id": row.workshop_id}


@router.post("", status_code=201)
def add_area(body: AreaIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if (body.plant_id is None) == (body.workshop_id is None):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "choose a division or a workshop")
    if body.plant_id is not None and db.get(Plant, body.plant_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "plant not found")
    if body.workshop_id is not None and db.get(Workshop, body.workshop_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "workshop not found")
    user = db.get(User, body.user_id)
    if user is None or not user.is_active or not areas.can_appoint(db, user):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "this account cannot be an area admin")
    row = AreaAdmin(**body.model_dump())
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "already an area admin") from None
    audit.log(db, user_id=admin.id, action="create", entity="area_admin", entity_id=row.id, new=_new(row))
    db.commit()
    return {"id": row.id}


@router.delete("/{area_id}", status_code=204)
def remove_area(area_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    row = db.get(AreaAdmin, area_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    audit.log(db, user_id=admin.id, action="delete", entity="area_admin", entity_id=row.id, old=_new(row))
    db.delete(row)
    db.commit()

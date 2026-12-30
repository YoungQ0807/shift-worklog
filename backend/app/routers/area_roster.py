"""公司 / 厂部 / 车间一级的人员名册和账号（用户 2026-12-30 定的四级）。只读；增改仍走 /api/workers。

公司：系统管理员看全部。厂部、车间：系统管理员和该范围的管理员。班组一级仍用原来的员工名册页。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import areas, permissions
from ..db import get_db
from ..models import Department, Plant, Role, User, Worker, Workshop
from ..schemas import RosterWorkerOut
from ..security import get_current_user
from .workers import _can_manage_account

router = APIRouter(prefix="/api/area-roster", tags=["departments"])


class Unit(BaseModel):
    """名册里能放人的一个位置：公司 / 厂部 / 车间直属，或某个班组单位。"""
    key: str  # c / p<id> / w<id> / d<id>
    name_zh: str = ""
    name_sr: str = ""
    name_en: str = ""


class RoleChoice(BaseModel):
    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str
    department_id: int | None
    assignable: bool  # 当前这个人能不能分给别人


class Person(RosterWorkerOut):
    unit: str
    editable: bool  # 能改资料、角色、删除
    account: bool  # 能管账号
    username: str | None = None


class AreaRoster(BaseModel):
    units: list[Unit]
    roles: list[RoleChoice]
    workers: list[Person]


def _unit(key: str, row) -> Unit:
    return Unit(key=key, name_zh=row.name_zh, name_sr=row.name_sr, name_en=row.name_en)


@router.get("", response_model=AreaRoster)
def area_roster(plant: str | None = None, workshop: int | None = None,
                db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scope = areas.of(db, user)
    plants = db.scalars(select(Plant).order_by(Plant.sort_order, Plant.id)).all()
    shops = db.scalars(select(Workshop).order_by(Workshop.sort_order, Workshop.id)).all()
    depts = db.scalars(select(Department).order_by(Department.sort_order, Department.id)).all()
    if workshop is not None:
        ok = workshop in scope.workshops or (scope.everything and any(s.id == workshop for s in shops))
        plants, shops = [], [s for s in shops if s.id == workshop]
        depts = [d for d in depts if d.workshop_id == workshop]
    elif plant is not None:
        ok = scope.plant_ok(plant)
        plants = [p for p in plants if p.code == plant]
        shops = [s for s in shops if s.plant == plant]
        ids = {s.id for s in shops}
        # 不归任何车间的班组算选矿厂直属
        depts = [d for d in depts if d.workshop_id in ids or (d.workshop_id is None and plant == "concentrator")]
    else:
        ok = scope.everything
    if not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not your department")

    company = plant is None and workshop is None
    units = [Unit(key="c")] if company else []
    units += [_unit(f"p{p.id}", p) for p in plants]
    units += [_unit(f"w{s.id}", s) for s in shops]
    units += [_unit(f"d{d.id}", d) for d in depts]
    keys = {u.key for u in units}

    who = permissions.who(db, user)
    roles = db.scalars(select(Role).order_by(Role.sort_order, Role.id)).all()
    mine = {d.id for d in depts}
    choices = [RoleChoice(id=r.id, code=r.code, name_zh=r.name_zh, name_sr=r.name_sr, name_en=r.name_en,
                          department_id=r.department_id,
                          assignable=who.is_admin or areas.role_within_limit(db, r.permissions))
               for r in roles if company or r.department_id is None or r.department_id in mine]
    by_id = {r.id: r for r in roles}
    member = next((r for r in roles if r.code == "member"), None)
    users = {u.worker_id: u for u in db.scalars(select(User).where(User.worker_id.is_not(None)))}

    guarded = areas.protected_ids(db)
    out = []
    for w in db.scalars(select(Worker).order_by(Worker.name, Worker.id)):
        key = (f"d{w.department_id}" if w.department_id else f"w{w.workshop_id}" if w.workshop_id
               else f"p{w.plant_id}" if w.plant_id else "c")
        if key not in keys:
            continue
        role = by_id.get(w.role_id) or member
        editable = who.is_admin or ((role is None or areas.role_within_limit(db, role.permissions))
                                    and not (w.id != user.worker_id and w.id in guarded))
        account = _can_manage_account(db, user, w, who, scope, guarded)
        u = users.get(w.id)
        out.append(Person(**RosterWorkerOut.model_validate(w).model_dump(), unit=key, editable=editable,
                          account=account,
                          username=u.username if u and account and permissions.account_mode(db, w) == "password" else None))
    return AreaRoster(units=units, roles=choices, workers=out)

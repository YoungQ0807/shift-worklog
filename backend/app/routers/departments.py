"""单位（界面上叫车间）和它们的上一级车间（workshops）：导航页的列表（不需要登录）、新增 / 修改 / 删除（系统管理员）。"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import nav_fixed
from .. import areas, audit, inspection_service, permissions, translation_service
from ..db import Base, begin_sqlite_write, get_db
from ..departments import all_departments
from ..models import Department, Plant, Team, User, Worker, Workshop
from ..schedule_service import load_schedule, local_now
from ..schemas import DepartmentOut, FaultCategory
from ..security import get_current_user, require_admin
from ..wincc import views as wincc_views

router = APIRouter(prefix="/api/departments", tags=["departments"])
workshop_router = APIRouter(prefix="/api/workshops", tags=["departments"])

plant_router = APIRouter(prefix="/api/plants", tags=["departments"])


class WorkshopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name_zh: str
    name_sr: str
    name_en: str
    plant: str
    sort_order: int


class TeamName(BaseModel):
    id: int
    name_zh: str
    name_sr: str
    name_en: str


class PortalDept(DepartmentOut):
    teams: int  # 有几个班组
    on_duty_team_ids: list[int]  # 此刻在班的班组（主班组在前）
    on_duty_teams: list[TeamName]  # 同上，带名字（导航页没登录，拿不到班组列表）


class PlantOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str


class PortalOut(BaseModel):
    shift_kind: str  # 此刻是哪个班次
    departments: list[PortalDept]
    workshops: list[WorkshopOut]
    plants: list[PlantOut]
    fixed: dict[str, nav_fixed.Button]  # 固定按钮的名称、隐藏、位置


@router.get("", response_model=PortalOut)
def portal(db: Session = Depends(get_db)):
    """导航页：所有车间（含停用的，前端只显示在用的）和此刻各车间在班的班组。不需要登录。"""
    sched = load_schedule(db)
    d, k = sched.shift_at(local_now())
    names = {t.id: t for t in db.scalars(select(Team))}
    out = []
    for dep in all_departments(db):
        on = sched.teams_on(d, k, dep.id)
        on.sort(key=lambda t: not t.is_main)
        out.append(PortalDept(**DepartmentOut.model_validate(dep).model_dump(),
                              teams=sum(1 for t in sched.teams if t.dept == dep.id),
                              on_duty_team_ids=[t.id for t in on],
                              on_duty_teams=[TeamName(id=t.id, name_zh=names[t.id].name_zh, name_sr=names[t.id].name_sr,
                                                      name_en=names[t.id].name_en) for t in on]))
    shops = db.scalars(select(Workshop).order_by(Workshop.sort_order, Workshop.id)).all()
    return PortalOut(fixed=nav_fixed.load(db), shift_kind=k, departments=out, workshops=[WorkshopOut.model_validate(w) for w in shops],
                     plants=[PlantOut.model_validate(p) for p in db.scalars(select(Plant).order_by(Plant.sort_order, Plant.id))])


class DepartmentIn(BaseModel):
    name_zh: str = Field(default="", max_length=100)
    name_sr: str = Field(default="", max_length=100)
    name_en: str = Field(default="", max_length=100)
    is_active: bool = True
    sort_order: int | None = None
    default_fault_category: FaultCategory | None = None  # 不传不改，传 null 清空
    workshop_id: int | None = None  # 归哪个车间：不传不改，传 null 不归任何车间


def _names(body) -> dict | None:
    """三语名称；一个都没填时返回 None。"""
    names = {l: getattr(body, f"name_{l}").strip() for l in ("zh", "sr", "en")}
    if not any(names.values()):
        return None
    filled = translation_service.fill_names(names)  # 只填了一种语言：自动翻译其他的
    return {f"name_{l}": translation_service.fit(filled[l], 100) for l in ("zh", "sr", "en")}


def _require(ok: bool) -> None:
    permissions.require(ok, "not your area")


def _fields(body: DepartmentIn, db: Session) -> dict:
    out = _names(body)
    if out is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "department name required")
    out["is_active"] = body.is_active
    if body.sort_order is not None:
        out["sort_order"] = body.sort_order
    if "default_fault_category" in body.model_fields_set:
        out["default_fault_category"] = body.default_fault_category
    if "workshop_id" in body.model_fields_set:
        if body.workshop_id is not None and db.get(Workshop, body.workshop_id) is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "workshop not found")
        out["workshop_id"] = body.workshop_id
    return out


@router.post("", response_model=DepartmentOut, status_code=201)
def create_department(body: DepartmentIn, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    _require(areas.of(db, admin).shop_ok(body.workshop_id))
    f = _fields(body, db)
    n = (db.scalar(select(func.max(Department.id))) or 0) + 1
    code = f"D{n}"
    while db.scalar(select(Department.id).where(Department.code == code)):
        n += 1
        code = f"D{n}"
    f.setdefault("sort_order", (db.scalar(select(func.max(Department.sort_order))) or 0) + 1)
    dep = Department(code=code, **f)
    db.add(dep)
    db.flush()
    audit.log(db, user_id=admin.id, action="create", entity="department", entity_id=dep.id, new=f)
    db.commit()
    return dep


def _keep_active(db: Session, dept_id: int) -> None:
    begin_sqlite_write(db)
    active = db.scalars(select(Department.id).where(Department.is_active.is_(True))
                        .order_by(Department.id).with_for_update()).all()
    if not any(i != dept_id for i in active):
        raise HTTPException(409, "keep at least one active department")


@router.put("/{dept_id}", response_model=DepartmentOut)
def update_department(dept_id: int, body: DepartmentIn, db: Session = Depends(get_db),
                      admin: User = Depends(get_current_user)):
    scope = areas.of(db, admin)
    dep = db.get(Department, dept_id)
    if dep is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    # 原来的车间和要改去的车间都得归自己管
    _require(scope.shop_ok(dep.workshop_id)
             and ("workshop_id" not in body.model_fields_set or scope.shop_ok(body.workshop_id)))
    f = _fields(body, db)
    if not f["is_active"] and dep.is_active:
        _keep_active(db, dep.id)
    if f["is_active"] and not dep.is_active:
        inspection_service.resume_department(db, dep.id)
    audit.log_changes(db, dep, f, user_id=admin.id, entity="department", entity_id=dep.id)
    db.commit()
    return dep


def _refs(db: Session, dept_id: int) -> int:
    n = 0
    for table in Base.metadata.sorted_tables:
        for col in table.columns:
            if any(fk.column.table.name == "departments" for fk in col.foreign_keys):
                n += db.scalar(select(func.count()).select_from(table).where(col == dept_id)) or 0
    return n


@router.delete("/{dept_id}", status_code=204)
def delete_department(dept_id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    """只能删除空车间（没有班组、员工、设备、巡查项……）；用过的请停用。"""
    dep = db.get(Department, dept_id)
    if dep is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    _require(areas.of(db, admin).shop_ok(dep.workshop_id))
    _keep_active(db, dept_id)
    if _refs(db, dept_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "department in use; deactivate it instead")
    audit.log(db, user_id=admin.id, action="delete", entity="department", entity_id=dept_id,
              old={"name_zh": dep.name_zh, "code": dep.code})
    db.delete(dep)
    db.commit()


class WorkshopIn(BaseModel):
    name_zh: str = Field(default="", max_length=100)
    name_sr: str = Field(default="", max_length=100)
    name_en: str = Field(default="", max_length=100)
    plant: str = Field(default="concentrator", max_length=20)


def _commit(db: Session, status_code: int, message: str) -> None:
    """外键挡下的并发操作（一边删厂部、一边往里放车间）：报成普通的错误，不是 500。"""
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code, message) from None


def _shop_fields(body: WorkshopIn, db: Session) -> dict:
    if db.scalar(select(Plant.id).where(Plant.code == body.plant)) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "plant not found")
    names = _names(body)
    if names is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "workshop name required")
    return {**names, "plant": body.plant}


class OrderIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)


def _reorder(db: Session, model, entity: str, ids: list[int], admin: User) -> None:
    """按给出的顺序重排这几项：它们原来占的几个排序号按新顺序分给它们，别的项不动。"""
    rows = {r.id: r for r in db.scalars(select(model).where(model.id.in_(ids)))}
    if len(rows) != len(ids):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "order list is out of date")
    for row_id, order in zip(ids, sorted(r.sort_order for r in rows.values())):
        audit.log_changes(db, rows[row_id], {"sort_order": order}, user_id=admin.id, entity=entity, entity_id=row_id)
        rows[row_id].sort_order = order
    db.commit()


@workshop_router.put("/order", status_code=204)
def order_workshops(body: OrderIn, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    scope = areas.of(db, admin)
    _require(all(scope.plant_ok(p) for p in db.scalars(select(Workshop.plant).where(Workshop.id.in_(body.ids)))))
    _reorder(db, Workshop, "workshop", body.ids, admin)


@workshop_router.post("", response_model=WorkshopOut, status_code=201)
def create_workshop(body: WorkshopIn, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    _require(areas.of(db, admin).plant_ok(body.plant))
    f = {**_shop_fields(body, db),
         "sort_order": (db.scalar(select(func.max(Workshop.sort_order))) or 0) + 1}
    shop = Workshop(**f)
    db.add(shop)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(400, "plant not found") from None
    audit.log(db, user_id=admin.id, action="create", entity="workshop", entity_id=shop.id, new=f)
    _commit(db, 400, "plant not found")
    return shop


@workshop_router.put("/{workshop_id}", response_model=WorkshopOut)
def update_workshop(workshop_id: int, body: WorkshopIn, db: Session = Depends(get_db),
                    admin: User = Depends(get_current_user)):
    scope = areas.of(db, admin)
    shop = db.get(Workshop, workshop_id)
    if shop is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    _require(scope.plant_ok(shop.plant) and scope.plant_ok(body.plant))
    f = _shop_fields(body, db)
    audit.log_changes(db, shop, f, user_id=admin.id, entity="workshop", entity_id=shop.id)
    _commit(db, 400, "plant not found")
    return shop


@workshop_router.delete("/{workshop_id}", status_code=204)
def delete_workshop(workshop_id: int, db: Session = Depends(get_db), admin: User = Depends(get_current_user)):
    """只能删下面没有单位的车间。"""
    begin_sqlite_write(db)
    shop = db.get(Workshop, workshop_id)
    if shop is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    _require(areas.of(db, admin).plant_ok(shop.plant))
    if db.scalar(select(Department.id).where(Department.workshop_id == workshop_id).limit(1)) \
            or db.scalar(select(Worker.id).where(Worker.workshop_id == workshop_id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "workshop in use")
    audit.log(db, user_id=admin.id, action="delete", entity="workshop", entity_id=workshop_id,
              old={"name_zh": shop.name_zh})
    wincc_views.discard(db, admin.id, shop=workshop_id)
    db.delete(shop)
    db.commit()


class PlantIn(BaseModel):
    name_zh: str = Field(default="", max_length=100)
    name_sr: str = Field(default="", max_length=100)
    name_en: str = Field(default="", max_length=100)


def _plant_names(body: PlantIn) -> dict:
    names = _names(body)
    if names is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "division name required")
    return names


@plant_router.put("/order", status_code=204)
def order_plants(body: OrderIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _reorder(db, Plant, "plant", body.ids, admin)


@plant_router.post("", response_model=PlantOut, status_code=201)
def create_plant(body: PlantIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    f = {**_plant_names(body), "sort_order": (db.scalar(select(func.max(Plant.sort_order))) or 0) + 1}
    plant = Plant(code=f"p{uuid.uuid4().hex[:8]}", **f)
    db.add(plant)
    db.flush()
    audit.log(db, user_id=admin.id, action="create", entity="plant", entity_id=plant.id, new=f)
    db.commit()
    return plant


@plant_router.put("/{plant_id}", response_model=PlantOut)
def update_plant(plant_id: int, body: PlantIn, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plant not found")
    f = _plant_names(body)
    audit.log_changes(db, plant, f, user_id=admin.id, entity="plant", entity_id=plant.id)
    for key, value in f.items():
        setattr(plant, key, value)
    db.commit()
    return plant


@plant_router.delete("/{plant_id}", status_code=204)
def delete_plant(plant_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    plant = db.get(Plant, plant_id)
    if plant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "plant not found")
    # 选矿厂下面挂着 MPP MES 和全厂导航，不能删
    if plant.code == "concentrator" or db.scalar(select(Workshop.id).where(Workshop.plant == plant.code).limit(1)) \
            or db.scalar(select(Worker.id).where(Worker.plant_id == plant_id).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "division in use")
    audit.log(db, user_id=admin.id, action="delete", entity="plant", entity_id=plant.id,
              old={"name_zh": plant.name_zh, "code": plant.code})
    db.delete(plant)
    # 历史记录等也会引用厂部。由外键统一拦截，area_admins 仍级联删除。
    _commit(db, 409, "division in use")

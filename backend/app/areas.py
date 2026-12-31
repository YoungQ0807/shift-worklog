"""厂部管理员、车间管理员（用户 2026-12-30 定的分级：公司 → 厂部 → 车间 → 班组）。

系统管理员指定账号管某个厂部或车间：厂部管理员管本厂部的车间和班组，车间管理员管本车间的班组。
进到范围内的某个班组时，权限相当于那里的「班组管理员」（permissions.who）；出了范围、全厂一份的功能仍看自己的角色。
点头像 + 个人密码登录的账号不能当管理员（指定后角色改成这种登录方式的，管理权限同时失效）。
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import permissions
from .models import AreaAdmin, Department, Plant, Role, User, Worker, Workshop


@dataclass(frozen=True)
class Areas:
    everything: bool = False  # 系统管理员
    plants: frozenset[str] = frozenset()  # 厂部 code
    workshops: frozenset[int] = frozenset()  # 含所管厂部下面的车间

    def plant_ok(self, code: str) -> bool:
        return self.everything or code in self.plants

    def shop_ok(self, workshop_id: int | None) -> bool:
        """workshop_id 为空 = 不归任何车间的班组，算选矿厂直属。"""
        if workshop_id is None:
            return self.plant_ok("concentrator")
        return self.everything or workshop_id in self.workshops


def can_appoint(db: Session, user: User) -> bool:
    if user.role == "admin":
        return False  # 系统管理员本来就什么都能管
    worker = db.get(Worker, user.worker_id) if user.worker_id else None
    return bool(worker and permissions.account_mode(db, worker) != "pin")


def covers(db: Session, scope: Areas, department_id: int | None, workshop_id: int | None, plant_id: int | None) -> bool:
    """名册里的这个位置（班组单位 / 车间直属 / 厂部直属 / 公司直属）在不在管理范围里。"""
    if scope.everything:
        return True
    if not scope.plants and not scope.workshops:  # 不是管理员：不用查库（名册列表每人调一次）
        return False
    if department_id is not None:
        dept = db.get(Department, department_id)  # get：同一请求里不重复查
        return dept is not None and scope.shop_ok(dept.workshop_id)
    if workshop_id is not None:
        return workshop_id in scope.workshops
    if plant_id is not None:
        plant = db.get(Plant, plant_id)
        return plant is not None and plant.code in scope.plants
    return False


def protected_ids(db: Session) -> set[int]:
    """账号受保护（见 protected）的名册编号；列名册时一次查完。"""
    return set(db.scalars(select(User.worker_id).outerjoin(AreaAdmin, AreaAdmin.user_id == User.id)
                          .where(User.worker_id.is_not(None), (User.role == "admin") | AreaAdmin.id.is_not(None))))


def protected(db: Session, w: Worker) -> bool:
    """系统管理员、厂部 / 车间管理员本人的账号：只有系统管理员（或本人）能动，免得下级靠重设密码拿到上级权限。"""
    u = db.scalar(select(User).where(User.worker_id == w.id))
    if u is None:
        return False
    return u.role == "admin" or db.scalar(select(AreaAdmin.id).where(AreaAdmin.user_id == u.id).limit(1)) is not None


def role_within_limit(db: Session, perms: dict | None) -> bool:
    """厂部 / 车间管理员能分的角色：最高到「班组管理员」，全厂范围只有人人都有的那几项。"""
    top = db.scalar(select(Role).where(Role.code == "dept_admin"))
    limit = permissions.normalize(top.permissions if top else {})
    rank = permissions.RANK
    for k, v in permissions.normalize(perms or {}).items():
        member = permissions.MEMBER_PERMS[k]
        if v == "all" and member != "all":
            return False
        if rank[v] > max(rank[limit[k]], rank[member]):
            return False
    return True


def departments_of(db: Session, user: User) -> set[int]:
    """厂部 / 车间管理员范围里的班组单位（在这些单位里相当于班组管理员）。系统管理员返回空（本来就都能管）。"""
    scope = of(db, user)
    if scope.everything or not (scope.plants or scope.workshops):
        return set()
    return {d.id for d in db.scalars(select(Department)) if scope.shop_ok(d.workshop_id)}


def of(db: Session, user: User) -> Areas:
    if user.role == "admin":
        return Areas(everything=True)
    rows = db.scalars(select(AreaAdmin).where(AreaAdmin.user_id == user.id)).all()
    if not rows or not can_appoint(db, user):
        return Areas()
    plants = set(db.scalars(select(Plant.code).where(Plant.id.in_([r.plant_id for r in rows if r.plant_id]))))
    shops = {r.workshop_id for r in rows if r.workshop_id}
    if plants:
        shops |= set(db.scalars(select(Workshop.id).where(Workshop.plant.in_(plants))))
    return Areas(False, frozenset(plants), frozenset(shops))

"""厂部管理员、车间管理员（用户 2026-12-30 定的分级：公司 → 厂部 → 车间 → 班组）。

系统管理员指定账号管某个厂部或车间。现在只管组织结构：厂部管理员管本厂部的车间和班组，
车间管理员管本车间的班组；他们在班组里的业务权限仍看自己的角色。
点头像 + 个人密码登录的账号不能当管理员（指定后角色改成这种登录方式的，管理权限同时失效）。
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import permissions
from .models import AreaAdmin, Plant, User, Worker, Workshop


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
    role = permissions.role_of(db, db.get(Worker, user.worker_id) if user.worker_id else None)
    return bool(role and role.login_mode != "pin")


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

"""车间（部门）：班组之上的一层。

- 每个班组属于一个车间（teams.department_id）；排班的主班组、合并显示、交接顺序、排班检查都只在车间内算（shifts.py）。
- 员工的车间（workers.department_id）：有班组时自动等于班组的车间（下面的 before_flush 同步），没有班组的人单独设。
- 「当前车间」：页面上正在看哪个车间。请求头 X-Department 指定；只有能看全厂的人（系统管理员、task.view 为 all）
  才能切换，其他人永远是自己的车间（current / get_dept）。
- 只有一个车间时，前端不显示车间，和以前完全一样。
"""

from fastapi import Depends, HTTPException, Request
from sqlalchemy import event, inspect, select
from sqlalchemy.orm import Session

from . import areas, audit, permissions
from .db import begin_sqlite_write, get_db
from .models import Department, Role, Team, User, Worker
from .security import get_current_user


@event.listens_for(Session, "before_flush")
def _sync_worker_department(session: Session, _ctx, _instances) -> None:
    """车间跟着班组走。调出车间后不再保留原车间的专用角色。"""
    for obj in list(session.new) + list(session.dirty):
        if not isinstance(obj, Worker):
            continue
        if obj.team_id is not None:
            team = session.get(Team, obj.team_id)
            if team is not None and obj.department_id != team.department_id:
                obj.department_id = team.department_id
        if obj.department_id is not None and (obj.plant_id is not None or obj.workshop_id is not None):
            obj.plant_id = obj.workshop_id = None
        # 也包括无班组员工直接调车间、整个班组换车间时已写入的新值。
        state = inspect(obj)
        if not state.persistent or not state.attrs.department_id.history.has_changes():
            continue
        begin_sqlite_write(session)
        # 排班读取名册后可能有人分配了角色。只刷新未显式修改的角色，保留同次调入时指定的新角色。
        if not state.attrs.role_id.history.has_changes():
            session.refresh(obj, ["role_id"], with_for_update=True)
        if obj.role_id is None:
            continue
        dept = session.scalar(select(Role.department_id).where(Role.id == obj.role_id).with_for_update(read=True))
        if dept is not None and dept != obj.department_id:
            audit.log(session, user_id=None, action="update", entity="worker", entity_id=obj.id,
                      field="role_id", old=obj.role_id, new=None,
                      extra={"reason": "department changed", "from": dept, "to": obj.department_id})
            obj.role_id = None


def all_departments(db: Session, active_only: bool = False) -> list[Department]:
    q = select(Department).order_by(Department.sort_order, Department.id)
    if active_only:
        q = q.where(Department.is_active.is_(True))
    return list(db.scalars(q))


def default_id(db: Session) -> int | None:
    d = all_departments(db, active_only=True) or all_departments(db)
    return d[0].id if d else None


def team_ids(db: Session, dept_id: int | None) -> set[int]:
    if dept_id is None:
        return set()
    return set(db.scalars(select(Team.id).where(Team.department_id == dept_id)))


def dept_of_team(db: Session, team_id: int | None) -> int | None:
    return db.scalar(select(Team.department_id).where(Team.id == team_id)) if team_id else None


def dept_of_user(db: Session, user: User) -> int | None:
    """账号自己的车间：名册里的车间；没有就按账号的班组。系统管理员为 None。"""
    if user.role == "admin":
        return None
    if user.worker_id:
        d = db.scalar(select(Worker.department_id).where(Worker.id == user.worker_id))
        if d is not None:
            return d
    return dept_of_team(db, user.team_id)


def _can_switch(user: User, perms: dict) -> bool:
    return user.role == "admin" or perms.get("task.view") == "all"


def can_switch(db: Session, user: User) -> bool:
    """能不能在各车间之间切换：系统管理员，或者「看任务」范围是全部的角色（例如厂长）。"""
    if user.role == "admin":
        return True
    worker = db.get(Worker, user.worker_id) if user.worker_id else None
    role = permissions.role_of(db, worker)
    return _can_switch(user, (role.permissions or {}) if role else {})


def sees(who: permissions.Who, dept_id: int | None, team_id: int | None = None) -> bool:
    """复用一次请求的权限上下文。借调只增加当前合并组里的班组，不开放整个车间。"""
    return (_can_switch(who.user, who.perms) or (dept_id is not None and dept_id == who.dept_id)
            or (team_id is not None and team_id in (who.group or ())))


def require_team_visible(db: Session, user: User, team_id: int) -> None:
    permissions.require(sees(permissions.who(db, user), dept_of_team(db, team_id), team_id), "not your department")


def require_active(db: Session, dept_id: int) -> None:
    if not db.get(Department, dept_id).is_active:
        raise HTTPException(409, "department inactive")


def current(db: Session, user: User, header: str | None) -> int | None:
    """当前车间：能切换的人按请求头，否则是自己的车间；都没有就用第一个车间。"""
    own = dept_of_user(db, user)
    if header:
        try:
            want = int(header)
        except ValueError:
            want = None
        if want is not None and db.get(Department, want) is not None \
                and (can_switch(db, user) or want in areas.departments_of(db, user)):
            return want
    return own if own is not None else default_id(db)


def get_dept(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> int | None:
    """FastAPI 依赖：当前车间 id。"""
    header = request.headers.get("X-Department")
    dept = current(db, user, header)
    if request.headers.get("X-Pinned-Department") == "1":
        target = db.get(Department, dept) if dept is not None else None
        if not target or not target.is_active or str(dept) != header:
            raise HTTPException(409, "draft department unavailable")
    return dept

"""角色权限页：增删改角色，勾选每个角色能做什么、范围、登录方式、首页是否单独显示。

系统管理员管全部角色；有 role.manage 的班组管理员只管本班组专用的自定义角色，给出的权限不超过自己的。
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import audit, translation_service
from ..db import get_db
from ..departments import get_dept
from ..models import Department, Role, User, Worker
from ..permissions import (
    GROUPS, LEADER_PERMS, MEMBER_PERMS, PERMS, TRANSFER_PERMS, Who, controls, normalize, require, role_of, who, within,
)
from ..security import get_current_user, require_admin

router = APIRouter(prefix="/api/roles", tags=["roles"])


class RoleIn(BaseModel):
    department_id: int | None = None
    name_zh: str = Field(default="", max_length=50)
    name_sr: str = Field(default="", max_length=50)
    name_en: str = Field(default="", max_length=50)
    permissions: dict[str, str] = {}
    login_mode: str = Field(default="pin", pattern="^(password|pin)$")
    show_on_top: bool = False


class RoleCreate(RoleIn):
    copy_from_role_id: int | None = None


class RolePatch(RoleIn):
    revision: int
    permissions: dict[str, object] = {}


class RoleOut(BaseModel):
    revision: int
    id: int
    code: str
    name_zh: str
    name_sr: str
    name_en: str
    permissions: dict[str, str]
    login_mode: str
    show_on_top: bool
    sort_order: int
    is_builtin: bool
    department_id: int | None
    people: int  # 名册里有多少人是这个角色
    account_ok: bool = False  # 只有角色列表给：当前这个人能不能管这个角色的人的账号


class PermDef(BaseModel):
    key: str
    scopes: list[str]
    group: str
    sensitive: bool
    needs: list[str]


def _out(db: Session, r: Role, show_permissions: bool = True) -> RoleOut:
    q = select(func.count()).select_from(Worker).where(Worker.is_active.is_(True))
    if r.code == "member":
        q = q.where((Worker.role_id == r.id) | Worker.role_id.is_(None))
    else:
        q = q.where(Worker.role_id == r.id)
    return RoleOut(revision=r.revision, id=r.id, code=r.code, name_zh=r.name_zh, name_sr=r.name_sr, name_en=r.name_en,
                   permissions=normalize(r.permissions or {}) if show_permissions else {},
                   department_id=r.department_id, login_mode=r.login_mode, show_on_top=r.show_on_top,
                   sort_order=r.sort_order, is_builtin=r.is_builtin, people=db.scalar(q) or 0)


@router.get("/perms", response_model=list[PermDef])
def perm_defs(_: User = Depends(get_current_user)):
    """所有权限和每个权限可选的范围（页面按这个画表格）。"""
    sensitive = {*TRANSFER_PERMS, "equipment.retire", "equipment.docs_delete", "ai.import", "spare.adjust",
                 "worker.assign_role", "worker.account", "topology.edit", "camera.edit", "wincc.edit", "wincc.link", "wincc.snapshot_edit"}
    needs = {"ai.import": ["equipment.docs_upload"], "equipment.import": ["equipment.manage"],
             "wincc.export": ["wincc.view"], "wincc.import": ["wincc.edit"],
             "wincc.link": ["equipment.manage"], "wincc.snapshot_edit": ["wincc.snapshot"]}
    needs.update({k: ["spare.view"] for k in GROUPS["spare"] if k != "spare.view"})
    return [PermDef(key=k, scopes=list(PERMS[k]), group=g, sensitive=k in sensitive, needs=needs.get(k, []))
            for g, keys in GROUPS.items() for k in keys]


@router.get("/presets")
def presets(_: User = Depends(get_current_user)):
    result = {}
    for group, keys in GROUPS.items():
        off = dict.fromkeys(keys, "none")
        full = dict.fromkeys(keys, "dept")
        leader = {k: LEADER_PERMS[k] for k in keys}
        options = {"off": off, "leader": leader, "full": full}
        if group == "task":
            options = {"member": {k: MEMBER_PERMS[k] for k in keys}, "leader": leader, "full": full}
        elif group == "equipment":
            for key in ("ai.import", "equipment.export", "equipment.docs_download"):
                full.pop(key)
            daily = dict.fromkeys(full, "none") | {"equipment.manage": "dept", "equipment.docs_upload": "dept"}
            options = {"off": off, "daily": daily, "full": full}
        elif group == "spare":
            stock = off | {f"spare.{k}": "dept" for k in ("view", "request", "receive", "issue", "export")}
            options = {"view": off | {"spare.view": "dept"}, "request": leader, "stock": stock, "full": full}
        elif group == "exam":
            options = {"off": off, "assign": off | {"exam.assign": "dept", "exam.scores": "dept"}, "full": full}
        elif group == "ai":
            options = {"off": off, "ask": off | {"ai.ask": "dept"}, "full": full}
        elif group == "topology":
            view = {"topology.view": "all", "camera.view": "all", "topology.edit": "none", "camera.edit": "none"}
            # 导出、导入单独授权：快捷档不带，也不关掉已经给的
            options = {"off": off, "view": view, "edit": dict.fromkeys(view, "all")}
        elif group == "overview":
            view = dict.fromkeys(keys, "all")
            options = {"off": off, "view": view}
        elif group == "wincc":
            view = {k: v for k, v in off.items() if k not in TRANSFER_PERMS}
            view["wincc.view"] = "all"
            options = {"off": off, "view": view, "edit": view | {"wincc.edit": "all"}}
        result[group] = [{"key": key, "permissions": perms} for key, perms in options.items()]
    return result


@router.get("", response_model=list[RoleOut])
def list_roles(include_all: bool = Query(False, alias="all"), db: Session = Depends(get_db),
               user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    q = select(Role).order_by(Role.sort_order, Role.id)
    if not include_all:
        q = q.where(Role.department_id.is_(None) | (Role.department_id == dept))
    # 借调时需要其他车间的角色名，权限只给系统管理员看。
    w = who(db, user)
    admin = include_all and w.is_admin
    return [_out(db, r, admin or r.department_id in (None, dept)).model_copy(update={"account_ok": controls(db, w, r)})
            for r in db.scalars(q)]


def _manager(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> Who:
    w = who(db, user)
    if not w.is_admin:
        mine = role_of(db, db.get(Worker, w.worker_id)) if w.worker_id else None
        require(w.has("role.manage") and w.dept_id is not None)
        require(mine is not None and mine.login_mode != "pin", "this permission needs password login")
    return w


def _own_role(db: Session, w: Who, r: Role) -> None:
    """班组管理员能不能动这个角色：本班组专用、不是内置、不是自己的、权限没有超过自己。"""
    if w.is_admin:
        return
    require(r.department_id == w.dept_id and not r.is_builtin, "only your own group's roles")
    mine = role_of(db, db.get(Worker, w.worker_id)) if w.worker_id else None
    require(mine is None or mine.id != r.id, "cannot edit your own role")
    require(within(w, r.permissions), "cannot grant more than your own permissions")


def _grant_ok(w: Who, dept: int | None, perms: dict, login_mode: str) -> None:
    if w.is_admin:
        return
    require(dept == w.dept_id, "only your own group's roles")
    require(within(w, perms), "cannot grant more than your own permissions")
    # 「全厂」范围只有系统管理员能给（自己手里有也不能转授）；人人都有的看拓扑图除外
    require(all(v != "all" or MEMBER_PERMS[k] == "all" for k, v in normalize(perms).items()),
            "cannot grant more than your own permissions")
    # 点头像 + 个人密码登录的角色不给账号和权限的管理权
    sensitive = ("role.manage", "worker.account", "worker.assign_role")
    require(login_mode != "pin" or all(normalize(perms)[k] == "none" for k in sensitive),
            "this permission needs password login")


def _check_department(db: Session, dept: int | None) -> None:
    if dept is not None and db.get(Department, dept) is None:
        raise HTTPException(400, "department not found")


def _names(names: dict[str, str]) -> dict[str, str]:
    first = next((v for v in names.values() if v), "")
    if not first:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "role name required")
    filled = translation_service.fill_names({k[5:]: v for k, v in names.items()})  # 没填的语言自动翻译
    return {f"name_{l}": translation_service.fit(filled[l], 50) for l in ("zh", "sr", "en")}


def _fields(body: RoleIn) -> dict:
    names = _names({k: getattr(body, k).strip() for k in ("name_zh", "name_sr", "name_en")})
    return {**names, "permissions": normalize(body.permissions), "login_mode": body.login_mode,
            "show_on_top": body.show_on_top}


@router.post("", response_model=RoleOut, status_code=201)
def create_role(body: RoleCreate, db: Session = Depends(get_db), w: Who = Depends(_manager),
                dept: int | None = Depends(get_dept)):
    department_id = body.department_id if "department_id" in body.model_fields_set else dept
    _check_department(db, department_id)
    if body.copy_from_role_id is not None:
        source = db.get(Role, body.copy_from_role_id)
        if source is None:
            raise HTTPException(404, "role not found")
        body.permissions = (source.permissions or {}) | body.permissions
    d = _fields(body) | {"department_id": department_id}
    _grant_ok(w, department_id, d["permissions"], d["login_mode"])
    n = (db.scalar(select(func.max(Role.id))) or 0) + 1
    r = Role(code=f"r{n}", sort_order=(db.scalar(select(func.max(Role.sort_order))) or 0) + 1, is_builtin=False, **d)
    db.add(r)
    db.flush()
    audit.log(db, user_id=w.user.id, action="create", entity="role", entity_id=r.id, new=d)
    db.commit()
    return _out(db, r)


@router.put("/{role_id}")
def outdated(role_id: int, admin: User = Depends(require_admin)):
    raise HTTPException(409, "page outdated, please refresh")


@router.patch("/{role_id}", response_model=RoleOut)
def update_role(role_id: int, body: RolePatch, db: Session = Depends(get_db), w: Who = Depends(_manager)):
    r = db.get(Role, role_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if r.revision != body.revision:
        raise HTTPException(409, "role changed by someone else")
    if any(k not in PERMS or v not in PERMS[k] for k, v in body.permissions.items()):
        raise HTTPException(422, "invalid permission")
    _own_role(db, w, r)
    old_perms = normalize(r.permissions or {})
    perms = old_perms | body.permissions
    target = body.department_id if "department_id" in body.model_fields_set else r.department_id
    _grant_ok(w, target, perms, body.login_mode if "login_mode" in body.model_fields_set else r.login_mode)
    d = body.model_dump(exclude_unset=True, exclude={"permissions", "revision"})
    if body.department_id is not None:
        _check_department(db, body.department_id)
        if r.code == "member":
            raise HTTPException(400, "member role must stay shared")
    names = ("name_zh", "name_sr", "name_en")
    if any(k in d for k in names):
        values = {k: d.get(k, getattr(r, k)).strip() for k in names}
        d.update(_names(values))
    if old_perms == perms and all(getattr(r, k) == v for k, v in d.items()):
        return _out(db, r)
    changed = db.execute(update(Role).where(Role.id == role_id, Role.revision == body.revision)
                         .values(revision=body.revision + 1))
    if not changed.rowcount:
        raise HTTPException(409, "role changed by someone else")
    # 更新版本号已锁住角色，再查是否有人使用（含停用、无车间），与名册分配角色互斥。
    if body.department_id is not None and body.department_id != r.department_id:
        other = select(Worker.id).where(Worker.role_id == r.id, Worker.department_id.is_distinct_from(body.department_id))
        if db.scalar(other.limit(1)) is not None:
            raise HTTPException(409, "role used by another department")
    audit.log_changes(db, r, d, user_id=w.user.id, entity="role", entity_id=r.id)
    for k in PERMS:  # 权限逐项留痕：「班长 task.edit: team → self」
        if old_perms.get(k) != perms.get(k):
            audit.log(db, user_id=w.user.id, action="update", entity="role", entity_id=r.id, field=f"perm:{k}",
                      old=old_perms.get(k), new=perms.get(k))
    r.permissions = perms
    db.commit()
    return _out(db, r)


@router.delete("/{role_id}", status_code=204)
def delete_role(role_id: int, db: Session = Depends(get_db), w: Who = Depends(_manager)):
    r = db.get(Role, role_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    _own_role(db, w, r)
    if r.is_builtin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "built-in role cannot be deleted")
    if db.scalar(select(func.count()).select_from(Worker).where(Worker.role_id == r.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "role in use")
    audit.log(db, user_id=w.user.id, action="delete", entity="role", entity_id=r.id, old={"name_zh": r.name_zh})
    db.delete(r)
    db.commit()

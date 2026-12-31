"""网络拓扑台账：读、保存、历史版本。页面是静态程序 frontend/public/topology-app/（嵌在「拓扑图 → 网络拓扑图」里）。

看 = 角色权限 topology.view；保存 = topology.edit。保存是整份替换：base_version 不是最新版就 409，不会盖掉别人的修改。
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import permissions, topology, topology_naming, topology_store
from ..db import get_db
from ..models import TopologyLedger, TopologyVersion, User, Worker
from ..schemas import UTCDateTime
from ..security import get_current_user
from . import transfers

router = APIRouter(prefix="/api/topology", tags=["topology"])
MAX_TEMPLATE = 8 * 1024 * 1024


class LedgerOut(BaseModel):
    version: int
    data: dict | None
    can_edit: bool
    can_export: bool
    can_import: bool
    user_id: int
    saved_at: UTCDateTime | None


class SaveIn(BaseModel):
    base_version: int
    data: dict
    template: str | None = Field(default=None, max_length=MAX_TEMPLATE)
    summary: dict | None = None  # 网页自己算的摘要，不用（后端重新算）


class PreviewIn(BaseModel):
    data: object
    naming: dict | None = None


class SavedOut(BaseModel):
    version: int
    saved_at: UTCDateTime


class VersionOut(BaseModel):
    version: int
    summary: dict
    saved_at: UTCDateTime
    saved_by: str


def viewer(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> permissions.Who:
    w = permissions.who(db, user)
    permissions.require(transfers.can_view(w, "topology"))
    return w


def editor(w: permissions.Who = Depends(viewer)) -> permissions.Who:
    permissions.require(w.has("topology.edit"))
    return w


@router.get("", response_model=LedgerOut)
def read(w: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    row = db.get(TopologyLedger, 1)
    return LedgerOut(version=row.version if row else 0, data=row.data if row else None, can_edit=w.has("topology.edit"),
                     can_export=transfers.can_export(w, "topology"), can_import=transfers.can_import(w, "topology"),
                     user_id=w.user.id, saved_at=row.saved_at if row else None)


@router.get("/template")
def template(_: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    return {"template": db.scalar(select(TopologyLedger.template).where(TopologyLedger.id == 1))}


@router.post("/cable-numbers/preview")
def preview(body: PreviewIn, _: permissions.Who = Depends(editor)):
    data = body.data
    if not topology.valid(data) or (body.naming is not None and not topology_naming.valid_shape(body.naming)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad topology data")
    ids = [r.get("_id") for r in topology.rows(data, "links")]
    opts = data.get("options") or {}
    if (not all(isinstance(i, str) and i.strip() for i in ids) or len(set(ids)) != len(ids)
            or not isinstance(opts, dict) or not isinstance(opts.get("区域", []), list)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad topology data")
    return topology_naming.preview(data, body.naming)


@router.put("", response_model=SavedOut)
def save(body: SaveIn, w: permissions.Who = Depends(editor), db: Session = Depends(get_db)):
    if not topology.valid(body.data):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "bad topology data")
    data = {k: v for k, v in body.data.items() if k != "saveHistory"}  # 历史由服务器记
    row = topology_store.locked(db)
    if body.base_version != (row.version if row else 0):
        raise HTTPException(status.HTTP_409_CONFLICT, "topology was changed by someone else")
    row = topology_store.store(db, w.user.id, row, data, body.template)
    return SavedOut(version=row.version, saved_at=row.saved_at)


@router.get("/versions", response_model=list[VersionOut])
def versions(_: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    rows = db.execute(select(TopologyVersion.version, TopologyVersion.summary, TopologyVersion.saved_at, User.username,
                             Worker.name).outerjoin(User, User.id == TopologyVersion.saved_by)
                      .outerjoin(Worker, Worker.id == User.worker_id).order_by(TopologyVersion.version.desc()))
    return [VersionOut(version=v, summary=m, saved_at=at, saved_by=name or username or "") for v, m, at, username, name in rows]


@router.get("/versions/{version}")
def version_data(version: int, _: permissions.Who = Depends(viewer), db: Session = Depends(get_db)):
    row = db.get(TopologyVersion, version)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return {"data": row.data}

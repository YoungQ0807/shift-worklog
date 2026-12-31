"""浏览器在本地生成或读取文件前，按当前账号核对权限并留痕。"""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .. import audit
from ..db import get_db
from ..models import User
from ..permissions import Who, require, who
from ..security import get_current_user

router = APIRouter(prefix="/api/transfers", tags=["transfers"])


class FileTransferIn(BaseModel, extra="forbid"):
    kind: Literal[
        "wincc_points", "wincc_html", "wincc_screens", "wincc_parts", "wincc_checks", "wincc_import", "wincc_backup",
        "topology_xlsx", "topology_html", "topology_dxf", "topology_svg", "topology_import",
        "camera_json", "camera_html", "camera_cad", "camera_ips", "camera_import", "camera_backup",
    ]


def can_view(w: Who, module: str) -> bool:
    return w.has(f"{module}.view") or w.has(f"{module}.edit")


def can_export(w: Who, module: str) -> bool:
    # 两张拓扑图共用导入导出权限，看和改仍各管各的。
    return can_view(w, module) and w.has("wincc.export" if module == "wincc" else "topology.export")


def can_import(w: Who, module: str) -> bool:
    return w.has(f"{module}.edit") and w.has("wincc.import" if module == "wincc" else "topology.import")


@router.post("", status_code=204)
def transfer(body: FileTransferIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    w = who(db, user)
    module, _, operation = body.kind.partition("_")
    if operation == "backup":  # 覆盖前备份或保存冲突时抢救本人的修改
        require(w.has(f"{module}.edit"))
    elif operation == "import":
        require(can_import(w, module))
    else:
        require(can_export(w, module))
    audit.log(db, user_id=user.id, action="import" if operation == "import" else "export",
              entity="camera_topology" if module == "camera" else module, entity_id=body.kind)
    db.commit()

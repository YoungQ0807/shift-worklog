"""撤销本次修改：先看会恢复成什么，再执行。权限和车间范围同原来的编辑接口。"""
from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import change_undo as service, permissions, spare_service, translation_service
from ..db import get_db
from ..departments import get_dept
from ..models import EquipmentPart, User
from ..security import get_current_user
from .equipment import _part_for_write
from .spares import StockRoute, commit

router = APIRouter(prefix="/api/undo", tags=["undo"], route_class=StockRoute)
Kind = Literal["spare", "part"]


def _target(db, user, dept, kind, ident):
    if kind == "spare":
        spare_service.require(permissions.who(db, user), "spare.manage", dept)
        return spare_service.get_part(db, ident, dept, lock=True)
    item = db.get(EquipmentPart, ident)
    return _part_for_write(db, user, item.equipment_id if item else 0, ident)[0]


@router.get("/{kind}/{ident}/{change}")
def preview(kind: Kind, ident: int, change: str, db: Session = Depends(get_db), user: User = Depends(get_current_user),
            dept: int | None = Depends(get_dept)):
    row = _target(db, user, dept, kind, ident)
    plan = (service.spare_plan if kind == "spare" else service.part_plan)(db, user, row, change)
    return service.preview(plan)


@router.post("/{kind}/{ident}/{change}")
def undo(kind: Kind, ident: int, change: str, db: Session = Depends(get_db), user: User = Depends(get_current_user),
         dept: int | None = Depends(get_dept)):
    row = _target(db, user, dept, kind, ident)
    service.lock(db, row)
    plan = (service.undo_spare if kind == "spare" else service.undo_part)(db, user, row, change)
    commit(db)
    (translation_service.enqueue_spare if kind == "spare" else translation_service.enqueue_part)(ident)
    return service.preview(plan)

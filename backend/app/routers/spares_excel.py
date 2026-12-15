"""Protected spreadsheet templates, previews and atomic spare imports."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from .. import audit, departments, permissions, spare_excel, spare_service, task_service
from ..db import get_db
from ..departments import get_dept
from ..models import User
from ..schemas import Lang
from ..security import get_current_user

router = APIRouter(prefix="/api/spares", tags=["spares-excel"])
Mode = Literal["catalog", "initial", "count"]


class ImportCommit(BaseModel):
    token: str = Field(min_length=36, max_length=36)


def _permission(db, user, dept):
    permissions.require(permissions.who(db, user).dept_ok("spare.import_export", dept))
    if dept is None:
        raise HTTPException(400, "department required")


def _download(db, user, data, name, kind):
    audit.log(db, user_id=user.id, action="export", entity="spare_import", entity_id=kind)
    db.commit()
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})


@router.get("/template")
def template(mode: Mode = "catalog", lang: Lang = "zh", db: Session = Depends(get_db),
             user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    return _download(db, user, spare_excel.template(db, dept, mode, lang), f"spares-{mode}-template", "template")


@router.get("/export")
def export_inventory(lang: Lang = "zh", q: str = "", equipment_id: int | None = None,
                     include_inactive: bool = False, stock_status: Literal["all", "in_stock", "low"] = "all",
                     incomplete: Literal["all", "any", "model", "manufacturer", "technical_parameters", "equipment"] = "all",
                     db: Session = Depends(get_db),
                     user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    if equipment_id is not None:
        spare_service.check_equipment(db, equipment_id, dept)
    return _download(db, user, spare_excel.inventory_export(db, dept, lang, q, equipment_id, include_inactive, stock_status, incomplete), "spares-inventory", "inventory")


@router.get("/movements/export")
def export_movements(lang: Lang = "zh", spare_id: int | None = None, task_id: int | None = None,
                     start: datetime | None = None, end: datetime | None = None, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    task_ids = None
    if task_id is not None:
        task = task_service.get_task_or_404(db, task_id)
        if departments.dept_of_team(db, task.team_id) != dept or not task_service.visible(permissions.who(db, user), task):
            raise HTTPException(403, "spare task not allowed")
        task_ids = task_service.chain_task_ids(db, task)
    return _download(db, user, spare_excel.movement_export(db, dept, lang, spare_id, task_ids, start, end), "spares-movements", "movements")


@router.get("/count-sheet")
def count_sheet(lang: Lang = "zh", db: Session = Depends(get_db), user: User = Depends(get_current_user),
                dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    return _download(db, user, spare_excel.count_sheet(db, dept, lang), "spares-stock-count", "count")


@router.post("/import/preview")
async def preview(file: UploadFile, choices: str = Form("{}", max_length=500000),
                  equipment_mode: Literal["append", "replace"] = "append",
                  mode: Mode = "catalog", lang: Lang = "zh", db: Session = Depends(get_db),
                  user: User = Depends(get_current_user), dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    if not (file.filename or "").lower().endswith(".xlsx"):
        raise HTTPException(400, "spare excel file invalid")
    content = await file.read(spare_excel.MAX_FILE + 1)
    try:
        decisions = TypeAdapter(dict[str, str]).validate_json(choices)
    except ValidationError:
        raise HTTPException(400, "spare import choices invalid") from None
    return spare_excel.preview(db, user, dept, content, mode, lang, decisions, equipment_mode)


@router.post("/import/commit")
def commit(body: ImportCommit, db: Session = Depends(get_db), user: User = Depends(get_current_user),
           dept: int | None = Depends(get_dept)):
    _permission(db, user, dept)
    try:
        return spare_excel.commit(db, user, dept, body.token)
    except (IntegrityError, OperationalError):
        db.rollback()
        raise HTTPException(409, "spare import changed; preview again") from None

"""任务和设备时间线共用的故障快照接口。"""

import json
from typing import Annotated, Literal
from zipfile import ZipFile

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StrictInt
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session, selectinload

from .. import audit, equipment_parts, permissions, task_service
from .. import fault_snapshots as fs
from ..db import begin_sqlite_write, get_db
from ..models import Equipment, FaultSnapshot, Task, User, utcnow
from ..security import get_current_user

router = APIRouter(prefix="/api/fault-snapshots", tags=["fault_snapshots"])
DB = Annotated[Session, Depends(get_db)]


def viewer(db: DB, user: Annotated[User, Depends(get_current_user)]):
    w = permissions.who(db, user)
    permissions.require(w.has("wincc.snapshot"))
    return w


View = Annotated[permissions.Who, Depends(viewer)]


def _visible(db, w, task, now):
    try:
        task_service.require_detail(db, task, w, now)
        return True
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return False


def _editable(w, task):
    return w.has("wincc.snapshot_edit") and task_service.task_perms(w, task)["edit"]


def _item(db, w, row, root, last, now):
    e = db.get(Equipment, row.equipment_id)
    at = fs.ms(row.fault_at)
    return dict(
        id=row.id,
        rev=row.rev,
        task_id=root.id,
        last_task_id=last.id,
        equipment={
            "id": e.id,
            "code": e.code,
            "name": equipment_parts.names(e),
            "source_lang": e.source_lang,
        },
        fault_at=at,
        file_at=row.coverage.get("at") if row.path else None,
        fault_source=row.fault_source,
        started_at=fs.started(root),
        status=row.status,
        busy=fs.busy(row.id)
        or (
            not row.path
            and not row.attempts
            and row.status != "failed"
            and not row.ignored
            and row.next_at is not None
            and fs.ms(row.next_at) <= now
        ),
        ignored=row.ignored,
        next_at=fs.ms(row.next_at),
        updated_at=fs.ms(row.updated_at),
        can_edit=_editable(w, last),
        offset_known=all(row.clock_offsets.get(p["source"]) is not None for p in row.points),
        points=list(fs.ratios(row, now)),
        **{key: fs.bounds(at, key, now) for key in fs.WINDOWS},
    )


@router.get("")
def snapshots(
    db: DB,
    w: View,
    task_id: int | None = None,
    equipment_id: int | None = None,
    roots: str | None = None,
    limit: int = Query(50, ge=1, le=200),
):
    if (task_id is None) == (equipment_id is None):
        raise HTTPException(422)
    if roots is not None and equipment_id is None:
        raise HTTPException(422)
    q = select(FaultSnapshot).order_by(FaultSnapshot.fault_at.desc(), FaultSnapshot.id.desc())
    if task_id is not None:
        root = fs.endpoints(db, [task_id], backwards=True).get(task_id)
        q = q.where(FaultSnapshot.root_task_id == root)
    else:
        q = q.where(FaultSnapshot.equipment_id == equipment_id)
        if roots is not None:
            ids = roots.split(",")
            if len(ids) > 500 or any(not (v.isascii() and v.isdigit()) for v in ids):
                raise HTTPException(422)
            numbers = (v.lstrip("0") or "0" for v in ids)
            root_ids = [int(v) for v in numbers if len(v) <= 19 and int(v) < 2**63]
            q = q.where(FaultSnapshot.root_task_id.in_(root_ids))
    now = utcnow()
    items = []
    # 先判断权限再计入条数，避免最近几条无权查看时漏掉后面的记录。
    while rows := list(db.scalars(q.limit(50))):
        last = fs.endpoints(db, {r.root_task_id for r in rows})
        tasks = {
            t.id: t
            for t in db.scalars(
                select(Task)
                .where(Task.id.in_(last.keys() | set(last.values())))
                .options(selectinload(Task.workers), selectinload(Task.project))
            )
        }
        for row in rows:
            task = tasks[last[row.root_task_id]]
            if _visible(db, w, task, now):
                item = _item(db, w, row, tasks[row.root_task_id], task, fs.ms(now))
                if roots is not None and row.status == "empty" and row.next_at is None and not item["busy"]:
                    continue
                items.append(item)
                if roots is None and equipment_id is not None and len(items) == limit:
                    return {"items": items}
        if len(rows) < 50:
            break
        q = q.where(tuple_(FaultSnapshot.fault_at, FaultSnapshot.id) < (row.fault_at, row.id))
    return {"items": items}


def _get(db, w, ident, edit=False):
    if edit:
        permissions.require(w.has("wincc.snapshot_edit"))
        begin_sqlite_write(db)
    row = db.get(FaultSnapshot, ident, with_for_update=edit)
    if row is None:
        raise HTTPException(404, "snapshot not found")
    root = db.get(Task, row.root_task_id)
    last_id = fs.endpoints(db, [root.id])[root.id]
    task = db.get(Task, last_id, with_for_update=edit, populate_existing=edit)
    permissions.require(_visible(db, w, task, utcnow()) and (not edit or _editable(w, task)))
    return row, root, task


@router.get("/{ident}/data")
def data(
    ident: int,
    db: DB,
    w: View,
    precision: Literal["sec", "minute"],
    start: int,
    end: int,
    limit: int = Query(1500, alias="max", ge=1, le=10000),
):
    row, _, _ = _get(db, w, ident)
    a, b = fs.bounds(fs.ms(row.fault_at), precision, fs.ms(utcnow()))
    start, end = max(start, a), min(end, b)
    if start >= end:
        raise HTTPException(422)
    base = 1000 if precision == "sec" else 60000
    step = ((end - start - 1) // (limit * base) + 1) * base
    try:
        path = fs.file_path(row.path or "")
        if not path.is_file():
            raise FileNotFoundError
    except OSError:
        raise HTTPException(404, "snapshot data file is missing") from None
    points = fs.gaps(row, precision, start, end, step)
    db.commit()

    def chunks():
        # 每个点生成一段 JSON，200 点也只需在内存中保留一条曲线。
        meta = {"precision": precision, "step": step, "start": start, "end": end}
        with ZipFile(path) as archive:
            yield json.dumps(meta)[:-1] + ',"series":['
            for i, (pid, gap) in enumerate(points):
                values = fs.series(archive, pid, precision, start, end, step)
                values["gap"] = gap
                yield ("," if i else "") + json.dumps(values, separators=(",", ":"), allow_nan=False)
            yield "]}"

    return StreamingResponse(chunks(), media_type="application/json")


class Revision(BaseModel):
    rev: StrictInt


class Correction(Revision):
    fault_at: StrictInt


def _request(db, w, ident, rev, at=None):
    row, root, task = _get(db, w, ident, edit=True)
    if rev != row.rev:
        raise HTTPException(409, "snapshot was changed by someone else")
    now = utcnow()
    target = {"user_id": w.user.id, "entity": "fault_snapshot", "entity_id": ident}
    old_at = fs.ms(row.fault_at)
    old_source = row.fault_source
    if at is not None:
        start = fs.started(root)
        if not start - 30 * fs.DAY <= at <= min(fs.ms(now), start + fs.DAY):
            raise HTTPException(400, "fault time out of range")
        if at != old_at:
            audit.log(
                db,
                **target,
                action="update",
                field="fault_at",
                old=fs.instant(old_at).isoformat(),
                new=fs.instant(at).isoformat(),
            )
            row.coverage = row.coverage | {"counts": {}}
        row.fault_at, row.fault_source, row.fault_set_by = (
            fs.instant(at),
            "manual",
            w.user.id,
        )
        if old_source != row.fault_source:
            audit.log(
                db, **target, action="update", field="fault_source", old=old_source, new=row.fault_source
            )
    if at is None or (at == old_at and old_source == "manual"):
        audit.log(db, **target, action="recapture")
    fs.include_linked(db, row)
    row.rev += 1
    row.updated_at = row.next_at = now
    row.attempts = 0
    result = _item(db, w, row, root, task, fs.ms(now))
    db.commit()
    fs.enqueue(ident, row.rev)
    return result | {"busy": True}


@router.put("/{ident}")
def correct(ident: int, body: Correction, db: DB, w: View):
    return _request(db, w, ident, body.rev, body.fault_at)


@router.post("/{ident}/recapture")
def recapture(ident: int, body: Revision, db: DB, w: View):
    return _request(db, w, ident, body.rev)

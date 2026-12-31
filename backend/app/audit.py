"""留痕：写日志的工具函数 + 数据库层禁止修改/删除 audit_log。"""

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import event, select, text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from .models import AuditLog, Equipment, EquipmentPart


def _norm(v: Any) -> Any:
    # SQLite 读回的时间是 naive（库里统一存 UTC），比较前补上时区
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v


def _s(v: Any) -> str | None:
    if v is None:
        return None
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, default=str)


def log(
    db: Session,
    *,
    user_id: int | None,
    action: str,
    entity: str,
    entity_id: Any,
    field: str | None = None,
    old: Any = None,
    new: Any = None,
    extra: dict | None = None,
) -> None:
    # entity_id / field 是 String(50)：PostgreSQL 超长会报错（例如手机上很长的导入文件名），截断，完整的放进 extra
    eid = str(entity_id)
    if len(eid) > 50:
        extra = (extra or {}) | {"entity_id": eid}
        eid = eid[:49] + "…"
    if field is not None and len(field) > 50:
        extra = (extra or {}) | {"field": field}
        field = field[:49] + "…"
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity=entity,
            entity_id=eid,
            field=field,
            old_value=_s(old),
            new_value=_s(new),
            extra=extra,
        )
    )


def log_changes(
    db: Session,
    obj: Any,
    changes: dict[str, Any],
    *,
    user_id: int | None,
    entity: str,
    entity_id: Any,
    action: str = "update",
    extra: dict | None = None,
) -> bool:
    """把 changes 里与 obj 当前值不同的字段写入 obj，并逐字段留痕。返回是否有改动。"""
    changed = False
    for field, new in changes.items():
        old = _norm(getattr(obj, field))
        if old == _norm(new):
            continue
        setattr(obj, field, new)
        log(db, user_id=user_id, action=action, entity=entity, entity_id=entity_id,
            field=field, old=old, new=new, extra=extra)
        changed = True
    return changed


def _device_ids(row: AuditLog) -> tuple[set[int], set[int]]:
    """改前、改后都算；旧记录里格式不对的值跳过。"""
    equipment, parts = set(), set()

    def add(ids, value):
        if isinstance(value, str) and len(value) <= 10 and value.isdecimal():
            value = int(value)
        if type(value) is int and 0 < value <= 2**31 - 1:
            ids.add(value)

    for raw in (row.old_value, row.new_value):
        if row.field == "equipment_id":
            add(equipment, raw)
        elif row.field in ("devices", "equipment_ids") and raw:
            try:
                items = json.loads(raw)
            except (ValueError, TypeError, RecursionError):
                continue
            if not isinstance(items, list):
                continue
            for item in items:
                if row.field == "equipment_ids":
                    add(equipment, item)
                elif isinstance(item, dict):
                    add(equipment, item.get("equipment_id"))
                    add(parts, item.get("part_id"))
    return equipment, parts


class DeviceNames:
    """按当前台账批量查设备编号、部件名，操作记录用整页，任务历史按条取。"""

    def __init__(self, db: Session, rows: list[AuditLog], lang: str):
        self.ids = {r.id: _device_ids(r) for r in rows}
        equipment = {i for ids, _ in self.ids.values() for i in ids}
        parts = {i for _, ids in self.ids.values() for i in ids}
        self.codes = dict(db.execute(select(Equipment.id, Equipment.code)
                                     .where(Equipment.id.in_(equipment))).all()) if equipment else {}
        found = db.scalars(select(EquipmentPart).where(EquipmentPart.id.in_(parts))) if parts else []
        self.parts = {p.id: getattr(p, f"name_{lang}") or p.name_zh or p.name_sr or p.name_en or f"#{p.id}"
                      for p in found}

    def for_row(self, row: AuditLog):
        equipment, parts = self.ids[row.id]
        return {
            "equipment_codes": {i: self.codes[i] for i in equipment if i in self.codes},
            "part_names": {i: self.parts[i] for i in parts if i in self.parts},
        }


_SQLITE_TRIGGERS = [
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END""",
    """CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
       BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END""",
]

_PG_TRIGGERS = [
    """CREATE OR REPLACE FUNCTION audit_log_append_only() RETURNS trigger AS $$
       BEGIN RAISE EXCEPTION 'audit_log is append-only'; END; $$ LANGUAGE plpgsql""",
    "DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log",
    """CREATE TRIGGER audit_log_no_change BEFORE UPDATE OR DELETE ON audit_log
       FOR EACH ROW EXECUTE FUNCTION audit_log_append_only()""",
]


def install_append_only_guard(conn: Connection) -> None:
    stmts = _PG_TRIGGERS if conn.dialect.name == "postgresql" else _SQLITE_TRIGGERS
    for s in stmts:
        conn.execute(text(s))


@event.listens_for(AuditLog.__table__, "after_create")
def _after_create(target, conn, **kw):
    install_append_only_guard(conn)

"""Spare technical fields and durable source / self-check issues."""

from alembic import op
import sqlalchemy as sa
from datetime import datetime, timezone
import hashlib
import json
import re

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("spare_parts", sa.Column("technical_parameters", sa.Text(), nullable=False, server_default=""))
    op.add_column("spare_parts", sa.Column("manufacturer", sa.String(200), nullable=False, server_default=""))
    op.create_table(
        "spare_issues",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("source_key", sa.String(180), nullable=False),
        sa.Column("origin", sa.String(20), nullable=False, server_default="manual"),
        sa.Column("visibility", sa.String(12), nullable=False, server_default="department"),
        sa.Column("category", sa.String(20), nullable=False, server_default="other"),
        sa.Column("problem", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(12), nullable=False, server_default="open"),
        sa.Column("source_file", sa.String(255)),
        sa.Column("source_sheet", sa.String(128)),
        sa.Column("source_row", sa.Integer()),
        sa.Column("raw", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("spare_id", sa.Integer(), sa.ForeignKey("spare_parts.id")),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id")),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("department_id", "source_key", name=op.f("uq_spare_issues_department_id")),
        sa.CheckConstraint("status IN ('open', 'resolved')", name=op.f("ck_spare_issues_valid_issue_status")),
    )
    for field in ("department_id", "origin", "status", "spare_id", "equipment_id"):
        op.create_index(f"ix_spare_issues_{field}", "spare_issues", [field])
    _backfill_plc(op.get_bind())


MARKER = "[PLC_CATALOG_META_V1]"


def _metadata(note, kind):
    if not isinstance(note, str) or MARKER not in note:
        return None
    try:
        value = json.loads(note.rsplit(MARKER, 1)[1].strip())
    except (TypeError, ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or value.get("kind") != kind:
        return None
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(value.get("source_hash", ""))):
        return None
    value["source_hash"] = str(value["source_hash"]).lower()
    return value


def _backfill_plc(connection):
    """Read only the explicit import protocol; never interpret ordinary notes."""
    parts = sa.table("spare_parts", sa.column("id", sa.Integer), sa.column("department_id", sa.Integer),
        sa.column("technical_parameters", sa.Text), sa.column("manufacturer", sa.String),
        sa.column("note_zh", sa.Text), sa.column("updated_by", sa.Integer), sa.column("created_by", sa.Integer))
    batches = sa.table("spare_import_batches", sa.column("department_id", sa.Integer), sa.column("user_id", sa.Integer),
        sa.column("payload", sa.JSON), sa.column("status", sa.String))
    issues = sa.table("spare_issues", sa.column("id", sa.Integer), sa.column("department_id", sa.Integer),
        sa.column("source_key", sa.String), sa.column("origin", sa.String), sa.column("visibility", sa.String),
        sa.column("category", sa.String), sa.column("problem", sa.Text), sa.column("note", sa.Text),
        sa.column("status", sa.String), sa.column("source_file", sa.String), sa.column("source_sheet", sa.String),
        sa.column("source_row", sa.Integer), sa.column("raw", sa.JSON), sa.column("spare_id", sa.Integer),
        sa.column("equipment_id", sa.Integer), sa.column("created_by", sa.Integer), sa.column("updated_by", sa.Integer),
        sa.column("created_at", sa.DateTime(timezone=True)), sa.column("updated_at", sa.DateTime(timezone=True)))
    log = sa.table("audit_log", sa.column("at", sa.DateTime(timezone=True)), sa.column("user_id", sa.Integer),
        sa.column("action", sa.String), sa.column("entity", sa.String), sa.column("entity_id", sa.String),
        sa.column("field", sa.String), sa.column("old_value", sa.Text), sa.column("new_value", sa.Text))
    user_ids = set(connection.scalars(sa.select(sa.table("users", sa.column("id", sa.Integer)).c.id)))
    dept_ids = set(connection.scalars(sa.select(sa.table("departments", sa.column("id", sa.Integer)).c.id)))
    now = datetime.now(timezone.utc)
    grouped = {}
    filled = 0

    def entry(meta, record, dept, actor, part_id=None, key_suffix=None):
        category = record.get("category", "other")
        if category not in {"model", "equipment", "data", "import", "stock", "system", "other"}:
            category = "other"
        sheet = str(record.get("source_sheet") or "")
        row_value = record.get("source_row")
        try:
            source_row = int(row_value) if row_value is not None else None
            if source_row is not None and source_row < 1:
                source_row = None
        except (TypeError, ValueError):
            source_row = None
        problem = str(record.get("problem") or "").strip()
        if not problem:
            return
        key_data = "\0".join([meta["source_hash"], sheet, str(row_value or ""), category])
        if key_suffix is not None:
            key_data += "\0" + key_suffix
        key = "import:" + hashlib.sha256(key_data.encode("utf-8")).hexdigest()
        ident = (dept, key)
        if ident not in grouped:
            source_file = str(meta.get("source_file") or "").replace("\\", "/").rsplit("/", 1)[-1]
            grouped[ident] = {"department_id": dept, "source_key": key, "origin": "import", "visibility": "department",
                "category": category, "problem": problem, "note": "", "status": "open",
                "source_file": source_file if 0 < len(source_file) <= 255 else None,
                "source_sheet": sheet if 0 < len(sheet) <= 128 else None, "source_row": source_row,
                "raw": {"source_hash": meta["source_hash"], "source_issues": []}, "spare_id": part_id,
                "equipment_id": None, "created_by": actor, "updated_by": actor, "created_at": now, "updated_at": now}
        item = grouped[ident]
        if problem not in item["problem"].split("\n"):
            item["problem"] += "\n" + problem
        item["raw"]["source_issues"].append({"problem": problem, "source_row": row_value, "raw": record.get("raw") or {},
                                               "spare_id": part_id})

    def gather(meta, dept, actor, part_id=None):
        records = meta.get("issues")
        for record in records if isinstance(records, list) else []:
            if isinstance(record, dict):
                entry(meta, record, dept, actor, part_id)

    for part in connection.execute(sa.select(parts)).mappings():
        meta = _metadata(part["note_zh"], "plc_catalog_v1")
        if meta is None or part["department_id"] not in dept_ids:
            continue
        actor = next((ident for ident in (part["updated_by"], part["created_by"]) if ident in user_ids), None)
        if actor is None:
            continue
        changes = {}
        for field in ("technical_parameters", "manufacturer"):
            value = meta.get(field)
            if value is None or str(part[field] or "").strip():
                continue
            if isinstance(value, (dict, list, bool)):
                entry(meta, {"category": "data", "problem": "来源字段不是文本，未写入：" + field,
                    "raw": {field: value}}, part["department_id"], actor, part["id"], f"{part['id']}:{field}:type")
                continue
            value = str(value)
            if field == "manufacturer" and len(value) > 200:
                entry(meta, {"category": "data", "problem": "来源生产厂家超过200字符，保留原文待核对，未截断写入",
                    "raw": {"manufacturer": value}}, part["department_id"], actor, part["id"], f"{part['id']}:manufacturer:length")
                continue
            if value.strip():
                changes[field] = value
        if changes:
            connection.execute(parts.update().where(parts.c.id == part["id"]).values(**changes))
            filled += len(changes)
            for field, value in changes.items():
                connection.execute(log.insert().values(at=now, user_id=actor, action="update", entity="spare_part",
                    entity_id=str(part["id"]), field=field, old_value=part[field], new_value=value))
        gather(meta, part["department_id"], actor, part["id"])
    for batch in connection.execute(sa.select(batches).where(batches.c.status == "draft")).mappings():
        if batch["department_id"] not in dept_ids or batch["user_id"] not in user_ids:
            continue
        payload = batch["payload"]
        if isinstance(payload, str):
            try: payload = json.loads(payload)
            except ValueError: continue
        for row in payload.get("rows", []) if isinstance(payload, dict) else []:
            if not isinstance(row, dict):
                continue
            data = row.get("data") or {}
            note = data.get("note") if isinstance(data, dict) else None
            meta = _metadata(note.get("zh") if isinstance(note, dict) else None, "plc_catalog_issue_v1")
            if meta:
                gather(meta, batch["department_id"], batch["user_id"])
    created = 0
    for (dept, key), values in grouped.items():
        if connection.scalar(sa.select(issues.c.id).where(issues.c.department_id == dept, issues.c.source_key == key)) is not None:
            continue
        connection.execute(issues.insert().values(**values))
        created += 1
        connection.execute(log.insert().values(at=now, user_id=values["created_by"], action="create", entity="spare_issue",
            entity_id=str(connection.scalar(sa.select(issues.c.id).where(issues.c.department_id == dept, issues.c.source_key == key))),
            field=None, old_value=None, new_value=json.dumps({"source_key": key, "problem": values["problem"]}, ensure_ascii=False)))
    if filled or created:
        connection.execute(log.insert().values(at=now, user_id=None, action="update", entity="system", entity_id="0033",
            field="plc_catalog_migration", old_value=None,
            new_value=json.dumps({"fields_filled": filled, "issues_created": created, "stock_unchanged": True})))


def downgrade():
    op.drop_table("spare_issues")
    op.drop_column("spare_parts", "manufacturer")
    op.drop_column("spare_parts", "technical_parameters")

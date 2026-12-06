"""Synthetic PLC metadata survives the 0032 -> current upgrade without stock changes."""
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
from uuid import uuid4

from alembic import command
import sqlalchemy as sa
from sqlalchemy import inspect, text

from app import migrate
from .test_migrations import engine, _seed


MARKER = "[PLC_CATALOG_META_V1]"


def test_marked_catalog_and_uncommitted_issue_batch_backfill_without_touching_stock(engine):
    cfg = migrate.alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "0032")
        _seed(connection)
    meta = sa.MetaData()
    parts = sa.Table("spare_parts", meta, autoload_with=engine)
    balances = sa.Table("spare_balances", meta, autoload_with=engine)
    movements = sa.Table("spare_movements", meta, autoload_with=engine)
    batches = sa.Table("spare_import_batches", meta, autoload_with=engine)
    source_hash = "a" * 64
    info = {"kind": "plc_catalog_v1", "source_hash": source_hash, "source_file": "C:\\private\\synthetic.xlsx",
            "technical_parameters": "24 V DC\n8 digital outputs", "manufacturer": "SYNTHETIC MAKER",
            "issues": [
                {"category": "model", "problem": "Synthetic model needs checking", "source_sheet": "PLC", "source_row": 4,
                 "raw": {"model": "SOURCE-MODEL"}},
                {"category": "model", "problem": "Synthetic second question", "source_sheet": "PLC", "source_row": 4,
                 "raw": {"parameter": "SOURCE-PARAMETER"}},
            ]}
    note = "Source provenance kept verbatim\n" + MARKER + json.dumps(info, ensure_ascii=False)
    long_info = {**info, "manufacturer": "X" * 201, "technical_parameters": "12 V DC", "issues": []}
    batch_info = {"kind": "plc_catalog_issue_v1", "source_hash": source_hash, "source_file": "synthetic.xlsx",
                  "issues": [{"category": "equipment", "problem": "SYNTHETIC unknown equipment", "source_sheet": "PLC",
                              "source_row": 8, "raw": {"equipment": "SYNTHETIC-UNKNOWN"}}]}
    now = datetime.now(timezone.utc)
    with engine.begin() as connection:
        for ident, content in ((11, note), (12, MARKER + json.dumps(long_info)), (13, MARKER + "{broken JSON")):
            connection.execute(parts.insert().values(id=ident, department_id=1, code=f"SYNTHETIC-{ident}",
                name_zh="Synthetic test part", model="SYNTHETIC-MODEL", unit="piece", source_lang="zh",
                minimum_qty=0, is_active=True, note_zh=content, created_by=1, updated_by=1, created_at=now, updated_at=now))
        connection.execute(balances.insert().values(id=31, spare_id=11, location="SYNTHETIC BIN", quantity=4,
                                                    reserved_qty=0, version=1, initialized=True))
        connection.execute(movements.insert().values(id=41, client_id=str(uuid4()), group_id=str(uuid4()),
            department_id=1, spare_id=11, balance_id=31, kind="in", quantity=4, before_qty=0, after_qty=4,
            user_id=1, at=now, note="Synthetic original stock"))
        for status, payload in (("draft", {"rows": [{"data": {"note": {"zh": MARKER + json.dumps(batch_info)}}}]}),
                                ("draft", {"rows": [{"data": {"note": {"zh": "ordinary preview note"}}, "errors": ["ordinary error"]}]}),
                                ("committed", {"rows": [{"data": {"note": {"zh": MARKER + json.dumps({**batch_info,
                                    "issues": [{"category": "other", "problem": "COMMITTED MUST NOT APPEAR", "source_row": 9}]})}}}]})):
            connection.execute(batches.insert().values(id=str(uuid4()), department_id=1, user_id=1, mode="catalog", lang="zh",
                                                       payload=payload, status=status, created_at=now))
        before = connection.execute(sa.select(balances.c.quantity, balances.c.reserved_qty, balances.c.version)).one()
    migrate.upgrade(engine)
    with engine.begin() as connection:
        assert migrate.current_revision(connection) == migrate.head_revision()
        assert migrate.schema_diff(connection) == []
        rows = connection.execute(text("SELECT id, technical_parameters, manufacturer, note_zh FROM spare_parts ORDER BY id")).all()
        assert len(rows) == 3  # An issue-only preview never becomes a fake spare.
        assert rows[0].technical_parameters == info["technical_parameters"]
        assert rows[0].manufacturer == "SYNTHETIC MAKER" and rows[0].note_zh == note
        assert rows[1].manufacturer == "" and rows[1].technical_parameters == "12 V DC"
        assert rows[2].manufacturer == "" and rows[2].technical_parameters == ""
        assert connection.execute(sa.select(balances.c.quantity, balances.c.reserved_qty, balances.c.version)).one() == before
        assert connection.scalar(sa.select(sa.func.count()).select_from(movements)) == 1
        issue_table = sa.Table("spare_issues", sa.MetaData(), autoload_with=connection)
        found = list(connection.execute(sa.select(issue_table)).mappings())
        assert len(found) == 3
        assert all(row["source_file"] == "synthetic.xlsx" for row in found)
        modeled = next(row for row in found if row["source_row"] == 4)
        assert modeled["spare_id"] == 11 and "second question" in modeled["problem"]
        equipment = next(row for row in found if row["source_row"] == 8)
        assert equipment["spare_id"] is None and equipment["category"] == "equipment"
        excessive = next(row for row in found if row["spare_id"] == 12)
        assert "X" * 201 in json.dumps(excessive["raw"])
        assert all("COMMITTED MUST NOT APPEAR" not in row["problem"] for row in found)
        assert connection.scalar(text("SELECT count(*) FROM audit_log WHERE entity='system' AND entity_id='0033'")) == 1
        # Rerunning the protocol helper does not overwrite later human corrections or remarks.
        connection.execute(text("UPDATE spare_parts SET manufacturer='HUMAN MAKER', technical_parameters='HUMAN PARAMETERS' WHERE id=11"))
        connection.execute(issue_table.update().where(issue_table.c.id == modeled["id"]).values(note="HUMAN NOTE", status="resolved"))
        module_spec = importlib.util.spec_from_file_location("synthetic_migration_0033", migrate.BACKEND / "migrations/versions/0033_spare_issues.py")
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        module._backfill_plc(connection)
        assert connection.scalar(text("SELECT manufacturer FROM spare_parts WHERE id=11")) == "HUMAN MAKER"
        assert connection.scalar(text("SELECT technical_parameters FROM spare_parts WHERE id=11")) == "HUMAN PARAMETERS"
        assert connection.scalar(sa.select(sa.func.count()).select_from(issue_table)) == 3
        preserved = connection.execute(sa.select(issue_table.c.note, issue_table.c.status).where(issue_table.c.id == modeled["id"])).one()
        assert preserved == ("HUMAN NOTE", "resolved")

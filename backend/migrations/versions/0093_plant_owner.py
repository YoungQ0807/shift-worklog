"""记录数据所属厂部和系统编号，不改变可见范围。"""

import logging
import uuid
from contextlib import contextmanager

import sqlalchemy as sa
from alembic import op

revision = "0093"
down_revision = "0092"
branch_labels = depends_on = None

log = logging.getLogger("migrate")
REQUIRED = ("departments", "equipment")
SHARED = ("topology_ledger", "topology_versions", "camera_topology", "camera_topology_versions",
          "wincc_sources", "wincc_screens", "wincc_reports", "wincc_bots", "wincc_out_clients", "wincc_out_pushes")
TABLES = REQUIRED + ("tasks", "projects", "spare_movements", "ai_reports") + SHARED


@contextmanager
def _batch(table):
    # SQLite 重建表时保留 0091 的自增设置和已删记录用过的编号。
    conn = op.get_bind()
    auto = conn.dialect.name == "sqlite" and table in ("wincc_out_clients", "wincc_out_pushes")
    if auto:
        seq = conn.scalar(sa.text("SELECT seq FROM sqlite_sequence WHERE name=:t"), {"t": table})
    with op.batch_alter_table(table, table_kwargs={"sqlite_autoincrement": auto}) as b:
        yield b
    if auto and seq:
        conn.execute(sa.text("UPDATE sqlite_sequence SET seq=:seq WHERE name=:t"), {"seq": seq, "t": table})


def upgrade():
    conn = op.get_bind()
    default = conn.scalar(sa.text("SELECT id FROM plants WHERE code='concentrator'"))
    if default is None:
        raise RuntimeError("0093：找不到选矿厂（plants.code = concentrator），无法补数据归属")

    # SQLite 默认从第一条 DML 才开始事务，让第一条 ALTER 也能回滚。
    if conn.dialect.name == "sqlite" and not conn.connection.driver_connection.in_transaction:
        conn.exec_driver_sql("BEGIN")

    dept = "(SELECT d.plant_id FROM departments d WHERE d.id=department_id)"
    team = "(SELECT d.plant_id FROM teams t JOIN departments d ON d.id=t.department_id WHERE t.id=team_id)"
    owners = {
        "departments": """CASE WHEN workshop_id IS NULL THEN :default ELSE
            (SELECT p.id FROM workshops w JOIN plants p ON p.code=w.plant WHERE w.id=workshop_id) END""",
        "equipment": f"CASE WHEN department_id IS NULL THEN :default ELSE {dept} END",
        "tasks": team,
        "projects": team,
        "spare_movements": dept,
        "ai_reports": f"COALESCE({dept}, {team})",
    }
    for table in TABLES:
        op.add_column(table, sa.Column("plant_id", sa.Integer()))
        owner = owners.get(table, ":default")
        conn.execute(sa.text(f"UPDATE {table} SET plant_id={owner}"), {"default": default})
        if table not in SHARED:
            missing = conn.scalar(sa.text(f"SELECT count(*) FROM {table} WHERE plant_id IS NULL"))
            if missing:
                log.warning("0093：%s 无法确定归属 %d 条", table, missing)
                if table in REQUIRED:
                    raise RuntimeError(f"0093：{table} 有 {missing} 条缺少必填归属")
        with _batch(table) as b:
            if table in REQUIRED:
                b.alter_column("plant_id", existing_type=sa.Integer(), nullable=False, server_default=str(default))
            b.create_foreign_key(f"fk_{table}_plant_id_plants", "plants", ["plant_id"], ["id"])

    other = conn.scalar(sa.text("SELECT count(*) FROM departments WHERE plant_id <> :default"), {"default": default})
    if other:
        log.warning("0093：departments 归其他厂部 %d 条", other)
    settings = sa.table("app_settings", sa.column("key"), sa.column("value", sa.JSON()))
    if conn.scalar(sa.select(settings.c.key).where(settings.c.key == "instance_id")) is None:
        conn.execute(settings.insert().values(key="instance_id", value=str(uuid.uuid4())))


def downgrade():
    # 保留 instance_id，回退再升级仍是同一套系统。
    for table in reversed(TABLES):
        with _batch(table) as b:
            b.drop_constraint(f"fk_{table}_plant_id_plants", type_="foreignkey")
            b.drop_column("plant_id")

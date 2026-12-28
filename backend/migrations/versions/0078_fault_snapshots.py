"""故障快照和单独授权的查看、修改权限。"""

import sqlalchemy as sa
from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = depends_on = None


def _roles(add):
    db = op.get_bind()
    roles = sa.table("roles", sa.column("id"), sa.column("permissions", sa.JSON))
    for ident, raw in db.execute(sa.select(roles)).all():
        perms = dict(raw or {})
        for key in ("wincc.snapshot", "wincc.snapshot_edit"):
            if add:
                perms[key] = "none"
            else:
                perms.pop(key, None)
        db.execute(roles.update().where(roles.c.id == ident).values(permissions=perms))


def upgrade():
    op.create_index("ix_tasks_source_task_id", "tasks", ["source_task_id"])
    op.create_index("ix_tasks_recorded_at", "tasks", ["recorded_at"])
    op.create_table(
        "fault_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("root_task_id", sa.Integer(), sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id"), nullable=False),
        sa.Column("rev", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("fault_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fault_source", sa.String(10), nullable=False),
        sa.Column("fault_set_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("status", sa.String(10), nullable=False, server_default="empty"),
        sa.Column("ignored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("next_at", sa.DateTime(timezone=True)),
        sa.Column("points", sa.JSON(), nullable=False),
        sa.Column("coverage", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("clock_offsets", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("path", sa.Text()),
        sa.Column("size", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("root_task_id", "equipment_id"),
    )
    op.create_index("ix_fault_snapshots_device_time", "fault_snapshots", ["equipment_id", "fault_at"])
    op.create_index("ix_fault_snapshots_next_at", "fault_snapshots", ["next_at"])
    _roles(True)


def downgrade():
    op.drop_table("fault_snapshots")
    op.drop_index("ix_tasks_recorded_at", table_name="tasks")
    op.drop_index("ix_tasks_source_task_id", table_name="tasks")
    _roles(False)

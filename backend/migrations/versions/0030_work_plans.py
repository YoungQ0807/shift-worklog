"""Shared work durations and workshop maintenance windows."""

import sqlalchemy as sa
from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "maintenance_windows",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_maintenance_windows_department_id", "maintenance_windows", ["department_id"])
    op.create_table(
        "work_plans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id"), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("days", sa.Integer(), nullable=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("maintenance_window_id", sa.Integer(), sa.ForeignKey("maintenance_windows.id"), nullable=True),
    )
    op.create_index("ix_work_plans_department_id", "work_plans", ["department_id"])
    op.create_index("ix_work_plans_maintenance_window_id", "work_plans", ["maintenance_window_id"])
    for table in ("projects", "tasks"):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("work_plan_id", sa.Integer(), nullable=True))
            batch.create_foreign_key(f"fk_{table}_work_plan_id_work_plans", "work_plans", ["work_plan_id"], ["id"])
            batch.create_index(f"ix_{table}_work_plan_id", ["work_plan_id"])


def downgrade():
    for table in ("tasks", "projects"):
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_work_plan_id")
            batch.drop_constraint(f"fk_{table}_work_plan_id_work_plans", type_="foreignkey")
            batch.drop_column("work_plan_id")
    op.drop_table("work_plans")
    op.drop_table("maintenance_windows")

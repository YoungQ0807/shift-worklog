"""Per-person work periods inside a task segment."""

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "task_work_periods",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("worker_id", sa.Integer(), sa.ForeignKey("workers.id"), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_task_work_periods_task_id", "task_work_periods", ["task_id"])
    op.create_index("ix_task_work_periods_worker_id", "task_work_periods", ["worker_id"])


def downgrade() -> None:
    op.drop_index("ix_task_work_periods_worker_id", table_name="task_work_periods")
    op.drop_index("ix_task_work_periods_task_id", table_name="task_work_periods")
    op.drop_table("task_work_periods")

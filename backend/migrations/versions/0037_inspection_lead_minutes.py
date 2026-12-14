"""定期巡查项加「提前显示 N 分钟」：提前派发，任务仍归触发时间那个班。

Revision ID: 0037
Revises: 0036
"""
import sqlalchemy as sa
from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 已有的巡查项 = 0（不提前），下次派发时间不变
    op.add_column("inspection_templates",
                  sa.Column("lead_minutes", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("inspection_templates", "lead_minutes")

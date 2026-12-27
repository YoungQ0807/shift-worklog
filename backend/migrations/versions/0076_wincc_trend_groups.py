"""按账号保存 WinCC 曲线组"""

import sqlalchemy as sa
from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "wincc_trend_groups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(60), nullable=False, server_default=""),
        sa.Column("point_ids", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("span", sa.Integer(), nullable=False, server_default="3600"),
        sa.UniqueConstraint("user_id", "name"),
    )
    op.create_index("ix_wincc_trend_groups_user_id", "wincc_trend_groups", ["user_id"])


def downgrade():
    op.drop_table("wincc_trend_groups")

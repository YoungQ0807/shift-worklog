"""WinCC 画面现场核对"""

import sqlalchemy as sa
from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "wincc_screen_checks",
        sa.Column("screen_id", sa.Integer(), sa.ForeignKey("wincc_screens.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("item_id", sa.String(80), primary_key=True),
        sa.Column("sig", sa.String(64), nullable=False),
        sa.Column("result", sa.String(3), nullable=False),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("result IN ('ok', 'bad')", name="result"),
    )
    op.create_index("ix_wincc_screen_checks_user_id", "wincc_screen_checks", ["user_id"])


def downgrade():
    op.drop_table("wincc_screen_checks")

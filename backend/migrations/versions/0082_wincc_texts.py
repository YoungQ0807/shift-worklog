"""WinCC 画面文字翻译。"""

import sqlalchemy as sa
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "wincc_texts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(64), unique=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("zh", sa.String(200), nullable=False, server_default=""),
        sa.Column("sr", sa.String(200), nullable=False, server_default=""),
        sa.Column("en", sa.String(200), nullable=False, server_default=""),
        sa.Column("status", sa.String(8), nullable=False, server_default="pending"),
        sa.Column("manual", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_wincc_texts_status", "wincc_texts", ["status"])


def downgrade():
    op.drop_table("wincc_texts")

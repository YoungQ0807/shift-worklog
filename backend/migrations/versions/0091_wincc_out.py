"""WinCC 只读数据输出客户端和推送目标。"""

import sqlalchemy as sa
from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = depends_on = None


def _selection():
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("all_points", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("point_ids", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("sources", sa.JSON(), nullable=False, server_default="[]"),
    ]


def upgrade():
    op.create_table(
        "wincc_out_clients",
        *_selection(),
        sa.Column("digest", sa.String(64), nullable=False, unique=True),
        sa.Column("hint", sa.String(4), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("allowed_ips", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("expires_at", sa.BigInteger()),
        sa.Column("last_used_at", sa.BigInteger()),
        sa.Column("last_ip", sa.String(45)),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "wincc_out_pushes",
        *_selection(),
        sa.Column("url_enc", sa.Text(), nullable=False),
        sa.Column("secret_enc", sa.Text()),
        sa.Column("interval_s", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("last_ok_at", sa.BigInteger()),
        sa.Column("last_try_at", sa.BigInteger()),
        sa.Column("last_error", sa.String(200)),
        sqlite_autoincrement=True,
    )


def downgrade():
    op.drop_table("wincc_out_pushes")
    op.drop_table("wincc_out_clients")

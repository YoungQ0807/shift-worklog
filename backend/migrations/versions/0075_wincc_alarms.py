"""WinCC 报警机器人、延时、来源软删除及画面底图"""

import sqlalchemy as sa
from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = depends_on = None


def upgrade():
    op.add_column("wincc_sources", sa.Column("deleted", sa.Boolean(), server_default=sa.false(), nullable=False))
    # 旧版物理删除后仍可能留有点或点表，保留代码以免误接入别的设备。
    op.execute("""
        INSERT INTO wincc_sources(code, name, allowed_ip, enabled, deleted)
        SELECT source, source, '', false, true
        FROM (SELECT source FROM wincc_points UNION SELECT source FROM wincc_point_tables) AS history
        WHERE source NOT IN (SELECT code FROM wincc_sources)
    """)
    for name in ("lo_delay", "hi_delay"):
        op.add_column("wincc_points", sa.Column(name, sa.Integer(), server_default="5", nullable=False))
    op.add_column("wincc_events", sa.Column("duration_s", sa.Integer()))
    op.add_column("wincc_screens", sa.Column("html", sa.Text()))
    op.create_table(
        "wincc_bots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("url_enc", sa.Text(), nullable=False),
        sa.Column("secret_enc", sa.Text()),
        sa.Column("enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("lang", sa.String(2), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("kinds", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("wincc_bots")
    op.drop_column("wincc_screens", "html")
    op.drop_column("wincc_events", "duration_s")
    for name in ("lo_delay", "hi_delay"):
        op.drop_column("wincc_points", name)
    op.drop_column("wincc_sources", "deleted")

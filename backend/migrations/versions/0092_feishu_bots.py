"""飞书机器人订阅与最近一次发送结果。旧机器人仍只收报警。"""

import sqlalchemy as sa
from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("wincc_bots") as b:
        b.add_column(sa.Column("topics", sa.JSON(), nullable=False, server_default="[]"))
        b.add_column(sa.Column("last_at", sa.BigInteger()))
        b.add_column(sa.Column("last_ok", sa.Boolean()))
        b.add_column(sa.Column("last_error", sa.String(300)))


def downgrade():
    with op.batch_alter_table("wincc_bots") as b:
        for name in ("last_error", "last_ok", "last_at", "topics"):
            b.drop_column(name)

"""WinCC 当前故障和报警历史。"""

import sqlalchemy as sa
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = depends_on = None


def _content():
    return [
        sa.Column("at", sa.BigInteger(), nullable=False),
        sa.Column("sev", sa.Integer(), nullable=False),
        sa.Column("acked", sa.Boolean(), nullable=False),
        sa.Column("text", sa.String(300), nullable=False),
        *(sa.Column(k, sa.String(80), nullable=False) for k in ("src", "cond", "cls", "typ", "area")),
    ]


def upgrade():
    op.create_table(
        "wincc_alarms",
        sa.Column("source", sa.String(1), primary_key=True),
        sa.Column("key", sa.String(16), primary_key=True),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("packet_order", sa.LargeBinary(16), nullable=False),
        sa.Column("since", sa.BigInteger(), nullable=False),
        sa.Column("started", sa.BigInteger(), nullable=False),
        sa.Column("closed", sa.String(4)),
        sa.Column("closed_at", sa.BigInteger()),
        *_content(),
    )
    op.create_index("ix_wincc_alarms_closed_at", "wincc_alarms", ["closed_at"])
    opened = sa.text("closed_at IS NULL")
    op.create_index("ix_wincc_alarms_open", "wincc_alarms", ["source", "version", "started", "key"],
                    sqlite_where=opened, postgresql_where=opened)
    op.create_table(
        "wincc_alarm_log",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True),
        sa.Column("source", sa.String(1), nullable=False),
        sa.Column("eid", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(5), nullable=False),
        *_content(),
        sa.UniqueConstraint("source", "eid"),
    )
    op.create_index("ix_wincc_alarm_log_time", "wincc_alarm_log", ["at", "id"])
    op.create_index("ix_wincc_alarm_log_source_time", "wincc_alarm_log", ["source", "at", "id"])


def downgrade():
    op.drop_table("wincc_alarm_log")
    op.drop_table("wincc_alarms")

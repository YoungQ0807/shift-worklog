"""全系统共用短译文，合并图纸上没有相邻外文的中译英、中译塞记录。"""

import hashlib
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = depends_on = None


def upgrade():
    table = op.create_table(
        "translations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(64), unique=True, nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("zh", sa.String(200), nullable=False, server_default=""),
        sa.Column("sr", sa.String(200), nullable=False, server_default=""),
        sa.Column("en", sa.String(200), nullable=False, server_default=""),
        sa.Column("status", sa.String(8), nullable=False, server_default="pending"),
        sa.Column("manual", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("wincc", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column("drawing_texts", sa.Column("redo", sa.Boolean(), nullable=False, server_default=sa.false()))

    db = op.get_bind()
    now = datetime.now(timezone.utc)
    # 一次按原文合并两种语言，分批算 key 和插入，建索引放在最后。
    rows = db.execute(sa.text("""
        SELECT text, max(CASE WHEN lang = 'en' AND length("full") <= 200 THEN "full" END) AS en,
                     max(CASE WHEN lang = 'sr' AND length("full") <= 200 THEN "full" END) AS sr
        FROM drawing_texts
        WHERE near = '' AND status = 'ok' AND lang IN ('en', 'sr')
          AND length(text) BETWEEN 1 AND 200
        GROUP BY text
    """))
    for batch in rows.partitions(500):
        values = [dict(key=hashlib.sha256(t.encode()).hexdigest(), text=t, zh=t, en=en or "", sr=sr or "",
                       status="done" if en and sr else "partial", updated_at=now)
                  for t, en, sr in batch if t.strip() and t.splitlines() == [t] and "\0" not in t]
        if values:
            db.execute(table.insert(), values)
    for col in ("status", "wincc"):
        op.create_index(f"ix_translations_{col}", "translations", [col])


def downgrade():
    op.drop_column("drawing_texts", "redo")
    op.drop_table("translations")

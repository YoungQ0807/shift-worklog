"""WinCC 流程图部件库、历史和共用图片。"""

import sqlalchemy as sa
from alembic import op

revision = "0081"
down_revision = "0080"
branch_labels = depends_on = None


def _content():
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name_zh", sa.Text(), nullable=False),
        sa.Column("name_sr", sa.Text(), nullable=False),
        sa.Column("name_en", sa.Text(), nullable=False),
        sa.Column("definition", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
    ]


def upgrade():
    op.create_table(
        "wincc_parts", *_content(),
        sa.Column("uid", sa.String(12), unique=True, nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "wincc_part_versions", *_content(),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("wincc_parts.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("part_id", "version"),
    )
    for table in ("wincc_parts", "wincc_part_versions"):
        op.create_index(f"ix_{table}_user_id", table, ["user_id"])
    op.create_table(
        "wincc_part_images",
        sa.Column("sha256", sa.String(64), primary_key=True),
        sa.Column("mime", sa.String(16), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )


def downgrade():
    op.drop_table("wincc_part_images")
    op.drop_table("wincc_part_versions")
    op.drop_table("wincc_parts")

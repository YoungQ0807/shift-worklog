"""Keep retired spare codes and the origin of historical stock movements."""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "spare_merges",
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("spare_parts.id"), primary_key=True),
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("spare_parts.id"), nullable=False),
        sa.Column("source_code", sa.String(80), nullable=False),
        sa.Column("merged_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_id != target_id", name="different_spares"),
    )
    op.create_index("ix_spare_merges_target_id", "spare_merges", ["target_id"])
    for table in ("spare_movements", "spare_usages"):
        op.add_column(table, sa.Column("original_code", sa.String(80), nullable=True))


def downgrade() -> None:
    for table in ("spare_movements", "spare_usages"):
        op.drop_column(table, "original_code")
    op.drop_table("spare_merges")

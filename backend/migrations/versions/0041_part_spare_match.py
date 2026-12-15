"""设备部件 ↔ 备件打通（用户 2026-12-15）：部件加厂家、「不需要备件」；备件加「不对应设备部件的原因」。

Revision ID: 0041
Revises: 0040
"""
import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 只加列（可空或有默认值），已有的部件和备件不变
    op.add_column("equipment_parts", sa.Column("manufacturer", sa.String(200), nullable=True))
    op.add_column("equipment_parts", sa.Column("no_spare", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("spare_parts", sa.Column("no_part_note", sa.String(500), nullable=True))


def downgrade() -> None:
    op.drop_column("spare_parts", "no_part_note")
    op.drop_column("equipment_parts", "no_spare")
    op.drop_column("equipment_parts", "manufacturer")

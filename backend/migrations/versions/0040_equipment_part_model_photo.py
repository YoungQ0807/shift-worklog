"""设备部件加「型号规格」和图片（用户 2026-12-15：部件名称 - 型号规格 - 插入图片）。

Revision ID: 0040
Revises: 0039
"""
import sqlalchemy as sa
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 只加可空列，已有的部件不变
    op.add_column("equipment_parts", sa.Column("model", sa.String(200), nullable=True))
    op.add_column("equipment_parts", sa.Column("photo_path", sa.String(300), nullable=True))


def downgrade() -> None:
    op.drop_column("equipment_parts", "photo_path")
    op.drop_column("equipment_parts", "model")

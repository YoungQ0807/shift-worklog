"""厂部表：顶栏上的采矿厂、选矿厂、市场处，系统管理员可以增删改、排序。code 是车间归属用的固定标识。"""

import sqlalchemy as sa
from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = depends_on = None


def upgrade():
    table = op.create_table(
        "plants",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("name_zh", sa.String(100), nullable=False),
        sa.Column("name_sr", sa.String(100), nullable=False),
        sa.Column("name_en", sa.String(100), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.UniqueConstraint("code", name="uq_plants_code"),
    )
    op.bulk_insert(table, [
        {"code": code, "name_zh": zh, "name_sr": sr, "name_en": en, "sort_order": i}
        for i, (code, zh, sr, en) in enumerate([("mining", "采矿厂", "Rudnik", "Mine"),
                                                ("concentrator", "选矿厂", "Flotacija", "Concentrator"),
                                                ("market", "市场处", "Prodaja", "Marketing")], 1)])


def downgrade():
    op.drop_table("plants")

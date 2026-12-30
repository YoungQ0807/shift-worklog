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
    # 外键：两个管理员同时「删厂部」和「加车间」时，由数据库保证不会留下没有厂部的车间
    with op.batch_alter_table("workshops") as b:
        b.create_foreign_key("fk_workshops_plant_plants", "plants", ["plant"], ["code"])


def downgrade():
    # 旧版只认三个固定的厂部：新增厂部下面的车间归到选矿厂（要原样退回请用升级前备份）
    op.execute("UPDATE workshops SET plant = 'concentrator' WHERE plant NOT IN ('mining', 'concentrator', 'market')")
    with op.batch_alter_table("workshops") as b:
        b.drop_constraint("fk_workshops_plant_plants", type_="foreignkey")
    op.drop_table("plants")

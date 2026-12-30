"""车间（workshops）：厂和单位之间的一层。现有单位（departments）按名称归入车间。

数据部分只在已经有班组的系统上做（新装的系统不动）：建 EMM、碎矿、脱水、GF1、GF2 五个车间；
电工班组、机械班组归 EMM，浮磨一车间归 GF1，对不上名字的：有班组的归 EMM，没有的不归任何车间
（直接列在选矿厂下面，系统管理员在「系统设置」里指定）。单位本身和它们的数据不改。
同时删掉 0085 加的 departments.plant（厂改记在车间上）。原来归采矿厂、市场处的单位不丢归属：
在对应的厂下按单位名称建一个车间。降级时按车间把厂写回单位；车间本身会删掉，要完整退回请用升级前备份。
"""

import json
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = depends_on = None

SHOPS = [("EMM车间", "Pogon EMM", "EMM workshop"),
         ("碎矿车间", "Pogon drobljenja", "Crushing workshop"),
         ("脱水车间", "Pogon odvodnjavanja", "Dewatering workshop"),
         ("GF1", "GF1", "GF1"),
         ("GF2", "GF2", "GF2")]
BY_NAME = {"电工班组": "EMM车间", "机械班组": "EMM车间", "EMM车间": "EMM车间",
           "浮磨一车间": "GF1", "GF1": "GF1", "GF2": "GF2", "碎矿车间": "碎矿车间", "脱水车间": "脱水车间"}


def upgrade():
    op.create_table(
        "workshops",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name_zh", sa.String(100), nullable=False),
        sa.Column("name_sr", sa.String(100), nullable=False),
        sa.Column("name_en", sa.String(100), nullable=False),
        sa.Column("plant", sa.String(20), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    with op.batch_alter_table("departments") as b:
        b.add_column(sa.Column("workshop_id", sa.Integer(), nullable=True))
        b.create_foreign_key("fk_departments_workshop_id_workshops", "workshops", ["workshop_id"], ["id"])
    _place_units()
    with op.batch_alter_table("departments") as b:
        b.drop_column("plant")


def _place_units():
    conn = op.get_bind()
    meta = sa.MetaData()
    teams = sa.Table("teams", meta, autoload_with=conn)
    shops = sa.Table("workshops", meta, autoload_with=conn)
    deps = sa.Table("departments", meta, autoload_with=conn)
    audit = sa.Table("audit_log", meta, autoload_with=conn)
    now = datetime.now(timezone.utc)

    def log(action, entity, entity_id, after):
        values = dict(action=action, entity=entity, entity_id=str(entity_id), at=now,
                      new_value=json.dumps(after, ensure_ascii=False))
        conn.execute(audit.insert().values({k: v for k, v in values.items() if k in audit.c}))

    def add_shop(zh, sr, en, plant, order):
        shop = conn.execute(shops.insert().values(
            name_zh=zh, name_sr=sr, name_en=en, plant=plant, sort_order=order, created_at=now)).inserted_primary_key[0]
        log("create", "workshop", shop, {"name_zh": zh, "plant": plant})
        return shop

    def place(department_id, shop):
        conn.execute(deps.update().where(deps.c.id == department_id).values(workshop_id=shop))
        log("update", "department", department_id, {"workshop_id": shop})

    units = conn.execute(sa.select(deps.c.id, deps.c.name_zh, deps.c.name_sr, deps.c.name_en, deps.c.plant)
                         .order_by(deps.c.id)).all()
    with_teams = set(conn.scalars(sa.select(teams.c.department_id)))
    ids = {}
    if with_teams:
        ids = {zh: add_shop(zh, sr, en, "concentrator", i) for i, (zh, sr, en) in enumerate(SHOPS, 1)}
    for i, d in enumerate(units, len(SHOPS) + 1):
        if d.plant != "concentrator":
            place(d.id, add_shop(d.name_zh, d.name_sr, d.name_en, d.plant, i))
        elif ids:
            shop = BY_NAME.get(d.name_zh.strip()) or ("EMM车间" if d.id in with_teams else None)
            if shop:
                place(d.id, ids[shop])


def downgrade():
    with op.batch_alter_table("departments") as b:
        b.add_column(sa.Column("plant", sa.String(20), nullable=False, server_default="concentrator"))
    op.execute("UPDATE departments SET plant = (SELECT plant FROM workshops WHERE workshops.id = departments.workshop_id) "
               "WHERE workshop_id IS NOT NULL")
    with op.batch_alter_table("departments") as b:
        b.drop_constraint("fk_departments_workshop_id_workshops", type_="foreignkey")
        b.drop_column("workshop_id")
    op.drop_table("workshops")

"""车间（workshops）：厂和单位之间的一层。现有单位（departments）按名称归入车间。

数据部分只在已经有班组的系统上做（新装的系统不动）：建 EMM、碎矿、脱水、GF1、GF2 五个车间；
电工班组、机械班组归 EMM，浮磨一车间归 GF1，对不上名字的：有班组的归 EMM，没有的不归任何车间
（直接列在选矿厂下面，系统管理员在「系统设置」里指定）。单位本身和它们的数据不改。
同时删掉 0085 加的 departments.plant（厂改记在车间上）。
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
        b.drop_column("plant")

    conn = op.get_bind()
    meta = sa.MetaData()
    teams = sa.Table("teams", meta, autoload_with=conn)
    if not conn.scalar(sa.select(sa.func.count()).select_from(teams)):
        return
    shops = sa.Table("workshops", meta, autoload_with=conn)
    deps = sa.Table("departments", meta, autoload_with=conn)
    audit = sa.Table("audit_log", meta, autoload_with=conn)
    now = datetime.now(timezone.utc)

    def log(action, entity, entity_id, after):
        values = dict(action=action, entity=entity, entity_id=str(entity_id), at=now,
                      new_value=json.dumps(after, ensure_ascii=False))
        conn.execute(audit.insert().values({k: v for k, v in values.items() if k in audit.c}))

    ids = {}
    for i, (zh, sr, en) in enumerate(SHOPS, 1):
        ids[zh] = conn.execute(shops.insert().values(
            name_zh=zh, name_sr=sr, name_en=en, plant="concentrator", sort_order=i, created_at=now)).inserted_primary_key[0]
        log("create", "workshop", ids[zh], {"name_zh": zh, "plant": "concentrator"})
    with_teams = set(conn.scalars(sa.select(teams.c.department_id)))
    for d in conn.execute(sa.select(deps.c.id, deps.c.name_zh)).all():
        shop = BY_NAME.get(d.name_zh.strip()) or ("EMM车间" if d.id in with_teams else None)
        if shop:
            conn.execute(deps.update().where(deps.c.id == d.id).values(workshop_id=ids[shop]))
            log("update", "department", d.id, {"workshop_id": ids[shop]})


def downgrade():
    with op.batch_alter_table("departments") as b:
        b.drop_constraint("fk_departments_workshop_id_workshops", type_="foreignkey")
        b.drop_column("workshop_id")
        b.add_column(sa.Column("plant", sa.String(20), nullable=False, server_default="concentrator"))
    op.drop_table("workshops")

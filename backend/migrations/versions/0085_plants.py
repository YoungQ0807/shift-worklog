"""车间归属到厂；现有内容归 EMM 车间，选矿厂另建四个空车间。

数据部分只在「正在使用的单车间系统」上做（正好一个车间，并且已经有班组）：新装的系统、
已经分了多个车间的系统一律不动。
降级只删字段，不撤销改名、归属和新车间：**要退回升级前的状态，用升级前的备份恢复**。
"""

import json
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = depends_on = None

EMM = dict(name_zh="EMM车间", name_sr="Pogon EMM", name_en="EMM workshop")
NEW = [("碎矿车间", "Pogon drobljenja", "Crushing workshop"),
       ("脱水车间", "Pogon odvodnjavanja", "Dewatering workshop"),
       ("GF1", "GF1", "GF1"),
       ("GF2", "GF2", "GF2")]


def upgrade():
    with op.batch_alter_table("departments") as b:
        b.add_column(sa.Column("plant", sa.String(20), nullable=False, server_default="concentrator"))

    conn = op.get_bind()
    meta = sa.MetaData()
    deps = sa.Table("departments", meta, autoload_with=conn)
    rows = conn.execute(sa.select(deps.c.id, deps.c.name_zh, deps.c.name_sr, deps.c.name_en,
                                  deps.c.sort_order)).all()
    teams = sa.Table("teams", meta, autoload_with=conn)
    if len(rows) != 1 or not conn.scalar(sa.select(sa.func.count()).select_from(teams)):
        return
    old = rows[0]
    audit = sa.Table("audit_log", meta, autoload_with=conn)

    def log(action, entity, entity_id, before=None, after=None):
        values = dict(action=action, entity=entity, entity_id=str(entity_id), at=datetime.now(timezone.utc),
                      old_value=None if before is None else json.dumps(before, ensure_ascii=False),
                      new_value=None if after is None else json.dumps(after, ensure_ascii=False))
        conn.execute(audit.insert().values({k: v for k, v in values.items() if k in audit.c}))

    conn.execute(deps.update().where(deps.c.id == old.id).values(**EMM))
    log("update", "department", old.id, {"name_zh": old.name_zh, "name_sr": old.name_sr, "name_en": old.name_en}, EMM)

    # 没指定车间的设备和员工（以前只有一个车间，留空和本车间没有区别）归 EMM，新车间里看不到
    for name in ("equipment", "workers"):
        t = sa.Table(name, meta, autoload_with=conn)
        ids = [r.id for r in conn.execute(sa.select(t.c.id).where(t.c.department_id.is_(None)))]
        if ids:
            # 直接按“空”更新：不把 id 当参数传回去，数据再多也不超过数据库的参数上限
            conn.execute(t.update().where(t.c.department_id.is_(None)).values(department_id=old.id))
            log("update", "department", old.id, after={f"assigned_{name}": ids})

    codes = set(conn.scalars(sa.select(deps.c.code)))
    n = old.id
    for i, (zh, sr, en) in enumerate(NEW, 1):
        n += 1
        while f"D{n}" in codes:
            n += 1
        codes.add(f"D{n}")
        new_id = conn.execute(deps.insert().values(
            code=f"D{n}", name_zh=zh, name_sr=sr, name_en=en, sort_order=old.sort_order + i, is_active=True,
            created_at=datetime.now(timezone.utc))).inserted_primary_key[0]
        log("create", "department", new_id, after={"name_zh": zh, "code": f"D{n}"})


def downgrade():
    with op.batch_alter_table("departments") as b:
        b.drop_column("plant")

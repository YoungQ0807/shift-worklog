"""设备、拓扑图、WinCC 的导入导出单独授权，升级时所有角色默认关闭。"""

import sqlalchemy as sa
from alembic import op

revision = "0094"
down_revision = "0093"
branch_labels = depends_on = None

KEYS = ("equipment.export", "equipment.docs_download", "topology.export", "topology.import",
        "wincc.export", "wincc.import")


def _roles(add):
    db = op.get_bind()
    roles = sa.table("roles", sa.column("id"), sa.column("permissions", sa.JSON))
    for ident, raw in db.execute(sa.select(roles)).all():
        perms = dict(raw or {})
        if add:
            perms.update(dict.fromkeys(KEYS, "none"))
        else:
            for key in KEYS:
                perms.pop(key, None)
        db.execute(roles.update().where(roles.c.id == ident).values(permissions=perms))


def upgrade():
    _roles(True)


def downgrade():
    _roles(False)

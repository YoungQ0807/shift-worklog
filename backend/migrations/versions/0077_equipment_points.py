"""设备关联 WinCC 测点，权限 wincc.link"""

import sqlalchemy as sa
from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = depends_on = None


def _roles(add):
    db = op.get_bind()
    roles = sa.table("roles", sa.column("id"), sa.column("permissions", sa.JSON))
    for ident, raw in db.execute(sa.select(roles)).all():
        perms = dict(raw or {})
        if add:
            perms["wincc.link"] = "none"
        else:
            perms.pop("wincc.link", None)
        db.execute(roles.update().where(roles.c.id == ident).values(permissions=perms))


def upgrade():
    op.create_table(
        "equipment_points",
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id"), primary_key=True),
        sa.Column("point_id", sa.Integer(), sa.ForeignKey("wincc_points.id"), primary_key=True),
        sa.Column("part_id", sa.Integer(), sa.ForeignKey("equipment_parts.id")),
        sa.Column("role", sa.String(5), server_default="other", nullable=False),
    )
    op.create_index("ix_equipment_points_point_id", "equipment_points", ["point_id"])
    op.create_index("ix_equipment_points_part_id", "equipment_points", ["part_id"])
    _roles(True)


def downgrade():
    op.drop_table("equipment_points")
    _roles(False)

"""厂部管理员、车间管理员：系统管理员指定哪个账号管哪个厂部 / 车间。
内置角色「车间管理员」其实管的是班组：改名「班组管理员」（现场改过名的不动），并给它 role.manage。"""

import sqlalchemy as sa
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "area_admins",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE", name="fk_area_admins_user_id_users"), nullable=False),
        sa.Column("plant_id", sa.Integer(), sa.ForeignKey("plants.id", ondelete="CASCADE", name="fk_area_admins_plant_id_plants")),
        sa.Column("workshop_id", sa.Integer(), sa.ForeignKey("workshops.id", ondelete="CASCADE", name="fk_area_admins_workshop_id_workshops")),
        sa.UniqueConstraint("user_id", "plant_id", name="uq_area_admins_user_plant"),
        sa.UniqueConstraint("user_id", "workshop_id", name="uq_area_admins_user_workshop"),
    )


    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String),
                     sa.column("name_zh", sa.String), sa.column("name_sr", sa.String),
                     sa.column("name_en", sa.String), sa.column("permissions", sa.JSON),
                     sa.column("login_mode", sa.String))
    conn = op.get_bind()
    for r in conn.execute(sa.select(roles).where(roles.c.code == "dept_admin")).mappings().all():
        # 现场改成点头像登录的角色不给角色管理权
        values = {"permissions": {**(r["permissions"] or {}), "role.manage": "none" if r["login_mode"] == "pin" else "dept"}}
        if (r["name_zh"], r["name_sr"], r["name_en"]) == ("车间管理员", "Upravnik pogona", "Workshop manager"):
            values |= {"name_zh": "班组管理员", "name_sr": "Upravnik grupe", "name_en": "Team group manager"}
        conn.execute(roles.update().where(roles.c.id == r["id"]).values(**values))


def downgrade():
    op.drop_table("area_admins")

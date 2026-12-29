"""角色可限定车间，原有角色继续全厂共用。"""

import sqlalchemy as sa
from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("roles") as b:
        b.add_column(sa.Column("department_id", sa.Integer(), nullable=True))
        b.create_foreign_key(b.f("fk_roles_department_id_departments"), "departments", ["department_id"], ["id"])


def downgrade():
    with op.batch_alter_table("roles") as b:
        b.drop_constraint(b.f("fk_roles_department_id_departments"), type_="foreignkey")
        b.drop_column("department_id")

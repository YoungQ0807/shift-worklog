"""名册里可以有公司、厂部、车间的直属人员（不属于任何班组）。"""

import sqlalchemy as sa
from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = depends_on = None


def upgrade():
    with op.batch_alter_table("workers") as batch:
        batch.add_column(sa.Column("plant_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("workshop_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_workers_plant_id_plants", "plants", ["plant_id"], ["id"])
        batch.create_foreign_key("fk_workers_workshop_id_workshops", "workshops", ["workshop_id"], ["id"])


def downgrade():
    with op.batch_alter_table("workers") as batch:
        batch.drop_constraint("fk_workers_workshop_id_workshops", type_="foreignkey")
        batch.drop_constraint("fk_workers_plant_id_plants", type_="foreignkey")
        batch.drop_column("workshop_id")
        batch.drop_column("plant_id")

"""Equipment parts and task classification."""

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "equipment_parts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("equipment_id", sa.Integer(), sa.ForeignKey("equipment.id", ondelete="CASCADE"), nullable=False),
        *(sa.Column(f"name_{lang}", sa.String(200)) for lang in ("zh", "sr", "en")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_equipment_parts_equipment_id", "equipment_parts", ["equipment_id"])
    with op.batch_alter_table("tasks") as batch:
        batch.add_column(sa.Column("equipment_part_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("fault_category", sa.String(20), nullable=True))
        batch.add_column(sa.Column("classify_source", sa.String(6), nullable=True))
        batch.create_foreign_key("fk_tasks_equipment_part_id_equipment_parts", "equipment_parts", ["equipment_part_id"], ["id"])
        batch.create_index("ix_tasks_equipment_part_id", ["equipment_part_id"])


def downgrade() -> None:
    op.drop_index("ix_tasks_equipment_part_id", table_name="tasks")
    with op.batch_alter_table("tasks") as batch:
        batch.drop_constraint("fk_tasks_equipment_part_id_equipment_parts", type_="foreignkey")
        batch.drop_column("equipment_part_id")
        batch.drop_column("fault_category")
        batch.drop_column("classify_source")
    op.drop_table("equipment_parts")

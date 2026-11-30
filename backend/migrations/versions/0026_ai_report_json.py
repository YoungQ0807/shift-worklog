"""Store structured AI workload reports."""

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ai_reports", sa.Column("report_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ai_reports") as batch:
        batch.drop_column("report_json")

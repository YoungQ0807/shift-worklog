"""Optional manufacturer part number for spare catalog matching."""

import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("spare_parts", sa.Column("order_number", sa.String(200), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("spare_parts", "order_number")

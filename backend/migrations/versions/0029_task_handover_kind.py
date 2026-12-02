"""Distinguish shift handovers from work continuations."""

import sqlalchemy as sa
from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("task_handovers", sa.Column(
        "kind", sa.String(10), nullable=False, server_default="handover",
    ))


def downgrade():
    op.drop_column("task_handovers", "kind")

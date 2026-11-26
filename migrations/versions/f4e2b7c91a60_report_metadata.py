"""Preserve financial report revision and verification metadata."""
from alembic import op
import sqlalchemy as sa

revision = "f4e2b7c91a60"
down_revision = "d91e34b0c8a2"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("financial_reports", sa.Column("report_metadata", sa.JSON(),
        nullable=False, server_default="{}"), schema="finance")


def downgrade():
    op.drop_column("financial_reports", "report_metadata", schema="finance")

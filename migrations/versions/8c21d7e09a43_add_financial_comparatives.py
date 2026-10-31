"""Persist same-filing comparative periods and values."""
from alembic import op
import sqlalchemy as sa

revision = "8c21d7e09a43"
down_revision = "7b4f2a1c9d80"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in (
        ("period_start", sa.Date()), ("period_end", sa.Date()),
        ("comparative_value", sa.Numeric(30, 4)),
        ("comparative_period_start", sa.Date()),
        ("comparative_period_end", sa.Date()),
        ("comparative_source_column", sa.SmallInteger()),
    ):
        op.add_column("financial_items", sa.Column(name, kind, nullable=True), schema="finance")
    op.add_column("financial_items", sa.Column("comparative_basis", sa.String(100),
                  nullable=False, server_default=""), schema="finance")


def downgrade():
    for name in ("comparative_basis", "comparative_source_column", "comparative_period_end",
                 "comparative_period_start", "comparative_value", "period_end", "period_start"):
        op.drop_column("financial_items", name, schema="finance")

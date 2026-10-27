"""allow missing sector and store report correction status

Revision ID: c6a921f83d10
Revises: 8d3c1a7f52b9
Create Date: 2026-10-27

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6a921f83d10"
down_revision: Union[str, Sequence[str], None] = "8d3c1a7f52b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "companies",
        "sector",
        existing_type=sa.String(length=100),
        nullable=True,
        schema="finance",
    )
    op.add_column(
        "financial_reports",
        sa.Column(
            "correction_status",
            sa.String(length=100),
            server_default="",
            nullable=False,
        ),
        schema="finance",
    )


def downgrade() -> None:
    op.drop_column("financial_reports", "correction_status", schema="finance")
    op.execute("UPDATE finance.companies SET sector = 'UNKNOWN' WHERE sector IS NULL")
    op.alter_column(
        "companies",
        "sector",
        existing_type=sa.String(length=100),
        nullable=False,
        schema="finance",
    )

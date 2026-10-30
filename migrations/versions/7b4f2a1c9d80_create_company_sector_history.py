"""create company sector history

Revision ID: 7b4f2a1c9d80
Revises: c6a921f83d10
Create Date: 2026-10-30

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7b4f2a1c9d80"
down_revision: Union[str, Sequence[str], None] = "c6a921f83d10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "company_sector_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("sector_group", sa.String(length=50), nullable=False),
        sa.Column("subsector", sa.String(length=100), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("classification_method", sa.String(length=100), nullable=False),
        sa.Column("source_name", sa.String(length=100), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column(
            "notes",
            sa.String(length=1000),
            server_default="",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from",
            name="ck_company_sector_history_valid_range",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["finance.companies.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "company_id",
            "valid_from",
            name="uq_company_sector_history_company_valid_from",
        ),
        schema="finance",
    )
    op.create_index(
        "ix_finance_company_sector_history_company_id",
        "company_sector_history",
        ["company_id"],
        schema="finance",
    )
    op.create_index(
        "ix_company_sector_history_point_in_time",
        "company_sector_history",
        ["company_id", "valid_from", "valid_to"],
        schema="finance",
    )


def downgrade() -> None:
    op.drop_index(
        "ix_company_sector_history_point_in_time",
        table_name="company_sector_history",
        schema="finance",
    )
    op.drop_index(
        "ix_finance_company_sector_history_company_id",
        table_name="company_sector_history",
        schema="finance",
    )
    op.drop_table("company_sector_history", schema="finance")

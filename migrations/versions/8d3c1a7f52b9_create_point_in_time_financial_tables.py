"""create point-in-time financial tables

Revision ID: 8d3c1a7f52b9
Revises: 1964ff128b22
Create Date: 2026-10-23

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "8d3c1a7f52b9"
down_revision: Union[str, Sequence[str], None] = "1964ff128b22"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create versioned financial reports and their line items."""
    op.create_table(
        "financial_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("company_id", sa.BigInteger(), nullable=False),
        sa.Column("year", sa.SmallInteger(), nullable=False),
        sa.Column("period", sa.String(length=10), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("version", sa.SmallInteger(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_consolidated", sa.Boolean(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("unit_multiplier", sa.BigInteger(), nullable=False),
        sa.Column("source_name", sa.String(length=50), nullable=False),
        sa.Column("source_report_id", sa.String(length=100), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "available_at >= published_at",
            name="ck_financial_reports_availability",
        ),
        sa.CheckConstraint(
            "period IN ('Q1', 'H1', 'Q3', 'FY')",
            name="ck_financial_reports_period",
        ),
        sa.CheckConstraint(
            "version > 0",
            name="ck_financial_reports_positive_version",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["finance.companies.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "company_id",
            "year",
            "period",
            "is_consolidated",
            "version",
            name="uq_financial_reports_company_period",
        ),
        sa.UniqueConstraint(
            "source_name",
            "source_report_id",
            name="uq_financial_reports_source_reference",
        ),
        schema="finance",
    )
    op.create_index(
        "ix_finance_financial_reports_company_id",
        "financial_reports",
        ["company_id"],
        schema="finance",
    )
    op.create_index(
        "ix_financial_reports_point_in_time",
        "financial_reports",
        ["company_id", "period_end", "available_at"],
        schema="finance",
    )

    op.create_table(
        "financial_items",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("report_id", sa.BigInteger(), nullable=False),
        sa.Column("statement_type", sa.String(length=50), nullable=False),
        sa.Column("item_code", sa.String(length=255), nullable=False),
        sa.Column("item_name", sa.String(length=500), nullable=False),
        sa.Column("value", sa.Numeric(precision=30, scale=4), nullable=True),
        sa.ForeignKeyConstraint(
            ["report_id"],
            ["finance.financial_reports.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "report_id",
            "item_code",
            name="uq_financial_items_report_code",
        ),
        schema="finance",
    )
    op.create_index(
        "ix_finance_financial_items_report_id",
        "financial_items",
        ["report_id"],
        schema="finance",
    )


def downgrade() -> None:
    """Remove only the financial tables introduced by this revision."""
    op.drop_index(
        "ix_finance_financial_items_report_id",
        table_name="financial_items",
        schema="finance",
    )
    op.drop_table("financial_items", schema="finance")
    op.drop_index(
        "ix_financial_reports_point_in_time",
        table_name="financial_reports",
        schema="finance",
    )
    op.drop_index(
        "ix_finance_financial_reports_company_id",
        table_name="financial_reports",
        schema="finance",
    )
    op.drop_table("financial_reports", schema="finance")

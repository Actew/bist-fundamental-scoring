"""Add isolated source-reported DataStore research tables."""
from alembic import op
import sqlalchemy as sa

revision = "d91e34b0c8a2"
down_revision = "8c21d7e09a43"
branch_labels = None
depends_on = None


def _common():
    return [
        sa.Column("source_id", sa.String(64), sa.ForeignKey("finance.datastore_sources.source_id"), primary_key=True),
        sa.Column("instrument_code", sa.String(30), primary_key=True),
        sa.Column("company_code", sa.String(30), nullable=False),
        sa.Column("verification_status", sa.String(30), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("available_at", sa.DateTime(timezone=True)),
        sa.Column("record_data", sa.JSON(), nullable=False),
    ]


def upgrade():
    op.create_table("datastore_sources",
        sa.Column("source_id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        schema="finance")
    op.create_table("datastore_monthly_valuations", *_common(),
        sa.Column("snapshot_date", sa.Date(), primary_key=True),
        *[sa.Column(name, sa.Numeric()) for name in (
            "market_cap_try", "net_income_ttm_try", "net_cash_dividend_try", "equity_try",
            "pe", "dividend_yield_pct", "pb")], schema="finance")
    op.create_table("datastore_daily_prices", *_common(),
        sa.Column("session_date", sa.Date(), primary_key=True),
        *[sa.Column(name, sa.Numeric()) for name in (
            "previous_close", "open", "high", "low", "close", "traded_value_try", "traded_volume")],
        sa.Column("price_adjustment", sa.String(30), nullable=False), schema="finance")
    for table in ("datastore_monthly_valuations", "datastore_daily_prices"):
        op.create_index(f"ix_finance_{table}_company_code", table, ["company_code"], schema="finance")


def downgrade():
    for table in ("datastore_daily_prices", "datastore_monthly_valuations", "datastore_sources"):
        op.drop_table(table, schema="finance")

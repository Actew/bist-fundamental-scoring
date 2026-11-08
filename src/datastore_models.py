"""Source-reported research data, separate from KAP and verified price inputs."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, JSON, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class DataStoreSource(Base):
    __tablename__ = "datastore_sources"
    __table_args__ = {"schema": "finance"}

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class _SourceRecord:
    source_id: Mapped[str] = mapped_column(
        ForeignKey("finance.datastore_sources.source_id"), primary_key=True)
    instrument_code: Mapped[str] = mapped_column(String(30), primary_key=True)
    company_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(30), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    record_data: Mapped[dict] = mapped_column(JSON, nullable=False)


class DataStoreMonthlyValuation(_SourceRecord, Base):
    __tablename__ = "datastore_monthly_valuations"
    __table_args__ = {"schema": "finance"}

    snapshot_date: Mapped[date] = mapped_column(Date, primary_key=True)
    market_cap_try: Mapped[Decimal | None] = mapped_column(Numeric())
    net_income_ttm_try: Mapped[Decimal | None] = mapped_column(Numeric())
    net_cash_dividend_try: Mapped[Decimal | None] = mapped_column(Numeric())
    equity_try: Mapped[Decimal | None] = mapped_column(Numeric())
    pe: Mapped[Decimal | None] = mapped_column(Numeric())
    dividend_yield_pct: Mapped[Decimal | None] = mapped_column(Numeric())
    pb: Mapped[Decimal | None] = mapped_column(Numeric())


class DataStoreDailyPrice(_SourceRecord, Base):
    __tablename__ = "datastore_daily_prices"
    __table_args__ = {"schema": "finance"}

    session_date: Mapped[date] = mapped_column(Date, primary_key=True)
    previous_close: Mapped[Decimal | None] = mapped_column(Numeric())
    open: Mapped[Decimal | None] = mapped_column(Numeric())
    high: Mapped[Decimal | None] = mapped_column(Numeric())
    low: Mapped[Decimal | None] = mapped_column(Numeric())
    close: Mapped[Decimal | None] = mapped_column(Numeric())
    traded_value_try: Mapped[Decimal | None] = mapped_column(Numeric())
    traded_volume: Mapped[Decimal | None] = mapped_column(Numeric())
    price_adjustment: Mapped[str] = mapped_column(String(30), nullable=False)

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base


class Company(Base):
    __tablename__ = "companies"
    __table_args__ = {"schema": "finance"}

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    ticker: Mapped[str] = mapped_column(
        String(10),
        unique=True,
        nullable=False,
    )
    company_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    sector: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    kap_member_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    financial_reports: Mapped[list["FinancialReport"]] = relationship(
        back_populates="company",
        cascade="all, delete-orphan",
    )
    sector_history: Mapped[list["CompanySectorHistory"]] = relationship(
        back_populates="company",
        cascade="all, delete-orphan",
        order_by="CompanySectorHistory.valid_from",
    )


class CompanySectorHistory(Base):
    __tablename__ = "company_sector_history"
    __table_args__ = (
        CheckConstraint(
            "valid_to IS NULL OR valid_to > valid_from",
            name="ck_company_sector_history_valid_range",
        ),
        UniqueConstraint(
            "company_id",
            "valid_from",
            name="uq_company_sector_history_company_valid_from",
        ),
        Index(
            "ix_company_sector_history_point_in_time",
            "company_id",
            "valid_from",
            "valid_to",
        ),
        {"schema": "finance"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey(
            "finance.companies.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )
    sector_group: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    subsector: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    valid_from: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    valid_to: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )
    classification_method: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    source_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    source_url: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    notes: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
        default="",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    company: Mapped["Company"] = relationship(
        back_populates="sector_history",
    )


class FinancialReport(Base):
    __tablename__ = "financial_reports"
    __table_args__ = (
        CheckConstraint(
            "period IN ('Q1', 'H1', 'Q3', 'FY')",
            name="ck_financial_reports_period",
        ),
        UniqueConstraint(
            "company_id",
            "year",
            "period",
            "is_consolidated",
            "version",
            name="uq_financial_reports_company_period",
        ),
        UniqueConstraint(
            "source_name",
            "source_report_id",
            name="uq_financial_reports_source_reference",
        ),
        CheckConstraint(
            "version > 0",
            name="ck_financial_reports_positive_version",
        ),
        CheckConstraint(
            "available_at >= published_at",
            name="ck_financial_reports_availability",
        ),
        Index(
            "ix_financial_reports_point_in_time",
            "company_id",
            "period_end",
            "available_at",
        ),
        {"schema": "finance"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    company_id: Mapped[int] = mapped_column(
        ForeignKey(
            "finance.companies.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )
    year: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
    )
    period: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )
    period_end: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        default=1,
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    is_consolidated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="TRY",
    )
    unit_multiplier: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        default=1,
    )
    source_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    source_report_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    source_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True,
    )
    correction_status: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="",
    )
    report_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    company: Mapped["Company"] = relationship(
        back_populates="financial_reports",
    )
    items: Mapped[list["FinancialItem"]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
    )


class FinancialItem(Base):
    __tablename__ = "financial_items"
    __table_args__ = (
        UniqueConstraint(
            "report_id",
            "item_code",
            name="uq_financial_items_report_code",
        ),
        {"schema": "finance"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )
    report_id: Mapped[int] = mapped_column(
        ForeignKey(
            "finance.financial_reports.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )
    statement_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    item_code: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    item_name: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    value: Mapped[Decimal | None] = mapped_column(
        Numeric(30, 4),
        nullable=True,
    )

    report: Mapped["FinancialReport"] = relationship(
        back_populates="items",
    )
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    comparative_value: Mapped[Decimal | None] = mapped_column(Numeric(30, 4), nullable=True)
    comparative_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    comparative_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    comparative_basis: Mapped[str] = mapped_column(String(100), nullable=False, default="", server_default="")
    comparative_source_column: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)


# Imported here so Alembic and Base.metadata see the DataStore tables too.
from src.datastore_models import DataStoreSource, DataStoreMonthlyValuation, DataStoreDailyPrice  # noqa: E402,F401

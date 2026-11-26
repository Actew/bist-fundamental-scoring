from datetime import datetime

from sqlalchemy import DateTime, Select, case, cast, func, select
from sqlalchemy.orm import Session

from src.models import Company, FinancialReport


def _validate_as_of(as_of: datetime) -> None:
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")


def _revision_order():
    metadata = FinancialReport.report_metadata
    revision_time = func.coalesce(
        cast(metadata['origin_published_at'].as_string(), DateTime(timezone=True)),
        case((func.coalesce(metadata['version_id'].as_string(), '') != '', FinancialReport.published_at),
             else_=FinancialReport.available_at),
    )
    return revision_time.desc(), FinancialReport.version.desc(), FinancialReport.available_at.desc()


def build_latest_report_as_of_query(
    company_id: int,
    as_of: datetime,
    is_consolidated: bool = True,
) -> Select[tuple[FinancialReport]]:
    _validate_as_of(as_of)
    return (
        select(FinancialReport)
        .where(
            FinancialReport.company_id == company_id,
            FinancialReport.is_consolidated == is_consolidated,
            FinancialReport.period_end <= as_of.date(),
            FinancialReport.available_at <= as_of,
            FinancialReport.published_at <= as_of,
        )
        .order_by(
            FinancialReport.period_end.desc(),
            *_revision_order(),
        )
        .limit(1)
    )


def get_latest_report_as_of(
    session: Session,
    company_id: int,
    as_of: datetime,
    is_consolidated: bool = True,
) -> FinancialReport | None:
    query = build_latest_report_as_of_query(
        company_id=company_id,
        as_of=as_of,
        is_consolidated=is_consolidated,
    )

    return session.scalar(query)


def build_preferred_report_as_of_query(
    company_ticker: str,
    as_of: datetime,
) -> Select[tuple[FinancialReport]]:
    """En yeni dönemi, aynı dönemde konsolide kapsamı ve son sürümü tercih et."""
    _validate_as_of(as_of)
    return (
        select(FinancialReport)
        .join(Company, Company.id == FinancialReport.company_id)
        .where(
            Company.ticker == company_ticker.upper(),
            FinancialReport.period_end <= as_of.date(),
            FinancialReport.available_at <= as_of,
            FinancialReport.published_at <= as_of,
        )
        .order_by(
            FinancialReport.period_end.desc(),
            FinancialReport.is_consolidated.desc(),
            *_revision_order(),
        )
        .limit(1)
    )


def get_preferred_report_as_of(
    session: Session,
    company_ticker: str,
    as_of: datetime,
) -> FinancialReport | None:
    return session.scalar(
        build_preferred_report_as_of_query(
            company_ticker=company_ticker,
            as_of=as_of,
        )
    )


def build_universe_reports_as_of_query(
    company_tickers: list[str] | tuple[str, ...],
    as_of: datetime,
) -> Select[tuple[FinancialReport]]:
    """Her şirket için point-in-time politikasına uyan tek raporu seç."""
    _validate_as_of(as_of)
    normalized_tickers = tuple({ticker.strip().upper() for ticker in company_tickers if ticker.strip()})
    if not normalized_tickers:
        raise ValueError("company_tickers boş olamaz")

    rank = func.row_number().over(
        partition_by=FinancialReport.company_id,
        order_by=(
            FinancialReport.period_end.desc(),
            FinancialReport.is_consolidated.desc(),
            *_revision_order(),
        ),
    ).label("report_rank")
    ranked_reports = (
        select(
            FinancialReport.id.label("report_id"),
            rank,
        )
        .join(Company, Company.id == FinancialReport.company_id)
        .where(
            Company.ticker.in_(normalized_tickers),
            FinancialReport.period_end <= as_of.date(),
            FinancialReport.available_at <= as_of,
            FinancialReport.published_at <= as_of,
        )
        .subquery()
    )
    return (
        select(FinancialReport)
        .join(ranked_reports, ranked_reports.c.report_id == FinancialReport.id)
        .where(ranked_reports.c.report_rank == 1)
        .order_by(FinancialReport.company_id)
    )


def get_universe_reports_as_of(
    session: Session,
    company_tickers: list[str] | tuple[str, ...],
    as_of: datetime,
) -> tuple[FinancialReport, ...]:
    reports = session.scalars(
        build_universe_reports_as_of_query(
            company_tickers=company_tickers,
            as_of=as_of,
        )
    ).all()
    return tuple(reports)

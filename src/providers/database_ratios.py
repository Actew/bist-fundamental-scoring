"""Read-only PostgreSQL inputs for the existing ratio engine."""
from dataclasses import dataclass
from collections import defaultdict
from datetime import date, datetime
import hashlib
import re

from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from src.models import Company, FinancialReport
from src.datastore_models import DataStoreDailyPrice, DataStoreMonthlyValuation
from src.providers.data import FinancialItemData, FinancialReportData
from src.normalization.financial_items import DEFAULT_MAPPING_PATH, FinancialItemMapper


@dataclass(frozen=True)
class DatabaseRatioInputs:
    reports: tuple[FinancialReportData, ...]
    valuations: tuple[DataStoreMonthlyValuation, ...]
    prices: tuple[DataStoreDailyPrice, ...]
    normalized_item_count: int = 0
    mapping_sha256: str = ""


def filter_database_ratio_inputs(data, *, company_codes, as_of, valuation_date=None):
    """Reuse one read-only database snapshot without leaking later reports/bars."""
    if as_of.tzinfo is None or valuation_date and valuation_date > as_of.date():
        raise ValueError("Invalid as_of or future valuation snapshot")
    codes = set(company_codes)
    reports = tuple(r for r in data.reports if r.company_ticker in codes
                    and r.period_end <= as_of.date() and r.available_at <= as_of and r.published_at <= as_of)
    valuations = tuple(r for r in data.valuations if r.company_code in codes and r.snapshot_date <= as_of.date()
        and (valuation_date is None or r.snapshot_date == valuation_date)
        and (r.available_at is None or r.available_at <= as_of)
        and (r.published_at is None or r.published_at <= as_of))
    prices = tuple(r for r in data.prices if r.company_code in codes and r.session_date <= as_of.date()
        and (r.available_at is None or r.available_at <= as_of)
        and (r.published_at is None or r.published_at <= as_of))
    return DatabaseRatioInputs(reports, valuations, prices, data.normalized_item_count, data.mapping_sha256)


def normalize_stored_items(items, mapper):
    """Reapply current labels to original stored values in original insertion order."""
    counts = defaultdict(int)
    normalized = []
    for item in sorted(items, key=lambda value: getattr(value, "id", 0)):
        mapped = mapper.standard_code(item.statement_type, item.item_name)
        base = mapped or re.sub(r"__\d+$", "", item.item_code)
        counts[item.statement_type, base] += 1
        occurrence = counts[item.statement_type, base]
        code = base if occurrence == 1 else f"{base}__{occurrence}"
        values = {key: getattr(item, key) for key in (
            "statement_type", "item_name", "value", "period_start", "period_end",
            "comparative_value", "comparative_period_start", "comparative_period_end",
            "comparative_basis", "comparative_source_column")}
        normalized.append(FinancialItemData(item_code=code, **values))
    return tuple(normalized)


def report_from_database(row: FinancialReport, ticker: str, mapper=None) -> FinancialReportData:
    return FinancialReportData(
        company_ticker=ticker, year=row.year, period=row.period, period_end=row.period_end,
        version=row.version, published_at=row.published_at, available_at=row.available_at,
        is_consolidated=row.is_consolidated, currency=row.currency, unit_multiplier=row.unit_multiplier,
        source_name=row.source_name, source_report_id=row.source_report_id or "",
        source_url=row.source_url, correction_status=row.correction_status,
        items=normalize_stored_items(row.items, mapper or FinancialItemMapper.from_csv()))


def load_database_ratio_inputs(session, *, company_codes, as_of: datetime,
                               valuation_date: date | None = None) -> DatabaseRatioInputs:
    if as_of.tzinfo is None:
        raise ValueError("as_of must include a timezone")
    if valuation_date and valuation_date > as_of.date():
        raise ValueError("Future valuation snapshot is forbidden")
    reports = session.execute(select(FinancialReport, Company.ticker)
        .join(Company, Company.id == FinancialReport.company_id)
        .options(selectinload(FinancialReport.items))
        .where(Company.ticker.in_(company_codes), FinancialReport.period_end <= as_of.date(),
               FinancialReport.available_at <= as_of, FinancialReport.published_at <= as_of)).all()
    valuations = select(DataStoreMonthlyValuation).where(
        DataStoreMonthlyValuation.company_code.in_(company_codes),
        DataStoreMonthlyValuation.snapshot_date <= as_of.date(),
        or_(DataStoreMonthlyValuation.available_at.is_(None), DataStoreMonthlyValuation.available_at <= as_of),
        or_(DataStoreMonthlyValuation.published_at.is_(None), DataStoreMonthlyValuation.published_at <= as_of))
    if valuation_date:
        valuations = valuations.where(DataStoreMonthlyValuation.snapshot_date == valuation_date)
    prices = select(DataStoreDailyPrice).where(
        DataStoreDailyPrice.company_code.in_(company_codes), DataStoreDailyPrice.session_date <= as_of.date(),
        or_(DataStoreDailyPrice.available_at.is_(None), DataStoreDailyPrice.available_at <= as_of),
        or_(DataStoreDailyPrice.published_at.is_(None), DataStoreDailyPrice.published_at <= as_of))
    mapper = FinancialItemMapper.from_csv()
    normalized_reports = tuple(report_from_database(row, code, mapper) for row, code in reports)
    changed = sum(new.item_code != old.item_code for normalized, (row, _) in zip(normalized_reports, reports)
                  for new, old in zip(normalized.items, sorted(row.items, key=lambda item: item.id)))
    return DatabaseRatioInputs(normalized_reports,
        tuple(session.scalars(valuations)), tuple(session.scalars(prices)), changed,
        hashlib.sha256(DEFAULT_MAPPING_PATH.read_bytes()).hexdigest())

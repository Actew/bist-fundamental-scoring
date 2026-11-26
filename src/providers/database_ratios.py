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
    from src.services.point_in_time import known_reports_as_of
    reports = known_reports_as_of((r for r in data.reports if r.company_ticker in codes), as_of)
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


def serialize_report_metadata(report: FinancialReportData) -> dict:
    """Preserve source revision and verification fields without changing amounts."""
    from src.services.point_in_time import report_known_at
    report_known_at(report)
    if (not all(isinstance(value, str) for value in
                (report.measurement_regime, report.value_origin, report.version_id))
            or not isinstance(report.measurement_evidence, (tuple, list))
            or any(not isinstance(value, str) or not value for value in report.measurement_evidence)):
        raise ValueError('Invalid financial report metadata')
    def stamp(value):
        return value.isoformat() if value is not None else None
    return dict(schema_version=1, measurement_regime=report.measurement_regime,
        measurement_date=stamp(report.measurement_date),
        measurement_evidence=list(report.measurement_evidence),
        value_origin=report.value_origin, version_id=report.version_id,
        source_filing_period_end=stamp(report.source_filing_period_end),
        origin_published_at=stamp(report.origin_published_at), observed_at=stamp(report.observed_at),
        historical_version_certified=report.historical_version_certified)


def _stored_report_metadata(row) -> dict:
    metadata = getattr(row, 'report_metadata', None)
    if metadata == {} or metadata is None:
        # These are the two historical sources present before metadata storage.
        # Other providers must supply their own explicit observation and proof.
        if row.source_name not in {'KAP', 'ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY'}:
            raise ValueError('Missing financial report metadata; reimport the original source')
        return {}
    required = {'schema_version', 'measurement_regime', 'measurement_date', 'measurement_evidence',
        'value_origin', 'version_id', 'source_filing_period_end', 'origin_published_at',
        'observed_at', 'historical_version_certified'}
    if (not isinstance(metadata, dict) or set(metadata) != required
            or type(metadata['schema_version']) is not int or metadata['schema_version'] != 1
            or type(metadata['historical_version_certified']) is not bool
            or not isinstance(metadata['measurement_evidence'], list)
            or any(not isinstance(value, str) or not value for value in metadata['measurement_evidence'])
            or any(not isinstance(metadata[key], str) for key in
                   ('measurement_regime', 'value_origin', 'version_id'))):
        raise ValueError('Invalid stored financial report metadata')
    result = {key: value for key, value in metadata.items() if key != 'schema_version'}
    result['measurement_evidence'] = tuple(result['measurement_evidence'])
    for key in ('measurement_date', 'source_filing_period_end', 'origin_published_at', 'observed_at'):
        value = result[key]
        if value is not None:
            if not isinstance(value, str):
                raise ValueError('Invalid stored financial report metadata date')
            result[key] = (datetime.fromisoformat if key.endswith('_at') else date.fromisoformat)(value)
    return result


def report_from_database(row: FinancialReport, ticker: str, mapper=None) -> FinancialReportData:
    report = FinancialReportData(
        company_ticker=ticker, year=row.year, period=row.period, period_end=row.period_end,
        version=row.version, published_at=row.published_at, available_at=row.available_at,
        is_consolidated=row.is_consolidated, currency=row.currency, unit_multiplier=row.unit_multiplier,
        source_name=row.source_name, source_report_id=row.source_report_id or "",
        source_url=row.source_url, correction_status=row.correction_status,
        items=normalize_stored_items(row.items, mapper or FinancialItemMapper.from_csv()),
        **_stored_report_metadata(row))
    from src.services.point_in_time import report_known_at
    report_known_at(report)
    return report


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

from datetime import date, datetime
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class FinancialItemData:
    statement_type: str
    item_code: str
    item_name: str
    value: Decimal | None
    period_start: date | None = None
    period_end: date | None = None
    comparative_value: Decimal | None = None
    comparative_period_start: date | None = None
    comparative_period_end: date | None = None
    comparative_basis: str = ""
    comparative_source_column: int | None = None


@dataclass(frozen=True)
class FinancialReportData:
    company_ticker: str
    year: int
    period: str
    period_end: date
    version: int
    published_at: datetime
    available_at: datetime
    is_consolidated: bool
    currency: str
    unit_multiplier: int
    source_name: str
    source_report_id: str
    source_url: str | None
    items: tuple[FinancialItemData, ...]
    correction_status: str = ""
    # Explicit evidence for non-KAP adapters / independent test fixtures.
    # KAP reports always use the source-locked measurement review registry.
    measurement_regime: str = "unknown"
    measurement_date: date | None = None
    measurement_evidence: tuple[str, ...] = ()
    # The accounting period stays unchanged when a later filing restates it.
    value_origin: str = "current_period"
    version_id: str = ""
    source_filing_period_end: date | None = None
    origin_published_at: datetime | None = None
    observed_at: datetime | None = None
    historical_version_certified: bool = True

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from types import MappingProxyType
from typing import Iterable, Mapping

from src.providers.data import FinancialReportData
from src.providers.borrowing_notes import resolve_reviewed_borrowings
from src.providers.equity_comparatives import resolve_equity_comparative, resolve_prior_fy_profit
from src.providers.equity_table_reviews import resolve_equity_table_comparative
from src.providers.measurement_basis import guard_ttm_measurement_bases
from src.ratios.results import RatioStatus
from src.ratios.issuer_market import IssuerMarketDataPoint, issuer_valuation_profiles
from src.sectors import SectorCatalog, load_sector_catalog
from src.company_data_rules import fiscal_period,validate_issuer_report_period
from src.services.point_in_time import known_reports_as_of, version_order_key


@dataclass(frozen=True)
class MetricValue:
    code: str
    value: Decimal
    currency: str | None
    period_end: date | None
    available_at: datetime | None
    source_ids: tuple[str, ...]
    basis: str
    flags: tuple[str, ...] = ()
    measurement_checks: tuple[tuple[str, str, str, str], ...] = ()

    def __post_init__(self) -> None:
        normalized_code = self.code.strip().upper()
        if not normalized_code:
            raise ValueError("Metrik kodu boş olamaz")
        if not isinstance(self.value, Decimal) or not self.value.is_finite():
            raise ValueError(f"{normalized_code} değeri sonlu bir Decimal olmalı")
        if self.available_at is not None and self.available_at.tzinfo is None:
            raise ValueError(f"{normalized_code} available_at saat dilimi içermeli")
        currency = self.currency.strip().upper() if self.currency is not None else None
        if currency is not None and len(currency) != 3:
            raise ValueError(f"{normalized_code} para birimi üç harfli olmalı")
        if not self.basis.strip():
            raise ValueError(f"{normalized_code} hesaplama temeli boş olamaz")
        source_ids = tuple(dict.fromkeys(value.strip() for value in self.source_ids))
        if not source_ids or any(not value for value in source_ids):
            raise ValueError(f"{normalized_code} en az bir kaynak kimliği taşımalı")
        object.__setattr__(self, "code", normalized_code)
        object.__setattr__(self, "currency", currency)
        object.__setattr__(self, "source_ids", source_ids)


@dataclass(frozen=True)
class MetricIssue:
    code: str
    status: RatioStatus
    reason: str
    flags: tuple[str, ...] = ()
    source_ids: tuple[str, ...] = ()
    measurement_checks: tuple[tuple[str, str, str, str], ...] = ()

    def __post_init__(self) -> None:
        normalized_code = self.code.strip().upper()
        if not normalized_code or not self.reason.strip():
            raise ValueError("Metrik sorununda kod ve açıklama zorunlu")
        if self.status in {RatioStatus.OK, RatioStatus.NOT_APPLICABLE}:
            raise ValueError("Metrik sorunu OK veya NOT_APPLICABLE olamaz")
        object.__setattr__(self, "code", normalized_code)


@dataclass(frozen=True)
class MarketDataPoint:
    company_code: str
    session_date: date
    available_at: datetime
    raw_close_price: Decimal
    shares_outstanding: Decimal
    currency: str
    source_name: str
    source_url: str | None = None
    price_verified: bool = False
    shares_verified: bool = False
    verification_sources: tuple[str, ...] = ()
    validation_reason: str = "Piyasa girdileri bağımsız tarihsel doğrulamadan geçmedi"

    def __post_init__(self) -> None:
        if self.available_at.tzinfo is None:
            raise ValueError("Piyasa verisi available_at saat dilimi içermeli")
        ticker = self.company_code.strip().upper()
        currency = self.currency.strip().upper()
        price = _decimal(self.raw_close_price)
        shares = _decimal(self.shares_outstanding)
        if not ticker or not self.source_name.strip():
            raise ValueError("Piyasa verisinde şirket ve kaynak adı zorunlu")
        if price <= 0:
            raise ValueError("raw_close_price pozitif olmalı")
        if shares <= 0:
            raise ValueError("shares_outstanding pozitif olmalı")
        if len(currency) != 3:
            raise ValueError("Piyasa verisi para birimi üç harfli olmalı")
        object.__setattr__(self, "company_code", ticker)
        object.__setattr__(self, "currency", currency)
        object.__setattr__(self, "raw_close_price", price)
        object.__setattr__(self, "shares_outstanding", shares)


@dataclass(frozen=True)
class MetricSnapshot:
    company_code: str
    as_of: datetime
    sector_group: str
    profile_code: str
    report_period_end: date | None
    report_available_at: datetime | None
    is_consolidated: bool | None
    metrics: Mapping[str, MetricValue] = field(default_factory=dict)
    issues: Mapping[str, MetricIssue] = field(default_factory=dict)
    flags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.as_of.tzinfo is None:
            raise ValueError("MetricSnapshot as_of saat dilimi içermeli")
        ticker = self.company_code.strip().upper()
        if not ticker or not self.sector_group.strip() or not self.profile_code.strip():
            raise ValueError("Snapshot şirket, sektör ve profil bilgileri zorunlu")
        if self.report_period_end is not None and self.report_period_end > self.as_of.date():
            raise ValueError("Snapshot gelecekteki finansal dönemi kullanamaz")
        if self.report_available_at is not None:
            if self.report_available_at.tzinfo is None:
                raise ValueError("report_available_at saat dilimi içermeli")
            if self.report_available_at > self.as_of:
                raise ValueError("Snapshot gelecekte yayımlanan raporu kullanamaz")

        metrics = {key.strip().upper(): value for key, value in self.metrics.items()}
        issues = {key.strip().upper(): value for key, value in self.issues.items()}
        if any(key != metric.code for key, metric in metrics.items()):
            raise ValueError("Metrik sözlüğü anahtarları MetricValue kodlarıyla eşleşmeli")
        if any(key != issue.code for key, issue in issues.items()):
            raise ValueError("Sorun sözlüğü anahtarları MetricIssue kodlarıyla eşleşmeli")
        overlap = set(metrics) & set(issues)
        if overlap:
            raise ValueError(
                "Bir metrik aynı anda hem değer hem sorun içeremez: "
                + ", ".join(sorted(overlap))
            )
        for metric in metrics.values():
            if metric.period_end is not None and metric.period_end > self.as_of.date():
                raise ValueError(f"{metric.code} gelecekteki döneme ait")
            if metric.available_at is not None and metric.available_at > self.as_of:
                raise ValueError(f"{metric.code} gelecekte erişilebilir")

        object.__setattr__(self, "company_code", ticker)
        object.__setattr__(self, "metrics", MappingProxyType(metrics))
        object.__setattr__(self, "issues", MappingProxyType(issues))
        object.__setattr__(self, "flags", tuple(dict.fromkeys(self.flags)))

    def metric(self, code: str) -> MetricValue | None:
        return self.metrics.get(code.strip().upper())

    def issue(self, code: str) -> MetricIssue | None:
        return self.issues.get(code.strip().upper())

    @property
    def source_report_ids(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(
                source_id
                for metric in self.metrics.values()
                for source_id in metric.source_ids
                if not source_id.startswith("market:")
            )
        )


_POINT_IN_TIME_ITEMS: Mapping[str, tuple[str, ...]] = {
    "CURRENT_ASSETS": ("TOTAL_CURRENT_ASSETS",),
    "CURRENT_LIABILITIES": ("TOTAL_CURRENT_LIABILITIES",),
    "TOTAL_ASSETS": ("TOTAL_ASSETS",),
    "OWNER_EQUITY": ("EQUITY_ATTRIBUTABLE_TO_OWNERS", "TOTAL_EQUITY"),
    "CASH_AND_EQUIVALENTS": ("CASH_AND_CASH_EQUIVALENTS",),
}

_TTM_ITEMS: Mapping[str, tuple[str, ...]] = {
    "REVENUE_TTM": ("REVENUE",),
    "OPERATING_PROFIT_TTM": ("OPERATING_PROFIT",),
    "NET_INCOME_TTM": ("NET_INCOME_ATTRIBUTABLE_TO_OWNERS", "NET_INCOME"),
    "CFO_TTM": ("CASH_FLOW_FROM_OPERATING_ACTIVITIES",),
    "D_AND_A_TTM": ("DEPRECIATION_AND_AMORTIZATION",),
}

_ALL_FINANCIAL_METRICS = frozenset(
    {
        "CURRENT_ASSETS",
        "CURRENT_LIABILITIES",
        "TOTAL_ASSETS",
        "OWNER_EQUITY",
        "AVERAGE_TOTAL_ASSETS",
        "AVERAGE_OWNER_EQUITY",
        "REVENUE_TTM",
        "OPERATING_PROFIT_TTM",
        "NET_INCOME_TTM",
        "CFO_TTM",
        "D_AND_A_TTM",
        "GROSS_FINANCIAL_DEBT",
        "CASH_AND_EQUIVALENTS",
        "NET_DEBT",
        "EBITDA_TTM",
        "REVENUE_TTM_LAG_1Y",
        "NET_INCOME_TTM_LAG_1Y",
        "REVENUE_YTD",
        "REVENUE_YTD_PRIOR",
        "NET_INCOME_YTD",
        "NET_INCOME_YTD_PRIOR",
    }
)


def _decimal(value: Decimal | int | str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Boolean finansal değer olarak kullanılamaz")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError(f"Geçersiz Decimal değeri: {value!r}") from error
    if not result.is_finite():
        raise ValueError("Finansal değer sonlu olmalı")
    return result


def _unique(values: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))


def _add_issue(
    issues: dict[str, MetricIssue],
    code: str,
    status: RatioStatus,
    reason: str,
) -> None:
    issues.setdefault(code, MetricIssue(code=code, status=status, reason=reason))


def _add_market_cap(
    metrics: dict[str, MetricValue],
    issues: dict[str, MetricIssue],
    *,
    ticker: str,
    as_of: datetime,
    market_data: MarketDataPoint | IssuerMarketDataPoint | None,
    max_market_age_days: int,
) -> None:
    if market_data is None:
        _add_issue(
            issues,
            "MARKET_CAP",
            RatioStatus.MISSING_INPUT,
            "Point-in-time piyasa fiyatı ve pay adedi sağlanmadı",
        )
        return
    if market_data.company_code != ticker:
        _add_issue(
            issues,
            "MARKET_CAP",
            RatioStatus.MISSING_INPUT,
            "Piyasa verisi farklı şirkete ait",
        )
        return
    if market_data.available_at > as_of or market_data.session_date > as_of.date():
        _add_issue(
            issues,
            "MARKET_CAP",
            RatioStatus.MISSING_INPUT,
            "Gelecekteki piyasa verisi point-in-time hesaplamada kullanılamaz",
        )
        return
    if as_of.date() - market_data.session_date > timedelta(days=max_market_age_days):
        _add_issue(
            issues,
            "MARKET_CAP",
            RatioStatus.STALE_DATA,
            f"Piyasa verisi {max_market_age_days} günden eski",
        )
        return

    if isinstance(market_data, IssuerMarketDataPoint):
        if market_data.status != RatioStatus.OK:
            _add_issue(issues, 'MARKET_CAP', market_data.status, market_data.validation_reason)
            return
        metrics['MARKET_CAP'] = MetricValue(
            code='MARKET_CAP', value=market_data.market_cap, currency=market_data.currency,
            period_end=market_data.session_date, available_at=market_data.available_at,
            source_ids=market_data.source_ids, basis='sum_of_capital_class_market_values',
        )
        return
    if ticker in issuer_valuation_profiles():
        _add_issue(issues, 'MARKET_CAP', RatioStatus.SCOPE_MISMATCH,
                   'Issuer-wide valuation requires separate prices and quantities for every capital class')
        return
    if not (market_data.price_verified and market_data.shares_verified
            and market_data.verification_sources):
        _add_issue(issues, "MARKET_CAP", RatioStatus.UNVERIFIED_INPUT,
                   market_data.validation_reason)
        return

    market_source = (
        f"market:{market_data.source_name}:{market_data.session_date.isoformat()}"
    )
    metrics["MARKET_CAP"] = MetricValue(
        code="MARKET_CAP",
        value=market_data.raw_close_price * market_data.shares_outstanding,
        currency=market_data.currency,
        period_end=market_data.session_date,
        available_at=market_data.available_at,
        source_ids=(market_source,) + market_data.verification_sources,
        basis="raw_close_times_point_in_time_shares",
    )


_METRIC_ISSUE_PRIORITY = {
    RatioStatus.UNVERIFIED_INPUT: 50,
    RatioStatus.CURRENCY_MISMATCH: 40,
    RatioStatus.SCOPE_MISMATCH: 30,
    RatioStatus.STALE_DATA: 20,
    RatioStatus.MISSING_INPUT: 10,
}


def _add_enterprise_value(
    metrics: dict[str, MetricValue],
    issues: dict[str, MetricIssue],
) -> None:
    market_cap = metrics.get("MARKET_CAP")
    net_debt = metrics.get("NET_DEBT")
    if market_cap is not None and net_debt is not None:
        if market_cap.currency != net_debt.currency:
            _add_issue(
                issues,
                "ENTERPRISE_VALUE",
                RatioStatus.CURRENCY_MISMATCH,
                "Piyasa değeri ve net borç farklı para birimlerinde",
            )
            return
        metrics["ENTERPRISE_VALUE"] = MetricValue(
            code="ENTERPRISE_VALUE",
            value=market_cap.value + net_debt.value,
            currency=market_cap.currency,
            period_end=market_cap.period_end,
            available_at=max(
                value
                for value in (market_cap.available_at, net_debt.available_at)
                if value is not None
            ),
            source_ids=_unique(market_cap.source_ids + net_debt.source_ids),
            basis="market_cap_plus_net_debt",
        )
        return

    input_issues = tuple(
        issue
        for code in ("MARKET_CAP", "NET_DEBT")
        if (issue := issues.get(code)) is not None
    )
    selected = max(
        input_issues,
        key=lambda issue: _METRIC_ISSUE_PRIORITY.get(issue.status, 0),
        default=None,
    )
    _add_issue(
        issues,
        "ENTERPRISE_VALUE",
        selected.status if selected is not None else RatioStatus.MISSING_INPUT,
        "Firma değeri için piyasa değeri ve net borç birlikte gerekli",
    )


def _item_value(
    report: FinancialReportData,
    item_codes: tuple[str, ...],
) -> Decimal | None:
    if report.is_consolidated and item_codes == _POINT_IN_TIME_ITEMS['OWNER_EQUITY']:
        relevant = {'EQUITY_ATTRIBUTABLE_TO_OWNERS', 'TOTAL_EQUITY', 'NONCONTROLLING_INTERESTS'}
        if any('__' in i.item_code and i.item_code.split('__')[0] in relevant for i in report.items):
            return None
        owners = _item_value(report, ('EQUITY_ATTRIBUTABLE_TO_OWNERS',))
        if owners is not None:
            return owners
        total = _item_value(report, ('TOTAL_EQUITY',))
        minority = _item_value(report, ('NONCONTROLLING_INTERESTS',))
        # A blank minority line is not evidence of zero ownership outside the parent.
        if total is None or minority is None:
            return None
        return total - minority
    values = {
        item.item_code: item.value
        for item in report.items
        if item.value is not None and "__" not in item.item_code
    }
    for code in item_codes:
        value = values.get(code)
        if value is not None:
            return value * Decimal(report.unit_multiplier)
    return None


def _comparative_item_value(
    report: FinancialReportData, item_codes: tuple[str, ...],
    *, period_end: date, balance: bool = False,
) -> Decimal | None:
    basis = "same_filing_reported_balance" if balance else "same_filing_reported_comparative"
    if report.is_consolidated and item_codes == _POINT_IN_TIME_ITEMS['OWNER_EQUITY']:
        owners = _comparative_item_value(report, ('EQUITY_ATTRIBUTABLE_TO_OWNERS',),
                                         period_end=period_end, balance=balance)
        if owners is not None:
            return owners
        total = _comparative_item_value(report, ('TOTAL_EQUITY',), period_end=period_end, balance=balance)
        minority = _comparative_item_value(report, ('NONCONTROLLING_INTERESTS',), period_end=period_end, balance=balance)
        return total - minority if total is not None and minority is not None else None
    for code in item_codes:
        matches = [i for i in report.items if i.item_code == code or i.item_code.startswith(code + "__")]
        if len(matches) != 1:
            continue
        item = matches[0]
        if (item.comparative_value is None or item.comparative_basis != basis
                or item.period_end != report.period_end or item.comparative_period_end != period_end):
            continue
        if balance:
            if item.statement_type != "balance_sheet" or item.period_start is not None or item.comparative_period_start is not None:
                continue
        elif (item.statement_type not in {"income_statement", "cash_flow"}
              or item.period_start != fiscal_period(report.company_ticker,report.year,report.period).start
              or item.comparative_period_start != fiscal_period(report.company_ticker,report.year-1,report.period).start):
            continue
        return item.comparative_value * Decimal(report.unit_multiplier)
    return None


def _same_day_previous_year(value: date) -> date:
    try:
        return value.replace(year=value.year - 1)
    except ValueError:
        return value.replace(year=value.year - 1, day=28)


def _select_current_report(
    reports: tuple[FinancialReportData, ...],
    statement_scope_policy: str,
) -> FinancialReportData | None:
    candidates = reports
    if statement_scope_policy in {
        "consolidated_required",
        "consolidated_profitability_parent_solo_valuation",
    }:
        candidates = tuple(report for report in reports if report.is_consolidated)
    return max(
        candidates,
        key=lambda report: (
            report.period_end,
            report.is_consolidated,
            *version_order_key(report),
        ),
        default=None,
    )


def _latest_reports_by_period(
    reports: tuple[FinancialReportData, ...],
    *,
    is_consolidated: bool,
) -> Mapping[date, FinancialReportData]:
    grouped: defaultdict[date, list[FinancialReportData]] = defaultdict(list)
    for report in reports:
        if report.is_consolidated == is_consolidated:
            grouped[report.period_end].append(report)
    return {
        period_end: max(
            candidates,
            key=version_order_key,
        )
        for period_end, candidates in grouped.items()
    }


def make_metric_snapshot(
    *,
    company_code: str,
    as_of: datetime,
    values: Mapping[str, Decimal | int | str],
    currency: str = "TRY",
    metric_currencies: Mapping[str, str | None] | None = None,
    issues: Mapping[str, MetricIssue] | None = None,
    source_report_ids: tuple[str, ...] = ("TEST",),
    sector_catalog: SectorCatalog | None = None,
) -> MetricSnapshot:
    """Saf rasyo testleri ve kontrollü çağrılar için doğrulanmış anlık görüntü üret."""
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")
    sectors = sector_catalog or load_sector_catalog()
    classification = sectors.classification_for(company_code, as_of)
    profile = sectors.profile_for_sector(classification.sector_group)
    currencies = metric_currencies or {}
    metrics = {
        code.strip().upper(): MetricValue(
            code=code.strip().upper(),
            value=_decimal(value),
            currency=currencies.get(code.strip().upper(), currency),
            period_end=as_of.date(),
            available_at=as_of,
            source_ids=source_report_ids,
            basis="provided",
        )
        for code, value in values.items()
    }
    return MetricSnapshot(
        company_code=company_code,
        as_of=as_of,
        sector_group=classification.sector_group,
        profile_code=profile.code,
        report_period_end=as_of.date(),
        report_available_at=as_of,
        is_consolidated=True,
        metrics=metrics,
        issues=issues or {},
    )


def build_metric_snapshot(
    reports: Iterable[FinancialReportData],
    *,
    company_code: str,
    as_of: datetime,
    market_data: MarketDataPoint | IssuerMarketDataPoint | None = None,
    comparable_lag_metrics: Mapping[str, Decimal | int | str] | None = None,
    sector_catalog: SectorCatalog | None = None,
    max_report_age_days: int | None = 200,
    max_market_age_days: int = 7,
) -> MetricSnapshot:
    """KAP raporlarından geleceği görmeyen, gerçek birimlere çevrilmiş metrikler üret."""
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")
    if max_report_age_days is not None and max_report_age_days < 0:
        raise ValueError("max_report_age_days negatif olamaz")
    if max_market_age_days < 0:
        raise ValueError("max_market_age_days negatif olamaz")

    ticker = company_code.strip().upper()
    sectors = sector_catalog or load_sector_catalog()
    classification = sectors.classification_for(ticker, as_of)
    profile = sectors.profile_for_sector(classification.sector_group)
    input_reports = tuple(reports)
    for report in input_reports:
        validate_issuer_report_period(report)
        if report.available_at.tzinfo is None:
            raise ValueError(
                f"{report.source_report_id} available_at saat dilimi içermeli"
            )
        if report.unit_multiplier <= 0:
            raise ValueError(
                f"{report.source_report_id} unit_multiplier pozitif olmalı"
            )

    eligible = tuple(
        report
        for report in known_reports_as_of(input_reports, as_of)
        if report.company_ticker.strip().upper() == ticker
        and report.period_end <= as_of.date()
        and report.available_at <= as_of
    )
    current = _select_current_report(eligible, profile.statement_scope_policy)
    metrics: dict[str, MetricValue] = {}
    issues: dict[str, MetricIssue] = {}

    if current is None:
        for code in _ALL_FINANCIAL_METRICS:
            _add_issue(
                issues,
                code,
                RatioStatus.MISSING_INPUT,
                "as_of anında profil kapsamına uyan yayımlanmış finansal rapor yok",
            )
        _add_market_cap(
            metrics,
            issues,
            ticker=ticker,
            as_of=as_of,
            market_data=market_data,
            max_market_age_days=max_market_age_days,
        )
        _add_enterprise_value(metrics, issues)
        for code in sectors.ratio_catalog.metrics:
            if code not in metrics and code not in issues:
                _add_issue(
                    issues,
                    code,
                    RatioStatus.MISSING_INPUT,
                    f"{code} üretilemedi",
                )
        return MetricSnapshot(
            company_code=ticker,
            as_of=as_of,
            sector_group=classification.sector_group,
            profile_code=profile.code,
            report_period_end=None,
            report_available_at=None,
            is_consolidated=None,
            metrics=metrics,
            issues=issues,
        )

    debt_review = None
    if max_report_age_days is not None and as_of - current.available_at > timedelta(
        days=max_report_age_days
    ):
        for code in _ALL_FINANCIAL_METRICS:
            _add_issue(
                issues,
                code,
                RatioStatus.STALE_DATA,
                f"Son uygun finansal rapor {max_report_age_days} günden eski",
            )
    else:
        reports_by_period = _latest_reports_by_period(
            eligible,
            is_consolidated=current.is_consolidated,
        )

        for metric_code, item_codes in _POINT_IN_TIME_ITEMS.items():
            value = _item_value(current, item_codes)
            if value is None:
                _add_issue(
                    issues,
                    metric_code,
                    RatioStatus.MISSING_INPUT,
                    f"{current.source_report_id} raporunda {item_codes} bulunamadı",
                )
                continue
            metrics[metric_code] = MetricValue(
                code=metric_code,
                value=value,
                currency=current.currency,
                period_end=current.period_end,
                available_at=current.available_at,
                source_ids=(current.source_report_id,),
                basis="point_in_time",
                flags=('OWNER_EQUITY_TOTAL_MINUS_NCI',) if metric_code == 'OWNER_EQUITY'
                    and current.is_consolidated and _item_value(current, ('EQUITY_ATTRIBUTABLE_TO_OWNERS',)) is None else (),
            )

        lag_period_end = _same_day_previous_year(current.period_end)
        lag_report = reports_by_period.get(lag_period_end)
        for average_code, point_code, item_codes in (
            (
                "AVERAGE_TOTAL_ASSETS",
                "TOTAL_ASSETS",
                _POINT_IN_TIME_ITEMS["TOTAL_ASSETS"],
            ),
            (
                "AVERAGE_OWNER_EQUITY",
                "OWNER_EQUITY",
                _POINT_IN_TIME_ITEMS["OWNER_EQUITY"],
            ),
        ):
            current_metric = metrics.get(point_code)
            lag_value = _item_value(lag_report, item_codes) if lag_report else None
            if current_metric is not None:
                comparative = _comparative_item_value(current, item_codes, period_end=lag_period_end, balance=True)
                comparative_sources = (current.source_report_id,)
                if comparative is None and point_code == "OWNER_EQUITY":
                    review = resolve_equity_comparative(current, period_end=lag_period_end)
                    if review is None:
                        review = resolve_equity_table_comparative(current, period_end=lag_period_end)
                    if review is not None and review.value is not None:
                        comparative, comparative_sources = review.value, review.source_ids
                if comparative is not None:
                    metrics[average_code] = MetricValue(
                        code=average_code, value=(current_metric.value + comparative) / Decimal(2),
                        currency=current.currency, period_end=current.period_end,
                        available_at=current.available_at, source_ids=comparative_sources,
                        basis="average_current_and_same_filing_lag_1y",
                    )
                    continue
            if current_metric is None or lag_report is None or lag_value is None:
                _add_issue(
                    issues,
                    average_code,
                    RatioStatus.MISSING_INPUT,
                    f"{average_code} için bir yıl önceki aynı kapsamlı bakiye yok",
                )
                continue
            if lag_report.currency != current.currency:
                _add_issue(
                    issues,
                    average_code,
                    RatioStatus.CURRENCY_MISMATCH,
                    "Ortalama bakiye dönemlerinin para birimleri farklı",
                )
                continue
            metrics[average_code] = MetricValue(
                code=average_code,
                value=(current_metric.value + lag_value) / Decimal(2),
                currency=current.currency,
                period_end=current.period_end,
                available_at=max(current.available_at, lag_report.available_at),
                source_ids=_unique(
                    (current.source_report_id, lag_report.source_report_id)
                ),
                basis="average_current_and_lag_1y",
            )

        for metric_code, item_codes in _TTM_ITEMS.items():
            if current.period == "FY":
                current_value = _item_value(current, item_codes)
                if current_value is None:
                    _add_issue(
                        issues,
                        metric_code,
                        RatioStatus.MISSING_INPUT,
                        f"{current.source_report_id} raporunda {item_codes} bulunamadı",
                    )
                    continue
                metrics[metric_code] = MetricValue(
                    code=metric_code,
                    value=current_value,
                    currency=current.currency,
                    period_end=current.period_end,
                    available_at=current.available_at,
                    source_ids=(current.source_report_id,),
                    basis="fy",
                )
                continue

            previous_fy = reports_by_period.get(fiscal_period(current.company_ticker,current.year-1,'FY').end)
            previous_ytd = reports_by_period.get(lag_period_end)
            if metric_code == "NET_INCOME_TTM" and (
                previous_fy is None or previous_ytd is None or _item_value(previous_ytd, item_codes) is None
            ):
                reviewed_profit = resolve_prior_fy_profit(current)
                prior_ytd = _comparative_item_value(current, item_codes, period_end=lag_period_end)
                current_value = _item_value(current, item_codes)
                if (reviewed_profit is not None and reviewed_profit.value is not None
                        and prior_ytd is not None and current_value is not None):
                    metrics[metric_code] = MetricValue(
                        code=metric_code, value=current_value + reviewed_profit.value - prior_ytd,
                        currency=current.currency, period_end=current.period_end,
                        available_at=current.available_at, source_ids=reviewed_profit.source_ids,
                        basis="ttm_same_filing_prior_fy_profit_from_equity",
                    )
                    continue
            if previous_fy is not None and (previous_ytd is None or _item_value(previous_ytd, item_codes) is None):
                comparative = _comparative_item_value(current, item_codes, period_end=lag_period_end)
                current_value = _item_value(current, item_codes)
                fy_value = _item_value(previous_fy, item_codes)
                if comparative is not None and current_value is not None and fy_value is not None:
                    if previous_fy.currency != current.currency:
                        _add_issue(issues, metric_code, RatioStatus.CURRENCY_MISMATCH,
                                   "TTM bileşenlerinin para birimleri farklı")
                        continue
                    metrics[metric_code] = MetricValue(
                        code=metric_code, value=current_value + fy_value - comparative,
                        currency=current.currency, period_end=current.period_end,
                        available_at=max(current.available_at, previous_fy.available_at),
                        source_ids=_unique((current.source_report_id, previous_fy.source_report_id)),
                        basis="ttm_ytd_plus_previous_fy_minus_same_filing_comparative",
                    )
                    continue
            required_reports = (current, previous_fy, previous_ytd)
            if any(report is None for report in required_reports):
                _add_issue(
                    issues,
                    metric_code,
                    RatioStatus.MISSING_INPUT,
                    f"{metric_code} için cari YTD, önceki FY ve önceki aynı YTD birlikte gerekli",
                )
                continue
            complete_reports = tuple(
                report for report in required_reports if report is not None
            )
            values = tuple(_item_value(report, item_codes) for report in complete_reports)
            if any(value is None for value in values):
                _add_issue(
                    issues,
                    metric_code,
                    RatioStatus.MISSING_INPUT,
                    f"{metric_code} TTM bileşenlerinden en az biri eksik",
                )
                continue
            if len({report.currency for report in complete_reports}) != 1:
                _add_issue(
                    issues,
                    metric_code,
                    RatioStatus.CURRENCY_MISMATCH,
                    f"{metric_code} TTM bileşenlerinin para birimleri farklı",
                )
                continue
            current_value, previous_fy_value, previous_ytd_value = (
                value for value in values if value is not None
            )
            metrics[metric_code] = MetricValue(
                code=metric_code,
                value=current_value + previous_fy_value - previous_ytd_value,
                currency=current.currency,
                period_end=current.period_end,
                available_at=max(report.available_at for report in complete_reports),
                source_ids=_unique(
                    report.source_report_id for report in complete_reports
                ),
                basis="ttm_ytd_plus_previous_fy_minus_previous_ytd",
            )

        debt_components = (
            "SHORT_TERM_BORROWINGS",
            "CURRENT_PORTION_OF_LONG_TERM_BORROWINGS",
            "LONG_TERM_BORROWINGS",
        )
        debt_values = tuple(_item_value(current, (code,)) for code in debt_components)
        debt_review = resolve_reviewed_borrowings(current)
        if debt_review is not None and debt_review.value is not None:
            metrics["GROSS_FINANCIAL_DEBT"] = MetricValue(
                code="GROSS_FINANCIAL_DEBT", value=debt_review.value,
                currency=current.currency, period_end=current.period_end,
                available_at=current.available_at, source_ids=debt_review.source_ids,
                basis="note_reconciled_current_total_plus_noncurrent_total",
            )
        elif debt_review is not None or any(value is None for value in debt_values):
            _add_issue(
                issues,
                "GROSS_FINANCIAL_DEBT",
                RatioStatus.MISSING_INPUT,
                (f"Borç dipnotu doğrulanamadı: {debt_review.error}" if debt_review is not None else
                 "Brüt finansal borcun üç zorunlu bileşeninden en az biri eksik"),
            )
        else:
            metrics["GROSS_FINANCIAL_DEBT"] = MetricValue(
                code="GROSS_FINANCIAL_DEBT",
                value=sum(
                    (value for value in debt_values if value is not None),
                    Decimal(0),
                ),
                currency=current.currency,
                period_end=current.period_end,
                available_at=current.available_at,
                source_ids=(current.source_report_id,),
                basis="sum_financial_borrowings",
            )

        gross_debt = metrics.get("GROSS_FINANCIAL_DEBT")
        cash = metrics.get("CASH_AND_EQUIVALENTS")
        if gross_debt is not None and cash is not None:
            metrics["NET_DEBT"] = MetricValue(
                code="NET_DEBT",
                value=gross_debt.value - cash.value,
                currency=current.currency,
                period_end=current.period_end,
                available_at=current.available_at,
                source_ids=_unique(gross_debt.source_ids + cash.source_ids),
                basis="gross_debt_minus_cash",
            )
        else:
            _add_issue(
                issues,
                "NET_DEBT",
                RatioStatus.MISSING_INPUT,
                "Net borç için brüt finansal borç ve nakit birlikte gerekli",
            )

        operating_profit = metrics.get("OPERATING_PROFIT_TTM")
        depreciation = metrics.get("D_AND_A_TTM")
        if operating_profit is not None and depreciation is not None:
            metrics["EBITDA_TTM"] = MetricValue(
                code="EBITDA_TTM",
                value=operating_profit.value + depreciation.value,
                currency=current.currency,
                period_end=current.period_end,
                available_at=max(
                    value
                    for value in (
                        operating_profit.available_at,
                        depreciation.available_at,
                    )
                    if value is not None
                ),
                source_ids=_unique(
                    operating_profit.source_ids + depreciation.source_ids
                ),
                basis="operating_profit_plus_depreciation",
            )
        else:
            _add_issue(
                issues,
                "EBITDA_TTM",
                RatioStatus.MISSING_INPUT,
                "FAVÖK yaklaşımı için faaliyet kârı ve amortisman birlikte gerekli",
            )

        for prefix, item_codes in (
            ("REVENUE", ("REVENUE",)),
            ("NET_INCOME", ("NET_INCOME_ATTRIBUTABLE_TO_OWNERS",)
             if current.is_consolidated else ("NET_INCOME_ATTRIBUTABLE_TO_OWNERS", "NET_INCOME")),
        ):
            matching = next((item for item_code in item_codes for item in current.items
                             if item.item_code == item_code
                             and item.statement_type == "income_statement"), None)
            valid = (matching is not None and matching.value is not None
                     and matching.comparative_value is not None
                     and matching.period_start == fiscal_period(current.company_ticker,current.year,current.period).start
                     and matching.period_end == current.period_end
                     and matching.comparative_period_start == fiscal_period(current.company_ticker,current.year-1,current.period).start
                     and matching.comparative_period_end == lag_period_end
                     and matching.comparative_basis == "same_filing_reported_comparative")
            for code, is_prior in ((prefix + "_YTD", False), (prefix + "_YTD_PRIOR", True)):
                if not valid:
                    _add_issue(issues, code, RatioStatus.MISSING_INPUT,
                               "Aynı gelir tablosunda doğrulanmış kümülatif cari/önceki yıl dönem çifti yok")
                    continue
                value = matching.comparative_value if is_prior else matching.value
                metrics[code] = MetricValue(
                    code=code, value=value * Decimal(current.unit_multiplier),
                    currency=current.currency,
                    period_end=lag_period_end if is_prior else current.period_end,
                    available_at=current.available_at,
                    source_ids=(current.source_report_id,),
                    basis="same_filing_ytd_yoy",
                )

        comparable_values = comparable_lag_metrics or {}
        for code in ("REVENUE_TTM_LAG_1Y", "NET_INCOME_TTM_LAG_1Y"):
            if code not in comparable_values:
                _add_issue(
                    issues,
                    code,
                    RatioStatus.MISSING_INPUT,
                    "KAP karşılaştırmalı dönem sütunu henüz sağlanmadı",
                )
                continue
            metrics[code] = MetricValue(
                code=code,
                value=_decimal(comparable_values[code]),
                currency=current.currency,
                period_end=lag_period_end,
                available_at=current.available_at,
                source_ids=(current.source_report_id,),
                basis="reported_comparable_lag_1y",
            )

    from src.providers.balance_measurement import guard_average_balances
    guard_average_balances(metrics, issues, eligible, current=current, as_of=as_of)
    guard_ttm_measurement_bases(metrics, issues, eligible,
                                is_consolidated=current.is_consolidated, as_of=as_of)

    _add_market_cap(
        metrics,
        issues,
        ticker=ticker,
        as_of=as_of,
        market_data=market_data,
        max_market_age_days=max_market_age_days,
    )
    _add_enterprise_value(metrics, issues)

    for code in sectors.ratio_catalog.metrics:
        if code not in metrics and code not in issues:
            _add_issue(
                issues,
                code,
                RatioStatus.MISSING_INPUT,
                f"{code} üretilemedi",
            )

    return MetricSnapshot(
        company_code=ticker,
        as_of=as_of,
        sector_group=classification.sector_group,
        profile_code=profile.code,
        report_period_end=current.period_end,
        report_available_at=current.available_at,
        is_consolidated=current.is_consolidated,
        metrics=metrics,
        issues=issues,
        flags=debt_review.flags if debt_review is not None and debt_review.value is not None else (),
    )

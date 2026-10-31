"""Issuer-wide market value from individually priced capital classes."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Iterable
import json
from pathlib import Path
from functools import lru_cache

from src.providers.kap_capital import ISTANBUL
from src.providers.market_prices import DailyPriceBar, select_price_as_of
from src.ratios.results import RatioStatus


@lru_cache(maxsize=1)
def issuer_valuation_profiles() -> dict:
    return json.loads((Path(__file__).resolve().parents[2] / 'config/issuer_valuation_profiles.json').read_text(encoding='utf-8'))


@dataclass(frozen=True)
class ClassCapitalRecord:
    issuer_code: str
    security_code: str
    nominal_capital: Decimal
    quoted_nominal_unit: Decimal
    effective_date: date
    available_at: datetime
    verified_through: date | None
    source_ids: tuple[str, ...]
    capital_verified: bool = False
    unit_verified: bool = False

    def __post_init__(self):
        if self.available_at.tzinfo is None or not self.source_ids or any(not s.strip() for s in self.source_ids):
            raise ValueError('Class capital requires aware publication and sources')
        if any(not x.is_finite() or x <= 0 for x in (self.nominal_capital, self.quoted_nominal_unit)):
            raise ValueError('Class capital and quotation unit must be finite and positive')
        if not self.issuer_code or not self.security_code:
            raise ValueError('Issuer and security identifiers are required')
        if (self.capital_verified or self.unit_verified) and (
                self.verified_through is None or self.verified_through < self.effective_date):
            raise ValueError('Verified class data requires a bounded coverage interval')


@dataclass(frozen=True)
class IssuerClassSet:
    issuer_code: str
    security_codes: tuple[str, ...]
    issuer_nominal_capital: Decimal
    effective_date: date
    available_at: datetime
    verified_through: date | None
    source_ids: tuple[str, ...]
    verified: bool = False

    def __post_init__(self):
        if (not self.security_codes or len(set(self.security_codes)) != len(self.security_codes)
                or not self.source_ids or any(not s.strip() for s in self.source_ids)
                or self.available_at.tzinfo is None):
            raise ValueError('Issuer class set requires unique securities, aware time and sources')
        if not self.issuer_nominal_capital.is_finite() or self.issuer_nominal_capital <= 0:
            raise ValueError('Issuer nominal capital must be positive')
        if self.verified and (self.verified_through is None or self.verified_through < self.effective_date):
            raise ValueError('Verified class membership requires bounded coverage')


@dataclass(frozen=True)
class ClassMarketValue:
    security_code: str
    nominal_capital: Decimal
    quoted_nominal_unit: Decimal
    raw_close: Decimal
    source_ids: tuple[str, ...]

    def __post_init__(self):
        if (not self.source_ids or any(not v.is_finite() or v <= 0
                for v in (self.nominal_capital, self.quoted_nominal_unit, self.raw_close))):
            raise ValueError('Class component requires positive finite values and evidence')

    @property
    def market_value(self) -> Decimal:
        return self.nominal_capital / self.quoted_nominal_unit * self.raw_close


@dataclass(frozen=True)
class IssuerMarketDataPoint:
    company_code: str
    session_date: date
    available_at: datetime
    currency: str
    status: RatioStatus
    validation_reason: str
    components: tuple[ClassMarketValue, ...] = ()
    source_ids: tuple[str, ...] = ()

    def __post_init__(self):
        if self.available_at.tzinfo is None or len(self.currency) != 3:
            raise ValueError('Issuer value requires an aware timestamp and currency')
        if self.status == RatioStatus.OK and (not self.components or not self.source_ids):
            raise ValueError('Calculated issuer value requires components and evidence')
        if len({c.security_code for c in self.components}) != len(self.components):
            raise ValueError('Duplicate capital classes cannot be summed')
        profile = issuer_valuation_profiles().get(self.company_code)
        if (self.status == RatioStatus.OK and profile
                and {c.security_code for c in self.components} != set(profile['capital_securities'])):
            raise ValueError('Issuer value does not include the required capital classes')

    @property
    def market_cap(self) -> Decimal | None:
        return sum((c.market_value for c in self.components), Decimal(0)) if self.status == RatioStatus.OK else None


def build_issuer_market_data_point(
    prices: Iterable[DailyPriceBar], capital_records: Iterable[ClassCapitalRecord],
    class_set: IssuerClassSet, *, as_of: datetime, max_market_age_days: int = 7,
) -> IssuerMarketDataPoint:
    if as_of.tzinfo is None or max_market_age_days < 0:
        raise ValueError('Aware as_of and nonnegative price age are required')
    as_of = as_of.astimezone(ISTANBUL)
    bars = tuple(prices)
    quantities = tuple(capital_records)
    selected_prices = {code: select_price_as_of(bars, company_code=code, as_of=as_of)
                       for code in class_set.security_codes}
    anchor = selected_prices.get(class_set.issuer_code)
    session_date = anchor.session_date if anchor else as_of.date()

    def fail(status, reason):
        return IssuerMarketDataPoint(class_set.issuer_code, session_date, as_of, 'TRY', status, reason)

    profile = issuer_valuation_profiles().get(class_set.issuer_code)
    if profile and set(class_set.security_codes) != set(profile['capital_securities']):
        return fail(RatioStatus.SCOPE_MISMATCH, 'Capital-class membership conflicts with issuer policy')
    if class_set.available_at > as_of or class_set.effective_date > session_date:
        return fail(RatioStatus.MISSING_INPUT, 'Known issuer class set is unavailable at the valuation date')
    missing = [code for code, bar in selected_prices.items() if bar is None]
    if missing:
        return fail(RatioStatus.MISSING_INPUT, 'Missing class prices: ' + ','.join(missing))
    for code, bar in selected_prices.items():
        peers = [b for b in bars if b.company_code == code and b.session_date == bar.session_date
                 and b.available_at == bar.available_at]
        if len({(b.raw_close, b.currency) for b in peers}) > 1:
            return fail(RatioStatus.SCOPE_MISMATCH, 'Conflicting class price versions: ' + code)
    if len({bar.session_date for bar in selected_prices.values()}) != 1:
        return fail(RatioStatus.STALE_DATA, 'Class closing prices do not belong to the same session')
    if as_of.date() - session_date > timedelta(days=max_market_age_days):
        return fail(RatioStatus.STALE_DATA, 'Class prices exceed the configured age limit')
    currencies = {bar.currency for bar in selected_prices.values()}
    if currencies != {'TRY'}:
        return fail(RatioStatus.CURRENCY_MISMATCH, 'Class prices must use the capital currency TRY')
    selected_capital = {}
    for code in class_set.security_codes:
        candidates = [r for r in quantities if r.issuer_code == class_set.issuer_code
                      and r.security_code == code and r.available_at <= as_of and r.effective_date <= session_date]
        if not candidates:
            return fail(RatioStatus.MISSING_INPUT, 'Missing class quantity: ' + code)
        latest = max(candidates, key=lambda r: (r.effective_date, r.available_at))
        peers = [r for r in candidates if (r.effective_date, r.available_at) == (latest.effective_date, latest.available_at)]
        if len({(r.nominal_capital, r.quoted_nominal_unit) for r in peers}) != 1:
            return fail(RatioStatus.SCOPE_MISMATCH, 'Conflicting class quantities: ' + code)
        selected_capital[code] = latest
    if sum(r.nominal_capital for r in selected_capital.values()) != class_set.issuer_nominal_capital:
        return fail(RatioStatus.SCOPE_MISMATCH, 'Class nominal capitals do not reconcile to issuer capital')
    if not (class_set.verified and class_set.verified_through >= session_date
            and all(r.capital_verified and r.unit_verified and r.verified_through >= session_date
                    for r in selected_capital.values())
            and all(b.raw_verified and b.verification_source for b in selected_prices.values())):
        return fail(RatioStatus.UNVERIFIED_INPUT, 'Class set, quantities, quotation units and raw prices all require dated verification')
    components = tuple(ClassMarketValue(code, selected_capital[code].nominal_capital,
                         selected_capital[code].quoted_nominal_unit, selected_prices[code].raw_close,
                         selected_capital[code].source_ids + (selected_prices[code].verification_source,))
                       for code in class_set.security_codes)
    source_ids = tuple(dict.fromkeys(class_set.source_ids + tuple(s for c in components for s in c.source_ids)))
    return IssuerMarketDataPoint(class_set.issuer_code, session_date,
                                max([class_set.available_at] + [r.available_at for r in selected_capital.values()]
                                    + [b.available_at for b in selected_prices.values()]),
                                'TRY', RatioStatus.OK, 'Issuer capital-class market values summed', components, source_ids)


def load_issuer_class_inputs(path: str | Path) -> tuple[tuple[IssuerClassSet, ...], tuple[ClassCapitalRecord, ...]]:
    """Load explicit evidence flags; strings such as 'false' are not booleans."""
    payload = json.loads(Path(path).read_text(encoding='utf-8'))

    def flag(row, name):
        value = row.get(name, False)
        if type(value) is not bool:
            raise ValueError(f'{name} must be a JSON boolean')
        return value

    def through(row):
        return date.fromisoformat(row['verified_through']) if row.get('verified_through') else None

    def amount(row, name):
        if not isinstance(row[name], str):
            raise ValueError(f'{name} must be a decimal string to preserve precision')
        return Decimal(row[name])

    sets = tuple(IssuerClassSet(
        row['issuer_code'], tuple(row['security_codes']), amount(row, 'issuer_nominal_capital'),
        date.fromisoformat(row['effective_date']), datetime.fromisoformat(row['available_at']), through(row),
        tuple(row['source_ids']), flag(row, 'verified')) for row in payload['class_sets'])
    for membership in sets:
        profile = issuer_valuation_profiles().get(membership.issuer_code)
        if profile and set(membership.security_codes) != set(profile['capital_securities']):
            raise ValueError('Class membership conflicts with the issuer valuation policy')
    records = tuple(ClassCapitalRecord(
        row['issuer_code'], row['security_code'], amount(row, 'nominal_capital'), amount(row, 'quoted_nominal_unit'),
        date.fromisoformat(row['effective_date']), datetime.fromisoformat(row['available_at']), through(row),
        tuple(row['source_ids']), flag(row, 'capital_verified'), flag(row, 'unit_verified'))
        for row in payload['capital_records'])
    return sets, records

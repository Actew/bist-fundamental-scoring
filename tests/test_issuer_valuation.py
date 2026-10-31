from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
import unittest

from src.providers.kap_capital import ISTANBUL
from src.providers.market_prices import DailyPriceBar
from src.ratios.issuer_market import ClassCapitalRecord, IssuerClassSet, build_issuer_market_data_point
from src.ratios.metrics import MarketDataPoint, build_metric_snapshot
from src.ratios.results import RatioStatus

DAY = date(2026, 10, 23)
CUTOFF = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL)
KNOWN = datetime(2024, 4, 4, tzinfo=ISTANBUL)


def bar(code, close, *, day=DAY):
    value = Decimal(close)
    return DailyPriceBar(code, day, datetime.combine(day, datetime.min.time().replace(hour=18, minute=10), tzinfo=ISTANBUL),
                         value, value, value, value, value, value, value, value,
                         Decimal(1), Decimal(1), 'TRY', 'synthetic-test-fixture', 'https://example.invalid/price',
                         CUTOFF, True, 'synthetic-price-proof:' + code)


def fixtures():
    amounts = {'ISATR': '1000', 'ISBTR': '29000', 'ISCTR': '24999970000'}
    prices = [bar('ISATR', '5500000'), bar('ISBTR', '473000'), bar('ISCTR', '13.35')]
    quantities = [ClassCapitalRecord('ISCTR', code, Decimal(amount), Decimal(1), date(2025, 10, 23),
                  KNOWN, DAY, ('synthetic-quantity-proof:' + code,), True, True) for code, amount in amounts.items()]
    membership = IssuerClassSet('ISCTR', tuple(amounts), Decimal('25000000000'), date(2025, 10, 23), KNOWN,
                                 DAY, ('synthetic-class-set-proof',), True)
    return prices, quantities, membership


class IssuerValuationTests(unittest.TestCase):
    def test_exact_sum_uses_class_nominal_capital_not_legal_share_count(self):
        prices, quantities, membership = fixtures()
        point = build_issuer_market_data_point(prices, quantities, membership, as_of=CUTOFF)
        self.assertEqual(point.status, RatioStatus.OK)
        # Independent arithmetic: 1000*5,500,000 + 29000*473,000 + 24,999,970,000*13.35.
        self.assertEqual(point.market_cap, Decimal('352966599500.00'))
        self.assertEqual(len(point.components), 3)
        changed_units = [replace(quantities[0], quoted_nominal_unit=Decimal('.01'))] + quantities[1:]
        changed_prices = [bar('ISATR', '55000')] + prices[1:]
        self.assertEqual(build_issuer_market_data_point(changed_prices, changed_units, membership,
                         as_of=CUTOFF).market_cap, point.market_cap)

    def test_issuer_value_reaches_ratio_metric_snapshot_with_provenance(self):
        prices, quantities, membership = fixtures()
        point = build_issuer_market_data_point(prices, quantities, membership, as_of=CUTOFF)
        snapshot = build_metric_snapshot([], company_code='ISCTR', as_of=CUTOFF, market_data=point)
        metric = snapshot.metric('MARKET_CAP')
        self.assertEqual(metric.value, Decimal('352966599500.00'))
        self.assertEqual(metric.basis, 'sum_of_capital_class_market_values')
        self.assertIn('synthetic-price-proof:ISATR', metric.source_ids)

    def test_single_c_price_is_blocked_even_when_legacy_flags_say_verified(self):
        point = MarketDataPoint('ISCTR', DAY, CUTOFF, Decimal('13.35'), Decimal('25000000000'),
                                'TRY', 'test', price_verified=True, shares_verified=True,
                                verification_sources=('test-proof',))
        snapshot = build_metric_snapshot([], company_code='ISCTR', as_of=CUTOFF, market_data=point)
        self.assertIsNone(snapshot.metric('MARKET_CAP'))
        self.assertEqual(snapshot.issue('MARKET_CAP').status, RatioStatus.SCOPE_MISMATCH)

    def test_missing_class_and_old_class_are_not_substituted_or_carried_forward(self):
        prices, quantities, membership = fixtures()
        missing = build_issuer_market_data_point(prices[1:], quantities, membership, as_of=CUTOFF)
        self.assertEqual(missing.status, RatioStatus.MISSING_INPUT)
        old = build_issuer_market_data_point([bar('ISATR', '5500000', day=date(2025, 9, 26))] + prices[1:],
                                             quantities, membership, as_of=CUTOFF)
        self.assertEqual(old.status, RatioStatus.STALE_DATA)
        self.assertIsNone(old.market_cap)

    def test_class_capital_sum_and_class_membership_must_reconcile(self):
        prices, quantities, membership = fixtures()
        for changed in [replace(membership, issuer_nominal_capital=Decimal('25000000001')),
                        replace(membership, security_codes=('ISCTR',))]:
            self.assertEqual(build_issuer_market_data_point(prices, quantities, changed, as_of=CUTOFF).status,
                             RatioStatus.SCOPE_MISMATCH)

    def test_each_verification_gate_and_interval_expiry_blocks_calculation(self):
        prices, quantities, membership = fixtures()
        cases = [([replace(prices[0], raw_verified=False)] + prices[1:], quantities, membership),
                 (prices, [replace(quantities[0], capital_verified=False)] + quantities[1:], membership),
                 (prices, [replace(quantities[0], unit_verified=False)] + quantities[1:], membership),
                 (prices, quantities, replace(membership, verified=False)),
                 (prices, quantities, replace(membership, verified_through=DAY - timedelta(days=1)))]
        for case in cases:
            with self.subTest(case=case):
                point = build_issuer_market_data_point(*case, as_of=CUTOFF)
                self.assertEqual(point.status, RatioStatus.UNVERIFIED_INPUT)
                self.assertIsNone(point.market_cap)

    def test_future_class_quantity_is_not_usable(self):
        prices, quantities, membership = fixtures()
        future = [replace(quantities[0], available_at=CUTOFF + timedelta(seconds=1))] + quantities[1:]
        self.assertEqual(build_issuer_market_data_point(prices, future, membership, as_of=CUTOFF).status,
                         RatioStatus.MISSING_INPUT)

    def test_conflicting_versions_fail_instead_of_selecting_by_input_order(self):
        prices, quantities, membership = fixtures()
        duplicate = replace(quantities[0], nominal_capital=Decimal('1001'))
        self.assertEqual(build_issuer_market_data_point(prices, quantities + [duplicate], membership,
                         as_of=CUTOFF).status, RatioStatus.SCOPE_MISMATCH)
        self.assertEqual(build_issuer_market_data_point(prices + [bar('ISATR', '5500001')], quantities, membership,
                         as_of=CUTOFF).status, RatioStatus.SCOPE_MISMATCH)

    def test_different_currency_and_stale_common_session_are_explicit(self):
        prices, quantities, membership = fixtures()
        wrong_currency = [replace(prices[0], currency='USD')] + prices[1:]
        self.assertEqual(build_issuer_market_data_point(wrong_currency, quantities, membership,
                         as_of=CUTOFF).status, RatioStatus.CURRENCY_MISMATCH)
        old = [bar(p.company_code, str(p.raw_close), day=DAY - timedelta(days=8)) for p in prices]
        self.assertEqual(build_issuer_market_data_point(old, quantities, membership, as_of=CUTOFF).status,
                         RatioStatus.STALE_DATA)

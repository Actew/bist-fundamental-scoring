from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import unittest
from unittest.mock import patch

from src.providers.data import FinancialItemData
from src.providers.equity_comparatives import ReviewedAmount
from src.ratios.metrics import build_metric_snapshot
from tests.test_ratio_metric_snapshots import make_report

AS_OF = datetime(2026, 6, 1, tzinfo=timezone.utc)


def reports():
    current = make_report(period='Q1', period_end=date(2026, 3, 31),
                          available_at=datetime(2026, 5, 1, tzinfo=timezone.utc),
                          unit_multiplier=1000, values={'REVENUE': 100, 'TOTAL_ASSETS': 1000,
                          'EQUITY_ATTRIBUTABLE_TO_OWNERS': 600, 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS': 20})
    current = replace(current, items=tuple(replace(i, statement_type='income_statement',
                      period_start=date(2026, 1, 1), period_end=current.period_end,
                      comparative_value=Decimal(60 if i.item_code == 'REVENUE' else 10),
                      comparative_period_start=date(2025, 1, 1), comparative_period_end=date(2025, 3, 31),
                      comparative_basis='same_filing_reported_comparative')
                      if i.item_code in {'REVENUE', 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS'} else i for i in current.items))
    annual = make_report(period='FY', period_end=date(2025, 12, 31),
                         available_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
                         values={'REVENUE': 200000, 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS': 40000})
    annual = replace(annual, items=tuple(replace(i, statement_type='income_statement',
                     period_start=date(2025,1,1),period_end=annual.period_end) for i in annual.items))
    return current, annual


class ComparativeMetricFallbackTests(unittest.TestCase):
    def snapshot(self, source):
        return build_metric_snapshot(source, company_code='ASELS', as_of=AS_OF)

    def test_ttm_uses_verified_same_filing_prior_ytd_and_scales_each_source_once(self):
        current, annual = reports()
        metric = self.snapshot([current, annual]).metrics['REVENUE_TTM']
        self.assertEqual(metric.value, Decimal(240000))
        self.assertEqual(metric.source_ids[:2], (current.source_report_id, annual.source_report_id))
        self.assertIn('independent-nominal-test-fixture', metric.source_ids)
        self.assertEqual(metric.available_at, current.available_at)

    def test_ttm_rejects_wrong_quarter_start_or_unverified_basis(self):
        current, annual = reports()
        for changes in ({'comparative_period_end': date(2025, 6, 30)},
                        {'comparative_period_start': date(2025, 2, 1)},
                        {'comparative_basis': ''}, {'comparative_value': None}):
            with self.subTest(changes=changes):
                changed = replace(current, items=tuple(replace(i, **changes) for i in current.items))
                self.assertNotIn('REVENUE_TTM', self.snapshot([changed, annual]).metrics)

    def test_no_annualization_or_scope_bridge_when_prior_fy_is_absent(self):
        current, annual = reports()
        for source in ([current], [current, replace(annual, is_consolidated=False)],
                       [current, replace(annual, available_at=datetime(2026, 7, 1, tzinfo=timezone.utc))]):
            self.assertNotIn('REVENUE_TTM', self.snapshot(source).metrics)

    def test_same_filing_comparative_takes_priority_over_original_ytd(self):
        current, annual = reports()
        prior = make_report(period='Q1', period_end=date(2025, 3, 31),
                            available_at=datetime(2025, 5, 1, tzinfo=timezone.utc), values={'REVENUE': 50000})
        metric = self.snapshot([current, annual, prior]).metrics['REVENUE_TTM']
        self.assertEqual(metric.value, Decimal(240000))
        self.assertNotIn(prior.source_report_id, metric.source_ids)

    def test_incomplete_prior_report_can_use_current_comparative(self):
        current, annual = reports()
        prior = make_report(period='Q1', period_end=date(2025, 3, 31),
                            available_at=datetime(2025, 5, 1, tzinfo=timezone.utc), values={'TOTAL_ASSETS': 800000})
        self.assertEqual(self.snapshot([current, annual, prior]).metrics['REVENUE_TTM'].value, Decimal(240000))

    def test_balance_compared_to_december_cannot_substitute_for_previous_march(self):
        current, annual = reports()
        item = next(i for i in current.items if i.item_code == 'TOTAL_ASSETS')
        for end, expected in ((date(2025, 12, 31), None), (date(2025, 3, 31), Decimal(900000))):
            balance = replace(item, statement_type='balance_sheet', period_end=current.period_end,
                              comparative_value=Decimal(800), comparative_period_end=end,
                              comparative_basis='same_filing_reported_balance')
            changed = replace(current, items=tuple(balance if i == item else i for i in current.items))
            metric = self.snapshot([changed, annual]).metrics.get('AVERAGE_TOTAL_ASSETS')
            self.assertEqual(metric.value if metric else None, expected)

    def test_reported_prior_fy_profit_from_equity_only_resolves_net_income(self):
        current, _ = reports()
        with patch('src.ratios.metrics.resolve_prior_fy_profit', return_value=ReviewedAmount(Decimal(40000), ('review-source',))):
            snapshot = self.snapshot([current])
        self.assertEqual(snapshot.metrics['NET_INCOME_TTM'].value, Decimal(50000))
        self.assertNotIn('REVENUE_TTM', snapshot.metrics)
        self.assertNotIn('OPERATING_PROFIT_TTM', snapshot.metrics)

    def test_failed_review_cannot_provide_annual_profit(self):
        current, _ = reports()
        with patch('src.ratios.metrics.resolve_prior_fy_profit', return_value=ReviewedAmount(None, error='hash mismatch')):
            self.assertNotIn('NET_INCOME_TTM', self.snapshot([current]).metrics)

    def test_missing_prior_ytd_prefers_reviewed_same_filing_profit_basis(self):
        current, annual = reports()
        annual = replace(annual, items=tuple(replace(i, value=Decimal(45000))
                         if i.item_code == 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS' else i for i in annual.items))
        with patch('src.ratios.metrics.resolve_prior_fy_profit', return_value=ReviewedAmount(Decimal(40000), ('review-source',))):
            metric = self.snapshot([current, annual]).metrics['NET_INCOME_TTM']
        self.assertEqual(metric.value, Decimal(50000))
        self.assertEqual(metric.basis, 'ttm_same_filing_prior_fy_profit_from_equity')

    def test_currency_mismatch_is_not_resolved_by_comparative(self):
        current, annual = reports()
        snapshot = self.snapshot([current, replace(annual, currency='USD')])
        self.assertNotIn('REVENUE_TTM', snapshot.metrics)
        self.assertEqual(snapshot.issues['REVENUE_TTM'].status.value, 'CURRENCY_MISMATCH')

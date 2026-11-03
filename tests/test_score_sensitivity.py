from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import unittest

from src.providers.data import FinancialItemData, FinancialReportData
from src.ratios.metrics import MetricValue, make_metric_snapshot
from src.services.score_sensitivity import (compare_decisions, normalize_weights,
    perturb_one_weight, transitive_cross_release_metrics, transform_snapshot)

AS_OF = datetime(2026, 8, 23, tzinfo=timezone(timedelta(hours=3)))


class SensitivityTests(unittest.TestCase):
    def snapshot(self):
        base = make_metric_snapshot(company_code='ASELS', as_of=AS_OF,
            values={'OPERATING_PROFIT_TTM': Decimal(80), 'D_AND_A_TTM': Decimal(20),
                    'EBITDA_TTM': Decimal(100), 'NET_INCOME_TTM': Decimal(50)},
            source_report_ids=('10',))
        metrics = dict(base.metrics)
        for code in ('OPERATING_PROFIT_TTM', 'D_AND_A_TTM', 'NET_INCOME_TTM'):
            metrics[code] = replace(metrics[code], basis='ttm_ytd_plus_previous_fy_minus_previous_ytd')
        metrics['EBITDA_TTM'] = replace(metrics['EBITDA_TTM'], basis='operating_profit_plus_depreciation')
        return replace(base, metrics=metrics)

    def test_one_weight_perturbation_has_requested_target_and_preserves_other_proportions(self):
        weights = {'a': Decimal('.2'), 'b': Decimal('.3'), 'c': Decimal('.5')}
        result = perturb_one_weight(weights, 'a', Decimal('1.25'))
        self.assertEqual(result['a'], Decimal('.25'))
        self.assertEqual(result['b']/result['c'], Decimal('.6'))
        self.assertEqual(sum(result.values()), 1)
        self.assertEqual(sum(normalize_weights({'a': Decimal(1), 'b': Decimal(1), 'c': Decimal(1)}).values()), 1)

    def test_strict_ttm_traverses_ebitda_children_and_never_mutates_baseline(self):
        snapshot = self.snapshot()
        self.assertEqual(transitive_cross_release_metrics(snapshot, ('EBITDA_TTM',)),
                         ('D_AND_A_TTM', 'OPERATING_PROFIT_TTM'))
        strict = transform_snapshot(snapshot, 'strict_cross_release_ttm')
        self.assertNotIn('EBITDA_TTM', strict.metrics)
        self.assertIn('EBITDA_TTM', strict.issues)
        self.assertEqual(snapshot.metrics['EBITDA_TTM'].value, 100)
        annual = replace(snapshot, metrics={c: replace(m, basis='fy') if c != 'EBITDA_TTM' else m
                                           for c, m in snapshot.metrics.items()})
        self.assertEqual(transform_snapshot(annual, 'strict_cross_release_ttm').metrics['EBITDA_TTM'].value, 100)

    def test_approximation_policy_and_stress_do_not_rescue_negative_denominator(self):
        original = self.snapshot()
        for selected, expected in [(True, Decimal(80)), (False, Decimal(120))]:
            stressed = transform_snapshot(original, 'ebitda_adverse_top5', selected=selected)
            self.assertEqual(stressed.metrics['EBITDA_TTM'].value, expected)
        strict = transform_snapshot(original, 'strict_approximate_ebitda')
        self.assertNotIn('EBITDA_TTM', strict.metrics)
        negative = replace(original, metrics={**original.metrics,
                            'EBITDA_TTM': replace(original.metrics['EBITDA_TTM'], value=Decimal(-10))})
        self.assertLess(transform_snapshot(negative, 'ebitda_uniform_up20').metrics['EBITDA_TTM'].value, 0)

    def test_comparative_priority_respects_units_publication_and_scope(self):
        pub = AS_OF - timedelta(days=10)
        item = FinancialItemData('income_statement', 'OPERATING_PROFIT', 'profit', Decimal(40),
            date(2026, 1, 1), date(2026, 6, 30), Decimal(30), date(2025, 1, 1), date(2025, 6, 30),
            'same_filing_reported_comparative', 3)
        current = FinancialReportData('ASELS', 2026, 'H1', date(2026, 6, 30), 1, pub, pub,
                                     True, 'TRY', 1000, 'KAP', '10', 'https://kap.org.tr/10', (item,))
        fy = replace(current, year=2025, period='FY', period_end=date(2025, 12, 31),
                     published_at=pub-timedelta(days=100), available_at=pub-timedelta(days=100),
                     unit_multiplier=1, source_report_id='9', items=(replace(item, value=Decimal(90000)),))
        snapshot = replace(self.snapshot(), report_period_end=current.period_end, report_available_at=pub)
        candidate = transform_snapshot(snapshot, 'comparative_priority', reports=(current, fy))
        self.assertEqual(candidate.metrics['OPERATING_PROFIT_TTM'].value, Decimal(100000))
        self.assertEqual(candidate.metrics['OPERATING_PROFIT_TTM'].source_ids, ('10', '9'))
        for bad in (replace(fy, available_at=AS_OF+timedelta(days=1)),
                    replace(fy, currency='USD'), replace(fy, is_consolidated=False)):
            unchanged = transform_snapshot(snapshot, 'comparative_priority', reports=(current, bad))
            self.assertEqual(unchanged.metrics['OPERATING_PROFIT_TTM'].value, 80)
        wrong_pair = replace(current, items=(replace(item, comparative_period_end=date(2025, 3, 31)),))
        self.assertEqual(transform_snapshot(snapshot, 'comparative_priority', reports=(wrong_pair, fy))
                         .metrics['OPERATING_PROFIT_TTM'].value, 80)
        owner = replace(item, item_code='NET_INCOME_ATTRIBUTABLE_TO_OWNERS', comparative_value=None)
        total = replace(item, item_code='NET_INCOME')
        owner_current = replace(current, items=(owner, total))
        owner_fy = replace(fy, items=(replace(owner, value=Decimal(90000)),
                                    replace(total, value=Decimal(95000))))
        self.assertEqual(transform_snapshot(snapshot, 'comparative_priority',
            reports=(owner_current, owner_fy)).metrics['NET_INCOME_TTM'].value, 50)

    def test_comparison_separates_selection_change_from_eligibility_change_and_handles_ties(self):
        def row(c, score, rank, selected, status='ELIGIBLE'):
            return dict(company_code=c, score=score, rank=rank, selected=selected, status=status)
        baseline = [row('A', Decimal(90), 1, True), row('B', Decimal(80), 2, False)]
        scenario = [row('A', None, None, False, 'EXCLUDED'), row('B', Decimal(80), 1, True)]
        result = compare_decisions(baseline, scenario)
        self.assertEqual(result['top5_overlap'], 0)
        self.assertEqual(result['eligibility_lost'], 1)
        self.assertEqual(result['fixed_common_top5_overlap'], 1)
        self.assertIsNone(result['spearman_common'])
        ties = [row('A', Decimal(50), 1, True), row('B', Decimal(50), 2, False)]
        self.assertIsNone(compare_decisions(ties, ties)['spearman_common'])

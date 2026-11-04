from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal as D
import unittest
from unittest.mock import patch

from src.providers.materiality import load_policy, compare_amounts, WARNING
from src.providers.cash_flow_evidence import corroborate_depreciation
from src.providers.measurement_basis import MeasurementBasis, guard_ttm_measurement_bases
from src.ratios.metrics import MetricValue
from tests.test_ratio_metric_snapshots import make_report


class MaterialityTests(unittest.TestCase):
    def test_both_absolute_and_relative_limits_are_required(self):
        self.assertIsNone(compare_amounts(D('100000000000'),D('99999899999')))
        self.assertIsNone(compare_amounts(D('1000000'),D('999980')))
        self.assertEqual(compare_amounts(D('10000000000'),D('9999900000'))['status'],'ACCEPTED_WITH_WARNING')
        self.assertIsNone(compare_amounts(D('10000000000'),D('9999899999')))

    def test_limits_are_applied_after_unit_scaling_and_preserve_inputs(self):
        first,second=D('10000000'),D('9999900')
        self.assertEqual(compare_amounts(first,second,unit_multiplier=1000)['difference_try'],'100000')
        self.assertIsNone(compare_amounts(first,second-D(1),unit_multiplier=1000))
        self.assertEqual((first,second),(D('10000000'),D('9999900')))

    def test_zero_sign_change_nonfinite_and_strict_policy(self):
        self.assertEqual(compare_amounts(D(0),D(0))['status'],'EXACT')
        self.assertIsNone(compare_amounts(D(0),D('0.000001')))
        self.assertIsNone(compare_amounts(D(1),D(-1)))
        with self.assertRaises(ValueError):compare_amounts(D('NaN'),D(1))
        strict=replace(load_policy(),enabled=False)
        self.assertIsNone(compare_amounts(D('5584589446'),D('5584589464'),policy=strict))

    def test_small_published_pair_difference_warns_without_replacing_cash_value(self):
        report=make_report(company_code='PGSUS',period='Q2',period_end=date(2025,6,30),
            available_at=datetime(2025,8,13,tzinfo=timezone.utc),values={'DEPRECIATION_AND_AMORTIZATION':'8118538537'})
        report=replace(report,items=(replace(report.items[0],statement_type='cash_flow',period_start=date(2025,1,1),
            period_end=report.period_end,comparative_value=D('5584589446'),comparative_period_start=date(2024,1,1),
            comparative_period_end=date(2024,6,30)),))
        text=('Niteliklerine göre giderler\n1 Ocak- 1 Ocak-\n30 Haziran 2025 30 Haziran 2024\n'
              'Amortisman ve itfa payı giderleri 8.118.538.537 5.584.589.464')
        proof=corroborate_depreciation(report,[dict(page=28,text=text)])
        self.assertEqual(proof['warnings'],[WARNING])
        self.assertEqual(proof['prior'],'5584589446')
        self.assertEqual(proof['proof']['pair_checks'][1]['difference_try'],'18')
        self.assertEqual(report.items[0].comparative_value,D('5584589446'))
        for bad in (text.replace('Niteliklerine göre giderler','Satışların maliyeti'),
                    text.replace('payı giderleri','payı ve değer düşüklüğü giderleri'),
                    text.replace('30 Haziran 2024','31 Mart 2024'),
                    text.replace('5.584.589.464','5.584.789.446')):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                corroborate_depreciation(report,[dict(page=28,text=bad)])

    def test_warning_survives_ttm_and_derived_ebitda_from_either_source(self):
        cutoff=datetime(2026,6,1,tzinfo=timezone.utc)
        current=make_report(period='Q1',period_end=date(2026,3,31),available_at=datetime(2026,5,1,tzinfo=timezone.utc),
                            values={'OPERATING_PROFIT':20,'DEPRECIATION_AND_AMORTIZATION':100})
        current=replace(current,items=tuple(replace(i,statement_type='cash_flow' if i.item_code.startswith('DEPRECIATION') else 'income_statement',
            period_start=date(2026,1,1),period_end=current.period_end,comparative_value=D(50) if i.item_code.startswith('DEPRECIATION') else D(10),
            comparative_period_start=date(2025,1,1),comparative_period_end=date(2025,3,31),comparative_basis='same_filing_reported_comparative') for i in current.items))
        fy=make_report(period='FY',period_end=date(2025,12,31),available_at=datetime(2026,3,1,tzinfo=timezone.utc),
                       values={'OPERATING_PROFIT':30,'DEPRECIATION_AND_AMORTIZATION':200})
        fy=replace(fy,items=tuple(replace(i,statement_type='cash_flow' if i.item_code.startswith('DEPRECIATION') else 'income_statement') for i in fy.items))
        for warned in (current,fy):
            metrics={c:MetricValue(c,D(v),'TRY',current.period_end,current.available_at,
                (current.source_report_id,fy.source_report_id),'ttm_ytd_plus_previous_fy_minus_same_filing_comparative')
                for c,v in [('OPERATING_PROFIT_TTM',40),('D_AND_A_TTM',250)]}
            metrics['EBITDA_TTM']=replace(metrics['D_AND_A_TTM'],code='EBITDA_TTM',basis='sum',value=D(290))
            def resolve(r):return MeasurementBasis('translated_historical',source_ids=('fixture',),
                allowed_metrics=('OPERATING_PROFIT_TTM','D_AND_A_TTM'),functional_currency='EUR',
                depreciation_method='same_filing_expense_reconciliation',depreciation_warning_flags=(WARNING,) if r==warned else ())
            with patch('src.providers.measurement_basis.resolve_measurement_basis',side_effect=resolve):
                guard_ttm_measurement_bases(metrics,{},[current,fy],is_consolidated=True,as_of=cutoff)
            self.assertIn(WARNING,metrics['D_AND_A_TTM'].flags)
            self.assertIn(WARNING,metrics['EBITDA_TTM'].flags)
            self.assertNotIn(WARNING,metrics['OPERATING_PROFIT_TTM'].flags)
            self.assertEqual(metrics['EBITDA_TTM'].value,D(290))


if __name__=='__main__':unittest.main()

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import unittest

from src.providers.cash_flow_evidence import cash_bridge, corroborate_depreciation
from src.providers.data import FinancialItemData
from src.providers.fx_measurement import cash_policy, policy_continuity
from tests.test_ratio_metric_snapshots import make_report


class CashEvidenceTests(unittest.TestCase):
    def report(self,company='PGSUS'):
        r=make_report(company_code=company,period='Q2',period_end=date(2026,6,30),
                      available_at=datetime(2026,8,1,tzinfo=timezone.utc),values={'DEPRECIATION_AND_AMORTIZATION':100})
        item=replace(r.items[0],statement_type='cash_flow',period_start=date(2026,1,1),period_end=r.period_end,
            comparative_value=Decimal(80),comparative_period_start=date(2025,1,1),comparative_period_end=date(2025,6,30))
        return replace(r,items=(item,))

    def test_expense_current_and_comparative_must_both_match(self):
        text=('Niteliklerine göre giderler\n1 Ocak- 1 Ocak- 1 Nisan- 1 Nisan-\n'
              '30 Haziran 2026 30 Haziran 2025 30 Haziran 2026 30 Haziran 2025\n'
              'Amortisman ve itfa payı giderleri 100 80 40 30')
        proof=corroborate_depreciation(self.report(),[dict(page=4,text=text)])
        self.assertEqual((proof['current'],proof['prior']),('100','80'))
        for bad in (text.replace('100 80','100 81'),text.replace('payı giderleri','payı ve değer düşüklüğü giderleri'),text.replace('1 Ocak','1 Nisan')):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                corroborate_depreciation(self.report(),[dict(page=4,text=bad)])

    def test_interleaved_quarter_columns_are_not_treated_as_prior_ytd(self):
        text=('Niteliklerine göre giderler\n1 Ocak- 1 Nisan- 1 Ocak- 1 Nisan-\n'
              '30 Haziran 2026 30 Haziran 2026 30 Haziran 2025 30 Haziran 2025\n'
              'Amortisman ve itfa payı 100 40 80 30')
        proof=corroborate_depreciation(self.report('THYAO'),[dict(page=5,text=text)])
        self.assertEqual(proof['proof']['prior_column'],2)

    def test_depreciation_and_rou_components_must_sum_in_both_columns(self):
        text=('1 Ocak- 1 Ocak-\n30 Haziran 2026 30 Haziran 2025\n'
              'Amortisman ve itfa giderleri (-) (96) (75)\n'
              'Kullanım hakkı varlıkları itfa payı (-) (4) (5)')
        proof=corroborate_depreciation(self.report('EREGL'),[dict(page=7,text=text)])
        self.assertEqual(proof['proof']['label'],'sum_of_expense_and_rou_rows')
        with self.assertRaises(ValueError):
            corroborate_depreciation(self.report('EREGL'),[dict(page=7,text=text.replace('(5)','(6)'))])

    def test_expense_note_grand_total_requires_two_subtotals_to_reconcile(self):
        text=('Niteliklerine göre giderler\nAmortisman ile itfa ve tükenme payları\n'
              '1 Ocak- 1 Ocak-\n30 Haziran 2026 30 Haziran 2025\n'
              '90 70\nİtfa ve tükenme payları\n10 10\n100 80\nPersonel giderlerinin detayı')
        self.assertEqual(corroborate_depreciation(self.report('ENKAI'),[dict(page=9,text=text)])['current'],'100')
        with self.assertRaises(ValueError):
            corroborate_depreciation(self.report('ENKAI'),[dict(page=9,text=text.replace('90 70','90 69'))])

    def bridge_report(self):
        report=self.report()
        specs=[('OPEN','DÖNEM BAŞI NAKİT VE NAKİT BENZERLERİ',100,80),
            ('ENDING_CASH_AND_CASH_EQUIVALENTS','DÖNEM SONU NAKİT VE NAKİT BENZERLERİ',116,91),
            ('CASH_FLOW_FROM_OPERATING_ACTIVITIES','Faaliyet nakdi',30,20),
            ('CASH_FLOW_FROM_INVESTING_ACTIVITIES','Yatırım nakdi',-10,-5),
            ('CASH_FLOW_FROM_FINANCING_ACTIVITIES','Finansman nakdi',-5,-5),
            ('FX','Yabancı Para Çevrim Farklarının Nakit ve Nakit Benzerleri Üzerindeki Etkisi',2,1),
            ('INFLATION','ENFLASYON ETKİSİ',-1,0)]
        return replace(report,items=tuple(replace(report.items[0],item_code=c,item_name=n,value=Decimal(v),comparative_value=Decimal(p))
                                          for c,n,v,p in specs))

    def test_cash_bridge_separates_fx_and_inflation_and_does_not_impute_a_plug(self):
        report=self.bridge_report()
        self.assertEqual([c['residual'] for c in cash_bridge(report)],['0','0'])
        for bad in (replace(report,items=report.items[:-1]),
                    replace(report,items=tuple(i for i in report.items if i.item_code!='FX')),
                    replace(report,items=(replace(report.items[0],value=Decimal(101)),)+report.items[1:]),
                    replace(report,items=(replace(report.items[0],comparative_period_end=date(2024,6,30)),)+report.items[1:])):
            with self.subTest(bad=bad.items[0]),self.assertRaises(ValueError):cash_bridge(bad)

    def test_cash_policies_do_not_claim_a_specific_unpublished_rate(self):
        self.assertEqual(cash_policy('Nakit akış tablosu öncelikle ABD Doları finansal tabloları kullanılarak hazırlanmış, sonra ilgili kurlar kullanılarak TL’ye dönülmüştür.'),
                         'functional_currency_then_reported_try')
        self.assertEqual(cash_policy('Nakit akış tablosunun fonksiyonel para biriminden sunum para birimine çevriminden kaynaklanan farklar nakit akış tablosunda çevrim farkı olarak gösterilmektedir.'),
                         'functional_to_presentation_separate_fx')
        self.assertFalse(cash_policy('Gelir ve giderler ortalama kurla TL’ye çevrilmiştir.'))

    def test_cash_inheritance_requires_dated_consistency_and_rejects_conflicting_years(self):
        text=('31 Aralık 2025 tarihinde sona eren yıla ait konsolide finansal tabloların hazırlanması sırasında uygulanan '
              'muhasebe politikalarıyla tutarlı olan muhasebe politikalarının uygulanması suretiyle hazırlanmıştır.')
        self.assertEqual(policy_continuity([dict(page=8,text=text)],date(2025,12,31))['pages'],[8])
        for bad in (text.replace('2025','2024'),'Önceki yılın finansal tablolarıyla birlikte okuyunuz.',
            text+' 31 Aralık 2026 muhasebe politikalarıyla aynıdır.'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                policy_continuity([dict(page=8,text=bad)],date(2025,12,31))


if __name__=='__main__':unittest.main()

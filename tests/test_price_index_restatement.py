from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.research.collect_financial_notes import choose_attachment
from src.providers.data import FinancialItemData
from src.providers.measurement_basis import MeasurementBasis
from src.providers.measurement_basis import guard_ttm_measurement_bases
from src.providers.price_index import extract_cpi_table, resolve_price_index_ratio
from src.providers.ttm_restatement import reconstruct_ttm
from src.ratios.metrics import MetricValue
from tests.test_ratio_metric_snapshots import make_report

TABLE = '''TMS 29 Türkiye İstatistik Kurumu TÜİK Tüketici Fiyat Endeksi
31 Mart 2026 150,00 1,00000 %200
31 Aralık 2025 100,00 1,50000 %180
31 Mart 2025 80,00 1,87500 %170'''
CUT = datetime(2026, 6, 1, tzinfo=timezone.utc)


class CpiTableTests(unittest.TestCase):
    def test_percent_column_order_does_not_become_a_conversion_factor(self):
        first = extract_cpi_table(TABLE, date(2026, 3, 31))
        reordered = TABLE.replace('1,00000 %200', '200% 1,00000').replace('1,50000 %180', '180% 1,50000')
        second = extract_cpi_table(reordered, date(2026, 3, 31))
        self.assertEqual(first['status'], 'VERIFIED')
        self.assertEqual(first['observations'], second['observations'])
        spaced = extract_cpi_table(TABLE.replace('%', '% '), date(2026,3,31))
        self.assertEqual(first, spaced)

    def test_explicit_unmarked_percent_header_and_split_month_letters(self):
        text=('TÜİK Tüketici Fiyat Endeksi\nYıl sonu Endeks Endeks (%) Düzeltme katsayısı\n'
              '2024 100,00 44,38 1,50000\n2025 150,00 30,89 1,00000')
        self.assertEqual(extract_cpi_table(text,date(2025,12,31))['status'],'VERIFIED')
        horizontal=('TÜİK Tüketici Fiyat Endeksi\n31 Mart 2026 31 Aral ık 2025 31 Mart 2025\n'
              'Yıllık Endeks 150,00 100,00 80,00\nDüzeltme katsayısı 1,00000 1,50000 1,87500')
        self.assertEqual(extract_cpi_table(horizontal,date(2026,3,31))['status'],'VERIFIED')

    def test_current_coefficient_must_equal_one_and_rejected_table_is_not_repaired(self):
        bad = extract_cpi_table(TABLE.replace('1,00000', '1,07010'), date(2026, 3, 31))
        self.assertEqual(bad['status'], 'REJECTED')
        # Published five-decimal factors must reconcile at their displayed precision;
        # silently treating an appended zero as four-decimal precision is unsafe.
        inconsistent=('TÜİK Tüketici Fiyat Endeksi\n30 Haziran 2026 4.137,88 1,00000\n'
                      '31 Aralık 2025 3.513,87 1,17760')
        self.assertEqual(extract_cpi_table(inconsistent,date(2026,6,30))['status'],'REJECTED')

    def test_source_rounding_intervals_accept_consistent_rounded_factor(self):
        text = TABLE.replace('150,00', '129,99').replace('100,00', '110,39').replace('80,00', '98,40')
        text = text.replace('1,50000', '1,17758').replace('1,87500', '1,32109')
        self.assertEqual(extract_cpi_table(text, date(2026, 3, 31))['status'], 'VERIFIED')

    def test_two_level_year_month_table_is_accepted_without_inventing_coefficients(self):
        text = 'TÜİK Tüketici Fiyat Endeksi\n2024 2.000,00\n2025/06 3.000,00'
        table = extract_cpi_table(text, date(2025, 6, 30))
        self.assertEqual(table['status'], 'VERIFIED')
        self.assertEqual(table['observations'][0]['factor_token'], '')

    def test_horizontal_table_keeps_column_dates_bound_to_their_own_levels(self):
        text=('TÜİK Tüketici Fiyat Endeksi\n31 Mart 2026 31 Aralık 2025 31 Mart 2025\n'
              'Yıllık Endeks 150,00 100,00 80,00\nDüzeltme katsayısı 1,00000 1,50000 1,87500')
        actual=extract_cpi_table(text,date(2026,3,31))
        self.assertEqual(actual,extract_cpi_table(TABLE,date(2026,3,31)))

    def test_future_rows_and_non_cpi_tables_cannot_supply_indices(self):
        self.assertEqual(extract_cpi_table(TABLE+'\n31 Aralık 2027 999,00 1,0000', date(2026,3,31))['status'], 'REJECTED')
        self.assertIsNone(extract_cpi_table(TABLE.replace('Tüketici Fiyat', 'Üretici Fiyat'), date(2026,3,31)))
        ambiguous=TABLE.replace('150,00','1.500').replace('100,00','1.000')
        self.assertIsNone(extract_cpi_table(ambiguous,date(2026,3,31)))

    def test_duplicate_attachment_is_not_a_second_document_and_true_ambiguity_stops(self):
        link = dict(url='https://kap.org.tr/pdf/a', label='Konsolide finansal rapor.pdf')
        self.assertEqual(choose_attachment([link, link], 'consolidated'), link)
        english=dict(link,url='https://kap.org.tr/pdf/english',label='Report ENG 31.12.2025.pdf')
        self.assertEqual(choose_attachment([link,english], 'consolidated'),link)
        self.assertEqual(choose_attachment([link,dict(english,label='Rapor İng 2025.pdf')], 'consolidated'),link)
        self.assertEqual(choose_attachment([link,dict(english,label='Rapor İNGİLİZCE 2025.pdf')], 'consolidated'),link)
        self.assertEqual(choose_attachment([link,dict(english,label='Rapor (İngilizce).pdf')], 'consolidated'),link)
        tl=dict(link,label='Konsolide TR TL.pdf')
        usd=dict(english,label='Konsolide TR USD.pdf')
        self.assertEqual(choose_attachment([tl,usd], 'consolidated','TRY'),tl)
        with self.assertRaises(ValueError):
            choose_attachment([link, dict(link, url='https://kap.org.tr/pdf/b')], 'consolidated')


class RestatementMathTests(unittest.TestCase):
    def setUp(self):
        current = make_report(period='Q1', period_end=date(2026,3,31),
            available_at=datetime(2026,5,1,tzinfo=timezone.utc), unit_multiplier=1000, values={'REVENUE':100})
        item = replace(current.items[0], statement_type='income_statement', period_start=date(2026,1,1),
            period_end=date(2026,3,31), comparative_value=Decimal(50), comparative_period_start=date(2025,1,1),
            comparative_period_end=date(2025,3,31), comparative_basis='same_filing_reported_comparative')
        self.current = replace(current, items=(item,))
        self.fy = make_report(period='FY', period_end=date(2025,12,31),
            available_at=datetime(2026,3,1,tzinfo=timezone.utc), values={'REVENUE':200000})
        self.fy = replace(self.fy,items=(replace(self.fy.items[0],statement_type='income_statement'),))
        self.metric = MetricValue('REVENUE_TTM', Decimal(250000), 'TRY', date(2026,3,31),
            self.current.available_at, (self.current.source_report_id,self.fy.source_report_id),
            'ttm_ytd_plus_previous_fy_minus_same_filing_comparative')

    def resolve(self, report):
        return MeasurementBasis('restated', report.period_end, ('fixture-source',))

    def index(self, *args, **kwargs):
        return Decimal('1.5'), ('cpi-fixture',), (('cpi-fixture','price_index','2026-03-31',
            json.dumps(dict(published_at='2026-05-10T00:00:00+00:00'))),)

    def calculate(self, source=None, **kwargs):
        return reconstruct_ttm(self.metric, source or [self.current,self.fy], as_of=CUT,
            resolver=self.resolve, index_resolver=kwargs.get('index_resolver', self.index))

    def test_only_old_fy_is_rebased_and_each_source_scale_is_applied_once(self):
        result = self.calculate()
        # Current 100000 + FY 200000*1.5 - already-current-basis comparative 50000.
        self.assertEqual(result.value, Decimal(350000))
        self.assertEqual(result.available_at, datetime(2026,5,10,tzinfo=timezone.utc))
        self.assertIn('TTM_BASIS_REBASED', result.flags)
        self.assertEqual(self.metric.value, Decimal(250000))

    def test_matching_nominal_regime_cannot_bypass_invalid_kap_reconstruction(self):
        reports=[replace(r,source_name='KAP') for r in (self.current,self.fy)]
        # Different statement definitions must not regain the old unchecked TTM.
        reports[1]=replace(reports[1],items=(replace(reports[1].items[0],statement_type='cash_flow'),))
        metrics={self.metric.code:self.metric};issues={}
        with patch('src.providers.measurement_basis.resolve_measurement_basis',
                   return_value=MeasurementBasis('nominal',source_ids=('fixture-proof',))):
            guard_ttm_measurement_bases(metrics,issues,reports,is_consolidated=True,as_of=CUT)
        self.assertNotIn(self.metric.code,metrics)
        self.assertIn('TTM_RECONSTRUCTION_INPUTS_UNVERIFIED',issues[self.metric.code].flags)

    def test_missing_index_comparative_future_filing_currency_and_scope_fail_closed(self):
        self.assertIsNone(self.calculate(index_resolver=lambda *a,**k:None))
        for bad in (replace(self.fy, available_at=datetime(2027,1,1,tzinfo=timezone.utc)),
                    replace(self.fy, currency='USD'), replace(self.fy, is_consolidated=False)):
            self.assertIsNone(self.calculate([self.current,bad]))
        for changes in ({'comparative_value':None}, {'comparative_period_end':date(2025,6,30)},
                        {'comparative_period_start':date(2025,2,1)}, {'comparative_basis':''}):
            cur=replace(self.current,items=(replace(self.current.items[0],**changes),))
            self.assertIsNone(self.calculate([cur,self.fy]))

    def test_nominal_pair_uses_comparative_without_price_index(self):
        result = reconstruct_ttm(self.metric,[self.current,self.fy],as_of=CUT,
            resolver=lambda r:MeasurementBasis('nominal',None,('fixture',)),
            index_resolver=lambda *a,**k:self.fail('Nominal reports must not be indexed'))
        self.assertEqual(result.value,Decimal(250000))
        self.assertNotIn('TTM_BASIS_REBASED',result.flags)

    def test_three_verified_filings_rebase_each_old_period_separately(self):
        current=replace(self.current,items=(replace(self.current.items[0],comparative_value=None),))
        prior=make_report(period='Q1',period_end=date(2025,3,31),
            available_at=datetime(2025,5,1,tzinfo=timezone.utc),values={'REVENUE':40000})
        prior=replace(prior,items=(replace(prior.items[0],statement_type='income_statement',
                      period_start=date(2025,1,1),period_end=prior.period_end),))
        def index(start,end,**kwargs):
            factor=Decimal('1.875') if start==date(2025,3,31) else Decimal('1.5')
            return factor,('index-fixture',),()
        result=reconstruct_ttm(self.metric,[current,self.fy,prior],as_of=CUT,
                               resolver=self.resolve,index_resolver=index)
        self.assertEqual(result.value,Decimal(325000))
        self.assertIn('REBASED_HISTORICAL_PRIOR_YTD',result.flags)
        self.assertIn(prior.source_report_id,result.source_ids)

    def test_future_index_publication_and_different_profit_definition_do_not_enter_result(self):
        def future(*a,**kw):
            return Decimal('1.5'),('future',),(('future','price_index','2026-03-31',
                json.dumps(dict(published_at='2026-07-01T00:00:00+00:00'))),)
        self.assertIsNone(self.calculate(index_resolver=future))
        metric=replace(self.metric,code='NET_INCOME_TTM')
        current=replace(self.current,items=(replace(self.current.items[0],item_code='NET_INCOME_ATTRIBUTABLE_TO_OWNERS'),))
        fy=replace(self.fy,items=(replace(self.fy.items[0],item_code='NET_INCOME'),))
        self.assertIsNone(reconstruct_ttm(metric,[current,fy],as_of=CUT,resolver=self.resolve,index_resolver=self.index))


class IndexSourceGateTests(unittest.TestCase):
    def test_published_notice_and_file_hash_bind_index_availability(self):
        scratch=Path(__file__).resolve().parents[1]/'outputs/test_tmp';scratch.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            root=Path(directory)
            files={'source.pdf':b'%PDF-test-source', 'parent.html':b'10.05.2026 00:00:00',
                   'pages.json':json.dumps([dict(page=1,text=TABLE)],ensure_ascii=False).encode('utf-8')}
            for name,content in files.items():(root/name).write_bytes(content)
            row=dict(company_code='TEST',report_id='1',published_at='2026-05-10T00:00:00+00:00',
                source_url='https://kap.org.tr/pdf',parent_url='https://kap.org.tr/tr/Bildirim/1',
                pdf_path='source.pdf',parent_path='parent.html',pages_path='pages.json',index_page=1,
                table_target='2026-03-31',sha256=hashlib.sha256(files['source.pdf']).hexdigest(),
                parent_sha256=hashlib.sha256(files['parent.html']).hexdigest(),
                pages_sha256=hashlib.sha256(files['pages.json']).hexdigest())
            observations=extract_cpi_table(TABLE,date(2026,3,31))['observations']
            text='schema_version=1\n[[reviews]]\n'+'\n'.join(f'{k}={json.dumps(v)}' for k,v in row.items())
            text+='\nobservations=['+', '.join('{'+', '.join(f'{k}={json.dumps(v)}' for k,v in o.items())+'}' for o in observations)+']\n'
            config=root/'review.toml';config.write_text(text,encoding='utf-8')
            resolve=lambda when=CUT:resolve_price_index_ratio(date(2025,12,31),date(2026,3,31),as_of=when,
                                                            reviews_path=config,archive_root=root)
            self.assertEqual(resolve()[0],Decimal('1.5'))
            self.assertIsNone(resolve(datetime(2026,5,1,tzinfo=timezone.utc)))
            config.write_text(text.replace('2026-05-10T00:00:00','2026-04-10T00:00:00'),encoding='utf-8')
            self.assertIsNone(resolve())
            config.write_text(text,encoding='utf-8')
            for name in files:
                path=root/name;path.write_bytes(files[name]+b'changed')
                self.assertIsNone(resolve())
                path.write_bytes(files[name])

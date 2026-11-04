from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from src.providers.fx_measurement import INCOME_METRICS, income_policy, cash_policy, load_verified_review
from src.providers.measurement_basis import MeasurementBasis
from src.providers.ttm_restatement import reconstruct_ttm
from src.ratios.metrics import MetricValue
from tests.test_ratio_metric_snapshots import make_report

POLICY='Gelir ve giderler ise işlemlerin gerçekleştiği tarihin kuruyla (tarihsel kur) veya ilgili dönemin ortalama kuruyla değerlenir.'
CURRENT=datetime(2026,5,10,tzinfo=timezone.utc)


class FxMeasurementTests(unittest.TestCase):
    def setUp(self):
        self.scratch=Path(__file__).resolve().parents[1]/'outputs/test_tmp'
        self.scratch.mkdir(parents=True,exist_ok=True)
    def test_income_policy_is_not_cash_flow_or_closing_rate_evidence(self):
        self.assertEqual(income_policy(POLICY),'transaction_or_period_average')
        self.assertFalse(cash_policy(POLICY))
        self.assertFalse(income_policy('Varlık ve yükümlülükler kapanış kuru ile TL olarak sunulur.'))
        split='Kâr veya zarar ve diğer kapsamlı gelir tablosu aylık ortalama döviz kurları kullanılarak TL’ye çevrilmiştir. Sunum amaçlı yeniden düzenleme yapılmamıştır.'
        self.assertEqual(income_policy(split.replace('döviz','dö viz')),'monthly_average')

    def test_translated_flows_preserve_reported_try_and_never_request_an_index(self):
        current=make_report(period='Q1',period_end=date(2026,3,31),available_at=CURRENT,values={'REVENUE':100})
        current=replace(current,items=(replace(current.items[0],statement_type='income_statement',
            period_start=date(2026,1,1),period_end=current.period_end,comparative_value=Decimal(50),
            comparative_period_start=date(2025,1,1),comparative_period_end=date(2025,3,31),
            comparative_basis='same_filing_reported_comparative'),))
        fy=make_report(period='FY',period_end=date(2025,12,31),available_at=datetime(2026,3,1,tzinfo=timezone.utc),values={'REVENUE':200})
        fy=replace(fy,items=(replace(fy.items[0],statement_type='income_statement'),))
        metric=MetricValue('REVENUE_TTM',Decimal(250),'TRY',current.period_end,CURRENT,
                          (current.source_report_id,fy.source_report_id),'ttm_ytd_plus_previous_fy_minus_same_filing_comparative')
        def no_index(*a,**k):raise AssertionError('Historical TRY presentation is not CPI-restated')
        resolver=lambda r:MeasurementBasis('translated_historical',source_ids=('fixture',),allowed_metrics=INCOME_METRICS,functional_currency='USD')
        result=reconstruct_ttm(metric,[current,fy],as_of=CURRENT,resolver=resolver,index_resolver=no_index)
        self.assertEqual(result.value,Decimal(250))
        self.assertIn('FX_TRANSLATION_EFFECTS_RETAINED',result.flags)
        self.assertNotIn('TTM_BASIS_REBASED',result.flags)
        self.assertIsNone(reconstruct_ttm(metric,[current,fy],as_of=CURRENT,
            resolver=lambda r:replace(resolver(r),allowed_metrics=()),index_resolver=no_index))
        self.assertIsNone(reconstruct_ttm(metric,[current,fy],as_of=CURRENT,
            resolver=lambda r:resolver(r) if r==current else MeasurementBasis('nominal'),index_resolver=no_index))
        self.assertIsNone(reconstruct_ttm(metric,[current,fy],as_of=CURRENT,
            resolver=lambda r:resolver(r) if r==current else replace(resolver(r),functional_currency='EUR'),index_resolver=no_index))

    def fixture(self,root,*,inherited=False,future=False,unchanged=True):
        report=make_report(company_code='ENKAI',period='Q1',period_end=date(2026,3,31),available_at=CURRENT,values={'REVENUE':1})
        report=replace(report,source_name='KAP',source_report_id='100',source_url='https://www.kap.org.tr/tr/Bildirim/100')
        text='Geçerli para birimi ABD Doları. '
        text+=('Muhasebe politikalarında herhangi bir değişiklik yapmamıştır.' if unchanged else '') if inherited else POLICY
        docs=[]
        for rid,body,pub,end in [('100',text,CURRENT,'2026-03-31')]+(
                [('99',POLICY,datetime(2026,6,1,tzinfo=timezone.utc) if future else datetime(2026,3,1,tzinfo=timezone.utc),'2025-12-31')] if inherited else []):
            doc=dict(company_code='ENKAI',report_id=rid,scope='consolidated',period_end=end,published_at=pub.isoformat(),
                parent_url='https://www.kap.org.tr/tr/Bildirim/'+rid,source_url='https://www.kap.org.tr/pdf/'+rid)
            files=[('pdf_path','sha256',b'%PDF-source'),('parent_path','parent_sha256',pub.strftime('%d.%m.%Y %H:%M:%S').encode()),
                   ('pages_path','pages_sha256',json.dumps([dict(page=1,text=body)],ensure_ascii=False).encode())]
            for key,digest,content in files:
                name=rid+'_'+key; (root/name).write_bytes(content);doc[key]=name;doc[digest]=hashlib.sha256(content).hexdigest()
            docs.append(doc)
        row=dict(company_code='ENKAI',report_id='100',scope='consolidated',period_end='2026-03-31',
                 published_at=CURRENT.isoformat(),currency='TRY',unit_multiplier=1,source_url=report.source_url,
                 functional_currency='USD',depreciation_method='',allowed_metrics=list(INCOME_METRICS),documents=docs,
                 policy_evidence=[dict(kind='income',report_id='99' if inherited else '100',page=1,method='transaction_or_period_average')])
        path=root/'review.json';path.write_text(json.dumps(dict(schema_version=1,reviews=[row])),encoding='utf-8')
        return report,path,row

    def test_source_bytes_identity_scale_and_publication_are_bound_to_approval(self):
        with tempfile.TemporaryDirectory(dir=self.scratch) as directory:
            root=Path(directory);report,path,row=self.fixture(root)
            resolve=lambda r=report:load_verified_review(r,reviews_path=path,archive_root=root)
            self.assertEqual(resolve()['allowed_metrics'],list(INCOME_METRICS))
            for changed in (replace(report,currency='USD'),replace(report,unit_multiplier=1000),replace(report,is_consolidated=False)):
                with self.assertRaises(ValueError):resolve(changed)
            for key in ('pdf_path','parent_path','pages_path'):
                file=root/row['documents'][0][key];original=file.read_bytes();file.write_bytes(original+b'x')
                with self.assertRaises(ValueError):resolve()
                file.write_bytes(original)
            row['documents'][0]['published_at']='2026-05-09T00:00:00+00:00'
            path.write_text(json.dumps(dict(schema_version=1,reviews=[row])),encoding='utf-8')
            with self.assertRaises(ValueError):resolve()

    def test_annual_inheritance_requires_prior_published_source_and_current_attestation(self):
        with tempfile.TemporaryDirectory(dir=self.scratch) as directory:
            root=Path(directory)
            for future,unchanged,accepted in ((False,True,True),(True,True,False),(False,False,False)):
                with self.subTest(future=future,unchanged=unchanged):
                    report,path,_=self.fixture(root,inherited=True,future=future,unchanged=unchanged)
                    if accepted:load_verified_review(report,reviews_path=path,archive_root=root)
                    else:
                        with self.assertRaises(ValueError):load_verified_review(report,reviews_path=path,archive_root=root)

    def test_cash_approval_cannot_be_added_to_income_only_evidence(self):
        with tempfile.TemporaryDirectory(dir=self.scratch) as directory:
            root=Path(directory);report,path,row=self.fixture(root)
            row['allowed_metrics'].append('CFO_TTM')
            path.write_text(json.dumps(dict(schema_version=1,reviews=[row])),encoding='utf-8')
            with self.assertRaises(ValueError):load_verified_review(report,reviews_path=path,archive_root=root)


if __name__=='__main__':unittest.main()

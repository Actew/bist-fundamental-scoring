import unittest
from dataclasses import replace
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
from types import SimpleNamespace

from src.providers.database_ratios import DatabaseRatioInputs,filter_database_ratio_inputs
from src.ratios.results import RatioResult,RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch
from src.services.database_ratios import DatabaseRatioBatch
from src.services.research_scoring import load_research_strategy,score_research_companies

ASOF=datetime(2026,10,23,23,59,59,tzinfo=timezone(timedelta(hours=3)))


class ResearchScoringTests(unittest.TestCase):
    def setUp(self):self.sectors=load_sector_catalog()

    def batch(self,codes=('AEFES','ASELS','BIMAS')):
        results=[]
        for n,company in enumerate(codes,1):
            for code,definition in self.sectors.ratio_catalog.ratios.items():
                value=Decimal(n)/10
                if code in ('PRICE_TO_EARNINGS','PRICE_TO_BOOK','DEBT_TO_EQUITY','NET_DEBT_TO_EBITDA','EV_TO_EBITDA'):
                    value=Decimal(4-n)/10
                results.append(RatioResult(company,code,ASOF,
                    RatioStatus.RESEARCH_ONLY if code in ('PRICE_TO_EARNINGS','PRICE_TO_BOOK','DIVIDEND_YIELD') else RatioStatus.OK,
                    value,definition.unit,'non_financial','non_financial','fixture',catalog_version=self.sectors.ratio_catalog.version))
        return DatabaseRatioBatch(RawRatioBatch(ASOF,codes,tuple(results)),'research',
            tuple(dict(company_code=c,valuation_date=date(2026,9,30)) for c in codes),(),0)

    def test_fixed_weights_and_direction_produce_best_company(self):
        _,weights,_=load_research_strategy()
        self.assertEqual(sum(weights.values()),1)
        decisions,_=score_research_companies(self.batch())
        best=next(r for r in decisions if r['rank']==1)
        self.assertEqual(best['company_code'],'BIMAS')
        self.assertEqual(best['score'],100)
        self.assertEqual(best['coverage'],1)
        self.assertTrue(all(r['research_only'] for r in decisions))

    def test_missing_input_penalizes_score_without_filling_raw_ratio(self):
        batch=self.batch()
        results=tuple(replace(r,status=RatioStatus.MISSING_INPUT,value=None)
            if r.company_code=='BIMAS' and r.ratio_code=='CFO_TO_NET_INCOME' else r for r in batch.batch.results)
        changed=replace(batch,batch=replace(batch.batch,results=results))
        decisions,components=score_research_companies(changed)
        best=next(r for r in decisions if r['company_code']=='BIMAS')
        self.assertEqual(best['coverage'],Decimal('0.9'))
        self.assertEqual(best['available_score'],100)
        self.assertEqual(best['score'],90)
        component=next(r for r in components if r['company_code']=='BIMAS' and r['ratio_code']=='CFO_TO_NET_INCOME')
        self.assertIsNone(component['raw_value'])
        self.assertIsNone(component['percentile'])

    def test_profitability_and_observed_leverage_filters_are_enforced(self):
        for code,value in [('RETURN_ON_EQUITY','-0.1'),('DEBT_TO_EQUITY','2.1'),('NET_DEBT_TO_EBITDA','4.1')]:
            with self.subTest(code=code):
                batch=self.batch()
                changed=tuple(replace(r,value=Decimal(value)) if r.company_code=='BIMAS' and r.ratio_code==code else r
                              for r in batch.batch.results)
                decisions,_=score_research_companies(replace(batch,batch=replace(batch.batch,results=changed)))
                row=next(r for r in decisions if r['company_code']=='BIMAS')
                self.assertEqual(row['status'],'RESEARCH_EXCLUDED')
                self.assertIsNone(row['score'])
                self.assertIn(code,row['reasons'])

    def test_minimum_peer_rule_does_not_force_five_selections(self):
        decisions,_=score_research_companies(self.batch(('AEFES','ASELS')))
        self.assertTrue(all(not row['selected'] and row['score'] is None for row in decisions))

    def test_nonvaluation_research_values_are_not_admitted(self):
        batch=self.batch()
        changed=tuple(replace(r,status=RatioStatus.RESEARCH_ONLY) if r.ratio_code=='RETURN_ON_EQUITY' else r for r in batch.batch.results)
        decisions,_=score_research_companies(replace(batch,batch=replace(batch.batch,results=changed)))
        self.assertTrue(all(r['status']=='RESEARCH_EXCLUDED' for r in decisions))

    def test_mixed_dates_duplicate_results_and_wrong_mode_fail(self):
        batch=self.batch()
        for changed in (replace(batch,mode='historical'),
                        replace(batch,batch=replace(batch.batch,results=batch.batch.results+(batch.batch.results[0],))),
                        replace(batch,batch=replace(batch.batch,results=(replace(batch.batch.results[0],as_of=ASOF-timedelta(days=1)),)+batch.batch.results[1:]))):
            with self.assertRaises(ValueError):score_research_companies(changed)

    def test_preloaded_database_snapshot_excludes_future_rows_at_earlier_cutoff(self):
        current=SimpleNamespace(company_code='AEFES',snapshot_date=date(2026,9,30),available_at=None,published_at=None)
        future=SimpleNamespace(company_code='AEFES',snapshot_date=date(2026,10,31),available_at=None,published_at=None)
        later_publication=SimpleNamespace(company_code='AEFES',snapshot_date=date(2026,9,30),available_at=ASOF+timedelta(days=1),published_at=None)
        from src.providers.data import FinancialReportData
        report=FinancialReportData('AEFES',2026,'H1',date(2026,6,30),1,ASOF,ASOF+timedelta(days=1),
            True,'TRY',1,'TEST','future-fixture',None,())
        price=SimpleNamespace(company_code='AEFES',session_date=date(2026,10,24),available_at=None,published_at=None)
        selected=filter_database_ratio_inputs(DatabaseRatioInputs((report,),(future,current,later_publication),(price,)),
                                              company_codes=['AEFES'],as_of=ASOF)
        self.assertEqual(selected.valuations,(current,))
        self.assertEqual(selected.reports,())
        self.assertEqual(selected.prices,())


if __name__=='__main__':unittest.main()

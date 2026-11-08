from dataclasses import replace
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import unittest

from src.ratios.results import RatioResult, RatioStatus
from src.services.score_companies import score_companies, load_strategy
from src.sectors import load_sector_catalog

AS_OF = datetime(2026, 10, 23, tzinfo=timezone.utc)


class CompanyScoringTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_sector_catalog()
        self.universe = ('ASELS', 'ASTOR', 'BIMAS')

    def rows(self, universe=None):
        out = []
        for n, ticker in enumerate(universe or self.universe, 1):
            for code, definition in self.catalog.ratio_catalog.ratios.items():
                applicable = self.catalog.ratio_applicability(ticker, code, AS_OF).applicable
                value = Decimal(4-n if definition.score_direction == 'lower_is_better' else n)
                out.append(RatioResult(company_code=ticker, ratio_code=code, as_of=AS_OF,
                           status=RatioStatus.OK if applicable else RatioStatus.NOT_APPLICABLE,
                           value=value if applicable else None, unit=definition.unit,
                           sector_group=self.catalog.classification_for(ticker, AS_OF).sector_group,
                           profile_code=self.catalog.profile_for_company(ticker, AS_OF).code,
                           reason='fixture', catalog_version=self.catalog.ratio_catalog.version))
        return out

    def score(self, rows, universe=None):
        return score_companies(rows, as_of=AS_OF, company_codes=universe or self.universe,
                               sector_catalog=self.catalog)

    def test_direction_weights_and_percentiles_choose_best(self):
        decisions, components = self.score(self.rows())
        self.assertEqual(sum(load_strategy()[1].values()), Decimal(1))
        winner = next(r for r in decisions if r['rank']==1)
        self.assertEqual(winner['company_code'], 'BIMAS')
        self.assertEqual(winner['coverage'], Decimal(1))
        debt = next(r for r in components if r['company_code']=='BIMAS' and r['ratio_code']=='DEBT_TO_EQUITY')
        self.assertEqual(debt['percentile'], 100)

    def test_every_failure_status_excludes_without_zero_or_reweighting(self):
        original = self.rows()
        for state in RatioStatus:
            if state == RatioStatus.OK:
                continue
            with self.subTest(state=state):
                rows = [replace(r, status=state, value=r.value if state is RatioStatus.RESEARCH_ONLY else None) if r.company_code=='ASTOR'
                        and r.ratio_code=='RETURN_ON_EQUITY' else r for r in original]
                decision = next(r for r in self.score(rows)[0] if r['company_code']=='ASTOR')
                self.assertEqual(decision['status'], 'EXCLUDED')
                self.assertIsNone(decision['score'])
                self.assertIn(state.value, decision['reasons'])
                self.assertLess(decision['coverage'], 1)

    def test_structural_sector_exclusions_are_not_missing_values(self):
        universe = ('AKBNK', 'GARAN', 'ISCTR')
        decisions, components = self.score(self.rows(universe), universe)
        self.assertTrue(all(r['status']=='ELIGIBLE' for r in decisions))
        self.assertNotIn('CURRENT_RATIO', {r['ratio_code'] for r in components})

    def test_all_ties_are_neutral_and_sort_deterministically(self):
        rows = [replace(r, value=Decimal(1)) if r.status==RatioStatus.OK else r for r in self.rows()]
        decisions, components = self.score(list(reversed(rows)))
        self.assertTrue(all(r['percentile']==50 for r in components))
        self.assertEqual(next(r['company_code'] for r in decisions if r['rank']==1), 'ASELS')

    def test_missing_row_and_small_peer_group_are_explicit(self):
        rows = [r for r in self.rows() if not (r.company_code=='ASTOR' and r.ratio_code=='RETURN_ON_EQUITY')]
        decisions, _ = self.score(rows)
        self.assertIn('MISSING_RESULT', next(r['reasons'] for r in decisions if r['company_code']=='ASTOR'))
        self.assertIn('INSUFFICIENT_PEERS', next(r['reasons'] for r in decisions if r['company_code']=='ASELS'))

    def test_valuation_verification_does_not_enter_explicit_financial_only_strategy(self):
        rows = [replace(r, value=None, status=RatioStatus.UNVERIFIED_INPUT)
                if r.ratio_code in {'PRICE_TO_EARNINGS','PRICE_TO_BOOK','EV_TO_EBITDA'} and r.status==RatioStatus.OK
                else r for r in self.rows()]
        self.assertTrue(all(r['status']=='ELIGIBLE' for r in self.score(rows)[0]))

    def test_bad_snapshot_identity_duplicate_and_future_date_fail(self):
        rows = self.rows()
        for bad in (rows+[rows[0]], [replace(rows[0], as_of=AS_OF+timedelta(days=1))]+rows[1:],
                    [replace(rows[0], catalog_version='wrong')]+rows[1:]):
            with self.assertRaises(ValueError):
                self.score(bad)

    def test_caps_do_not_mutate_raw_ratios(self):
        rows = [replace(r, value=Decimal(100)) if r.ratio_code=='CURRENT_RATIO' else r for r in self.rows()]
        _, components = self.score(rows)
        limited = [r for r in components if r['ratio_code']=='CURRENT_RATIO']
        self.assertTrue(all(r['raw_value']==100 and r['scoring_value']==3 for r in limited))

    def test_comparison_only_peer_enables_ranking_but_cannot_be_selected(self):
        from src.sectors.catalog import CompanySectorRecord
        from datetime import date
        history=dict(self.catalog.history_by_ticker)
        history['AGHOL']=(CompanySectorRecord('AGHOL','Anadolu','holding','diversified_holding',
                           date(2025,10,23),date(2026,10,24),'test','test','https://example.invalid',''),)
        original=self.catalog
        expanded=replace(original,history_by_ticker=history)
        self.catalog=expanded
        source=self.rows(('KCHOL','SAHOL','AGHOL'))
        selected=[r for r in source if r.company_code!='AGHOL']
        peers=[r for r in source if r.company_code=='AGHOL']
        decisions,components=score_companies(selected,as_of=AS_OF,company_codes=('KCHOL','SAHOL'),
                 sector_catalog=original,peer_results=peers,peer_sector_catalog=expanded)
        self.assertEqual({r['company_code'] for r in decisions},{'KCHOL','SAHOL'})
        self.assertTrue(all(r['status']=='ELIGIBLE' for r in decisions))
        self.assertTrue(all(r['peer_count']==3 and 'AGHOL' in r['peer_company_codes'] for r in components))
        with self.assertRaises(ValueError):
            score_companies(selected,as_of=AS_OF,company_codes=('KCHOL','SAHOL'),sector_catalog=original,
                            peer_results=selected,peer_sector_catalog=expanded)
        with self.assertRaises(ValueError):
            score_companies(selected,as_of=AS_OF,company_codes=('KCHOL','SAHOL'),sector_catalog=original,
                            peer_results=[replace(r,as_of=AS_OF+timedelta(days=1)) for r in peers],peer_sector_catalog=expanded)

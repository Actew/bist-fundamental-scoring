from dataclasses import replace
from datetime import date
from decimal import Decimal
import unittest

from src.providers.data import FinancialItemData
from src.providers.equity_comparatives import resolve_equity_comparative, resolve_prior_fy_profit
from src.providers.supplemental_financials import load_supplemental_reports
import tests.test_borrowing_notes as fixtures


class ReviewedComparativeSourceTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.BorrowingNoteTests('test_absent_archive_stays_missing')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.report = replace(self.fixture.report, items=(
            FinancialItemData('balance_sheet', 'TOTAL_EQUITY', 'equity', Decimal(600)),))
        self.text = self.fixture.text + '''
current_equity = "600"
lag_period_end = "2025-06-30"
lag_equity = "400"
lag_components = ["300", "100"]
prior_fy_profit = "10"
prior_fy_profit_period_end = "2025-12-31"
prior_fy_opening_equity = "350"
prior_fy_opening_components = ["340", "10"]
'''
        self.fixture.config.write_text(self.text, encoding='utf-8')

    def equity(self, report=None, end=date(2025, 6, 30)):
        return resolve_equity_comparative(report or self.report, period_end=end,
                  reviews_path=self.fixture.config, archive_root=self.fixture.root)

    def profit(self):
        return resolve_prior_fy_profit(self.report, reviews_path=self.fixture.config,
                                       archive_root=self.fixture.root)

    def test_reviewed_equity_and_explicit_opening_profit_scale_once(self):
        self.assertEqual(self.equity().value, Decimal(400000))
        self.assertEqual(self.profit().value, Decimal(10000))
        self.assertIn('#sha256=', self.equity().source_ids[1])

    def test_wrong_date_scope_or_current_balance_cannot_unlock_equity(self):
        self.assertIsNone(self.equity(end=date(2025, 12, 31)))
        for changes in ({'is_consolidated': False}, {'unit_multiplier': 1},
                        {'items': (replace(self.report.items[0], value=Decimal(601)),)}):
            self.assertIsNone(self.equity(replace(self.report, **changes)).value)

    def test_damaged_source_or_equity_components_fail_closed(self):
        self.fixture.config.write_text(self.text.replace('"300", "100"', '"299", "100"'), encoding='utf-8')
        self.assertIsNone(self.equity().value)
        self.assertIsNone(self.profit().value)
        self.fixture.config.write_text(self.text, encoding='utf-8')
        (self.fixture.folder/'financial_report.pdf').write_bytes(b'changed')
        self.assertIsNone(self.profit().value)

    def test_prior_profit_requires_explicit_year_and_opening_equity_reconciliation(self):
        for old, new in [('2025-12-31', '2024-12-31'), ('"340", "10"', '"339", "10"'),
                         ('prior_fy_profit = "10"', 'prior_fy_profit = "11"')]:
            with self.subTest(new=new):
                self.fixture.config.write_text(self.text.replace(old, new), encoding='utf-8')
                self.assertIsNone(self.profit().value)

    def test_partial_ipo_report_is_separate_and_available_next_day(self):
        import hashlib
        digest = hashlib.sha256((self.fixture.folder/'financial_report.pdf').read_bytes()).hexdigest()
        config = self.fixture.root/'supplement.toml'
        config.write_text('''[[reports]]
company_code = "BIMAS"
source_id = "IPO-BALANCE"
anchor_report_id = "123"
period = "Q3"
period_end = "2024-09-30"
scope = "consolidated"
currency = "TRY"
unit_multiplier = 1000
published_date = "2025-01-22"
publication_precision = "date"
archive_folder = "outputs/financial_notes/BIMAS/123"
source_url = "https://example.invalid/issuer.pdf"
sources = [{file="financial_report.pdf", sha256="''' + digest + '''"}]
items = [{code="TOTAL_ASSETS", name="assets", value="100"}]
''', encoding='utf-8')
        kwargs = dict(reviews_path=config, archive_root=self.fixture.root)
        report, = load_supplemental_reports([self.report], **kwargs)
        self.assertEqual(report.available_at.date(), date(2025, 1, 23))
        self.assertEqual(report.published_at.date(), date(2025, 1, 22))
        self.assertIn('PARTIAL_BALANCE_DATE_ONLY', report.source_name)
        self.assertEqual(report.items[0].value, Decimal(100))
        self.assertEqual(load_supplemental_reports([], **kwargs), ())
        (self.fixture.folder/'financial_report.pdf').write_bytes(b'corrupted')
        with self.assertRaises(ValueError):
            load_supplemental_reports([self.report], **kwargs)

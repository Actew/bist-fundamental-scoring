"""Independent, small source fixtures: no network or production archive needed."""
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.providers.borrowing_notes import resolve_reviewed_borrowings
from src.providers.data import FinancialItemData, FinancialReportData
from src.ratios.metrics import build_metric_snapshot

AS_OF = datetime(2026, 10, 23, tzinfo=timezone(timedelta(hours=3)))


class BorrowingNoteTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[1] / 'outputs/test_tmp'
        scratch.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.folder = self.root / 'outputs/financial_notes/BIMAS/123'
        self.folder.mkdir(parents=True)
        pdf, parent = b'%PDF-test independent source fixture', b'<html>source fixture</html>'
        (self.folder / 'financial_report.pdf').write_bytes(pdf)
        (self.folder / 'notice.html').write_bytes(parent)
        evidence = dict(company_code='BIMAS', report_id='123', period_end='2026-06-30',
                        scope='consolidated', published_at='2026-08-17T22:35:30+03:00',
                        source_url='https://www.kap.org.tr/tr/api/file/download/test',
                        parent_url='https://www.kap.org.tr/tr/Bildirim/123',
                        sha256=hashlib.sha256(pdf).hexdigest(),
                        parent_sha256=hashlib.sha256(parent).hexdigest())
        (self.folder / 'evidence.json').write_text(json.dumps(evidence), encoding='utf-8')
        self.config = self.root / 'reviews.toml'
        self.text = '[[reviews]]\n' + '\n'.join(f'{k} = {json.dumps(v)}' for k, v in evidence.items() if k != 'parent_url') + '''
currency = "TRY"
unit_multiplier = 1000
presentation = "current_total_includes_maturities"
short_total = "15"
long_total = "47"
short_components = [{label="bank", amount="1"}, {label="current lease", amount="14"}]
long_components = [{label="noncurrent lease", amount="47"}]
'''
        self.config.write_text(self.text, encoding='utf-8')
        pub = datetime.fromisoformat(evidence['published_at'])
        self.report = FinancialReportData(
            company_ticker='BIMAS', year=2026, period='H1', period_end=date(2026, 6, 30),
            version=1, published_at=pub, available_at=pub, is_consolidated=True,
            currency='TRY', unit_multiplier=1000, source_name='KAP', source_report_id='123',
            source_url=evidence['parent_url'], items=(
                FinancialItemData('balance_sheet', 'SHORT_TERM_BORROWINGS', 'short', Decimal(15)),
                FinancialItemData('balance_sheet', 'LONG_TERM_BORROWINGS', 'long', Decimal(47)),
            ),
        )

    def resolve(self, report=None):
        return resolve_reviewed_borrowings(report or self.report,
                                          reviews_path=self.config, archive_root=self.root)

    def snapshot(self, report=None, as_of=AS_OF):
        with patch('src.ratios.metrics.resolve_reviewed_borrowings', side_effect=self.resolve):
            return build_metric_snapshot([report or self.report], company_code='BIMAS', as_of=as_of)

    def test_aggregates_two_parents_without_double_counting_current_lease(self):
        snapshot = self.snapshot()
        debt = snapshot.metrics['GROSS_FINANCIAL_DEBT']
        self.assertEqual(debt.value, Decimal(62000))  # not 76000; scale exactly once
        self.assertIn('#sha256=', debt.source_ids[1])
        self.assertEqual(debt.available_at, self.report.available_at)
        self.assertEqual(len(self.report.items), 2)  # no artificial maturity/zero item

    def test_absent_archive_stays_missing(self):
        (self.folder / 'financial_report.pdf').unlink()
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot().metrics)

    def test_mutated_source_fails_closed(self):
        for filename in ('financial_report.pdf', 'notice.html'):
            path = self.folder / filename
            original = path.read_bytes()
            path.write_bytes(original + b'changed')
            self.assertIsNone(self.resolve().value)
            path.write_bytes(original)

    def test_wrong_metadata_or_balance_rejected(self):
        for changes in ({'is_consolidated': False}, {'unit_multiplier': 1}, {'currency': 'USD'},
                        {'period_end': date(2026, 3, 31)}, {'source_name': 'OTHER'},
                        {'published_at': self.report.published_at - timedelta(days=1)},
                        {'available_at': self.report.published_at - timedelta(days=1)},
                        {'source_url': 'https://www.kap.org.tr/tr/Bildirim/999'},
                        {'items': self.report.items[:-1]}):
            with self.subTest(changes=changes):
                self.assertIsNone(self.resolve(replace(self.report, **changes)).value)

    def test_current_maturity_numeric_or_duplicate_parent_needs_new_review(self):
        for extra in (
            FinancialItemData('balance_sheet', 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'maturity', Decimal(14)),
            FinancialItemData('balance_sheet', 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'maturity', Decimal(0)),
            replace(self.report.items[0], item_code='SHORT_TERM_BORROWINGS__2'),
        ):
            with self.subTest(code=extra.item_code, value=extra.value):
                self.assertIsNone(self.resolve(replace(self.report, items=self.report.items + (extra,))).value)

    def test_changed_note_components_rejected(self):
        self.config.write_text(self.text.replace('amount="14"', 'amount="13"'), encoding='utf-8')
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot().metrics)

    def test_review_does_not_apply_to_other_filing_or_before_publication(self):
        self.assertIsNone(self.resolve(replace(self.report, source_report_id='122')))
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot(as_of=self.report.published_at - timedelta(seconds=1)).metrics)

    def test_stale_report_cannot_be_rescued_by_note(self):
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot(as_of=AS_OF + timedelta(days=300)).metrics)

    def test_default_three_line_aggregation_unchanged_without_review(self):
        extra = FinancialItemData('balance_sheet', 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'maturity', Decimal(14))
        report = replace(self.report, source_report_id='122', items=self.report.items + (extra,))
        self.assertEqual(self.snapshot(report).metrics['GROSS_FINANCIAL_DEBT'].value, Decimal(76000))

    def test_missing_review_does_not_fill_blank_maturity_with_zero(self):
        report = replace(self.report, source_report_id='122')
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot(report).metrics)

    def test_explicit_zero_noncurrent_total_keeps_source_zero_and_blank_maturity(self):
        self.config.write_text(self.text.replace('long_total = "47"', 'long_total = "0"')
                               .replace('amount="47"', 'amount="0"'), encoding='utf-8')
        report = replace(self.report, items=(self.report.items[0],
                         replace(self.report.items[1], value=Decimal(0))))
        self.assertEqual(self.resolve(report).value, Decimal(15000))
        self.assertEqual(len(report.items), 2)
        # A missing noncurrent total is still different from the source's zero.
        missing = replace(report, items=(report.items[0], replace(report.items[1], value=None)))
        self.assertIsNone(self.resolve(missing).value)

    def test_all_current_debt_in_maturity_line_is_not_a_synthetic_zero(self):
        self.config.write_text(self.text.replace('current_total_includes_maturities',
                               'all_current_borrowings_in_maturities'), encoding='utf-8')
        report = replace(self.report, items=(replace(self.report.items[0],
                         item_code='CURRENT_PORTION_OF_LONG_TERM_BORROWINGS'), self.report.items[1]))
        self.assertEqual(self.snapshot(report).metrics['GROSS_FINANCIAL_DEBT'].value, Decimal(62000))
        self.assertEqual(len(report.items), 2)
        changed = replace(report, items=report.items + (self.report.items[0],))
        self.assertNotIn('GROSS_FINANCIAL_DEBT', self.snapshot(changed).metrics)

import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from src.normalization.financial_items import FinancialItemMapper
from src.providers.data import FinancialReportData
from src.providers.kap_dataset import load_statement_items, parse_manifest_record
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import build_metric_snapshot
from src.ratios.results import RatioStatus
from tests.test_kap_dataset import VALID_ROW


class KapComparativeTests(unittest.TestCase):
    def test_balance_comparative_dates_are_preserved_without_flow_start_dates(self):
        row = dict(VALID_ROW, csv_file='balance.csv')
        for prior, expected in [('31.12.2024', date(2024, 12, 31)),
                                ('30.09.2024', date(2024, 9, 30)),
                                ('30.06.2024', None), ('31.12.2023', None), ('', None)]:
            with self.subTest(prior=prior), tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
                root = Path(folder)
                with (root/'balance.csv').open('w', encoding='utf-8-sig', newline='') as f:
                    csv.writer(f).writerows([
                        ['', 'Cari Dönem 30.09.2025', 'Önceki Dönem ' + prior],
                        ['', 'TOPLAM VARLIKLAR', '', '100', '80'],
                    ])
                item = load_statement_items(parse_manifest_record(row, root), FinancialItemMapper.from_csv())[0]
                self.assertEqual(item.comparative_period_end, expected)
                self.assertIsNone(item.period_start)
                self.assertIsNone(item.comparative_period_start)
                self.assertEqual(item.comparative_value, Decimal(80) if expected else None)

    def report(self, *, prior="80", wrong_period=False, scope=True, header_missing=False):
        row = dict(VALID_ROW, company_code="ASELS", statement_type="income_statement",
                   csv_file="income.csv", presentation_currency_unit="1.000 TL")
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            root = Path(folder)
            with (root / "income.csv").open("w", encoding="utf-8-sig", newline="") as file:
                csv.writer(file).writerows([
                    ["", "Cari Dönem 01.01.2025 - 30.09.2025",
                     "Önceki Dönem 01.01.2024 - " + ("30.06.2024" if wrong_period else "30.09.2024")
                     if not header_missing else "Önceki Dönem",
                     "Cari Dönem 3 Aylık 01.07.2025 - 30.09.2025",
                     "Önceki Dönem 3 Aylık 01.07.2024 - 30.09.2024"],
                    ["", "Hasılat", "14", "100", prior, "999", "1"],
                    ["", "ANA ORTAKLIK PAYLARI", "", "20", "10", "999", "1"],
                ])
            record = parse_manifest_record(row, root)
            items = load_statement_items(record, FinancialItemMapper.from_csv())
        return FinancialReportData(
            company_ticker="ASELS", year=2025, period="Q3", period_end=date(2025, 9, 30),
            version=1, published_at=record.published_at, available_at=record.published_at,
            is_consolidated=scope, currency="TRY", unit_multiplier=1000,
            source_name="KAP", source_report_id="1234", source_url=record.source_url, items=items,
        )

    def calculate(self, report, *, as_of=None):
        snapshot = build_metric_snapshot([report], company_code="ASELS",
                    as_of=as_of or datetime(2025, 11, 10, tzinfo=timezone.utc))
        return snapshot, RawRatioEngine().calculate(snapshot, "REVENUE_GROWTH_YOY")

    def test_cumulative_column_not_single_quarter_is_used_and_scaled_once(self):
        report = self.report()
        snapshot, result = self.calculate(report)
        self.assertEqual(report.items[0].comparative_value, Decimal("80"))
        self.assertEqual(report.items[0].comparative_source_column, 4)
        self.assertEqual(result.value, Decimal("0.25"))
        self.assertEqual(result.inputs["REVENUE_YTD"], Decimal("100000"))
        self.assertEqual(snapshot.metrics["REVENUE_YTD_PRIOR"].period_end, date(2024, 9, 30))
        self.assertEqual(result.source_report_ids, ("1234",))
        self.assertIn("SAME_FILING_YTD_YOY", result.flags)
        # No previous FY/TTM report exists. Growth must still be independent.
        self.assertNotIn("REVENUE_TTM", snapshot.metrics)

    def test_incompatible_or_missing_header_does_not_guess_comparative_period(self):
        for report in (self.report(wrong_period=True), self.report(header_missing=True)):
            self.assertEqual(self.calculate(report)[1].status, RatioStatus.MISSING_INPUT)

    def test_zero_negative_and_absent_comparative_are_not_invented(self):
        for prior, expected in (("0", RatioStatus.INVALID_DENOMINATOR),
                                ("-80", RatioStatus.INVALID_DENOMINATOR),
                                ("", RatioStatus.MISSING_INPUT)):
            self.assertEqual(self.calculate(self.report(prior=prior))[1].status, expected)

    def test_future_filing_and_future_correction_are_not_visible(self):
        first = self.report()
        future = replace(first, source_report_id="CORRECTION", version=2,
                         available_at=datetime(2025, 12, 1, tzinfo=timezone.utc),
                         published_at=datetime(2025, 12, 1, tzinfo=timezone.utc),
                         items=tuple(replace(i, comparative_value=Decimal("50")) for i in first.items))
        before = build_metric_snapshot([future, first], company_code="ASELS",
                    as_of=datetime(2025, 11, 10, tzinfo=timezone.utc))
        after = build_metric_snapshot([future, first], company_code="ASELS",
                    as_of=datetime(2025, 12, 2, tzinfo=timezone.utc))
        engine = RawRatioEngine()
        self.assertEqual(engine.calculate(before, "REVENUE_GROWTH_YOY").value, Decimal("0.25"))
        self.assertEqual(engine.calculate(after, "REVENUE_GROWTH_YOY").value, Decimal("1"))
        self.assertEqual(engine.calculate(after, "REVENUE_GROWTH_YOY").source_report_ids, ("CORRECTION",))
        self.assertEqual(self.calculate(first, as_of=datetime(2025, 10, 24, tzinfo=timezone.utc))[1].status,
                         RatioStatus.MISSING_INPUT)

    def test_consolidated_income_requires_owner_profit_pair(self):
        report = self.report()
        report = replace(report, items=tuple(replace(i, item_code="NET_INCOME")
                         if i.item_code == "NET_INCOME_ATTRIBUTABLE_TO_OWNERS" else i for i in report.items))
        snapshot, _ = self.calculate(report)
        result = RawRatioEngine().calculate(snapshot, "NET_INCOME_GROWTH_YOY")
        self.assertEqual(result.status, RatioStatus.MISSING_INPUT)

    def test_fy_and_solo_total_profit_pair_are_supported(self):
        report = self.report(scope=False)
        items = tuple(replace(i, item_code="NET_INCOME" if i.item_code == "NET_INCOME_ATTRIBUTABLE_TO_OWNERS" else i.item_code,
                              period_end=date(2025, 12, 31),
                              comparative_period_end=date(2024, 12, 31)) for i in report.items)
        report = replace(report, period="FY", period_end=date(2025, 12, 31), items=items,
                         available_at=datetime(2026, 3, 1, tzinfo=timezone.utc),
                         published_at=datetime(2026, 3, 1, tzinfo=timezone.utc))
        snapshot, result = self.calculate(report, as_of=datetime(2026, 3, 2, tzinfo=timezone.utc))
        self.assertEqual(result.value, Decimal("0.25"))
        self.assertEqual(RawRatioEngine().calculate(snapshot, "NET_INCOME_GROWTH_YOY").value, Decimal("1"))
        self.assertEqual(result.catalog_version, "1.2.2")
        self.assertEqual(result.period_basis, "same_filing_cumulative_year_over_year")


if __name__ == "__main__":
    unittest.main()

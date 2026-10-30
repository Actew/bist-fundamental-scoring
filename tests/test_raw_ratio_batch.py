import csv
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from src.providers.data import FinancialItemData, FinancialReportData
from src.services.calculate_raw_ratios import calculate_raw_ratio_universe


TEST_DIRECTORY = Path(__file__).resolve().parent
ISTANBUL = timezone(timedelta(hours=3))
AS_OF = datetime(2026, 10, 23, 23, 59, tzinfo=ISTANBUL)


def make_fy_report() -> FinancialReportData:
    values = {
        "TOTAL_CURRENT_ASSETS": 200,
        "TOTAL_CURRENT_LIABILITIES": 100,
        "TOTAL_ASSETS": 1000,
        "EQUITY_ATTRIBUTABLE_TO_OWNERS": 500,
        "CASH_AND_CASH_EQUIVALENTS": 50,
        "REVENUE": 1000,
        "OPERATING_PROFIT": 200,
        "NET_INCOME_ATTRIBUTABLE_TO_OWNERS": 100,
        "CASH_FLOW_FROM_OPERATING_ACTIVITIES": 120,
        "DEPRECIATION_AND_AMORTIZATION": 50,
        "SHORT_TERM_BORROWINGS": 100,
        "CURRENT_PORTION_OF_LONG_TERM_BORROWINGS": 20,
        "LONG_TERM_BORROWINGS": 180,
    }
    available_at = datetime(2026, 3, 1, tzinfo=ISTANBUL)
    return FinancialReportData(
        company_ticker="ASELS",
        year=2025,
        period="FY",
        period_end=date(2025, 12, 31),
        version=1,
        published_at=available_at,
        available_at=available_at,
        is_consolidated=True,
        currency="TRY",
        unit_multiplier=1,
        source_name="TEST",
        source_report_id="ASELS-FY-2025",
        source_url=None,
        items=tuple(
            FinancialItemData(
                statement_type="test",
                item_code=code,
                item_name=code,
                value=Decimal(value),
            )
            for code, value in values.items()
        ),
    )


class RawRatioBatchTests(unittest.TestCase):
    def test_batch_calculates_fixed_number_of_ratios_and_writes_pandas_ready_csv(
        self,
    ) -> None:
        batch = calculate_raw_ratio_universe(
            [make_fy_report()],
            as_of=AS_OF,
            company_codes=["ASELS"],
            max_report_age_days=None,
        )

        self.assertEqual(len(batch.results), 12)
        margin = next(
            result
            for result in batch.results
            if result.ratio_code == "NET_PROFIT_MARGIN"
        )
        self.assertEqual(margin.value, Decimal("0.1"))

        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            output_path = Path(temporary_directory) / "raw_ratios.csv"
            batch.write_csv(output_path)
            with output_path.open("r", encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))

        self.assertEqual(len(rows), 12)
        margin_row = next(
            row for row in rows if row["ratio_code"] == "NET_PROFIT_MARGIN"
        )
        self.assertEqual(margin_row["value"], "0.1")
        self.assertEqual(margin_row["status"], "OK")
        self.assertEqual(margin_row["consolidation_scope"], "consolidated")
        self.assertIn("NET_INCOME_TTM", margin_row["inputs_json"])

    def test_duplicate_company_codes_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "mükerrer"):
            calculate_raw_ratio_universe(
                [],
                as_of=AS_OF,
                company_codes=["ASELS", "asels"],
            )


if __name__ == "__main__":
    unittest.main()

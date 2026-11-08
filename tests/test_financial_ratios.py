import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import MetricIssue, make_metric_snapshot
from src.ratios.results import RatioStatus


ISTANBUL = timezone(timedelta(hours=3))
AS_OF = datetime(2026, 10, 23, 18, 10, tzinfo=ISTANBUL)

BASE_VALUES = {
    "REVENUE_YTD": Decimal("1000"),
    "REVENUE_YTD_PRIOR": Decimal("800"),
    "NET_INCOME_YTD": Decimal("100"),
    "NET_INCOME_YTD_PRIOR": Decimal("80"),
    "CURRENT_ASSETS": Decimal("200"),
    "CURRENT_LIABILITIES": Decimal("100"),
    "TOTAL_ASSETS": Decimal("1100"),
    "OWNER_EQUITY": Decimal("500"),
    "AVERAGE_TOTAL_ASSETS": Decimal("1000"),
    "AVERAGE_OWNER_EQUITY": Decimal("400"),
    "REVENUE_TTM": Decimal("1000"),
    "REVENUE_TTM_LAG_1Y": Decimal("800"),
    "NET_INCOME_TTM": Decimal("100"),
    "NET_INCOME_TTM_LAG_1Y": Decimal("80"),
    "GROSS_FINANCIAL_DEBT": Decimal("300"),
    "NET_DEBT": Decimal("200"),
    "EBITDA_TTM": Decimal("250"),
    "CFO_TTM": Decimal("120"),
    "MARKET_CAP": Decimal("2000"),
    "ENTERPRISE_VALUE": Decimal("2200"),
    "NET_CASH_DIVIDEND": Decimal("50"),
}


class RawFinancialRatioEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = RawRatioEngine()

    def snapshot(
        self,
        company_code: str = "ASELS",
        *,
        values: dict[str, Decimal] | None = None,
        metric_currencies: dict[str, str | None] | None = None,
        issues: dict[str, MetricIssue] | None = None,
    ):
        return make_metric_snapshot(
            company_code=company_code,
            as_of=AS_OF,
            values=BASE_VALUES if values is None else values,
            metric_currencies=metric_currencies,
            issues=issues,
            source_report_ids=("KAP-REPORT-1",),
        )

    def test_all_thirteen_formulas_return_exact_unrounded_decimals(self) -> None:
        expected = {
            "RETURN_ON_EQUITY": Decimal("0.25"),
            "RETURN_ON_ASSETS": Decimal("0.1"),
            "NET_PROFIT_MARGIN": Decimal("0.1"),
            "REVENUE_GROWTH_YOY": Decimal("0.25"),
            "NET_INCOME_GROWTH_YOY": Decimal("0.25"),
            "CURRENT_RATIO": Decimal("2"),
            "DEBT_TO_EQUITY": Decimal("0.6"),
            "NET_DEBT_TO_EBITDA": Decimal("0.8"),
            "CFO_TO_NET_INCOME": Decimal("1.2"),
            "PRICE_TO_EARNINGS": Decimal("20"),
            "PRICE_TO_BOOK": Decimal("4"),
            "EV_TO_EBITDA": Decimal("8.8"),
            "DIVIDEND_YIELD": Decimal("0.025"),
        }

        results = {
            result.ratio_code: result
            for result in self.engine.calculate_all(self.snapshot())
        }

        self.assertEqual(set(results), set(expected))
        for ratio_code, expected_value in expected.items():
            with self.subTest(ratio=ratio_code):
                self.assertEqual(results[ratio_code].status, RatioStatus.OK)
                self.assertEqual(results[ratio_code].value, expected_value)
                self.assertIsInstance(results[ratio_code].value, Decimal)

    def test_engine_does_not_round_repeating_decimal(self) -> None:
        values = dict(BASE_VALUES)
        values["CURRENT_ASSETS"] = Decimal(1)
        values["CURRENT_LIABILITIES"] = Decimal(3)

        result = self.engine.calculate(self.snapshot(values=values), "CURRENT_RATIO")

        self.assertEqual(result.value, Decimal(1) / Decimal(3))

    def test_bank_industrial_ratio_is_not_applicable(self) -> None:
        result = self.engine.calculate(self.snapshot("AKBNK"), "CURRENT_RATIO")

        self.assertEqual(result.status, RatioStatus.NOT_APPLICABLE)
        self.assertIsNone(result.value)

    def test_holding_and_airline_standard_debt_multiples_are_not_applicable(self) -> None:
        for ticker in ("KCHOL", "THYAO"):
            for ratio_code in ("NET_DEBT_TO_EBITDA", "EV_TO_EBITDA"):
                with self.subTest(ticker=ticker, ratio=ratio_code):
                    result = self.engine.calculate(
                        self.snapshot(ticker),
                        ratio_code,
                    )
                    self.assertEqual(result.status, RatioStatus.NOT_APPLICABLE)
                    self.assertIsNone(result.value)

    def test_missing_input_is_not_replaced_with_zero(self) -> None:
        values = dict(BASE_VALUES)
        del values["NET_INCOME_TTM"]
        issue = MetricIssue(
            code="NET_INCOME_TTM",
            status=RatioStatus.MISSING_INPUT,
            reason="KAP kalemi bulunamadı",
        )

        result = self.engine.calculate(
            self.snapshot(values=values, issues={"NET_INCOME_TTM": issue}),
            "RETURN_ON_EQUITY",
        )

        self.assertEqual(result.status, RatioStatus.MISSING_INPUT)
        self.assertIsNone(result.value)
        self.assertIn("KAP kalemi bulunamadı", result.reason)
        self.assertEqual(result.inputs["AVERAGE_OWNER_EQUITY"], Decimal("400"))

    def test_stale_metric_status_is_propagated(self) -> None:
        values = dict(BASE_VALUES)
        del values["NET_INCOME_TTM"]
        issue = MetricIssue(
            code="NET_INCOME_TTM",
            status=RatioStatus.STALE_DATA,
            reason="Finansal rapor yaş sınırını aşıyor",
        )

        result = self.engine.calculate(
            self.snapshot(values=values, issues={"NET_INCOME_TTM": issue}),
            "RETURN_ON_EQUITY",
        )

        self.assertEqual(result.status, RatioStatus.STALE_DATA)

    def test_currency_mismatch_is_rejected(self) -> None:
        result = self.engine.calculate(
            self.snapshot(metric_currencies={"NET_INCOME_TTM": "USD"}),
            "RETURN_ON_EQUITY",
        )

        self.assertEqual(result.status, RatioStatus.CURRENCY_MISMATCH)
        self.assertIsNone(result.value)
        self.assertIn("TRY", result.reason)
        self.assertIn("USD", result.reason)

    def test_zero_or_negative_denominators_are_rejected(self) -> None:
        cases = (
            ("RETURN_ON_EQUITY", "AVERAGE_OWNER_EQUITY", Decimal(0)),
            ("PRICE_TO_EARNINGS", "NET_INCOME_TTM", Decimal("-1")),
            ("EV_TO_EBITDA", "EBITDA_TTM", Decimal(0)),
        )
        for ratio_code, metric_code, invalid_value in cases:
            with self.subTest(ratio=ratio_code):
                values = dict(BASE_VALUES)
                values[metric_code] = invalid_value
                result = self.engine.calculate(
                    self.snapshot(values=values),
                    ratio_code,
                )
                self.assertEqual(
                    result.status,
                    RatioStatus.INVALID_DENOMINATOR,
                )
                self.assertIsNone(result.value)

    def test_negative_net_debt_is_a_valid_net_cash_result(self) -> None:
        values = dict(BASE_VALUES)
        values["NET_DEBT"] = Decimal("-50")

        result = self.engine.calculate(
            self.snapshot(values=values),
            "NET_DEBT_TO_EBITDA",
        )

        self.assertEqual(result.status, RatioStatus.OK)
        self.assertEqual(result.value, Decimal("-0.2"))

    def test_loss_to_profit_transition_is_flagged_without_fake_growth_rate(self) -> None:
        values = dict(BASE_VALUES)
        values["NET_INCOME_YTD_PRIOR"] = Decimal("-25")

        result = self.engine.calculate(
            self.snapshot(values=values),
            "NET_INCOME_GROWTH_YOY",
        )

        self.assertEqual(result.status, RatioStatus.INVALID_DENOMINATOR)
        self.assertIsNone(result.value)
        self.assertIn("TURNAROUND", result.flags)

    def test_required_consolidated_scope_is_enforced(self) -> None:
        snapshot = replace(self.snapshot("THYAO"), is_consolidated=False)

        result = self.engine.calculate(snapshot, "RETURN_ON_EQUITY")

        self.assertEqual(result.status, RatioStatus.SCOPE_MISMATCH)
        self.assertIsNone(result.value)

    def test_sector_snapshot_mismatch_is_rejected(self) -> None:
        snapshot = replace(self.snapshot(), sector_group="bank")

        result = self.engine.calculate(snapshot, "RETURN_ON_EQUITY")

        self.assertEqual(result.status, RatioStatus.SCOPE_MISMATCH)

    def test_sector_caution_and_extension_flags_are_preserved(self) -> None:
        bank_result = self.engine.calculate(self.snapshot("AKBNK"), "PRICE_TO_BOOK")
        reit_result = self.engine.calculate(self.snapshot("EKGYO"), "PRICE_TO_BOOK")

        self.assertEqual(bank_result.status, RatioStatus.OK)
        self.assertIn("SECTOR_CAUTION", bank_result.flags)
        self.assertEqual(reit_result.status, RatioStatus.OK)
        self.assertIn("SECTOR_CAUTION", reit_result.flags)
        self.assertIn("SECTOR_EXTENSION_PENDING", reit_result.flags)

    def test_result_carries_reproducibility_metadata(self) -> None:
        result = self.engine.calculate(self.snapshot(), "PRICE_TO_BOOK")
        record = result.to_record()

        self.assertEqual(result.source_report_ids, ("KAP-REPORT-1",))
        self.assertEqual(result.input_bases["MARKET_CAP"], "provided")
        self.assertEqual(result.input_currencies["OWNER_EQUITY"], "TRY")
        self.assertEqual(result.report_period_end, AS_OF.date())
        self.assertTrue(result.is_consolidated)
        self.assertIsInstance(record["value"], Decimal)
        self.assertEqual(record["status"], "OK")

    def test_unknown_ratio_code_is_rejected(self) -> None:
        with self.assertRaisesRegex(KeyError, "Bilinmeyen rasyo"):
            self.engine.calculate(self.snapshot(), "NOT_A_RATIO")


if __name__ == "__main__":
    unittest.main()

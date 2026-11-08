import unittest

from src.normalization.financial_items import FinancialItemMapper
from src.ratios import load_ratio_catalog


EXPECTED_RATIO_CODES = {
    "RETURN_ON_EQUITY",
    "RETURN_ON_ASSETS",
    "NET_PROFIT_MARGIN",
    "REVENUE_GROWTH_YOY",
    "NET_INCOME_GROWTH_YOY",
    "CURRENT_RATIO",
    "DEBT_TO_EQUITY",
    "NET_DEBT_TO_EBITDA",
    "CFO_TO_NET_INCOME",
    "PRICE_TO_EARNINGS",
    "PRICE_TO_BOOK",
    "EV_TO_EBITDA",
    "DIVIDEND_YIELD",
}


class RatioCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load_ratio_catalog()

    def test_catalog_contains_thirteen_ratios(self) -> None:
        self.assertEqual(self.catalog.expected_ratio_count, 13)
        self.assertEqual(set(self.catalog.ratios), EXPECTED_RATIO_CODES)

    def test_every_ratio_has_sector_notes_and_invalidity_rules(self) -> None:
        for ratio in self.catalog.ratios.values():
            with self.subTest(ratio=ratio.code):
                self.assertTrue(ratio.sector_notes)
                self.assertTrue(ratio.invalid_when)
                self.assertTrue(ratio.inputs)

    def test_market_valuation_ratios_require_market_data(self) -> None:
        for ratio_code in ("PRICE_TO_EARNINGS", "PRICE_TO_BOOK", "EV_TO_EBITDA"):
            with self.subTest(ratio=ratio_code):
                self.assertIn(
                    "market_data",
                    self.catalog.required_sources_for_ratio(ratio_code),
                )

    def test_growth_ratios_require_comparative_statement_support(self) -> None:
        for ratio_code in ("REVENUE_GROWTH_YOY", "NET_INCOME_GROWTH_YOY"):
            with self.subTest(ratio=ratio_code):
                self.assertIn(
                    "kap_comparatives",
                    self.catalog.required_sources_for_ratio(ratio_code),
                )
                self.assertEqual(
                    self.catalog.ratios[ratio_code].availability,
                    "ready_same_filing_comparatives",
                )

    def test_bank_exclusions_are_explicit_for_industrial_ratios(self) -> None:
        industrial_only = (
            "CURRENT_RATIO",
            "DEBT_TO_EQUITY",
            "NET_DEBT_TO_EBITDA",
            "CFO_TO_NET_INCOME",
            "EV_TO_EBITDA",
        )
        for ratio_code in industrial_only:
            with self.subTest(ratio=ratio_code):
                self.assertIn(
                    "bank",
                    self.catalog.ratios[ratio_code].excluded_sector_groups,
                )

    def test_financial_services_exclusions_match_bank_style_economics(self) -> None:
        industrial_only = (
            "CURRENT_RATIO",
            "DEBT_TO_EQUITY",
            "NET_DEBT_TO_EBITDA",
            "CFO_TO_NET_INCOME",
            "EV_TO_EBITDA",
        )
        for ratio_code in industrial_only:
            with self.subTest(ratio=ratio_code):
                self.assertIn(
                    "financial_services",
                    self.catalog.ratios[ratio_code].excluded_sector_groups,
                )

    def test_holding_and_airline_standard_debt_multiples_are_disabled(self) -> None:
        for sector_group in ("holding", "airline"):
            for ratio_code in ("NET_DEBT_TO_EBITDA", "EV_TO_EBITDA"):
                with self.subTest(sector=sector_group, ratio=ratio_code):
                    self.assertIn(
                        sector_group,
                        self.catalog.ratios[ratio_code].excluded_sector_groups,
                    )

    def test_price_to_book_remains_available_for_bank_peer_comparison(self) -> None:
        ratio = self.catalog.ratios["PRICE_TO_BOOK"]

        self.assertIn("bank", ratio.applicable_sector_groups)
        self.assertNotIn("bank", ratio.excluded_sector_groups)

    def test_required_debt_and_depreciation_items_are_mapped(self) -> None:
        mapper = FinancialItemMapper.from_csv()
        self.assertEqual(mapper.standard_code("income_statement", "Grubun Karı (Zararı)"),
                         "NET_INCOME_ATTRIBUTABLE_TO_OWNERS")

        self.assertEqual(
            mapper.standard_code("balance_sheet", "Kısa Vadeli Borçlanmalar"),
            "SHORT_TERM_BORROWINGS",
        )
        self.assertEqual(
            mapper.standard_code(
                "balance_sheet",
                "Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları",
            ),
            "CURRENT_PORTION_OF_LONG_TERM_BORROWINGS",
        )
        self.assertEqual(
            mapper.standard_code("balance_sheet", "Uzun Vadeli Borçlanmalar"),
            "LONG_TERM_BORROWINGS",
        )
        self.assertEqual(
            mapper.standard_code(
                "cash_flow",
                "Amortisman ve İtfa Gideri İle İlgili Düzeltmeler",
            ),
            "DEPRECIATION_AND_AMORTIZATION",
        )
        self.assertEqual(
            mapper.standard_code("balance_sheet", "Ödenmiş Sermaye"),
            "PAID_IN_CAPITAL",
        )


if __name__ == "__main__":
    unittest.main()

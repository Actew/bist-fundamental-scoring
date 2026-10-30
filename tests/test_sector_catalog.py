import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.sectors import (
    RatioStatus,
    SectorCatalogValidationError,
    load_sector_catalog,
)
from src.sectors.catalog import DEFAULT_COMPANY_SECTORS_PATH
from src.services.import_financial_reports import apply_latest_sector_classifications


TEST_DIRECTORY = Path(__file__).resolve().parent
AS_OF = date(2025, 10, 23)


class SectorCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load_sector_catalog()

    def test_fixed_universe_has_thirty_companies_and_expected_sector_counts(self) -> None:
        self.assertEqual(len(self.catalog.company_codes), 30)
        self.assertEqual(
            self.catalog.sector_counts(AS_OF),
            {
                "non_financial": 20,
                "bank": 4,
                "financial_services": 1,
                "reit": 1,
                "holding": 2,
                "airline": 2,
            },
        )

    def test_special_sector_assignments_are_explicit(self) -> None:
        expected = {
            "AKBNK": ("bank", "deposit_bank"),
            "GARAN": ("bank", "deposit_bank"),
            "ISCTR": ("bank", "deposit_bank"),
            "YKBNK": ("bank", "deposit_bank"),
            "DSTKF": ("financial_services", "factoring"),
            "EKGYO": ("reit", "real_estate_investment_trust"),
            "KCHOL": ("holding", "investment_holding"),
            "SAHOL": ("holding", "investment_holding"),
            "PGSUS": ("airline", "passenger_airline"),
            "THYAO": ("airline", "passenger_airline"),
        }
        for ticker, classification in expected.items():
            with self.subTest(ticker=ticker):
                record = self.catalog.classification_for(ticker, AS_OF)
                self.assertEqual(
                    (record.sector_group, record.subsector),
                    classification,
                )

    def test_company_name_does_not_drive_holding_or_airline_profile(self) -> None:
        expected = {
            "PETKM": ("non_financial", "petrochemicals"),
            "TAVHL": ("non_financial", "airport_operator"),
            "ENKAI": ("non_financial", "construction_conglomerate"),
        }
        for ticker, classification in expected.items():
            with self.subTest(ticker=ticker):
                record = self.catalog.classification_for(ticker, AS_OF)
                self.assertEqual(
                    (record.sector_group, record.subsector),
                    classification,
                )

    def test_classification_is_point_in_time_and_starts_on_universe_date(self) -> None:
        with self.assertRaisesRegex(KeyError, "geçerli sektör kaydı yok"):
            self.catalog.classification_for("THYAO", date(2025, 10, 22))

        record = self.catalog.classification_for("THYAO", AS_OF)

        self.assertEqual(record.valid_from, AS_OF)
        self.assertIsNone(record.valid_to)

    def test_every_profile_partitions_all_core_ratios_without_overlap(self) -> None:
        expected_ratios = set(self.catalog.ratio_catalog.ratios)
        for profile in self.catalog.profiles.values():
            with self.subTest(profile=profile.code):
                enabled = set(profile.enabled_ratios)
                disabled = set(profile.disabled_ratios)
                self.assertFalse(enabled & disabled)
                self.assertEqual(enabled | disabled, expected_ratios)
                self.assertLessEqual(set(profile.caution_ratios), enabled)

    def test_bank_preserves_roe_and_price_to_book_but_blocks_industrial_ratios(self) -> None:
        for ratio_code in ("RETURN_ON_EQUITY", "PRICE_TO_BOOK"):
            with self.subTest(ratio=ratio_code):
                result = self.catalog.ratio_applicability(
                    "AKBNK", ratio_code, AS_OF
                )
                self.assertEqual(result.status, RatioStatus.OK)
        self.assertTrue(
            self.catalog.ratio_applicability(
                "AKBNK", "PRICE_TO_BOOK", AS_OF
            ).caution
        )

        for ratio_code in (
            "CURRENT_RATIO",
            "DEBT_TO_EQUITY",
            "NET_DEBT_TO_EBITDA",
            "CFO_TO_NET_INCOME",
            "EV_TO_EBITDA",
        ):
            with self.subTest(ratio=ratio_code):
                result = self.catalog.ratio_applicability(
                    "AKBNK", ratio_code, AS_OF
                )
                self.assertEqual(result.status, RatioStatus.NOT_APPLICABLE)
                self.assertFalse(result.applicable)

    def test_factoring_uses_financial_services_profile(self) -> None:
        profile = self.catalog.profile_for_company("DSTKF", AS_OF)

        self.assertEqual(profile.code, "financial_services")
        self.assertIn("EQUITY_TO_ASSETS", profile.replacement_ratios)
        self.assertEqual(
            self.catalog.ratio_applicability(
                "DSTKF", "NET_DEBT_TO_EBITDA", AS_OF
            ).status,
            RatioStatus.NOT_APPLICABLE,
        )

    def test_reit_profile_blocks_ev_to_ebitda_and_records_nav_ffo_extensions(self) -> None:
        profile = self.catalog.profile_for_company("EKGYO", AS_OF)

        self.assertEqual(profile.code, "reit")
        self.assertIn("NAV_DISCOUNT", profile.replacement_ratios)
        self.assertIn("PRICE_TO_FFO", profile.replacement_ratios)
        self.assertEqual(
            self.catalog.ratio_applicability(
                "EKGYO", "EV_TO_EBITDA", AS_OF
            ).status,
            RatioStatus.NOT_APPLICABLE,
        )

    def test_airline_profile_requires_lease_adjusted_replacements(self) -> None:
        for ticker in ("PGSUS", "THYAO"):
            with self.subTest(ticker=ticker):
                profile = self.catalog.profile_for_company(ticker, AS_OF)
                self.assertIn(
                    "LEASE_ADJUSTED_NET_DEBT_TO_EBITDAR",
                    profile.replacement_ratios,
                )
                for ratio_code in ("NET_DEBT_TO_EBITDA", "EV_TO_EBITDA"):
                    self.assertEqual(
                        self.catalog.ratio_applicability(
                            ticker, ratio_code, AS_OF
                        ).status,
                        RatioStatus.NOT_APPLICABLE,
                    )

    def test_holding_profile_blocks_consolidated_debt_multiples(self) -> None:
        for ticker in ("KCHOL", "SAHOL"):
            with self.subTest(ticker=ticker):
                profile = self.catalog.profile_for_company(ticker, AS_OF)
                self.assertIn("HOLDING_NAV_DISCOUNT", profile.replacement_ratios)
                for ratio_code in (
                    "DEBT_TO_EQUITY",
                    "NET_DEBT_TO_EBITDA",
                    "EV_TO_EBITDA",
                ):
                    self.assertEqual(
                        self.catalog.ratio_applicability(
                            ticker, ratio_code, AS_OF
                        ).status,
                        RatioStatus.NOT_APPLICABLE,
                    )

    def test_insurance_profile_is_present_without_current_constituent(self) -> None:
        profile = self.catalog.profile_for_sector("insurance")

        self.assertEqual(profile.code, "insurance")
        self.assertIn("SOLVENCY_RATIO", profile.replacement_ratios)
        self.assertNotIn("insurance", self.catalog.sector_counts(AS_OF))

    def test_latest_classification_populates_denormalized_company_sector(self) -> None:
        rows = [
            {"ticker": "AKBNK", "sector": None},
            {"ticker": "THYAO", "sector": None},
        ]

        apply_latest_sector_classifications(rows, self.catalog)

        self.assertEqual(rows[0]["sector"], "bank")
        self.assertEqual(rows[1]["sector"], "airline")

    def test_missing_company_classification_is_rejected(self) -> None:
        rows = [{"ticker": "UNKNOWN", "sector": None}]

        with self.assertRaisesRegex(ValueError, "UNKNOWN"):
            apply_latest_sector_classifications(rows, self.catalog)

    def test_overlapping_history_intervals_are_rejected(self) -> None:
        with DEFAULT_COMPANY_SECTORS_PATH.open(
            "r", encoding="utf-8-sig", newline=""
        ) as source:
            reader = csv.DictReader(source)
            fieldnames = tuple(reader.fieldnames or ())
            rows = list(reader)
        duplicate = dict(next(row for row in rows if row["company_code"] == "THYAO"))
        duplicate["valid_from"] = "2026-01-01"
        rows.append(duplicate)

        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            path = Path(temporary_directory) / "company_sector_history.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)

            with self.assertRaisesRegex(
                SectorCatalogValidationError, "aralıkları çakışıyor"
            ):
                load_sector_catalog(company_sectors_path=path)


if __name__ == "__main__":
    unittest.main()

import csv
import tempfile
import unittest
from pathlib import Path

from src.services.import_financial_reports import load_company_rows


TEST_DIRECTORY = Path(__file__).resolve().parent


class LoadCompanyRowsTests(unittest.TestCase):
    def test_company_rows_preserve_official_identity_without_inventing_sector(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            with (dataset_root / "companies.csv").open(
                "w", encoding="utf-8-sig", newline=""
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=("company_code", "company_name", "kap_company_code"),
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "company_code": "thyao",
                        "company_name": "TÜRK HAVA YOLLARI A.O.",
                        "kap_company_code": "1107",
                    }
                )

            rows = load_company_rows(dataset_root)

            self.assertEqual(
                rows,
                [
                    {
                        "ticker": "THYAO",
                        "company_name": "TÜRK HAVA YOLLARI A.O.",
                        "sector": None,
                        "kap_member_id": "1107",
                    }
                ],
            )

    def test_duplicate_tickers_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            with (dataset_root / "companies.csv").open(
                "w", encoding="utf-8-sig", newline=""
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=("company_code", "company_name", "kap_company_code"),
                )
                writer.writeheader()
                writer.writerows(
                    [
                        {
                            "company_code": "THYAO",
                            "company_name": "Türk Hava Yolları",
                            "kap_company_code": "1107",
                        },
                        {
                            "company_code": "thyao",
                            "company_name": "Başka Kayıt",
                            "kap_company_code": "9999",
                        },
                    ]
                )

            with self.assertRaisesRegex(ValueError, "mükerrer"):
                load_company_rows(dataset_root)


if __name__ == "__main__":
    unittest.main()

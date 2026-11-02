import csv
import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from src.normalization.financial_items import FinancialItemMapper
from src.providers.kap_capital import ISTANBUL
from src.ratios.metrics import build_metric_snapshot
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.results import RatioStatus
from src.providers.kap_dataset import (
    REQUIRED_MANIFEST_COLUMNS,
    load_financial_reports,
    load_manifest,
    load_statement_items,
    parse_currency_unit,
    parse_manifest_record,
)


TEST_DIRECTORY = Path(__file__).resolve().parent


VALID_ROW = {
    "company_code": "THYAO",
    "company_name": "TÜRK HAVA YOLLARI A.O.",
    "financial_period": "2025-Q3",
    "period_end": "2025-09-30",
    "report_publication_datetime": "2025-11-05T18:30:00+03:00",
    "statement_type": "balance_sheet",
    "consolidation_scope": "consolidated",
    "version": "1",
    "correction_status": "",
    "kap_disclosure_index": "001234",
    "source_url": "https://www.kap.org.tr/tr/Bildirim/1234",
    "csv_file": "reports/THYAO/2025/Q3/balance_sheet.csv",
    "presentation_currency_unit": "1.000 TL",
    "download_status": "downloaded",
}


def write_manifest(
    dataset_root: Path,
    columns: tuple[str, ...] = REQUIRED_MANIFEST_COLUMNS,
) -> None:
    manifest_path = dataset_root / "manifest.csv"

    with manifest_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerow({column: VALID_ROW[column] for column in columns})


class LoadManifestTests(unittest.TestCase):
    def test_raw_reported_totals_reach_current_ratio_without_inventing_blank_debt(self):
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as directory:
            root = Path(directory)
            path = root / VALID_ROW['csv_file']
            path.parent.mkdir(parents=True)
            with path.open('w', encoding='utf-8-sig', newline='') as stream:
                csv.writer(stream).writerows([
                    ['', 'Cari Dönem', 'Önceki Dönem', '', ''],
                    ['', 'TOPLAM DÖNEN VARLIKLAR', '', '200', '150'],
                    ['', 'TOPLAM DURAN VARLIKLAR', '', '800', '700'],
                    ['', 'TOPLAM VARLIKLAR', '', '1.000', '850'],
                    ['', 'TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER', '', '100', '80'],
                    ['', 'Kısa Vadeli Borçlanmalar', '', '10', '8'],
                    ['', 'Uzun Vadeli Borçlanmalar', '', '20', '18'],
                    ['', 'Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları', '', '', ''],
                ])
            before = path.read_bytes()
            write_manifest(root)
            reports = load_financial_reports(root)
            snapshot = build_metric_snapshot(reports, company_code='THYAO',
                                            as_of=datetime(2025, 11, 23, tzinfo=ISTANBUL))
            result = RawRatioEngine().calculate(snapshot, 'CURRENT_RATIO')
            self.assertEqual(result.status, RatioStatus.OK)
            self.assertEqual(result.value, Decimal(2))
            self.assertEqual(snapshot.metric('CURRENT_ASSETS').value, Decimal('200000'))
            self.assertEqual(snapshot.metric('CURRENT_LIABILITIES').value, Decimal('100000'))
            self.assertIsNone(snapshot.metric('GROSS_FINANCIAL_DEBT'))
            self.assertEqual(snapshot.issue('GROSS_FINANCIAL_DEBT').status, RatioStatus.MISSING_INPUT)
            self.assertEqual(path.read_bytes(), before)

    def test_load_manifest_reads_text_and_preserves_empty_cells(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            write_manifest(dataset_root)

            manifest = load_manifest(dataset_root)

        self.assertEqual(len(manifest), 1)
        self.assertEqual(manifest.loc[0, "company_name"], "TÜRK HAVA YOLLARI A.O.")
        self.assertEqual(manifest.loc[0, "kap_disclosure_index"], "001234")
        self.assertEqual(manifest.loc[0, "correction_status"], "")

    def test_load_manifest_raises_when_file_does_not_exist(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)

            with self.assertRaisesRegex(FileNotFoundError, "manifest.csv"):
                load_manifest(dataset_root)

    def test_load_manifest_lists_missing_required_columns(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            columns = tuple(
                column
                for column in REQUIRED_MANIFEST_COLUMNS
                if column != "company_code"
            )
            write_manifest(dataset_root, columns)

            with self.assertRaisesRegex(ValueError, "company_code"):
                load_manifest(dataset_root)

    def test_parse_manifest_record_converts_values_to_typed_data(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            write_manifest(dataset_root)
            manifest = load_manifest(dataset_root)

            record = parse_manifest_record(manifest.iloc[0], dataset_root)

            self.assertEqual(record.company_code, "THYAO")
            self.assertEqual(record.year, 2025)
            self.assertEqual(record.period, "Q3")
            self.assertEqual(record.period_end, date(2025, 9, 30))
            self.assertEqual(record.version, 1)
            self.assertTrue(record.is_consolidated)
            self.assertEqual(record.published_at.utcoffset(), timedelta(hours=3))
            self.assertEqual(record.source_report_id, "001234")
            self.assertEqual(record.currency, "TRY")
            self.assertEqual(record.unit_multiplier, 1000)

    def test_parse_manifest_record_rejects_path_outside_dataset(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            write_manifest(dataset_root)
            manifest = load_manifest(dataset_root)
            manifest.loc[0, "csv_file"] = "../outside.csv"

            with self.assertRaisesRegex(ValueError, "veri setinin dışına"):
                parse_manifest_record(manifest.iloc[0], dataset_root)

    def test_parse_currency_unit(self) -> None:
        self.assertEqual(parse_currency_unit("TL"), ("TRY", 1))
        self.assertEqual(parse_currency_unit("1.000 TL"), ("TRY", 1000))
        self.assertEqual(parse_currency_unit("1.000.000 TL"), ("TRY", 1_000_000))


class StatementLoadingTests(unittest.TestCase):
    def test_bank_balance_sheet_uses_current_total_column(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            csv_path = dataset_root / VALID_ROW["csv_file"]
            csv_path.parent.mkdir(parents=True)
            with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
                writer = csv.writer(file)
                writer.writerows(
                    [
                        ["", "Cari Dönem 31.03.2025", "Önceki Dönem", "", "", "", "", "", ""],
                        ["", "TP", "YP", "Toplam", "TP", "YP", "Toplam", "", ""],
                        ["", "Nakit ve Nakit Benzerleri", "1.1", "100", "200", "300", "90", "180", "270"],
                    ]
                )
            write_manifest(dataset_root)
            record = parse_manifest_record(load_manifest(dataset_root).iloc[0], dataset_root)
            mapper = FinancialItemMapper.from_csv()

            items = load_statement_items(record, mapper)

            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].item_code, "CASH_AND_CASH_EQUIVALENTS")
            self.assertEqual(items[0].value, Decimal("300"))

    def test_three_statement_rows_are_combined_into_one_report(self) -> None:
        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
            dataset_root = Path(temporary_directory)
            rows = []
            statements = {
                "balance_sheet": ("Nakit ve Nakit Benzerleri", "1.234.567"),
                "income_statement": ("Hasılat", "2.500.000"),
                "cash_flow": ("İŞLETME FAALİYETLERİNDEN NAKİT AKIŞLARI", "300.000"),
            }
            for statement_type, (item_name, value) in statements.items():
                relative_path = Path("reports") / "THYAO" / f"{statement_type}.csv"
                csv_path = dataset_root / relative_path
                csv_path.parent.mkdir(parents=True, exist_ok=True)
                with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
                    writer = csv.writer(file)
                    writer.writerows(
                        [
                            ["", "Cari Dönem", "Önceki Dönem", "", ""],
                            ["", item_name, "", value, "0"],
                        ]
                    )
                row = dict(VALID_ROW)
                row["statement_type"] = statement_type
                row["csv_file"] = relative_path.as_posix()
                rows.append(row)

            with (dataset_root / "manifest.csv").open(
                "w", encoding="utf-8-sig", newline=""
            ) as file:
                writer = csv.DictWriter(file, fieldnames=REQUIRED_MANIFEST_COLUMNS)
                writer.writeheader()
                writer.writerows(rows)

            reports = load_financial_reports(dataset_root)

            self.assertEqual(len(reports), 1)
            self.assertEqual(reports[0].company_ticker, "THYAO")
            self.assertEqual(len(reports[0].items), 3)
            self.assertEqual(
                {item.item_code for item in reports[0].items},
                {
                    "CASH_AND_CASH_EQUIVALENTS",
                    "REVENUE",
                    "CASH_FLOW_FROM_OPERATING_ACTIVITIES",
                },
            )

    def test_unknown_item_gets_stable_code_from_its_name(self) -> None:
        codes = []
        for company_code in ("THYAO", "EREGL"):
            with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as temporary_directory:
                dataset_root = Path(temporary_directory)
                row = dict(VALID_ROW)
                row["company_code"] = company_code
                csv_path = dataset_root / row["csv_file"]
                csv_path.parent.mkdir(parents=True)
                with csv_path.open("w", encoding="utf-8-sig", newline="") as file:
                    csv.writer(file).writerows(
                        [
                            ["", "Cari Dönem", "Önceki Dönem", "", ""],
                            ["", "Şirkete Özel Finansal Kalem", "", "42", "0"],
                        ]
                    )
                write_manifest(dataset_root)
                record = parse_manifest_record(load_manifest(dataset_root).iloc[0], dataset_root)
                item = load_statement_items(record, FinancialItemMapper.from_csv())[0]
                codes.append(item.item_code)

        self.assertEqual(codes[0], codes[1])
        self.assertTrue(codes[0].startswith("RAW_BALANCE_SHEET_"))


if __name__ == "__main__":
    unittest.main()

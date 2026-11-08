import csv
import json
import tempfile
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from scripts.import_datastore import _expand
from src.providers.datastore import (
    DAILY_FIELDS, DataStoreValidationError, read_daily_prices, read_monthly_valuations,
)
from src.services.import_datastore import import_datastore_sources


def valuation_fixture(path, *, unit="(Bin TL)", snapshot="30.06.2025", duplicate=False):
    """Tiny OOXML fixture without a spreadsheet authoring dependency."""
    cells = {"C3": "DEĞERLEME ORANLARI", "C4": f"({snapshot} Tarihi İtibarıyladır)", "D5": unit,
        "D6": "PİYASA DEĞERİ", "E6": "NET KAR\n(SON 4 ÇEYREK)", "G6": "NAKİT NET TEMETTÜ",
        "H6": "ÖZSERMAYE", "K6": "F/K", "M6": "TV (%)", "O6": "PD/DD",
        "A7": "TEST", "C7": "Test Şirketi", "D7": 1234.567, "E7": -100,
        "G7": 0, "H7": 400, "K7": "---  ", "M7": 0, "O7": 3.0864175,
        "A8": "OTHER", "C8": "Other", "D8": 100, "E8": "VY",
        "G8": "VY", "H8": 20, "K8": "VY", "M8": "VY", "O8": 5}
    if duplicate:
        cells["A8"] = "TEST"
    rows = []
    for index in range(1, 9):
        content = []
        for address, value in cells.items():
            if address.lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ") != str(index):
                continue
            if isinstance(value, (int, float)):
                content.append(f'<c r="{address}"><v>{value}</v></c>')
            else:
                content.append(f'<c r="{address}" t="inlineStr"><is><t>{escape(value)}</t></is></c>')
        rows.append(f'<row r="{index}">{"".join(content)}</row>')
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        archive.writestr("_rels/.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        archive.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="sınıf" sheetId="1" r:id="rId1"/></sheets></workbook>')
        archive.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{main}"><dimension ref="A1:O8"/><sheetData>{"".join(rows)}</sheetData></worksheet>')


def daily_fixture(path, *, duplicate=False, zero=False, day="2026-10-23"):
    headers = ["TARIH", "ISLEM  KODU", "BULTEN ADI", "ENSTRUMAN TIPI",
               "OZSERMAYE HALI", "GECICI DURDURMA", *DAILY_FIELDS.values()]
    row = [day, "TEST.E", "Test", "MSPOTEQT", "06", "0",
           "16.370", "16.370", "17", "16", "0" if zero else "16.500", "1000.125", "20"]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(headers)
        writer.writerow(["TRADE DATE"] + ["english"] * (len(headers) - 1))
        writer.writerow(row)
        writer.writerow(["2026-10-26", *row[1:]])
        writer.writerow([day, "TEST.AOF", "Other series", "OTHER", *row[4:]])
        if duplicate:
            writer.writerow(row)


def equity_table_fixture(path, *, typed_date=False, malformed_number=False):
    valuation_fixture(path)
    headers = ["TARIH", "PAY KODU", "BULTEN ADI", "PAZAR", "SEKTOR", "ALT SEKTOR",
               "PIYASA DEGERI", "NET KAR (SON 4 CEYREK)", "OZSERMAYE", "NAKIT NET TEMETTU",
               "F/K", "PD/DD", "TV (%)"]
    rows = [headers, ["DATE"] + ["english"] * 12,
            ["2026-01-31T00:00:00" if typed_date else "31.01.2026", "TEST.E", "Test", "ANA", "S", "SS",
             "12,34.56" if malformed_number else "1,234,567.125", "-100,000", "400,000", "0", "HY", "3.086", "VY"]]
    xml_rows = []
    for number, row in enumerate(rows, 1):
        content = []
        for index, value in enumerate(row):
            address = f"{chr(65+index)}{number}"
            if number == 3 and index == 0 and typed_date:
                content.append(f'<c r="{address}" t="d"><v>{value}</v></c>')
            else:
                content.append(f'<c r="{address}" t="inlineStr"><is><t>{escape(value)}</t></is></c>')
        xml_rows.append(f'<row r="{number}">{"".join(content)}</row>')
    with zipfile.ZipFile(path) as archive:
        entries = {item.filename: archive.read(item) for item in archive.infolist()}
    entries['xl/worksheets/sheet1.xml'] = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<dimension ref="A1:A1"/><sheetData>' + ''.join(xml_rows) + '</sheetData></worksheet>')
    with zipfile.ZipFile(path, 'w') as archive:
        for name, content in entries.items():
            archive.writestr(name, content)


class DataStoreImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_monthly_money_units_markers_and_zero_survive_zip(self):
        xlsx = self.root / "oran202506.xlsx"
        valuation_fixture(xlsx)
        source = self.root / "degoran_M_202506.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.write(xlsx, xlsx.name)
        result = read_monthly_valuations(source)
        first, second = result.records
        self.assertEqual(first["market_cap_try"], Decimal("1234567"))
        self.assertEqual(first["net_income_ttm_try"], Decimal("-100000"))
        self.assertEqual(first["net_cash_dividend_try"], Decimal(0))
        self.assertIsNone(first["pe"])
        self.assertIsNone(second["net_income_ttm_try"])
        self.assertEqual(json.loads(first["missing_fields_json"])["pe"], "---  ")
        self.assertIsNone(first["available_at"])
        self.assertEqual(result.metadata["archive_member"], xlsx.name)

    def test_monthly_rejects_unknown_unit_duplicate_and_wrong_month(self):
        path = self.root / "oran202506.xlsx"
        for options in ({"unit": "TL"}, {"duplicate": True}, {"snapshot": "31.07.2025"}):
            with self.subTest(options=options):
                valuation_fixture(path, **options)
                with self.assertRaises(DataStoreValidationError):
                    read_monthly_valuations(path)

    def test_new_full_try_layout_grouping_markers_dates_dimensions_and_readme(self):
        path = self.root / 'oran202601.xlsx'
        for typed_date in (False, True):
            with self.subTest(typed_date=typed_date):
                equity_table_fixture(path, typed_date=typed_date)
                archive_path = self.root / 'degoran_M_202601.zip'
                with zipfile.ZipFile(archive_path, 'w') as archive:
                    archive.write(path, path.name)
                    archive.writestr('readme.txt', 'HY=Not Calculated')
                result = read_monthly_valuations(archive_path)
                row = result.records[0]
                self.assertEqual(row['market_cap_try'], Decimal('1234567.125'))
                self.assertEqual(row['net_income_ttm_try'], Decimal('-100000'))
                self.assertEqual(row['source_unit_multiplier'], 1)
                self.assertEqual(row['snapshot_date'], date(2026,1,31))
                self.assertEqual(row['company_code'], 'TEST')
                self.assertIsNone(row['pe'])
                self.assertEqual(json.loads(row['missing_fields_json'])['pe'], 'HY')
                self.assertEqual(result.metadata['supplemental_files'][0]['name'], 'readme.txt')
        equity_table_fixture(path, malformed_number=True)
        with self.assertRaises(DataStoreValidationError):
            read_monthly_valuations(path)

    def test_monthly_date_filter_is_independent_of_price_dates(self):
        june, july = self.root/'oran202506.xlsx', self.root/'oran202507.xlsx'
        valuation_fixture(june)
        valuation_fixture(july, snapshot='31.07.2025')
        dataset = import_datastore_sources(valuation_paths=[june,july], company_codes=['TEST'],
            valuation_start=date(2025,7,1), valuation_end=date(2025,7,31),
            price_start=date(2026,1,1), price_end=date(2026,10,23))
        self.assertEqual(len(dataset.monthly_valuations), 1)
        self.assertEqual(dataset.monthly_valuations[0]['snapshot_date'], date(2025,7,31))
        with self.assertRaises(DataStoreValidationError):
            import_datastore_sources(valuation_paths=[june], valuation_start=date(2025,7,1),
                                     valuation_end=date(2025,6,30))

    def test_daily_keeps_decimal_precision_filters_instrument_type_and_keeps_action(self):
        path = self.root / "PP_GUNSONUFIYATHACIM.M.202610.csv"
        daily_fixture(path)
        source = read_daily_prices(path)
        self.assertEqual(len(source.records), 2)
        record = source.records[0]
        self.assertEqual(record["open"], Decimal("16.370"))
        self.assertEqual(record["corporate_action_code"], "06")
        self.assertEqual(record["price_adjustment"], "UNKNOWN")
        self.assertIsNone(record["available_at"])
        self.assertEqual(source.metadata["excluded_non_equity_records"], 1)

    def test_daily_zero_is_preserved_and_flagged(self):
        path = self.root / "daily.csv"
        daily_fixture(path, zero=True)
        record = read_daily_prices(path).records[0]
        self.assertEqual(record["close"], Decimal(0))
        self.assertIn("MISSING_OR_NONPOSITIVE_OHLC", record["quality_flags_json"])

    def test_daily_rejects_duplicate_wrong_month_and_nonfinite(self):
        path = self.root / "PP_GUNSONUFIYATHACIM.M.202610.csv"
        for options in ({"duplicate": True}, {"day": "2026-09-23"}):
            daily_fixture(path, **options)
            with self.assertRaises(DataStoreValidationError):
                read_daily_prices(path)
        daily_fixture(path)
        path.write_text(path.read_text(encoding="utf-8-sig").replace("16.500", "NaN"), encoding="utf-8")
        with self.assertRaises(DataStoreValidationError):
            read_daily_prices(path)

    def test_import_cutoff_coverage_dedup_and_immutable_archive(self):
        path = self.root / "daily.csv"
        daily_fixture(path)
        copy = self.root / "copy.csv"
        copy.write_bytes(path.read_bytes())
        dataset = import_datastore_sources(price_paths=[path, copy], company_codes=["TEST", "KOZAL"],
                                          price_end=date(2026, 10, 23))
        self.assertEqual(len(dataset.daily_prices), 1)
        self.assertEqual(len(dataset.manifest["sources"]), 1)
        manifest = dataset.manifest["sources"][0]
        self.assertEqual(manifest["missing_company_codes"], ["KOZAL"])
        self.assertEqual(manifest["records_outside_price_dates"], 1)
        output = dataset.write(self.root / "result")
        self.assertEqual((output / manifest["archived_path"]).read_bytes(), path.read_bytes())
        with (output / "datastore_daily_prices.csv").open(encoding="utf-8-sig", newline="") as stream:
            record = next(csv.DictReader(stream))
        self.assertEqual(record["open"], "16.370")
        self.assertEqual(record["available_at"], "")
        self.assertIn("market_cap_try", (output / "monthly_valuations.csv").read_text(encoding="utf-8-sig"))
        with self.assertRaises(FileExistsError):
            dataset.write(output)

    def test_overlapping_different_files_fail(self):
        path, other = self.root / "daily.csv", self.root / "other.csv"
        daily_fixture(path)
        daily_fixture(other)
        other.write_text(other.read_text(encoding="utf-8-sig").replace("1000.125", "1001"), encoding="utf-8")
        with self.assertRaises(DataStoreValidationError):
            import_datastore_sources(price_paths=[path, other])

    def test_multiple_months_are_combined_in_date_order(self):
        june, july = self.root / "oran202506.xlsx", self.root / "oran202507.xlsx"
        valuation_fixture(june)
        valuation_fixture(july, snapshot="31.07.2025")
        october = self.root / "PP_GUNSONUFIYATHACIM.M.202610.csv"
        november = self.root / "PP_GUNSONUFIYATHACIM.M.202611.csv"
        daily_fixture(october)
        daily_fixture(november)
        november.write_text(november.read_text(encoding="utf-8-sig").replace("2026-10", "2026-11"),
                            encoding="utf-8")
        dataset = import_datastore_sources(valuation_paths=[july, june],
            price_paths=[november, october], company_codes=["TEST"])
        self.assertEqual([r["snapshot_date"] for r in dataset.monthly_valuations],
                         [date(2025, 6, 30), date(2025, 7, 31)])
        self.assertEqual(len(dataset.daily_prices), 4)
        self.assertEqual(dataset.daily_prices[0]["session_date"], date(2026, 10, 23))
        self.assertEqual(dataset.daily_prices[-1]["session_date"], date(2026, 11, 26))
        with self.assertRaises(DataStoreValidationError):
            import_datastore_sources(price_paths=[october], price_start=date(2026, 11, 1),
                                     price_end=date(2026, 10, 1))

    def test_changed_source_is_not_archived_or_published(self):
        path = self.root / "daily.csv"
        daily_fixture(path)
        dataset = import_datastore_sources(price_paths=[path])
        path.write_text("changed", encoding="utf-8")
        with self.assertRaises(DataStoreValidationError):
            dataset.write(self.root / "result")
        self.assertFalse((self.root / "result").exists())

    def test_directory_discovery_and_multiple_member_zip_rejection(self):
        path = self.root / "pp_gunsonufiyathacim.M.202610.csv"
        daily_fixture(path)
        self.assertEqual(_expand([self.root], "prices"), [path])
        source = self.root / "many.zip"
        with zipfile.ZipFile(source, "w") as archive:
            archive.writestr("one.csv", "x")
            archive.writestr("two.csv", "x")
        with self.assertRaises(DataStoreValidationError):
            read_daily_prices(source)


if __name__ == "__main__":
    unittest.main()

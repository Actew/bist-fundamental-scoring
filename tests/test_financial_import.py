import csv
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from sqlalchemy.sql.selectable import Select

from src.services.import_financial_reports import load_company_rows, import_kap_dataset
from tests.test_ratio_metric_snapshots import make_report


TEST_DIRECTORY = Path(__file__).resolve().parent


class LoadCompanyRowsTests(unittest.TestCase):
    def test_import_writes_metadata_and_effective_availability_on_insert_and_update(self):
        from tests.test_point_in_time import version_pair
        from sqlalchemy.dialects import postgresql
        from src.services.point_in_time import report_known_at
        _,report = version_pair()
        report = replace(report, company_ticker='ASELS', source_name='FORINVEST',
            historical_version_certified=False, observed_at=datetime(2026,11,26,tzinfo=timezone.utc))
        session = MagicMock()
        selected = iter([[('ASELS', 1)], [('FORINVEST', report.source_report_id, 11)]])
        written = []
        def execute(statement, *params):
            result = MagicMock()
            if isinstance(statement, Select): result.all.return_value = next(selected)
            if getattr(getattr(statement, 'table', None), 'name', None) == 'financial_reports':
                written.append(statement.compile(dialect=postgresql.dialect()))
            return result
        session.execute.side_effect = execute
        factory = MagicMock()
        factory.begin.return_value.__enter__.return_value = session
        with patch('src.services.import_financial_reports.load_company_rows', return_value=[{'ticker':'ASELS'}]), \
             patch('src.services.import_financial_reports.apply_latest_sector_classifications'), \
             patch('src.services.import_financial_reports.load_financial_reports', return_value=(report,)):
            import_kap_dataset('unused', session_factory=factory,
                sector_catalog=SimpleNamespace(history_by_ticker={'ASELS':()}))
        self.assertEqual(len(written), 1)
        parameters = written[0].params
        metadata = next(v for k,v in parameters.items() if k.startswith('report_metadata'))
        self.assertIs(metadata['historical_version_certified'], False)
        self.assertEqual(metadata['version_id'], report.version_id)
        self.assertEqual(metadata['observed_at'], report.observed_at.isoformat())
        self.assertEqual(next(v for k,v in parameters.items() if k.startswith('available_at')), report_known_at(report))
        self.assertIn('report_metadata = excluded.report_metadata', str(written[0]))

    def test_import_distinguishes_same_reference_from_two_sources(self):
        kap = replace(make_report(period='FY', period_end=date(2025, 12, 31),
                      available_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
                      values={'TOTAL_ASSETS': 100}, source_report_id='same-reference'), source_name='KAP')
        issuer = replace(kap, source_name='ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY', year=2024,
                         period_end=date(2024, 12, 31))
        session = MagicMock()
        selected = iter([[('ASELS', 1)], [('KAP', 'same-reference', 11),
                         ('ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY', 'same-reference', 12)]])
        inserted_items = []
        def execute(statement, *params):
            result = MagicMock()
            if isinstance(statement, Select):
                result.all.return_value = next(selected)
            if params and isinstance(params[0], list) and params[0] and 'report_id' in params[0][0]:
                inserted_items.extend(params[0])
            return result
        session.execute.side_effect = execute
        factory = MagicMock()
        factory.begin.return_value.__enter__.return_value = session
        sectors = SimpleNamespace(history_by_ticker={'ASELS': ()})
        with patch('src.services.import_financial_reports.load_company_rows', return_value=[{'ticker': 'ASELS'}]), \
             patch('src.services.import_financial_reports.apply_latest_sector_classifications'), \
             patch('src.services.import_financial_reports.load_financial_reports', return_value=(kap, issuer)):
            summary = import_kap_dataset('unused', session_factory=factory, sector_catalog=sectors)
        self.assertEqual(summary.reports_upserted, 2)
        self.assertEqual([i['report_id'] for i in inserted_items], [11, 12])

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

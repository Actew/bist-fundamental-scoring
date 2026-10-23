import unittest
from datetime import date, datetime, timezone

from src.database import SessionLocal
from src.financial_report_queries import get_latest_report_as_of
from src.models import Company, FinancialReport


class FinancialReportQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.session = SessionLocal()
        self.transaction = self.session.begin()

        company = Company(
            ticker="TEST",
            company_name="Test Şirketi",
            sector="Test",
        )
        self.session.add(company)
        self.session.flush()

        first_version = FinancialReport(
            company_id=company.id,
            year=2024,
            period="FY",
            period_end=date(2024, 12, 31),
            version=1,
            published_at=datetime(
                2025, 2, 10, tzinfo=timezone.utc
            ),
            available_at=datetime(
                2025, 2, 10, tzinfo=timezone.utc
            ),
            is_consolidated=True,
            currency="TRY",
            unit_multiplier=1,
            source_name="TEST",
            source_report_id="test-report-v1",
        )

        second_version = FinancialReport(
            company_id=company.id,
            year=2024,
            period="FY",
            period_end=date(2024, 12, 31),
            version=2,
            published_at=datetime(
                2025, 3, 10, tzinfo=timezone.utc
            ),
            available_at=datetime(
                2025, 3, 10, tzinfo=timezone.utc
            ),
            is_consolidated=True,
            currency="TRY",
            unit_multiplier=1,
            source_name="TEST",
            source_report_id="test-report-v2",
        )

        self.session.add_all([first_version, second_version])
        self.session.flush()

        self.company_id = company.id

    def tearDown(self) -> None:
        self.transaction.rollback()
        self.session.close()

    def test_returns_version_known_at_requested_time(self) -> None:
        report_in_february = get_latest_report_as_of(
            session=self.session,
            company_id=self.company_id,
            as_of=datetime(
                2025, 2, 20, tzinfo=timezone.utc
            ),
        )

        report_in_march = get_latest_report_as_of(
            session=self.session,
            company_id=self.company_id,
            as_of=datetime(
                2025, 3, 20, tzinfo=timezone.utc
            ),
        )

        self.assertIsNotNone(report_in_february)
        self.assertIsNotNone(report_in_march)
        self.assertEqual(report_in_february.version, 1)
        self.assertEqual(report_in_march.version, 2)


if __name__ == "__main__":
    unittest.main()
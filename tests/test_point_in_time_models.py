import unittest

from sqlalchemy import CheckConstraint, UniqueConstraint

from src.models import FinancialItem, FinancialReport


class PointInTimeModelTests(unittest.TestCase):
    def test_report_requires_point_in_time_fields(self) -> None:
        columns = FinancialReport.__table__.columns

        self.assertFalse(columns.published_at.nullable)
        self.assertFalse(columns.available_at.nullable)
        self.assertFalse(columns.version.nullable)

    def test_report_keeps_revisions_as_separate_rows(self) -> None:
        unique_constraints = {
            constraint.name: tuple(constraint.columns.keys())
            for constraint in FinancialReport.__table__.constraints
            if isinstance(constraint, UniqueConstraint)
        }

        self.assertEqual(
            unique_constraints["uq_financial_reports_company_period"],
            (
                "company_id",
                "year",
                "period",
                "is_consolidated",
                "version",
            ),
        )

    def test_report_rejects_data_available_before_publication(self) -> None:
        check_constraints = {
            constraint.name: str(constraint.sqltext)
            for constraint in FinancialReport.__table__.constraints
            if isinstance(constraint, CheckConstraint)
        }

        self.assertEqual(
            check_constraints["ck_financial_reports_availability"],
            "available_at >= published_at",
        )

    def test_missing_financial_value_remains_distinct_from_zero(self) -> None:
        self.assertTrue(FinancialItem.__table__.columns.value.nullable)


if __name__ == "__main__":
    unittest.main()

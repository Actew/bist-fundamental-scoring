import unittest
from datetime import date, datetime, timezone

from src.providers.data import FinancialReportData
from src.services.point_in_time import select_report_as_of


def make_report(
    *,
    period: str,
    period_end: date,
    available_at: datetime,
    version: int = 1,
    is_consolidated: bool = True,
) -> FinancialReportData:
    return FinancialReportData(
        company_ticker="THYAO",
        year=period_end.year,
        period=period,
        period_end=period_end,
        version=version,
        published_at=available_at,
        available_at=available_at,
        is_consolidated=is_consolidated,
        currency="TRY",
        unit_multiplier=1,
        source_name="TEST",
        source_report_id=f"{period}-{version}-{is_consolidated}",
        source_url=None,
        items=(),
    )


class PointInTimeSelectionTests(unittest.TestCase):
    def test_future_report_is_not_visible(self) -> None:
        report = make_report(
            period="Q3",
            period_end=date(2025, 9, 30),
            available_at=datetime(2025, 11, 7, tzinfo=timezone.utc),
        )

        selected = select_report_as_of(
            [report],
            datetime(2025, 10, 31, tzinfo=timezone.utc),
        )

        self.assertIsNone(selected)

    def test_latest_version_known_at_the_time_is_selected(self) -> None:
        version_one = make_report(
            period="FY",
            period_end=date(2024, 12, 31),
            available_at=datetime(2025, 2, 10, tzinfo=timezone.utc),
            version=1,
        )
        version_two = make_report(
            period="FY",
            period_end=date(2024, 12, 31),
            available_at=datetime(2025, 3, 10, tzinfo=timezone.utc),
            version=2,
        )

        february = select_report_as_of(
            [version_one, version_two],
            datetime(2025, 2, 20, tzinfo=timezone.utc),
        )
        march = select_report_as_of(
            [version_one, version_two],
            datetime(2025, 3, 20, tzinfo=timezone.utc),
        )

        self.assertEqual(february, version_one)
        self.assertEqual(march, version_two)

    def test_consolidated_is_preferred_for_same_period(self) -> None:
        published_at = datetime(2025, 8, 10, tzinfo=timezone.utc)
        solo = make_report(
            period="H1",
            period_end=date(2025, 6, 30),
            available_at=published_at,
            is_consolidated=False,
        )
        consolidated = make_report(
            period="H1",
            period_end=date(2025, 6, 30),
            available_at=published_at,
            is_consolidated=True,
        )

        selected = select_report_as_of(
            [solo, consolidated],
            datetime(2025, 8, 31, tzinfo=timezone.utc),
        )

        self.assertEqual(selected, consolidated)

    def test_newer_solo_period_beats_older_consolidated_period(self) -> None:
        older_consolidated = make_report(
            period="Q1",
            period_end=date(2025, 3, 31),
            available_at=datetime(2025, 5, 1, tzinfo=timezone.utc),
            is_consolidated=True,
        )
        newer_solo = make_report(
            period="H1",
            period_end=date(2025, 6, 30),
            available_at=datetime(2025, 8, 1, tzinfo=timezone.utc),
            is_consolidated=False,
        )

        selected = select_report_as_of(
            [older_consolidated, newer_solo],
            datetime(2025, 8, 31, tzinfo=timezone.utc),
        )

        self.assertEqual(selected, newer_solo)

    def test_naive_as_of_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "saat dilimi"):
            select_report_as_of([], datetime(2025, 10, 31))


if __name__ == "__main__":
    unittest.main()

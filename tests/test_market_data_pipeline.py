import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from src.providers.market_prices import (
    BorsaPyPriceProvider,
    DailyPriceBar,
    MarketPriceValidationError,
    load_daily_prices,
    write_daily_prices,
)
from src.providers.share_counts import (
    BorsaPyShareCountProvider,
    load_share_counts,
    select_share_count_as_of,
    share_counts_from_kap_reports,
    write_share_counts,
)
from src.providers.data import FinancialItemData, FinancialReportData
from src.services.market_data_pipeline import (
    build_market_data_point,
    download_market_dataset,
    find_missing_price_sessions,
)


ISTANBUL = ZoneInfo("Europe/Istanbul")
FETCHED_AT = datetime(2026, 10, 30, 12, tzinfo=ISTANBUL)
TEST_DIRECTORY = Path(__file__).resolve().parent


def history_frame(
    dates: list[str],
    *,
    factor: str = "1",
) -> pd.DataFrame:
    multiplier = float(factor)
    return pd.DataFrame(
        {
            "Open": [10 * multiplier + index for index in range(len(dates))],
            "High": [12 * multiplier + index for index in range(len(dates))],
            "Low": [9 * multiplier + index for index in range(len(dates))],
            "Close": [11 * multiplier + index for index in range(len(dates))],
            "Volume": [1000 + index for index in range(len(dates))],
        },
        index=pd.DatetimeIndex(dates, tz="Europe/Istanbul", name="Date"),
    )


class FakeTicker:
    def __init__(
        self,
        adjusted: pd.DataFrame,
        raw: pd.DataFrame,
        *,
        splits: pd.DataFrame | None = None,
        current_shares: int = 200,
    ) -> None:
        self.adjusted = adjusted
        self.raw = raw
        self.calls: list[dict[str, object]] = []
        self._splits = splits
        self._info = {"sharesOutstanding": current_shares}

    def history(self, **kwargs):
        self.calls.append(kwargs)
        return self.adjusted if kwargs["adjust"] else self.raw

    @property
    def splits(self) -> pd.DataFrame:
        assert self._splits is not None
        return self._splits

    @property
    def info(self):
        return self._info


def make_bar(ticker: str, day: date, close: str) -> DailyPriceBar:
    close_value = Decimal(close)
    return DailyPriceBar(
        company_code=ticker,
        session_date=day,
        available_at=datetime.combine(
            day,
            datetime.min.time().replace(hour=18, minute=10),
            tzinfo=ISTANBUL,
        ),
        raw_open=close_value,
        raw_high=close_value + Decimal(1),
        raw_low=close_value - Decimal(1),
        raw_close=close_value,
        adjusted_open=close_value,
        adjusted_high=close_value + Decimal(1),
        adjusted_low=close_value - Decimal(1),
        adjusted_close=close_value,
        raw_volume=Decimal(1000),
        adjusted_volume=Decimal(1000),
        currency="TRY",
        source_name="TEST",
        source_url="https://example.invalid/prices",
        fetched_at=FETCHED_AT,
    )


class MarketPriceProviderTests(unittest.TestCase):
    def test_provider_keeps_raw_and_adjusted_prices_separate(self) -> None:
        dates = ["2025-10-20 09:00", "2025-10-21 09:00"]
        fake = FakeTicker(
            adjusted=history_frame(dates, factor="1"),
            raw=history_frame(dates, factor="2"),
        )
        provider = BorsaPyPriceProvider(
            ticker_factory=lambda _: fake,
            now=lambda: FETCHED_AT,
        )

        bars = provider.fetch(
            "asels",
            start_date=date(2025, 10, 20),
            end_date=date(2025, 10, 21),
        )

        self.assertEqual(len(bars), 2)
        self.assertEqual(bars[0].company_code, "ASELS")
        self.assertEqual(bars[0].adjusted_close, Decimal("11.0"))
        self.assertEqual(bars[0].raw_close, Decimal("22.0"))
        self.assertEqual(bars[0].available_at.hour, 18)
        self.assertEqual(fake.calls[0]["end"], "2025-10-22")
        self.assertTrue(fake.calls[0]["adjust"])
        self.assertFalse(fake.calls[1]["adjust"])

    def test_mismatched_raw_and_adjusted_sessions_are_rejected(self) -> None:
        fake = FakeTicker(
            adjusted=history_frame(["2025-10-20 09:00"]),
            raw=history_frame(["2025-10-21 09:00"]),
        )
        provider = BorsaPyPriceProvider(
            ticker_factory=lambda _: fake,
            now=lambda: FETCHED_AT,
        )

        with self.assertRaisesRegex(MarketPriceValidationError, "uyuşmuyor"):
            provider.fetch(
                "ASELS",
                start_date=date(2025, 10, 20),
                end_date=date(2025, 10, 21),
            )

    def test_price_csv_round_trip_preserves_decimal_values(self) -> None:
        bars = (make_bar("ASELS", date(2025, 10, 20), "10.125"),)

        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as directory:
            path = Path(directory) / "prices.csv"
            write_daily_prices(bars, path)
            loaded = load_daily_prices(path)

        self.assertEqual(loaded, bars)
        self.assertEqual(loaded[0].raw_close, Decimal("10.125"))


class ShareCountProviderTests(unittest.TestCase):
    def test_capital_history_produces_point_in_time_share_counts(self) -> None:
        splits = pd.DataFrame(
            {"Capital": [100, 200]},
            index=pd.to_datetime(["2024-01-01", "2025-06-01"]),
        )
        fake = FakeTicker(
            adjusted=history_frame(["2025-10-20 09:00"]),
            raw=history_frame(["2025-10-20 09:00"]),
            splits=splits,
            current_shares=200,
        )
        provider = BorsaPyShareCountProvider(
            ticker_factory=lambda _: fake,
            now=lambda: FETCHED_AT,
        )

        records = provider.fetch("ASELS")

        self.assertEqual(len(records), 2)
        self.assertEqual(records[-1].shares_outstanding, Decimal("200"))
        self.assertEqual(records[-1].validation_status, "CURRENT_MATCH")
        self.assertEqual(
            select_share_count_as_of(
                records,
                company_code="ASELS",
                as_of=date(2025, 5, 31),
            ).shares_outstanding,
            Decimal("100"),
        )

    def test_share_count_csv_round_trip(self) -> None:
        splits = pd.DataFrame(
            {"Capital": [100]},
            index=pd.to_datetime(["2024-01-01"]),
        )
        fake = FakeTicker(
            adjusted=history_frame(["2025-10-20 09:00"]),
            raw=history_frame(["2025-10-20 09:00"]),
            splits=splits,
            current_shares=100,
        )
        records = BorsaPyShareCountProvider(
            ticker_factory=lambda _: fake,
            now=lambda: FETCHED_AT,
        ).fetch("ASELS")

        with tempfile.TemporaryDirectory(dir=TEST_DIRECTORY) as directory:
            path = Path(directory) / "shares.csv"
            write_share_counts(records, path)
            loaded = load_share_counts(path)

        self.assertEqual(loaded, records)

    def test_kap_paid_in_capital_is_an_official_fallback_without_lookahead(
        self,
    ) -> None:
        available_at = datetime(2024, 11, 1, 20, tzinfo=ISTANBUL)
        report = FinancialReportData(
            company_ticker="ASTOR",
            year=2024,
            period="Q3",
            period_end=date(2024, 9, 30),
            version=1,
            published_at=available_at,
            available_at=available_at,
            is_consolidated=False,
            currency="TRY",
            unit_multiplier=1000,
            source_name="KAP",
            source_report_id="KAP-1",
            source_url="https://www.kap.org.tr/tr/Bildirim/1",
            items=(
                FinancialItemData(
                    statement_type="balance_sheet",
                    item_code="PAID_IN_CAPITAL",
                    item_name="Ödenmiş Sermaye",
                    value=Decimal("998000"),
                ),
            ),
        )

        records = share_counts_from_kap_reports(
            [report],
            company_code="ASTOR",
            fetched_at=FETCHED_AT,
        )

        self.assertEqual(records[0].shares_outstanding, Decimal("998000000"))
        self.assertEqual(records[0].validation_status, "KAP_REPORTED")
        self.assertIsNone(
            select_share_count_as_of(
                records,
                company_code="ASTOR",
                as_of=datetime(2024, 11, 1, 19, tzinfo=ISTANBUL),
            )
        )
        self.assertEqual(
            select_share_count_as_of(
                records,
                company_code="ASTOR",
                as_of=datetime(2024, 11, 1, 21, tzinfo=ISTANBUL),
            ).source_id,
            "KAP-1",
        )


class MarketDatasetTests(unittest.TestCase):
    def test_gap_detection_only_flags_dates_inside_symbol_lifetime(self) -> None:
        bars = (
            make_bar("ASELS", date(2025, 10, 20), "10"),
            make_bar("ASELS", date(2025, 10, 21), "11"),
            make_bar("GARAN", date(2025, 10, 20), "20"),
            make_bar("GARAN", date(2025, 10, 22), "22"),
        )

        gaps = find_missing_price_sessions(bars)

        self.assertEqual(
            [(gap.company_code, gap.session_date) for gap in gaps],
            [("GARAN", date(2025, 10, 21))],
        )

    def test_price_and_share_history_build_market_cap_input_without_lookahead(
        self,
    ) -> None:
        price_bars = (
            make_bar("ASELS", date(2025, 10, 20), "10"),
            make_bar("ASELS", date(2025, 10, 21), "12"),
        )
        splits = pd.DataFrame(
            {"Capital": [100]},
            index=pd.to_datetime(["2024-01-01"]),
        )
        fake = FakeTicker(
            adjusted=history_frame(["2025-10-20 09:00"]),
            raw=history_frame(["2025-10-20 09:00"]),
            splits=splits,
            current_shares=100,
        )
        shares = BorsaPyShareCountProvider(
            ticker_factory=lambda _: fake,
            now=lambda: FETCHED_AT,
        ).fetch("ASELS")
        as_of = datetime(2025, 10, 21, 12, tzinfo=ISTANBUL)

        point = build_market_data_point(
            price_bars,
            shares,
            company_code="ASELS",
            as_of=as_of,
        )

        self.assertIsNotNone(point)
        self.assertEqual(point.session_date, date(2025, 10, 20))
        self.assertEqual(point.raw_close_price, Decimal("10"))
        self.assertEqual(point.shares_outstanding, Decimal("100"))
        self.assertFalse(point.price_verified)
        self.assertFalse(point.shares_verified)

        # Güncel profil eşleşmesi tarihsel doğrulama değildir.
        verified_price = replace(price_bars[0], raw_verified=True,
                                 verification_source="independent-raw-price")
        current_match = build_market_data_point(
            [verified_price], shares, company_code="ASELS", as_of=as_of,
        )
        self.assertTrue(current_match.price_verified)
        self.assertFalse(current_match.shares_verified)

        verified_shares = replace(
            shares[0], validation_status="VERIFIED", share_class_verified=True,
            nominal_value_verified=True, verification_source="official-share-evidence",
            verified_through=date(2025, 10, 20),
            legal_share_nominal_value=Decimal("0.01"),
            quantity_basis="QUOTED_NOMINAL_UNITS",
            valuation_scope="SINGLE_PRICE_ISSUER",
        )
        accepted = build_market_data_point(
            [verified_price], [verified_shares], company_code="ASELS", as_of=as_of,
        )
        self.assertTrue(accepted.shares_verified)
        # A 0.01 TRY legal share does not change a 1 TRY quoted-unit count.
        self.assertEqual(accepted.shares_outstanding, Decimal("100"))
        with self.assertRaisesRegex(ValueError, "tek fiyatlı"):
            replace(verified_shares, valuation_scope="ONE_SHARE_CLASS_ONLY")
        with self.assertRaisesRegex(ValueError, "tek fiyatlı"):
            replace(verified_shares, quantity_basis="LEGAL_SHARES")
        expired = replace(verified_shares, verified_through=date(2025, 10, 19))
        rejected = build_market_data_point(
            [verified_price], [expired], company_code="ASELS", as_of=as_of,
        )
        self.assertFalse(rejected.shares_verified)

    def test_batch_continues_when_one_company_fails(self) -> None:
        class FakePriceProvider:
            def fetch(self, ticker, *, start_date, end_date):
                if ticker == "GARAN":
                    raise RuntimeError("source unavailable")
                return (make_bar(ticker, start_date, "10"),)

        splits = pd.DataFrame(
            {"Capital": [100]},
            index=pd.to_datetime(["2024-01-01"]),
        )

        class FakeShareProvider:
            def fetch(self, ticker):
                fake = FakeTicker(
                    adjusted=history_frame(["2025-10-20 09:00"]),
                    raw=history_frame(["2025-10-20 09:00"]),
                    splits=splits,
                    current_shares=100,
                )
                return BorsaPyShareCountProvider(
                    ticker_factory=lambda _: fake,
                    now=lambda: FETCHED_AT,
                ).fetch(ticker)

        dataset = download_market_dataset(
            ["ASELS", "GARAN"],
            start_date=date(2025, 10, 20),
            end_date=date(2025, 10, 21),
            price_provider=FakePriceProvider(),
            share_provider=FakeShareProvider(),
            attempts=1,
        )

        self.assertEqual(dataset.successful_price_companies, 1)
        self.assertEqual(dataset.successful_share_companies, 2)
        self.assertEqual(dataset.manifest[1].price_status, "failed")
        self.assertIn("source unavailable", dataset.manifest[1].price_error)


class PortfolioInputAuditTests(unittest.TestCase):
    def test_ex_date_on_entry_is_excluded_and_on_exit_belongs_to_old_holder(self):
        from scripts.audit_market_data import holding_event_eligible
        entry,exitday=date(2026,3,24),date(2026,4,24)
        self.assertFalse(holding_event_eligible(entry,entry,exitday))
        self.assertTrue(holding_event_eligible(entry,exitday,exitday))
        self.assertFalse(holding_event_eligible(entry,date(2026,4,25),exitday))

    def test_reviewed_calendar_matches_full_period_and_half_days(self):
        from scripts.audit_market_data import expected_sessions, HALF_DAYS
        sessions=expected_sessions(date(2025,10,23),date(2026,10,23))
        self.assertEqual(len(sessions),252)
        self.assertIn(date(2025,10,28),sessions)
        self.assertIn(date(2026,3,19),sessions)
        self.assertIn(date(2026,5,26),sessions)
        self.assertIn(date(2026,5,26),HALF_DAYS)
        for day in (date(2025,10,29),date(2026,3,20),date(2026,5,27),date(2026,5,28),date(2026,5,29)):
            self.assertNotIn(day,sessions)
        with self.assertRaises(ValueError): expected_sessions(date(2027,1,1),date(2027,1,2))

    def test_cash_and_bonus_events_remain_distinct_and_multi_codes_supported(self):
        from scripts.audit_market_data import corporate_actions
        self.assertEqual(corporate_actions('03-06'),('BONUS_ISSUE','CASH_DIVIDEND'))
        self.assertEqual(corporate_actions(''),())
        self.assertEqual(corporate_actions('00'),())
        self.assertEqual(corporate_actions('77'),('UNKNOWN_CODE:77',))

    def test_price_checks_do_not_approve_missing_or_invalid_execution_values(self):
        from scripts.audit_market_data import price_issues
        row=dict(open='10',high='11',low='9',close='10.5',traded_volume='100',
                 traded_value_try='1050',suspended_code='0')
        self.assertEqual(price_issues(row),())
        for field,value,issue in [('open','','INVALID_OPEN'),('close','0','NONPOSITIVE_PRICE'),
                                  ('close','NaN','INVALID_CLOSE'),('low','10.4','INCONSISTENT_OHLC'),
                                  ('traded_volume','0','ZERO_TRADED_VOLUME'),
                                  ('suspended_code','1','SUSPENSION_FLAG')]:
            with self.subTest(field=field,value=value):
                self.assertIn(issue,price_issues(dict(row,**{field:value})))


if __name__ == "__main__":
    unittest.main()

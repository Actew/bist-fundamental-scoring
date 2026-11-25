import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from src.providers.data import FinancialItemData, FinancialReportData
from src.ratios.metrics import MarketDataPoint, build_metric_snapshot
from src.ratios.results import RatioStatus


ISTANBUL = timezone(timedelta(hours=3))
AS_OF = datetime(2026, 10, 23, 18, 10, tzinfo=ISTANBUL)


def _mavi_report(year,period,value,available_at,*,comparative=None):
    from src.company_data_rules import fiscal_period
    current=fiscal_period('MAVI',year,period)
    prior=fiscal_period('MAVI',year-1,period) if comparative is not None else None
    report=make_report(company_code='MAVI',period=period,period_end=current.end,
                       available_at=available_at,values={'REVENUE':value})
    item=FinancialItemData('income_statement','REVENUE','Hasılat',Decimal(value),
        current.start,current.end,Decimal(comparative) if comparative is not None else None,
        prior.start if prior else None,prior.end if prior else None,
        'same_filing_reported_comparative' if prior else '')
    return replace(report,year=year,items=(item,))


def test_mavi_calendar_maps_fiscal_label_without_using_calendar_quarter_ends():
    from src.company_data_rules import fiscal_period
    assert fiscal_period('MAVI',2025,'FY').end==date(2026,1,31)
    assert fiscal_period('MAVI',2026,'H1').start==date(2026,2,1)
    assert fiscal_period('MAVI',2026,'H1').end==date(2026,7,31)
    assert fiscal_period('MAVI',2026,'Q3').end==date(2026,10,31)
    assert fiscal_period('ASELS',2026,'H1').end==date(2026,6,30)


def test_mavi_ttm_and_same_filing_growth_use_actual_fiscal_dates():
    from src.sectors import load_sector_catalog
    reports=(
        _mavi_report(2025,'H1','400',datetime(2025,9,15,tzinfo=ISTANBUL)),
        _mavi_report(2025,'FY','1000',datetime(2026,4,10,tzinfo=ISTANBUL)),
        _mavi_report(2026,'H1','600',datetime(2026,9,16,tzinfo=ISTANBUL),comparative='400'))
    s=build_metric_snapshot(reports,company_code='MAVI',as_of=AS_OF,
        sector_catalog=load_sector_catalog(universe_id='bist50_2025_10_23'))
    assert s.report_period_end==date(2026,7,31)
    assert s.metrics['REVENUE_TTM'].value==1200  # 600 + Jan-2026 FY 1000 - Jul-2025 H1 400.
    assert s.metrics['REVENUE_YTD'].value==600 and s.metrics['REVENUE_YTD_PRIOR'].value==400
    assert s.metrics['REVENUE_YTD_PRIOR'].period_end==date(2025,7,31)


def test_mavi_future_fiscal_period_cannot_enter_october_23_selection():
    from src.sectors import load_sector_catalog
    reports=(_mavi_report(2026,'H1','600',datetime(2026,9,16,tzinfo=ISTANBUL)),
             _mavi_report(2026,'Q3','9999',datetime(2026,12,1,tzinfo=ISTANBUL)))
    s=build_metric_snapshot(reports,company_code='MAVI',as_of=AS_OF,
        sector_catalog=load_sector_catalog(universe_id='bist50_2025_10_23'))
    assert s.report_period_end==date(2026,7,31)
    assert all('9999'!=str(m.value) for m in s.metrics.values())


def test_mavi_wrong_september_end_fails_instead_of_silently_restamping_report():
    from src.sectors import load_sector_catalog
    report=_mavi_report(2026,'Q3','900',datetime(2026,11,1,tzinfo=ISTANBUL))
    report=replace(report,period_end=date(2026,9,30))
    with __import__('pytest').raises(ValueError,match='fiscal calendar'):
        build_metric_snapshot((report,),company_code='MAVI',as_of=AS_OF,
            sector_catalog=load_sector_catalog(universe_id='bist50_2025_10_23'))


def test_mavi_fy_average_balances_use_prior_actual_january_end():
    from src.sectors import load_sector_catalog
    old=make_report(company_code='MAVI',period='FY',period_end=date(2025,1,31),
        available_at=datetime(2025,4,1,tzinfo=ISTANBUL),values={'TOTAL_ASSETS':1000,'EQUITY_ATTRIBUTABLE_TO_OWNERS':500,'REVENUE':800})
    current=make_report(company_code='MAVI',period='FY',period_end=date(2026,1,31),
        available_at=datetime(2026,4,1,tzinfo=ISTANBUL),values={'TOTAL_ASSETS':1200,'EQUITY_ATTRIBUTABLE_TO_OWNERS':600,'REVENUE':1000})
    s=build_metric_snapshot((replace(old,year=2024),replace(current,year=2025)),company_code='MAVI',
        as_of=AS_OF,max_report_age_days=None,sector_catalog=load_sector_catalog(universe_id='bist50_2025_10_23'))
    assert s.metrics['AVERAGE_TOTAL_ASSETS'].value==1100
    assert s.metrics['AVERAGE_OWNER_EQUITY'].value==550


def make_report(
    *,
    company_code: str = "ASELS",
    period: str,
    period_end: date,
    available_at: datetime,
    values: dict[str, int | str | Decimal],
    version: int = 1,
    is_consolidated: bool = True,
    currency: str = "TRY",
    unit_multiplier: int = 1,
    source_report_id: str | None = None,
) -> FinancialReportData:
    report_id = source_report_id or (
        f"{company_code}-{period_end.isoformat()}-v{version}-"
        f"{'C' if is_consolidated else 'S'}"
    )
    return FinancialReportData(
        company_ticker=company_code,
        year=period_end.year,
        period=period,
        period_end=period_end,
        version=version,
        published_at=available_at,
        available_at=available_at,
        is_consolidated=is_consolidated,
        currency=currency,
        unit_multiplier=unit_multiplier,
        source_name="TEST",
        source_report_id=report_id,
        source_url=None,
        measurement_regime='nominal',
        measurement_evidence=('independent-nominal-test-fixture',),
        items=tuple(
            FinancialItemData(
                statement_type="test",
                item_code=code,
                item_name=code,
                value=value if isinstance(value, Decimal) else Decimal(str(value)),
            )
            for code, value in values.items()
        ),
    )


def complete_fy_values(*, current_assets: int = 200) -> dict[str, int]:
    return {
        "TOTAL_CURRENT_ASSETS": current_assets,
        "TOTAL_CURRENT_LIABILITIES": 100,
        "TOTAL_ASSETS": 1200,
        "EQUITY_ATTRIBUTABLE_TO_OWNERS": 500,
        "CASH_AND_CASH_EQUIVALENTS": 50,
        "REVENUE": 1000,
        "OPERATING_PROFIT": 200,
        "NET_INCOME_ATTRIBUTABLE_TO_OWNERS": 100,
        "CASH_FLOW_FROM_OPERATING_ACTIVITIES": 120,
        "DEPRECIATION_AND_AMORTIZATION": 50,
        "SHORT_TERM_BORROWINGS": 100,
        "CURRENT_PORTION_OF_LONG_TERM_BORROWINGS": 20,
        "LONG_TERM_BORROWINGS": 180,
    }


def market_point(
    *,
    company_code: str = "ASELS",
    session_date: date = date(2026, 10, 23),
    available_at: datetime = AS_OF,
    currency: str = "TRY",
) -> MarketDataPoint:
    return MarketDataPoint(
        company_code=company_code,
        session_date=session_date,
        available_at=available_at,
        raw_close_price=Decimal("10"),
        shares_outstanding=Decimal("100"),
        currency=currency,
        source_name="TEST_MARKET",
        source_url="https://example.invalid/market",
        price_verified=True,
        shares_verified=True,
        verification_sources=("TEST_VERIFIED_FIXTURE",),
    )


class RatioMetricSnapshotTests(unittest.TestCase):
    def test_unverified_market_inputs_never_produce_market_cap(self) -> None:
        for price_verified, shares_verified, sources in (
            (False, False, ()),
            (True, False, ("price-evidence",)),
            (False, True, ("share-evidence",)),
            (True, True, ()),
        ):
            with self.subTest(price=price_verified, shares=shares_verified, sources=sources):
                point = replace(market_point(), price_verified=price_verified,
                                shares_verified=shares_verified, verification_sources=sources)
                snapshot = build_metric_snapshot([], company_code="ASELS", as_of=AS_OF,
                                                 market_data=point)
                self.assertNotIn("MARKET_CAP", snapshot.metrics)
                self.assertNotIn("ENTERPRISE_VALUE", snapshot.metrics)
                self.assertEqual(snapshot.issues["MARKET_CAP"].status,
                                 RatioStatus.UNVERIFIED_INPUT)

    def test_ttm_averages_and_unit_multiplier_are_exact(self) -> None:
        current = make_report(
            period="H1",
            period_end=date(2026, 6, 30),
            available_at=datetime(2026, 8, 10, tzinfo=ISTANBUL),
            unit_multiplier=1000,
            values={
                "TOTAL_CURRENT_ASSETS": 200,
                "TOTAL_CURRENT_LIABILITIES": 100,
                "TOTAL_ASSETS": 1200,
                "EQUITY_ATTRIBUTABLE_TO_OWNERS": 500,
                "CASH_AND_CASH_EQUIVALENTS": 50,
                "REVENUE": 60,
                "OPERATING_PROFIT": 20,
                "NET_INCOME_ATTRIBUTABLE_TO_OWNERS": 12,
                "CASH_FLOW_FROM_OPERATING_ACTIVITIES": 15,
                "DEPRECIATION_AND_AMORTIZATION": 5,
                "SHORT_TERM_BORROWINGS": 10,
                "CURRENT_PORTION_OF_LONG_TERM_BORROWINGS": 5,
                "LONG_TERM_BORROWINGS": 35,
            },
        )
        previous_fy = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 10, tzinfo=ISTANBUL),
            unit_multiplier=1000,
            values={
                "REVENUE": 100,
                "OPERATING_PROFIT": 30,
                "NET_INCOME_ATTRIBUTABLE_TO_OWNERS": 20,
                "CASH_FLOW_FROM_OPERATING_ACTIVITIES": 25,
                "DEPRECIATION_AND_AMORTIZATION": 8,
            },
        )
        previous_h1 = make_report(
            period="H1",
            period_end=date(2025, 6, 30),
            available_at=datetime(2025, 8, 10, tzinfo=ISTANBUL),
            unit_multiplier=1000,
            values={
                "TOTAL_ASSETS": 1000,
                "EQUITY_ATTRIBUTABLE_TO_OWNERS": 400,
                "REVENUE": 40,
                "OPERATING_PROFIT": 10,
                "NET_INCOME_ATTRIBUTABLE_TO_OWNERS": 8,
                "CASH_FLOW_FROM_OPERATING_ACTIVITIES": 5,
                "DEPRECIATION_AND_AMORTIZATION": 3,
            },
        )

        snapshot = build_metric_snapshot(
            [current, previous_fy, previous_h1],
            company_code="ASELS",
            as_of=AS_OF,
            max_report_age_days=None,
        )

        expected = {
            "CURRENT_ASSETS": Decimal("200000"),
            "AVERAGE_TOTAL_ASSETS": Decimal("1100000"),
            "AVERAGE_OWNER_EQUITY": Decimal("450000"),
            "REVENUE_TTM": Decimal("120000"),
            "OPERATING_PROFIT_TTM": Decimal("40000"),
            "NET_INCOME_TTM": Decimal("24000"),
            "CFO_TTM": Decimal("35000"),
            "D_AND_A_TTM": Decimal("10000"),
            "EBITDA_TTM": Decimal("50000"),
            "GROSS_FINANCIAL_DEBT": Decimal("50000"),
            "NET_DEBT": Decimal("0"),
        }
        for code, value in expected.items():
            with self.subTest(metric=code):
                self.assertEqual(snapshot.metrics[code].value, value)
        self.assertEqual(
            snapshot.metrics["REVENUE_TTM"].basis,
            "ttm_ytd_plus_previous_fy_minus_previous_ytd",
        )
        self.assertEqual(
            snapshot.metrics["REVENUE_TTM"].source_ids,
            (
                current.source_report_id,
                previous_fy.source_report_id,
                previous_h1.source_report_id,
            ),
        )

    def test_future_report_and_future_correction_do_not_leak(self) -> None:
        version_one = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            version=1,
            values=complete_fy_values(current_assets=200),
        )
        version_two = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 4, 1, tzinfo=ISTANBUL),
            version=2,
            values=complete_fy_values(current_assets=250),
        )

        march_snapshot = build_metric_snapshot(
            [version_one, version_two],
            company_code="ASELS",
            as_of=datetime(2026, 3, 15, tzinfo=ISTANBUL),
            max_report_age_days=None,
        )
        april_snapshot = build_metric_snapshot(
            [version_one, version_two],
            company_code="ASELS",
            as_of=datetime(2026, 4, 15, tzinfo=ISTANBUL),
            max_report_age_days=None,
        )

        self.assertEqual(
            march_snapshot.metrics["CURRENT_ASSETS"].value,
            Decimal("200"),
        )
        self.assertEqual(
            march_snapshot.metrics["CURRENT_ASSETS"].source_ids,
            (version_one.source_report_id,),
        )
        self.assertEqual(
            april_snapshot.metrics["CURRENT_ASSETS"].value,
            Decimal("250"),
        )
        self.assertEqual(
            april_snapshot.metrics["CURRENT_ASSETS"].source_ids,
            (version_two.source_report_id,),
        )

    def test_market_data_remains_available_when_no_financial_report_exists(self) -> None:
        future_report = make_report(
            period="Q3",
            period_end=date(2026, 9, 30),
            available_at=datetime(2026, 11, 10, tzinfo=ISTANBUL),
            values=complete_fy_values(),
        )

        snapshot = build_metric_snapshot(
            [future_report],
            company_code="ASELS",
            as_of=AS_OF,
            market_data=market_point(),
        )

        self.assertIsNone(snapshot.report_period_end)
        self.assertEqual(snapshot.metrics["MARKET_CAP"].value, Decimal("1000"))
        self.assertEqual(
            snapshot.issues["NET_INCOME_TTM"].status,
            RatioStatus.MISSING_INPUT,
        )

    def test_consolidated_required_profile_rejects_solo_report(self) -> None:
        solo = make_report(
            company_code="THYAO",
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            is_consolidated=False,
            values=complete_fy_values(),
        )

        snapshot = build_metric_snapshot(
            [solo],
            company_code="THYAO",
            as_of=AS_OF,
            max_report_age_days=None,
        )

        self.assertIsNone(snapshot.report_period_end)
        self.assertEqual(
            snapshot.issues["OWNER_EQUITY"].status,
            RatioStatus.MISSING_INPUT,
        )

    def test_ttm_never_combines_consolidated_and_solo_reports(self) -> None:
        current = make_report(
            period="H1",
            period_end=date(2026, 6, 30),
            available_at=datetime(2026, 8, 10, tzinfo=ISTANBUL),
            values=complete_fy_values(),
        )
        prior_fy_solo = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            is_consolidated=False,
            values=complete_fy_values(),
        )
        prior_h1_solo = make_report(
            period="H1",
            period_end=date(2025, 6, 30),
            available_at=datetime(2025, 8, 1, tzinfo=ISTANBUL),
            is_consolidated=False,
            values=complete_fy_values(),
        )

        snapshot = build_metric_snapshot(
            [current, prior_fy_solo, prior_h1_solo],
            company_code="ASELS",
            as_of=AS_OF,
            max_report_age_days=None,
        )

        self.assertNotIn("REVENUE_TTM", snapshot.metrics)
        self.assertEqual(
            snapshot.issues["REVENUE_TTM"].status,
            RatioStatus.MISSING_INPUT,
        )
        self.assertNotIn("AVERAGE_TOTAL_ASSETS", snapshot.metrics)

    def test_missing_debt_component_is_not_assumed_to_be_zero(self) -> None:
        values = complete_fy_values()
        del values["CURRENT_PORTION_OF_LONG_TERM_BORROWINGS"]
        report = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            values=values,
        )

        snapshot = build_metric_snapshot(
            [report],
            company_code="ASELS",
            as_of=AS_OF,
            max_report_age_days=None,
        )

        self.assertNotIn("GROSS_FINANCIAL_DEBT", snapshot.metrics)
        self.assertNotIn("NET_DEBT", snapshot.metrics)
        self.assertEqual(
            snapshot.issues["GROSS_FINANCIAL_DEBT"].status,
            RatioStatus.MISSING_INPUT,
        )

    def test_report_and_market_staleness_are_explicit(self) -> None:
        report = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            values=complete_fy_values(),
        )
        stale_market = market_point(session_date=date(2026, 10, 1))

        snapshot = build_metric_snapshot(
            [report],
            company_code="ASELS",
            as_of=AS_OF,
            market_data=stale_market,
            max_report_age_days=30,
            max_market_age_days=7,
        )

        self.assertEqual(
            snapshot.issues["NET_INCOME_TTM"].status,
            RatioStatus.STALE_DATA,
        )
        self.assertEqual(
            snapshot.issues["MARKET_CAP"].status,
            RatioStatus.STALE_DATA,
        )
        self.assertEqual(
            snapshot.issues["ENTERPRISE_VALUE"].status,
            RatioStatus.STALE_DATA,
        )

    def test_future_market_data_is_rejected(self) -> None:
        future_market = market_point(
            session_date=date(2026, 10, 24),
            available_at=datetime(2026, 10, 24, 18, tzinfo=ISTANBUL),
        )

        snapshot = build_metric_snapshot(
            [],
            company_code="ASELS",
            as_of=AS_OF,
            market_data=future_market,
        )

        self.assertNotIn("MARKET_CAP", snapshot.metrics)
        self.assertEqual(
            snapshot.issues["MARKET_CAP"].status,
            RatioStatus.MISSING_INPUT,
        )

    def test_enterprise_value_requires_matching_currency(self) -> None:
        report = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            currency="USD",
            values=complete_fy_values(),
        )

        snapshot = build_metric_snapshot(
            [report],
            company_code="ASELS",
            as_of=AS_OF,
            market_data=market_point(currency="TRY"),
            max_report_age_days=None,
        )

        self.assertNotIn("ENTERPRISE_VALUE", snapshot.metrics)
        self.assertEqual(
            snapshot.issues["ENTERPRISE_VALUE"].status,
            RatioStatus.CURRENCY_MISMATCH,
        )

    def test_comparable_growth_inputs_are_only_used_when_explicitly_provided(self) -> None:
        report = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1, tzinfo=ISTANBUL),
            values=complete_fy_values(),
        )

        without_comparatives = build_metric_snapshot(
            [report],
            company_code="ASELS",
            as_of=AS_OF,
            max_report_age_days=None,
        )
        with_comparatives = build_metric_snapshot(
            [report],
            company_code="ASELS",
            as_of=AS_OF,
            comparable_lag_metrics={
                "REVENUE_TTM_LAG_1Y": Decimal("900"),
                "NET_INCOME_TTM_LAG_1Y": Decimal("80"),
            },
            max_report_age_days=None,
        )

        self.assertNotIn("REVENUE_TTM_LAG_1Y", without_comparatives.metrics)
        self.assertEqual(
            without_comparatives.issues["REVENUE_TTM_LAG_1Y"].status,
            RatioStatus.MISSING_INPUT,
        )
        self.assertEqual(
            with_comparatives.metrics["REVENUE_TTM_LAG_1Y"].value,
            Decimal("900"),
        )
        self.assertEqual(
            with_comparatives.metrics["REVENUE_TTM_LAG_1Y"].basis,
            "reported_comparable_lag_1y",
        )

    def test_naive_report_timestamp_is_rejected_with_clear_error(self) -> None:
        report = make_report(
            period="FY",
            period_end=date(2025, 12, 31),
            available_at=datetime(2026, 3, 1),
            values=complete_fy_values(),
        )

        with self.assertRaisesRegex(ValueError, "saat dilimi"):
            build_metric_snapshot(
                [report],
                company_code="ASELS",
                as_of=AS_OF,
            )


if __name__ == "__main__":
    unittest.main()

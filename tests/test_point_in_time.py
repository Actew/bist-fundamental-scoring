import unittest
from datetime import date, datetime, timezone

from src.providers.data import FinancialReportData
from src.services.point_in_time import select_report_as_of


def version_pair():
    from dataclasses import replace
    old = make_report(period='FY',period_end=date(2025,12,31),
        available_at=datetime(2026,3,3,tzinfo=timezone.utc))
    old = replace(old, version_id='original', measurement_regime='restated',
        measurement_date=date(2025,12,31), measurement_evidence=('original-proof',))
    revised = replace(old, version=2, version_id='later-comparative', source_report_id='later-source',
        value_origin='comparative_period', source_filing_period_end=date(2026,9,30),
        origin_published_at=datetime(2026,11,5,18,18,tzinfo=timezone.utc),
        measurement_date=date(2026,9,30), measurement_evidence=('later-proof',))
    return old, revised


def test_later_comparative_keeps_accounting_date_and_cannot_reuse_original_publication():
    from src.services.point_in_time import select_report_versions_as_of, report_known_at
    old, revised = version_pair()
    before = select_report_versions_as_of((revised,old),datetime(2026,10,23,23,tzinfo=timezone.utc))
    after = select_report_versions_as_of((old,revised),datetime(2026,11,6,tzinfo=timezone.utc))
    assert before[0].version_id=='original' and after[0].version_id=='later-comparative'
    assert after[0].period_end==date(2025,12,31) and after[0].measurement_date==date(2026,9,30)
    assert after[0].available_at==report_known_at(revised)==revised.origin_published_at
    assert revised.available_at==old.available_at  # The archived DTO was not mutated.


def test_version_visibility_changes_at_the_exact_publication_instant():
    from datetime import timedelta
    old,revised=version_pair();stamp=revised.origin_published_at
    assert select_report_as_of((old,revised),stamp-timedelta(microseconds=1)).version_id=='original'
    assert select_report_as_of((old,revised),stamp).version_id=='later-comparative'


def test_current_provider_observation_is_not_backdated_by_matching_old_kap_values():
    from dataclasses import replace
    from src.services.point_in_time import select_report_versions_as_of
    _,revised=version_pair()
    observed=replace(revised,version_id='provider',historical_version_certified=False,
        observed_at=datetime(2026,11,23,12,tzinfo=timezone.utc))
    assert not select_report_versions_as_of((observed,),datetime(2026,11,22,tzinfo=timezone.utc))
    selected=select_report_versions_as_of((observed,),observed.observed_at)[0]
    assert selected.available_at==observed.observed_at


def test_revision_recency_uses_publication_instead_of_largest_measurement_date():
    from dataclasses import replace
    from src.services.point_in_time import select_report_versions_as_of
    old,revised=version_pair()
    correction=replace(old,version=3,version_id='correction-of-original-basis',
        published_at=datetime(2026,11,10,tzinfo=timezone.utc),available_at=datetime(2026,11,10,tzinfo=timezone.utc))
    selected=select_report_versions_as_of((old,correction,revised),datetime(2026,11,11,tzinfo=timezone.utc))[0]
    assert selected.version_id==correction.version_id and selected.measurement_date<revised.measurement_date


def test_future_published_at_cannot_be_hidden_behind_old_available_at():
    from dataclasses import replace
    old,_=version_pair()
    future=replace(old,published_at=datetime(2026,11,5,tzinfo=timezone.utc))
    assert select_report_as_of((future,),datetime(2026,10,31,tzinfo=timezone.utc)) is None


def test_missing_comparative_provenance_and_missing_observation_fail_closed():
    from dataclasses import replace
    import pytest
    from src.services.point_in_time import report_known_at
    _,revised=version_pair()
    for kwargs in [dict(version_id=''),dict(origin_published_at=None),dict(source_filing_period_end=None),
                   dict(measurement_date=None),dict(measurement_evidence=()),
                   dict(historical_version_certified=False,observed_at=None)]:
        with pytest.raises(ValueError):report_known_at(replace(revised,**kwargs))


def test_ambiguous_version_ties_are_rejected_instead_of_using_input_order():
    from dataclasses import replace
    import pytest
    from src.services.point_in_time import known_reports_as_of
    old,_=version_pair()
    with pytest.raises(ValueError,match='Ambiguous'):
        known_reports_as_of((old,replace(old,version_id='conflict',source_report_id='other')),
            datetime(2026,11,23,tzinfo=timezone.utc))


def test_revision_groups_do_not_merge_company_or_consolidation_scope():
    from dataclasses import replace
    from src.services.point_in_time import select_report_versions_as_of
    old,_=version_pair()
    others=(replace(old,company_ticker='ASELS'),replace(old,is_consolidated=False))
    assert len(select_report_versions_as_of((old,*others),datetime(2026,10,31,tzinfo=timezone.utc)))==3


def test_ratio_and_database_input_filter_use_the_same_revision_time_bound():
    from dataclasses import replace
    from decimal import Decimal
    from src.providers.data import FinancialItemData
    from src.providers.database_ratios import DatabaseRatioInputs, filter_database_ratio_inputs
    from src.ratios.metrics import build_metric_snapshot
    from src.ratios.financial_ratios import RawRatioEngine
    old,revised=version_pair()
    def items(amount):return (FinancialItemData('balance_sheet','TOTAL_CURRENT_ASSETS','Assets',Decimal(amount)),
        FinancialItemData('balance_sheet','TOTAL_CURRENT_LIABILITIES','Liabilities',Decimal(100)))
    old=replace(old,items=items(200));revised=replace(revised,items=items(900))
    for stamp,expected in [(datetime(2026,10,31,tzinfo=timezone.utc),Decimal(2)),
                           (datetime(2026,11,6,tzinfo=timezone.utc),Decimal(9))]:
        inputs=DatabaseRatioInputs((old,revised),(),())
        filtered=filter_database_ratio_inputs(inputs,company_codes=('THYAO',),as_of=stamp)
        snapshot=build_metric_snapshot((old,revised),company_code='THYAO',as_of=stamp,max_report_age_days=None)
        assert RawRatioEngine().calculate(snapshot,'CURRENT_RATIO').value==expected
        assert all(r.available_at<=stamp for r in filtered.reports)


def test_future_measurement_and_naive_origin_timestamp_are_rejected():
    from dataclasses import replace
    import pytest
    from src.services.point_in_time import report_known_at
    _,revised=version_pair()
    for kwargs in [dict(measurement_date=date(2027,1,1)),
                   dict(origin_published_at=revised.origin_published_at.replace(tzinfo=None))]:
        with pytest.raises(ValueError):report_known_at(replace(revised,**kwargs))


def test_observing_an_older_revision_later_does_not_supersede_a_newer_source_revision():
    from dataclasses import replace
    from src.services.point_in_time import select_report_versions_as_of
    old,revised=version_pair()
    late_old=replace(old,version_id='old-observed-late',historical_version_certified=False,
        observed_at=datetime(2026,11,23,tzinfo=timezone.utc))
    selected=select_report_versions_as_of((revised,late_old),datetime(2026,11,24,tzinfo=timezone.utc))
    assert selected[0].version_id==revised.version_id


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

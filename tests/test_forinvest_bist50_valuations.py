from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest

from scripts.research.forinvest_bist50_valuations import (EQUITY, NET_INCOME, TOTAL_EQUITY, build_row,
                                                          dividends_ttm, known_filings, shares_at,
                                                          ttm_net_income, with_extra_valuations)

IST = ZoneInfo('Europe/Istanbul')


def filing(year, period, published, income=None, equity=None, consolidated=True, version=1, **extra):
    return dict(year=year, period=period, period_end=date(year, {'Q1': 3, 'H1': 6, 'Q3': 9, 'FY': 12}[period], 28),
                version=version, consolidated=consolidated, report_id=f'{year}{period}{version}',
                published_at=datetime.fromisoformat(published).replace(tzinfo=IST), currency='TRY',
                **({NET_INCOME: Decimal(income)} if income is not None else {}),
                **({EQUITY: Decimal(equity)} if equity is not None else {}), **extra)


def test_known_filings_ignore_unpublished_and_prefer_latest_version():
    filings = [filing(2025, 'H1', '2025-08-10', 10), filing(2025, 'H1', '2025-09-01', 12, version=2),
               filing(2025, 'Q3', '2025-11-05', 30)]
    known = known_filings(filings, datetime(2025, 10, 31, 18, 30, tzinfo=IST))
    assert set(known) == {(2025, 'H1')}
    assert known[(2025, 'H1')][NET_INCOME] == 12


def test_known_filings_prefer_consolidated_scope():
    filings = [filing(2025, 'FY', '2026-03-01', 5, consolidated=False), filing(2025, 'FY', '2026-03-02', 7)]
    known = known_filings(filings, datetime(2026, 3, 31, tzinfo=IST))
    assert known[(2025, 'FY')][NET_INCOME] == 7


def test_ttm_from_year_to_date_and_previous_year():
    filings = {(2024, 'FY'): filing(2024, 'FY', '2025-03-01', 100), (2024, 'H1'): filing(2024, 'H1', '2024-08-01', 40),
               (2025, 'H1'): filing(2025, 'H1', '2025-08-01', 50)}
    value, latest = ttm_net_income(filings)
    assert value == 110 and latest['period'] == 'H1'
    assert ttm_net_income({(2024, 'FY'): filings[(2024, 'FY')]})[0] == 100


def test_ttm_is_missing_when_a_component_or_scope_differs():
    full = {(2024, 'FY'): filing(2024, 'FY', '2025-03-01', 100), (2025, 'H1'): filing(2025, 'H1', '2025-08-01', 50)}
    assert ttm_net_income(full)[0] is None
    full[(2024, 'H1')] = filing(2024, 'H1', '2024-08-01', 40, consolidated=False)
    assert ttm_net_income(full)[0] is None


def test_shares_and_trailing_dividends_use_ex_date_shares():
    candidates = {date(2025, 10, 31): Decimal(100), date(2026, 4, 30): Decimal(200)}
    anchors = {date(2025, 3, 31): Decimal(90)}
    assert shares_at(date(2025, 5, 1), candidates, anchors) == 90
    assert shares_at(date(2026, 5, 1), candidates, anchors) == 200
    events = [dict(ex_date=date(2025, 5, 1), net_amount=Decimal(1), source_url='a'),
              dict(ex_date=date(2026, 5, 4), net_amount=Decimal(2), source_url='b'),
              dict(ex_date=date(2024, 9, 1), net_amount=Decimal(9), source_url='old')]
    total, used = dividends_ttm(events, date(2026, 4, 30), candidates, anchors)
    assert total == 90 and used == ['a']  # 2026-05-04 not yet, 2024 outside the year
    assert dividends_ttm(events, date(2026, 5, 29), candidates, anchors)[0] == 400


def evidence(code='AAA', close='10', excluded=()):
    cutoff = date(2026, 3, 31)
    return dict(closes={(code, cutoff): Decimal(close)} if close else {}, candidates={code: {cutoff: Decimal(1000)}},
                anchors={code: {}}, dividends={}, excluded=set(excluded),
                filings={code: [filing(2025, 'FY', '2026-03-01', 500, equity=2000)]})


def test_build_row_derives_fields_known_at_cutoff():
    row = build_row(evidence(), 'AAA', date(2026, 3, 31), 'sid', 1)
    assert row['market_cap_try'] == 10000 and row['net_income_ttm_try'] == 500
    assert row['equity_try'] == 2000 and row['net_cash_dividend_try'] == 0
    assert row['source_name'] == 'FORINVEST_DERIVED' and row['missing_fields_json'] == '{}'


def test_build_row_leaves_market_cap_empty_without_close_or_on_conflict():
    assert build_row(evidence(close=None), 'AAA', date(2026, 3, 31), 'sid', 1)['market_cap_try'] is None
    assert build_row(evidence(excluded={'AAA'}), 'AAA', date(2026, 3, 31), 'sid', 1)['market_cap_try'] is None


def test_bank_total_equity_is_flagged():
    data = evidence()
    data['filings']['AAA'] = [filing(2025, 'FY', '2026-03-01', 500, **{TOTAL_EQUITY: Decimal(3000)})]
    row = build_row(data, 'AAA', date(2026, 3, 31), 'sid', 1)
    assert row['equity_try'] == 3000 and 'TOTAL_EQUITY_INCLUDES_MINORITY' in row['raw_fields_json']


def test_extra_valuations_never_override_datastore_rows():
    from src.providers.database_ratios import DatabaseRatioInputs
    data = DatabaseRatioInputs((), (SimpleNamespace(company_code='AKBNK'),), ())
    extra = (SimpleNamespace(company_code='HALKB'), SimpleNamespace(company_code='OTHER'))
    merged = with_extra_valuations(data, extra, ['AKBNK', 'HALKB'])
    assert [v.company_code for v in merged.valuations] == ['AKBNK', 'HALKB']
    with pytest.raises(ValueError, match='already has valuations'):
        with_extra_valuations(data, (SimpleNamespace(company_code='AKBNK'),), ['AKBNK'])


def report(code='KOZAA', consolidated=True, **lines):
    from src.providers.data import FinancialReportData, FinancialItemData
    items = tuple(FinancialItemData('balance_sheet', c, c, Decimal(v), period_end=date(2026, 6, 30))
                  for c, v in lines.items())
    when = datetime(2026, 8, 19, tzinfo=IST)
    return FinancialReportData(code, 2026, 'H1', date(2026, 6, 30), 1, when, when, consolidated, 'TRY', 1000,
                               'KAP', '1', None, items)


def provider(short, current, long):
    return {('TRMET', '2026-6'): dict(SHORT_TERM_BORROWINGS=Decimal(short),
                                       CURRENT_PORTION_OF_LONG_TERM_BORROWINGS=Decimal(current),
                                       LONG_TERM_BORROWINGS=Decimal(long))}


def test_omitted_debt_line_is_added_as_zero_when_sources_agree():
    from scripts.research.forinvest_bist50_valuations import fill_zero_debt_lines
    reports, log = fill_zero_debt_lines([report(SHORT_TERM_BORROWINGS=144711, LONG_TERM_BORROWINGS=49387)],
                                        provider(144711000, 0, 49387000), {'KOZAA'})
    added = [i for i in reports[0].items if i.item_code == 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS']
    assert added[0].value == 0 and added[0].item_name.startswith('FORINVEST_ZERO_LINE')
    assert log[0]['status'] == 'FILLED'


def test_debt_line_stays_missing_when_provider_has_amount_or_disagrees():
    from scripts.research.forinvest_bist50_valuations import fill_zero_debt_lines
    kap = report(SHORT_TERM_BORROWINGS=144711, LONG_TERM_BORROWINGS=49387)
    for values in ((144711000, 5, 49387000), (999000000, 0, 49387000)):
        reports, log = fill_zero_debt_lines([kap], provider(*values), {'KOZAA'})
        assert reports[0] is kap and log[0]['status'] == 'KEPT_MISSING'


def test_debt_filling_skips_other_companies_and_solo_filings():
    from scripts.research.forinvest_bist50_valuations import fill_zero_debt_lines
    data = provider(144711000, 0, 49387000)
    for kap, codes in ((report(SHORT_TERM_BORROWINGS=144711, LONG_TERM_BORROWINGS=49387), {'OTHER'}),
                       (report(consolidated=False, SHORT_TERM_BORROWINGS=144711, LONG_TERM_BORROWINGS=49387), {'KOZAA'})):
        reports, log = fill_zero_debt_lines([kap], data, codes)
        assert reports[0] is kap and log == []


def test_ticker_history_patch_requires_the_dataset_policy(tmp_path, monkeypatch):
    import json
    import src.services.import_datastore as importer
    from pathlib import Path
    from scripts.research.forinvest_bist50_valuations import ticker_history_patch
    from src.providers.datastore_identity import load_datastore_ticker_history
    path = Path('config/datastore_ticker_history_bist50.toml')
    (tmp_path / 'manifest.json').write_text(json.dumps(dict(ticker_identity_policy=dict(
        sha256=load_datastore_ticker_history(path).policy_sha256))), encoding='utf-8')
    calls = []
    monkeypatch.setattr(importer, 'import_datastore_sources', lambda **kwargs: calls.append(kwargs))
    with ticker_history_patch(path, tmp_path):
        importer.import_datastore_sources(company_codes=['KOZAA'])
    assert calls == [dict(ticker_history_path=path, company_codes=['KOZAA'])]
    with pytest.raises(ValueError, match='not the ticker history'):
        ticker_history_patch(Path('config/datastore_ticker_history.toml'), tmp_path)


def test_dividend_window_handles_leap_day_cutoff():
    from datetime import date
    from decimal import Decimal
    from scripts.research.forinvest_bist50_valuations import dividends_ttm, year_before
    assert year_before(date(2028, 2, 29)) == date(2027, 2, 28)
    assert year_before(date(2026, 9, 30)) == date(2025, 9, 30)
    events = [dict(ex_date=date(2027, 2, 28), net_amount=Decimal(1), source_url='a'),
              dict(ex_date=date(2027, 3, 1), net_amount=Decimal(2), source_url='b')]
    total, used = dividends_ttm(events, date(2028, 2, 29), {date(2027, 1, 1): Decimal(10)}, {})
    assert (total, used) == (Decimal(20), ['b'])

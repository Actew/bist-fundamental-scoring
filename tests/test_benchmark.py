import asyncio
from datetime import date
from decimal import Decimal
import json

import pytest

from src.file_io import read_csv, write_csv
from src.services.benchmark import (BenchmarkRequest, compare_scenario, fetch_daily_price_archive,
                                    load_index_closes, run_benchmark_comparison)

SESSIONS = ['2025-10-23', '2025-10-24', '2025-10-31', '2025-11-03', '2025-11-28']
CLOSES = [10000, 10100, 10200, 9900, 10500]


def archive(folder, name, code='XU100', rows=None, start='20251023', end='20251130'):
    rows = rows if rows is not None else [
        dict(date=f'{d}T00:00:00.000+03:00', open=c, high=c, low=c, close=c) for d, c in zip(SESSIONS, CLOSES)]
    data = {code: rows}
    envelope = dict(request=dict(codes=[code], period='1440', **{'from': start + '000000', 'to': end + '235959'}),
                    response=dict(content=[dict(type='text', text=json.dumps(data))],
                                  structuredContent=data, isError=False),
                    received_at='2026-12-02T10:00:00+00:00')
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(json.dumps(envelope), encoding='utf-8')


def portfolio(folder, navs=(1000000, 1000000, 1010000, 990000, 1060000)):
    for scenario in ('net', 'gross'):
        (folder / scenario).mkdir(parents=True)
        write_csv(folder / scenario / 'daily_nav.csv',
                  [dict(session_date=d, nav=n) for d, n in zip(SESSIONS, navs)])
    return folder


def daily(navs):
    return [dict(session_date=d, nav=str(n)) for d, n in zip(SESSIONS, navs)]


def test_index_and_portfolio_are_normalized_to_the_same_start(tmp_path):
    archive(tmp_path / 'xu100', 'prices_202510.json')
    closes, sources = load_index_closes(tmp_path / 'xu100', 'XU100')
    rows, months, summary = compare_scenario(daily([1000000, 1000000, 1010000, 990000, 1060000]), closes)
    assert rows[0]['benchmark_nav'] == Decimal(1000000)
    assert rows[-1]['benchmark_nav'] == Decimal(1050000)  # 10500 / 10000
    assert summary['portfolio_total_return'] == Decimal('0.06')
    assert summary['benchmark_total_return'] == Decimal('0.05')
    assert summary['excess_return'] == Decimal('0.01')
    assert summary['benchmark_max_drawdown'] == Decimal(9900) / Decimal(10200) - 1
    assert list(sources) == ['prices_202510.json']


def test_monthly_returns_chain_from_previous_month_end(tmp_path):
    archive(tmp_path / 'xu100', 'a.json')
    closes, _ = load_index_closes(tmp_path / 'xu100', 'XU100')
    _, months, summary = compare_scenario(daily([1000000, 1000000, 1010000, 990000, 1060000]), closes)
    assert [m['month'] for m in months] == ['2025-10', '2025-11']
    assert months[0]['benchmark_return'] == Decimal('0.02')          # 10000 -> 10200
    assert months[1]['portfolio_return'] == Decimal(1060000) / Decimal(1010000) - 1
    assert summary['months_beating_benchmark'] == sum(m['portfolio_beat_benchmark'] for m in months)


def test_identical_series_have_beta_and_correlation_one(tmp_path):
    archive(tmp_path / 'xu100', 'a.json')
    closes, _ = load_index_closes(tmp_path / 'xu100', 'XU100')
    _, _, summary = compare_scenario(daily([c * 100 for c in CLOSES]), closes)
    assert summary['beta'] == pytest.approx(1)
    assert summary['correlation'] == pytest.approx(1)
    assert summary['excess_return'] == 0


def test_missing_index_session_is_an_error_not_filled(tmp_path):
    archive(tmp_path / 'xu100', 'a.json', rows=[
        dict(date=f'{d}T00:00:00.000+03:00', open=c, high=c, low=c, close=c)
        for d, c in zip(SESSIONS[:-1], CLOSES[:-1])])
    closes, _ = load_index_closes(tmp_path / 'xu100', 'XU100')
    with pytest.raises(ValueError, match='no close for 1 portfolio sessions, first 2025-11-28'):
        compare_scenario(daily(CLOSES), closes)


def test_conflicting_closes_across_files_are_rejected(tmp_path):
    archive(tmp_path / 'xu100', 'a.json')
    archive(tmp_path / 'xu100', 'b.json', rows=[
        dict(date='2025-10-23T00:00:00.000+03:00', open=1, high=1, low=1, close=1)])
    with pytest.raises(ValueError, match='Conflicting XU100 closes on 2025-10-23'):
        load_index_closes(tmp_path / 'xu100', 'XU100')


def test_archive_for_another_code_is_rejected(tmp_path):
    archive(tmp_path / 'xu100', 'a.json', code='XU030')
    with pytest.raises(ValueError, match='does not request XU100'):
        load_index_closes(tmp_path / 'xu100', 'XU100')


def test_full_run_writes_outputs_and_refuses_existing_folder(tmp_path):
    archive(tmp_path / 'xu100', 'a.json')
    request = BenchmarkRequest(portfolio=portfolio(tmp_path / 'run'), benchmark=tmp_path / 'xu100',
                               output=tmp_path / 'out')
    summary = run_benchmark_comparison(request)
    assert summary['benchmark_basis'] == 'PRICE_INDEX_DIVIDENDS_EXCLUDED'
    assert set(summary['scenarios']) == {'NET', 'GROSS'}
    assert len(read_csv(tmp_path / 'out' / 'benchmark_daily_net.csv')) == len(SESSIONS)
    saved = json.loads((tmp_path / 'out' / 'benchmark_summary.json').read_text(encoding='utf-8'))
    assert saved['benchmark_sources_sha256'] and saved['portfolio_inputs_sha256']
    with pytest.raises(FileExistsError):
        run_benchmark_comparison(request)


class FakeResult:
    def __init__(self, data):
        self.data = data

    def model_dump_json(self, by_alias=True):
        return json.dumps(dict(content=[dict(type='text', text=json.dumps(self.data))], isError=False))


class FakeClient:
    def __init__(self):
        self.calls = []

    async def call_tool(self, tool, request):
        self.calls.append((tool, request))
        return FakeResult({'XU100': [dict(date='2025-10-23T00:00:00.000+03:00',
                                          open=1, high=1, low=1, close=1)]})


def test_fetch_daily_price_archive_uses_historical_data_and_new_file(tmp_path):
    client = FakeClient()
    path = tmp_path / 'responses' / 'xu100_202510.json'
    asyncio.run(fetch_daily_price_archive(client, code='XU100', start=date(2025, 10, 23),
                                          end=date(2025, 10, 31), output_path=path))
    assert client.calls == [('historicalData', {'codes': ['XU100'], 'period': '1440',
                                                'from': '20251023000000', 'to': '20251031235959'})]
    closes, _ = load_index_closes(path.parent, 'XU100')
    assert closes == {date(2025, 10, 23): Decimal(1)}
    with pytest.raises(FileExistsError):
        asyncio.run(fetch_daily_price_archive(client, code='XU100', start=date(2025, 10, 23),
                                              end=date(2025, 10, 31), output_path=path))
    with pytest.raises(ValueError, match='uppercase index code'):
        asyncio.run(fetch_daily_price_archive(client, code='xu100', start=date(2025, 10, 23),
                                              end=date(2025, 10, 31), output_path=tmp_path / 'x.json'))

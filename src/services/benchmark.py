"""Compare a finished portfolio run with an archived index (for example XU100).

Data flow:
    ForInvest MCP `historicalData` -> data/<benchmark>/responses/*.json (unchanged
    envelopes) -> this module -> outputs/<new folder>/benchmark_*.csv/json

The index is read offline from archived MCP responses. Missing sessions are an
error; no value is filled, carried forward or fetched again.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import statistics

from src.file_io import digest, display_path, read_csv, write_csv
from src.providers.forinvest import daily_candles, read_forinvest_archive

SCENARIOS = ('net', 'gross')
# A price index leaves dividends out, while the portfolio receives them.
PRICE_INDEX_NOTE = 'PRICE_INDEX_DIVIDENDS_EXCLUDED'


@dataclass(frozen=True)
class BenchmarkRequest:
    portfolio: Path
    benchmark: Path
    output: Path
    code: str = 'XU100'
    total_return_index: bool = False


async def fetch_daily_price_archive(client, *, code, start, end, output_path):
    """Archive one daily-candle window from ForInvest `historicalData`.

    Use an already authenticated MCP client; never put tokens in the archive.
    Request one month per call, because long windows can come back summarized.
    The file is new and unchanged; a provider error is archived, then raised.
    """
    if not isinstance(code, str) or not re.fullmatch(r'[A-Z0-9]{2,10}', code):
        raise ValueError('Use an explicit uppercase index code such as XU100')
    if not isinstance(start, date) or not isinstance(end, date) or end < start:
        raise ValueError('Explicit daily date range required')
    path = Path(output_path)
    if path.exists():
        raise FileExistsError(path)
    request = {'codes': [code], 'period': '1440',
               'from': start.strftime('%Y%m%d') + '000000', 'to': end.strftime('%Y%m%d') + '235959'}
    result = await client.call_tool('historicalData', request)
    if not hasattr(result, 'model_dump_json'):
        raise ValueError('Expected an MCP CallToolResult')
    serialized = result.model_dump_json(by_alias=True)
    decoded = json.loads(serialized, parse_float=Decimal)
    envelope = ('{"request":' + json.dumps(request) + ',"response":' + serialized
                + ',"received_at":' + json.dumps(datetime.now(timezone.utc).isoformat()) + '}')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        stream.write(envelope)
    if decoded.get('isError', decoded.get('is_error', False)):
        raise ValueError('Provider error archived; no automatic retry')
    return path


def load_index_closes(folder, code):
    """Return {session_date: close} and {file: sha256} from archived daily candles."""
    files = sorted(Path(folder).glob('*.json'))
    if not files:
        raise FileNotFoundError(f'No archived benchmark responses in {folder}')
    closes, sources = {}, {}
    for path in files:
        archive = read_forinvest_archive(path)
        if code not in archive['request']['codes']:
            raise ValueError(f'{path.name} does not request {code}')
        sources[path.name] = archive['sha256']
        for candle in daily_candles(archive):
            if candle['provider_code'] != code:
                continue
            day, close = candle['session_date'], candle['close']
            if close is None or close <= 0:
                raise ValueError(f'Missing or non-positive {code} close on {day}')
            if day in closes and closes[day] != close:
                raise ValueError(f'Conflicting {code} closes on {day}')
            closes[day] = close
    return closes, sources


def _returns(values):
    return [float(b / a - 1) for a, b in zip(values, values[1:])]


def _max_drawdown(values):
    peak, worst = values[0], Decimal(0)
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    return worst


def _risk(portfolio_returns, index_returns):
    if len(portfolio_returns) < 2 or statistics.pvariance(index_returns) == 0:
        return dict(beta=None, correlation=None, tracking_error_annual=None)
    covariance = statistics.covariance(portfolio_returns, index_returns)
    beta = covariance / statistics.variance(index_returns)
    try:
        correlation = statistics.correlation(portfolio_returns, index_returns)
    except statistics.StatisticsError:  # constant portfolio series
        correlation = None
    differences = [p - i for p, i in zip(portfolio_returns, index_returns)]
    tracking = statistics.stdev(differences) * math.sqrt(252)
    return dict(beta=round(beta, 6),
                correlation=None if correlation is None else round(correlation, 6),
                tracking_error_annual=round(tracking, 6))


def compare_scenario(daily_rows, closes):
    """Align one scenario's daily NAV with index closes on the same sessions."""
    sessions = [date.fromisoformat(r['session_date']) for r in daily_rows]
    missing = [d.isoformat() for d in sessions if d not in closes]
    if missing:
        raise ValueError(f'Benchmark has no close for {len(missing)} portfolio sessions, '
                         f'first {missing[0]}; archive the missing months first')
    navs = [Decimal(r['nav']) for r in daily_rows]
    index = [closes[d] for d in sessions]
    start_nav, start_index = navs[0], index[0]
    daily, monthly = [], {}
    for day, nav, close in zip(sessions, navs, index):
        benchmark_nav = start_nav * close / start_index
        daily.append(dict(session_date=day.isoformat(), portfolio_nav=nav, index_close=close,
                          benchmark_nav=benchmark_nav,
                          portfolio_cumulative_return=nav / start_nav - 1,
                          benchmark_cumulative_return=close / start_index - 1,
                          excess_cumulative_return=nav / start_nav - close / start_index))
        month = day.strftime('%Y-%m')
        first = monthly.setdefault(month, dict(open_nav=nav, open_index=close))
        first.update(close_nav=nav, close_index=close, end_date=day.isoformat())
    # Month return = previous month-end to this month-end (first month: from start).
    months, previous = [], (start_nav, start_index)
    for month, row in monthly.items():
        portfolio_return = row['close_nav'] / previous[0] - 1
        benchmark_return = row['close_index'] / previous[1] - 1
        months.append(dict(month=month, end_date=row['end_date'],
                           portfolio_return=portfolio_return, benchmark_return=benchmark_return,
                           excess_return=portfolio_return - benchmark_return,
                           portfolio_beat_benchmark=portfolio_return > benchmark_return))
        previous = (row['close_nav'], row['close_index'])
    portfolio_total = navs[-1] / start_nav - 1
    benchmark_total = index[-1] / start_index - 1
    summary = dict(start_date=sessions[0].isoformat(), end_date=sessions[-1].isoformat(),
                   sessions=len(sessions), portfolio_total_return=portfolio_total,
                   benchmark_total_return=benchmark_total,
                   excess_return=portfolio_total - benchmark_total,
                   portfolio_max_drawdown=_max_drawdown(navs),
                   benchmark_max_drawdown=_max_drawdown(index),
                   months_beating_benchmark=sum(m['portfolio_beat_benchmark'] for m in months),
                   months=len(months), **_risk(_returns(navs), _returns(index)))
    return daily, months, summary


def run_benchmark_comparison(request):
    output = Path(request.output)
    if output.exists():
        raise FileExistsError('Use a new output directory; previous results are preserved')
    portfolio = Path(request.portfolio)
    folders = {s: portfolio / s for s in SCENARIOS if (portfolio / s / 'daily_nav.csv').exists()}
    if not folders:
        raise FileNotFoundError(f'No net/ or gross/ daily_nav.csv under {portfolio}')
    closes, sources = load_index_closes(request.benchmark, request.code)
    results = {}
    for scenario, folder in folders.items():
        results[scenario] = compare_scenario(read_csv(folder / 'daily_nav.csv'), closes)
    output.mkdir(parents=True)
    summary = dict(status='COMPLETE', benchmark_code=request.code,
                   benchmark_basis='TOTAL_RETURN_INDEX' if request.total_return_index else PRICE_INDEX_NOTE,
                   portfolio=display_path(portfolio), benchmark_archive=display_path(request.benchmark),
                   benchmark_sources_sha256=sources,
                   portfolio_inputs_sha256={f'{s}/daily_nav.csv': digest(f / 'daily_nav.csv')
                                            for s, f in folders.items()},
                   research_only=True, scenarios={})
    for scenario, (daily, months, scenario_summary) in results.items():
        write_csv(output / f'benchmark_daily_{scenario}.csv', daily)
        write_csv(output / f'benchmark_monthly_{scenario}.csv', months)
        summary['scenarios'][scenario.upper()] = scenario_summary
    (output / 'benchmark_summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, default=str, indent=2), encoding='utf-8')
    return summary

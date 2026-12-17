"""The combined report shows an index only when it matches the exact portfolio NAV files."""
import json
import shutil
import subprocess

import pytest

from src.file_io import read_csv, write_csv
from src.services.benchmark import BenchmarkRequest, run_benchmark_comparison
from src.services.research_report import write_combined_report
from tests.test_benchmark import archive
from tests.test_research_report import DOM_CHECK, comparison_fixture, model

SESSIONS = ['2026-10-23', '2026-10-26', '2026-10-27', '2026-10-28', '2026-10-30']


def with_benchmark(tmp_path, **fixture):
    folder = comparison_fixture(tmp_path, **fixture)
    responses = tmp_path / 'xu100'
    archive(responses, 'xu100_2026-10.json', start='20261023', end='20261031', rows=[
        dict(date=f'{d}T00:00:00.000+03:00', open=c, high=c, low=c, close=c)
        for d, c in zip(SESSIONS, (10000, 10100, 9900, 10200, 10300))])
    for strategy in (folder / 'strategies').iterdir():
        run_benchmark_comparison(BenchmarkRequest(portfolio=strategy / 'portfolio', benchmark=responses,
                                                  output=strategy / 'benchmark'))
    return folder


def test_report_without_benchmark_keeps_the_no_index_claim(tmp_path):
    folder = comparison_fixture(tmp_path)
    write_combined_report(folder)
    assert all('benchmark' not in s for s in model(folder)['strategies'])
    assert 'endeks üstü başarı iddiası üretilmez' in (folder / 'report.html').read_text(encoding='utf-8')


def test_report_embeds_benchmark_and_price_index_limitation(tmp_path):
    folder = with_benchmark(tmp_path)
    write_combined_report(folder)
    for strategy in model(folder)['strategies']:
        benchmark = strategy['benchmark']
        assert benchmark['code'] == 'XU100' and benchmark['basis'] == 'PRICE_INDEX_DIVIDENDS_EXCLUDED'
        assert benchmark['scenarios']['NET']['benchmark_total_return'] == '0.03'
        assert [r['session_date'] for r in benchmark['daily']['NET']] == SESSIONS
        assert 'PRICE_INDEX_DIVIDENDS_EXCLUDED' in [r['code'] for r in strategy['limitations']]


def test_benchmark_from_other_portfolio_files_is_rejected(tmp_path):
    folder = with_benchmark(tmp_path)
    strategy = next((folder / 'strategies').iterdir())
    path = strategy / 'portfolio/net/daily_nav.csv'
    rows = read_csv(path)
    rows[-1]['nav'] = str(rows[-1]['nav']) + '1'
    write_csv(path, rows)
    with pytest.raises(ValueError):
        write_combined_report(folder)
    assert not (folder / 'report.html').exists()


@pytest.mark.skipif(not shutil.which('node'), reason='Optional standalone JS runtime is not installed')
def test_report_with_benchmark_renders_without_browser(tmp_path):
    folder = with_benchmark(tmp_path)
    write_combined_report(folder)
    script = tmp_path / 'check_report.js'
    script.write_text(DOM_CHECK, encoding='utf-8')
    result = subprocess.run([shutil.which('node'), str(script), str(folder / 'report.html')],
                            capture_output=True, text=True, encoding='utf-8', timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['status'] == 'PASS'

"""Compare a finished portfolio run with an archived index such as XU100."""
import argparse
import json
from pathlib import Path

from src.cli import run_main
from src.services.benchmark import BenchmarkRequest, run_benchmark_comparison


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--portfolio', type=Path, required=True,
                        help='run_portfolio output folder (with net/ and gross/)')
    parser.add_argument('--benchmark', type=Path, required=True,
                        help='folder of archived ForInvest historicalData responses')
    parser.add_argument('--output', type=Path, required=True, help='new output folder')
    parser.add_argument('--code', default='XU100', help='index code in the archive')
    parser.add_argument('--total-return-index', action='store_true',
                        help='the archived index already includes dividends')
    args = parser.parse_args()
    summary = run_benchmark_comparison(BenchmarkRequest(
        portfolio=args.portfolio, benchmark=args.benchmark, output=args.output,
        code=args.code, total_return_index=args.total_return_index))
    print(json.dumps({k: summary[k] for k in ('status', 'benchmark_code', 'benchmark_basis', 'scenarios')},
                     ensure_ascii=False, default=str, indent=2))


if __name__ == '__main__':
    run_main(main)

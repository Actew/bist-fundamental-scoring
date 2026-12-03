"""Archive daily index candles (for example XU100) from ForInvest MCP, one call per month.

Opens the ForInvest sign-in page in your browser; you sign in yourself. Every
response is saved unchanged to a new file; existing files are never overwritten.
Use --dry-run to see the planned calls without connecting (no quota is used).
"""
import argparse
import asyncio
from datetime import date
from pathlib import Path

from src.cli import run_main
from src.providers.forinvest_mcp import forinvest_client, month_windows
from src.services.benchmark import fetch_daily_price_archive


def planned_files(code, start, end, output_dir):
    return [(s, e, Path(output_dir) / f'{code.lower()}_{s:%Y-%m}.json') for s, e in month_windows(start, end)]


async def fetch_all(code, plan):
    async with forinvest_client() as client:
        for start, end, path in plan:
            await fetch_daily_price_archive(client, code=code, start=start, end=end, output_path=path)
            print(f'saved {path.name} ({start} - {end})')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--code', default='XU100', help='index code, for example XU100')
    parser.add_argument('--start', type=date.fromisoformat, required=True, help='YYYY-MM-DD')
    parser.add_argument('--end', type=date.fromisoformat, required=True, help='YYYY-MM-DD')
    parser.add_argument('--output-dir', type=Path, required=True,
                        help='folder for archived responses, e.g. data/benchmark_xu100/responses')
    parser.add_argument('--dry-run', action='store_true', help='print the planned calls and stop')
    args = parser.parse_args()
    plan = planned_files(args.code, args.start, args.end, args.output_dir)
    existing = [p.name for _, _, p in plan if p.exists()]
    if existing:
        raise FileExistsError(f'Already archived, choose a new folder or range: {", ".join(existing)}')
    for start, end, path in plan:
        print(f'historicalData {args.code} {start} - {end} -> {path}')
    print(f'{len(plan)} calls planned')
    if not args.dry_run:
        asyncio.run(fetch_all(args.code, plan))


if __name__ == '__main__':
    run_main(main)

"""CLI adapter for strategy comparisons; experiment logic lives in src."""
import argparse
from decimal import Decimal
from pathlib import Path

from src.cli import run_main
from src.run_settings import DEFAULT_RUN_SETTINGS, RunSettings, load_run_settings, portfolio_settings_from_args, run_settings_from_args
from src.services.portfolio_runs import run as run_portfolio_command
from src.services.strategy_experiments import StrategyComparisonRequest, compare_strategy_runs
from src.services.research_report import write_combined_report
from src.services.benchmark import BenchmarkRequest, run_benchmark_comparison


def compare(args):
    settings=run_settings_from_args(args)
    costs=portfolio_settings_from_args(args,settings.portfolio)
    variants=getattr(args,'strategies',None)
    request=StrategyComparisonRequest(
        snapshot=getattr(args,'snapshot',None) or settings.path('scores'),
        dataset=getattr(args,'dataset',None) or settings.path('dataset'),output=args.output,
        strategies=settings.variants if variants is None else tuple(variants),
        initial_cash=costs.initial_cash,commission_bps=costs.commission_bps,
        slippage_bps=costs.slippage_bps,lot_size=costs.lot_size,run_settings=settings)
    return compare_strategy_runs(request,portfolio_runner=run_portfolio_command)


def main():
    parser=argparse.ArgumentParser(description='Rasyo kesiti -> skor/ilk beş -> net/brüt portföy -> birleşik çevrimdışı rapor')
    parser.add_argument('--run-settings',type=Path,help='Veri yolları, dönem ve varsayılan maliyetlerin TOML dosyası')
    parser.add_argument('--universe',help='Kayıtlı sabit evren; kesit ve portföyde aynı seçim kullanılır')
    parser.add_argument('--snapshot',type=Path)
    parser.add_argument('--dataset',type=Path)
    parser.add_argument('--strategies',type=Path,nargs='*',help='Ayrı TOML varyantları; ana strateji daima referanstır')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--initial-cash',type=Decimal)
    parser.add_argument('--commission-bps',type=Decimal)
    parser.add_argument('--slippage-bps',type=Decimal)
    parser.add_argument('--lot-size',type=Decimal)
    parser.add_argument('--benchmark',type=Path,help='Arşivlenmiş endeks yanıtları (ör. data/benchmark_xu100/responses); rapora eklenir')
    parser.add_argument('--benchmark-code',default='XU100')
    args=parser.parse_args()
    result=compare(args)
    if args.benchmark:
        for strategy in result['strategies']:
            folder=args.output/'strategies'/strategy['id']
            run_benchmark_comparison(BenchmarkRequest(portfolio=folder/'portfolio',benchmark=args.benchmark,
                                                      output=folder/'benchmark',code=args.benchmark_code))
    report=write_combined_report(args.output)
    print(result['status'],result['complete_scenarios'],'complete',result['blocked_scenarios'],'blocked')
    print(report['status'],str((args.output/'report.html').resolve()))


if __name__=='__main__':
    run_main(main)

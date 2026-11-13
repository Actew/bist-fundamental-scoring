"""CLI adapter for strategy comparisons; experiment logic lives in src."""
import argparse
from decimal import Decimal
from pathlib import Path

from src.run_settings import DEFAULT_RUN_SETTINGS, RunSettings, load_run_settings, portfolio_settings_from_args
from src.services.portfolio_runs import run as run_portfolio_command
from src.services.strategy_experiments import StrategyComparisonRequest, compare_strategy_runs


def compare(args):
    configured=getattr(args,'run_settings',None)
    settings=configured if isinstance(configured,RunSettings) else load_run_settings(configured or DEFAULT_RUN_SETTINGS)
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
    parser=argparse.ArgumentParser(description='Mevcut strateji korunarak değişken ağırlık/filtre deneyleri')
    parser.add_argument('--run-settings',type=Path,help='Veri yolları, dönem ve varsayılan maliyetlerin TOML dosyası')
    parser.add_argument('--snapshot',type=Path)
    parser.add_argument('--dataset',type=Path)
    parser.add_argument('--strategies',type=Path,nargs='*',help='Ayrı TOML varyantları; ana strateji daima referanstır')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--initial-cash',type=Decimal)
    parser.add_argument('--commission-bps',type=Decimal)
    parser.add_argument('--slippage-bps',type=Decimal)
    parser.add_argument('--lot-size',type=Decimal)
    result=compare(parser.parse_args())
    print(result['status'],result['complete_scenarios'],'complete',result['blocked_scenarios'],'blocked')


if __name__=='__main__':main()

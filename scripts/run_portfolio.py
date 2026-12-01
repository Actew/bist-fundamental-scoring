"""CLI adapter for portfolio runs; accounting and I/O live in src."""
import argparse
from decimal import Decimal
from pathlib import Path

from src.cli import run_main
from src.file_io import read_csv, write_csv, digest
from src.run_settings import DEFAULT_RUN_SETTINGS, RunSettings, load_run_settings, portfolio_settings_from_args, run_settings_from_args
from src.services.portfolio_runs import PortfolioRunRequest, load_frozen_signals
from src.services.portfolio_runs import run as run_portfolio_analysis


def run(args, *, quiet=False):
    settings=run_settings_from_args(args)
    costs=portfolio_settings_from_args(args,settings.portfolio)
    request=PortfolioRunRequest(
        dataset=getattr(args,'dataset',None) or settings.path('dataset'),
        scores=getattr(args,'scores',None) or settings.path('scores'),
        strategy=getattr(args,'strategy',None) or settings.path('strategy'),output=args.output,
        initial_cash=costs.initial_cash,commission_bps=costs.commission_bps,
        slippage_bps=costs.slippage_bps,lot_size=costs.lot_size,run_settings=settings)
    return run_portfolio_analysis(request,quiet=quiet)


def main():
    parser=argparse.ArgumentParser(description='Mevcut ilk 5 seçiminden ayrı net/brüt portföy simülasyonu')
    parser.add_argument('--run-settings',type=Path,help='Veri yolları, dönem ve varsayılan maliyetlerin TOML dosyası')
    parser.add_argument('--universe',help='Seçim dosyasıyla aynı kayıtlı evren')
    parser.add_argument('--dataset',type=Path)
    parser.add_argument('--scores',type=Path)
    parser.add_argument('--strategy',type=Path,help='Seçim dosyasının tam strateji sürümü')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--initial-cash',type=Decimal)
    parser.add_argument('--commission-bps',type=Decimal)
    parser.add_argument('--slippage-bps',type=Decimal)
    parser.add_argument('--lot-size',type=Decimal)
    summary=run(parser.parse_args())
    if summary['status']=='BLOCKED':raise SystemExit(2)


if __name__=='__main__':
    run_main(main)

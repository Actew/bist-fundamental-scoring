"""CLI adapter for market audits; legacy public names remain importable."""
import argparse
from pathlib import Path

from src.market_sessions import (CALENDAR_START,CALENDAR_END,CLOSED,HALF_DAYS,ACTION_CODES,
    expected_sessions,corporate_actions,holding_event_eligible,price_issues)
from src.services.market_audit import audit,audit_portfolio_inputs
from src.file_io import write_csv as _write
from src.run_settings import load_run_settings,DEFAULT_RUN_SETTINGS


def main():
    parser=argparse.ArgumentParser(description='Piyasa verisi ve portföy girdileri denetimi')
    parser.add_argument('--run-settings',type=Path)
    parser.add_argument('--portfolio-readiness',action='store_true')
    parser.add_argument('--dataset',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--with-database',action='store_true',help='PostgreSQL ile salt okunur karşılaştırma')
    args=parser.parse_args()
    settings=load_run_settings(args.run_settings or DEFAULT_RUN_SETTINGS)
    if args.portfolio_readiness:
        audit_portfolio_inputs(args.dataset or settings.path('dataset'),args.output or settings.path('portfolio_audit_output'),
                               with_database=args.with_database,run_settings=settings)
    else:
        audit(settings.path('secondary_market_data'),settings.path('kap_dataset'),
              args.output or settings.path('market_audit_output'),run_settings=settings)


if __name__=='__main__':main()

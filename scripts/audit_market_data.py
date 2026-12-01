"""CLI adapter for market audits; legacy public names remain importable."""
import argparse
from pathlib import Path

from src.cli import run_main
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
    parser.add_argument('--forinvest-review',type=Path,help='Arşivlenmiş MCP yanıtlarının ayrı piyasa denetimi')
    parser.add_argument('--price-archive',type=Path,help='ForInvest günlük yanıt arşivi ve hash dizini')
    parser.add_argument('--financial-dataset',type=Path,help='Sermaye karşılaştırması için KAP arşivi')
    parser.add_argument('--capital-followup',action='store_true',help='Aynı arşivde yalnız KAP/ForInvest sermaye incelemesi')
    parser.add_argument('--class-scope',action='store_true',help='Tarihli pay sınıfı, nominal birim ve olay kapsamı onayı')
    args=parser.parse_args()
    settings=load_run_settings(args.run_settings or DEFAULT_RUN_SETTINGS)
    if (args.capital_followup or args.class_scope) and not args.forinvest_review:
        parser.error('--capital-followup / --class-scope require --forinvest-review')
    if args.capital_followup and args.class_scope:
        parser.error('Select one isolated review mode')
    if args.forinvest_review:
        from src.services.forinvest_market import build_market_review
        from src.sectors import load_sector_catalog
        if not args.financial_dataset or not (args.price_archive or args.capital_followup or args.class_scope):
            parser.error('--financial-dataset is required; use --price-archive, --capital-followup or --class-scope')
        companies=sorted(set(settings.sectors().company_codes)-set(load_sector_catalog().company_codes))
        if not companies:
            parser.error('Use a run profile with additional companies')
        if args.class_scope:
            from src.services.forinvest_market import build_class_scope_review
            result=build_class_scope_review(review_root=args.forinvest_review,kap_dataset=args.financial_dataset,
                companies=companies,start=settings.start,end=settings.end,cutoffs=settings.cutoffs())
        elif args.capital_followup:
            from src.services.forinvest_market import build_capital_followup
            result=build_capital_followup(review_root=args.forinvest_review,kap_dataset=args.financial_dataset,
                companies=companies,cutoffs=settings.cutoffs())
        else:
            result=build_market_review(review_root=args.forinvest_review,price_archive=args.price_archive,
                datastore=args.dataset or settings.path('dataset'),kap_dataset=args.financial_dataset,
                companies=companies,aliases={'TRMET':'KOZAA'},start=settings.start,end=settings.end)
        print({k:v for k,v in result.items() if k not in {'source_sha256','profiles','events','dated_anchors','nominal_notes','evidence',
            'share_count_records','body_reviews','sources','current_nominal','certificates','historical_profile_updates'}})
    elif args.portfolio_readiness:
        audit_portfolio_inputs(args.dataset or settings.path('dataset'),args.output or settings.path('portfolio_audit_output'),
                               with_database=args.with_database,run_settings=settings)
    else:
        audit(settings.path('secondary_market_data'),settings.path('kap_dataset'),
              args.output or settings.path('market_audit_output'),run_settings=settings)


if __name__=='__main__':
    run_main(main)

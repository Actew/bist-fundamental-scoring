"""Financial-only ranking audit, not a return or trade-execution backtest."""
import argparse
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from src.cli import run_main
from src.file_io import write_csv, digest
from src.market_sessions import monthly_cutoffs
from src.run_settings import DEFAULT_RUN_SETTINGS, load_run_settings, run_settings_from_args

from src.providers.kap_capital import ISTANBUL
from src.providers.kap_dataset import load_financial_reports
from src.services.calculate_raw_ratios import calculate_raw_ratio_universe
from src.services.score_companies import score_companies
from src.sectors import load_sector_catalog
from src.providers.peer_universe import load_peer_data, REVIEWS
from src.providers.measurement_basis import DEFAULT_REVIEWS as MEASUREMENT_REVIEWS, POLICY_VERSION
from src.providers.price_index import REVIEWS as PRICE_INDEX_REVIEWS
from src.providers.fx_measurement import REVIEWS as FX_REVIEWS
from src.providers.materiality import POLICY_PATH as MATERIALITY_POLICY
from src.providers.balance_measurement import POLICY_VERSION as BALANCE_POLICY_VERSION
from src.providers.equity_table_reviews import REVIEWS as EQUITY_TABLE_REVIEWS


write = write_csv



def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--without-peers',action='store_true',help='Reproduce the original fixed-30-only baseline')
    parser.add_argument('--output', type=Path, help='Write a separate review run without replacing reference outputs')
    parser.add_argument('--as-of', type=date.fromisoformat, help='Run one configured monthly cutoff, YYYY-MM-DD')
    parser.add_argument('--run-settings',type=Path,default=DEFAULT_RUN_SETTINGS)
    parser.add_argument('--universe',help='Kayıtlı sabit evren kimliği')
    args=parser.parse_args()
    try:
        settings=run_settings_from_args(args)
        cutoffs=settings.cutoffs(as_of=args.as_of)
    except ValueError as exc:
        parser.error(str(exc))
    if args.as_of is not None and args.output is None:
        parser.error('--as-of requires --output to protect full-history reference files')
    reports = load_financial_reports(settings.path('kap_dataset'))
    sectors = settings.sectors()
    if sectors.universe_id!=sectors.company_registry.default_universe and (args.output is None or not args.without_peers):
        parser.error('Yeni evren için ayrı --output ve --without-peers gerekli; emsal arşivini seçim evrenine otomatik taşımayın')
    peer_catalog, approved, peer_reports = (sectors,(),()) if args.without_peers else load_peer_data(sectors)
    peer_digest=None if args.without_peers else digest(REVIEWS)
    measurement_digest=digest(MEASUREMENT_REVIEWS)
    index_digest=digest(PRICE_INDEX_REVIEWS)
    fx_digest=digest(FX_REVIEWS)
    materiality_digest=digest(MATERIALITY_POLICY)
    folder = args.output or Path('outputs/financial_scores_baseline' if args.without_peers else 'outputs/financial_scores_with_peers')
    folder.mkdir(parents=True, exist_ok=True)
    decisions, components, months = [], [], []
    for cutoff in cutoffs:
        batch = calculate_raw_ratio_universe(reports, as_of=cutoff, sector_catalog=sectors)
        comparison=calculate_raw_ratio_universe(peer_reports,as_of=cutoff,sector_catalog=peer_catalog,
                                               company_codes=approved) if approved else None
        company_rows, metric_rows = score_companies(batch.results, as_of=cutoff, sector_catalog=sectors,
                  peer_results=comparison.results if comparison else (),peer_sector_catalog=peer_catalog)
        if comparison:
            comparison.write_csv(folder/'peer_ratios'/f'{cutoff.date()}.csv')
        for row in company_rows:
            row['peer_review_sha256']=peer_digest
            row['measurement_review_sha256']=measurement_digest
            row['price_index_review_sha256']=index_digest
            row['fx_measurement_review_sha256']=fx_digest
            row['materiality_policy_sha256']=materiality_digest
            row['balance_policy_version']=BALANCE_POLICY_VERSION
            row['equity_table_review_sha256']=digest(EQUITY_TABLE_REVIEWS)
        decisions.extend(company_rows)
        components.extend(metric_rows)
        selected = sorted((r for r in company_rows if r['selected']), key=lambda r: r['rank'])
        months.append(dict(as_of=cutoff.isoformat(), eligible=sum(r['status']=='ELIGIBLE' for r in company_rows),
                           selected=[r['company_code'] for r in selected],
                           selection_status='COMPLETE' if len(selected)==5 else 'INSUFFICIENT_ELIGIBLE_COMPANIES'))
        print(cutoff.date(), 'eligible', months[-1]['eligible'], flush=True)
    write(folder/'company_scores.csv', decisions)
    write(folder/'ratio_score_components.csv', components)
    write(folder/'selected_candidates.csv', [r for r in decisions if r['selected']], fields=list(decisions[0]))
    summary = dict(strategy='financial_quality_v1', returns_backtest=False,
                   selection_universe=list(sectors.company_codes),comparison_only=list(approved),
                   peer_review_sha256=peer_digest,
                   measurement_policy_version=POLICY_VERSION, measurement_review_sha256=measurement_digest,
                   price_index_review_sha256=index_digest,
                   fx_measurement_review_sha256=fx_digest,
                   materiality_policy_sha256=materiality_digest,
                   balance_policy_version=BALANCE_POLICY_VERSION,
                   equity_table_review_sha256=digest(EQUITY_TABLE_REVIEWS),
                   financial_item_mapping_sha256=digest(Path('config/financial_item_mappings.csv')),
                   decision_counts=dict(Counter(r['status'] for r in decisions)), months=months)
    (folder/'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    run_main(main)

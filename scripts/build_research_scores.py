"""Fresh ratio snapshots and fixed-universe rankings at configured cutoffs."""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil

from src.cli import run_main
from src.file_io import write_csv, digest

from src.database import get_session_factory
from src.providers.database_ratios import load_database_ratio_inputs
from src.sectors import load_sector_catalog
from src.services.database_ratios import calculate_database_ratios, load_local_ratio_inputs, universe_input_coverage, summarize_monthly_metric_inputs
from src.run_settings import DEFAULT_RUN_SETTINGS, run_settings_from_args
from src.company_data_rules import DEFAULT_RULES
from src.services.research_scoring import DEFAULT_STRATEGY,load_research_strategy,score_research_companies
from src.market_sessions import monthly_cutoffs


write = write_csv

def main():
    parser=argparse.ArgumentParser(description='Yapılandırılmış seçim takviminde araştırma rasyo ve skor kesitleri')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--strategy',type=Path)
    parser.add_argument('--run-settings',type=Path,default=DEFAULT_RUN_SETTINGS)
    parser.add_argument('--input-source',choices=['local','database'],default='local')
    parser.add_argument('--universe',help='Sicilde tanımlı sabit evren; varsayılan çalışma ayarından')
    parser.add_argument('--audit-additional-companies',action='store_true',help='Yeni evren üyelerinin aylık rasyo girdilerini ayrıca kaydet')
    args=parser.parse_args()
    settings=run_settings_from_args(args)
    sectors=settings.sectors()
    args.strategy=args.strategy or settings.path('strategy')
    config,weights,strategy_digest=load_research_strategy(args.strategy)
    cutoffs=settings.cutoffs()
    if not cutoffs:parser.error('No completed selection cutoffs in the configured period')
    if args.input_source=='local':
        data=load_local_ratio_inputs(kap_dataset=settings.path('kap_dataset'),datastore_dataset=settings.path('dataset'),
                                    company_codes=sectors.company_codes,additional_kap_datasets=settings.additional_kap_datasets)
    else:
        from datetime import datetime,time
        from src.providers.kap_capital import ISTANBUL
        from sqlalchemy import text
        session_factory = get_session_factory()
        with session_factory() as session:
            session.execute(text('SET TRANSACTION READ ONLY'))
            data=load_database_ratio_inputs(session,company_codes=sectors.company_codes,
                                           as_of=datetime.combine(settings.end,time(23,59,59),tzinfo=ISTANBUL))
    args.output.mkdir(parents=True,exist_ok=False)
    coverage=universe_input_coverage(data,sectors=sectors,settings=settings)
    write(args.output/'universe_coverage.csv',coverage)
    shutil.copyfile(args.strategy,args.output/'strategy.toml')
    report_ids=[dict(company=r.company_ticker,source=r.source_name,report_id=r.source_report_id,
        period=str(r.period_end),available_at=r.available_at.isoformat(),version=r.version,
        consolidated=r.is_consolidated,
        content_sha256=hashlib.sha256(json.dumps(asdict(r),default=str,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()) for r in data.reports]
    (args.output/'input_manifest.json').write_text(json.dumps(dict(
        financial_reports=report_ids,financial_mapping_sha256=data.mapping_sha256,
        valuation_sources=sorted({r.source_id for r in data.valuations}),
        daily_sources=sorted({r.source_id for r in data.prices}),
        sector_profiles_sha256=digest(Path('config/sector_ratio_profiles.toml')),
        sector_history_sha256=digest(Path('config/company_sector_history.csv')),
        selection_registry_sha256=sectors.selection_registry_sha256,
        selection_sector_history_sha256=sectors.selection_sector_history_sha256,
        company_data_rules_sha256=digest(DEFAULT_RULES),
        scoring_strategy_sha256=strategy_digest,selection_rule=settings.selection_rule or 'day_23',
        run_settings_sha256=digest(settings.source_path),input_source=args.input_source,
        local_input_sha256={str(p):digest(p) for p in [settings.path('kap_dataset')/'manifest.csv',
            settings.path('dataset')/'manifest.json',settings.path('dataset')/'monthly_valuations.csv',
            settings.path('dataset')/'datastore_daily_prices.csv',
            *(p/'manifest.csv' for p in settings.additional_kap_datasets)]} if args.input_source=='local' else {}),ensure_ascii=False,indent=2),encoding='utf-8')
    decisions,components,months,metric_inputs=[],[],[],[]
    audit_codes=tuple(sorted(set(sectors.company_codes)-set(load_sector_catalog().company_codes))) if args.audit_additional_companies else ()
    total_comparisons=Counter()
    for cutoff in cutoffs:
        result=calculate_database_ratios(as_of=cutoff,mode='research',database_inputs=data,sector_catalog=sectors,
                                        audit_company_codes=audit_codes)
        assert len(result.batch.results)==len(sectors.company_codes)*len(sectors.ratio_catalog.ratios)
        if any(row['comparison_status']=='MISMATCH' for row in result.comparisons):
            raise ValueError(f'Source arithmetic mismatch at {cutoff.date()}')
        result.write(args.output/'ratios'/str(cutoff.date()))
        total_comparisons.update(row['comparison_status'] for row in result.comparisons)
        metric_inputs.extend(result.metric_inputs)
        company_rows,metric_rows=score_research_companies(result,strategy_path=args.strategy,sector_catalog=sectors)
        decisions.extend(company_rows)
        components.extend(metric_rows)
        selected=sorted((r for r in company_rows if r['selected']),key=lambda r:r['rank'])
        months.append(dict(as_of=cutoff.isoformat(),eligible=sum(r['status']=='RESEARCH_ELIGIBLE' for r in company_rows),
            selected=[r['company_code'] for r in selected],selected_scores=[str(r['score']) for r in selected],
            selection_status='COMPLETE' if len(selected)==5 else 'INSUFFICIENT_ELIGIBLE_COMPANIES',
            ratio_status_counts=dict(result.batch.status_counts),valuation_dates=sorted({str(r['valuation_date']) for r in result.context}),
            decision_counts=dict(Counter(r['status'] for r in company_rows))))
        write(args.output/'company_scores.csv',decisions)
        write(args.output/'ratio_score_components.csv',components)
        write(args.output/'selected_candidates.csv',sorted((r for r in decisions if r['selected']),
              key=lambda r:(r['as_of'],r['rank'])),fields=list(decisions[0]))
        print(cutoff.date(),'eligible',months[-1]['eligible'],'selected',','.join(months[-1]['selected']),flush=True)
    if metric_inputs:
        write(args.output/'monthly_metric_inputs.csv',metric_inputs)
        write(args.output/'monthly_company_input_coverage.csv',summarize_monthly_metric_inputs(metric_inputs))
    summary=dict(strategy=config['strategy']['id'],strategy_version=config['strategy']['version'],
        strategy_sha256=strategy_digest,research_only=True,historical_validated=False,returns_backtest=False,
        selection_universe=list(sectors.company_codes),
        universe_id=sectors.universe_id,selection_registry_sha256=sectors.selection_registry_sha256,
        selection_sector_history_sha256=sectors.selection_sector_history_sha256,
        universe_data_complete=all(row['input_presence_complete'] for row in coverage),
        missing_input_companies=[row['company_code'] for row in coverage if not row['input_presence_complete']],
        coverage_note='Input presence only; measurement, historical availability and corporate-action reviews remain required.',
        comparison_universe='same_sector_group_within_fixed_30' if len(sectors.company_codes)==30 else 'same_sector_group_within_selection_universe',
        weights={k:str(v) for k,v in weights.items()},filters=config['filters'],
        minimum_coverage=config['strategy']['minimum_coverage'],
        selection_rule=settings.selection_rule or 'day_23',period_start=str(settings.start),period_end=str(settings.end),
        ratio_results=len(cutoffs)*len(sectors.company_codes)*len(sectors.ratio_catalog.ratios),company_decisions=len(decisions),selected_records=sum(r['selected'] for r in decisions),
        comparison_counts=dict(total_comparisons),decision_counts=dict(Counter(r['status'] for r in decisions)),months=months)
    (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    report=[f'# {len(cutoffs)} aylık araştırma seçimi','',
        'Bu liste kaynak kesiti araştırmasıdır. DataStore yayımlanma tarihleri henüz onaylı değildir; gerçekleşmiş getiri backtesti değildir.','',
        '| Kesit | Uygun şirket | İlk 5 (sıralı) |','|---|---:|---|']
    report += [f"| {m['as_of'][:10]} | {m['eligible']} | {', '.join(m['selected'])} |" for m in months]
    (args.output/'monthly_selections.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print('COMPLETE',len(months),'months',summary['selected_records'],'selections',flush=True)


if __name__=='__main__':
    run_main(main)

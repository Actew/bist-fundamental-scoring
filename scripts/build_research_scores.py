"""13 monthly fixed-universe research rankings, never a return backtest."""
import argparse
import csv
from collections import Counter
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil

from src.database import SessionLocal
from src.providers.database_ratios import load_database_ratio_inputs
from src.sectors import load_sector_catalog
from src.services.database_ratios import calculate_database_ratios
from src.services.research_scoring import DEFAULT_STRATEGY,load_research_strategy,score_research_companies
from scripts.build_financial_scores import monthly_cutoffs


def write(path,rows,fields=None):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description='13 ayın 30 şirket × 13 rasyo araştırma skorları')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--strategy',type=Path,default=DEFAULT_STRATEGY)
    args=parser.parse_args()
    sectors=load_sector_catalog()
    config,weights,digest=load_research_strategy(args.strategy)
    cutoffs=monthly_cutoffs()
    args.output.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(args.strategy,args.output/'strategy.toml')
    with SessionLocal() as session:
        data=load_database_ratio_inputs(session,company_codes=sectors.company_codes,as_of=cutoffs[-1])
    report_ids=[dict(company=r.company_ticker,source=r.source_name,report_id=r.source_report_id,
        period=str(r.period_end),available_at=r.available_at.isoformat(),version=r.version,
        consolidated=r.is_consolidated,
        content_sha256=hashlib.sha256(json.dumps(asdict(r),default=str,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()) for r in data.reports]
    (args.output/'input_manifest.json').write_text(json.dumps(dict(
        financial_reports=report_ids,financial_mapping_sha256=data.mapping_sha256,
        valuation_sources=sorted({r.source_id for r in data.valuations}),
        daily_sources=sorted({r.source_id for r in data.prices}),
        sector_profiles_sha256=hashlib.sha256(Path('config/sector_ratio_profiles.toml').read_bytes()).hexdigest(),
        sector_history_sha256=hashlib.sha256(Path('config/company_sector_history.csv').read_bytes()).hexdigest(),
        scoring_strategy_sha256=digest),ensure_ascii=False,indent=2),encoding='utf-8')
    decisions,components,months=[],[],[]
    total_comparisons=Counter()
    for cutoff in cutoffs:
        result=calculate_database_ratios(as_of=cutoff,mode='research',database_inputs=data,sector_catalog=sectors)
        assert len(result.batch.results)==30*13
        if any(row['comparison_status']=='MISMATCH' for row in result.comparisons):
            raise ValueError(f'Source arithmetic mismatch at {cutoff.date()}')
        result.write(args.output/'ratios'/str(cutoff.date()))
        total_comparisons.update(row['comparison_status'] for row in result.comparisons)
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
    summary=dict(strategy=config['strategy']['id'],strategy_version=config['strategy']['version'],
        strategy_sha256=digest,research_only=True,historical_validated=False,returns_backtest=False,
        selection_universe=list(sectors.company_codes),comparison_universe='same_sector_group_within_fixed_30',
        weights={k:str(v) for k,v in weights.items()},filters=config['filters'],
        minimum_coverage=config['strategy']['minimum_coverage'],
        ratio_results=13*30*13,company_decisions=len(decisions),selected_records=sum(r['selected'] for r in decisions),
        comparison_counts=dict(total_comparisons),decision_counts=dict(Counter(r['status'] for r in decisions)),months=months)
    (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    report=['# 13 aylık araştırma seçimi','',
        'Bu liste kaynak kesiti araştırmasıdır. DataStore yayımlanma tarihleri henüz onaylı değildir; gerçekleşmiş getiri backtesti değildir.','',
        '| Kesit | Uygun şirket | İlk 5 (sıralı) |','|---|---:|---|']
    report += [f"| {m['as_of'][:10]} | {m['eligible']} | {', '.join(m['selected'])} |" for m in months]
    (args.output/'monthly_selections.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print('COMPLETE',len(months),'months',summary['selected_records'],'selections',flush=True)


if __name__=='__main__':main()

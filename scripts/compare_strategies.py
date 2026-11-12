"""One saved ratio snapshot, unchanged baseline, separate net/gross strategy runs."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.run_portfolio import run as run_portfolio_command
from src.services.research_scoring import DEFAULT_STRATEGY, load_research_strategy
from src.services.strategy_experiments import (
    load_saved_batches, score_saved_batches, verify_baseline_parity,
    write_saved_scores, write_csv, digest, read_csv,
)

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_VARIANTS=(ROOT/'config/strategy_variants/quality_focus_v1.toml',
                  ROOT/'config/strategy_variants/stricter_filters_v1.toml')


def compare(args):
    snapshot,dataset,output=args.snapshot.resolve(),args.dataset.resolve(),args.output.resolve()
    if output.exists() or output.is_relative_to(snapshot) or output.is_relative_to(dataset):
        raise ValueError('Choose a new output directory outside the preserved source datasets')
    strategies=[DEFAULT_STRATEGY,*[Path(p).resolve() for p in args.strategies]]
    specs=[load_research_strategy(p) for p in strategies]
    ids=[s[0]['strategy']['id'] for s in specs]
    if len(set(ids))!=len(ids) or any(not re.fullmatch(r'[a-z][a-z0-9_]{0,79}',name) for name in ids):
        raise ValueError('Each strategy needs a distinct safe id (lowercase letters, digits, underscores)')
    protected=[p for p in snapshot.rglob('*') if p.is_file()]+strategies+[
        ROOT/'config/sector_ratio_profiles.toml',ROOT/'config/company_sector_history.csv',
        ROOT/'config/ratio_definitions.toml',ROOT/'config/data_sources.toml',
        ROOT/'src/services/research_scoring.py',ROOT/'src/services/strategy_experiments.py',
        ROOT/'scripts/compare_strategies.py']
    hashes={str(p):digest(p) for p in protected}
    batches=load_saved_batches(snapshot)
    baseline=score_saved_batches(batches)
    verify_baseline_parity(snapshot,baseline)
    output.mkdir(parents=True,exist_ok=False)
    summaries=[];differences=[];parameters=[]
    for i,(path,spec,name) in enumerate(zip(strategies,specs,ids)):
        config,weights,strategy_hash=spec
        scored=baseline if i==0 else score_saved_batches(batches,strategy_path=path)
        folder=output/'strategies'/name
        scored_summary=write_saved_scores(folder/'scores',batches=batches,scored=scored,
            strategy_path=path,snapshot_folder=snapshot)
        changed_membership=changed_order=0
        for old,new in zip(baseline[2],scored[2]):
            membership=set(old['selected'])!=set(new['selected'])
            order=old['selected']!=new['selected']
            changed_membership+=membership;changed_order+=order
            differences.append(dict(strategy_id=name,as_of=new['as_of'],baseline_selected='|'.join(old['selected']),
                strategy_selected='|'.join(new['selected']),membership_changed=membership,
                ranked_order_changed=order,selected_count=len(new['selected']),eligible_count=new['eligible']))
        for key,value in weights.items():
            parameters.append(dict(strategy_id=name,section='weights',parameter=key,value=value))
        for section in ('filters','strategy'):
            for key,value in config[section].items():
                parameters.append(dict(strategy_id=name,section=section,parameter=key,value=value))
        for code,limits in config.get('caps',{}).items():
            for key,value in limits.items():
                parameters.append(dict(strategy_id=name,section='caps',parameter=code+'.'+key,value=value))
        result=run_portfolio_command(argparse.Namespace(dataset=dataset,scores=folder/'scores',
            strategy=folder/'scores/strategy.toml',output=folder/'portfolio',initial_cash=args.initial_cash,
            commission_bps=args.commission_bps,slippage_bps=args.slippage_bps,lot_size=args.lot_size),quiet=True)
        summaries.append(dict(id=name,version=config['strategy']['version'],strategy_sha256=strategy_hash,
            is_baseline=i==0,changed_membership_months=changed_membership,changed_rank_order_months=changed_order,
            selected_records=scored_summary['selected_records'],result=result))
        print(name,result['status'],'changed selection months',changed_membership,flush=True)
    if any(digest(path)!=expected for path,expected in hashes.items()):
        raise ValueError('A preserved input or strategy changed during comparison')
    rows=[]
    baseline_results=summaries[0]['result']['scenarios']
    for item in summaries:
        for basis,result in item['result']['scenarios'].items():
            issue_file=output/'strategies'/item['id']/'portfolio'/basis.lower()/'issues.csv'
            issues=read_csv(issue_file)
            reference=baseline_results[basis]['total_return']
            rows.append(dict(strategy_id=item['id'],strategy_version=item['version'],strategy_sha256=item['strategy_sha256'],
                is_baseline=item['is_baseline'],dividend_basis=basis,status=result['status'],
                initial_cash=result['initial_cash'],final_nav=result['final_nav'],total_return=result['total_return'],
                max_drawdown=result['max_drawdown'],
                return_delta_vs_baseline=result['total_return']-reference if result['total_return'] is not None and reference is not None else None,
                changed_membership_months=item['changed_membership_months'],
                changed_rank_order_months=item['changed_rank_order_months'],selected_records=item['selected_records'],
                trades=result['trades'],dividend_rights=result['dividend_rights'],
                commissions=result['commissions'],slippage_cost=result['slippage_cost'],
                commission_bps=result['commission_bps'],slippage_bps=result['slippage_bps'],
                simulated_sessions=result['simulated_sessions'],expected_sessions=result['expected_sessions'],
                blocked_date=issues[0]['session_date'] if issues else '',
                blocked_reason=issues[0]['issue'] if issues else '',research_only=True))
    write_csv(output/'comparison.csv',rows,[])
    write_csv(output/'selection_differences.csv',differences,[])
    write_csv(output/'strategy_parameters.csv',parameters,[])
    complete=sum(r['status']=='COMPLETE' for r in rows)
    manifest=dict(status='COMPLETE' if complete==len(rows) else 'COMPLETE_WITH_BLOCKED_SCENARIOS',
        comparison_version='1.0.0',baseline_preserved=True,baseline_parity='EXACT_NUMERIC_AND_METADATA_MATCH',
        snapshot=str(snapshot),ratio_months=len(batches),ratio_results=sum(len(b.batch.results) for b in batches),
        strategy_count=len(summaries),complete_scenarios=complete,blocked_scenarios=len(rows)-complete,
        research_only=True,historical_validated=False,automatic_winner_selection=False,
        common_cost_settings=dict(initial_cash=args.initial_cash,commission_bps=args.commission_bps,
            slippage_bps=args.slippage_bps,lot_size=args.lot_size),
        input_sha256=hashes,strategies=[{k:v for k,v in s.items() if k!='result'} for s in summaries])
    (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    lines=['# Stratejilerin net ve brüt araştırma karşılaştırması','',
        f"Aynı {manifest['ratio_results']} ham rasyo, fiyat, dönem ve maliyet varsayımları kullanıldı. Mevcut strateji korunmuştur.",
        'Araştırma sonuçlarıdır; en iyi strateji otomatik seçilmez. Engellenen koşunun toplam getirisi boştur.','',
        '| Strateji | Temettü | Durum | Toplam getiri | Azami düşüş | Seçimi değişen ay |',
        '|---|---|---|---:|---:|---:|']
    for row in rows:
        pct=lambda value:'—' if value is None else f'{value*100:.4f}%'
        lines.append(f"| {row['strategy_id']} | {row['dividend_basis']} | {row['status']} | {pct(row['total_return'])} | {pct(row['max_drawdown'])} | {row['changed_membership_months']} |")
    lines+=['','Engelleme nedenleri `comparison.csv`, şirket seçimleri `selection_differences.csv` içindedir.',
            'Her stratejinin skorları, parametre kopyası ve net/brüt portföy defterleri `strategies/` altındadır.']
    (output/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return manifest


def main():
    parser=argparse.ArgumentParser(description='Mevcut strateji korunarak değişken ağırlık/filtre deneyleri')
    parser.add_argument('--snapshot',type=Path,default=ROOT/'outputs/research_balanced_scores_20261108')
    parser.add_argument('--dataset',type=Path,default=ROOT/'outputs/datastore_identity_complete_20261108')
    parser.add_argument('--strategies',type=Path,nargs='*',default=list(DEFAULT_VARIANTS),
                        help='Ayrı TOML varyantları; ana strateji her zaman referans olarak eklenir')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--initial-cash',type=Decimal,default=Decimal('1000000'))
    parser.add_argument('--commission-bps',type=Decimal,default=Decimal(0))
    parser.add_argument('--slippage-bps',type=Decimal,default=Decimal(0))
    parser.add_argument('--lot-size',type=Decimal,default=Decimal(1))
    result=compare(parser.parse_args())
    print(result['status'],result['complete_scenarios'],'complete',result['blocked_scenarios'],'blocked')


if __name__=='__main__':main()

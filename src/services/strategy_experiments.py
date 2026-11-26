"""Re-score one saved ratio snapshot with separate strategy configurations."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
import shutil
import re

from src.file_io import data_path, read_csv, write_csv, digest
from src.run_settings import RunSettings, load_run_settings, require_snapshot_universe
from src.company_data_rules import DEFAULT_RULES
from src.services.portfolio_runs import PortfolioRunRequest, run as run_portfolio_analysis

from src.ratios.results import RatioResult, RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch
from src.services.research_scoring import DEFAULT_STRATEGY, load_research_strategy, score_research_companies, load_momentum_inputs

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class SavedScoringBatch:
    batch: RawRatioBatch
    context: tuple[dict, ...]
    mode: str = 'research'


def load_saved_batches(folder, *, sector_catalog=None):
    """Retain every original status, timestamp, flag and source ID; no DB access."""
    folder=Path(folder)
    sectors=sector_catalog or load_sector_catalog()
    summary=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    manifest=json.loads((folder/'input_manifest.json').read_text(encoding='utf-8'))
    require_snapshot_universe(summary,sectors)
    if manifest.get('company_data_rules_sha256') is not None and manifest['company_data_rules_sha256']!=digest(DEFAULT_RULES):
        raise ValueError('Issuer calendars or provider cash-flow rules changed since snapshot')
    if (set(summary['selection_universe'])!=set(sectors.company_codes)
        or len(summary['selection_universe'])!=len(sectors.company_codes)
        or summary.get('research_only') is not True):
        raise ValueError('Saved research snapshot has a different universe or mode')
    for name, filename in [('sector_profiles_sha256','sector_ratio_profiles.toml'),
                           ('sector_history_sha256','company_sector_history.csv')]:
        if manifest[name]!=digest(ROOT/'config'/filename):
            raise ValueError('Sector history/profile changed since the ratio snapshot')
    if (manifest.get('selection_registry_sha256') is not None
            and manifest['selection_registry_sha256'] != sectors.selection_registry_sha256):
        raise ValueError('Selected company registry projection changed since the ratio snapshot')
    if (manifest.get('selection_sector_history_sha256') is not None
            and manifest['selection_sector_history_sha256'] != sectors.selection_sector_history_sha256):
        raise ValueError('Selected sector history changed since the ratio snapshot')
    batches=[];seen=set()
    for month in summary['months']:
        as_of=datetime.fromisoformat(month['as_of'])
        if as_of.tzinfo is None or as_of in seen:
            raise ValueError('Snapshot requires unique aware cutoffs')
        seen.add(as_of)
        base=folder/'ratios'/as_of.date().isoformat()
        metadata=json.loads((base/'summary.json').read_text(encoding='utf-8'))
        if metadata['mode']!='research' or datetime.fromisoformat(metadata['as_of'])!=as_of:
            raise ValueError('Mixed snapshot mode or month')
        results=[]
        for row in read_csv(base/'raw_ratios.csv'):
            scope=row['consolidation_scope']
            if scope not in {'','unknown','consolidated','solo'}:
                raise ValueError('Unknown saved consolidation scope')
            result=RatioResult(
                company_code=row['company_code'],ratio_code=row['ratio_code'],
                as_of=datetime.fromisoformat(row['as_of']),status=RatioStatus(row['status']),
                value=Decimal(row['value']) if row['value'] else None,unit=row['unit'],
                sector_group=row['sector_group'],profile_code=row['profile_code'],reason=row['reason'],
                inputs={k:Decimal(v) for k,v in json.loads(row['inputs_json']).items()},
                input_bases=json.loads(row['input_bases_json']),
                input_currencies=json.loads(row['input_currencies_json']),
                source_report_ids=tuple(json.loads(row['source_ids_json'])),
                flags=tuple(json.loads(row['flags_json'])),
                report_period_end=date.fromisoformat(row['report_period_end']) if row['report_period_end'] else None,
                report_available_at=datetime.fromisoformat(row['report_available_at']) if row['report_available_at'] else None,
                is_consolidated=True if scope=='consolidated' else False if scope=='solo' else None,
                period_basis=row['period_basis'],catalog_version=row['catalog_version'])
            if (result.as_of!=as_of or result.catalog_version!=sectors.ratio_catalog.version
                or result.ratio_code not in sectors.ratio_catalog.ratios
                or result.unit!=sectors.ratio_catalog.ratios[result.ratio_code].unit
                or result.report_period_end is not None and result.report_period_end>as_of.date()):
                raise ValueError('Mixed, future or stale-catalog saved ratio')
            results.append(result)
        keys=[(r.company_code,r.ratio_code) for r in results]
        expected={(c,r) for c in sectors.company_codes for r in sectors.ratio_catalog.ratios}
        if len(keys)!=len(expected) or set(keys)!=expected:
            raise ValueError('Incomplete or duplicate saved ratio grid')
        if (len(results)!=metadata['ratio_results'] or dict(Counter(r.status.value for r in results))!=metadata['status_counts']):
            raise ValueError('Snapshot status/count receipt differs')
        context=read_csv(base/'data_context.csv')
        if len(context)!=len(sectors.company_codes) or {r['company_code'] for r in context}!=set(sectors.company_codes):
            raise ValueError('Incomplete or duplicate saved context')
        for row in context:
            for name in ('valuation_date','price_date'):
                row[name]=date.fromisoformat(row[name]) if row.get(name) else None
                if row[name] is not None and row[name]>as_of.date():
                    raise ValueError('Future snapshot context date')
            for name in ('valuation_available_at','price_available_at'):
                value=datetime.fromisoformat(row[name]) if row.get(name) else None
                if value is not None and (value.tzinfo is None or value>as_of):
                    raise ValueError('Future or naive snapshot availability')
        if any(row['comparison_status']=='MISMATCH' for row in read_csv(base/'source_comparisons.csv')):
            raise ValueError('Unresolved source arithmetic mismatch in snapshot')
        batches.append(SavedScoringBatch(RawRatioBatch(as_of,sectors.company_codes,tuple(results)),tuple(context)))
    if not batches or [b.batch.as_of for b in batches]!=sorted(b.batch.as_of for b in batches):
        raise ValueError('Saved snapshot is empty or unordered')
    return tuple(batches)


def score_saved_batches(batches, *, strategy_path=DEFAULT_STRATEGY, sector_catalog=None, momentum_inputs=None):
    sectors=sector_catalog or load_sector_catalog()
    decisions,components,months=[],[],[]
    for batch in batches:
        rows,parts=score_research_companies(batch,strategy_path=strategy_path,sector_catalog=sectors,momentum_inputs=momentum_inputs)
        decisions.extend(rows);components.extend(parts)
        selected=sorted((r for r in rows if r['selected']),key=lambda r:r['rank'])
        months.append(dict(as_of=batch.batch.as_of.isoformat(),eligible=sum(r['status']=='RESEARCH_ELIGIBLE' for r in rows),
            selected=[r['company_code'] for r in selected],selected_scores=[str(r['score']) for r in selected],
            selection_status='COMPLETE' if len(selected)==5 else 'INSUFFICIENT_ELIGIBLE_COMPANIES'))
    return tuple(decisions),tuple(components),months


def verify_baseline_parity(folder, scored):
    """Compare all company decisions/components, not just five selected names."""
    for filename,rows in [('company_scores.csv',scored[0]),('ratio_score_components.csv',scored[1])]:
        expected=read_csv(Path(folder)/filename)
        actual=[{k:'' if v is None else str(v) for k,v in row.items()} for row in rows]
        numeric={'score','available_score','coverage','applicable_weight','scored_weight',
                 'raw_value','scoring_value','percentile','configured_weight'}
        def normalized(row):
            return {k:Decimal(v) if k in numeric and v!='' else v for k,v in row.items()}
        # The saved raw CSV uses fixed decimal notation (0E+3 becomes 0).
        # Compare Decimal values exactly while retaining all nonnumeric metadata.
        if [normalized(row) for row in actual]!=[normalized(row) for row in expected]:
            raise ValueError('Baseline replay differs from saved output: '+filename)
    saved=json.loads((Path(folder)/'summary.json').read_text(encoding='utf-8'))
    if any(new['selected']!=old['selected'] or new['selected_scores']!=old['selected_scores']
           for new,old in zip(scored[2],saved['months'])) or len(scored[2])!=len(saved['months']):
        raise ValueError('Baseline monthly selections differ')


def write_saved_scores(output, *, batches, scored, strategy_path, snapshot_folder, momentum_inputs=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    config,weights,strategy_hash=load_research_strategy(strategy_path)
    decisions,components,months=scored
    shutil.copyfile(strategy_path,output/'strategy.toml')
    write_csv(output/'company_scores.csv',decisions,[])
    write_csv(output/'ratio_score_components.csv',components,[])
    selected=sorted((r for r in decisions if r['selected']),key=lambda r:(r['as_of'],r['rank']))
    write_csv(output/'selected_candidates.csv',selected,list(decisions[0]))
    summary=dict(strategy=config['strategy']['id'],strategy_version=config['strategy']['version'],
        strategy_sha256=strategy_hash,research_only=True,historical_validated=False,
        selection_universe=list(batches[0].batch.company_codes),weights={k:str(v) for k,v in weights.items()},
        filters=config['filters'],minimum_coverage=config['strategy']['minimum_coverage'],
        ratio_results=sum(len(b.batch.results) for b in batches),company_decisions=len(decisions),
        selected_records=len(selected),months=months,ratio_snapshot=str(Path(snapshot_folder).resolve()),
        ratio_recalculation=False,scoring_recalculation=True,
        selection_rule=json.loads((Path(snapshot_folder)/'summary.json').read_text(encoding='utf-8')).get('selection_rule','day_23'))
    source_summary=json.loads((Path(snapshot_folder)/'summary.json').read_text(encoding='utf-8'))
    for key in ('universe_id','selection_registry_sha256','selection_sector_history_sha256',
                'universe_data_complete','missing_input_companies','coverage_note'):
        if key in source_summary:summary[key]=source_summary[key]
    if (Path(snapshot_folder)/'universe_coverage.csv').is_file():
        shutil.copyfile(Path(snapshot_folder)/'universe_coverage.csv',output/'universe_coverage.csv')
    if 'momentum' in config:
        if momentum_inputs is None:raise ValueError('Missing momentum source fingerprint')
        summary.update(momentum=config['momentum'],momentum_input_sha256=momentum_inputs.input_sha256)
        fields=['company_code','as_of','financial_score','momentum_status','momentum_return',
                'momentum_start','momentum_end','momentum_dividends','status','reasons','rank','selected']
        write_csv(output/'momentum_checks.csv',[{k:r[k] for k in fields} for r in decisions],fields)
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    return summary


@dataclass(frozen=True)
class StrategyComparisonRequest:
    snapshot: Path
    dataset: Path
    output: Path
    strategies: tuple[Path, ...]
    initial_cash: Decimal
    commission_bps: Decimal
    slippage_bps: Decimal
    lot_size: Decimal
    run_settings: RunSettings | None = None


def compare_strategy_runs(args: StrategyComparisonRequest, *, portfolio_runner=run_portfolio_analysis):
    settings=args.run_settings or load_run_settings()
    snapshot,dataset,output=args.snapshot.resolve(),data_path(args.dataset),args.output.resolve()
    if output.exists() or output.is_relative_to(snapshot) or output.is_relative_to(dataset):
        raise ValueError('Choose a new output directory outside the preserved source datasets')
    strategies=[settings.path('strategy'),*[Path(p).resolve() for p in args.strategies]]
    specs=[load_research_strategy(p) for p in strategies]
    ids=[s[0]['strategy']['id'] for s in specs]
    if len(set(ids))!=len(ids) or any(not re.fullmatch(r'[a-z][a-z0-9_]{0,79}',name) for name in ids):
        raise ValueError('Each strategy needs a distinct safe id (lowercase letters, digits, underscores)')
    protected=[p for p in snapshot.rglob('*') if p.is_file()]+strategies+[
        ROOT/'config/sector_ratio_profiles.toml',ROOT/'config/company_sector_history.csv',
        ROOT/'config/company_registry.toml',ROOT/'src/sectors/registry.py',ROOT/'src/sectors/catalog.py',
        ROOT/'config/company_sector_extensions.csv',
        ROOT/'config/ratio_definitions.toml',ROOT/'config/data_sources.toml',
        ROOT/'src/services/research_scoring.py',ROOT/'src/services/strategy_experiments.py',
        ROOT/'scripts/compare_strategies.py',settings.source_path,
        ROOT/'src/run_settings.py',ROOT/'src/file_io.py',ROOT/'src/market_sessions.py',ROOT/'src/services/portfolio_runs.py']
    hashes={str(p):digest(p) for p in protected}
    sectors=settings.sectors()
    batches=load_saved_batches(snapshot,sector_catalog=sectors)
    snapshot_summary=json.loads((snapshot/'summary.json').read_text(encoding='utf-8'))
    if (sectors.universe_id!=sectors.company_registry.default_universe
            and snapshot_summary.get('universe_data_complete') is not True):
        raise ValueError('Selected universe has missing inputs; review universe_coverage.csv before comparison')
    settings.require_selection_calendar(tuple(batch.batch.as_of for batch in batches),
                                         declared_rule=snapshot_summary.get('selection_rule'))
    baseline=score_saved_batches(batches,strategy_path=settings.path('strategy'),sector_catalog=sectors)
    verify_baseline_parity(snapshot,baseline)
    source_months=len(batches)
    if settings.first_selection is not None:
        first=settings.first_selection
        batches=tuple(b for b in batches if b.batch.as_of.date()>=first)
        baseline=(tuple(r for r in baseline[0] if r['as_of'][:10]>=str(first)),
                  tuple(r for r in baseline[1] if r['as_of'][:10]>=str(first)),
                  [m for m in baseline[2] if m['as_of'][:10]>=str(first)])
    momentum_inputs=load_momentum_inputs(dataset,settings=settings) if any('momentum' in s[0] for s in specs) else None
    if momentum_inputs is not None:
        hashes.update(momentum_inputs.input_sha256)
        first_day=batches[0].batch.as_of.date()
        history=sum(d<=first_day for d in momentum_inputs.sessions)
        if any(history<=s[0]['momentum']['lookback_sessions'] for s in specs if 'momentum' in s[0]):
            raise ValueError('Momentum comparison needs an explicit common evaluation start after warm-up')
    output.mkdir(parents=True,exist_ok=False)
    summaries=[];differences=[];parameters=[]
    for i,(path,spec,name) in enumerate(zip(strategies,specs,ids)):
        config,weights,strategy_hash=spec
        scored=baseline if i==0 else score_saved_batches(batches,strategy_path=path,momentum_inputs=momentum_inputs,sector_catalog=sectors)
        folder=output/'strategies'/name
        scored_summary=write_saved_scores(folder/'scores',batches=batches,scored=scored,
            strategy_path=path,snapshot_folder=snapshot,momentum_inputs=momentum_inputs)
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
        for section in ('filters','strategy',*(['momentum'] if 'momentum' in config else [])):
            for key,value in config[section].items():
                parameters.append(dict(strategy_id=name,section=section,parameter=key,value=value))
        for code,limits in config.get('caps',{}).items():
            for key,value in limits.items():
                parameters.append(dict(strategy_id=name,section='caps',parameter=code+'.'+key,value=value))
        result=portfolio_runner(PortfolioRunRequest(dataset=dataset,scores=folder/'scores',
            strategy=folder/'scores/strategy.toml',output=folder/'portfolio',initial_cash=args.initial_cash,
            commission_bps=args.commission_bps,slippage_bps=args.slippage_bps,lot_size=args.lot_size,run_settings=settings),quiet=True)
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
        selection_rule=settings.selection_rule or snapshot_summary.get('selection_rule','day_23'),
        comparison_version='1.0.0',baseline_preserved=True,baseline_parity='EXACT_NUMERIC_AND_METADATA_MATCH',
        snapshot=str(snapshot),ratio_months=len(batches),ratio_results=sum(len(b.batch.results) for b in batches),
        strategy_count=len(summaries),complete_scenarios=complete,blocked_scenarios=len(rows)-complete,
        research_only=True,historical_validated=False,automatic_winner_selection=False,
        common_cost_settings=dict(initial_cash=args.initial_cash,commission_bps=args.commission_bps,
            slippage_bps=args.slippage_bps,lot_size=args.lot_size),
        input_sha256=hashes,strategies=[{k:v for k,v in s.items() if k!='result'} for s in summaries])
    if settings.first_selection is not None:
        manifest.update(first_selection=str(settings.first_selection),source_ratio_months=source_months,
                        preserved_source_period=[str(settings.start),str(settings.end)])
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

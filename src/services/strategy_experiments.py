"""Re-score one saved ratio snapshot with separate strategy configurations."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import csv
import hashlib
import json
from pathlib import Path
import shutil

from src.ratios.results import RatioResult, RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch
from src.services.research_scoring import DEFAULT_STRATEGY, load_research_strategy, score_research_companies

ROOT = Path(__file__).resolve().parents[2]


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_csv(path, rows, fields):
    with Path(path).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]) if rows else fields)
        writer.writeheader();writer.writerows(rows)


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
    if (set(summary['selection_universe'])!=set(sectors.company_codes)
        or len(summary['selection_universe'])!=len(sectors.company_codes)
        or summary.get('research_only') is not True):
        raise ValueError('Saved research snapshot has a different universe or mode')
    for name, filename in [('sector_profiles_sha256','sector_ratio_profiles.toml'),
                           ('sector_history_sha256','company_sector_history.csv')]:
        if manifest[name]!=digest(ROOT/'config'/filename):
            raise ValueError('Sector history/profile changed since the ratio snapshot')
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


def score_saved_batches(batches, *, strategy_path=DEFAULT_STRATEGY, sector_catalog=None):
    sectors=sector_catalog or load_sector_catalog()
    decisions,components,months=[],[],[]
    for batch in batches:
        rows,parts=score_research_companies(batch,strategy_path=strategy_path,sector_catalog=sectors)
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


def write_saved_scores(output, *, batches, scored, strategy_path, snapshot_folder):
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
        ratio_recalculation=False,scoring_recalculation=True)
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    return summary

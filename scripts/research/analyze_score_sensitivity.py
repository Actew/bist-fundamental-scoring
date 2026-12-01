"""Shared score research: sensitivity, invariant audit, materiality and balance comparison."""
import argparse
import csv
import sys
import tomllib
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from src.cli import run_main
from src.file_io import read_csv, write_csv as _write_csv
from src.providers.materiality import load_policy, WARNING
from scripts.research import run_tool

from src.providers.kap_capital import ISTANBUL
from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import build_metric_snapshot
from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog
from src.services.score_companies import DEFAULT_STRATEGY, load_strategy, score_companies
from src.services.score_sensitivity import (compare_decisions, normalize_weights,
    perturb_one_weight, transitive_cross_release_metrics, transform_snapshot)

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'outputs/score_sensitivity'
SEED = 20261103


def write_csv(path, rows):
    if not rows:
        raise ValueError(f'No sensitivity output rows: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(path, rows)


def scenarios(base_weights, catalog):
    cases = [dict(id='baseline', family='baseline', weights=base_weights, policy='baseline')]
    for code in base_weights:
        for label, factor in [('minus25', Decimal('.75')), ('plus25', Decimal('1.25'))]:
            cases.append(dict(id=f'weight_{code.lower()}_{label}', family='weight_local',
                              weights=perturb_one_weight(base_weights, code, factor), policy='baseline'))
    cases.append(dict(id='equal_ratio_weights', family='weight_alternative',
                      weights=normalize_weights({c: Decimal(1) for c in base_weights}), policy='baseline'))
    categories = Counter(catalog.ratios[c].category for c in base_weights)
    cases.append(dict(id='equal_category_weights', family='weight_alternative', policy='baseline',
        weights=normalize_weights({c: Decimal(1)/categories[catalog.ratios[c].category] for c in base_weights})))
    for code in base_weights:
        cases.append(dict(id=f'leave_out_{code.lower()}', family='ratio_removal', policy='baseline',
                          weights=normalize_weights({c: w for c, w in base_weights.items() if c != code})))
    rng = random.Random(SEED)
    for n in range(100):
        factors = {c: Decimal(rng.randrange(750000, 1250001))/1000000 for c in base_weights}
        cases.append(dict(id=f'weight_joint_{n:03}', family='weight_joint', policy='baseline',
                          weights=normalize_weights({c: w*factors[c] for c, w in base_weights.items()})))
    for policy in ('ebitda_uniform_down20', 'ebitda_uniform_up20', 'ebitda_adverse_top5',
                   'ebitda_favorable_top5', 'operating_profit_denominator',
                   'strict_approximate_ebitda', 'strict_cross_release_ttm', 'strict_both',
                   'comparative_priority'):
        cases.append(dict(id=policy, family='method', weights=base_weights, policy=policy))
    return cases


def write_strategy(case, original):
    spec = json.loads(json.dumps(original))
    settings = spec['strategy']
    settings['id'] = 'sensitivity_' + case['id']
    settings['version'] = '1.0.0'
    lines = ['schema_version = 1', '[strategy]']
    for key, value in settings.items():
        lines.append(f'{key} = {json.dumps(value, ensure_ascii=False)}')
    lines.append('[weights]')
    lines.extend(f'{key} = "{value}"' for key, value in case['weights'].items())
    for code, limits in spec.get('caps', {}).items():
        if code in case['weights']:
            lines.append(f'[caps.{code}]')
            lines.extend(f'{key} = {json.dumps(value)}' for key, value in limits.items())
    path = OUTPUT / 'strategies' / (case['id']+'.toml')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines)+'\n', encoding='utf-8')
    load_strategy(path)
    return path


def analyze():
    import tomllib
    OUTPUT.mkdir(parents=True, exist_ok=True)
    sectors = load_sector_catalog()
    peer_catalog, approved, peer_reports = load_peer_data(sectors)
    reports = load_financial_reports(ROOT / 'data/BIST30_KAP_2025-10-23_asof_2026-10-23')
    all_reports = defaultdict(list)
    for report in reports + peer_reports:
        all_reports[report.company_ticker].append(report)
    tickers = sectors.company_codes + approved
    _, weights, _, original_hash = load_strategy()
    original = tomllib.loads(DEFAULT_STRATEGY.read_text(encoding='utf-8'))
    cases = scenarios(weights, sectors.ratio_catalog)
    engine = RawRatioEngine(peer_catalog)
    snapshots, baseline_results = {}, {}
    dependency_rows, metric_rows = [], []
    for offset in range(13):
        year, month = divmod(2025*12 + 9 + offset, 12)
        cut = datetime(year, month+1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        snapshots[cut] = {}
        baseline_results[cut] = {}
        for ticker in tickers:
            snapshot = build_metric_snapshot(all_reports[ticker], company_code=ticker, as_of=cut,
                                             sector_catalog=peer_catalog)
            snapshots[cut][ticker] = snapshot
            results = engine.calculate_all(snapshot)
            baseline_results[cut][ticker] = results
            for metric in snapshot.metrics.values():
                metric_rows.append(dict(as_of=cut, company_code=ticker, metric_code=metric.code,
                    value=metric.value, basis=metric.basis, available_at=metric.available_at,
                    source_ids='|'.join(metric.source_ids)))
            for result in results:
                if result.ratio_code not in weights:
                    continue
                dependencies = transitive_cross_release_metrics(snapshot, result.inputs)
                dependency_rows.append(dict(as_of=cut, company_code=ticker, sector_group=result.sector_group,
                    role='selection' if ticker in sectors.company_codes else 'comparison_only',
                    ratio_code=result.ratio_code, status=result.status.value,
                    approximate_ebitda='APPROXIMATE_EBITDA' in result.flags,
                    cross_release_ttm=bool(dependencies), dependency_metrics='|'.join(dependencies),
                    direct_cross_release_flag='CROSS_RELEASE_TTM' in result.flags,
                    source_ids='|'.join(result.source_report_ids)))
        print('snapshots', cut.date(), flush=True)
    write_csv(OUTPUT/'baseline_metric_inputs.csv', metric_rows)
    write_csv(OUTPUT/'dependency_audit.csv', dependency_rows)
    all_decisions, monthly, changed_metrics, changed_ratios, boundary, scenario_rows = [], [], [], [], [], []
    baseline_decisions = {}
    for case in cases:
        strategy_path = write_strategy(case, original)
        case_metrics, case_decisions = [], []
        for cut, snapshot_map in snapshots.items():
            selected = {r['company_code'] for r in baseline_decisions.get(cut, ()) if r['selected']}
            main_results, comparison_results = [], []
            for ticker, snapshot in snapshot_map.items():
                transformed = transform_snapshot(snapshot, case['policy'], reports=all_reports[ticker],
                                                   selected=ticker in selected)
                results = (baseline_results[cut][ticker] if case['policy'] == 'baseline'
                           else engine.calculate_all(transformed))
                if case['policy'] != 'baseline':
                    for code in sorted(set(snapshot.metrics) | set(transformed.metrics)):
                        before, after = snapshot.metrics.get(code), transformed.metrics.get(code)
                        if before != after:
                            changed_metrics.append(dict(scenario=case['id'], as_of=cut, company_code=ticker,
                                metric_code=code, before_value=before.value if before else None,
                                after_value=after.value if after else None, before_basis=before.basis if before else '',
                                after_basis=after.basis if after else '',
                                source_ids='|'.join(after.source_ids) if after else ''))
                    for before, after in zip(baseline_results[cut][ticker], results):
                        if (before.status, before.value) != (after.status, after.value):
                            changed_ratios.append(dict(scenario=case['id'], as_of=cut, company_code=ticker,
                                role='selection' if ticker in sectors.company_codes else 'comparison_only',
                                ratio_code=after.ratio_code, before_status=before.status.value,
                                after_status=after.status.value, before_value=before.value, after_value=after.value,
                                selected_in_strategy=after.ratio_code in case['weights'],
                                source_ids='|'.join(after.source_report_ids), flags='|'.join(after.flags)))
                (main_results if ticker in sectors.company_codes else comparison_results).extend(results)
            decisions, _ = score_companies(main_results, as_of=cut, sector_catalog=sectors,
                peer_results=comparison_results, peer_sector_catalog=peer_catalog, strategy_path=strategy_path)
            if case['id'] == 'baseline':
                baseline_decisions[cut] = decisions
                ranked = sorted((r for r in decisions if r['rank']), key=lambda r: r['rank'])
                boundary.append(dict(as_of=cut, fifth=ranked[4]['company_code'], sixth=ranked[5]['company_code'],
                    fifth_score=ranked[4]['score'], sixth_score=ranked[5]['score'],
                    score_gap=ranked[4]['score']-ranked[5]['score']))
            stats = dict(scenario=case['id'], family=case['family'], as_of=cut,
                         **compare_decisions(baseline_decisions[cut], decisions))
            monthly.append(stats)
            case_metrics.append(stats)
            case_decisions.extend(dict(scenario=case['id'], family=case['family'], **r) for r in decisions)
        all_decisions.extend(case_decisions)
        correlations = [r['spearman_common'] for r in case_metrics if r['spearman_common'] is not None]
        score_deltas = [r['mean_abs_score_change'] for r in case_metrics if r['mean_abs_score_change'] is not None]
        scenario_rows.append(dict(scenario=case['id'], family=case['family'], policy=case['policy'],
            eligible=sum(r['eligible'] for r in case_metrics),
            eligibility_gained=sum(r['eligibility_gained'] for r in case_metrics),
            eligibility_lost=sum(r['eligibility_lost'] for r in case_metrics),
            top5_overlap_slots=sum(r['top5_overlap'] for r in case_metrics),
            baseline_selected_slots=sum(r['baseline_selected_count'] for r in case_metrics),
            selected_slots=sum(r['scenario_selected_count'] for r in case_metrics),
            same_top5_months=sum(r['top5_same_set'] for r in case_metrics),
            mean_spearman_common=sum(correlations)/len(correlations) if correlations else None,
            mean_abs_score_change=sum(score_deltas)/len(score_deltas) if score_deltas else None,
            min_monthly_overlap=min(r['top5_overlap'] for r in case_metrics),
            max_abs_score_change=max((r['max_abs_score_change'] for r in case_metrics
                                     if r['max_abs_score_change'] is not None), default=None),
            strategy_sha256=hashlib.sha256(strategy_path.read_bytes()).hexdigest()))
        print(case['id'], 'eligible', scenario_rows[-1]['eligible'], 'overlap',
              scenario_rows[-1]['top5_overlap_slots'], flush=True)
    # Numerical reproduction against the preceding production run, before any interpretation.
    with (ROOT/'outputs/financial_scores_with_peers/company_scores.csv').open(encoding='utf-8-sig') as stream:
        existing = {(datetime.fromisoformat(r['as_of']), r['company_code']): r for r in csv.DictReader(stream)}
    for cut, rows in baseline_decisions.items():
        for row in rows:
            old = existing[cut, row['company_code']]
            if (old['status'] != row['status'] or old['selected'] != str(row['selected'])
                    or (Decimal(old['score']) if old['score'] else None) != row['score']):
                raise ValueError('Sensitivity baseline does not reproduce production')
    write_csv(OUTPUT/'scenario_summary.csv', scenario_rows)
    write_csv(OUTPUT/'monthly_comparisons.csv', monthly)
    write_csv(OUTPUT/'company_decisions.csv', all_decisions)
    write_csv(OUTPUT/'changed_metrics.csv', changed_metrics)
    write_csv(OUTPUT/'changed_ratios.csv', changed_ratios)
    write_csv(OUTPUT/'baseline_top5_boundary.csv', boundary)
    frequency = []
    for family in sorted({c['family'] for c in cases}):
        names = {c['id'] for c in cases if c['family'] == family}
        for ticker in sectors.company_codes:
            subset = [r for r in all_decisions if r['scenario'] in names and r['company_code'] == ticker]
            frequency.append(dict(family=family, company_code=ticker, scenario_months=len(subset),
                eligible=sum(r['status']=='ELIGIBLE' for r in subset), selected=sum(r['selected'] for r in subset)))
    write_csv(OUTPUT/'selection_frequency.csv', frequency)
    paths = [DEFAULT_STRATEGY, ROOT/'config/peer_company_reviews.toml', ROOT/'config/borrowing_note_reviews.toml',
             ROOT/'config/equity_comparative_reviews.toml', ROOT/'config/supplemental_financial_reports.toml',
             ROOT/'config/company_sector_history.csv', ROOT/'config/sector_ratio_profiles.toml',
             ROOT/'config/ratio_definitions.toml', ROOT/'config/metric_definitions.toml',
             ROOT/'data/peer_financials/manifest.csv',
             ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23/manifest.csv',
             Path(__file__), ROOT/'src/services/score_sensitivity.py',
             ROOT/'src/file_io.py', ROOT/'scripts/research/__init__.py',
             ROOT/'src/services/score_companies.py', ROOT/'src/ratios/metrics.py',
             ROOT/'src/ratios/financial_ratios.py']
    summary = dict(scenarios=len(cases), families=dict(Counter(c['family'] for c in cases)),
        months=13, selection_companies=len(sectors.company_codes), comparison_companies=list(approved),
        seed=SEED, returns_backtest=False, baseline_reproduced=True,
        production_strategy_sha256=original_hash,
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUTPUT/'run_manifest.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)

MATERIALITY_OUTPUT = ROOT / "outputs/materiality_impact"
BALANCE_BEFORE = ROOT / "outputs/financial_scores_before_balance_review_2026-11-05"
BALANCE_AFTER = ROOT / "outputs/financial_scores_balance_review_2026-11-05"
BALANCE_DESCRIPTION = 'Compare the protected baseline with the separately generated balance review run.'

def recorded_input_path(project, relative):
    """Locate moved scripts without accepting a changed source hash."""
    path = project / relative
    if not path.exists() and Path(relative).parent == Path('scripts'):
        moved = project / 'scripts/research' / Path(relative).name
        if moved.is_file():
            return moved
    return path

def audit():
    import pandas as pd
    root = Path('outputs/score_sensitivity')
    manifest = json.loads((root/'run_manifest.json').read_text(encoding='utf-8'))
    project = Path(__file__).resolve().parents[2]
    for relative, expected in manifest['input_sha256'].items():
        if hashlib.sha256(recorded_input_path(project, relative).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Sensitivity input changed after the run: {relative}')
    summary = pd.read_csv(root/'scenario_summary.csv')
    decisions = pd.read_csv(root/'company_decisions.csv')
    months = pd.read_csv(root/'monthly_comparisons.csv')
    metrics = pd.read_csv(root/'baseline_metric_inputs.csv')
    dependency = pd.read_csv(root/'dependency_audit.csv')
    baseline = decisions[decisions.scenario == 'baseline']
    for row in summary.itertuples():
        strategy = root/'strategies'/f'{row.scenario}.toml'
        if hashlib.sha256(strategy.read_bytes()).hexdigest() != row.strategy_sha256:
            raise ValueError('Scenario strategy file changed after the run')
    if not (len(summary) == manifest['scenarios'] == 139
            and len(decisions) == 139*390 and len(months) == 139*13
            and not decisions.duplicated(['scenario', 'as_of', 'company_code']).any()):
        raise ValueError('Sensitivity matrix incomplete or duplicated')
    if decisions[decisions.status != 'ELIGIBLE'].score.notna().any():
        raise ValueError('Excluded company received a numeric score')
    if decisions[decisions.selected].status.ne('ELIGIBLE').any():
        raise ValueError('Ineligible company selected')
    if set(decisions.company_code) & set(manifest['comparison_companies']):
        raise ValueError('Comparison-only company entered selection output')
    if not (decisions.groupby(['scenario', 'as_of']).company_code.nunique() == 30).all():
        raise ValueError('Selection universe changed')
    if (pd.to_datetime(metrics.available_at, utc=True) > pd.to_datetime(metrics.as_of, utc=True)).any():
        raise ValueError('Future metric available in research baseline')
    base_states = baseline[['as_of', 'company_code', 'status']]
    weighted = decisions[decisions.family.str.startswith('weight_')].merge(
        base_states, on=['as_of', 'company_code'], suffixes=('', '_baseline'))
    if weighted.status.ne(weighted.status_baseline).any():
        raise ValueError('Weight-only change affected eligibility')
    for scenario in ('ebitda_uniform_down20', 'ebitda_uniform_up20'):
        pair = decisions[decisions.scenario == scenario].merge(
            baseline[['as_of', 'company_code', 'score', 'selected']],
            on=['as_of', 'company_code'], suffixes=('', '_baseline'))
        valid = pair.score.notna()
        if ((pair.loc[valid, 'score']-pair.loc[valid, 'score_baseline']).abs().gt(1e-10).any()
                or pair.selected.ne(pair.selected_baseline).any()):
            raise ValueError('Uniform positive EBITDA scaling broke rank invariance')
    joint = decisions[decisions.family == 'weight_joint']
    stability = joint.groupby(['as_of', 'company_code']).agg(
        tested_scenarios=('scenario', 'size'), eligible=('status', lambda s: (s == 'ELIGIBLE').sum()),
        selected=('selected', 'sum')).reset_index()
    stability['selection_fraction'] = stability.selected/stability.tested_scenarios
    stability = stability.merge(baseline[['as_of', 'company_code', 'selected']],
        on=['as_of', 'company_code'], suffixes=('', '_baseline'))
    stability.to_csv(root/'company_selection_stability.csv', index=False, encoding='utf-8-sig')
    missing_flags = dependency[(dependency.status == 'OK') & dependency.cross_release_ttm
                               & ~dependency.direct_cross_release_flag]
    missing_flags.to_csv(root/'transitive_ttm_flag_gaps.csv', index=False, encoding='utf-8-sig')
    result = dict(scenarios=139, decision_rows=len(decisions), monthly_comparisons=len(months),
                  baseline_eligible=int((baseline.status == 'ELIGIBLE').sum()),
                  baseline_selected=int(baseline.selected.sum()),
                  all_invariants_passed=True, transitive_flag_gap_rows=len(missing_flags),
                  production_strategy_changed=False)
    (root/'audit_summary.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result))

def read_materiality(path):
    with path.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))

def write_materiality(name, rows, fields):
    _write_csv(MATERIALITY_OUTPUT/name, rows, fields)

def compare_materiality():
    MATERIALITY_OUTPUT.mkdir(parents=True,exist_ok=True)
    before=ROOT/'outputs/financial_scores_before_materiality_2026-11-04'
    after=ROOT/'outputs/financial_scores_with_peers'
    old_strategy=tomllib.loads((ROOT/'outputs/fx_reviews_before_materiality_2026-11-04/scoring_strategy.toml').read_text(encoding='utf-8'))
    new_strategy=tomllib.loads((ROOT/'config/scoring_strategy.toml').read_text(encoding='utf-8'))
    if old_strategy['weights']!=new_strategy['weights'] or old_strategy['caps']!=new_strategy['caps']:
        raise ValueError('Weights/caps changed during materiality experiment')
    for field in ('minimum_peers','minimum_ratios','top_n','missing_policy','peer_policy','normalization'):
        if old_strategy['strategy'][field]!=new_strategy['strategy'][field]:raise ValueError('Scoring rule changed: '+field)
    old={ (r['as_of'],r['company_code']):r for r in read_materiality(before/'company_scores.csv')}
    new=read_materiality(after/'company_scores.csv')
    if len(old)!=390 or set(old)!={(r['as_of'],r['company_code']) for r in new}:raise ValueError('Selection universe/cuts changed')
    deltas=[]
    for row in new:
        prior=old[row['as_of'],row['company_code']]
        if row['catalog_version']!=prior['catalog_version'] or row['peer_review_sha256']!=prior['peer_review_sha256']:
            raise ValueError('Sector/formula/peer universe changed')
        delta=Decimal(row['score'])-Decimal(prior['score']) if row['score'] and prior['score'] else None
        deltas.append(dict(as_of=row['as_of'],company_code=row['company_code'],old_status=prior['status'],new_status=row['status'],
            old_score=prior['score'],new_score=row['score'],score_delta=delta,old_rank=prior['rank'],new_rank=row['rank'],
            old_selected=prior['selected'],new_selected=row['selected']))
    write_materiality('company_score_comparison.csv',deltas,list(deltas[0]))
    months=[]
    for cut in sorted({r['as_of'] for r in new}):
        old_selected=[r['company_code'] for r in sorted((r for r in old.values() if r['as_of']==cut and r['selected']=='True'),key=lambda r:int(r['rank']))]
        new_selected=[r['company_code'] for r in sorted((r for r in new if r['as_of']==cut and r['selected']=='True'),key=lambda r:int(r['rank']))]
        months.append(dict(as_of=cut,old_selected='|'.join(old_selected),new_selected='|'.join(new_selected),changed=old_selected!=new_selected))
    write_materiality('monthly_selection_comparison.csv',months,list(months[0]))
    old_metrics={ (r['as_of'],r['company_code'],r['metric_code']):r for r in read_materiality(ROOT/'outputs/ttm_measurement_before_materiality_2026-11-04/metric_measurement_checks.csv')}
    metrics=read_materiality(ROOT/'outputs/ttm_measurement_review/metric_measurement_checks.csv')
    recovered=[r for r in metrics if old_metrics[r['as_of'],r['company_code'],r['metric_code']]['status']!='OK' and r['status']=='OK']
    if any(WARNING not in r['flags'] for r in recovered):raise ValueError('Tolerance recovery lost warning')
    warning_rows=[r for r in metrics if WARNING in r['flags']]
    write_materiality('recovered_ttm_metrics.csv',recovered,list(metrics[0]))
    write_materiality('warning_ttm_metrics.csv',warning_rows,list(metrics[0]))
    policy=load_policy();reviews=json.loads((ROOT/'config/fx_measurement_reviews.json').read_text(encoding='utf-8'))['reviews']
    exceptions=[]
    for row in reviews:
        if row['company_code']=='TAVHL' and {'CFO_TTM','D_AND_A_TTM'}&set(row['allowed_metrics']):raise ValueError('TAV scope ambiguity bypassed')
        if row['company_code']=='THYAO' and 'CFO_TTM' in row['allowed_metrics']:raise ValueError('THY cash classification bypassed')
        if row['report_id']=='1650586' and 'CFO_TTM' in row['allowed_metrics']:raise ValueError('ENKA year conflict bypassed')
        for evidence in row['policy_evidence']:
            if evidence['kind']!='depreciation_expense':continue
            proof=evidence['reconciliation']
            for i,pair in enumerate(proof['proof'].get('pair_checks',[])):
                if pair['status']!='ACCEPTED_WITH_WARNING':continue
                exceptions.append(dict(company_code=row['company_code'],report_id=row['report_id'],period_end=row['period_end'],
                    column='current' if i==0 else 'comparative',source_url=row['source_url'],expense_page=proof['proof']['page'],
                    reported_cash_flow=pair['reported'],expense_note=pair['corroborating'],difference_try=pair['difference_try'],
                    relative_difference=pair['relative_difference'],absolute_limit_try=str(policy.absolute_limit_try),
                    relative_limit=str(policy.relative_limit),policy_version=policy.version,warning=WARNING))
    write_materiality('accepted_differences.csv',exceptions,list(exceptions[0]) if exceptions else ['company_code','report_id','difference_try'])
    before_summary=json.loads((ROOT/'outputs/ttm_measurement_before_materiality_2026-11-04/summary.json').read_text(encoding='utf-8'))
    current_summary=json.loads((ROOT/'outputs/ttm_measurement_review/summary.json').read_text(encoding='utf-8'))
    coverage=json.loads((ROOT/'outputs/ttm_source_completion/summary.json').read_text(encoding='utf-8'))
    score_summary=json.loads((after/'summary.json').read_text(encoding='utf-8'))
    if (coverage['materiality_policy_sha256']!=policy.sha256
            or current_summary['materiality_policy_sha256']!=policy.sha256
            or score_summary['materiality_policy_sha256']!=policy.sha256):
        raise ValueError('Materiality comparison mixed stale policy outputs')
    largest=max((abs(r['score_delta']) for r in deltas if r['score_delta'] is not None),default=Decimal(0))
    summary=dict(materiality_version=policy.version,materiality_sha256=policy.sha256,accepted_source_differences=len(exceptions),
        absolute_limit_try=str(policy.absolute_limit_try),relative_limit=str(policy.relative_limit),
        recovered_metric_rows=len(recovered),recovered_by_code=dict(Counter(r['metric_code'] for r in recovered)),
        warning_metric_rows=len(warning_rows),old_unverified=before_summary['metric_statuses']['UNVERIFIED'],
        new_unverified=current_summary['metric_statuses']['UNVERIFIED'],
        changed_company_statuses=sum(r['old_status']!=r['new_status'] for r in deltas),
        changed_score_values=sum(r['score_delta'] is not None and r['score_delta']!=0 for r in deltas),
        max_absolute_score_delta='0' if largest==0 else str(largest),
        changed_ranks=sum(r['old_rank']!=r['new_rank'] for r in deltas),
        changed_selection_months=sum(r['changed'] for r in months),decision_counts=dict(Counter(r['status'] for r in new)),
        source_statuses=coverage['required_source_status'],ratio_statuses=coverage['active_strategy_ratio_statuses'],
        important_ambiguities_still_blocked=True,weights_caps_and_peer_rules_unchanged=True)
    (MATERIALITY_OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))

def compare_balances(argv=None):
    parser = argparse.ArgumentParser(description=BALANCE_DESCRIPTION)
    parser.add_argument('--before', type=Path, default=BALANCE_BEFORE)
    parser.add_argument('--after', type=Path, default=BALANCE_AFTER)
    parser.add_argument('--as-of', help='Compare one monthly date, YYYY-MM-DD')
    args = parser.parse_args(argv)
    before_folder, after_folder = args.before, args.after
    changes = []
    counts = {}
    for filename, keys, fields in (
        ('company_scores.csv', ('company_code', 'as_of'), ('status', 'score', 'rank', 'selected')),
        ('ratio_score_components.csv', ('company_code', 'as_of', 'ratio_code'), ('status', 'raw_value')),
    ):
        before = {tuple(r[k] for k in keys): r for r in read_csv(before_folder / filename)
                  if args.as_of is None or r['as_of'][:10]==args.as_of}
        after = {tuple(r[k] for k in keys): r for r in read_csv(after_folder / filename)
                 if args.as_of is None or r['as_of'][:10]==args.as_of}
        if not before or not after:
            raise ValueError('No rows for the requested comparison date')
        if before.keys() != after.keys():
            raise ValueError('Comparison keys differ')
        counts[filename] = len(before)
        for key, old in before.items():
            new = after[key]
            for field in fields:
                if old[field] != new[field]:
                    changes.append(dict(file=filename, key='|'.join(key), field=field,
                                        before=old[field], after=new[field]))
    _write_csv(after_folder/'changes.csv', changes, ['file', 'key', 'field', 'before', 'after'])
    old_summary = json.loads((before_folder / 'summary.json').read_text(encoding='utf-8'))
    new_summary = json.loads((after_folder / 'summary.json').read_text(encoding='utf-8'))
    if args.as_of:
        for summary in (old_summary,new_summary):
            summary['months']=[m for m in summary['months'] if m['as_of'][:10]==args.as_of]
        old_summary['decision_counts']=dict(Counter(r['status'] for r in read_csv(before_folder/'company_scores.csv')
                                                    if r['as_of'][:10]==args.as_of))
        new_summary['decision_counts']=dict(Counter(r['status'] for r in read_csv(after_folder/'company_scores.csv')
                                                    if r['as_of'][:10]==args.as_of))
    result = dict(compared_rows=counts, changes=dict(Counter(r['file'] + ':' + r['field'] for r in changes)),
        before_decisions=old_summary['decision_counts'], after_decisions=new_summary['decision_counts'],
        changed_selection_months=[n['as_of'] for o, n in zip(old_summary['months'], new_summary['months'])
                                 if o['selected'] != n['selected']],
        hashes={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (before_folder.resolve()/'company_scores.csv', after_folder.resolve()/'company_scores.csv',
                          ROOT/'config/financial_item_mappings.csv', ROOT/'config/metric_definitions.toml',
                          ROOT/'src/providers/balance_measurement.py', ROOT/'src/ratios/metrics.py')})
    (after_folder / 'comparison.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))


def main(argv=None):
    tokens = list(sys.argv[1:] if argv is None else argv)
    if not tokens:
        return analyze()  # Preserve the original no-argument research command.
    return run_tool({'analyze': analyze, 'audit': audit,
                     'materiality': compare_materiality, 'compare-balances': compare_balances},
                    argv=tokens, passthrough=('compare-balances',))


if __name__ == '__main__':
    run_main(main)

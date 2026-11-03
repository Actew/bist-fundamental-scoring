"""Reproducible offline financial-score robustness study, with no return optimization."""
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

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

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'outputs/score_sensitivity'
SEED = 20261103


def write_csv(path, rows):
    if not rows:
        raise ValueError(f'No sensitivity output rows: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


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


def main():
    import tomllib
    OUTPUT.mkdir(parents=True, exist_ok=True)
    sectors = load_sector_catalog()
    peer_catalog, approved, peer_reports = load_peer_data(sectors)
    reports = load_financial_reports(ROOT / 'outputs/BIST30_KAP_2025-10-23_asof_2026-10-23')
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
             ROOT/'outputs/peer_financials/manifest.csv',
             ROOT/'outputs/BIST30_KAP_2025-10-23_asof_2026-10-23/manifest.csv',
             Path(__file__), ROOT/'src/services/score_sensitivity.py',
             ROOT/'src/services/score_companies.py', ROOT/'src/ratios/metrics.py',
             ROOT/'src/ratios/financial_ratios.py']
    summary = dict(scenarios=len(cases), families=dict(Counter(c['family'] for c in cases)),
        months=13, selection_companies=len(sectors.company_codes), comparison_companies=list(approved),
        seed=SEED, returns_backtest=False, baseline_reproduced=True,
        production_strategy_sha256=original_hash,
        input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
    (OUTPUT/'run_manifest.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()

"""Independent output invariants and selection stability for the sensitivity study."""
import json
import hashlib
from pathlib import Path

import pandas as pd


def recorded_input_path(project, relative):
    """Locate moved scripts without accepting a changed source hash."""
    path = project / relative
    if not path.exists() and Path(relative).parent == Path('scripts'):
        moved = project / 'scripts/research' / Path(relative).name
        if moved.is_file():
            return moved
    return path


def main():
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


if __name__ == '__main__':
    main()

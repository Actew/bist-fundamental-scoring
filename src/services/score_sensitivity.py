"""Research-only perturbations; production ratios and strategy are never changed."""
from dataclasses import replace
from datetime import date
from decimal import Decimal

from src.ratios.metrics import MetricIssue, MetricValue
from src.ratios.results import RatioStatus

CROSS_RELEASE_BASES = frozenset({
    'ttm_verified_translated_historical_same_filing_comparative',
    'ttm_verified_translated_historical_three_filings',
    'ttm_ytd_plus_previous_fy_minus_previous_ytd',
    'ttm_ytd_plus_previous_fy_minus_same_filing_comparative',
    'sensitivity_comparative_priority_ttm',
    'ttm_common_purchasing_power_same_filing_comparative',
    'ttm_common_purchasing_power_three_filings',
    'ttm_verified_nominal_same_filing_comparative',
    'ttm_verified_nominal_three_filings',
})
TTM_ITEMS = {
    'REVENUE_TTM': ('REVENUE',),
    'OPERATING_PROFIT_TTM': ('OPERATING_PROFIT',),
    'NET_INCOME_TTM': ('NET_INCOME_ATTRIBUTABLE_TO_OWNERS', 'NET_INCOME'),
    'CFO_TTM': ('CASH_FLOW_FROM_OPERATING_ACTIVITIES',),
    'D_AND_A_TTM': ('DEPRECIATION_AND_AMORTIZATION',),
}


def normalize_weights(values):
    """Keep positive Decimal weights and an exact sum of one for TOML loading."""
    if not values or any(not v.is_finite() or v <= 0 for v in values.values()):
        raise ValueError('Weights must be positive finite Decimals')
    total = sum(values.values(), Decimal(0))
    out = {code: (value / total).quantize(Decimal('1e-24')) for code, value in values.items()}
    last = next(reversed(out))
    out[last] += Decimal(1) - sum(out.values(), Decimal(0))
    if any(v <= 0 for v in out.values()):
        raise ValueError('Weight normalization lost a positive weight')
    return out


def perturb_one_weight(weights, code, factor):
    """Change the requested final weight; other weights keep their proportions."""
    target = weights[code] * factor
    if target <= 0 or target >= 1:
        raise ValueError('Target weight must lie between zero and one')
    return normalize_weights({c: target if c == code else w * (1-target)/(1-weights[code])
                              for c, w in weights.items()})


def transitive_cross_release_metrics(snapshot, input_codes):
    codes = set(input_codes)
    if 'EBITDA_TTM' in codes:
        codes.update(('OPERATING_PROFIT_TTM', 'D_AND_A_TTM'))
    return tuple(sorted(c for c in codes if c in snapshot.metrics
                        and snapshot.metrics[c].basis in CROSS_RELEASE_BASES))


def _rebuild_ebitda(metrics, issues):
    operating = metrics.get('OPERATING_PROFIT_TTM')
    depreciation = metrics.get('D_AND_A_TTM')
    if operating is None or depreciation is None:
        metrics.pop('EBITDA_TTM', None)
        issues['EBITDA_TTM'] = MetricIssue('EBITDA_TTM', RatioStatus.UNVERIFIED_INPUT,
                                          'Sensitivity policy rejects an EBITDA dependency')
        return
    if operating.currency != depreciation.currency:
        raise ValueError('Sensitivity EBITDA currency mismatch')
    metrics['EBITDA_TTM'] = MetricValue(
        'EBITDA_TTM', operating.value + depreciation.value, operating.currency,
        operating.period_end, max(operating.available_at, depreciation.available_at),
        tuple(dict.fromkeys(operating.source_ids + depreciation.source_ids)),
        'operating_profit_plus_depreciation',
    )
    issues.pop('EBITDA_TTM', None)


def _reported_value(report, codes, *, comparative=False):
    for code in codes:
        matches = [i for i in report.items if i.item_code == code or i.item_code.startswith(code+'__')]
        if len(matches) != 1:
            continue
        item = matches[0]
        if item.value is None:
            continue
        if comparative:
            if (item.comparative_value is None
                    or item.comparative_basis != 'same_filing_reported_comparative'
                    or item.statement_type not in {'income_statement', 'cash_flow'}
                    or item.period_start != date(report.year, 1, 1)
                    or item.period_end != report.period_end
                    or item.comparative_period_start != date(report.year-1, 1, 1)
                    or item.comparative_period_end != report.period_end.replace(year=report.year-1)):
                continue
            return item.comparative_value * report.unit_multiplier
        return item.value * report.unit_multiplier
    return None


def transform_snapshot(snapshot, policy, *, reports=(), selected=False):
    """Return a separate scenario snapshot; never mutate the financial archive.

    comparative_priority is a diagnostic, not a purchasing-power restatement:
    the previous FY still comes from its own filing.
    """
    if policy == 'baseline':
        return snapshot
    metrics, issues = dict(snapshot.metrics), dict(snapshot.issues)
    if policy in {'strict_cross_release_ttm', 'strict_both'}:
        for code in tuple(metrics):
            if metrics[code].basis in CROSS_RELEASE_BASES:
                metrics.pop(code)
                issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT,
                                           'Sensitivity policy rejects cross-release TTM')
        if 'EBITDA_TTM' in metrics:
            _rebuild_ebitda(metrics, issues)
    if policy in {'strict_approximate_ebitda', 'strict_both'}:
        if 'EBITDA_TTM' in metrics:
            metrics.pop('EBITDA_TTM')
            issues['EBITDA_TTM'] = MetricIssue('EBITDA_TTM', RatioStatus.UNVERIFIED_INPUT,
                                              'Sensitivity policy rejects approximate EBITDA')
    elif policy == 'comparative_priority':
        eligible = [r for r in reports if r.company_ticker == snapshot.company_code
                    and r.available_at <= snapshot.as_of and r.published_at <= snapshot.as_of
                    and r.period_end <= snapshot.as_of.date()
                    and r.is_consolidated == snapshot.is_consolidated]
        current = max((r for r in eligible if r.period_end == snapshot.report_period_end
                       and r.available_at == snapshot.report_available_at),
                      key=lambda r: r.version, default=None)
        if current and current.period != 'FY':
            fy = max((r for r in eligible if r.period_end == date(current.year-1, 12, 31)
                      and r.currency == current.currency),
                     key=lambda r: (r.available_at, r.version), default=None)
            if fy:
                changed = False
                for code, item_codes in TTM_ITEMS.items():
                    existing = metrics.get(code)
                    # Preserve validated same-filing FY-from-equity supplements.
                    if existing is None or existing.basis not in CROSS_RELEASE_BASES:
                        continue
                    # All three terms must use the same profit definition;
                    # never combine owner-attributable profit with total profit.
                    chosen = next((item for item in item_codes
                                   if _reported_value(current, (item,)) is not None), None)
                    if chosen is None:
                        continue
                    values = (_reported_value(current, (chosen,)), _reported_value(fy, (chosen,)),
                              _reported_value(current, (chosen,), comparative=True))
                    if any(v is None for v in values):
                        continue
                    metrics[code] = replace(existing, value=values[0]+values[1]-values[2],
                                            source_ids=(current.source_report_id, fy.source_report_id),
                                            available_at=max(current.available_at, fy.available_at),
                                            basis='sensitivity_comparative_priority_ttm')
                    changed = True
                if changed:
                    _rebuild_ebitda(metrics, issues)
    elif policy in {'ebitda_uniform_down20', 'ebitda_uniform_up20',
                    'ebitda_adverse_top5', 'ebitda_favorable_top5', 'operating_profit_denominator'}:
        ebitda = metrics.get('EBITDA_TTM')
        if ebitda:
            if policy == 'operating_profit_denominator':
                operating = metrics.get('OPERATING_PROFIT_TTM')
                if operating is None:
                    raise ValueError('Missing operating profit for diagnostic denominator')
                value = operating.value
            else:
                down = (policy == 'ebitda_uniform_down20'
                        or policy == 'ebitda_adverse_top5' and selected
                        or policy == 'ebitda_favorable_top5' and not selected)
                value = ebitda.value * (Decimal('.8') if down else Decimal('1.2'))
            metrics['EBITDA_TTM'] = replace(ebitda, value=value)
    elif policy not in {'strict_cross_release_ttm', 'strict_both', 'strict_approximate_ebitda'}:
        raise ValueError(f'Unknown sensitivity policy: {policy}')
    return replace(snapshot, metrics=metrics, issues=issues,
                   flags=snapshot.flags + ('RESEARCH_SENSITIVITY_'+policy.upper(),))


def compare_decisions(baseline, scenario):
    """Per-cut comparison; rank displacement uses each full eligible universe."""
    import pandas as pd
    left, right = ({r['company_code']: r for r in rows} for rows in (baseline, scenario))
    if set(left) != set(right):
        raise ValueError('Sensitivity comparison requires the same company universe')
    a = {c for c, r in left.items() if r['status'] == 'ELIGIBLE'}
    b = {c for c, r in right.items() if r['status'] == 'ELIGIBLE'}
    common = sorted(a & b)
    old_selected = {c for c, r in left.items() if r['selected']}
    new_selected = {c for c, r in right.items() if r['selected']}
    correlation = None
    if len(common) >= 2:
        x = pd.Series([float(left[c]['score']) for c in common]).rank(method='average')
        y = pd.Series([float(right[c]['score']) for c in common]).rank(method='average')
        if x.nunique() > 1 and y.nunique() > 1:
            correlation = x.corr(y)
    common_top = lambda mapping: {c for c in sorted(common, key=lambda c: (-mapping[c]['score'], c))[:5]}
    return dict(eligible=len(b), eligibility_gained=len(b-a), eligibility_lost=len(a-b),
                common_eligible=len(common), top5_overlap=len(old_selected & new_selected),
                baseline_selected_count=len(old_selected), scenario_selected_count=len(new_selected),
                top5_same_set=old_selected == new_selected, spearman_common=correlation,
                fixed_common_top5_overlap=len(common_top(left) & common_top(right)),
                fixed_common_selected_count=min(5, len(common)),
                mean_abs_score_change=(sum(abs(right[c]['score']-left[c]['score']) for c in common)
                                       / len(common) if common else None),
                max_abs_score_change=max((abs(right[c]['score']-left[c]['score']) for c in common), default=None),
                mean_abs_rank_change=(sum(abs(right[c]['rank']-left[c]['rank']) for c in common)
                                      / len(common) if common else None),
                baseline_top5='|'.join(sorted(old_selected)), scenario_top5='|'.join(sorted(new_selected)))

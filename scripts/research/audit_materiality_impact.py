"""Paired strict-versus-warning comparison of raw metrics, scores and selections."""
import csv
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import tomllib

from src.providers.materiality import load_policy, WARNING

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'outputs/materiality_impact'


def read(path):
    with path.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))


def write(name,rows,fields):
    with (OUTPUT/name).open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=fields);w.writeheader();w.writerows(rows)


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    before=ROOT/'outputs/financial_scores_before_materiality_2026-11-04'
    after=ROOT/'outputs/financial_scores_with_peers'
    old_strategy=tomllib.loads((ROOT/'outputs/fx_reviews_before_materiality_2026-11-04/scoring_strategy.toml').read_text(encoding='utf-8'))
    new_strategy=tomllib.loads((ROOT/'config/scoring_strategy.toml').read_text(encoding='utf-8'))
    if old_strategy['weights']!=new_strategy['weights'] or old_strategy['caps']!=new_strategy['caps']:
        raise ValueError('Weights/caps changed during materiality experiment')
    for field in ('minimum_peers','minimum_ratios','top_n','missing_policy','peer_policy','normalization'):
        if old_strategy['strategy'][field]!=new_strategy['strategy'][field]:raise ValueError('Scoring rule changed: '+field)
    old={ (r['as_of'],r['company_code']):r for r in read(before/'company_scores.csv')}
    new=read(after/'company_scores.csv')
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
    write('company_score_comparison.csv',deltas,list(deltas[0]))
    months=[]
    for cut in sorted({r['as_of'] for r in new}):
        old_selected=[r['company_code'] for r in sorted((r for r in old.values() if r['as_of']==cut and r['selected']=='True'),key=lambda r:int(r['rank']))]
        new_selected=[r['company_code'] for r in sorted((r for r in new if r['as_of']==cut and r['selected']=='True'),key=lambda r:int(r['rank']))]
        months.append(dict(as_of=cut,old_selected='|'.join(old_selected),new_selected='|'.join(new_selected),changed=old_selected!=new_selected))
    write('monthly_selection_comparison.csv',months,list(months[0]))
    old_metrics={ (r['as_of'],r['company_code'],r['metric_code']):r for r in read(ROOT/'outputs/ttm_measurement_before_materiality_2026-11-04/metric_measurement_checks.csv')}
    metrics=read(ROOT/'outputs/ttm_measurement_review/metric_measurement_checks.csv')
    recovered=[r for r in metrics if old_metrics[r['as_of'],r['company_code'],r['metric_code']]['status']!='OK' and r['status']=='OK']
    if any(WARNING not in r['flags'] for r in recovered):raise ValueError('Tolerance recovery lost warning')
    warning_rows=[r for r in metrics if WARNING in r['flags']]
    write('recovered_ttm_metrics.csv',recovered,list(metrics[0]))
    write('warning_ttm_metrics.csv',warning_rows,list(metrics[0]))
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
    write('accepted_differences.csv',exceptions,list(exceptions[0]) if exceptions else ['company_code','report_id','difference_try'])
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
    (OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()

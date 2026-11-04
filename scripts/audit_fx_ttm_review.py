"""Compare the FX policy review against the preserved pre-review calculation."""
import csv
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'outputs/fx_ttm_review'


def read(path):
    with path.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))


def write(name,rows,fields):
    with (OUTPUT/name).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def main():
    previous=ROOT/'outputs/ttm_measurement_before_fx_review_2026-11-04'
    current=ROOT/'outputs/ttm_measurement_review'
    old=read(previous/'metric_measurement_checks.csv')
    new=read(current/'metric_measurement_checks.csv')
    key=lambda r:(r['as_of'],r['company_code'],r['metric_code'])
    baseline={key(r):r for r in old}
    recovered=[r for r in new if baseline[key(r)]['measurement_status']=='UNVERIFIED' and r['status']=='OK']
    remaining=[r for r in new if r['measurement_status']=='UNVERIFIED']
    for row in recovered:
        if ('FX_TRANSLATED_HISTORICAL_TRY' not in row['flags'] or 'TTM_BASIS_REBASED' in row['flags']
                or datetime.fromisoformat(row['metric_available_at'])>datetime.fromisoformat(row['as_of'])):
            raise ValueError('Recovered FX TTM lost its method or historical availability guard')
    if any(r['value'] for r in remaining):raise ValueError('Unproved FX input retained a value')
    write('recovered_ttm_metrics.csv',recovered,list(new[0]))
    write('remaining_ttm_metrics.csv',remaining,list(new[0]))
    before_ratios={}
    for path in (previous/'ratios').glob('*.csv'):
        for row in read(path):before_ratios[row['as_of'],row['company_code'],row['ratio_code']]=row
    ratio_recovery=[]
    for path in (current/'ratios').glob('*.csv'):
        for row in read(path):
            before=before_ratios[row['as_of'],row['company_code'],row['ratio_code']]
            if before['status']=='UNVERIFIED_INPUT' and row['status']=='OK':ratio_recovery.append(row)
    policies=read(OUTPUT/'source_reviews.csv')
    coverage=json.loads((ROOT/'outputs/ttm_source_completion/summary.json').read_text(encoding='utf-8'))
    summary=dict(reviewed_reports=len(policies),income_policies_verified=sum(r['income_status']=='VERIFIED' for r in policies),
        cash_flow_policies_verified=sum(r['cash_flow_status']=='VERIFIED' for r in policies),
        source_statuses=coverage['required_source_status'],
        recovered_ttm_metric_rows=len(recovered),recovered_metrics_by_company=dict(Counter(r['company_code'] for r in recovered)),
        remaining_ttm_metric_rows=len(remaining),remaining_metrics_by_code=dict(Counter(r['metric_code'] for r in remaining)),
        recovered_ratio_rows=len(ratio_recovery),recovered_ratios_by_code=dict(Counter(r['ratio_code'] for r in ratio_recovery)),
        calculation_audit=coverage['calculation_audit'],ratio_statuses=coverage['active_strategy_ratio_statuses'])
    (OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()

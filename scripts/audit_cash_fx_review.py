"""Cash/D&A phase delta, source status, and surviving strict TTM failures."""
import csv
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'outputs/cash_fx_review'


def read(path):
    with path.open(encoding='utf-8-sig') as stream:return list(csv.DictReader(stream))


def write(path,rows,fields):
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=fields);w.writeheader();w.writerows(rows)


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    before=ROOT/'outputs/ttm_measurement_before_cash_fx_review_2026-11-04'
    after=ROOT/'outputs/ttm_measurement_review'
    new=read(after/'metric_measurement_checks.csv')
    key=lambda r:(r['as_of'],r['company_code'],r['metric_code'])
    old={key(r):r for r in read(before/'metric_measurement_checks.csv')}
    recovered=[r for r in new if old[key(r)]['status']!='OK' and r['status']=='OK']
    for row in recovered:
        if (row['metric_code'] not in {'D_AND_A_TTM','CFO_TTM','EBITDA_TTM'}
                or datetime.fromisoformat(row['metric_available_at'])>datetime.fromisoformat(row['as_of'])
                or not any(f in row['flags'] for f in ('DA_EXPENSE_RECONCILED','DA_CASH_STATEMENT_TRANSLATION_VERIFIED')) and row['metric_code']!='CFO_TTM'):
            raise ValueError('Cash-phase recovery lost expense corroboration/availability')
    remaining=[r for r in new if r['measurement_status']=='UNVERIFIED']
    if any(r['value'] for r in remaining):raise ValueError('Unverified cash result has numeric value')
    write(OUTPUT/'recovered_ttm_metrics.csv',recovered,list(new[0]))
    write(OUTPUT/'remaining_ttm_metrics.csv',remaining,list(new[0]))
    policies=read(ROOT/'outputs/fx_ttm_review/source_reviews.csv')
    write(OUTPUT/'source_reviews.csv',policies,list(policies[0]))
    config=json.loads((ROOT/'config/fx_measurement_reviews.json').read_text(encoding='utf-8'))['reviews']
    bridges=[(r,e) for r in config for e in r['policy_evidence'] if e['kind']=='cash_flow']
    for _,e in bridges:
        for check in e['cash_bridge']:
            if check['residual']!='0':raise ValueError('Nonzero cash reconciliation stored as approval')
    coverage=json.loads((ROOT/'outputs/ttm_source_completion/summary.json').read_text(encoding='utf-8'))
    summary=dict(reviewed_reports=30,initially_open_reports=28,
        cash_flow_reviews=sum(r['cash_flow_status']=='VERIFIED' for r in policies),
        depreciation_reviews=sum(r['depreciation_status']=='VERIFIED' for r in policies),
        expense_note_reconciliations=sum(r['expense_reconciliation_status']=='VERIFIED' for r in policies),
        verified_cash_bridge_columns=sum(len(e['cash_bridge']) for _,e in bridges),
        recovered_ttm_rows=len(recovered),recovered_by_code=dict(Counter(r['metric_code'] for r in recovered)),
        recovered_by_company=dict(Counter(r['company_code'] for r in recovered)),
        remaining_ttm_rows=len(remaining),remaining_by_code=dict(Counter(r['metric_code'] for r in remaining)),
        source_statuses=coverage['required_source_status'],calculation=coverage['calculation_audit'],
        ratio_statuses=coverage['active_strategy_ratio_statuses'])
    (OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':main()

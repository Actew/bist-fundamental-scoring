"""Build a reproducible statement-level FX review from already archived KAP PDFs."""
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path

from src.cli import parse_no_arguments, run_main
from src.providers.fx_measurement import INCOME_METRICS, income_policy, cash_policy, unchanged_policy, policy_continuity
from src.providers.cash_flow_evidence import corroborate_depreciation, cash_bridge

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'outputs/fx_ttm_review'
CURRENCIES={'ENKAI':'USD','EREGL':'USD','PGSUS':'EUR','TAVHL':'EUR','THYAO':'USD'}


def document(row):
    folder=ROOT/'data/financial_notes'/row['company_code']/row['report_id']
    proof=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
    if (proof['company_code']!=row['company_code'] or proof['report_id']!=row['report_id']
            or proof['scope']!=row['scope'] or proof['parent_url']!=row['source_url']):
        raise ValueError('FX archive identity mismatch')
    result={k:row[k] for k in ('company_code','report_id','scope','period_end','published_at')}
    result.update(parent_url=row['source_url'],source_url=proof['source_url'])
    for filename,path,digest in [('financial_report.pdf','pdf_path','sha256'),('notice.html','parent_path','parent_sha256'),('pages.json','pages_path','pages_sha256')]:
        content=(folder/filename).read_bytes()
        result[path]=(folder/filename).relative_to(ROOT).as_posix()
        result[digest]=hashlib.sha256(content).hexdigest()
        if digest in proof and proof[digest]!=result[digest]:raise ValueError('FX archive changed')
    return result,json.loads((folder/'pages.json').read_text(encoding='utf-8'))


def main():
    with (ROOT/'data/ttm_source_collection/required_sources.csv').open(encoding='utf-8-sig') as stream:
        rows=[r for r in csv.DictReader(stream) if r['company_code'] in CURRENCIES]
    material={(r['company_code'],r['period_end']):document(r) for r in rows}
    from src.providers.kap_dataset import load_financial_reports
    reports={r.source_report_id:r for r in load_financial_reports(ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23')}
    reviews=[];audit=[]
    for row in rows:
        own,pages=material[row['company_code'],row['period_end']]
        docs=[own];evidence=[]
        match=next((p for p in pages if income_policy(p['text'])),None)
        if match:
            evidence.append(dict(kind='income',report_id=row['report_id'],page=match['page'],method=income_policy(match['text'])))
        else:
            annual=material.get((row['company_code'],f"{int(row['period_end'][:4])-1}-12-31"))
            if annual and any(unchanged_policy(p['text']) for p in pages):
                anchor,annual_pages=annual
                match=next((p for p in annual_pages if income_policy(p['text'])),None)
                if match and datetime.fromisoformat(anchor['published_at'])<=datetime.fromisoformat(row['published_at']):
                    docs.append(anchor)
                    evidence.append(dict(kind='income',report_id=anchor['report_id'],page=match['page'],method=income_policy(match['text'])))
        if not evidence:raise ValueError(f"Income FX policy not proved: {row['company_code']} {row['report_id']}")
        cash=next((p for p in pages if cash_policy(p['text'])),None)
        allowed=list(INCOME_METRICS)
        cash_error='No explicit whole-group cash-flow translation policy in this filing'
        cash_source=own;continuity=None
        if cash is None and not row['period_end'].endswith('12-31'):
            annual=material.get((row['company_code'],f"{int(row['period_end'][:4])-1}-12-31"))
            if annual:
                anchor,annual_pages=annual
                inherited=next((p for p in annual_pages if cash_policy(p['text'])),None)
                if inherited and datetime.fromisoformat(anchor['published_at'])<=datetime.fromisoformat(row['published_at']):
                    try:
                        continuity=policy_continuity(pages,date(int(row['period_end'][:4])-1,12,31))
                        cash=inherited;cash_source=anchor
                        if all(d['report_id']!=anchor['report_id'] for d in docs):docs.append(anchor)
                    except ValueError as exc:cash_error=str(exc)
        if cash:
            try:
                bridge=cash_bridge(reports[row['report_id']])
                proof=dict(kind='cash_flow',report_id=cash_source['report_id'],page=cash['page'],method=cash_policy(cash['text']),cash_bridge=bridge)
                if continuity:proof['continuity']=continuity
                evidence.append(proof)
                allowed.extend(('CFO_TTM','D_AND_A_TTM'));cash_error=''
            except ValueError as exc:cash_error=str(exc)
        try:
            da=corroborate_depreciation(reports[row['report_id']],pages)
            evidence.append(dict(kind='depreciation_expense',report_id=row['report_id'],reconciliation=da))
            if 'D_AND_A_TTM' not in allowed:allowed.append('D_AND_A_TTM')
            da_error=''
        except ValueError as exc:da_error=str(exc)
        review={k:row[k] for k in ('company_code','report_id','scope','period_end','published_at','currency','source_url')}
        review.update(unit_multiplier=int(row['unit_multiplier']),functional_currency=CURRENCIES[row['company_code']],
            regime='translated_historical',allowed_metrics=allowed,documents=docs,policy_evidence=evidence,
            depreciation_method='same_filing_expense_reconciliation' if not da_error else 'whole_cash_statement_translation' if 'CFO_TTM' in allowed else '')
        reviews.append(review)
        audit.append(dict(company_code=row['company_code'],report_id=row['report_id'],period_end=row['period_end'],
            source_url=row['source_url'],income_status='VERIFIED',income_method=evidence[0]['method'],
            income_policy_report_id=evidence[0]['report_id'],income_policy_page=evidence[0]['page'],
            cash_flow_status='VERIFIED' if 'CFO_TTM' in allowed else 'UNVERIFIED',cash_flow_reason=cash_error,
            depreciation_status='VERIFIED' if 'D_AND_A_TTM' in allowed else 'UNVERIFIED',depreciation_reason=da_error,
            depreciation_method=review['depreciation_method'],expense_reconciliation_status='UNVERIFIED' if da_error else 'VERIFIED',
            warnings='|'.join(f for e in evidence if e['kind']=='depreciation_expense' for f in e['reconciliation']['warnings']),
            allowed_metrics='|'.join(allowed)))
    (ROOT/'config/fx_measurement_reviews.json').write_text(json.dumps(dict(schema_version=1,reviews=reviews),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    OUTPUT.mkdir(parents=True,exist_ok=True)
    with (OUTPUT/'source_reviews.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(audit[0]));writer.writeheader();writer.writerows(audit)
    print(json.dumps(dict(reviewed_reports=len(reviews),income_verified=len(audit),cash_flow_verified=sum(r['cash_flow_status']=='VERIFIED' for r in audit),
                          depreciation_verified=sum(r['depreciation_status']=='VERIFIED' for r in audit))))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

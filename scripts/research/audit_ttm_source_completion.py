"""Required-source coverage and common-basis calculation evidence for this phase."""
import csv
import hashlib
import json
from pathlib import Path
import tomllib
from collections import Counter
from src.cli import parse_no_arguments, run_main

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'outputs/ttm_source_completion'


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    with (ROOT/'data/ttm_source_collection/required_sources.csv').open(encoding='utf-8-sig') as stream:
        required=list(csv.DictReader(stream))
    config=tomllib.loads((ROOT/'config/report_measurement_reviews.toml').read_text(encoding='utf-8'))
    approved={(r['company_code'],r['report_id'],r['scope']):r for r in config['reviews']}
    from src.providers.fx_measurement import load_verified_review, REVIEWS as FX_REVIEWS
    from src.providers.kap_dataset import load_financial_reports
    fx=json.loads(FX_REVIEWS.read_text(encoding='utf-8'))['reviews']
    fx_approved={(r['company_code'],r['report_id'],r['scope']):r for r in fx}
    reports={(r.company_ticker,r.source_report_id,'consolidated' if r.is_consolidated else 'solo'):r
             for r in load_financial_reports(ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23')}
    rows=[]
    for row in required:
        key=row['company_code'],row['report_id'],row['scope']
        proof=approved.get(key)
        fx_proof=fx_approved.get(key)
        folder=ROOT/'data/financial_notes'/key[0]/key[1]
        pdf=folder/'financial_report.pdf'
        if proof:
            status='BASIS_REVIEWED'
            if hashlib.sha256((ROOT/proof['pdf_path']).read_bytes()).hexdigest()!=proof['sha256']:
                raise ValueError('Reviewed source changed during collection')
        elif fx_proof:
            load_verified_review(reports[key])
            complete={'CFO_TTM','D_AND_A_TTM'}<=set(fx_proof['allowed_metrics'])
            status='BASIS_REVIEWED' if complete else 'PARTIALLY_REVIEWED'
        elif pdf.exists() and (folder/'evidence.json').exists():
            evidence=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
            if (evidence['report_id']!=key[1] or evidence['company_code']!=key[0]
                    or evidence['scope']!=key[2] or evidence['parent_url']!=row['source_url']
                    or hashlib.sha256(pdf.read_bytes()).hexdigest()!=evidence['sha256']
                    or hashlib.sha256((folder/'notice.html').read_bytes()).hexdigest()!=evidence['parent_sha256']):
                raise ValueError('Unreviewed archive identity/hash changed')
            status='ARCHIVED_NEEDS_BASIS_REVIEW'
        else:
            status='PDF_PENDING'
        rows.append(dict(**row,review_status=status,regime=proof['regime'] if proof else fx_proof['regime'] if fx_proof else '',
            reviewed_metrics='ALL' if proof else '|'.join(fx_proof['allowed_metrics']) if fx_proof else '',
            basis_page=proof['basis_page'] if proof else fx_proof['policy_evidence'][0]['page'] if fx_proof else '',
            pdf_path=proof['pdf_path'] if proof else str(pdf.relative_to(ROOT))))
    with (OUTPUT/'required_source_coverage.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    with (OUTPUT/'open_source_reviews.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
        writer.writerows(r for r in rows if r['review_status']!='BASIS_REVIEWED')
    status=dict(Counter(r['review_status'] for r in rows))
    indices=tomllib.loads((ROOT/'config/price_index_reviews.toml').read_text(encoding='utf-8'))['reviews']
    with (ROOT/'outputs/ttm_price_index_review/table_checks.csv').open(encoding='utf-8-sig') as stream:
        index_audit=list(csv.DictReader(stream))
    audit=json.loads((ROOT/'outputs/ttm_measurement_review/summary.json').read_text(encoding='utf-8'))
    with (ROOT/'outputs/ttm_measurement_review/metric_measurement_checks.csv').open(encoding='utf-8-sig') as stream:
        metrics=list(csv.DictReader(stream))
    if any(r['value'] for r in metrics if r['measurement_status'] in {'MISMATCH','UNVERIFIED'}):
        raise ValueError('Unverified measurement basis produced a value')
    strategy=tomllib.loads((ROOT/'config/scoring_strategy.toml').read_text(encoding='utf-8'))
    selected_codes=set(strategy['weights'])
    counts=Counter()
    for path in (ROOT/'outputs/ttm_measurement_review/ratios').glob('*.csv'):
        with path.open(encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                if row['status']!='OK' and row['value']:
                    raise ValueError('A failed ratio retained a numeric value')
                if row['ratio_code'] in selected_codes:
                    counts[row['status']]+=1
    registry_sha=hashlib.sha256((ROOT/'config/report_measurement_reviews.toml').read_bytes()).hexdigest()
    index_sha=hashlib.sha256((ROOT/'config/price_index_reviews.toml').read_bytes()).hexdigest()
    fx_sha=hashlib.sha256(FX_REVIEWS.read_bytes()).hexdigest()
    materiality_sha=hashlib.sha256((ROOT/'config/materiality_policy.toml').read_bytes()).hexdigest()
    scores=json.loads((ROOT/'outputs/financial_scores_with_peers/summary.json').read_text(encoding='utf-8'))
    if (audit['review_config_sha256']!=registry_sha or audit['price_index_review_sha256']!=index_sha
            or scores['measurement_review_sha256']!=registry_sha or scores['price_index_review_sha256']!=index_sha
            or scores['decision_counts']!=audit['decision_statuses']):
        raise ValueError('Audit and primary scoring output use different source registries/results')
    if scores['fx_measurement_review_sha256']!=fx_sha or audit['fx_measurement_review_sha256']!=fx_sha:
        raise ValueError('FX source registries differ between audit and scores')
    if scores['materiality_policy_sha256']!=materiality_sha or audit['materiality_policy_sha256']!=materiality_sha:
        raise ValueError('Materiality policies differ between audit and scores')
    summary=dict(required_report_scopes=len(required),required_source_status=status,
        open_reviews_by_company=dict(Counter(r['company_code'] for r in rows if r['review_status']!='BASIS_REVIEWED')),
        all_review_records=len(config['reviews'])+len(fx),reviewed_company_count=len({r['company_code'] for r in config['reviews']+fx}),
        verified_index_tables=len(indices),rejected_index_tables=sum(r['status']=='REJECTED' for r in index_audit),
        calculation_audit=audit,
        active_strategy_ratio_statuses=dict(counts),
        registry_sha256=registry_sha,index_registry_sha256=index_sha,fx_registry_sha256=fx_sha,materiality_policy_sha256=materiality_sha)
    (OUTPUT/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

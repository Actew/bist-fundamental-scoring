"""Audit the separate seven-candidate archive and comparison-only score output."""
import csv
import json
import hashlib
from collections import Counter
from pathlib import Path
from src.cli import parse_no_arguments, run_main
from src.providers.peer_universe import load_peer_data
from src.sectors import load_sector_catalog


def main():
    base=load_sector_catalog()
    catalog,approved,reports=load_peer_data(base)
    root=Path('data/peer_financials')
    with (root/'manifest.csv').open(encoding='utf-8-sig') as f:manifest=list(csv.DictReader(f))
    observed=set()
    for row in manifest:
        if row['raw_file'] in observed:continue
        observed.add(row['raw_file'])
        assert hashlib.sha256((root/row['raw_file']).read_bytes()).hexdigest()==row['raw_sha256']
    inventory=[dict(company_code=r.company_ticker,source_id=r.source_report_id,
                    period_end=r.period_end,published_at=r.published_at,scope='consolidated' if r.is_consolidated else 'solo',
                    version=r.version,source_url=r.source_url,item_count=len(r.items)) for r in reports]
    with (root/'report_inventory.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(inventory[0]));writer.writeheader();writer.writerows(inventory)
    folder=Path('outputs/financial_scores_with_peers')
    with (folder/'company_scores.csv').open(encoding='utf-8-sig') as f:decisions=list(csv.DictReader(f))
    with (folder/'selected_candidates.csv').open(encoding='utf-8-sig') as f:selected=list(csv.DictReader(f))
    assert len(decisions)==390
    assert set(r['company_code'] for r in decisions)==set(base.company_codes)
    assert not (set(r['company_code'] for r in selected)&set(approved))
    assert all(r['score']=='' for r in decisions if r['status']=='EXCLUDED')
    coverage=[]
    coverage_fields=None
    for path in (folder/'peer_ratios').glob('*.csv'):
        with path.open(encoding='utf-8-sig') as f:
            reader=csv.DictReader(f)
            coverage_fields=reader.fieldnames
            for r in reader:
                if r['status']=='MISSING_INPUT' and r['ratio_code'] not in {'PRICE_TO_EARNINGS','PRICE_TO_BOOK','EV_TO_EBITDA'}:
                    coverage.append(r)
    if coverage_fields:
        with (root/'missing_financial_ratio_inputs.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=coverage_fields);writer.writeheader();writer.writerows(coverage)
    summary=dict(candidates=7,approved_comparison_only=list(approved),pending=['GARFA','LIDFA'],
                 financial_reports=len(reports),statement_rows=len(manifest),financial_items=sum(len(r.items) for r in reports),
                 reports_by_company=dict(Counter(r.company_ticker for r in reports)),
                 distinct_periods_by_company={t:len({r.period_end for r in reports if r.company_ticker==t}) for t in sorted({r.company_ticker for r in reports})},
                 raw_source_hashes_verified=len(observed),selection_company_count=len(base.company_codes),
                 scoring_statuses=dict(Counter(r['status'] for r in decisions)),
                 comparison_only_issuers_selected=0,missing_financial_peer_results=len(coverage))
    (root/'audit_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

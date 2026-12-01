"""Consolidated offline borrowing audits; historical rules preserved."""
from scripts.research import write_csv, run_tool
import argparse
import csv
from pathlib import Path
import tomllib
from src.cli import run_main
from src.providers.borrowing_notes import DEFAULT_REVIEWS, resolve_reviewed_borrowings
from src.providers.kap_dataset import load_financial_reports
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
EXPECTED_DEBT_TRY = {'1482170': Decimal('92498000'), '1573686': Decimal('847267000'), '1610800': Decimal('896387000'), '1685525': Decimal('1381602000')}
CUTS = ('2025-10-23', '2026-03-23', '2026-04-23', '2026-05-23', '2026-06-23', '2026-07-23', '2026-10-23')

def audit_all(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, default=Path('data/BIST30_KAP_2025-10-23_asof_2026-10-23'))
    parser.add_argument('--output', type=Path, default=Path('data/financial_notes/borrowing_reconciliation.csv'))
    args = parser.parse_args(argv)
    reports = {(r.company_ticker, r.source_report_id): r for r in load_financial_reports(args.dataset)}
    reviews = tomllib.loads(DEFAULT_REVIEWS.read_text(encoding='utf-8'))['reviews']
    rows = []
    for review in reviews:
        report = reports.get((review['company_code'], review['report_id']))
        result = resolve_reviewed_borrowings(report) if report is not None else None
        rows.append(dict(company_code=review['company_code'], report_id=review['report_id'], period_end=review['period_end'], published_at=review['published_at'], scope=review['scope'], currency=review['currency'], unit_multiplier=review['unit_multiplier'], short_total_reported=review['short_total'], long_total_reported=review['long_total'], gross_borrowings_base_currency=result.value if result else '', status='VERIFIED' if result and result.value is not None else 'REVIEW_REQUIRED', error=result.error if result else 'Financial filing not found', flags='|'.join(result.flags) if result else '', source_url=review['source_url'], pdf_sha256=review['sha256'], physical_pdf_pages='|'.join(map(str, review['pdf_pages'])), notes=review['notes']))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_csv(args.output, rows, list(rows[0]))
    passed = sum((row['status'] == 'VERIFIED' for row in rows))
    print(f'{passed}/{len(rows)} borrowing reviews verified: {args.output}')
    if passed != len(rows):
        raise SystemExit(1)

def audit_klgyo():
    root = Path('data/peer_financials')
    reports = {r.source_report_id: r for r in load_financial_reports(root, supplemental_reviews_path=None) if r.company_ticker == 'KLGYO'}
    for report_id, expected in EXPECTED_DEBT_TRY.items():
        review = resolve_reviewed_borrowings(reports[report_id])
        if review is None or review.error or review.value != expected:
            raise ValueError(f'KLGYO source reconciliation failed: {report_id}')
    rows = []
    for cut in CUTS:
        path = Path('outputs/financial_scores_with_peers/peer_ratios') / f'{cut}.csv'
        with path.open(encoding='utf-8-sig', newline='') as stream:
            matches = [r for r in csv.DictReader(stream) if r['company_code'] == 'KLGYO' and r['ratio_code'] in {'DEBT_TO_EQUITY', 'NET_DEBT_TO_EBITDA'}]
        if len(matches) != 2 or len({r['ratio_code'] for r in matches}) != 2:
            raise ValueError('Missing or duplicate KLGYO ratio')
        for row in matches:
            ids = json.loads(row['source_ids_json'])
            flags = json.loads(row['flags_json'])
            inputs = json.loads(row['inputs_json'])
            if 'BORROWINGS_NOTE_RECONCILED' not in flags or not any(('#sha256=' in source for source in ids)) or (not set(ids).intersection(EXPECTED_DEBT_TRY)):
                raise ValueError('Reviewed debt provenance lost in ratio')
            if datetime.fromisoformat(row['report_available_at']) > datetime.fromisoformat(row['as_of']):
                raise ValueError('Future financial report entered historical ratio')
            if row['status'] == 'OK':
                if not Decimal(row['value']).is_finite():
                    raise ValueError('Nonfinite ratio')
            elif row['status'] == 'INVALID_DENOMINATOR':
                if row['ratio_code'] != 'NET_DEBT_TO_EBITDA' or row['value'] or Decimal(inputs['EBITDA_TTM']) > 0:
                    raise ValueError('Invalid denominator must retain empty ratio')
            elif row['status'] == 'UNVERIFIED_INPUT':
                if row['ratio_code'] != 'NET_DEBT_TO_EBITDA' or row['value'] or (not {'UNVERIFIED_MEASUREMENT_BASIS', 'MEASUREMENT_BASIS_MISMATCH'} & set(flags)) or ('NET_DEBT' not in inputs):
                    raise ValueError('Unverified ratio must identify measurement basis, not missing debt')
            else:
                raise ValueError('Unresolved KLGYO debt input')
            rows.append(row)
    counts = dict(Counter((r['status'] for r in rows)))
    if len(rows) != 14 or any((r['status'] != 'OK' for r in rows if r['ratio_code'] == 'DEBT_TO_EQUITY')):
        raise ValueError('Reviewed debt/equity result no longer reconciles')
    write_csv(root / 'klgyo_borrowing_resolution.csv', rows, list(rows[0]))
    summary = dict(reviewed_filings=4, affected_results=len(rows), statuses=counts, missing_debt_inputs_remaining=0, gross_debt_try={rid: str(value) for rid, value in EXPECTED_DEBT_TRY.items()})
    (root / 'klgyo_borrowing_audit.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary))

def main(argv=None):
    run_tool({'audit-all': audit_all, 'audit-klgyo': audit_klgyo}, argv=argv, passthrough={'audit-all'})
if __name__ == '__main__':
    run_main(main)

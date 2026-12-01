"""Inventory available historical candidates without approving scope bridges.

This is research output, never an input loader or an automatic scope override.
"""
import csv
import hashlib
import json
from pathlib import Path

from src.cli import parse_no_arguments, run_main
from src.providers.kap_dataset import load_financial_reports

TARGETS = (
    ('1327939', 'TOTAL_ASSETS', 'ROA', '2025-10-23'),
    ('1351854', 'TOTAL_ASSETS', 'ROA', '2025-11-23|2025-12-23|2026-01-23'),
    ('1432433', 'TOTAL_ASSETS', 'ROA', '2026-05-23|2026-06-23|2026-07-23'),
    ('1398789', 'REVENUE', 'NET_PROFIT_MARGIN', '2025-10-23|2025-11-23|2025-12-23|2026-01-23'),
    ('1398789', 'OPERATING_PROFIT', 'NET_DEBT_TO_EBITDA', '2025-10-23|2025-11-23|2025-12-23|2026-01-23'),
    ('1398789', 'DEPRECIATION_AND_AMORTIZATION', 'NET_DEBT_TO_EBITDA', '2025-10-23|2025-11-23|2025-12-23|2026-01-23'),
    ('1398789', 'CASH_FLOW_FROM_OPERATING_ACTIVITIES', 'CFO_TO_NET_INCOME', '2025-10-23|2025-11-23|2025-12-23|2026-01-23'),
)


def main():
    reports = {r.source_report_id: r for r in load_financial_reports(
        'data/BIST30_KAP_2025-10-23_asof_2026-10-23', supplemental_reviews_path=None)
        if r.company_ticker == 'ASTOR'}
    rows = []
    for report_id, item_code, ratio, cuts in TARGETS:
        report = reports[report_id]
        values = [i.value for i in report.items if i.item_code == item_code]
        folder = Path('data/financial_notes/ASTOR') / report_id
        pdf, evidence_path = folder/'financial_report.pdf', folder/'evidence.json'
        evidence = json.loads(evidence_path.read_text(encoding='utf-8')) if evidence_path.exists() else {}
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest() if pdf.exists() else ''
        parent = folder/'notice.html'
        parent_digest = hashlib.sha256(parent.read_bytes()).hexdigest() if parent.exists() else ''
        archive_verified = bool(digest and digest == evidence.get('sha256')
                                and parent_digest and parent_digest == evidence.get('parent_sha256')
                                and evidence.get('company_code') == 'ASTOR'
                                and evidence.get('report_id') == report_id
                                and evidence.get('period_end') == report.period_end.isoformat()
                                and evidence.get('parent_url') == report.source_url
                                and evidence.get('published_at') == report.published_at.isoformat()
                                and evidence.get('scope') == ('consolidated' if report.is_consolidated else 'solo'))
        value = values[0] if len(values) == 1 else None
        # Availability alone never certifies a different financial perimeter.
        reason = ('SOLO_SCOPE_NOT_ACCEPTED' if not report.is_consolidated
                  else 'CONSOLIDATED_CANDIDATE_REQUIRES_SEPARATE_REVIEW')
        rows.append(dict(company_code='ASTOR', report_id=report_id,
                         period_end=report.period_end, item_code=item_code,
                         value_reported=value, unit_multiplier=report.unit_multiplier,
                         value_base_currency=value * report.unit_multiplier if value is not None else '',
                         currency=report.currency, scope='consolidated' if report.is_consolidated else 'solo',
                         published_at=report.published_at.isoformat(), affected_ratio=ratio,
                         affected_cutoffs=cuts, parent_source_url=report.source_url,
                         attachment_source_url=evidence.get('source_url', ''), pdf_sha256=digest,
                         archive_verified=archive_verified, calculation_approved=False,
                         research_status=reason if value is not None else 'ITEM_NOT_FOUND'))
    out = Path('data/astor_scope_research/historical_candidates.csv')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = dict(required_distinct_inputs=len(rows), numeric_candidates_found=sum(r['value_reported'] is not None for r in rows),
                   source_pdfs_verified=sum(r['archive_verified'] for r in rows),
                   approved_calculation_inputs=0,
                   scope_conflicts=sum(r['research_status'] == 'SOLO_SCOPE_NOT_ACCEPTED' for r in rows))
    (out.parent/'research_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    parse_no_arguments(__doc__)
    run_main(main)

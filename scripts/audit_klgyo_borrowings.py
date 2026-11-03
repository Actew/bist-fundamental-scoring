"""Offline reconciliation of the four reviewed KLGYO notes and 14 prior gaps."""
import csv
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from src.providers.borrowing_notes import resolve_reviewed_borrowings
from src.providers.kap_dataset import load_financial_reports


EXPECTED_DEBT_TRY = {
    '1482170': Decimal('92498000'),
    '1573686': Decimal('847267000'),
    '1610800': Decimal('896387000'),
    '1685525': Decimal('1381602000'),
}
CUTS = ('2025-10-23', '2026-03-23', '2026-04-23', '2026-05-23',
        '2026-06-23', '2026-07-23', '2026-10-23')


def main():
    root = Path('outputs/peer_financials')
    reports = {r.source_report_id: r for r in load_financial_reports(
        root, supplemental_reviews_path=None) if r.company_ticker == 'KLGYO'}
    for report_id, expected in EXPECTED_DEBT_TRY.items():
        review = resolve_reviewed_borrowings(reports[report_id])
        if review is None or review.error or review.value != expected:
            raise ValueError(f'KLGYO source reconciliation failed: {report_id}')
    rows = []
    for cut in CUTS:
        path = Path('outputs/financial_scores_with_peers/peer_ratios') / f'{cut}.csv'
        with path.open(encoding='utf-8-sig', newline='') as stream:
            matches = [r for r in csv.DictReader(stream) if r['company_code'] == 'KLGYO'
                       and r['ratio_code'] in {'DEBT_TO_EQUITY', 'NET_DEBT_TO_EBITDA'}]
        if len(matches) != 2 or len({r['ratio_code'] for r in matches}) != 2:
            raise ValueError('Missing or duplicate KLGYO ratio')
        for row in matches:
            ids = json.loads(row['source_ids_json'])
            flags = json.loads(row['flags_json'])
            inputs = json.loads(row['inputs_json'])
            if ('BORROWINGS_NOTE_RECONCILED' not in flags
                    or not any('#sha256=' in source for source in ids)
                    or not set(ids).intersection(EXPECTED_DEBT_TRY)):
                raise ValueError('Reviewed debt provenance lost in ratio')
            if datetime.fromisoformat(row['report_available_at']) > datetime.fromisoformat(row['as_of']):
                raise ValueError('Future financial report entered historical ratio')
            if row['status'] == 'OK':
                if not Decimal(row['value']).is_finite():
                    raise ValueError('Nonfinite ratio')
            elif row['status'] == 'INVALID_DENOMINATOR':
                if (row['ratio_code'] != 'NET_DEBT_TO_EBITDA' or row['value']
                        or Decimal(inputs['EBITDA_TTM']) > 0):
                    raise ValueError('Invalid denominator must retain empty ratio')
            elif row['status'] == 'UNVERIFIED_INPUT':
                if (row['ratio_code'] != 'NET_DEBT_TO_EBITDA' or row['value']
                        or not {'UNVERIFIED_MEASUREMENT_BASIS', 'MEASUREMENT_BASIS_MISMATCH'} & set(flags)
                        or 'NET_DEBT' not in inputs):
                    raise ValueError('Unverified ratio must identify measurement basis, not missing debt')
            else:
                raise ValueError('Unresolved KLGYO debt input')
            rows.append(row)
    counts = dict(Counter(r['status'] for r in rows))
    if len(rows) != 14 or any(r['status'] != 'OK' for r in rows if r['ratio_code'] == 'DEBT_TO_EQUITY'):
        raise ValueError('Reviewed debt/equity result no longer reconciles')
    with (root / 'klgyo_borrowing_resolution.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = dict(reviewed_filings=4, affected_results=len(rows), statuses=counts,
                   missing_debt_inputs_remaining=0,
                   gross_debt_try={rid: str(value) for rid, value in EXPECTED_DEBT_TRY.items()})
    (root / 'klgyo_borrowing_audit.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()

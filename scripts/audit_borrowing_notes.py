"""Reproduce all source-locked borrowing reviews without downloading anything."""
import argparse
import csv
from pathlib import Path
import tomllib

from src.providers.borrowing_notes import DEFAULT_REVIEWS, resolve_reviewed_borrowings
from src.providers.kap_dataset import load_financial_reports


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path,
                        default=Path('outputs/BIST30_KAP_2025-10-23_asof_2026-10-23'))
    parser.add_argument('--output', type=Path, default=Path('outputs/financial_notes/borrowing_reconciliation.csv'))
    args = parser.parse_args()
    reports = {(r.company_ticker, r.source_report_id): r for r in load_financial_reports(args.dataset)}
    reviews = tomllib.loads(DEFAULT_REVIEWS.read_text(encoding='utf-8'))['reviews']
    rows = []
    for review in reviews:
        report = reports.get((review['company_code'], review['report_id']))
        result = resolve_reviewed_borrowings(report) if report is not None else None
        rows.append(dict(company_code=review['company_code'], report_id=review['report_id'],
                         period_end=review['period_end'], published_at=review['published_at'], scope=review['scope'],
                         currency=review['currency'], unit_multiplier=review['unit_multiplier'],
                         short_total_reported=review['short_total'], long_total_reported=review['long_total'],
                         gross_borrowings_base_currency=result.value if result else '',
                         status='VERIFIED' if result and result.value is not None else 'REVIEW_REQUIRED',
                         error=result.error if result else 'Financial filing not found',
                         flags='|'.join(result.flags) if result else '',
                         source_url=review['source_url'], pdf_sha256=review['sha256'],
                         physical_pdf_pages='|'.join(map(str, review['pdf_pages'])), notes=review['notes']))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    passed = sum(row['status'] == 'VERIFIED' for row in rows)
    print(f'{passed}/{len(rows)} borrowing reviews verified: {args.output}')
    if passed != len(rows):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

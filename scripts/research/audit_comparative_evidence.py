"""Export reviewed PDF observations and their source/availability trail."""
import csv
from datetime import date
from pathlib import Path
import tomllib

from src.cli import parse_no_arguments, run_main
from src.providers.equity_comparatives import DEFAULT_REVIEWS, resolve_equity_comparative, resolve_prior_fy_profit
from src.providers.kap_dataset import load_financial_reports
from src.providers.supplemental_financials import DEFAULT_REVIEWS as SUPPLEMENTAL_REVIEWS


def main():
    reports = load_financial_reports('data/BIST30_KAP_2025-10-23_asof_2026-10-23')
    by_id = {r.source_report_id: r for r in reports}
    rows = []
    for review in tomllib.loads(DEFAULT_REVIEWS.read_text(encoding='utf-8'))['reviews']:
        report = by_id[review['report_id']]
        lag_end = date.fromisoformat(review['lag_period_end'])
        values = [('OWNER_EQUITY', lag_end,
                   resolve_equity_comparative(report, period_end=lag_end))]
        if 'prior_fy_profit' in review:
            values.append(('NET_INCOME_FY', date.fromisoformat(review['prior_fy_profit_period_end']),
                           resolve_prior_fy_profit(report)))
        for metric, period_end, result in values:
            rows.append(dict(company_code=report.company_ticker, source_id=report.source_report_id,
                             metric_code=metric, period_end=period_end, scope=review['scope'],
                             published_at=report.published_at, available_at=report.available_at,
                             publication_precision='second', currency=report.currency,
                             value_base_currency=result.value if result else '',
                             status='VERIFIED' if result and result.value is not None else 'REVIEW_REQUIRED',
                             source_url=review['source_url'], sha256=review['sha256'],
                             physical_pdf_page=review['physical_pdf_page']))
    supplements = {r['source_id']: r for r in tomllib.loads(SUPPLEMENTAL_REVIEWS.read_text(encoding='utf-8'))['reports']}
    for report in reports:
        if report.source_name != 'ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY':
            continue
        spec = supplements[report.source_report_id]
        sources = {s['file']: s['sha256'] for s in spec['sources']}
        item_specs = {i['code']: i for i in spec['items']}
        for item in report.items:
            rows.append(dict(company_code=report.company_ticker, source_id=report.source_report_id,
                             metric_code=item.item_code, period_end=report.period_end, scope='consolidated',
                             published_at=report.published_at, available_at=report.available_at,
                             publication_precision='date', currency=report.currency,
                             value_base_currency=item.value * report.unit_multiplier, status='VERIFIED',
                             source_url=report.source_url,
                             sha256=sources['financial_report.pdf'],
                             physical_pdf_page=item_specs[item.item_code]['physical_pdf_page']))
    path = Path('data/financial_notes/comparative_reconciliation.csv')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    passed = sum(r['status'] == 'VERIFIED' for r in rows)
    print(f'{passed}/{len(rows)} reviewed comparative observations verified: {path}')
    if passed != len(rows):
        raise SystemExit(1)


if __name__ == '__main__':
    parse_no_arguments(__doc__)
    run_main(main)

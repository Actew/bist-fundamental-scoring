"""Reconcile explicit same-filing equity closing rows; ambiguous tables stay closed."""
import hashlib
import json
from pathlib import Path

from src.cli import parse_no_arguments, run_main
from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.providers.equity_table_reviews import closing_rows, reconcile_rows, REVIEWS, resolve_equity_table_comparative
from src.providers.measurement_basis import header_proves_restated_date, resolve_measurement_basis
from src.providers.price_index import normalized
from src.sectors import load_sector_catalog

ROOT = Path(__file__).resolve().parents[2]


def main():
    sectors = load_sector_catalog()
    _, approved, peers = load_peer_data(sectors)
    reports = load_financial_reports(ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23') + peers
    accepted, audit = [], []
    for report in reports:
        if (report.company_ticker not in set(sectors.company_codes)|set(approved)
                or report.company_ticker == 'ASTOR' or report.year < 2025
                or report.period == 'FY' or not report.is_consolidated
                or report.available_at.date().isoformat() > '2026-10-23'):
            continue
        folder = ROOT/'data/financial_notes'/report.company_ticker/report.source_report_id
        pages = folder/'pages.json'
        if not pages.exists() or not (folder/'evidence.json').exists():
            continue
        owners = [i.value for i in report.items if i.item_code.split('__')[0]=='EQUITY_ATTRIBUTABLE_TO_OWNERS']
        totals = [i.value for i in report.items if i.item_code.split('__')[0]=='TOTAL_EQUITY']
        if len(owners) != 1 or len(totals) != 1 or resolve_measurement_basis(report).regime != 'restated':
            continue
        lag_date = report.period_end.replace(year=report.year-1)
        matches = []
        for page in json.loads(pages.read_text(encoding='utf-8')):
            text = page['text']; heading = normalized(text[:900])
            if 'ozkaynak' not in heading or 'degisim' not in heading \
                    or not header_proves_restated_date(text, report.period_end):
                continue
            current = closing_rows(text, report.period_end)
            prior = closing_rows(text, lag_date)
            if len(current) != 1 or len(prior) != 1:
                continue
            try:
                col = reconcile_rows(current[0][1],prior[0][1],owners[0],totals[0])
            except (ValueError, ArithmeticError):
                continue
            matches.append(dict(page=page['page'],current_line=current[0][0],lag_line=prior[0][0],
                owner_column=col,lag_equity=str(prior[0][1][col])))
        if len(matches) != 1:
            audit.append(dict(company=report.company_ticker, report_id=report.source_report_id,
                              status='OPEN', reason='No unique reconciled dated closing rows'))
            continue
        evidence=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
        accepted.append(dict(**{k:evidence[k] for k in ('company_code','report_id','period_end','scope',
            'published_at','source_url','sha256','parent_sha256')},currency=report.currency,
            unit_multiplier=report.unit_multiplier,lag_period_end=lag_date.isoformat(),
            pages_sha256=hashlib.sha256(pages.read_bytes()).hexdigest(),**matches[0]))
    REVIEWS.write_text(json.dumps(dict(schema_version=1,reviews=accepted),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    by_id={(r.company_ticker,r.source_report_id):r for r in reports}
    for row in accepted:
        from datetime import date
        result=resolve_equity_table_comparative(by_id[row['company_code'],row['report_id']],
            period_end=date.fromisoformat(row['lag_period_end']))
        if result is None or result.value is None:
            raise ValueError(f'Review failed revalidation: {row["report_id"]}: {result}')
    output=ROOT/'outputs/balance_source_recovery_2026-11-05'
    output.mkdir(exist_ok=True)
    (output/'equity_table_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(verified=len(accepted), open_tables=len(audit),
        companies=sorted({r['company_code'] for r in accepted}))))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

"""Check every requested October source against its archived bytes and manifest identity."""
import csv
import json
from datetime import datetime
from pathlib import Path

from src.cli import parse_no_arguments, run_main
from src.providers.balance_measurement import balance_basis
from src.providers.borrowing_notes import validate_note_source
from src.providers.kap_dataset import load_financial_reports
from src.providers.kap_capital import ISTANBUL
from src.providers.peer_universe import load_peer_data
from src.providers.price_index import normalized
from src.sectors import load_sector_catalog

FOLDER=Path('outputs/october_2025_source_review')


def main():
    sectors=load_sector_catalog()
    _,_,peers=load_peer_data(sectors)
    reports=load_financial_reports('data/BIST30_KAP_2025-10-23_asof_2026-10-23')+peers
    indexed={(r.company_ticker,r.source_report_id,'consolidated' if r.is_consolidated else 'solo'):r for r in reports}
    with (FOLDER/'requested_sources.csv').open(encoding='utf-8-sig',newline='') as stream:
        requested=list(csv.DictReader(stream))
    cutoff=datetime(2025,10,23,23,59,59,tzinfo=ISTANBUL)
    rows=[]
    for request in requested:
        report=indexed[request['company_code'],request['report_id'],request['scope']]
        if report.available_at>cutoff or report.period_end.isoformat()!=request['period_end']:
            raise ValueError('Requested historical report/date mismatch')
        archive=Path('data/financial_notes')/report.company_ticker/report.source_report_id
        complete=all((archive/name).exists() for name in ('financial_report.pdf','notice.html','pages.json','evidence.json'))
        evidence={}
        if complete:
            evidence=json.loads((archive/'evidence.json').read_text(encoding='utf-8'))
            validate_note_source(report,dict(evidence,currency=report.currency,unit_multiplier=report.unit_multiplier))
            pages=json.loads((archive/'pages.json').read_text(encoding='utf-8'))
            headers=' '.join(normalized(p['text'][:1100]) for p in pages[:12])
            if report.is_consolidated and ('konsolide' not in headers or 'konsolide olmayan' in headers):
                raise ValueError(f'Consolidation caption needs manual review: {report.source_report_id}')
        basis=balance_basis(report)
        rows.append(dict(company_code=report.company_ticker,report_id=report.source_report_id,
            period_end=report.period_end.isoformat(),scope=request['scope'],
            published_at=report.published_at.isoformat(),archive_complete=complete,
            measurement_regime=basis.regime,
            measurement_verified=complete and basis.regime in {'nominal','restated'} and not basis.error,
            reason=basis.error,source_url=evidence.get('source_url',''),sha256=evidence.get('sha256','')))
    with (FOLDER/'source_audit.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        fields=list(rows[0]) if rows else ['company_code','report_id']
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    summary=dict(requested=len(rows),archived=sum(r['archive_complete'] for r in rows),
        measurement_verified=sum(r['measurement_verified'] for r in rows),
        measurement_open=[r['company_code'] for r in rows if not r['measurement_verified']])
    (FOLDER/'source_audit_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

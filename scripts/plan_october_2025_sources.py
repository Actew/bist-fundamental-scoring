"""Only historical same-quarter balance sources used on 23 October 2025."""
import csv
from datetime import datetime
from pathlib import Path

from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.providers.kap_capital import ISTANBUL
from src.ratios.metrics import _select_current_report, _latest_reports_by_period
from src.sectors import load_sector_catalog


def main():
    sectors = load_sector_catalog()
    peers_catalog, approved, peers = load_peer_data(sectors)
    reports = load_financial_reports('outputs/BIST30_KAP_2025-10-23_asof_2026-10-23') + peers
    cutoff = datetime(2025,10,23,23,59,59,tzinfo=ISTANBUL)
    folder = Path('outputs/october_2025_source_review')
    folder.mkdir(exist_ok=True)
    needed = []
    for company in tuple(sectors.company_codes)+tuple(approved):
        catalog = peers_catalog if company in approved else sectors
        profile = catalog.profile_for_sector(catalog.classification_for(company,cutoff).sector_group)
        eligible = tuple(r for r in reports if r.company_ticker==company and r.available_at<=cutoff
                         and r.period_end<=cutoff.date())
        current = _select_current_report(eligible,profile.statement_scope_policy)
        if current is None:
            continue
        lag = _latest_reports_by_period(eligible,is_consolidated=current.is_consolidated).get(
            current.period_end.replace(year=current.year-1))
        if lag is None or company=='ASTOR' or lag.source_name!='KAP':
            continue
        archive = Path('outputs/financial_notes')/company/lag.source_report_id
        if all((archive/name).exists() for name in ('financial_report.pdf','pages.json','notice.html','evidence.json')):
            continue
        needed.append(dict(company_code=company,report_id=lag.source_report_id,period_end=lag.period_end.isoformat(),
            scope='consolidated' if lag.is_consolidated else 'solo',currency=lag.currency,
            published_at=lag.published_at.isoformat(),source_url=lag.source_url,affected_cut_count=1))
    fields=['company_code','report_id','period_end','scope','currency','published_at','source_url','affected_cut_count']
    with (folder/'missing_sources.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(needed)
    print('October 2025 missing historical sources:',len(needed),flush=True)
    print([(r['company_code'],r['period_end']) for r in needed],flush=True)


if __name__=='__main__':
    main()

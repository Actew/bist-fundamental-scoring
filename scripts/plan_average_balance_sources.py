"""Inventory current/lag balance sources without fetching data or reopening ASTOR research."""
import csv
import json
from datetime import datetime
from pathlib import Path

from src.providers.balance_measurement import balance_basis
from src.providers.kap_capital import ISTANBUL
from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.ratios.metrics import _select_current_report, _latest_reports_by_period, _comparative_item_value
from src.sectors import load_sector_catalog

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'outputs/balance_source_recovery_2026-11-05'


def main():
    sectors=load_sector_catalog()
    peer_catalog,approved,peers=load_peer_data(sectors)
    reports=load_financial_reports(ROOT/'outputs/BIST30_KAP_2025-10-23_asof_2026-10-23')+peers
    needed={}
    for offset in range(13):
        year,month=divmod(2025*12+9+offset,12)
        cutoff=datetime(year,month+1,23,23,59,59,tzinfo=ISTANBUL)
        for company in tuple(sectors.company_codes)+tuple(approved):
            catalog=peer_catalog if company in approved else sectors
            profile=catalog.profile_for_sector(catalog.classification_for(company,cutoff).sector_group)
            eligible=tuple(r for r in reports if r.company_ticker==company and r.available_at<=cutoff
                           and r.period_end<=cutoff.date())
            current=_select_current_report(eligible,profile.statement_scope_policy)
            if current is None:
                continue
            lag_date=current.period_end.replace(year=current.year-1)
            lag=_latest_reports_by_period(eligible,is_consolidated=current.is_consolidated).get(lag_date)
            sources=[current]
            # A correct same-filing asset comparison already shares the current basis.
            if _comparative_item_value(current,('TOTAL_ASSETS',),period_end=lag_date,balance=True) is None and lag:
                sources.append(lag)
            for report in sources:
                key=(company,report.source_report_id,report.is_consolidated)
                if key not in needed:
                    folder=ROOT/'outputs/financial_notes'/company/report.source_report_id
                    archived=all((folder/f).exists() for f in ('financial_report.pdf','notice.html','pages.json','evidence.json'))
                    basis=balance_basis(report)
                    needed[key]=dict(company_code=company,report_id=report.source_report_id,
                        period_end=report.period_end.isoformat(),scope='consolidated' if report.is_consolidated else 'solo',
                        currency=report.currency,published_at=report.published_at.isoformat(),source_url=report.source_url,
                        source_name=report.source_name,affected_cut_count=0,archived=archived,regime=basis.regime,
                        status='VERIFIED' if basis.regime in {'nominal','restated'} else 'OPEN',
                        held_astor=company=='ASTOR',reason=basis.error)
                needed[key]['affected_cut_count']+=1
    rows=list(needed.values());OUTPUT.mkdir(exist_ok=True)
    with (OUTPUT/'balance_source_plan.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=dict(sources=len(rows),verified=sum(r['status']=='VERIFIED' for r in rows),
                 open=sum(r['status']=='OPEN' for r in rows),
                 archived_open=sum(r['status']=='OPEN' and r['archived'] for r in rows),
                 unarchived_open=sum(r['status']=='OPEN' and not r['archived'] for r in rows))
    (OUTPUT/'balance_source_plan_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':
    main()

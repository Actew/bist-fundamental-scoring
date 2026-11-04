"""Sources actually needed by current-basis reconstruction and the active strategy."""
import csv
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.providers.kap_capital import ISTANBUL
from src.ratios.metrics import _select_current_report, _latest_reports_by_period, _comparative_item_value
from src.providers.ttm_restatement import ITEM_CODES
from src.services.score_companies import load_strategy
from src.sectors import load_sector_catalog


def main():
    sectors=load_sector_catalog();extended,approved,peers=load_peer_data(sectors)
    records=load_financial_reports('outputs/BIST30_KAP_2025-10-23_asof_2026-10-23')+peers
    by_company=defaultdict(list)
    for r in records:by_company[r.company_ticker].append(r)
    needed={};usage=defaultdict(set);weights=load_strategy()[1]
    for offset in range(13):
        year,month=divmod(2025*12+9+offset,12)
        cut=datetime(year,month+1,23,23,59,59,tzinfo=ISTANBUL)
        for ticker in sectors.company_codes+approved:
            profile=extended.profile_for_company(ticker,cut)
            eligible=tuple(r for r in by_company[ticker] if r.available_at<=cut
                           and r.published_at<=cut and r.period_end<=cut.date())
            current=_select_current_report(eligible,profile.statement_scope_policy)
            if current is None:continue
            report_map=_latest_reports_by_period(eligible,is_consolidated=current.is_consolidated)
            inputs={code for ratio in weights if extended.ratio_applicability(ticker,ratio,cut).applicable
                    for code in extended.ratio_catalog.ratios[ratio].inputs}
            if 'EBITDA_TTM' in inputs:inputs.update(('OPERATING_PROFIT_TTM','D_AND_A_TTM'))
            required=[current]
            if current.period!='FY':
                fy=report_map.get(date(current.year-1,12,31))
                if fy:required.append(fy)
                prior_end=current.period_end.replace(year=current.year-1)
                for metric,codes in ITEM_CODES.items():
                    if metric in inputs and _comparative_item_value(current,codes,period_end=prior_end) is None:
                        prior=report_map.get(prior_end)
                        if prior:required.append(prior)
            for report in required:
                # A supplemental partial balance has no flow statement to rebase.
                if not any(i.statement_type in {'income_statement','cash_flow'} for i in report.items):continue
                key=(ticker,report.source_report_id,report.is_consolidated)
                needed[key]=report;usage[key].add(cut.date().isoformat())
    rows=[dict(company_code=r.company_ticker,report_id=r.source_report_id,
        scope='consolidated' if r.is_consolidated else 'solo',period_end=r.period_end,
        published_at=r.published_at.isoformat(),currency=r.currency,unit_multiplier=r.unit_multiplier,
        source_url=r.source_url,affected_cut_count=len(usage[key])) for key,r in needed.items()]
    folder=Path('outputs/ttm_source_collection');folder.mkdir(parents=True,exist_ok=True)
    with (folder/'required_sources.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Required report/scope sources:',len(rows))


if __name__=='__main__':main()

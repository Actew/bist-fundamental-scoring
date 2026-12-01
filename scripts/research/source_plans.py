"""Consolidated offline source plans; historical rules preserved."""
from scripts.research import write_csv, run_tool
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from src.cli import run_main
from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.providers.kap_capital import ISTANBUL
from src.ratios.metrics import _select_current_report, _latest_reports_by_period, _comparative_item_value
from src.providers.ttm_restatement import ITEM_CODES
from src.services.score_companies import load_strategy
from src.sectors import load_sector_catalog
import json
from src.providers.balance_measurement import balance_basis
ROOT = Path(__file__).resolve().parents[2]
BALANCE_OUTPUT = ROOT / 'outputs/balance_source_recovery_2026-11-05'

def load_context():
    sectors = load_sector_catalog()
    extended, approved, peers = load_peer_data(sectors)
    records = load_financial_reports('data/BIST30_KAP_2025-10-23_asof_2026-10-23') + peers
    return (sectors, extended, approved, records)

def plan_ttm():
    sectors, extended, approved, records = load_context()
    by_company = defaultdict(list)
    for r in records:
        by_company[r.company_ticker].append(r)
    needed = {}
    usage = defaultdict(set)
    weights = load_strategy()[1]
    for offset in range(13):
        year, month = divmod(2025 * 12 + 9 + offset, 12)
        cut = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        for ticker in sectors.company_codes + approved:
            profile = extended.profile_for_company(ticker, cut)
            eligible = tuple((r for r in by_company[ticker] if r.available_at <= cut and r.published_at <= cut and (r.period_end <= cut.date())))
            current = _select_current_report(eligible, profile.statement_scope_policy)
            if current is None:
                continue
            report_map = _latest_reports_by_period(eligible, is_consolidated=current.is_consolidated)
            inputs = {code for ratio in weights if extended.ratio_applicability(ticker, ratio, cut).applicable for code in extended.ratio_catalog.ratios[ratio].inputs}
            if 'EBITDA_TTM' in inputs:
                inputs.update(('OPERATING_PROFIT_TTM', 'D_AND_A_TTM'))
            required = [current]
            if current.period != 'FY':
                fy = report_map.get(date(current.year - 1, 12, 31))
                if fy:
                    required.append(fy)
                prior_end = current.period_end.replace(year=current.year - 1)
                for metric, codes in ITEM_CODES.items():
                    if metric in inputs and _comparative_item_value(current, codes, period_end=prior_end) is None:
                        prior = report_map.get(prior_end)
                        if prior:
                            required.append(prior)
            for report in required:
                if not any((i.statement_type in {'income_statement', 'cash_flow'} for i in report.items)):
                    continue
                key = (ticker, report.source_report_id, report.is_consolidated)
                needed[key] = report
                usage[key].add(cut.date().isoformat())
    rows = [dict(company_code=r.company_ticker, report_id=r.source_report_id, scope='consolidated' if r.is_consolidated else 'solo', period_end=r.period_end, published_at=r.published_at.isoformat(), currency=r.currency, unit_multiplier=r.unit_multiplier, source_url=r.source_url, affected_cut_count=len(usage[key])) for key, r in needed.items()]
    folder = Path('data/ttm_source_collection')
    folder.mkdir(parents=True, exist_ok=True)
    write_csv(folder / 'required_sources.csv', rows, list(rows[0]))
    print('Required report/scope sources:', len(rows))

def plan_balances():
    sectors, peer_catalog, approved, reports = load_context()
    needed = {}
    for offset in range(13):
        year, month = divmod(2025 * 12 + 9 + offset, 12)
        cutoff = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        for company in tuple(sectors.company_codes) + tuple(approved):
            catalog = peer_catalog if company in approved else sectors
            profile = catalog.profile_for_sector(catalog.classification_for(company, cutoff).sector_group)
            eligible = tuple((r for r in reports if r.company_ticker == company and r.available_at <= cutoff and (r.period_end <= cutoff.date())))
            current = _select_current_report(eligible, profile.statement_scope_policy)
            if current is None:
                continue
            lag_date = current.period_end.replace(year=current.year - 1)
            lag = _latest_reports_by_period(eligible, is_consolidated=current.is_consolidated).get(lag_date)
            sources = [current]
            if _comparative_item_value(current, ('TOTAL_ASSETS',), period_end=lag_date, balance=True) is None and lag:
                sources.append(lag)
            for report in sources:
                key = (company, report.source_report_id, report.is_consolidated)
                if key not in needed:
                    folder = ROOT / 'data/financial_notes' / company / report.source_report_id
                    archived = all(((folder / f).exists() for f in ('financial_report.pdf', 'notice.html', 'pages.json', 'evidence.json')))
                    basis = balance_basis(report)
                    needed[key] = dict(company_code=company, report_id=report.source_report_id, period_end=report.period_end.isoformat(), scope='consolidated' if report.is_consolidated else 'solo', currency=report.currency, published_at=report.published_at.isoformat(), source_url=report.source_url, source_name=report.source_name, affected_cut_count=0, archived=archived, regime=basis.regime, status='VERIFIED' if basis.regime in {'nominal', 'restated'} else 'OPEN', held_astor=company == 'ASTOR', reason=basis.error)
                needed[key]['affected_cut_count'] += 1
    rows = list(needed.values())
    BALANCE_OUTPUT.mkdir(exist_ok=True)
    write_csv(BALANCE_OUTPUT / 'balance_source_plan.csv', rows, list(rows[0]))
    summary = dict(sources=len(rows), verified=sum((r['status'] == 'VERIFIED' for r in rows)), open=sum((r['status'] == 'OPEN' for r in rows)), archived_open=sum((r['status'] == 'OPEN' and r['archived'] for r in rows)), unarchived_open=sum((r['status'] == 'OPEN' and (not r['archived']) for r in rows)))
    (BALANCE_OUTPUT / 'balance_source_plan_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary))

def plan_october():
    sectors, peers_catalog, approved, reports = load_context()
    cutoff = datetime(2025, 10, 23, 23, 59, 59, tzinfo=ISTANBUL)
    folder = Path('outputs/october_2025_source_review')
    folder.mkdir(exist_ok=True)
    needed = []
    for company in tuple(sectors.company_codes) + tuple(approved):
        catalog = peers_catalog if company in approved else sectors
        profile = catalog.profile_for_sector(catalog.classification_for(company, cutoff).sector_group)
        eligible = tuple((r for r in reports if r.company_ticker == company and r.available_at <= cutoff and (r.period_end <= cutoff.date())))
        current = _select_current_report(eligible, profile.statement_scope_policy)
        if current is None:
            continue
        lag = _latest_reports_by_period(eligible, is_consolidated=current.is_consolidated).get(current.period_end.replace(year=current.year - 1))
        if lag is None or company == 'ASTOR' or lag.source_name != 'KAP':
            continue
        archive = Path('data/financial_notes') / company / lag.source_report_id
        if all(((archive / name).exists() for name in ('financial_report.pdf', 'pages.json', 'notice.html', 'evidence.json'))):
            continue
        needed.append(dict(company_code=company, report_id=lag.source_report_id, period_end=lag.period_end.isoformat(), scope='consolidated' if lag.is_consolidated else 'solo', currency=lag.currency, published_at=lag.published_at.isoformat(), source_url=lag.source_url, affected_cut_count=1))
    fields = ['company_code', 'report_id', 'period_end', 'scope', 'currency', 'published_at', 'source_url', 'affected_cut_count']
    write_csv(folder / 'missing_sources.csv', needed, fields)
    print('October 2025 missing historical sources:', len(needed), flush=True)
    print([(r['company_code'], r['period_end']) for r in needed], flush=True)

def main(argv=None):
    run_tool({'plan-ttm': plan_ttm, 'plan-balances': plan_balances, 'plan-october': plan_october}, argv=argv, passthrough={'audit-all'})
if __name__ == '__main__':
    run_main(main)

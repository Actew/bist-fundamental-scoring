"""Consolidated offline fx tools; historical rules preserved."""
from scripts.research import read_csv, write_csv, run_tool
import csv
import json
from pathlib import Path
import re
from src.cli import run_main
from src.providers.price_index import normalized
from src.providers.kap_dataset import load_financial_reports
from src.providers.fx_measurement import compact
from collections import Counter
from datetime import datetime
ROOT = Path(__file__).resolve().parents[2]
FX_OUTPUT = ROOT / 'outputs/fx_ttm_review'
CASH_OUTPUT = ROOT / 'outputs/cash_fx_review'

def inspect_fx():
    with (ROOT / 'data/ttm_source_collection/required_sources.csv').open(encoding='utf-8-sig') as stream:
        rows = [r for r in csv.DictReader(stream) if r['company_code'] in {'ENKAI', 'EREGL', 'PGSUS', 'TAVHL', 'THYAO'}]
    FX_OUTPUT.mkdir(parents=True, exist_ok=True)
    matches = []
    for row in rows:
        pages = json.loads((ROOT / 'data/financial_notes' / row['company_code'] / row['report_id'] / 'pages.json').read_text(encoding='utf-8'))
        lines = []
        for page in pages:
            if page['page'] > 40:
                continue
            plain = ' '.join(normalized(page['text']).split())
            snippets = [m.group(0) for m in re.finditer('.{0,90}(?:gelir ve gider|kar veya zarar tabl|nakit akis).{0,220}(?:kur|cevr).{0,120}', plain)]
            lines.extend((f"page {page['page']}: {s}" for s in snippets))
        matches.append(f"{row['company_code']} {row['report_id']} {row['period_end']}\n" + '\n'.join(lines))
    (FX_OUTPUT / 'method_matches.txt').write_text('\n\n'.join(matches), encoding='utf-8')
    print('\n\n'.join(matches))

def inspect_cash():
    reviews = json.loads((ROOT / 'config/fx_measurement_reviews.json').read_text(encoding='utf-8'))['reviews']
    reports = {r.source_report_id: r for r in load_financial_reports(ROOT / 'data/BIST30_KAP_2025-10-23_asof_2026-10-23')}
    output = []
    for row in reviews:
        report = reports[row['report_id']]
        pages = json.loads((ROOT / row['documents'][0]['pages_path']).read_text(encoding='utf-8'))
        da = next((i for i in report.items if i.item_code == 'DEPRECIATION_AND_AMORTIZATION'))
        token = f'{da.value:,.0f}'.replace(',', '.')
        matches = []
        for p in pages:
            text = p['text']
            plain = compact(text)
            for match in re.finditer(re.escape(token), text):
                if 'nakitakis' not in compact(text[:550]):
                    matches.append(dict(kind='DA_AMOUNT', page=p['page'], text=text[max(0, match.start() - 250):match.end() + 120]))
            for match in re.finditer('(?:nakitakis|nakitakim).{0,350}(?:kur|cevr)', plain):
                matches.append(dict(kind='CASH_POLICY', page=p['page'], text=match.group(0)))
        output.append(dict(company_code=row['company_code'], report_id=row['report_id'], da=str(da.value), matches=matches))
    target = ROOT / 'outputs/fx_ttm_review/cash_flow_deep_search.json'
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    for row in output:
        print(row['company_code'], row['report_id'], 'DA', row['da'], [(m['kind'], m['page']) for m in row['matches'] if m['kind'] == 'DA_AMOUNT'])

def audit_fx():
    previous = ROOT / 'outputs/ttm_measurement_before_fx_review_2026-11-04'
    current = ROOT / 'outputs/ttm_measurement_review'
    old = read_csv(previous / 'metric_measurement_checks.csv')
    new = read_csv(current / 'metric_measurement_checks.csv')
    key = lambda r: (r['as_of'], r['company_code'], r['metric_code'])
    baseline = {key(r): r for r in old}
    recovered = [r for r in new if baseline[key(r)]['measurement_status'] == 'UNVERIFIED' and r['status'] == 'OK']
    remaining = [r for r in new if r['measurement_status'] == 'UNVERIFIED']
    for row in recovered:
        if 'FX_TRANSLATED_HISTORICAL_TRY' not in row['flags'] or 'TTM_BASIS_REBASED' in row['flags'] or datetime.fromisoformat(row['metric_available_at']) > datetime.fromisoformat(row['as_of']):
            raise ValueError('Recovered FX TTM lost its method or historical availability guard')
    if any((r['value'] for r in remaining)):
        raise ValueError('Unproved FX input retained a value')
    write_csv(FX_OUTPUT / 'recovered_ttm_metrics.csv', recovered, list(new[0]))
    write_csv(FX_OUTPUT / 'remaining_ttm_metrics.csv', remaining, list(new[0]))
    before_ratios = {}
    for path in (previous / 'ratios').glob('*.csv'):
        for row in read_csv(path):
            before_ratios[row['as_of'], row['company_code'], row['ratio_code']] = row
    ratio_recovery = []
    for path in (current / 'ratios').glob('*.csv'):
        for row in read_csv(path):
            before = before_ratios[row['as_of'], row['company_code'], row['ratio_code']]
            if before['status'] == 'UNVERIFIED_INPUT' and row['status'] == 'OK':
                ratio_recovery.append(row)
    policies = read_csv(FX_OUTPUT / 'source_reviews.csv')
    coverage = json.loads((ROOT / 'outputs/ttm_source_completion/summary.json').read_text(encoding='utf-8'))
    summary = dict(reviewed_reports=len(policies), income_policies_verified=sum((r['income_status'] == 'VERIFIED' for r in policies)), cash_flow_policies_verified=sum((r['cash_flow_status'] == 'VERIFIED' for r in policies)), source_statuses=coverage['required_source_status'], recovered_ttm_metric_rows=len(recovered), recovered_metrics_by_company=dict(Counter((r['company_code'] for r in recovered))), remaining_ttm_metric_rows=len(remaining), remaining_metrics_by_code=dict(Counter((r['metric_code'] for r in remaining))), recovered_ratio_rows=len(ratio_recovery), recovered_ratios_by_code=dict(Counter((r['ratio_code'] for r in ratio_recovery))), calculation_audit=coverage['calculation_audit'], ratio_statuses=coverage['active_strategy_ratio_statuses'])
    (FX_OUTPUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))

def audit_cash():
    CASH_OUTPUT.mkdir(parents=True, exist_ok=True)
    before = ROOT / 'outputs/ttm_measurement_before_cash_fx_review_2026-11-04'
    after = ROOT / 'outputs/ttm_measurement_review'
    new = read_csv(after / 'metric_measurement_checks.csv')
    key = lambda r: (r['as_of'], r['company_code'], r['metric_code'])
    old = {key(r): r for r in read_csv(before / 'metric_measurement_checks.csv')}
    recovered = [r for r in new if old[key(r)]['status'] != 'OK' and r['status'] == 'OK']
    for row in recovered:
        if row['metric_code'] not in {'D_AND_A_TTM', 'CFO_TTM', 'EBITDA_TTM'} or datetime.fromisoformat(row['metric_available_at']) > datetime.fromisoformat(row['as_of']) or (not any((f in row['flags'] for f in ('DA_EXPENSE_RECONCILED', 'DA_CASH_STATEMENT_TRANSLATION_VERIFIED'))) and row['metric_code'] != 'CFO_TTM'):
            raise ValueError('Cash-phase recovery lost expense corroboration/availability')
    remaining = [r for r in new if r['measurement_status'] == 'UNVERIFIED']
    if any((r['value'] for r in remaining)):
        raise ValueError('Unverified cash result has numeric value')
    write_csv(CASH_OUTPUT / 'recovered_ttm_metrics.csv', recovered, list(new[0]))
    write_csv(CASH_OUTPUT / 'remaining_ttm_metrics.csv', remaining, list(new[0]))
    policies = read_csv(ROOT / 'outputs/fx_ttm_review/source_reviews.csv')
    write_csv(CASH_OUTPUT / 'source_reviews.csv', policies, list(policies[0]))
    config = json.loads((ROOT / 'config/fx_measurement_reviews.json').read_text(encoding='utf-8'))['reviews']
    bridges = [(r, e) for r in config for e in r['policy_evidence'] if e['kind'] == 'cash_flow']
    for _, e in bridges:
        for check in e['cash_bridge']:
            if check['residual'] != '0':
                raise ValueError('Nonzero cash reconciliation stored as approval')
    coverage = json.loads((ROOT / 'outputs/ttm_source_completion/summary.json').read_text(encoding='utf-8'))
    summary = dict(reviewed_reports=30, initially_open_reports=28, cash_flow_reviews=sum((r['cash_flow_status'] == 'VERIFIED' for r in policies)), depreciation_reviews=sum((r['depreciation_status'] == 'VERIFIED' for r in policies)), expense_note_reconciliations=sum((r['expense_reconciliation_status'] == 'VERIFIED' for r in policies)), verified_cash_bridge_columns=sum((len(e['cash_bridge']) for _, e in bridges)), recovered_ttm_rows=len(recovered), recovered_by_code=dict(Counter((r['metric_code'] for r in recovered))), recovered_by_company=dict(Counter((r['company_code'] for r in recovered))), remaining_ttm_rows=len(remaining), remaining_by_code=dict(Counter((r['metric_code'] for r in remaining))), source_statuses=coverage['required_source_status'], calculation=coverage['calculation_audit'], ratio_statuses=coverage['active_strategy_ratio_statuses'])
    (CASH_OUTPUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))

def main(argv=None):
    run_tool({'inspect-fx': inspect_fx, 'inspect-cash': inspect_cash, 'audit-fx': audit_fx, 'audit-cash': audit_cash}, argv=argv, passthrough={'audit-all'})
if __name__ == '__main__':
    run_main(main)

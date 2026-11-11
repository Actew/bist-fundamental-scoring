"""Offline contracts for consolidated tools; no real archive or network required."""
import csv
from datetime import date, datetime
from decimal import Decimal
import importlib
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from src.providers.data import FinancialItemData, FinancialReportData
from src.providers.kap_capital import ISTANBUL

CASES = {
    'inspect_fx_ttm_sources': ('fx_tools', 'inspect_fx'),
    'inspect_cash_flow_fx': ('fx_tools', 'inspect_cash'),
    'audit_fx_ttm_review': ('fx_tools', 'audit_fx'),
    'audit_cash_fx_review': ('fx_tools', 'audit_cash'),
    'plan_ttm_sources': ('source_plans', 'plan_ttm'),
    'plan_average_balance_sources': ('source_plans', 'plan_balances'),
    'plan_october_2025_sources': ('source_plans', 'plan_october'),
    'audit_borrowing_notes': ('borrowing_audits', 'audit_all'),
    'audit_klgyo_borrowings': ('borrowing_audits', 'audit_klgyo'),
}


def prepare_case(module, task, root, monkeypatch):
    """Minimal evidence with recovery, blocked values, time cuts and debt provenance."""
    monkeypatch.chdir(root)
    root.joinpath('outputs').mkdir(exist_ok=True)
    def put(path, value):
        path = root/path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')
    def write(path, rows):
        path = root/path
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    for name, value in {'ROOT': root, 'OUTPUT': root/'outputs/fx_ttm_review',
                        'FX_OUTPUT': root/'outputs/fx_ttm_review',
                        'CASH_OUTPUT': root/'outputs/cash_fx_review',
                        'BALANCE_OUTPUT': root/'outputs/balance_source_recovery_2026-11-05'}.items():
        if hasattr(module, name):
            if name == 'OUTPUT' and task == 'audit_cash_fx_review':
                value = root/'outputs/cash_fx_review'
            if name == 'OUTPUT' and task == 'plan_average_balance_sources':
                value = root/'outputs/balance_source_recovery_2026-11-05'
            monkeypatch.setattr(module, name, value)
    def report(rid, end, company='ENKAI'):
        pub = datetime(end.year, end.month+1, 1, tzinfo=ISTANBUL) if end.month<12 else datetime(end.year+1, 1, 1, tzinfo=ISTANBUL)
        return FinancialReportData(company, end.year, {6:'H1',12:'FY'}[end.month], end, 1,
            pub, pub, True, 'TRY', 1, 'KAP', rid, 'https://example.test/'+rid,
            (FinancialItemData('cash_flow','DEPRECIATION_AND_AMORTIZATION','DA',Decimal('1234')),
             FinancialItemData('income_statement','REVENUE','Revenue',Decimal('50')),
             FinancialItemData('balance_sheet','TOTAL_ASSETS','Assets',Decimal('100'))))
    reports = (report('old',date(2024,6,30)),report('fy',date(2024,12,31)),report('one',date(2025,6,30)))
    loans = {'1482170':Decimal('92498000'),'1573686':Decimal('847267000'),
             '1610800':Decimal('896387000'),'1685525':Decimal('1381602000')}
    reports += tuple(report(rid,date(2024,12,31),'KLGYO') for rid in loans)
    catalog = NS(company_codes=('ENKAI',),
                 ratio_catalog=NS(ratios={'R':NS(inputs=('CFO_TTM',))}),
                 profile_for_company=lambda *a:NS(statement_scope_policy='consolidated_preferred'),
                 profile_for_sector=lambda *a:NS(statement_scope_policy='consolidated_preferred'),
                 classification_for=lambda *a:NS(sector_group='non_financial'),
                 ratio_applicability=lambda *a:NS(applicable=True))
    mocks = dict(load_financial_reports=lambda *a,**k:reports,
                 load_sector_catalog=lambda:catalog,
                 load_peer_data=lambda c:(c,(),()), load_strategy=lambda:(None,{'R':1}),
                 balance_basis=lambda r:NS(regime='nominal',error=''),
                 resolve_reviewed_borrowings=lambda r:NS(value=loans[r.source_report_id],error='',flags=(),source_ids=()))
    for name, value in mocks.items():
        if hasattr(module,name): monkeypatch.setattr(module,name,value)
    pages = [dict(page=1,text='Gelir ve gider kur çevrim. Nakit akış kur çevrim.'),
             dict(page=2,text='Gider toplamı amortisman 1.234')]
    put('outputs/financial_notes/ENKAI/one/pages.json',pages)
    review = dict(company_code='ENKAI',report_id='one',
                  documents=[dict(pages_path='outputs/financial_notes/ENKAI/one/pages.json')],
                  policy_evidence=[dict(kind='cash_flow',cash_bridge=[dict(residual='0')])])
    put('config/fx_measurement_reviews.json',dict(reviews=[review]))
    write('outputs/ttm_source_collection/required_sources.csv',
          [dict(company_code='ENKAI',report_id='one',period_end='2025-06-30')])
    recovered = dict(as_of='2025-10-23T23:59:59+03:00',company_code='ENKAI',metric_code='D_AND_A_TTM',
        measurement_status='VERIFIED',status='OK',value='1234',
        metric_available_at='2025-07-01T00:00:00+03:00',
        flags='FX_TRANSLATED_HISTORICAL_TRY|DA_EXPENSE_RECONCILED')
    blocked = dict(recovered,metric_code='CFO_TTM',measurement_status='UNVERIFIED',
                   status='UNVERIFIED_INPUT',value='',flags='UNVERIFIED_MEASUREMENT_BASIS')
    previous = dict(recovered,measurement_status='UNVERIFIED',status='UNVERIFIED_INPUT',value='')
    write('outputs/ttm_measurement_review/metric_measurement_checks.csv',[recovered,blocked])
    for folder in ('before_fx_review','before_cash_fx_review'):
        write(f'outputs/ttm_measurement_{folder}_2026-11-04/metric_measurement_checks.csv',[previous,blocked])
    write('outputs/fx_ttm_review/source_reviews.csv',[dict(income_status='VERIFIED',cash_flow_status='VERIFIED',
        depreciation_status='VERIFIED',expense_reconciliation_status='VERIFIED')])
    put('outputs/ttm_source_completion/summary.json',dict(required_source_status={},
        calculation_audit={},active_strategy_ratio_statuses={}))
    ratio=dict(as_of=recovered['as_of'],company_code='ENKAI',ratio_code='R',status='OK')
    write('outputs/ttm_measurement_review/ratios/test.csv',[ratio])
    write('outputs/ttm_measurement_before_fx_review_2026-11-04/ratios/test.csv',
          [dict(ratio,status='UNVERIFIED_INPUT')])
    cfg=root/'config/borrowing.toml'
    cfg.write_text('[[reviews]]\ncompany_code="KLGYO"\nreport_id="1482170"\nperiod_end="2024-12-31"\npublished_at="2025-01-01"\nscope="consolidated"\ncurrency="TRY"\nunit_multiplier=1\nshort_total="1"\nlong_total="2"\nsource_url="https://example.test"\nsha256="abc"\npdf_pages=[1]\nnotes="fixture"\n',encoding='utf-8')
    if hasattr(module,'DEFAULT_REVIEWS'): monkeypatch.setattr(module,'DEFAULT_REVIEWS',cfg)
    for cut in ('2025-10-23','2026-03-23','2026-04-23','2026-05-23','2026-06-23','2026-07-23','2026-10-23'):
        common=dict(company_code='KLGYO',source_ids_json=json.dumps(['1482170','https://example.test#sha256=abc']),
                    flags_json=json.dumps(['BORROWINGS_NOTE_RECONCILED']),
                    inputs_json=json.dumps({'NET_DEBT':'1','EBITDA_TTM':'0'}),
                    report_available_at='2025-01-01T00:00:00+03:00',as_of=cut+'T23:59:59+03:00')
        write(f'outputs/financial_scores_with_peers/peer_ratios/{cut}.csv',[
            dict(common,ratio_code='DEBT_TO_EQUITY',status='OK',value='1'),
            dict(common,ratio_code='NET_DEBT_TO_EBITDA',status='INVALID_DENOMINATOR',value='')])
    root.joinpath('outputs/october_2025_source_review').mkdir(exist_ok=True)
    root.joinpath('outputs/peer_financials').mkdir(exist_ok=True)
    return recovered, blocked


@pytest.mark.parametrize('legacy', CASES)
def test_consolidated_tasks_keep_evidence_contracts(legacy, tmp_path, monkeypatch):
    family, function = CASES[legacy]
    module = importlib.import_module('scripts.research.'+family)
    prepare_case(module,legacy,tmp_path,monkeypatch)
    if function=='audit_all':
        getattr(module,function)([])
    else:
        getattr(module,function)()
    if function in {'audit_fx','audit_cash'}:
        folder='fx_ttm_review' if function=='audit_fx' else 'cash_fx_review'
        rows=list(csv.DictReader((tmp_path/f'outputs/{folder}/remaining_ttm_metrics.csv').open(encoding='utf-8-sig')))
        assert len(rows)==1 and rows[0]['metric_code']=='CFO_TTM' and rows[0]['value']==''
        summary=json.loads((tmp_path/f'outputs/{folder}/summary.json').read_text())
        assert summary['remaining_ttm_rows' if function=='audit_cash' else 'remaining_ttm_metric_rows']==1
    elif function=='audit_klgyo':
        summary=json.loads((tmp_path/'outputs/peer_financials/klgyo_borrowing_audit.json').read_text())
        assert summary['statuses']=={'OK':7,'INVALID_DENOMINATOR':7}
    elif function=='plan_ttm':
        rows=list(csv.DictReader((tmp_path/'outputs/ttm_source_collection/required_sources.csv').open(encoding='utf-8-sig')))
        assert {r['report_id'] for r in rows}=={'one','fy','old'}
    elif function=='plan_october':
        rows=list(csv.DictReader((tmp_path/'outputs/october_2025_source_review/missing_sources.csv').open(encoding='utf-8-sig')))
        assert len(rows)==1 and rows[0]['report_id']=='old'


def test_dispatch_rejects_unknown_arguments_before_running():
    from scripts.research import run_tool
    called=[]
    with pytest.raises(SystemExit):
        run_tool({'plan':lambda:called.append(True)},argv=['plan','--unknown'])
    assert called==[]


@pytest.mark.parametrize('function', ['audit_fx','audit_cash'])
@pytest.mark.parametrize('problem', ['unverified_number','future_recovery'])
def test_consolidation_preserves_fail_closed_checks(function, problem, tmp_path, monkeypatch):
    module = importlib.import_module('scripts.research.fx_tools')
    prepare_case(module, 'audit_cash_fx_review' if function=='audit_cash' else 'audit_fx_ttm_review',
                 tmp_path, monkeypatch)
    path=tmp_path/'outputs/ttm_measurement_review/metric_measurement_checks.csv'
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    if problem=='unverified_number':
        rows[1]['value']='123'
    else:
        rows[0]['metric_available_at']='2026-10-23T23:59:59+03:00'
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError):
        getattr(module,function)()


def test_cash_audit_rejects_nonzero_bridge(tmp_path, monkeypatch):
    module = importlib.import_module('scripts.research.fx_tools')
    prepare_case(module,'audit_cash_fx_review',tmp_path,monkeypatch)
    path=tmp_path/'config/fx_measurement_reviews.json'
    config=json.loads(path.read_text())
    config['reviews'][0]['policy_evidence'][0]['cash_bridge'][0]['residual']='1'
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError,match='cash reconciliation'):
        module.audit_cash()


@pytest.mark.parametrize('family,task', [('fx_tools','--help'),('source_plans','--help'),
                                       ('borrowing_audits','--help')])
def test_common_help_does_not_execute_work(family, task):
    module=importlib.import_module('scripts.research.'+family)
    with pytest.raises(SystemExit) as result:
        module.main([task])
    assert result.value.code==0


def test_borrowing_subcommand_help_accepts_existing_options(capsys):
    from scripts.research.borrowing_audits import main
    with pytest.raises(SystemExit) as result:
        main(['audit-all','--help'])
    assert result.value.code==0
    assert '--dataset' in capsys.readouterr().out

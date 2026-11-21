"""Consolidated research commands keep source, warning and selection invariants."""
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from scripts.research import analyze_score_sensitivity as tools
from src.file_io import read_csv, write_csv, digest
from src.market_sessions import monthly_cutoffs
from src.sectors import load_sector_catalog
from src.services.score_companies import DEFAULT_STRATEGY, load_strategy
from scripts import audit_dataset_coverage as inventory_tools

ROOT = Path(__file__).resolve().parents[1]


def put(root, relative, data):
    path=root/relative;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data),encoding='utf-8')
    return path


def csv(root, relative, rows):
    path=root/relative;path.parent.mkdir(parents=True,exist_ok=True)
    write_csv(path,rows)
    return path


def prepare_materiality(module, root, monkeypatch):
    """Paired, synthetic 30-by-13 outputs with one warning-only recovery."""
    root.mkdir(parents=True,exist_ok=True)
    monkeypatch.setattr(module,'ROOT',root)
    monkeypatch.setattr(module,'MATERIALITY_OUTPUT' if hasattr(module,'MATERIALITY_OUTPUT') else 'OUTPUT',
                        root/'outputs/materiality_impact')
    policy=SimpleNamespace(version='fixture',sha256='f'*64,absolute_limit_try=Decimal(50000),relative_limit=Decimal('.001'))
    monkeypatch.setattr(module,'load_policy',lambda:policy)
    old=root/'outputs/fx_reviews_before_materiality_2026-11-04/scoring_strategy.toml'
    new=root/'config/scoring_strategy.toml'
    for path in (old,new):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(DEFAULT_STRATEGY.read_bytes())
    companies=load_sector_catalog().company_codes
    rows=[dict(as_of=stamp.isoformat(),company_code=code,status='ELIGIBLE',score=str(100-rank),rank=rank,
               selected=rank<=5,catalog_version='fixture',peer_review_sha256='p'*64)
          for stamp in monthly_cutoffs() for rank,code in enumerate(companies,1)]
    csv(root,'outputs/financial_scores_before_materiality_2026-11-04/company_scores.csv',rows)
    csv(root,'outputs/financial_scores_with_peers/company_scores.csv',rows)
    metric=dict(as_of=monthly_cutoffs()[0].isoformat(),company_code='SISE',metric_code='CFO_TTM',status='UNVERIFIED',flags='')
    csv(root,'outputs/ttm_measurement_before_materiality_2026-11-04/metric_measurement_checks.csv',[metric])
    csv(root,'outputs/ttm_measurement_review/metric_measurement_checks.csv',[dict(metric,status='OK',flags=module.WARNING)])
    put(root,'config/fx_measurement_reviews.json',dict(reviews=[]))
    put(root,'outputs/ttm_measurement_before_materiality_2026-11-04/summary.json',dict(metric_statuses={'UNVERIFIED':1}))
    put(root,'outputs/ttm_measurement_review/summary.json',dict(metric_statuses={'UNVERIFIED':0},materiality_policy_sha256=policy.sha256))
    put(root,'outputs/ttm_source_completion/summary.json',dict(materiality_policy_sha256=policy.sha256,
        required_source_status={'BASIS_REVIEWED':1},active_strategy_ratio_statuses={'OK':1}))
    put(root,'outputs/financial_scores_with_peers/summary.json',dict(materiality_policy_sha256=policy.sha256))


def prepare_balance(module, root, monkeypatch):
    root.mkdir(parents=True,exist_ok=True);monkeypatch.setattr(module,'ROOT',root)
    before=root/'outputs/before';after=root/'outputs/after'
    stamp=monthly_cutoffs()[0].isoformat()
    old=[dict(company_code='AEFES',as_of=stamp,status='ELIGIBLE',score='50',rank='1',selected='True'),
         dict(company_code='ASELS',as_of=stamp,status='EXCLUDED',score='',rank='',selected='False')]
    new=[old[0],dict(old[1],status='ELIGIBLE',score='40',rank='2',selected='True')]
    for folder,rows in ((before,old),(after,new)):
        csv(root,str(folder.relative_to(root)/'company_scores.csv'),rows)
        csv(root,str(folder.relative_to(root)/'ratio_score_components.csv'),[
            dict(company_code=r['company_code'],as_of=stamp,ratio_code='RETURN_ON_EQUITY',status=r['status'],raw_value=r['score']) for r in rows])
        put(root,str(folder.relative_to(root)/'summary.json'),dict(decision_counts=dict(Counter(r['status'] for r in rows)),
            months=[dict(as_of=stamp,selected=[r['company_code'] for r in rows if r['selected']=='True'])]))
    for name in ('config/financial_item_mappings.csv','config/metric_definitions.toml',
                 'src/providers/balance_measurement.py','src/ratios/metrics.py'):
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture\n',encoding='utf-8')
    return before,after


def prepare_sensitivity_audit(root):
    """Full matrix contract, synthetic scores; no financial source claims."""
    output=root/'outputs/score_sensitivity';output.mkdir(parents=True)
    sectors=load_sector_catalog();_,weights,_,_=load_strategy()
    cases=tools.scenarios(weights,sectors.ratio_catalog)
    summaries=[];decisions=[];months=[]
    for case in cases:
        path=output/'strategies'/(case['id']+'.toml');path.parent.mkdir(exist_ok=True)
        path.write_text('scenario = '+json.dumps(case['id'])+'\n',encoding='utf-8')
        summaries.append(dict(scenario=case['id'],strategy_sha256=digest(path)))
        for stamp in monthly_cutoffs():
            months.append(dict(scenario=case['id'],as_of=stamp.isoformat()))
            for n,code in enumerate(sectors.company_codes):
                decisions.append(dict(scenario=case['id'],family=case['family'],as_of=stamp.isoformat(),
                    company_code=code,status='ELIGIBLE',score=100-n,selected=n<5))
    csv(root,'outputs/score_sensitivity/scenario_summary.csv',summaries)
    csv(root,'outputs/score_sensitivity/company_decisions.csv',decisions)
    csv(root,'outputs/score_sensitivity/monthly_comparisons.csv',months)
    csv(root,'outputs/score_sensitivity/baseline_metric_inputs.csv',[
        dict(available_at='2025-10-22T00:00:00+03:00',as_of=monthly_cutoffs()[0].isoformat())])
    csv(root,'outputs/score_sensitivity/dependency_audit.csv',[
        dict(status='OK',cross_release_ttm=True,direct_cross_release_flag=False)])
    source=root/'source.txt';source.write_text('immutable fixture source',encoding='utf-8')
    put(root,'outputs/score_sensitivity/run_manifest.json',dict(scenarios=len(cases),comparison_companies=['COMPARISON_ONLY'],
        input_sha256={str(source):digest(source)}))
    return output


@pytest.mark.parametrize('command', [
    ['scripts.research.analyze_score_sensitivity','--help'],
    ['scripts.research.analyze_score_sensitivity','compare-balances','--help'],
    ['scripts.research.analyze_score_sensitivity','audit','--help'],
    ['scripts.research.analyze_score_sensitivity','materiality','--help'],
    ['scripts.research.analyze_score_sensitivity','analyze','--help'],
])
def test_shared_subcommand_help_does_not_start_research(command):
    result=subprocess.run([sys.executable,'-m',*command],cwd=ROOT,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr.decode(errors='replace')
    assert b'usage:' in result.stdout.lower()


def test_sensitivity_cases_are_deterministic_and_never_mutate_weights():
    _,weights,_,_=load_strategy();before=dict(weights)
    cases=tools.scenarios(weights,load_sector_catalog().ratio_catalog)
    assert len(cases)==139 and cases==tools.scenarios(weights,load_sector_catalog().ratio_catalog)
    assert weights==before and all(sum(c['weights'].values())==1 for c in cases)
    assert sum(c['family']=='weight_joint' for c in cases)==100


def test_materiality_preserves_warning_and_source_statuses(tmp_path,monkeypatch):
    prepare_materiality(tools,tmp_path,monkeypatch)
    before={p:digest(p) for p in tmp_path.rglob('*') if p.is_file()}
    tools.compare_materiality()
    result=json.loads((tools.MATERIALITY_OUTPUT/'summary.json').read_text(encoding='utf-8'))
    assert result['recovered_metric_rows']==1 and result['warning_metric_rows']==1
    assert result['changed_selection_months']==0 and result['important_ambiguities_still_blocked']
    assert all(digest(p)==h for p,h in before.items())
    path=tmp_path/'outputs/ttm_measurement_review/metric_measurement_checks.csv'
    rows=read_csv(path);rows[0]['flags']='';write_csv(path,rows)
    with pytest.raises(ValueError,match='lost warning'):tools.compare_materiality()


@pytest.mark.parametrize('row,message',[
    (dict(company_code='TAVHL',allowed_metrics=['CFO_TTM']),'TAV scope'),
    (dict(company_code='THYAO',allowed_metrics=['CFO_TTM']),'THY cash'),
    (dict(company_code='ENKAI',report_id='1650586',allowed_metrics=['CFO_TTM']),'ENKA year'),
])
def test_consolidation_keeps_important_scope_ambiguities_blocked(tmp_path,monkeypatch,row,message):
    prepare_materiality(tools,tmp_path,monkeypatch)
    put(tmp_path,'config/fx_measurement_reviews.json',dict(reviews=[row]))
    with pytest.raises(ValueError,match=message):tools.compare_materiality()


def test_balance_comparison_preserves_baseline_and_exposes_changed_selection(tmp_path,monkeypatch):
    before,after=prepare_balance(tools,tmp_path,monkeypatch)
    hashes={p:digest(p) for p in before.iterdir()}
    tools.compare_balances(['--before',str(before),'--after',str(after)])
    result=json.loads((after/'comparison.json').read_text(encoding='utf-8'))
    assert result['changed_selection_months']==[monthly_cutoffs()[0].isoformat()]
    assert result['compared_rows']=={'company_scores.csv':2,'ratio_score_components.csv':2}
    assert all(digest(p)==h for p,h in hashes.items())
    rows=read_csv(after/'company_scores.csv');write_csv(after/'company_scores.csv',rows[:1])
    with pytest.raises(ValueError,match='keys differ'):
        tools.compare_balances(['--before',str(before),'--after',str(after)])


def test_sensitivity_audit_rejects_future_information_and_changed_source(tmp_path,monkeypatch):
    output=prepare_sensitivity_audit(tmp_path);monkeypatch.chdir(tmp_path)
    tools.audit()
    summary=json.loads((output/'audit_summary.json').read_text(encoding='utf-8'))
    assert summary['all_invariants_passed'] and summary['transitive_flag_gap_rows']==1
    path=output/'baseline_metric_inputs.csv'
    rows=read_csv(path);rows[0]['available_at']='2030-01-01T00:00:00+03:00';write_csv(path,rows)
    with pytest.raises(ValueError,match='Future metric'):tools.audit()
    (tmp_path/'source.txt').write_text('changed',encoding='utf-8')
    with pytest.raises(ValueError,match='input changed'):tools.audit()


@pytest.mark.parametrize('task',[None,'coverage','inputs'])
def test_inventory_help_never_reads_sources_or_writes_outputs(task,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    def deny(*_args,**_kwargs):raise AssertionError('Help started an audit')
    for name in ('load_financial_reports','load_peer_data','load_manifest','load_market_inputs','load_sector_catalog'):
        monkeypatch.setattr(inventory_tools,name,deny)
    with pytest.raises(SystemExit) as result:
        inventory_tools.main(([task] if task else [])+['--help'])
    assert result.value.code==0 and not list(tmp_path.iterdir())


def test_inventory_original_default_and_output_flag_remain_supported(monkeypatch):
    calls=[]
    monkeypatch.setattr(inventory_tools,'audit_coverage',lambda argv:calls.append(argv))
    inventory_tools.main([])
    inventory_tools.main(['--output','chosen-folder'])
    assert calls==[[],['--output','chosen-folder']]


def test_shared_inventory_dependency_expansion_is_transitive_ordered_and_cycle_safe(monkeypatch):
    direct=['ENTERPRISE_VALUE']
    actual=inventory_tools.expand(direct)
    assert actual==['ENTERPRISE_VALUE','MARKET_CAP','NET_DEBT','GROSS_FINANCIAL_DEBT','CASH_AND_EQUIVALENTS']
    assert direct==['ENTERPRISE_VALUE']
    monkeypatch.setattr(inventory_tools,'DEPENDENCIES',{'A':('B',),'B':('A','C')})
    assert inventory_tools.expand(['A'])==['A','B','C']


@pytest.mark.parametrize('field',['available_at','published_at','period_end'])
def test_strict_inventory_cutoff_is_not_silently_applied_to_legacy_input_inventory(field):
    from dataclasses import replace
    from datetime import date,datetime
    from tests.test_ratio_metric_snapshots import make_report
    report=make_report(company_code='ASELS',period='FY',period_end=date(2025,12,31),
                       available_at=datetime(2026,1,1,tzinfo=inventory_tools.ISTANBUL),values={'TOTAL_ASSETS':100})
    late=date(2027,1,1) if field=='period_end' else datetime(2027,1,1,tzinfo=inventory_tools.ISTANBUL)
    future=replace(report,**{field:late})
    assert inventory_tools.group_reports([report,future])['ASELS']==[report,future]
    with pytest.raises(ValueError,match='exceeds the archive cutoff'):
        inventory_tools.group_reports([report,future],archive_cutoff=inventory_tools.CUTOFF)


def test_raw_inventory_prefers_parent_equity_and_retains_additional_lines():
    from dataclasses import replace
    from datetime import date,datetime
    from src.providers.data import FinancialItemData
    from tests.test_ratio_metric_snapshots import make_report
    report=make_report(period='FY',period_end=date(2025,12,31),
        available_at=datetime(2026,1,1,tzinfo=inventory_tools.ISTANBUL),values={},unit_multiplier=1000)
    owner=FinancialItemData('balance_sheet','EQUITY_ATTRIBUTABLE_TO_OWNERS','Ana ortaklık',Decimal(100))
    total=FinancialItemData('balance_sheet','TOTAL_EQUITY','Toplam',Decimal(150))
    extra=replace(owner,item_code=owner.item_code+'__2',value=Decimal(999))
    report=replace(report,items=(total,extra,owner))
    row=inventory_tools.raw_item(report,'OWNER_EQUITY')
    assert row['value']==Decimal(100000) and row['original_value']==Decimal(100)
    assert row['value_scope']=='owners' and row['candidate_count']==3
    assert len(json.loads(row['additional_mapped_lines_json']))==2
    ambiguous=inventory_tools.raw_item(replace(report,items=(owner,replace(owner,value=Decimal(101)))),'OWNER_EQUITY')
    assert ambiguous['raw_status']=='MULTIPLE_LINES' and ambiguous['value']==''


def test_input_gap_report_retains_future_and_different_scope_exclusions():
    from datetime import date,datetime
    from tests.test_ratio_metric_snapshots import make_report
    zone=inventory_tools.ISTANBUL
    current=make_report(period='Q3',period_end=date(2026,9,30),available_at=datetime(2026,10,20,tzinfo=zone),values={})
    prior_solo=make_report(period='Q3',period_end=date(2025,9,30),available_at=datetime(2025,10,20,tzinfo=zone),values={},is_consolidated=False)
    future_fy=make_report(period='FY',period_end=date(2025,12,31),available_at=datetime(2027,1,1,tzinfo=zone),values={})
    snapshot=SimpleNamespace(report_period_end=current.period_end,report_available_at=current.available_at,
                             is_consolidated=True,as_of=inventory_tools.CUTOFF)
    gap=inventory_tools.financial_gap_details('EBITDA_TTM',snapshot,[current,prior_solo,future_fy])
    assert gap['missing_period_ends']=='2025-12-31|2025-09-30'
    assert gap['other_scope_periods']=='2025-09-30' and gap['scope']=='consolidated'


def test_shared_csv_preserves_turkish_text_and_the_two_empty_output_contracts(tmp_path):
    row={'company_code':'BIMAS','label':'Özkaynak','source_value':'1.234,56','missing':None}
    left,right=tmp_path/'coverage.csv',tmp_path/'inputs.csv'
    inventory_tools.write_csv(left,[row]);inventory_tools.write_input_csv(right,[row])
    assert left.read_bytes()==right.read_bytes()
    assert read_csv(left)[0]['source_value']=='1.234,56' and read_csv(left)[0]['missing']==''
    old=left.read_bytes()
    with pytest.raises(ValueError,match='Empty audit output'):inventory_tools.write_csv(left,[])
    assert left.read_bytes()==old
    with pytest.raises(IndexError):inventory_tools.write_input_csv(right,[])
    assert right.read_bytes()==b''


@pytest.mark.parametrize('with_market',[False,True])
def test_input_audit_keeps_thirteen_cuts_and_market_loading_opt_in(with_market,tmp_path,monkeypatch):
    from dataclasses import replace
    from datetime import date,datetime
    from types import MappingProxyType
    from tests.test_ratio_metric_snapshots import make_report
    monkeypatch.chdir(tmp_path)
    report=make_report(period='FY',period_end=date(2024,12,31),
        available_at=datetime(2025,2,1,tzinfo=inventory_tools.ISTANBUL),
        values={'TOTAL_ASSETS':100,'EQUITY_ATTRIBUTABLE_TO_OWNERS':50,'REVENUE':200})
    catalog=load_sector_catalog()
    sectors=replace(catalog,history_by_ticker=MappingProxyType({'ASELS':catalog.history_by_ticker['ASELS']}))
    monkeypatch.setattr(inventory_tools,'load_sector_catalog',lambda:sectors)
    monkeypatch.setattr(inventory_tools,'load_financial_reports',lambda *_args:[report])
    reads=[];points=[]
    def market_inputs(root):
        reads.append(root)
        return (),(),(),(),()
    monkeypatch.setattr(inventory_tools,'load_market_inputs',market_inputs)
    monkeypatch.setattr(inventory_tools,'audit_market_point',lambda *args:points.append(args) or None)
    (tmp_path/'config').mkdir()
    (tmp_path/'config/financial_item_mappings.csv').write_text('fixture',encoding='utf-8')
    output=tmp_path/'result'
    inventory_tools.main(['inputs','--output',str(output),*(['--with-market-data'] if with_market else [])])
    result=read_csv(output/'monthly_ratios.csv')
    assert len(result)==13*len(sectors.ratio_catalog.ratios) and len({r['as_of'] for r in result})==13
    assert {r['company_code'] for r in result}=={'ASELS'}
    assert len(reads)==int(with_market) and len(points)==(13 if with_market else 0)
    assert json.loads((output/'summary.json').read_text())['market_data_attached']==with_market
    assert read_csv(output/'report_inventory.csv')[0]['version']=='1'


def test_inventory_uses_current_catalog_and_keeps_peers_out_of_market_inputs(tmp_path,monkeypatch):
    from dataclasses import replace
    from datetime import date,datetime
    from types import MappingProxyType
    import pandas as pd
    from src.ratios.results import RatioStatus
    from tests.test_ratio_metric_snapshots import make_report
    monkeypatch.chdir(tmp_path)
    dataset=tmp_path/'dataset';dataset.mkdir()
    (dataset/'manifest.csv').write_text('fixture',encoding='utf-8')
    for name in ('fixture.csv','fixture.xls'):
        (dataset/name).write_text('fixture',encoding='utf-8')
    write_csv(dataset/'missing.csv',[],fields=['company_code','financial_period','reason'])
    for name in ('outputs/market_data/daily_prices.csv',
                 'outputs/kap_capital_evidence/share_count_history_reviewed_candidates.csv',
                 'config/financial_item_mappings.csv'):
        path=tmp_path/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture',encoding='utf-8')
    (tmp_path/'config/scoring_strategy.toml').write_bytes(DEFAULT_STRATEGY.read_bytes())
    catalog=load_sector_catalog()
    base=replace(catalog,history_by_ticker=MappingProxyType({'ASELS':catalog.history_by_ticker['ASELS']}))
    extended=replace(base,history_by_ticker=MappingProxyType(dict(base.history_by_ticker,
        AGHOL=tuple(replace(r,company_code='AGHOL') for r in catalog.history_by_ticker['ASELS']))))
    report=make_report(period='FY',period_end=date(2024,12,31),
        available_at=datetime(2025,2,1,tzinfo=inventory_tools.ISTANBUL),values={'TOTAL_ASSETS':100})
    peer=replace(report,company_ticker='AGHOL',source_report_id='peer')
    monkeypatch.setattr(inventory_tools,'ROOT',tmp_path)
    monkeypatch.setattr(inventory_tools,'DATASET',dataset)
    monkeypatch.setattr(inventory_tools,'load_sector_catalog',lambda:base)
    monkeypatch.setattr(inventory_tools,'load_peer_data',lambda _base:(extended,('AGHOL',),(peer,)))
    monkeypatch.setattr(inventory_tools,'load_financial_reports',lambda *_args:(report,))
    monkeypatch.setattr(inventory_tools,'load_manifest',lambda *_args:
        pd.DataFrame([dict(csv_file='fixture.csv',raw_file='fixture.xls',download_status='downloaded')]))
    monkeypatch.setattr(inventory_tools,'load_market_inputs',lambda _root:((),(),(),(),()))
    market_calls=[]
    monkeypatch.setattr(inventory_tools,'audit_market_point',lambda *args:market_calls.append(args[0]) or None)
    issue=SimpleNamespace(status=RatioStatus.MISSING_INPUT,source_ids=(),flags=(),reason='fixture missing input')
    def snapshot(_reports,*,company_code,as_of,**_kwargs):
        return SimpleNamespace(company_code=company_code,as_of=as_of,report_period_end=report.period_end,
            report_available_at=report.available_at,is_consolidated=True,sector_group='fixture',
            metric=lambda _code:None,issue=lambda _code:issue)
    monkeypatch.setattr(inventory_tools,'build_metric_snapshot',snapshot)
    class Engine:
        def __init__(self,sectors):self.sectors=sectors
        def calculate_all(self,_snapshot):
            return [SimpleNamespace(ratio_code=code,status=RatioStatus.MISSING_INPUT,value=None,reason='fixture',flags=())
                    for code in self.sectors.ratio_catalog.ratios]
    monkeypatch.setattr(inventory_tools,'RawRatioEngine',Engine)
    output=tmp_path/'coverage'
    inventory_tools.main(['coverage','--output',str(output)])
    result=read_csv(output/'monthly_ratios.csv')
    assert len(result)==2*13*len(catalog.ratio_catalog.ratios)
    assert set(market_calls)=={'ASELS'} and len(market_calls)==13
    assert {r['company_code'] for r in read_csv(output/'monthly_market_inputs.csv')}=={'ASELS'}
    assert {r['role'] for r in result if r['company_code']=='AGHOL'}=={'comparison_only'}
    assert '13 rasyo' in (output/'report.md').read_text(encoding='utf-8')

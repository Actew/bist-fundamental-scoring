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

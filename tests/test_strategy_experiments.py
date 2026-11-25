"""Editable strategy controls, source-snapshot replay and comparison isolation."""
import argparse
from collections import Counter
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal as D
import json
from pathlib import Path

import pytest

from src.providers.kap_capital import ISTANBUL
from src.ratios.results import RatioResult, RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch
from src.services.research_scoring import DEFAULT_STRATEGY, load_research_strategy, score_research_companies
from src.services.strategy_experiments import (SavedScoringBatch,load_saved_batches,score_saved_batches,
    verify_baseline_parity,write_saved_scores,write_csv,read_csv,digest,ROOT)

STAMP=datetime(2026,10,23,23,59,59,tzinfo=ISTANBUL)


def variant(tmp_path, substitutions=(), name='variant.toml'):
    text=DEFAULT_STRATEGY.read_text(encoding='utf-8').replace(
        'id = "balanced_quality_value_research_v1"','id = "unit_variant"')
    for old,new in substitutions:
        assert old in text,old
        text=text.replace(old,new)
    path=tmp_path/name;path.write_text(text,encoding='utf-8')
    return path


def batch(codes=('AEFES','ASELS','BIMAS')):
    sectors=load_sector_catalog();results=[]
    for n,c in enumerate(codes):
        for code,definition in sectors.ratio_catalog.ratios.items():
            available=sectors.ratio_applicability(c,code,STAMP).applicable
            results.append(RatioResult(c,code,STAMP,RatioStatus.OK if available else RatioStatus.NOT_APPLICABLE,
                D(n+1)/100 if available else None,definition.unit,
                sectors.classification_for(c,STAMP).sector_group,sectors.profile_for_company(c,STAMP).code,
                'fixture',source_report_ids=('42',),flags=('ORIGINAL_SOURCE_FLAG',),catalog_version=sectors.ratio_catalog.version))
    context=tuple(dict(company_code=c,valuation_date=date(2026,9,30),price_date=STAMP.date(),
                       valuation_available_at=None,price_available_at=None) for c in codes)
    return SavedScoringBatch(RawRatioBatch(STAMP,tuple(codes),tuple(results)),context)


@pytest.mark.parametrize('substitution',[
    ('RETURN_ON_EQUITY = "0.15"','RETURN_ON_EQUITY = "0.16"'),
    ('RETURN_ON_EQUITY = "0.15"','RETURN_ON_EQUITY = "-0.15"'),
    ('RETURN_ON_EQUITY = "0.15"','RETURN_ON_EQUITY = "NaN"'),
    ('RETURN_ON_EQUITY = "0.15"','RETURN_ON_EQUITY = "Infinity"'),
    ('minimum_coverage = "0.75"','minimum_coverage = "NaN"'),
    ('minimum_coverage = "0.75"','minimum_coverage = "1.1"'),
    ('minimum_peers = 3','minimum_peers = 2'),
    ('minimum_financial_ratios = 2','minimum_financial_ratios = 1'),
    ('max_valuation_age_days = 62','max_valuation_age_days = -1'),
    ('positive_roe_required = true','positive_roe_required = "false"'),
    ('debt_to_equity_max_when_available = "2"','debt_to_equity_max_when_available = "NaN"'),
    ('net_debt_to_ebitda_max_when_available = "4"','net_debt_to_ebitda_max_when_available = "-1"'),
    ('maximum = "3"','maximum = "Infinity"'),
    ('maximum = "3"','minimum = "4"\nmaximum = "3"'),
    ('top_n = 5','top_n = 10'),
    ('peer_policy = "same_sector_group_fixed_30"','peer_policy = "all_sectors"'),
    ('id = "balanced_quality_value_research_v1"','id = ""'),
    ('PRICE_TO_BOOK = "0.08"','TYPO_PRICE_TO_BOOK = "0.08"'),
    ('positive_pb_required = true','typo_positive_pb_required = true'),
])
def test_invalid_configs_are_rejected(tmp_path,substitution):
    # Identity substitution applies before the helper's default renamed id.
    path=tmp_path/'bad.toml'
    text=DEFAULT_STRATEGY.read_text(encoding='utf-8').replace(*substitution)
    path.write_text(text,encoding='utf-8')
    with pytest.raises(ValueError):load_research_strategy(path)


def test_zero_weight_disables_score_but_not_an_independent_required_filter(tmp_path):
    path=variant(tmp_path,[('RETURN_ON_EQUITY = "0.15"','RETURN_ON_EQUITY = "0"'),
                           ('RETURN_ON_ASSETS = "0.10"','RETURN_ON_ASSETS = "0.25"')])
    original=batch()
    decisions,components=score_research_companies(original,strategy_path=path)
    assert all(r['configured_weight']==0 and r['percentile'] is None and r['component_state']=='DISABLED_WEIGHT'
               for r in components if r['ratio_code']=='RETURN_ON_EQUITY')
    assert all(r['coverage']==1 and r['financial_ratio_count']==8 for r in decisions)
    failed=tuple(replace(r,value=D('-0.1')) if r.company_code=='BIMAS' and r.ratio_code=='RETURN_ON_EQUITY' else r for r in original.batch.results)
    decisions,_=score_research_companies(replace(original,batch=replace(original.batch,results=failed)),strategy_path=path)
    assert 'RETURN_ON_EQUITY:POSITIVE_VALUE_REQUIRED' in next(r for r in decisions if r['company_code']=='BIMAS')['reasons']


def test_explicit_filter_can_be_changed_without_changing_source_status(tmp_path):
    original=batch()
    results=tuple(replace(r,value=D('-0.1')) if r.company_code=='BIMAS' and r.ratio_code=='RETURN_ON_EQUITY' else r for r in original.batch.results)
    original=replace(original,batch=replace(original.batch,results=results))
    path=variant(tmp_path,[('positive_roe_required = true','positive_roe_required = false')])
    decisions,components=score_research_companies(original,strategy_path=path)
    assert next(r for r in decisions if r['company_code']=='BIMAS')['status']=='RESEARCH_ELIGIBLE'
    assert next(r for r in components if r['company_code']=='BIMAS' and r['ratio_code']=='RETURN_ON_EQUITY')['raw_value']==D('-0.1')


def test_leverage_filter_still_applies_with_zero_leverage_scoring_weight(tmp_path):
    path=variant(tmp_path,[('DEBT_TO_EQUITY = "0.05"','DEBT_TO_EQUITY = "0"'),
        ('RETURN_ON_ASSETS = "0.10"','RETURN_ON_ASSETS = "0.15"')])
    original=batch();changed=tuple(replace(r,value=D(3)) if r.company_code=='BIMAS' and r.ratio_code=='DEBT_TO_EQUITY' else r for r in original.batch.results)
    decisions,_=score_research_companies(replace(original,batch=replace(original.batch,results=changed)),strategy_path=path)
    assert 'DEBT_TO_EQUITY:LEVERAGE_LIMIT' in next(r for r in decisions if r['company_code']=='BIMAS')['reasons']


def test_changed_weights_change_ranking_without_mutating_baseline(tmp_path):
    original=batch();changed=[]
    for r in original.batch.results:
        value=r.value
        if r.ratio_code=='RETURN_ON_EQUITY':value={'AEFES':D(3),'ASELS':D(2),'BIMAS':D(1)}[r.company_code]
        changed.append(replace(r,value=value))
    original=replace(original,batch=replace(original.batch,results=tuple(changed)))
    before_hash=digest(DEFAULT_STRATEGY)
    path=variant(tmp_path,[(f'{code} = "{weight}"',f'{code} = "'+('0.80' if code=='RETURN_ON_EQUITY' else '0.20' if code=='RETURN_ON_ASSETS' else '0')+'"')
                          for code,weight in load_research_strategy()[1].items()])
    base,_=score_research_companies(original)
    altered,_=score_research_companies(original,strategy_path=path)
    assert next(r for r in altered if r['rank']==1)['company_code']=='AEFES'
    assert next(r for r in base if r['rank']==1)['company_code']!='AEFES'
    assert digest(DEFAULT_STRATEGY)==before_hash


def snapshot_fixture(tmp_path):
    sectors=load_sector_catalog();source=batch(sectors.company_codes)
    folder=tmp_path/'snapshot';base=folder/'ratios'/STAMP.date().isoformat();base.mkdir(parents=True)
    source.batch.write_csv(base/'raw_ratios.csv')
    write_csv(base/'data_context.csv',source.context,[])
    write_csv(base/'source_comparisons.csv',[],['comparison_status'])
    (base/'summary.json').write_text(json.dumps(dict(mode='research',as_of=STAMP.isoformat(),ratio_results=len(source.batch.results),status_counts=dict(source.batch.status_counts))))
    (folder/'summary.json').write_text(json.dumps(dict(research_only=True,selection_universe=list(sectors.company_codes),months=[dict(as_of=STAMP.isoformat())])))
    (folder/'input_manifest.json').write_text(json.dumps(dict(
        sector_profiles_sha256=digest(ROOT/'config/sector_ratio_profiles.toml'),sector_history_sha256=digest(ROOT/'config/company_sector_history.csv'))))
    scored=score_saved_batches((source,))
    # Produce the frozen score files using the actual production writer.
    score_folder=tmp_path/'reference'
    info=write_saved_scores(score_folder,batches=(source,),scored=scored,strategy_path=DEFAULT_STRATEGY,snapshot_folder=folder)
    for name in ('company_scores.csv','ratio_score_components.csv','selected_candidates.csv','strategy.toml','summary.json'):
        (folder/name).write_bytes((score_folder/name).read_bytes())
    return folder,source,base


def test_snapshot_roundtrip_preserves_decimal_status_flags_and_baseline(tmp_path):
    folder,source,_=snapshot_fixture(tmp_path)
    loaded=load_saved_batches(folder)
    assert loaded[0].batch.results==source.batch.results
    verify_baseline_parity(folder,score_saved_batches(loaded))


@pytest.mark.parametrize('mutation',['duplicate','missing','future_ratio','future_context','future_publication',
    'stale_catalog','scope','changed_status_receipt','source_mismatch','sector_history','universe'])
def test_invalid_saved_snapshot_cannot_enter_strategy_comparison(tmp_path,mutation):
    folder,_,base=snapshot_fixture(tmp_path)
    path=base/'raw_ratios.csv';rows=read_csv(path)
    if mutation=='duplicate':rows.append(rows[0])
    if mutation=='missing':rows.pop()
    if mutation=='future_ratio':rows[0]['as_of']='2026-11-23T23:59:59+03:00'
    if mutation=='future_publication':rows[0]['report_available_at']='2026-11-23T23:59:59+03:00'
    if mutation=='stale_catalog':rows[0]['catalog_version']='old'
    if mutation=='scope':rows[0]['consolidation_scope']='guessed'
    if mutation=='changed_status_receipt':rows[0].update(status='MISSING_INPUT',value='')
    write_csv(path,rows,[])
    if mutation=='future_context':
        path=base/'data_context.csv';rows=read_csv(path);rows[0]['valuation_date']='2026-10-31';write_csv(path,rows,[])
    if mutation=='source_mismatch':write_csv(base/'source_comparisons.csv',[dict(comparison_status='MISMATCH')],[])
    if mutation=='sector_history':
        path=folder/'input_manifest.json';data=json.loads(path.read_text());data['sector_history_sha256']='changed';path.write_text(json.dumps(data))
    if mutation=='universe':
        path=folder/'summary.json';data=json.loads(path.read_text());data['selection_universe'].pop();path.write_text(json.dumps(data))
    with pytest.raises(ValueError):load_saved_batches(folder)


@pytest.mark.parametrize('block_variant',[False,True])
def test_comparison_uses_same_costs_and_actual_engine_with_isolated_outputs(tmp_path,monkeypatch,block_variant):
    from scripts import compare_strategies as command
    from scripts.run_portfolio import load_frozen_signals
    from src.services.portfolio import PortfolioBar,PortfolioSettings,run_portfolio,ActionFlag
    from src.services.portfolio_policy import load_portfolio_policy
    folder,_,_=snapshot_fixture(tmp_path)
    path=variant(tmp_path,[('minimum_coverage = "0.75"','minimum_coverage = "0.80"')])
    captured=[]
    def local_adapter(args,quiet=False):
        signals,_=load_frozen_signals(args.scores,strategy_path=args.strategy)
        sessions=tuple(date(2026,10,d) for d in (23,26,27,28,30))
        bars=[PortfolioBar(c,day,D(10),D(11),D(9),D(10),D(100000),'RAW_TRADED',c+'.E')
              for c in load_sector_catalog().company_codes for day in sessions]
        results={}
        actions=[ActionFlag(signals[0].companies[0],date(2026,10,27),'BONUS_ISSUE')] if block_variant and args.strategy.parent.parent.name=='unit_variant' else []
        for policy in (load_portfolio_policy(),load_portfolio_policy().gross_comparison()):
            r=run_portfolio(bars=bars,signals=signals,dividends=[],actions=actions,sessions=sessions,end_date=sessions[-1],policy=policy,
                settings=PortfolioSettings(args.initial_cash,args.commission_bps,args.slippage_bps,args.lot_size))
            results[policy.dividend_basis]=r.summary
            out=args.output/policy.dividend_basis.lower();out.mkdir(parents=True)
            write_csv(out/'issues.csv',r.issues,['session_date','issue'])
        captured.append((args.initial_cash,args.commission_bps,args.slippage_bps,args.lot_size))
        return dict(status='BLOCKED' if any(r['status']=='BLOCKED' for r in results.values()) else 'COMPLETE_RESEARCH_SIMULATION',scenarios=results)
    monkeypatch.setattr(command,'run_portfolio_command',local_adapter)
    before={str(p):digest(p) for p in folder.rglob('*') if p.is_file()}
    args=argparse.Namespace(snapshot=folder,dataset=tmp_path/'unused_dataset',output=tmp_path/'comparison',
        strategies=[path],initial_cash=D(10000),commission_bps=D(10),slippage_bps=D(5),lot_size=D(1))
    from dataclasses import replace
    from src.run_settings import load_run_settings
    args.run_settings=replace(load_run_settings(),selection_rule=None)  # One legacy fixture cutoff.
    result=command.compare(args)
    assert result['baseline_parity']=='EXACT_NUMERIC_AND_METADATA_MATCH'
    assert result['complete_scenarios']==(2 if block_variant else 4)
    assert result['blocked_scenarios']==(2 if block_variant else 0)
    assert captured==[(D(10000),D(10),D(5),D(1))]*2
    rows=read_csv(args.output/'comparison.csv')
    assert len(rows)==4 and {r['dividend_basis'] for r in rows}=={'NET','GROSS'}
    if block_variant:
        assert all(r['total_return']=='' and r['final_nav']=='' and 'UNSUPPORTED_HELD_ACTION' in r['blocked_reason']
                   for r in rows if r['strategy_id']=='unit_variant')
    assert all(digest(p)==h for p,h in before.items())
    with pytest.raises(ValueError):command.compare(args)  # Never overwrite earlier runs.
    args.output=tmp_path/'duplicate';args.strategies=[DEFAULT_STRATEGY]
    with pytest.raises(ValueError,match='distinct'):command.compare(args)


def test_baseline_parity_checks_unselected_company_scores_as_well(tmp_path):
    folder,_,_=snapshot_fixture(tmp_path)
    loaded=load_saved_batches(folder)
    scored=score_saved_batches(loaded)
    path=folder/'company_scores.csv';rows=read_csv(path)
    row=next(r for r in rows if r['selected']=='False')
    row['coverage']='0.123'
    write_csv(path,rows,[])
    with pytest.raises(ValueError,match='Baseline replay'):
        verify_baseline_parity(folder,scored)

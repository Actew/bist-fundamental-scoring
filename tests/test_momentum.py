"""Analytical momentum, fail-closed sources and isolated evaluation periods."""
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace
import json

import pytest

from src.market_sessions import ISTANBUL,expected_sessions
from src.run_settings import DEFAULT_RUN_SETTINGS,load_run_settings
from src.services.research_scoring import (
    DEFAULT_STRATEGY,MomentumInputs,momentum_decision,load_research_strategy,score_research_companies,
)

VARIANT=DEFAULT_STRATEGY.parent/'strategy_variants/momentum_positive_63_v1.toml'
POLICY=load_research_strategy(VARIANT)[0]['momentum']
SESSIONS=expected_sessions(date(2025,10,23),date(2026,10,23))


def inputs(codes=('AAA',),days=SESSIONS[:64],last='110'):
    rows={}
    for c in codes:
        for i,day in enumerate(days):
            price=last if i==len(days)-1 else '100'
            rows[c,day]=dict(open=price,high=price,low=price,close=price,traded_volume='100',
                traded_value_try='10000',suspended_code='',corporate_action_code='',currency='TRY',
                reviewed_basis='RAW_TRADED',available_at='',published_at='')
    return MomentumInputs(tuple(days),rows,{},frozenset(),{})


def stamp(day):
    return datetime.combine(day,datetime.max.time().replace(microsecond=0),tzinfo=ISTANBUL)


@pytest.mark.parametrize('last,expected,status',[('110','0.1','PASS'),('100','0','NONPOSITIVE_MOMENTUM'),('90','-0.1','NONPOSITIVE_MOMENTUM')])
def test_63_intervals_need_64_closes_and_strictly_positive_return(last,expected,status):
    data=inputs(last=last)
    decision=momentum_decision('AAA',stamp(data.sessions[-1]),POLICY,data)
    assert decision['momentum_return']==D(expected) and decision['momentum_status']==status
    assert decision['momentum_start']==data.sessions[0]
    short=momentum_decision('AAA',stamp(data.sessions[-2]),POLICY,data)
    assert short['momentum_status']=='INSUFFICIENT_HISTORY' and short['momentum_return'] is None


def test_calendar_weekends_holidays_and_half_days_count_actual_intervals():
    data=inputs(days=SESSIONS,last='110')
    day=date(2026,5,26)
    decision=momentum_decision('AAA',stamp(day),POLICY,data)
    window=[s for s in SESSIONS if s<=day][-64:]
    assert decision['momentum_start']==window[0] and decision['momentum_end']==day
    assert len(window)==64 and date(2026,5,19) not in window


def test_later_prices_and_actions_cannot_change_an_earlier_momentum():
    early=inputs()
    future=SESSIONS[64]
    expanded=replace(early,sessions=(*early.sessions,future),prices=dict(early.prices))
    expanded.prices['AAA',future]=dict(early.prices['AAA',early.sessions[-1]],close='999999',corporate_action_code='03')
    expanded=replace(expanded,capital_events=frozenset({('AAA',future)}))
    assert momentum_decision('AAA',stamp(early.sessions[-1]),POLICY,expanded)==momentum_decision('AAA',stamp(early.sessions[-1]),POLICY,early)


def test_intraday_signal_cannot_use_that_days_unknown_close():
    data=inputs()
    with pytest.raises(ValueError,match='end-of-day'):
        momentum_decision('AAA',stamp(data.sessions[-1]).replace(hour=9),POLICY,data)


@pytest.mark.parametrize('kind,status',[
    ('missing','MISSING_PRICE'),('zero','INVALID_PRICE'),('nan','INVALID_PRICE'),
    ('volume','INVALID_PRICE'),('suspension','INVALID_PRICE'),('basis','UNVERIFIED_PRICE_BASIS'),
    ('publication','UNAVAILABLE_PRICE'),('naive','UNAVAILABLE_PRICE'),
    ('bonus','UNVERIFIED_CAPITAL_ACTION'),('rights','UNVERIFIED_CAPITAL_ACTION'),
    ('capital','UNVERIFIED_CAPITAL_ACTION'),('dividend','UNVERIFIED_DIVIDEND')])
def test_gaps_actions_and_future_publication_never_become_a_pass(kind,status):
    data=inputs();key='AAA',data.sessions[30]
    if kind=='missing':del data.prices[key]
    elif kind=='zero':data.prices[key]['close']='0'
    elif kind=='nan':data.prices[key]['close']='NaN'
    elif kind=='volume':data.prices[key]['traded_volume']='0'
    elif kind=='suspension':data.prices[key]['suspended_code']='1'
    elif kind=='basis':data.prices[key]['reviewed_basis']='UNKNOWN'
    elif kind=='publication':data.prices[key]['available_at']=(stamp(data.sessions[-1])+timedelta(seconds=1)).isoformat()
    elif kind=='naive':data.prices[key]['published_at']='2026-01-01T00:00:00'
    elif kind=='capital':data=replace(data,capital_events=frozenset({key}))
    else:data.prices[key]['corporate_action_code']={'bonus':'03','rights':'01','dividend':'06'}[kind]
    result=momentum_decision('AAA',stamp(data.sessions[-1]),POLICY,data)
    assert result['momentum_status']==status and result['momentum_return'] is None


def test_gross_dividend_correction_removes_artificial_price_drop_without_using_net_cash():
    data=inputs(last='100');ex=data.sessions[30]
    for (code,day),row in data.prices.items():
        if day>=ex:row.update(open='99',high='99',low='99',close='99')
    data.prices['AAA',ex]['corporate_action_code']='06'
    event=SimpleNamespace(available_at=stamp(data.sessions[29]),gross_per_unit=D(1),
                          net_per_unit=D('0.85'),quoted_nominal_unit_try=D(1))
    data.dividends['AAA',ex]=event
    result=momentum_decision('AAA',stamp(data.sessions[-1]),POLICY,data)
    assert result['momentum_return']==0 and result['momentum_dividends']==1
    event.available_at=stamp(data.sessions[-1])+timedelta(seconds=1)
    assert momentum_decision('AAA',stamp(data.sessions[-1]),POLICY,data)['momentum_status']=='UNVERIFIED_DIVIDEND'


def test_action_on_anchor_day_is_not_adjusted_twice():
    data=inputs();data.prices['AAA',data.sessions[0]]['corporate_action_code']='03'
    assert momentum_decision('AAA',stamp(data.sessions[-1]),POLICY,data)['momentum_return']==D('0.1')


def test_variant_keeps_all_financial_rules_and_filters_before_top_five():
    from tests.test_strategy_experiments import batch,STAMP
    base=load_research_strategy()[0];variant=load_research_strategy(VARIANT)[0]
    assert all(base[k]==variant[k] for k in ('weights','filters','caps'))
    assert all(v==variant['strategy'][k] for k,v in base['strategy'].items() if k!='id')
    source=batch(('AEFES','ASELS','BIMAS'))
    original,parts=score_research_companies(source)
    top=next(r['company_code'] for r in original if r['rank']==1)
    data=inputs(source.batch.company_codes,days=SESSIONS)
    row=data.prices[top,SESSIONS[-1]];row.update(open='90',high='90',low='90',close='90')
    changed,new_parts=score_research_companies(source,strategy_path=VARIANT,momentum_inputs=data)
    assert new_parts==parts
    rejected=next(r for r in changed if r['company_code']==top)
    assert rejected['financial_score']==next(r['score'] for r in original if r['company_code']==top)
    assert rejected['reasons']=='MOMENTUM:NONPOSITIVE_MOMENTUM' and not rejected['selected']
    assert sum(r['selected'] for r in changed)==2  # Empty slots remain cash; no sixth/bogus company.
    assert all(r['score']==next(x['score'] for x in original if x['company_code']==r['company_code']) for r in changed if r['selected'])
    with pytest.raises(ValueError,match='Momentum'):
        score_research_companies(source,strategy_path=VARIANT)


@pytest.mark.parametrize('old,new',[
    ('lookback_sessions = 63','lookback_sessions = true'),
    ('lookback_sessions = 63','lookback_sessions = 0'),
    ('minimum_return = "0"','minimum_return = "NaN"'),
    ('minimum_return = "0"','minimum_return = "-0.1"'),
    ('reviewed_gross_total_return','raw_unchecked'),('exclude_company','use_zero'),
])
def test_invalid_momentum_policy_is_rejected(tmp_path,old,new):
    path=tmp_path/'bad.toml';path.write_text(VARIANT.read_text(encoding='utf-8').replace(old,new),encoding='utf-8')
    with pytest.raises(ValueError):load_research_strategy(path)


def test_common_period_retains_full_source_calendar_and_requires_explicit_profile(tmp_path):
    path=tmp_path/'run.toml'
    text=DEFAULT_RUN_SETTINGS.read_text(encoding='utf-8')+'\n[evaluation]\nfirst_selection="2026-01-30"\n'
    path.write_text(text,encoding='utf-8');settings=load_run_settings(path)
    assert settings.start==date(2025,10,23) and settings.simulation_start==date(2026,1,30)
    assert len(settings.cutoffs())==12
    active=tuple(s for s in settings.cutoffs() if s.date()>=settings.first_selection)
    assert len(active)==9
    settings.require_selection_calendar(active,evaluated=True,declared_rule='month_end')
    with pytest.raises(ValueError):settings.require_selection_calendar(active)
    settings.require_dataset_period(dict(price_start='2025-10-23',price_end='2026-10-23'))
    path.write_text(text.replace('2026-01-30','2026-01-29'),encoding='utf-8')
    with pytest.raises(ValueError):load_run_settings(path)
    assert load_run_settings().first_selection is None


def test_reviewed_bonus_preserves_nav_and_locks_shares_until_delivery():
    from tests.test_portfolio import bars,run,DAYS,signal
    from src.services.portfolio import ActionFlag
    adjusted=[replace(b,open=D(5),high=D(6),low=D(4),close=D(5)) if b.company_code=='AAA' and b.session_date>=DAYS[2] else b for b in bars()]
    bonus=ActionFlag('AAA',DAYS[2],'BONUS_ISSUE','source',D(2),stamp(DAYS[1]),DAYS[4])
    result=run(bars=adjusted,dividends=[],actions=[bonus])
    assert result.summary['status']=='COMPLETE' and result.summary['final_nav']==5000
    assert result.positions[-1]['units']==200
    assert len(result.trades)==1 and sum(r['kind']=='BONUS_SHARES' for r in result.cash_movements)==1
    blocked=run(bars=adjusted,dividends=[],actions=[bonus],signals=[signal(),signal(6,('BBB',))])
    assert blocked.summary['status']=='BLOCKED' and 'UNSETTLED_BONUS_SHARES' in blocked.issues[0]['issue']
    assert not any(r['kind']=='BONUS_SHARES' for r in blocked.cash_movements)  # Entire day rolled back.
    settled=run(bars=adjusted,dividends=[],actions=[bonus],signals=[signal(),signal(8,('BBB',))])
    assert settled.summary['status']=='COMPLETE' and settled.summary['final_nav']==5000
    sold=next(t for t in settled.trades if t['side']=='SELL')
    assert sold['session_date']==DAYS[4] and sold['units']==200


@pytest.mark.parametrize('factor,late,delivery', [('1.5',False,False),('NaN',False,False),('2',True,False),('2',False,True)])
def test_unverified_bonus_terms_still_block(factor,late,delivery):
    from tests.test_portfolio import run,DAYS
    from src.services.portfolio import ActionFlag
    action=ActionFlag('AAA',DAYS[2],'BONUS_ISSUE','source',D(factor),stamp(DAYS[2] if late else DAYS[1]),DAYS[1] if delivery else DAYS[4])
    result=run(dividends=[],actions=[action])
    assert result.summary['status']=='BLOCKED' and 'INVALID_BONUS_TERMS' in result.issues[0]['issue']


def test_changed_bonus_evidence_is_rejected_before_parsing(tmp_path):
    from src.providers.datastore import load_reviewed_bonus_issues
    source=tmp_path/'notice.html';source.write_bytes(b'edited')
    review=tmp_path/'review.json'
    review.write_text(json.dumps(dict(bonus_events=[dict(source_path='notice.html',source_sha256='0'*64,
        source_url='https://www.kap.org.tr/tr/Bildirim/1',source_id='1')])) )
    with pytest.raises(ValueError,match='source changed'):
        load_reviewed_bonus_issues(reviews_path=review,archive_root=tmp_path)


@pytest.mark.parametrize('mutation',['none','issuer','ratio','ex_date','delivery','publication','duplicate'])
def test_bonus_review_reparses_original_html_and_rejects_registry_edits(tmp_path,mutation):
    from src.providers.datastore import load_reviewed_bonus_issues
    from src.file_io import digest
    source=tmp_path/'notice.html'
    source.write_text('''<a href="/tr/sirket-bilgileri/ozet/1406-test">BIMAS</a>
    <p>Gönderim Tarihi 13.05.2026 12:03:57</p><table>
    <tr><td>Mevcut Sermaye (TL)</td><td>600.000.000</td></tr>
    <tr><td>Ulaşılacak Sermaye (TL)</td><td>1.200.000.000</td></tr>
    <tr><td>Bedelsiz Pay Alma Hakkı Kullanım Başlangıç Tarihi</td><td>14.05.2026</td></tr>
    <tr><td>SPK Onay Tarihi</td><td>07.05.2026</td></tr>
    <tr><td>Ödeme Tarihi</td><td>18.05.2026</td></tr></table>
    <table><tr><td>BIMAS, TREBIMM00018</td><td>600.000.000</td><td>600.000.000</td>
    <td>100,00000</td><td></td><td></td><td>600.000.000</td><td>100,00000</td>
    <td></td><td>BIMAS, TREBIMM00018</td><td>Hamiline</td></tr></table>''',encoding='utf-8')
    row=dict(company_code='BIMAS',isin='TREBIMM00018',source_path='notice.html',source_sha256=digest(source),
        source_id='1',source_url='https://www.kap.org.tr/tr/Bildirim/1',issuer_profile_id='1406',
        ex_date='2026-05-14',delivery_date='2026-05-18',share_multiplier='2',published_at='2026-05-13T12:03:57+03:00')
    for name,key,value in [('issuer','issuer_profile_id','999'),('ratio','share_multiplier','3'),
                           ('ex_date','ex_date','2026-05-15'),('delivery','delivery_date','2026-05-19'),
                           ('publication','published_at','2026-05-12T12:03:57+03:00')]:
        if mutation==name:row[key]=value
    review=tmp_path/'review.json';review.write_text(json.dumps(dict(bonus_events=[row,row] if mutation=='duplicate' else [row])),encoding='utf-8')
    if mutation!='none':
        with pytest.raises(ValueError):load_reviewed_bonus_issues(reviews_path=review,archive_root=tmp_path)
    else:
        result=load_reviewed_bonus_issues(reviews_path=review,archive_root=tmp_path)
        assert result['BIMAS',date(2026,5,14)]['share_multiplier']==2


@pytest.mark.parametrize('mutation',['policy','return','status','bypass'])
def test_standalone_portfolio_cannot_bypass_frozen_momentum(tmp_path,monkeypatch,mutation):
    from tests.test_strategy_experiments import snapshot_fixture
    from src.services.strategy_experiments import score_saved_batches,write_saved_scores
    from src.services import portfolio_runs
    from src.file_io import read_csv,write_csv
    snapshot,source,_=snapshot_fixture(tmp_path)
    data=inputs(source.batch.company_codes,days=SESSIONS)
    scored=score_saved_batches((source,),strategy_path=VARIANT,momentum_inputs=data)
    folder=tmp_path/'momentum'
    write_saved_scores(folder,batches=(source,),scored=scored,strategy_path=VARIANT,snapshot_folder=snapshot,momentum_inputs=data)
    if mutation=='policy':
        path=folder/'summary.json';saved=json.loads(path.read_text(encoding='utf-8'));saved['momentum']['lookback_sessions']=62
        path.write_text(json.dumps(saved),encoding='utf-8')
    else:
        path=folder/'company_scores.csv';rows=read_csv(path);row=next(r for r in rows if r['selected']=='True')
        if mutation=='return':row['momentum_return']='999'
        elif mutation=='status':row['momentum_status']='MISSING_PRICE'
        else:
            key=row['company_code'],SESSIONS[-1]
            data.prices[key].update(open='90',high='90',low='90',close='90')
            row.update({k:'' if v is None else str(v) for k,v in momentum_decision(row['company_code'],source.batch.as_of,POLICY,data).items()})
        write_csv(path,rows)
    monkeypatch.setattr(portfolio_runs,'load_momentum_inputs',lambda *a,**kw:data)
    request=portfolio_runs.PortfolioRunRequest(tmp_path/'unused_data',folder,tmp_path/'result',VARIANT,
        D(1000),D(0),D(0),D(1),replace(load_run_settings(),selection_rule=None))
    with pytest.raises(ValueError,match='[Mm]omentum'):
        portfolio_runs.run(request,quiet=True)
    assert not request.output.exists()


def test_comparison_cannot_include_unwarmed_months_for_only_one_strategy(tmp_path,monkeypatch):
    from tests.test_strategy_experiments import snapshot_fixture
    from src.services import strategy_experiments
    snapshot,source,_=snapshot_fixture(tmp_path)
    data=inputs(source.batch.company_codes,days=SESSIONS[-20:])
    monkeypatch.setattr(strategy_experiments,'load_momentum_inputs',lambda *a,**kw:data)
    request=strategy_experiments.StrategyComparisonRequest(snapshot,tmp_path/'unused',tmp_path/'result',
        (VARIANT,),D(1000),D(0),D(0),D(1),replace(load_run_settings(),selection_rule=None))
    with pytest.raises(ValueError,match='warm-up'):
        strategy_experiments.compare_strategy_runs(request)
    assert not request.output.exists()

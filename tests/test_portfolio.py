"""Analytical portfolios and accounting invariants; no network or database."""
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D, localcontext
import csv
import hashlib
import json

import pytest

from src.providers.dividends import CashDividendEvent
from src.providers.kap_capital import ISTANBUL
from src.services.portfolio import (
    PortfolioBar, SelectionSignal, ActionFlag, PortfolioSettings, run_portfolio,
)
from src.services.portfolio_policy import load_portfolio_policy

DAYS = tuple(date(2026,1,day) for day in (5,6,7,8,9,12))


def signal(day=5, companies=('AAA',)):
    return SelectionSignal(datetime(2026,1,day,23,59,59,tzinfo=ISTANBUL), companies)


def halt_fixture():
    from src.company_data_rules import reviewed_trading_halts
    days=tuple(date(2026,6,d) for d in (15,16,17,18,19))
    data=[PortfolioBar(c,day,D(10),D(11),D(9),D(10),D(1000),'RAW_TRADED',c+'.E','TEST')
          for day in days for c in ('KONTR','AAA') if not (c=='KONTR' and day.day==17)]
    sig=lambda d,companies:SelectionSignal(datetime(2026,6,d,23,59,59,tzinfo=ISTANBUL),companies)
    kwargs=dict(bars=data,signals=[sig(15,('KONTR',)),sig(16,('AAA',))],dividends=[],actions=[],sessions=days,
        end_date=days[-1],policy=load_portfolio_policy(),settings=PortfolioSettings(initial_cash=D(5000)),
        trading_halts=reviewed_trading_halts(company_codes=('KONTR',)))
    return days,kwargs


def test_confirmed_halt_carries_last_close_and_defers_whole_rebalance():
    days,kwargs=halt_fixture();r=run_portfolio(**kwargs)
    assert r.summary['status']=='COMPLETE'
    assert not [t for t in r.trades if t['session_date']==days[2]]
    carried=next(p for p in r.positions if p['session_date']==days[2] and p['company_code']=='KONTR')
    assert carried['close']==10 and carried['valuation_price_date']==days[1]
    assert carried['valuation_basis']=='LAST_VALID_CLOSE_DURING_CONFIRMED_HALT'
    assert carried['halt_source_id']=='KAP:1617918'
    second=r.rebalances[1]
    assert second['selected']=='AAA' and second['actual_execution_session']==days[3]
    assert second['halt_deferred_dates']=='2026-06-17'
    assert any(t['side']=='SELL' and t['company_code']=='KONTR' and t['session_date']==days[3] for t in r.trades)


def test_halt_rule_is_not_a_global_exchange_holiday():
    days,kwargs=halt_fixture();kwargs['signals']=kwargs['signals'][:1]
    kwargs['signals']=[replace(kwargs['signals'][0],as_of=datetime(2026,6,16,23,59,59,tzinfo=ISTANBUL),companies=('AAA',))]
    r=run_portfolio(**kwargs)
    assert any(t['company_code']=='AAA' and t['session_date']==days[2] for t in r.trades)
    assert r.summary['status']=='COMPLETE'


def test_unreviewed_gap_and_future_halt_notice_still_block():
    days,kwargs=halt_fixture();halt=kwargs['trading_halts'][0]
    kwargs['trading_halts']=()
    r=run_portfolio(**kwargs)
    assert r.summary['status']=='BLOCKED' and 'MISSING_PRICE' in r.issues[0]['issue']
    kwargs['trading_halts']=(replace(halt,available_at=datetime(2026,6,17,18,tzinfo=ISTANBUL)),)
    r=run_portfolio(**kwargs)
    assert r.summary['status']=='BLOCKED' and 'HALT_NOT_KNOWN' in r.issues[0]['issue']


def test_halt_placeholder_is_not_zero_price_or_free_shares():
    days,kwargs=halt_fixture()
    placeholder=PortfolioBar('KONTR',days[2],D(0),D(0),D(0),D(0),D(0),'RAW_TRADED','KONTR.E','PLACEHOLDER',suspended=True)
    kwargs['bars'].append(placeholder)
    r=run_portfolio(**kwargs)
    assert r.summary['status']=='COMPLETE'
    assert all(t['fill_price']>0 and t['session_date']!=days[2] for t in r.trades)
    assert next(p['close'] for p in r.positions if p['company_code']=='KONTR' and p['session_date']==days[2])==10


def test_adjusted_prices_never_enter_cash_share_execution_engine():
    from src.services.portfolio_policy import PortfolioPolicy
    _,kwargs=halt_fixture();kwargs['policy']=PortfolioPolicy('test','EMBEDDED','CORPORATE_ACTION_ADJUSTED')
    with pytest.raises(ValueError,match='Adjusted series'):run_portfolio(**kwargs)


def test_halt_conflicting_positive_quote_is_not_silently_ignored():
    days,kwargs=halt_fixture()
    kwargs['bars'].append(PortfolioBar('KONTR',days[2],D(10),D(11),D(9),D(10),D(1000),'RAW_TRADED','KONTR.E','CONFLICT'))
    r=run_portfolio(**kwargs)
    assert r.summary['status']=='BLOCKED' and 'CONFLICTS_WITH_HALT' in r.issues[0]['issue']


def test_terminal_halt_remains_pending_without_inventing_a_future_trade():
    days,kwargs=halt_fixture();kwargs['end_date']=days[2]
    r=run_portfolio(**kwargs)
    assert r.summary['status']=='COMPLETE' and r.summary['pending_signals']==1
    assert r.rebalances[1]['status']=='DEFERRED_BEYOND_END'
    assert not [t for t in r.trades if t['session_date']>=days[2]]


def bars():
    return [PortfolioBar(c,day,D(10) if day<DAYS[2] or c!='AAA' else D(9),
        D(11),D(8),D(10) if day<DAYS[2] or c!='AAA' else D(9),
        D(100000),'RAW_TRADED',c+'.E','synthetic') for day in DAYS for c in ('AAA','BBB','CCC','DDD','EEE')]


def dividend():
    return CashDividendEvent('AAA','AAA','TRADEMO00011',DAYS[2],DAYS[3],DAYS[4],
        D(1),D('0.85'),D(15),D(1),datetime(2026,1,5,18,tzinfo=ISTANBUL),
        '42','https://www.kap.org.tr/tr/Bildirim/42','synthetic','Peşin')


def run(*, basis='NET', **changes):
    kwargs=dict(bars=bars(),signals=[signal()],dividends=[dividend()],
        actions=[ActionFlag('AAA',DAYS[2],'CASH_DIVIDEND')],sessions=DAYS,end_date=DAYS[-1],
        policy=load_portfolio_policy(),settings=PortfolioSettings(initial_cash=D(5000)))
    if basis=='GROSS':kwargs['policy']=kwargs['policy'].gross_comparison()
    kwargs.update(changes)
    return run_portfolio(**kwargs)


def test_analytical_ex_date_payment_and_tax_drag_without_double_counting():
    net,gross=run(),run(basis='GROSS')
    assert net.summary['status']==gross.summary['status']=='COMPLETE'
    assert net.summary['final_nav']==D(4985)
    assert gross.summary['final_nav']==D(5000)
    assert net.summary['total_return']==D('-0.003')
    assert gross.summary['total_return']==0
    assert net.summary['max_drawdown']==D('-0.003')
    assert len(net.dividends)==1 and net.dividends[0]['entitled_units']==100
    assert net.daily[2]['dividend_receivable']==D(85)
    assert net.daily[3]['cash']==D(4000)
    assert net.daily[4]['cash']==D(4085) and net.daily[4]['dividend_receivable']==0
    assert net.daily[4]['daily_return']==0  # Payment is not a second profit.
    payments=[c for c in net.cash_movements if c['kind']=='DIVIDEND_PAYMENT']
    assert len(payments)==1 and payments[0]['amount']==85


def test_next_session_execution_terminal_signal_and_integer_cash_residue():
    result=run(signals=[signal(),signal(12,('BBB',))])
    assert result.trades[0]['session_date']==DAYS[1]
    assert not any(t['session_date']==DAYS[0] for t in result.trades)
    assert result.summary['executed_rebalances']==1 and result.summary['pending_signals']==1
    assert result.rebalances[-1]['status']=='PENDING_BEYOND_END'
    assert result.positions[-1]['company_code']=='AAA'  # No fictional terminal trade.
    assert all(t['units']==t['units'].to_integral_value() for t in result.trades)


def test_buying_on_ex_date_gets_no_right_and_sale_on_ex_date_keeps_old_right():
    new=run(signals=[signal(6)])
    assert not new.dividends
    old=run(signals=[signal(),signal(6,('BBB',))])
    assert old.dividends[0]['entitled_units']==100 and old.dividends[0]['amount']==85
    assert old.summary['dividends_paid']==85
    assert old.positions[-1]['company_code']=='BBB'


def test_payment_day_open_cannot_spend_cash_and_following_rebalance_can():
    result=run(signals=[signal(),signal(8),signal(9)])
    quantities={p['session_date']:p['units'] for p in result.positions if p['company_code']=='AAA'}
    assert quantities[DAYS[4]]==108  # 4900 investable, not 4985 NAV.
    assert quantities[DAYS[5]]==110
    assert result.dividends[0]['entitled_units']==100  # Extra purchases get no old right.


def test_weekend_payment_is_spendable_before_next_session_and_preserves_effective_date():
    result=run(dividends=[replace(dividend(),payment_date=date(2026,1,10))],signals=[signal(),signal(9)])
    last=next(p for p in result.positions if p['company_code']=='AAA' and p['session_date']==DAYS[-1])
    assert last['units']==110
    payment=next(c for c in result.cash_movements if c['kind']=='DIVIDEND_PAYMENT')
    assert payment['effective_date']==date(2026,1,10) and payment['phase']=='BEFORE_OPEN'
    assert payment['session_date']==DAYS[-1]


def test_unpaid_right_is_in_terminal_nav_without_force_selling():
    result=run(end_date=DAYS[3])
    assert result.summary['final_nav']==4985
    assert result.summary['final_cash']==4000
    assert result.summary['final_dividend_receivable']==85
    assert result.summary['dividends_paid']==0
    assert not any(t['side']=='SELL' for t in result.trades)


def test_no_event_net_and_gross_are_identical_and_fewer_than_five_reserves_cash():
    net,gross=run(dividends=[],actions=[]),run(basis='GROSS',dividends=[],actions=[])
    assert net.daily==gross.daily and net.trades==gross.trades
    assert net.daily[1]['stock_value']==1000 and net.daily[1]['cash']==4000
    empty=run(signals=[signal(companies=())],dividends=[],actions=[])
    assert empty.summary['final_nav']==5000 and not empty.trades


def test_equal_five_slots_and_no_churn_on_unchanged_flat_portfolio():
    flat=[replace(b,open=D(10),close=D(10)) for b in bars()]
    result=run(bars=flat,signals=[signal(companies=('EEE','DDD','CCC','BBB','AAA')),
                                signal(8,('EEE','DDD','CCC','BBB','AAA'))],dividends=[],actions=[])
    assert result.summary['trades']==5
    assert result.summary['executed_rebalances']==2 and result.summary['final_cash']==0
    assert {p['nav_weight'] for p in result.positions if p['session_date']==DAYS[-1]}=={D('0.2')}


def test_exact_cost_math_and_cash_funding_with_round_lots():
    flat=[replace(b,open=D(10),close=D(10)) for b in bars()]
    result=run(bars=flat,dividends=[],actions=[],settings=PortfolioSettings(
        initial_cash=D(1000),commission_bps=D(100),slippage_bps=D(100)))
    assert result.trades[0]['units']==19
    assert result.trades[0]['fill_price']==D('10.1')
    assert result.summary['commissions']==D('1.919')
    assert result.summary['slippage_cost']==D('1.9')
    assert result.summary['final_nav']==D('996.181')
    assert all(row['cash']>=0 for row in result.daily)


def test_costly_rotation_sells_first_without_borrowing_and_accounts_for_both_sides():
    result=run(signals=[signal(companies=('AAA','BBB','CCC','DDD','EEE')),signal(8,('BBB',))],
        settings=PortfolioSettings(initial_cash=D(5000),commission_bps=D(20),slippage_bps=D(10)))
    assert result.summary['status']=='COMPLETE'
    assert all(row['cash']>=0 for row in result.daily)
    rotated=[t['side'] for t in result.trades if t['session_date']==DAYS[4]]
    assert rotated==sorted(rotated,key=lambda s:0 if s=='SELL' else 1)
    assert result.summary['commissions']>0 and result.summary['slippage_cost']>0


@pytest.mark.parametrize('change',['missing_price','adjusted','zero_volume','suspended','invalid_ohlc',
                                  'missing_dividend','bonus','future_dividend','wrong_class','bad_net'])
def test_affected_data_gap_blocks_metrics_and_rolls_back_whole_day(change):
    kwargs={}
    if change in {'missing_price','adjusted','zero_volume','suspended','invalid_ohlc'}:
        modified=[]
        for b in bars():
            if b.company_code=='AAA' and b.session_date==DAYS[2]:
                if change=='missing_price':continue
                if change=='adjusted':b=replace(b,price_basis='TOTAL_RETURN_ADJUSTED')
                if change=='zero_volume':b=replace(b,traded_volume=D(0))
                if change=='suspended':b=replace(b,suspended=True)
                if change=='invalid_ohlc':b=replace(b,close=D('NaN'))
            modified.append(b)
        kwargs['bars']=modified
    if change=='missing_dividend':kwargs['dividends']=[]
    if change=='bonus':kwargs['actions']=[ActionFlag('AAA',DAYS[2],'BONUS_ISSUE')]
    if change=='future_dividend':kwargs['dividends']=[replace(dividend(),available_at=datetime(2026,1,8,tzinfo=ISTANBUL))]
    if change=='wrong_class':kwargs['dividends']=[replace(dividend(),security_code='OTHER')]
    if change=='bad_net':kwargs['dividends']=[replace(dividend(),net_per_unit=D(2))]
    # A rebalance on the failing date must not partially sell the old position.
    result=run(signals=[signal(),signal(6,('BBB',))],**kwargs)
    assert result.summary['status']=='BLOCKED'
    assert result.summary['final_nav'] is None and result.summary['total_return'] is None
    assert len(result.daily)==2 and result.issues[0]['session_date']==DAYS[2]
    assert len(result.trades)==1 and not result.dividends
    assert result.rebalances[1]['status']=='BLOCKED'


def test_unheld_unreviewed_action_does_not_change_actual_selections_or_block_returns():
    result=run(actions=[ActionFlag('BBB',DAYS[2],'BONUS_ISSUE'),ActionFlag('AAA',DAYS[2],'CASH_DIVIDEND')])
    assert result.summary['status']=='COMPLETE' and result.summary['final_nav']==4985


def test_rebalance_cannot_use_same_day_closing_price_or_future_price():
    changed=[replace(b,close=D(11)) if b.session_date==DAYS[1] else b for b in bars()]
    original,altered=run(),run(bars=changed)
    assert original.trades==altered.trades
    assert original.daily[1]['nav']!=altered.daily[1]['nav']
    assert original.daily[0]==altered.daily[0]


@pytest.mark.parametrize('field,value',[('initial_cash',D(0)),('initial_cash',D('NaN')),
    ('commission_bps',D(-1)),('slippage_bps',D(10000)),('lot_size',D(0)),('slots',4)])
def test_invalid_engine_settings_fail_before_trading(field,value):
    with pytest.raises(ValueError):PortfolioSettings(**{field:value})


@pytest.mark.parametrize('kind',['duplicate_bar','duplicate_event','naive_signal','mixed_naive_signal','six_companies','duplicate_signal','duplicate_session'])
def test_duplicate_or_ambiguous_input_is_rejected(kind):
    kwargs={}
    if kind=='duplicate_bar':kwargs['bars']=bars()+[bars()[0]]
    if kind=='duplicate_event':kwargs['dividends']=[dividend(),dividend()]
    if kind=='naive_signal':kwargs['signals']=[replace(signal(),as_of=datetime(2026,1,5))]
    if kind=='mixed_naive_signal':kwargs['signals']=[signal(),replace(signal(6),as_of=datetime(2026,1,6))]
    if kind=='six_companies':kwargs['signals']=[signal(companies=('A','B','C','D','E','F'))]
    if kind=='duplicate_signal':kwargs['signals']=[signal(),signal()]
    if kind=='duplicate_session':kwargs['sessions']=DAYS+(DAYS[-1],)
    with pytest.raises(ValueError):run(**kwargs)


def test_cash_share_nav_monthly_and_drawdown_reconcile_independently():
    result=run(signals=[signal(),signal(8,('BBB',))],
        settings=PortfolioSettings(initial_cash=D(5000),commission_bps=D(10),slippage_bps=D(5)))
    with localcontext() as context:
        context.prec=40
        cash=D(5000);running_peak=D(5000);chained=D(1)
        for row in result.daily:
            cash+=sum((r['amount'] for r in result.cash_movements if r['session_date']==row['session_date']),D(0))
            stocks=sum((p['units']*p['close'] for p in result.positions if p['session_date']==row['session_date']),D(0))
            assert abs(cash-row['cash'])<D('1e-30')
            assert abs(stocks+cash+row['dividend_receivable']-row['nav'])<D('1e-30')
            running_peak=max(running_peak,row['nav'])
            assert row['drawdown']==row['nav']/running_peak-1
            chained*=1+row['daily_return']
        assert abs(chained-1-result.summary['total_return'])<D('1e-30')
        assert result.monthly[0]['monthly_return']==result.summary['total_return']


def frozen_fixture(tmp_path):
    from src.services.research_scoring import DEFAULT_STRATEGY,load_research_strategy
    strategy,weights,digest=load_research_strategy()
    (tmp_path/'strategy.toml').write_bytes(DEFAULT_STRATEGY.read_bytes())
    companies=['AAA','BBB','CCC','DDD','EEE','FFF']
    stamp=signal().as_of.isoformat()
    fields=['company_code','as_of','strategy_sha256','status','score','rank','selected']
    rows=[dict(zip(fields,[c,stamp,digest,'RESEARCH_ELIGIBLE',str(100-i),str(i+1),'True' if i<5 else 'False'])) for i,c in enumerate(companies)]
    for name,content in [('company_scores.csv',rows),('selected_candidates.csv',rows[:5])]:
        with (tmp_path/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(content)
    summary=dict(strategy_sha256=digest,weights={k:str(v) for k,v in weights.items()},filters=strategy['filters'],
        selection_universe=companies,months=[dict(as_of=stamp,selected=companies[:5])])
    (tmp_path/'summary.json').write_text(json.dumps(summary))


@pytest.mark.parametrize('mutation',['none','strategy','selection_order','scores','weights'])
def test_saved_first_five_and_ratio_weights_cannot_be_silently_changed(tmp_path,mutation):
    from scripts.run_portfolio import load_frozen_signals
    frozen_fixture(tmp_path)
    if mutation=='strategy':(tmp_path/'strategy.toml').write_bytes(b'changed')
    if mutation=='selection_order':
        path=tmp_path/'selected_candidates.csv';text=path.read_text();path.write_text(text.replace('AAA','TEMP').replace('BBB','AAA').replace('TEMP','BBB'))
    if mutation=='scores':
        path=tmp_path/'company_scores.csv';path.write_text(path.read_text().replace(',100,',',1,'))
    if mutation=='weights':
        path=tmp_path/'summary.json';data=json.loads(path.read_text());data['weights']['RETURN_ON_EQUITY']='0.5';path.write_text(json.dumps(data))
    if mutation=='none':
        signals,_=load_frozen_signals(tmp_path)
        assert signals[0].companies==('AAA','BBB','CCC','DDD','EEE')
    else:
        with pytest.raises(ValueError):load_frozen_signals(tmp_path)

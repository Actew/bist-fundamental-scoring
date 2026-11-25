"""Month-end knowledge times, holiday openings and snapshot calendar gates."""
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal as D

import pytest

from src.market_sessions import ISTANBUL, expected_sessions, selection_cutoffs
from src.run_settings import DEFAULT_RUN_SETTINGS, load_run_settings
from src.services.portfolio import PortfolioBar, PortfolioSettings, SelectionSignal, run_portfolio
from src.services.portfolio_policy import load_portfolio_policy


def test_reviewed_month_ends_include_weekends_holidays_and_half_day():
    settings=load_run_settings()
    stamps=settings.cutoffs()
    assert [str(s.date()) for s in stamps]==[
        '2025-10-31','2025-11-28','2025-12-31','2026-01-30',
        '2026-02-27','2026-03-31','2026-04-30','2026-05-26',
        '2026-06-30','2026-07-31','2026-08-31','2026-09-30']
    assert all(s.time().isoformat()=='23:59:59' and s.utcoffset()==timedelta(hours=3) for s in stamps)
    assert settings.cutoffs(as_of=date(2026,5,26))==(stamps[7],)


@pytest.mark.parametrize('day',['2026-10-23','2026-05-29','2025-11-30'])
def test_partial_month_or_closed_day_cannot_become_a_signal(day):
    with pytest.raises(ValueError,match='cutoff'):
        load_run_settings().cutoffs(as_of=date.fromisoformat(day))


def test_shortened_period_does_not_move_selection_to_last_available_bar():
    assert selection_cutoffs(date(2026,5,1),date(2026,5,25))==()
    assert len(selection_cutoffs(date(2026,5,1),date(2026,5,26)))==1
    assert selection_cutoffs(date(2026,9,1),date(2026,9,29))==()


@pytest.mark.parametrize('rule',['week_end',[],True])
def test_invalid_selection_configuration_is_rejected(tmp_path,rule):
    import json
    text=DEFAULT_RUN_SETTINGS.read_text(encoding='utf-8').replace('rule = "month_end"','rule = '+json.dumps(rule))
    path=tmp_path/'run.toml';path.write_text(text,encoding='utf-8')
    with pytest.raises(ValueError,match='selection'):
        load_run_settings(path)


def test_saved_snapshot_requires_exact_calendar_and_knowledge_time():
    settings=load_run_settings();stamps=settings.cutoffs()
    settings.require_selection_calendar(stamps,declared_rule='month_end')
    for wrong in (stamps[:-1],tuple(s.replace(hour=16) for s in stamps),
                  replace(settings,selection_rule='day_23').cutoffs()):
        with pytest.raises(ValueError,match='calendar'):
            settings.require_selection_calendar(wrong)
    with pytest.raises(ValueError,match='calendar'):
        settings.require_selection_calendar(stamps,declared_rule='day_23')


@pytest.mark.parametrize('signal_day,opening',[
    ('2025-10-31','2025-11-03'),('2025-11-28','2025-12-01'),
    ('2025-12-31','2026-01-02'),('2026-04-30','2026-05-04'),
    ('2026-05-26','2026-06-01'),('2026-09-30','2026-10-01')])
def test_actual_portfolio_executes_at_next_reviewed_open_not_signal_close(signal_day,opening):
    start,end=map(date.fromisoformat,(signal_day,opening))
    sessions=expected_sessions(start,end)
    # The signal close, following open and following close deliberately differ.
    bars=[PortfolioBar('AAA',day,D(10) if day==start else D(20),D(31),D(9),
                      D(30),D(10000),'RAW_TRADED','AAA.E') for day in sessions]
    stamp=datetime.combine(start,datetime.max.time().replace(microsecond=0),tzinfo=ISTANBUL)
    result=run_portfolio(bars=bars,signals=[SelectionSignal(stamp,('AAA',))],
        dividends=[],actions=[],sessions=sessions,end_date=end,policy=load_portfolio_policy(),
        settings=PortfolioSettings(initial_cash=D(1000)))
    assert result.summary['status']=='COMPLETE'
    assert result.rebalances[0]['next_session']==end
    assert len(result.trades)==1 and result.trades[0]['session_date']==end
    assert result.trades[0]['units']==10  # One fifth of 1,000 at the next open of 20.
    assert result.daily[0]['nav']==D(1000)  # Cash throughout the selection session.


def test_month_end_input_filter_includes_evening_reports_but_excludes_next_day_and_future_snapshot():
    from types import SimpleNamespace as Row
    from src.providers.database_ratios import DatabaseRatioInputs,filter_database_ratio_inputs
    stamp=load_run_settings().cutoffs(as_of=date(2026,5,26))[0]
    def report(published):
        from src.providers.data import FinancialReportData
        return FinancialReportData('AAA',2026,'Q1',date(2026,3,31),1,published,published,
            True,'TRY',1,'TEST','fixture',None,())
    evening=report(stamp.replace(hour=22))
    tomorrow=report(stamp+timedelta(seconds=1))
    old=Row(company_code='AAA',snapshot_date=date(2026,4,30),available_at=None,published_at=None)
    future=Row(company_code='AAA',snapshot_date=date(2026,5,31),available_at=None,published_at=None)
    data=DatabaseRatioInputs((evening,tomorrow),(old,future),())
    filtered=filter_database_ratio_inputs(data,company_codes=('AAA',),as_of=stamp)
    assert filtered.reports==(evening,) and filtered.valuations==(old,)


def test_month_end_comparison_rejects_legacy_snapshot_before_output_or_trading(tmp_path):
    from src.services.strategy_experiments import StrategyComparisonRequest,compare_strategy_runs
    from tests.test_strategy_experiments import snapshot_fixture
    snapshot,_,_=snapshot_fixture(tmp_path)
    output=tmp_path/'comparison'
    def forbidden(*a,**kw):
        pytest.fail('Wrong-calendar snapshot reached portfolio engine')
    with pytest.raises(ValueError,match='calendar'):
        compare_strategy_runs(StrategyComparisonRequest(snapshot,tmp_path/'data',output,(),
            D(1000),D(0),D(0),D(1),load_run_settings()),portfolio_runner=forbidden)
    assert not output.exists()

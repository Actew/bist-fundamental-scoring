"""Daily long-only portfolio accounting over existing, immutable selections."""
from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, ROUND_FLOOR, localcontext

from src.providers.dividends import CashDividendEvent
from src.providers.kap_capital import ISTANBUL
from src.services.portfolio_policy import PortfolioPolicy, dividend_cash_per_unit
from src.company_data_rules import TradingHalt

ZERO = Decimal(0)
ONE = Decimal(1)


class PortfolioDataGap(ValueError):
    """An affected holding cannot be valued or traded without invented inputs."""


@dataclass(frozen=True)
class PortfolioBar:
    company_code: str
    session_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    traded_volume: Decimal
    price_basis: str
    instrument_code: str
    source_id: str = ""
    currency: str = "TRY"
    suspended: bool = False


@dataclass(frozen=True)
class SelectionSignal:
    as_of: datetime
    companies: tuple[str, ...]  # Existing ranked order; never ranked here.


@dataclass(frozen=True)
class ActionFlag:
    company_code: str
    ex_date: date
    kind: str
    source_id: str = ""
    share_multiplier: Decimal | None = None
    available_at: datetime | None = None
    delivery_date: date | None = None


@dataclass(frozen=True)
class PortfolioSettings:
    initial_cash: Decimal = Decimal("1000000")
    commission_bps: Decimal = ZERO
    slippage_bps: Decimal = ZERO
    lot_size: Decimal = ONE
    slots: int = 5

    def __post_init__(self):
        values = (self.initial_cash, self.commission_bps, self.slippage_bps, self.lot_size)
        if any(not isinstance(v, Decimal) or not v.is_finite() for v in values):
            raise ValueError("Finite Decimal portfolio settings required")
        if (self.initial_cash <= 0 or self.lot_size <= 0 or self.slots != 5
            or not ZERO <= self.commission_bps < 10000 or not ZERO <= self.slippage_bps < 10000):
            raise ValueError("Invalid portfolio cash, costs, lot size or five-slot allocation")


@dataclass(frozen=True)
class PortfolioResult:
    summary: dict
    daily: tuple[dict, ...]
    trades: tuple[dict, ...]
    positions: tuple[dict, ...]
    dividends: tuple[dict, ...]
    cash_movements: tuple[dict, ...]
    rebalances: tuple[dict, ...]
    monthly: tuple[dict, ...]
    issues: tuple[dict, ...]


def _checked_bar(prices, company, day):
    bar = prices.get((company, day))
    if bar is None:
        raise PortfolioDataGap(f"MISSING_PRICE:{company}:{day}")
    if bar.price_basis != "RAW_TRADED" or bar.currency != "TRY":
        raise PortfolioDataGap(f"UNREVIEWED_PRICE_BASIS_OR_CURRENCY:{company}:{day}")
    ohlc = (bar.open, bar.high, bar.low, bar.close)
    if (any(not v.is_finite() or v <= 0 for v in ohlc)
        or bar.low > min(ohlc) or bar.high < max(ohlc)
        or not bar.traded_volume.is_finite() or bar.traded_volume <= 0 or bar.suspended):
        raise PortfolioDataGap(f"INVALID_OR_UNTRADEABLE_BAR:{company}:{day}")
    return bar


def _rebalance_targets(cash, holdings, bars, selected, settings):
    """Largest affordable equal-slot budget, integer lots, sells before buys.

    Pending dividend receivables are deliberately absent from this budget.
    Cash flow is monotone in the common budget; all orders are planned together
    so alphabetical order cannot allocate extra money to the first purchase.
    """
    fee, slip = settings.commission_bps / 10000, settings.slippage_bps / 10000
    equity = cash + sum((units * bars[c].open for c, units in holdings.items()), ZERO)

    def plan(budget):
        targets = {c: (budget / settings.slots / (bars[c].open * (1 + slip))
                       / settings.lot_size).to_integral_value(rounding=ROUND_FLOOR)
                       * settings.lot_size for c in selected}
        remaining = cash
        for company in sorted(set(holdings) | set(targets)):
            change = targets.get(company, ZERO) - holdings.get(company, ZERO)
            if change > 0:
                remaining -= change * bars[company].open * (1 + slip) * (1 + fee)
            elif change < 0:
                remaining += -change * bars[company].open * (1 - slip) * (1 - fee)
        return targets, remaining

    targets, remaining = plan(equity)
    if remaining >= 0:
        return targets
    low, high = ZERO, equity
    targets, remaining = plan(low)
    for _ in range(100):
        middle = (low + high) / 2
        if middle == low or middle == high:
            break
        candidate, balance = plan(middle)
        if balance >= 0:
            low, targets = middle, candidate
        else:
            high = middle
    return targets


def run_portfolio(*, bars, signals, dividends, actions, sessions, end_date,
                  policy: PortfolioPolicy, settings=None, trading_halts=()):
    """No scoring here. Preserve selected names; missing slots remain in cash.

    Uses raw opening-price fills and daily closing NAV. Dividend rights are
    snapshotted before ex-date orders; payment moves a receivable to cash once.
    An input gap rolls back the whole day and suppresses full-run performance.
    """
    with localcontext() as context:
        context.prec = 40
        return _run_portfolio(bars=bars, signals=signals, dividends=dividends, actions=actions,
                              sessions=sessions, end_date=end_date, policy=policy,
                              settings=settings or PortfolioSettings(),trading_halts=trading_halts)


def _run_portfolio(*, bars, signals, dividends, actions, sessions, end_date, policy, settings,trading_halts):
    if policy.required_price_basis!='RAW_TRADED':
        raise ValueError('Adjusted series use adjusted_interval_return, not raw share/lot execution')
    sessions, signals = tuple(sessions), tuple(signals)
    if not sessions or tuple(sorted(set(sessions))) != sessions or end_date not in sessions:
        raise ValueError("Unique ordered reviewed sessions and an observed terminal session required")
    days = tuple(d for d in sessions if d <= end_date)
    halt_lookup={}
    for halt in trading_halts:
        if not isinstance(halt,TradingHalt):raise ValueError('Reviewed TradingHalt records required')
        key=halt.company_code,halt.session_date
        if (key in halt_lookup or not halt.source_id
            or halt.available_at.tzinfo is None or halt.available_at.date()>halt.session_date):
            raise ValueError('Invalid or duplicate reviewed security halt')
        halt_lookup[key]=halt
    prices = {}
    for bar in bars:
        key = bar.company_code, bar.session_date
        if key in prices:
            raise ValueError("Duplicate portfolio price key")
        prices[key] = bar
    schedule, rebalance_rows = {}, []
    if any(signal.as_of.tzinfo is None for signal in signals):
        raise ValueError("Aware signal timestamps required")
    if tuple(sorted(s.as_of for s in signals)) != tuple(s.as_of for s in signals):
        raise ValueError("Signals must be in knowledge-time order")
    seen_signals = set()
    for signal in signals:
        if signal.as_of.tzinfo is None or signal.as_of in seen_signals:
            raise ValueError("Unique aware signal timestamps required")
        seen_signals.add(signal.as_of)
        local = signal.as_of.astimezone(ISTANBUL)
        if local.date() < days[0] or local.date() > end_date:
            raise ValueError("Signal is outside simulation horizon")
        if len(signal.companies) > settings.slots or len(set(signal.companies)) != len(signal.companies):
            raise ValueError("Selection must contain zero to five distinct companies")
        next_index = bisect_right(sessions, local.date())
        entry = sessions[next_index] if next_index < len(sessions) else None
        row = dict(as_of=signal.as_of.isoformat(), next_session=entry or "",
                   selected="|".join(signal.companies),
                   status="PENDING_BEYOND_END" if entry is None or entry > end_date else "SCHEDULED")
        rebalance_rows.append(row)
        if entry is not None and entry <= end_date:
            if entry in schedule:
                raise ValueError("More than one selection targets the same opening")
            schedule[entry] = signal, row
    event_by_key, events_on_day = {}, defaultdict(list)
    for event in dividends:
        key = event.company_code, event.ex_date
        if key in event_by_key:
            raise ValueError("Duplicate reviewed cash-dividend event")
        event_by_key[key] = event
        events_on_day[event.ex_date].append(event)
    actions_on_day = defaultdict(list)
    for action in actions:
        actions_on_day[action.ex_date].append(action)
    cash, holdings, claims = settings.initial_cash, {}, []
    locked_units={}
    daily, trades, positions, cash_rows, issues = [], [], [], [], []
    previous_nav = peak = settings.initial_cash
    fee_rate, slip = settings.commission_bps / 10000, settings.slippage_bps / 10000

    def settle(day, before_open):
        nonlocal cash
        for claim in claims:
            due = claim['payment_date'] < day if before_open else claim['payment_date'] <= day
            if not claim['paid'] and due:
                cash += claim['amount']
                claim['paid'] = True
                claim['cash_booked_session'] = day
                cash_rows.append(dict(session_date=day, effective_date=claim['payment_date'],
                    phase="BEFORE_OPEN" if before_open else "AFTER_CLOSE", kind="DIVIDEND_PAYMENT",
                    company_code=claim['company_code'], event_id=claim['event_id'], amount=claim['amount']))

    for day in days:
        snapshot = cash, holdings.copy(), [c.copy() for c in claims], len(trades), len(cash_rows),locked_units.copy()
        try:
            locked_units={c:v for c,v in locked_units.items() if v[1]>day}
            selected = schedule[day][0].companies if day in schedule else ()
            needed = set(holdings) | set(selected)
            halted={c for c in needed if (c,day) in halt_lookup}
            day_bars={};valuation_dates={}
            for company in needed:
                if company not in halted:
                    day_bars[company]=_checked_bar(prices,company,day)
                    continue
                halt=halt_lookup[company,day]
                if halt.available_at>=datetime.combine(day,time.min,ISTANBUL):
                    raise PortfolioDataGap(f'HALT_NOT_KNOWN_BEFORE_SESSION:{company}:{day}')
                bar=prices.get((company,day))
                if bar is not None and (bar.price_basis!='RAW_TRADED' or bar.currency!='TRY'):
                    raise PortfolioDataGap(f'UNREVIEWED_HALT_PRICE_BASIS_OR_CURRENCY:{company}:{day}')
                if bar is not None and any(not isinstance(v,Decimal) or not v.is_finite()
                                           for v in (bar.open,bar.high,bar.low,bar.close,bar.traded_volume)):
                    raise PortfolioDataGap(f'INVALID_HALT_PLACEHOLDER:{company}:{day}')
                if bar is not None and (bar.traded_volume>0 or any(v>0 for v in (bar.open,bar.high,bar.low,bar.close))):
                    raise PortfolioDataGap(f'TRADED_PRICE_CONFLICTS_WITH_HALT:{company}:{day}')
                if company in holdings:
                    prior=max((d for c,d in prices if c==company and d<day),default=None)
                    if prior is None:raise PortfolioDataGap(f'NO_LAST_VALID_CLOSE_FOR_HALT:{company}:{day}')
                    # Earlier halt placeholders are not executable prices either.
                    while prior is not None and (company,prior) in halt_lookup:
                        prior=max((d for c,d in prices if c==company and d<prior),default=None)
                    if prior is None:raise PortfolioDataGap(f'NO_LAST_VALID_CLOSE_FOR_HALT:{company}:{day}')
                    day_bars[company]=_checked_bar(prices,company,prior)
                    valuation_dates[company]=prior
            # Validate actions against the position before today's opening.
            applied_bonus=set()
            for action in actions_on_day[day]:
                if holdings.get(action.company_code, ZERO) <= 0:
                    continue
                if action.company_code in halted:
                    raise PortfolioDataGap(f'ACTION_DURING_SECURITY_HALT_REQUIRES_REVIEW:{action.company_code}:{day}')
                if action.kind=='BONUS_ISSUE' and action.share_multiplier is not None:
                    factor=action.share_multiplier
                    if (not factor.is_finite() or factor<=1 or factor!=factor.to_integral_value()
                        or action.available_at is None or action.available_at.tzinfo is None
                        or action.available_at>=datetime.combine(day,time.min,ISTANBUL)
                        or action.delivery_date is None or action.delivery_date<day
                        or action.company_code in applied_bonus or action.company_code in locked_units):
                        raise PortfolioDataGap(f'INVALID_BONUS_TERMS:{action.company_code}:{day}')
                    added=holdings[action.company_code]*(factor-1)
                    holdings[action.company_code]+=added
                    if action.delivery_date>day:
                        locked_units[action.company_code]=(added,action.delivery_date)
                    applied_bonus.add(action.company_code)
                    cash_rows.append(dict(session_date=day,effective_date=day,phase='BEFORE_OPEN',
                        kind='BONUS_SHARES',company_code=action.company_code,event_id=action.source_id,amount=ZERO))
                    continue
                if action.kind != "CASH_DIVIDEND":
                    raise PortfolioDataGap(f"UNSUPPORTED_HELD_ACTION:{action.company_code}:{day}:{action.kind}")
                if (action.company_code, day) not in event_by_key:
                    raise PortfolioDataGap(f"MISSING_HELD_DIVIDEND:{action.company_code}:{day}")
            for event in events_on_day[day]:
                units = holdings.get(event.company_code, ZERO)
                if units <= 0:
                    continue
                if event.company_code in halted:
                    raise PortfolioDataGap(f'DIVIDEND_DURING_SECURITY_HALT_REQUIRES_REVIEW:{event.company_code}:{day}')
                bar = day_bars[event.company_code]
                if (event.available_at.tzinfo is None
                    or event.available_at > datetime.combine(day, time.max, ISTANBUL)
                    or not event.ex_date < event.record_date <= event.payment_date
                    or bar.instrument_code != event.security_code + '.E'):
                    raise PortfolioDataGap(f"INVALID_DIVIDEND_IDENTITY_OR_TIMING:{event.company_code}:{day}")
                try:
                    amount = units * dividend_cash_per_unit(event, policy, price_basis=bar.price_basis)
                except ValueError as error:
                    raise PortfolioDataGap(f"INVALID_DIVIDEND_TERMS:{event.company_code}:{day}") from error
                claims.append(dict(company_code=event.company_code, security_code=event.security_code,
                    event_id=event.source_id, ex_date=event.ex_date, record_date=event.record_date,
                    payment_date=event.payment_date, available_at=event.available_at.isoformat(),
                    entitled_units=units, cash_per_unit=amount / units, amount=amount, paid=False,
                    cash_booked_session="", source_url=event.source_url, source_sha256=event.source_sha256))
            settle(day, before_open=True)
            if day in schedule and halted:
                entry_index=bisect_right(sessions,day)
                next_day=sessions[entry_index] if entry_index<len(sessions) else None
                row=schedule[day][1]
                row['halt_deferred_dates']=('|'.join(filter(None,(row.get('halt_deferred_dates',''),str(day)))))
                row['actual_execution_session']=''
                if next_day is None or next_day>end_date:
                    row['status']='DEFERRED_BEYOND_END'
                elif next_day in schedule:
                    raise PortfolioDataGap(f'OVERLAPPING_REBALANCE_AFTER_HALT:{day}')
                else:
                    row['status']='DEFERRED_SECURITY_HALT'
                    schedule[next_day]=schedule[day]
            elif day in schedule:
                targets = _rebalance_targets(cash, holdings, day_bars, selected, settings)
                changes = {c: targets.get(c, ZERO) - holdings.get(c, ZERO)
                           for c in set(holdings) | set(targets)}
                for side in ("SELL", "BUY"):
                    for company in sorted(changes):
                        change = changes[company]
                        if (side == "SELL" and change >= 0) or (side == "BUY" and change <= 0):
                            continue
                        units = abs(change)
                        if side=='SELL' and units>holdings.get(company,ZERO)-locked_units.get(company,(ZERO,day))[0]:
                            raise PortfolioDataGap(f'UNSETTLED_BONUS_SHARES:{company}:{day}')
                        fill = day_bars[company].open * (1 - slip if side == "SELL" else 1 + slip)
                        notional, commission = units * fill, units * fill * fee_rate
                        movement = notional - commission if side == "SELL" else -notional - commission
                        cash += movement
                        holdings[company] = holdings.get(company, ZERO) + change
                        trades.append(dict(session_date=day, as_of=schedule[day][0].as_of.isoformat(),
                            company_code=company, instrument_code=day_bars[company].instrument_code,
                            side=side, units=units, raw_open=day_bars[company].open, fill_price=fill,
                            notional=notional, commission=commission,
                            slippage_cost=units * abs(fill - day_bars[company].open), cash_change=movement,
                            source_id=day_bars[company].source_id))
                        cash_rows.append(dict(session_date=day, effective_date=day, phase="OPEN",
                            kind=side, company_code=company, event_id="", amount=movement))
                holdings = {c: units for c, units in holdings.items() if units > 0}
                if cash < 0:
                    raise PortfolioDataGap(f"UNFUNDED_REBALANCE:{day}")
                schedule[day][1]['status'] = "EXECUTED"
                if 'halt_deferred_dates' in schedule[day][1]:
                    schedule[day][1]['actual_execution_session']=day
            settle(day, before_open=False)
            stock_value = sum((units * day_bars[c].close for c, units in holdings.items()), ZERO)
            receivable = sum((c['amount'] for c in claims if not c['paid']), ZERO)
            nav = stock_value + cash + receivable
            if nav <= 0:
                raise PortfolioDataGap(f"NONPOSITIVE_NAV:{day}")
            peak = max(peak, nav)
            daily.append(dict(session_date=day, stock_value=stock_value, cash=cash,
                dividend_receivable=receivable, nav=nav, daily_return=nav / previous_nav - ONE,
                cumulative_return=nav / settings.initial_cash - ONE, drawdown=nav / peak - ONE))
            for company, units in sorted(holdings.items()):
                position=dict(session_date=day, company_code=company, units=units,
                    close=day_bars[company].close, market_value=units * day_bars[company].close,
                    nav_weight=units * day_bars[company].close / nav)
                if company in valuation_dates:
                    position.update(valuation_basis='LAST_VALID_CLOSE_DURING_CONFIRMED_HALT',
                        valuation_price_date=valuation_dates[company],halt_source_id=halt_lookup[company,day].source_id)
                positions.append(position)
            previous_nav = nav
        except PortfolioDataGap as error:
            cash, holdings, claims, trade_len, cash_len,locked_units = snapshot
            del trades[trade_len:]
            del cash_rows[cash_len:]
            if day in schedule:
                schedule[day][1]['status'] = "BLOCKED"
            issues.append(dict(session_date=day, issue=str(error)))
            break
    if issues:
        for row in rebalance_rows:
            if row['status'] == "SCHEDULED":
                row['status'] = "NOT_RUN_AFTER_GAP"
    monthly, last_by_month = [], {}
    for row in daily:
        last_by_month[row['session_date'].strftime('%Y-%m')] = row
    month_start_nav = settings.initial_cash
    for month, row in last_by_month.items():
        monthly.append(dict(month=month, end_date=row['session_date'], opening_nav=month_start_nav,
            closing_nav=row['nav'], monthly_return=row['nav'] / month_start_nav - ONE,
            period_status="PARTIAL_BEFORE_GAP" if issues and month == issues[0]['session_date'].strftime('%Y-%m') else "OBSERVED"))
        month_start_nav = row['nav']
    complete = not issues and len(daily) == len(days)
    if any('valuation_basis' in row for row in positions):
        for row in positions:
            row.setdefault('valuation_basis','OBSERVED_CLOSE');row.setdefault('valuation_price_date',row['session_date']);row.setdefault('halt_source_id','')
    if any('halt_deferred_dates' in row for row in rebalance_rows):
        for row in rebalance_rows:
            row.setdefault('halt_deferred_dates','');row.setdefault('actual_execution_session','')
    summary = dict(status="COMPLETE" if complete else "BLOCKED", dividend_basis=policy.dividend_basis,
        policy_version=policy.version, start_date=days[0], end_date=end_date, initial_cash=settings.initial_cash,
        terminal_policy="MARK_TO_MARKET_NO_FORCED_LIQUIDATION", allocation="FIVE_EQUAL_INVESTABLE_CAPITAL_SLOTS",
        quantity_basis="QUOTED_NOMINAL_UNITS", lot_size=settings.lot_size,
        commission_bps=settings.commission_bps, slippage_bps=settings.slippage_bps,
        simulated_sessions=len(daily), expected_sessions=len(days), signals=len(signals),
        executed_rebalances=sum(r['status'] == 'EXECUTED' for r in rebalance_rows),
        pending_signals=sum(r['status'] in {'PENDING_BEYOND_END','DEFERRED_BEYOND_END'} for r in rebalance_rows), trades=len(trades),
        dividend_rights=len(claims), dividend_entitlements=sum((c['amount'] for c in claims), ZERO),
        dividends_paid=sum((c['amount'] for c in claims if c['paid']), ZERO),
        commissions=sum((t['commission'] for t in trades), ZERO),
        slippage_cost=sum((t['slippage_cost'] for t in trades), ZERO),
        final_nav=daily[-1]['nav'] if complete else None,
        total_return=daily[-1]['cumulative_return'] if complete else None,
        max_drawdown=min((r['drawdown'] for r in daily), default=ZERO) if complete else None,
        final_cash=daily[-1]['cash'] if complete else None,
        final_stock_value=daily[-1]['stock_value'] if complete else None,
        final_dividend_receivable=daily[-1]['dividend_receivable'] if complete else None)
    return PortfolioResult(summary, tuple(daily), tuple(trades), tuple(positions), tuple(claims),
                           tuple(cash_rows), tuple(rebalance_rows), tuple(monthly), tuple(issues))

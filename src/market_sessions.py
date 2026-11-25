"""Reviewed BIST sessions, action codes and bar checks; no command dependencies."""
from datetime import date, datetime
from calendar import monthrange
from decimal import Decimal
from zoneinfo import ZoneInfo

ISTANBUL = ZoneInfo("Europe/Istanbul")

# Calendar manually checked against BIST's 2025/2026 equity-market tables.
# Deliberately bounded; this is not an inferred calendar for arbitrary years.
CALENDAR_START = date(2025, 10, 23)
CALENDAR_END = date(2026, 10, 31)
CLOSED = frozenset(date.fromisoformat(s) for s in (
    '2025-10-29', '2026-01-01', '2026-03-20', '2026-04-23', '2026-05-01',
    '2026-05-19', '2026-05-27', '2026-05-28', '2026-05-29', '2026-07-15', '2026-10-29'))
HALF_DAYS = frozenset(date.fromisoformat(s) for s in (
    '2025-10-28', '2026-03-19', '2026-05-26', '2026-10-28'))
ACTION_CODES = {'01':'RIGHTS_ISSUE', '02':'RESTRICTED_RIGHTS_ISSUE', '03':'BONUS_ISSUE',
                '04':'CAPITAL_REDUCTION', '05':'MERGER', '06':'CASH_DIVIDEND', '99':'OTHER'}


def expected_sessions(start, end):
    from datetime import timedelta
    if start < CALENDAR_START or end > CALENDAR_END or end < start:
        raise ValueError('Outside the reviewed calendar interval')
    return tuple(day for i in range((end-start).days+1)
                 if (day := start+timedelta(days=i)).weekday()<5 and day not in CLOSED)


def corporate_actions(code):
    """Blank is NO_FLAG, not independently certified absence of an event."""
    values = code.strip().split('-') if code.strip() else []
    return tuple(ACTION_CODES.get(value, 'UNKNOWN_CODE:'+value) for value in values if value!='00')


def holding_event_eligible(entry, event, exit_or_terminal):
    """Ex-date rights belong to the position held before that day's opening."""
    return entry < event <= exit_or_terminal


def price_issues(row):
    issues, numbers = [], {}
    for key in ('open','high','low','close','traded_volume','traded_value_try'):
        try:
            value = Decimal(row[key])
            if not value.is_finite(): raise ValueError('nonfinite')
            numbers[key] = value
            if value < 0 or (key in {'open','high','low','close'} and value==0):
                issues.append('NONPOSITIVE_PRICE' if key in {'open','high','low','close'} else 'NEGATIVE_ACTIVITY')
        except (KeyError, ValueError, ArithmeticError):
            issues.append('INVALID_'+key.upper())
    if all(k in numbers for k in ('open','high','low','close')):
        if numbers['high']<max(numbers[k] for k in ('open','low','close')) or numbers['low']>min(numbers[k] for k in ('open','high','close')):
            issues.append('INCONSISTENT_OHLC')
    if numbers.get('traded_volume')==0: issues.append('ZERO_TRADED_VOLUME')
    if row.get('suspended_code') not in {'','0'}: issues.append('SUSPENSION_FLAG')
    return tuple(dict.fromkeys(issues))




def monthly_cutoffs(as_of=None):
    """Historical day-23 audit cutoffs; new selection runs use selection_cutoffs."""
    cutoffs=[]
    for offset in range(13):
        year,month=divmod(2025*12+9+offset,12)
        cutoffs.append(datetime(year,month+1,23,23,59,59,tzinfo=ISTANBUL))
    if as_of is None:
        return tuple(cutoffs)
    selected=tuple(cutoff for cutoff in cutoffs if cutoff.date()==as_of)
    if not selected:
        raise ValueError('Requested date is outside the 13 configured monthly cutoffs')
    return selected


def selection_cutoffs(start, end, *, rule='month_end', as_of=None):
    """End-of-day signals on reviewed month ends, never a partial month's last bar."""
    expected_sessions(start, end)
    if rule == 'day_23':
        cutoffs = tuple(stamp for stamp in monthly_cutoffs() if start <= stamp.date() <= end)
    elif rule == 'month_end':
        cutoffs = []
        year, month = start.year, start.month
        while (year, month) <= (end.year, end.month):
            first = max(date(year, month, 1), CALENDAR_START)
            last = date(year, month, monthrange(year, month)[1])
            if last > CALENDAR_END:
                raise ValueError('Month end is outside the reviewed calendar interval')
            sessions = expected_sessions(first, last)
            if sessions and start <= sessions[-1] <= end:
                cutoffs.append(datetime.combine(sessions[-1], datetime.max.time().replace(microsecond=0), tzinfo=ISTANBUL))
            year, month = (year+1, 1) if month == 12 else (year, month+1)
        cutoffs = tuple(cutoffs)
    else:
        raise ValueError('Unknown selection calendar rule')
    if as_of is not None:
        cutoffs = tuple(stamp for stamp in cutoffs if stamp.date() == as_of)
        if not cutoffs:
            raise ValueError('Requested date is not a configured selection cutoff')
    return cutoffs


"""Reviewed prior-year equity from the same filing's equity changes statement."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
import tomllib

from src.providers.borrowing_notes import PROJECT_ROOT, validate_note_source

DEFAULT_REVIEWS = PROJECT_ROOT / 'config/equity_comparative_reviews.toml'


@dataclass(frozen=True)
class ReviewedAmount:
    value: Decimal | None
    source_ids: tuple[str, ...] = ()
    error: str = ''


def resolve_equity_comparative(report, *, period_end: date,
                               reviews_path=DEFAULT_REVIEWS, archive_root=PROJECT_ROOT):
    if not Path(reviews_path).exists():
        return None
    rows = tomllib.loads(Path(reviews_path).read_text(encoding='utf-8')).get('reviews', [])
    matching = [r for r in rows if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id and r['lag_period_end'] == period_end.isoformat()]
    if not matching:
        return None
    try:
        if len(matching) != 1:
            raise ValueError('Duplicate equity review')
        row = matching[0]
        validate_note_source(report, row, archive_root=archive_root)
        if period_end.year != report.period_end.year - 1 or (period_end.month, period_end.day) != (report.period_end.month, report.period_end.day):
            raise ValueError('Wrong prior-year equity date')
        current = [i.value for i in report.items if i.item_code in {'EQUITY_ATTRIBUTABLE_TO_OWNERS', 'TOTAL_EQUITY'}]
        if not current or any(v != Decimal(row['current_equity']) for v in current):
            raise ValueError('Equity statement does not reconcile with current balance')
        value = Decimal(row['lag_equity'])
        parts = [Decimal(v) for v in row['lag_components']]
        if not value.is_finite() or any(not v.is_finite() for v in parts) or sum(parts) != value:
            raise ValueError('Prior equity components do not reconcile')
        return ReviewedAmount(value * report.unit_multiplier,
                              (report.source_report_id, row['source_url'] + '#sha256=' + row['sha256']))
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as exc:
        return ReviewedAmount(None, error=str(exc))


def resolve_prior_fy_profit(report, *, reviews_path=DEFAULT_REVIEWS, archive_root=PROJECT_ROOT):
    """Explicit prior FY net profit carried in the Jan 1 equity column.

    This is a manually reviewed reported profit, never a retained-earnings delta.
    """
    if not Path(reviews_path).exists():
        return None
    rows = tomllib.loads(Path(reviews_path).read_text(encoding='utf-8')).get('reviews', [])
    matching = [r for r in rows if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id and 'prior_fy_profit' in r]
    if not matching:
        return None
    if len(matching) != 1:
        return ReviewedAmount(None, error='Duplicate prior FY profit review')
    row = matching[0]
    reviewed = resolve_equity_comparative(report, period_end=date.fromisoformat(row['lag_period_end']),
                                          reviews_path=reviews_path, archive_root=archive_root)
    if reviewed is None or reviewed.value is None:
        return reviewed
    try:
        value = Decimal(row['prior_fy_profit'])
        opening = [Decimal(v) for v in row['prior_fy_opening_components']]
        from src.company_data_rules import fiscal_period
        if (not value.is_finite() or row['prior_fy_profit_period_end'] != str(fiscal_period(report.company_ticker,report.year-1,'FY').end)
                or not opening or opening[-1] != value or any(not v.is_finite() for v in opening)
                or sum(opening) != Decimal(row['prior_fy_opening_equity'])):
            raise ValueError('Invalid prior FY profit period/opening equity reconciliation')
        return ReviewedAmount(value * report.unit_multiplier, reviewed.source_ids)
    except (KeyError, ValueError, TypeError, ArithmeticError) as exc:
        return ReviewedAmount(None, error=str(exc))

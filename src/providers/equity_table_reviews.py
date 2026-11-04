"""Source-locked parent-equity comparative rows, reconciled within one filing."""
import hashlib
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

from src.providers.borrowing_notes import PROJECT_ROOT, validate_note_source
from src.providers.equity_comparatives import ReviewedAmount
from src.providers.measurement_basis import header_proves_restated_date, resolve_measurement_basis
from src.providers.price_index import normalized

REVIEWS = PROJECT_ROOT / 'config/equity_table_reviews.json'
MONTHS = ('ocak','subat','mart','nisan','mayis','haziran','temmuz','agustos','eylul','ekim','kasim','aralik')


def closing_amounts(line, when):
    """Only a dated closing-balance row; headers and opening dates do not qualify."""
    text = normalized(line).strip()
    prefix = rf'{when.day}\s+{MONTHS[when.month-1]}\s+{when.year}\b'
    found = re.match(prefix, text)
    if found is None:
        return None
    tail = text[found.end():]
    if not re.match(r'\s+(?:tarihi\s+)?itibariyla\s+(?:bakiyeler\s*)?', tail):
        return None
    tail = re.sub(r'^\s+(?:tarihi\s+)?itibariyla\s+(?:bakiyeler\s*)?', '', tail).strip()
    tokens = tail.split()
    if not tokens or any(not re.fullmatch(r'(?:\(?-?\d[\d.]*\)?|-)', t) for t in tokens):
        return None
    amounts = [Decimal(0) if t == '-' else Decimal(t.replace('.','').replace('(','-').replace(')','')) for t in tokens]
    return amounts


def reconcile_rows(current, prior, owner, total):
    """Accept a complete parent component sum, optionally followed by NCI+total."""
    if len(current) != len(prior):
        raise ValueError('Equity comparative column counts differ')
    candidates = []
    for column, amount in enumerate(current):
        if column < 2 or amount != owner or sum(current[:column]) != owner:
            continue
        if sum(prior[:column]) != prior[column]:
            continue
        if column == len(current)-1 and owner == total:
            candidates.append(column)
        elif column == len(current)-3 and current[column]+current[column+1] == current[-1] == total \
                and prior[column]+prior[column+1] == prior[-1]:
            candidates.append(column)
    if len(candidates) != 1:
        raise ValueError('Ambiguous or unreconciled parent equity column')
    return candidates[0]


def closing_rows(text, when):
    """Keep PDF row breaks as evidence; never cross a second dated balance row."""
    lines = text.splitlines()
    found = {}
    for i in range(len(lines)):
        if not re.match(rf'{when.day}\s+{MONTHS[when.month-1]}\s+{when.year}\b', normalized(lines[i]).strip()):
            continue
        for size in range(1, 5):
            block = '\n'.join(lines[i:i+size])
            amounts = closing_amounts(block, when)
            if amounts:
                found.setdefault((i, tuple(amounts)), (block, amounts))
                break
    return list(found.values())


def resolve_equity_table_comparative(report, *, period_end, reviews_path=REVIEWS, archive_root=PROJECT_ROOT):
    if not Path(reviews_path).exists():
        return None
    try:
        spec = json.loads(Path(reviews_path).read_text(encoding='utf-8'))
        if spec['schema_version'] != 1:
            raise ValueError('Unknown equity table review schema')
        rows = [r for r in spec['reviews'] if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id and r['lag_period_end'] == period_end.isoformat()]
        if not rows:
            return None
        if len(rows) != 1:
            raise ValueError('Duplicate equity table review')
        row = rows[0]
        validate_note_source(report, row, archive_root=archive_root)
        if period_end != report.period_end.replace(year=report.year-1):
            raise ValueError('Wrong same-quarter comparative date')
        folder = Path(archive_root)/'outputs/financial_notes'/report.company_ticker/report.source_report_id
        pages = folder/'pages.json'
        if hashlib.sha256(pages.read_bytes()).hexdigest() != row['pages_sha256']:
            raise ValueError('Equity extraction changed')
        page = next(p for p in json.loads(pages.read_text(encoding='utf-8')) if p['page'] == row['page'])
        text = page['text']
        heading = normalized(text[:900])
        if 'ozkaynak' not in heading or 'degisim' not in heading:
            raise ValueError('Not an equity changes statement')
        basis = resolve_measurement_basis(report, archive_root=archive_root)
        if basis.regime != 'restated' or not header_proves_restated_date(text, report.period_end):
            raise ValueError('No explicit common purchasing-power date on equity statement')
        if any('\n'+row[key]+'\n' not in '\n'+text+'\n' for key in ('current_line','lag_line')):
            raise ValueError('Reviewed equity row changed')
        amounts = closing_amounts(row['current_line'], report.period_end)
        lag = closing_amounts(row['lag_line'], period_end)
        if amounts is None or lag is None:
            raise ValueError('Invalid dated closing row')
        owner_lines = [i for i in report.items if i.item_code.split('__')[0] == 'EQUITY_ATTRIBUTABLE_TO_OWNERS']
        total_lines = [i for i in report.items if i.item_code.split('__')[0] == 'TOTAL_EQUITY']
        if len(owner_lines) != 1 or len(total_lines) != 1:
            raise ValueError('Nonunique balance equity lines')
        column = reconcile_rows(amounts, lag, owner_lines[0].value, total_lines[0].value)
        if column != row['owner_column'] or lag[column] != Decimal(row['lag_equity']):
            raise ValueError('Reviewed parent equity value no longer reconciles')
        return ReviewedAmount(lag[column]*report.unit_multiplier,
            (report.source_report_id, row['source_url']+'#sha256='+row['sha256']))
    except (OSError, ValueError, KeyError, TypeError, StopIteration, ArithmeticError) as exc:
        return ReviewedAmount(None, error=str(exc))

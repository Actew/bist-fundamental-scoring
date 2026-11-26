"""Source-locked, within-table CPI ratios; never join levels from different bases."""
from datetime import date, datetime
from calendar import monthrange
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
from src.file_io import data_path
import re
import tomllib
import unicodedata
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[2]
REVIEWS = ROOT/'config/price_index_reviews.toml'
MONTHS = ('ocak', 'subat', 'mart', 'nisan', 'mayis', 'haziran',
          'temmuz', 'agustos', 'eylul', 'ekim', 'kasim', 'aralik')
_VALIDATED_TABLES = set()


@lru_cache(maxsize=4)
def parsed_reviews(content):
    return tomllib.loads(content.decode('utf-8'))


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
                   if not unicodedata.combining(c))


def number(token, *, index_level=False):
    if index_level and re.fullmatch(r'\d{1,3}\.\d{3}',token):
        raise InvalidOperation('Ambiguous index decimal/thousands separator')
    if ',' in token:
        return Decimal(token.replace('.', '').replace(',', '.'))
    return Decimal(token)


def uncertainty(token):
    token = token.replace('.', '') if ',' in token else token
    sep = ',' if ',' in token else '.'
    digits = len(token.split(sep)[1]) if sep in token else 0
    return Decimal(5) * Decimal(10) ** (-digits-1)


def extract_cpi_table(text, target):
    plain = normalized(text)
    if not ('tuketici fiyat' in plain and ('tuik' in plain or 'turkiye istatistik' in plain)
            and 'endeks' in plain):
        return None
    observations = {}
    lines=plain.splitlines()
    # PDF extraction can split letters within a Turkish month name.
    lines=[re.sub(r'aral\s+ik', 'aralik', line) for line in lines]
    date_cells=re.compile(r'(\d{1,2})\s+('+'|'.join(MONTHS)+r')\s+(20\d{2})')
    matrix_lines=[];skip=set()
    for i,line in enumerate(lines[:-2]):
        dates=date_cells.findall(line)
        if len(dates)>=2 and 'endeks' in lines[i+1] and 'katsayi' in lines[i+2]:
            levels=re.findall(r'\d[\d.,]*',lines[i+1])
            factors=re.findall(r'\d[\d.,]*',lines[i+2])
            if len(levels)!=len(dates) or len(factors)!=len(dates):
                return dict(status='REJECTED',reason='Ambiguous horizontal index table')
            matrix_lines.extend(f'{d} {m} {y} {level} {factor}'
                                for (d,m,y),level,factor in zip(dates,levels,factors))
            skip.update((i,i+1,i+2))
    lines=[line for i,line in enumerate(lines) if i not in skip]+matrix_lines
    pattern = re.compile(r'^\s*(\d{1,2})\s+('+'|'.join(MONTHS)
                         +r')\s+(20\d{2})\s+([\d.,]+)(.*)$')
    for line in lines:
        match = pattern.match(line)
        if match:
            day, month, year, level, tail = match.groups()
            month = MONTHS.index(month)+1
        else:
            short = re.match(r'^\s*(20\d{2})(?:/(\d{1,2}))?\s+([\d.,]+)(.*)$', line)
            if not short:
                continue
            year, month, level, tail = short.groups()
            month = int(month or 12)
            if not 1 <= month <= 12:
                continue
            day = monthrange(int(year), month)[1]
        # Percent columns can precede or follow the coefficient. They are NOT factors.
        tail = re.sub(r'[\d.,]+%', '', tail)
        tail = re.sub(r'%\s*[\d.,]+', '', tail)
        tokens = re.findall(r'[\d.,]+', tail)
        if (len(tokens)==2 and any('endeks (%)' in x and 'katsayi' in x for x in lines)):
            # Explicit header order: index level, unmarked percentage, coefficient.
            tokens=tokens[1:]
        if len(tokens) > 1:
            return dict(status='REJECTED', reason='Ambiguous coefficient columns')
        factor = tokens[0] if tokens else None
        try:
            when = date(int(year), int(month), int(day))
            if when > target:
                return dict(status='REJECTED', reason='Future date in CPI table')
            value = number(level,index_level=True)
            multiplier = number(factor) if factor else None
            if value <= 0 or multiplier is not None and multiplier <= 0:
                return dict(status='REJECTED', reason='Nonpositive price index or factor')
        except (ValueError, InvalidOperation):
            continue
        row = dict(date=when.isoformat(), index=str(value), index_token=level,
                   factor_token=factor or '')
        if when in observations and observations[when] != row:
            return dict(status='REJECTED', reason='Conflicting duplicate date in index table')
        observations[when] = row
    if target not in observations or len(observations) < 2:
        return None
    current = observations[target]
    current_index = Decimal(current['index'])
    for when, row in observations.items():
        if not row['factor_token']:
            continue
        printed = number(row['factor_token'])
        eps = uncertainty(row['factor_token'])
        if when == target:
            consistent = abs(printed-1) <= eps
        else:
            level = Decimal(row['index'])
            cur_eps, old_eps = uncertainty(current['index_token']), uncertainty(row['index_token'])
            lo = (current_index-cur_eps)/(level+old_eps)
            hi = (current_index+cur_eps)/(level-old_eps)
            consistent = printed+eps >= lo and printed-eps <= hi
        if not consistent:
            return dict(status='REJECTED', reason=f'Printed coefficient inconsistent at {when}')
    return dict(status='VERIFIED', reason='', observations=list(observations.values()))


def resolve_price_index_ratio(start, end, *, as_of, preferred_company='', reviews_path=REVIEWS, archive_root=ROOT):
    """Both levels must be in ONE dated PDF table, available before as_of."""
    if start == end:
        return Decimal(1), (), ()
    if as_of.tzinfo is None or start > end or end > as_of.date():
        raise ValueError('Invalid index conversion dates')
    if not Path(reviews_path).exists():
        return None
    try:
        spec = parsed_reviews(Path(reviews_path).read_bytes())
        if spec.get('schema_version') != 1:
            return None
    except (OSError, ValueError):
        return None
    candidates = []
    for row in spec.get('reviews', []):
        published = datetime.fromisoformat(row['published_at'])
        observations = {date.fromisoformat(r['date']): r for r in row['observations']}
        if published > as_of or start not in observations or end not in observations:
            continue
        # Prefer the current report's own table, then the earliest known corroborating table.
        candidates.append((row['company_code'] != preferred_company, published, row, observations))
    for _, published, row, observations in sorted(candidates, key=lambda r: (r[0], r[1], r[2]['report_id'])):
        try:
            for path, digest in [('pdf_path','sha256'), ('parent_path','parent_sha256'), ('pages_path','pages_sha256')]:
                if hashlib.sha256(data_path(row[path], root=archive_root).read_bytes()).hexdigest() != row[digest]:
                    raise ValueError('Price index source changed')
            # File bytes are hashed EVERY call. Only parsing of already matching
            # content+metadata is cached; changed files or dates never reuse approval.
            key=json.dumps(row,sort_keys=True)
            if key not in _VALIDATED_TABLES:
                from bs4 import BeautifulSoup
                parent_text=BeautifulSoup(data_path(row['parent_path'], root=archive_root).read_bytes(), 'html.parser').get_text(' ',strip=True)
                if (published.strftime('%d.%m.%Y %H:%M:%S') not in parent_text
                        or not row['parent_url'].endswith('/'+row['report_id'])):
                    raise ValueError('Price-index publication/identity not bound to official notice')
                page = next(p for p in json.loads(data_path(row['pages_path'], root=archive_root).read_text(encoding='utf-8'))
                            if p['page'] == row['index_page'])
                parsed = extract_cpi_table(page['text'], date.fromisoformat(row['table_target']))
                if not parsed or parsed['status'] != 'VERIFIED' or parsed['observations'] != row['observations']:
                    raise ValueError('Reviewed CPI table no longer reconciles')
                _VALIDATED_TABLES.add(key)
            numerator, denominator = Decimal(observations[end]['index']), Decimal(observations[start]['index'])
            factor = numerator/denominator
            source = row['source_url']+'#sha256='+row['sha256']
            checks = ((row['report_id'], 'price_index', end.isoformat(),
                       json.dumps(dict(from_date=start.isoformat(), to_date=end.isoformat(),
                           numerator=str(numerator), denominator=str(denominator), factor=str(factor),
                           published_at=published.isoformat(), page=row['index_page']), sort_keys=True)),)
            return factor, (row['report_id'], source), checks
        except (OSError, ValueError, KeyError, StopIteration):
            continue
    return None

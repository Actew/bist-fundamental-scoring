"""Evidence-checked, bitemporal capital events for the fixed backtest interval."""
import csv
import hashlib
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from bs4 import BeautifulSoup

from src.file_io import data_path
from src.normalization.financial_items import normalize_item_name
from src.providers.kap_capital import ISTANBUL, parse_capital_html
from src.providers.mkk_capital import parse_mkk_book_entry_issue


@dataclass(frozen=True)
class CapitalTimelineEvent:
    company_code: str
    disclosure_id: str
    effective_date: date
    available_at: datetime
    capital: Decimal
    kind: str
    source_url: str
    sha256: str
    registration_date: date | None
    evidence_type: str = 'ISSUER_COMPLETION'

    def __post_init__(self):
        if self.available_at.tzinfo is None or not self.capital.is_finite() or self.capital <= 0:
            raise ValueError('Capital event requires aware availability and positive capital')
        if self.kind not in {'INITIAL_OBSERVATION', 'COMPLETED_ISSUE'}:
            raise ValueError('A proposal cannot activate capital')


def load_reviewed_capital_timeline(root: str | Path, review_path: str | Path) -> tuple[CapitalTimelineEvent, ...]:
    root = data_path(root)
    with (root / 'notice_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        notices = {(r['company_code'], r['disclosure_id']): r for r in csv.DictReader(stream)}
    scope_root = root.parent / 'kap_capital_scope'
    scope_path = scope_root / 'candidate_manifest.csv'
    scope_notices = {}
    if scope_path.exists():
        with scope_path.open(encoding='utf-8-sig', newline='') as stream:
            scope_notices = {(r['company_code'], r['disclosure_id']): r for r in csv.DictReader(stream)}
    events = []
    with Path(review_path).open(encoding='utf-8-sig', newline='') as stream:
        for review in csv.DictReader(stream):
            is_mkk = review.get('evidence_type') == 'MKK_BOOK_ENTRY_ISSUE'
            lookup = scope_notices if is_mkk else notices
            source_root = scope_root if is_mkk else root
            notice = lookup[(review['company_code'], review['disclosure_id'])]
            content = (source_root / 'notices' / review['company_code'] / review['disclosure_id'] / 'notice.html').read_bytes()
            if (notice['download_status'] != 'DOWNLOADED'
                    or hashlib.sha256(content).hexdigest() != notice['sha256']):
                raise ValueError('Timeline source integrity failed')
            parsed = parse_capital_html(content)
            soup = BeautifulSoup(content, 'html.parser')
            for node in soup(['script', 'style']):
                node.decompose()
            text = normalize_item_name(soup.get_text(' ', strip=True))
            capital = Decimal(review['capital'])
            effective = date.fromisoformat(review['effective_date'])
            if is_mkk:
                issued = parse_mkk_book_entry_issue(content)
                if (notice.get('source_kind') != 'EXCHANGE_OR_MKK'
                        or notice.get('publisher') != 'MERKEZİ KAYIT KURULUŞU A.Ş.'
                        or issued is None or issued['book_entry_date'] != effective
                        or issued['isin'] != review['isin']
                        or issued['issued_nominal'] != Decimal(review['issued_nominal'])
                        or Decimal(review['prior_capital']) + issued['issued_nominal'] != capital):
                    raise ValueError('MKK date/amount/issuer evidence does not reconcile')
            elif (parsed['target_capital'] != capital or normalize_item_name(review['evidence_phrase']) not in text
                  or (review['kind'] == 'COMPLETED_ISSUE' and parsed['capital_increase_date']
                      and parsed['capital_increase_date'] != effective)):
                raise ValueError(f'Timeline review conflicts with evidence: {notice["disclosure_id"]}')
            events.append(CapitalTimelineEvent(
                review['company_code'], review['disclosure_id'], effective,
                datetime.fromisoformat(notice['published_at']), capital, review['kind'],
                notice['source_url'], notice['sha256'], parsed['registration_date'],
                review.get('evidence_type') or 'ISSUER_COMPLETION'))
    return tuple(events)


def select_capital_event(events: Iterable[CapitalTimelineEvent], *, company_code: str,
                         as_of: datetime, session_date: date | None = None) -> CapitalTimelineEvent | None:
    if as_of.tzinfo is None:
        raise ValueError('as_of must be timezone aware')
    local_day = as_of.astimezone(ISTANBUL).date()
    valuation_day = session_date or local_day
    if valuation_day > local_day:
        raise ValueError('Cannot value a future session')
    return max((e for e in events if e.company_code == company_code
                and e.available_at <= as_of and e.effective_date <= valuation_day),
               key=lambda e: (e.effective_date, e.available_at, int(e.disclosure_id)), default=None)


def unresolved_effective_events(events: Iterable[CapitalTimelineEvent], *, company_code: str,
                                session_date: date, known_at: datetime) -> tuple[CapitalTimelineEvent, ...]:
    """Audit late publication without making that future knowledge tradable."""
    return tuple(e for e in events if e.company_code == company_code and e.kind == 'COMPLETED_ISSUE'
                 and e.effective_date <= session_date and e.available_at > known_at)

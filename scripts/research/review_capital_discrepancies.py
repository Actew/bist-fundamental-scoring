"""Export capital observations and thirteen monthly reviews for the four issuers."""
import csv
import hashlib
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from bs4 import BeautifulSoup

from src.normalization.financial_items import normalize_item_name
from src.providers.kap_capital import ISTANBUL, parse_capital_html
from src.providers.kap_capital_history import load_capital_observations, select_capital_observation
from src.providers.share_counts import load_share_counts, select_share_count_as_of, write_share_counts

COMPANIES = {'ISCTR', 'SAHOL', 'SASA', 'ULKER'}


def main():
    root = Path('outputs/kap_capital_evidence')
    observations = load_capital_observations(root, COMPANIES)
    old = load_share_counts('outputs/market_data/share_count_history.csv')
    fetched_at = datetime.now(ISTANBUL)
    # Separate review series: original source records are never overwritten.
    write_share_counts((o.as_unverified_share_record(fetched_at=fetched_at) for o in observations),
                       root / 'kap_registered_capital_candidates.csv')
    # Trace the scope mismatch to an actual post-increase class table. The
    # increase notice itself lists PRE-increase group amounts and may allocate
    # new shares to another class, so adding a row's increase would be wrong.
    scope_rows = []
    notice_index = {}
    with (root / 'notice_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        for notice in csv.DictReader(stream):
            notice_index[(notice['company_code'], notice['disclosure_id'])] = notice
            if notice['company_code'] != 'ISCTR' or notice['download_status'] != 'DOWNLOADED':
                continue
            content = (root / 'notices/ISCTR' / notice['disclosure_id'] / 'notice.html').read_bytes()
            if hashlib.sha256(content).hexdigest() != notice['sha256']:
                raise ValueError('ISCTR scope evidence hash mismatch')
            parsed = parse_capital_html(content)
            groups = parsed['capital_groups']
            if len(groups) != 3 or any(g['current_capital'] is None for g in groups):
                continue
            total = sum(g['current_capital'] for g in groups)
            if total != parsed['prior_capital']:
                continue
            for group in groups:
                scope_rows.append({'company_code': 'ISCTR', 'published_at': notice['published_at'],
                                   'disclosure_id': notice['disclosure_id'], 'source_url': notice['source_url'],
                                   'isin': group['isin'], 'label': group['label'],
                                   'class_capital': group['current_capital'], 'issuer_capital': total,
                                   'issuer_minus_class_capital': total - group['current_capital'],
                                   'historical_interval_verified': False})
    if scope_rows:
        with (root / 'isctr_class_scope_evidence.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(scope_rows[0]))
            writer.writeheader()
            writer.writerows(scope_rows)
    completed_events = []
    with Path('config/capital_event_reviews.csv').open(encoding='utf-8-sig', newline='') as stream:
        for review in csv.DictReader(stream):
            notice = notice_index[(review['company_code'], review['disclosure_id'])]
            content = (root / 'notices' / review['company_code'] / review['disclosure_id'] / 'notice.html').read_bytes()
            if notice['download_status'] != 'DOWNLOADED' or hashlib.sha256(content).hexdigest() != notice['sha256']:
                raise ValueError('Completed event evidence hash mismatch')
            parsed = parse_capital_html(content)
            soup = BeautifulSoup(content, 'html.parser')
            for node in soup(['script', 'style']):
                node.decompose()
            text = normalize_item_name(soup.get_text(' ', strip=True))
            if (normalize_item_name(review['evidence_phrase']) not in text
                    or Decimal(review['prior_capital']) != parsed['prior_capital']
                    or Decimal(review['target_capital']) != parsed['target_capital']
                    or review['event_date'] > notice['published_at'][:10]):
                raise ValueError('Completed event review no longer matches its source')
            if parsed['capital_increase_date'] and parsed['capital_increase_date'].isoformat() != review['event_date']:
                raise ValueError('Completed event date conflicts with structured field')
            completed_events.append(dict(review, published_at=notice['published_at'],
                                         source_url=notice['source_url'], sha256=notice['sha256'],
                                         share_count_verified=False))
    with (root / 'reviewed_completed_events.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(completed_events[0]))
        writer.writeheader()
        writer.writerows(completed_events)
    rows = []
    for offset in range(13):
        year, month = divmod(2025 * 12 + 9 + offset, 12)
        as_of = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        for ticker in sorted(COMPANIES):
            observation = select_capital_observation(observations, company_code=ticker, as_of=as_of)
            candidate = select_share_count_as_of(old, company_code=ticker, as_of=as_of)
            amount = observation.registered_capital if observation else None
            old_amount = candidate.paid_in_capital if candidate else None
            known_completions = [e for e in completed_events if e['company_code'] == ticker
                                 and datetime.fromisoformat(e['published_at']) <= as_of
                                 and e['event_date'] <= as_of.date().isoformat()]
            completed = max(known_completions, key=lambda e: (e['event_date'], e['published_at']), default=None)
            explanation = ('CLASS_VS_ISSUER_SCOPE' if ticker == 'ISCTR' else
                           'MISSING_CAPITAL_EVENTS_IN_CANDIDATE')
            if amount == old_amount and amount is not None:
                explanation = 'CAPITAL_MATCH_ONLY'
            rows.append({
                'as_of': as_of.isoformat(), 'company_code': ticker,
                'original_candidate_capital': old_amount, 'registered_capital_observation': amount,
                'capital_difference': amount - old_amount if amount is not None and old_amount is not None else '',
                'explanation': explanation, 'disclosure_id': observation.disclosure_id if observation else '',
                'published_at': observation.published_at.isoformat() if observation else '',
                'registration_date': observation.registration_date if observation else '',
                'rights_start_date': observation.rights_start_date if observation else '',
                'capital_increase_date': observation.capital_increase_date if observation else '',
                'source_url': observation.source_url if observation else '',
                'group_count': observation.group_count if observation else '',
                'group_capital_reconciled': observation.group_capital_reconciled if observation else False,
                'separate_completed_event_capital': completed['target_capital'] if completed else '',
                'completed_event_source': completed['source_url'] if completed else '',
                'share_count_verified': False,
                'remaining': 'FULL_EVENT_COVERAGE|MARKET_EFFECTIVE_DATES|HISTORICAL_NOMINAL_EVIDENCE'
                             + ('|MULTI_CLASS_VALUATION' if ticker == 'ISCTR' else ''),
            })
    with (root / 'four_company_monthly_review.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print('Registered observations:', len(observations), 'monthly reviews:', len(rows))
    for row in rows[-4:]:
        print(row['company_code'], row['registered_capital_observation'], row['explanation'])


if __name__ == '__main__':
    main()

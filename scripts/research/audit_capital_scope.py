"""Audit source coverage and reconcile MKK, issuer and BIST capital clocks."""
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

from src.normalization.financial_items import normalize_item_name
from src.providers.capital_timeline import load_reviewed_capital_timeline
from src.providers.kap_capital import parse_capital_html
from src.providers.mkk_capital import parse_bist_index_capital_change, parse_mkk_book_entry_issue

ROOT = Path('outputs/kap_capital_scope')
START, END = '2025-10-23', '2026-10-23'


def write_csv(path, records, fields=None):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    with (ROOT / 'candidate_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        notices = list(csv.DictReader(stream))
    with Path('config/capital_scope_body_reviews.csv').open(encoding='utf-8-sig', newline='') as stream:
        body_reviews = {(r['company_code'], r['disclosure_id']): r for r in csv.DictReader(stream)}
    with Path('config/capital_event_reviews.csv').open(encoding='utf-8-sig', newline='') as stream:
        narrative_dates = {r['disclosure_id']: r for r in csv.DictReader(stream)}
    records, attachments = [], []
    parsed_by_id = {}
    for row in notices:
        in_window = START <= row['published_at'][:10] <= END
        result = dict(row, in_backtest_window=in_window, evidence_class='DOCUMENT_MISSING',
                      review_status='PENDING_DOCUMENT', issued_nominal='', book_entry_date='', index_effective_date='')
        if row['download_status'] == 'DOWNLOADED':
            raw = ROOT / 'notices' / row['company_code'] / row['disclosure_id'] / 'notice.html'
            content = raw.read_bytes()
            if hashlib.sha256(content).hexdigest() != row['sha256']:
                raise ValueError('Capital scope integrity mismatch: ' + row['disclosure_id'])
            capital = parse_capital_html(content)
            mkk = parse_mkk_book_entry_issue(content)
            bist = parse_bist_index_capital_change(content)
            parsed_by_id[row['disclosure_id']] = (row, capital, mkk, bist)
            subject = normalize_item_name(row.get('subject') or '')
            if mkk and row['publisher'] == 'MERKEZİ KAYIT KURULUŞU A.Ş.':
                result.update(evidence_class='MKK_COMPLETED_BOOK_ENTRY_ISSUE', review_status='STRUCTURED_ISSUE_EXTRACTED',
                              issued_nominal=mkk['issued_nominal'], book_entry_date=mkk['book_entry_date'])
            elif bist and row['publisher'] == 'BORSA İSTANBUL A.Ş.':
                result.update(evidence_class='BIST_INDEX_CAPITAL_ADJUSTMENT', review_status='INDEX_CLOCK_ONLY',
                              index_effective_date=bist['index_effective_date'])
            elif capital['parse_status'] == 'PARSED':
                result.update(evidence_class='ISSUER_CAPITAL_' + capital['stage'],
                              review_status='CAPITAL_FIELDS_EXTRACTED_NOT_AUTO_ACTIVATED')
            elif 'kayitli sermaye tavani' in subject:
                result.update(evidence_class='AUTHORIZED_CAPITAL_CEILING', review_status='NOT_USED_AS_ISSUED_CAPITAL')
            elif subject in {'esas sozlesme', 'esas sozlesme tadili'}:
                result.update(evidence_class='ARTICLES_AMENDMENT', review_status='ATTACHMENT_REVIEW_REQUIRED')
            elif 'nakit odeme' in subject:
                result.update(evidence_class='CASH_DIVIDEND', review_status='NOT_USED_AS_CAPITAL_ISSUE')
            else:
                result.update(evidence_class='OTHER_NARRATIVE_OR_RIGHTS', review_status='MANUAL_REVIEW_REQUIRED')
            soup = BeautifulSoup(content, 'html.parser')
            for node in soup(['script', 'style']):
                node.decompose()
            review = body_reviews.get((row['company_code'], row['disclosure_id']))
            if review:
                if normalize_item_name(review['evidence_phrase']) not in normalize_item_name(soup.get_text(' ', strip=True)):
                    raise ValueError('Reviewed body anchor no longer matches source: ' + row['disclosure_id'])
                result.update(evidence_class=review['evidence_class'],
                              review_status='BODY_REVIEWED_ATTACHMENTS_NOT_CERTIFIED')
            urls = {a['href'] for a in soup.find_all('a', href=True) if '/api/file/download/' in a['href']}
            for url in sorted(urls):
                attachments.append({'company_code': row['company_code'], 'disclosure_id': row['disclosure_id'],
                                    'published_at': row['published_at'], 'source_url': url,
                                    'in_backtest_window': in_window, 'review_status': 'NOT_CERTIFIED_BY_HTML_DOWNLOAD'})
        records.append(result)
    write_csv(ROOT / 'evidence_review.csv', records)
    write_csv(ROOT / 'attachment_review_queue.csv', attachments,
              fields=['company_code', 'disclosure_id', 'published_at', 'source_url', 'in_backtest_window', 'review_status'])
    events = load_reviewed_capital_timeline('outputs/kap_capital_evidence', 'config/capital_timeline_reviews.csv')
    reconciled = []
    # Independent later confirmations stay in this offline audit, rather than
    # leaking later registration/index dates into an earlier tradable snapshot.
    mapping = [('1606173', '1610042', '1612739', '1610396'),
               ('1615470', '1615928', '1619643', '1616252'),
               ('1624883', '1628718', '1643990', '1629336')]
    for mkk_id, issuer_id, registered_id, index_id in mapping:
        mrow, _, mkk, _ = parsed_by_id[mkk_id]
        irow, issuer, _, _ = parsed_by_id[issuer_id]
        rrow, registered, _, _ = parsed_by_id[registered_id]
        brow, _, _, bist = parsed_by_id[index_id]
        event = next(e for e in events if e.disclosure_id == mkk_id)
        issuer_day = issuer['capital_increase_date']
        if issuer_day is None and issuer_id in narrative_dates:
            reviewed = narrative_dates[issuer_id]
            source = ROOT / 'notices' / irow['company_code'] / issuer_id / 'notice.html'
            soup = BeautifulSoup(source.read_bytes(), 'html.parser')
            for node in soup(['script', 'style']):
                node.decompose()
            if normalize_item_name(reviewed['evidence_phrase']) not in normalize_item_name(soup.get_text(' ', strip=True)):
                raise ValueError('Issuer narrative completion date no longer matches')
            issuer_day = date.fromisoformat(reviewed['event_date'])
        matches = (mkk is not None and bist is not None
                   and issuer['target_capital'] == registered['target_capital'] == bist['target_capital'] == event.capital
                   and issuer['prior_capital'] == registered['prior_capital'] == bist['prior_capital']
                   and bist['prior_capital'] + mkk['issued_nominal'] == event.capital
                   and mkk['book_entry_date'] == event.effective_date)
        if not matches:
            raise ValueError('Capital transition sources disagree: ' + mkk_id)
        reconciled.append({'company_code': event.company_code, 'prior_capital': bist['prior_capital'],
            'new_capital': event.capital, 'issued_nominal': mkk['issued_nominal'],
            'mkk_book_entry_date': mkk['book_entry_date'], 'mkk_published_at': mrow['published_at'],
            'issuer_transaction_date': issuer_day, 'issuer_published_at': irow['published_at'],
            'registration_date': registered['registration_date'], 'registration_published_at': rrow['published_at'],
            'bist_index_effective_date': bist['index_effective_date'], 'bist_published_at': brow['published_at'],
            'mkk_source': mrow['source_url'], 'issuer_source': irow['source_url'],
            'registration_source': rrow['source_url'], 'bist_source': brow['source_url'],
            'amount_reconciliation': 'MATCH', 'date_policy': 'MKK_BOOK_ENTRY_FOR_ISSUED_QUANTITY_BIST_DATE_FOR_INDEX_ONLY'})
    write_csv(ROOT / 'capital_transition_reconciliation.csv', reconciled)
    summary = {'scope_documents': dict(Counter(r['download_status'] for r in notices)),
               'window_documents': dict(Counter(r['download_status'] for r in records if r['in_backtest_window'])),
               'window_review_status': dict(Counter(r['review_status'] for r in records if r['in_backtest_window'])),
               'reconciled_transitions': len(reconciled),
               'full_share_count_verified': False,
               'remaining': ['MISSING_SCOPE_DOCUMENTS', 'ARTICLES_ATTACHMENTS_AND_NARRATIVE_REVIEW',
                             'HISTORICAL_QUOTATION_UNIT_AND_CLASS_COVERAGE']}
    (ROOT / 'audit_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=True))


if __name__ == '__main__':
    main()

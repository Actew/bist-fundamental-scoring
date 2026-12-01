"""Offline capital reviews: reconciliation, discrepancies, scope audit and timeline.

No collection or automatic share-count certification is performed. Each task
retains the historical inputs, output paths and evidence rules of its source.
"""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
from datetime import date, datetime, time
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

from bs4 import BeautifulSoup

from scripts.research import run_tool
from src.cli import run_main
from src.file_io import write_csv as _write_csv
from src.normalization.financial_items import normalize_item_name
from src.providers.capital_timeline import load_reviewed_capital_timeline, select_capital_event
from src.providers.kap_capital import ISTANBUL, parse_capital_html, presentation_comparison
from src.providers.kap_capital_history import load_capital_observations, select_capital_observation
from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices, select_price_as_of
from src.providers.mkk_capital import parse_bist_index_capital_change, parse_mkk_book_entry_issue
from src.providers.share_counts import ShareCountRecord, load_share_counts, select_share_count_as_of, write_share_counts
from src.ratios.issuer_market import build_issuer_market_data_point, load_issuer_class_inputs
from src.sectors import load_sector_catalog

SCOPE_ROOT = Path('data/kap_capital_scope')
SCOPE_START, SCOPE_END = '2025-10-23', '2026-10-23'
REVIEW_COMPANIES = {'ISCTR', 'SAHOL', 'SASA', 'ULKER'}


def write_csv(path, rows, fieldnames=None, *, fields=None):
    """Keep legacy empty-row/schema behavior while sharing CSV serialization."""
    _write_csv(path, rows, fields=fieldnames or fields or list(rows[0]))


def reconcile_sources(argv=None):
    parser = argparse.ArgumentParser(description='Reconcile observed source amounts without certifying unexplored intervals.')
    parser.parse_args(argv)
    root = Path("data/kap_capital_evidence")
    with (root / "notice_manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        notices = list(csv.DictReader(file))
    reports = load_financial_reports("data/BIST30_KAP_2025-10-23_asof_2026-10-23")
    shares = load_share_counts("data/market_data/share_count_history.csv")
    as_of = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL)
    rows = []
    for ticker in load_sector_catalog().company_codes:
        candidate = select_share_count_as_of(shares, company_code=ticker, as_of=as_of)
        financial = next((report for report in sorted(reports,
                         key=lambda r: (r.period_end, r.is_consolidated, r.available_at, r.version), reverse=True)
                         if report.company_ticker == ticker and report.available_at <= as_of
                         and report.period_end <= as_of.date()
                         and any(i.item_code == "PAID_IN_CAPITAL" for i in report.items)), None)
        reported = next((i.value for i in financial.items if i.item_code == "PAID_IN_CAPITAL"), None) if financial else None
        reported = reported * Decimal(financial.unit_multiplier) if reported is not None else None
        relevant = [notice for notice in notices if notice["company_code"] == ticker
                    and datetime.fromisoformat(notice['published_at']) <= as_of]
        group_isins = set()
        for notice in relevant:
            extracted = root / 'notices' / ticker / notice['disclosure_id'] / 'extracted.json'
            if notice['download_status'] == 'DOWNLOADED' and extracted.exists():
                parsed = json.loads(extracted.read_text(encoding='utf-8'))['parsed']
                group_isins.update(re.findall(r'\bTR[A-Z0-9]{10}\b',
                                             json.dumps(parsed['group_rows'])))
        registered = sorted((notice for notice in relevant
                      if notice["download_status"] == "DOWNLOADED" and notice["parse_status"] == "PARSED"
                      and notice["registration_date"] and notice["target_capital"]
                      and notice["registration_date"] <= as_of.date().isoformat()),
                      key=lambda notice: (notice["registration_date"], notice["published_at"]), reverse=True)
        latest = registered[0] if registered else None
        observed = Decimal(latest["target_capital"]) if latest else None
        comparison = presentation_comparison(candidate.paid_in_capital, reported, financial.unit_multiplier) if candidate and reported is not None else "NO_COMPARABLE_CAPITAL"
        if observed is not None and candidate:
            notice_match = "EXACT_MATCH" if candidate.paid_in_capital == observed else "DIFFERS_FROM_REGISTERED_NOTICE"
        else:
            notice_match = "NO_REGISTERED_NOTICE_IN_ARCHIVE"
        rows.append({
            "company_code": ticker,
            "candidate_capital": candidate.paid_in_capital if candidate else "",
            "kap_financial_capital": reported if reported is not None else "",
            "financial_comparison": comparison,
            "kap_financial_source": financial.source_url if financial else "",
            "capital_notice_count": len(relevant),
            "downloaded_notices": sum(n["download_status"] == "DOWNLOADED" for n in relevant),
            "unparsed_notices": sum(n["download_status"] == "DOWNLOADED" and n['parse_status'] != 'PARSED' for n in relevant),
            "observed_group_isins": '|'.join(sorted(group_isins)),
            "merger_total_observations": sum(n.get('capital_basis') == 'MERGER_TOTAL_TABLE' for n in relevant),
            "latest_registered_target_observation": observed if observed is not None else "",
            "registered_notice_comparison": notice_match,
            "registration_date": latest["registration_date"] if latest else "",
            "market_rights_start_date": latest["rights_start_date"] if latest else "",
            "capital_increase_date": latest["capital_increase_date"] if latest else "",
            "notice_published_at": latest["published_at"] if latest else "",
            "notice_source": latest["source_url"] if latest else "",
            "share_count_verified": False,
            "remaining": "QUOTE_UNIT_AND_LEGAL_NOMINAL|ISSUER_VS_CLASS_SCOPE|FULL_EVENT_COVERAGE|HISTORICAL_EFFECTIVE_DATES",
        })
    with (root / "company_reconciliation.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Financial comparisons:", dict(Counter(row["financial_comparison"] for row in rows)))
    print("Registered-notice comparisons:", dict(Counter(row["registered_notice_comparison"] for row in rows)))
    print("Verified:", sum(row["share_count_verified"] for row in rows))

def review_discrepancies(argv=None):
    parser = argparse.ArgumentParser(description='Export capital observations and thirteen monthly reviews for the four issuers.')
    parser.parse_args(argv)
    root = Path('data/kap_capital_evidence')
    observations = load_capital_observations(root, REVIEW_COMPANIES)
    old = load_share_counts('data/market_data/share_count_history.csv')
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
        for ticker in sorted(REVIEW_COMPANIES):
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

def audit_scope(argv=None):
    parser = argparse.ArgumentParser(description='Audit source coverage and reconcile MKK, issuer and BIST capital clocks.')
    parser.parse_args(argv)
    with (SCOPE_ROOT / 'candidate_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        notices = list(csv.DictReader(stream))
    with Path('config/capital_scope_body_reviews.csv').open(encoding='utf-8-sig', newline='') as stream:
        body_reviews = {(r['company_code'], r['disclosure_id']): r for r in csv.DictReader(stream)}
    with Path('config/capital_event_reviews.csv').open(encoding='utf-8-sig', newline='') as stream:
        narrative_dates = {r['disclosure_id']: r for r in csv.DictReader(stream)}
    records, attachments = [], []
    parsed_by_id = {}
    for row in notices:
        in_window = SCOPE_START <= row['published_at'][:10] <= SCOPE_END
        result = dict(row, in_backtest_window=in_window, evidence_class='DOCUMENT_MISSING',
                      review_status='PENDING_DOCUMENT', issued_nominal='', book_entry_date='', index_effective_date='')
        if row['download_status'] == 'DOWNLOADED':
            raw = SCOPE_ROOT / 'notices' / row['company_code'] / row['disclosure_id'] / 'notice.html'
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
    write_csv(SCOPE_ROOT / 'evidence_review.csv', records)
    write_csv(SCOPE_ROOT / 'attachment_review_queue.csv', attachments,
              fields=['company_code', 'disclosure_id', 'published_at', 'source_url', 'in_backtest_window', 'review_status'])
    events = load_reviewed_capital_timeline('data/kap_capital_evidence', 'config/capital_timeline_reviews.csv')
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
            source = SCOPE_ROOT / 'notices' / irow['company_code'] / issuer_id / 'notice.html'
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
    write_csv(SCOPE_ROOT / 'capital_transition_reconciliation.csv', reconciled)
    summary = {'scope_documents': dict(Counter(r['download_status'] for r in notices)),
               'window_documents': dict(Counter(r['download_status'] for r in records if r['in_backtest_window'])),
               'window_review_status': dict(Counter(r['review_status'] for r in records if r['in_backtest_window'])),
               'reconciled_transitions': len(reconciled),
               'full_share_count_verified': False,
               'remaining': ['MISSING_SCOPE_DOCUMENTS', 'ARTICLES_ATTACHMENTS_AND_NARRATIVE_REVIEW',
                             'HISTORICAL_QUOTATION_UNIT_AND_CLASS_COVERAGE']}
    (SCOPE_ROOT / 'audit_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=True))

def build_timeline(argv=None):
    parser = argparse.ArgumentParser(description='Build audited event/PIT exports without certifying missing evidence.')
    parser.parse_args(argv)
    root = Path('data/kap_capital_evidence')
    events = load_reviewed_capital_timeline(root, 'config/capital_timeline_reviews.csv')
    write_csv(root / 'capital_timeline.csv', [{k: v.isoformat() if hasattr(v, 'isoformat') else v
                                              for k, v in asdict(e).items()} for e in events])
    with Path('data/kap_capital_scope/candidate_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
        scope = list(csv.DictReader(stream))
    coverage_counts = Counter(r['company_code'] for r in scope if r['download_status'] != 'DOWNLOADED')
    monthly = []
    cutoffs = []
    for offset in range(13):
        year, month = divmod(2025 * 12 + 9 + offset, 12)
        cutoff = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        cutoffs.append(cutoff)
        for ticker in ('ISCTR', 'SAHOL', 'SASA', 'ULKER'):
            event = select_capital_event(events, company_code=ticker, as_of=cutoff)
            monthly.append({'company_code': ticker, 'as_of': cutoff.isoformat(),
                            'capital': event.capital if event else '',
                            'source_id': event.disclosure_id if event else '',
                            'source_published_at': event.available_at.isoformat() if event else '',
                            'effective_date': event.effective_date if event else '',
                            'event_kind': event.kind if event else '',
                            'remaining_candidate_documents': coverage_counts[ticker],
                            'scope_review': 'INCOMPLETE_DOCUMENT_REVIEW',
                            'share_count_verified': False})
    write_csv(root / 'monthly_capital_timeline.csv', monthly)
    untouched = [r for r in load_share_counts('data/market_data/share_count_history.csv')
                 if r.company_code not in {'ISCTR', 'SAHOL', 'SASA', 'ULKER'}]
    candidates = [ShareCountRecord(
        company_code=e.company_code, effective_date=e.effective_date,
        available_at=max(e.available_at, datetime.combine(e.effective_date, time.min, tzinfo=ISTANBUL)),
        shares_outstanding=e.capital, paid_in_capital=e.capital, nominal_value=Decimal(1), currency='TRY',
        source_name='KAP_REVIEWED_EVENT_CANDIDATE', source_id=e.disclosure_id, source_url=e.source_url,
        fetched_at=datetime.now(ISTANBUL), validation_status='KAP_REPORTED',
        quantity_basis='QUOTED_NOMINAL_UNITS',
        valuation_scope='MULTI_PRICE_ISSUER' if e.company_code == 'ISCTR' else 'SINGLE_PRICE_ISSUER',
    ) for e in events]
    write_share_counts(untouched + candidates, root / 'share_count_history_reviewed_candidates.csv')
    write_csv(root / 'late_publication_intervals.csv', [
        {'company_code': e.company_code, 'effective_date': e.effective_date,
         'first_reviewed_source_published_at': e.available_at.isoformat(), 'disclosure_id': e.disclosure_id,
         'purpose': 'OFFLINE_COMPLETENESS_AUDIT_ONLY_NOT_TRADABLE_FUTURE_INFORMATION'}
         for e in events if e.kind == 'COMPLETED_ISSUE' and e.available_at.date() > e.effective_date],
         fieldnames=['company_code', 'effective_date', 'first_reviewed_source_published_at', 'disclosure_id', 'purpose'])
    # Current group capital after the 2024 increase. No legal-share-count or
    # free-float substitution; issuer and class amounts reconcile exactly.
    folder = root / 'notices/ISCTR/1267845'
    content = (folder / 'notice.html').read_bytes()
    evidence = json.loads((folder / 'extracted.json').read_text(encoding='utf-8'))
    if hashlib.sha256(content).hexdigest() != evidence['sha256']:
        raise ValueError('ISCTR baseline integrity mismatch')
    parsed = parse_capital_html(content)
    expected = {'TRAISATR91N6': 'ISATR', 'TRAISBTR91N4': 'ISBTR', 'TRAISCTR91N2': 'ISCTR'}
    groups = parsed['capital_groups']
    if {g['isin'] for g in groups} != set(expected) or sum(g['current_capital'] for g in groups) != parsed['prior_capital']:
        raise ValueError('ISCTR class amounts do not reconcile')
    common = {'issuer_code': 'ISCTR', 'effective_date': '2025-10-23',
              'available_at': evidence['published_at'], 'verified_through': None,
              'source_ids': [evidence['source_url'], 'sha256:' + evidence['sha256']]}
    membership = dict(common, security_codes=list(expected.values()),
                      issuer_nominal_capital=str(parsed['prior_capital']), verified=False)
    records = [dict(common, security_code=expected[g['isin']], nominal_capital=str(g['current_capital']),
                    quoted_nominal_unit='1', capital_verified=False, unit_verified=False) for g in groups]
    inputs_path = root / 'isbank_class_inputs.json'
    inputs_path.write_text(json.dumps({'class_sets': [membership], 'capital_records': records}, indent=2), encoding='utf-8')
    memberships, records = load_issuer_class_inputs(inputs_path)
    prices = load_daily_prices('data/market_data/daily_prices.csv') + load_daily_prices('data/isbank_class_prices/daily_prices.csv')
    valuations = []
    for cutoff in cutoffs:
        point = build_issuer_market_data_point(prices, records, memberships[0], as_of=cutoff)
        row = {'as_of': cutoff.isoformat(), 'status': point.status.value, 'market_cap': point.market_cap,
               'reason': point.validation_reason}
        for code in expected.values():
            price = select_price_as_of(prices, company_code=code, as_of=cutoff)
            row[code + '_last_bar_date'] = price.session_date if price else ''
        valuations.append(row)
    write_csv(root / 'monthly_isbank_valuation.csv', valuations)
    print('Timeline:', len(events), 'monthly capital snapshots:', len(monthly))
    print('Pending candidate documents:', dict(coverage_counts))
    print('ISCTR valuation:', dict(Counter(r['status'] for r in valuations)))

def main(argv=None):
    """Choose one offline review; no arguments retain the original timeline run."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    commands = {'reconcile': reconcile_sources, 'discrepancies': review_discrepancies,
                'audit-scope': audit_scope, 'timeline': build_timeline}
    if not tokens:
        return build_timeline([])
    return run_tool(commands, argv=tokens, passthrough=tuple(commands))


if __name__ == '__main__':
    run_main(main)

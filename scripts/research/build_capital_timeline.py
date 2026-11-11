"""Build audited event/PIT exports without certifying missing evidence."""
import csv
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from datetime import datetime, time
from pathlib import Path

from src.providers.capital_timeline import load_reviewed_capital_timeline, select_capital_event
from src.providers.kap_capital import ISTANBUL, parse_capital_html
from src.providers.market_prices import load_daily_prices, select_price_as_of
from src.providers.share_counts import ShareCountRecord, load_share_counts, write_share_counts
from decimal import Decimal
from src.ratios.issuer_market import build_issuer_market_data_point, load_issuer_class_inputs


def write_csv(path, rows, fieldnames=None):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    root = Path('outputs/kap_capital_evidence')
    events = load_reviewed_capital_timeline(root, 'config/capital_timeline_reviews.csv')
    write_csv(root / 'capital_timeline.csv', [{k: v.isoformat() if hasattr(v, 'isoformat') else v
                                              for k, v in asdict(e).items()} for e in events])
    with Path('outputs/kap_capital_scope/candidate_manifest.csv').open(encoding='utf-8-sig', newline='') as stream:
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
    untouched = [r for r in load_share_counts('outputs/market_data/share_count_history.csv')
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
    prices = load_daily_prices('outputs/market_data/daily_prices.csv') + load_daily_prices('outputs/isbank_class_prices/daily_prices.csv')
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


if __name__ == '__main__':
    main()

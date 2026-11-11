"""Archive bounded, unfiltered issuer searches and candidate capital disclosures."""
import csv
import argparse
import hashlib
import json
import time
import math
from email.utils import parsedate_to_datetime
from datetime import datetime, timedelta
from pathlib import Path

import requests

from src.normalization.financial_items import normalize_item_name
from src.providers.kap_capital import ISTANBUL

COMPANIES = ('ISCTR', 'SAHOL', 'SASA', 'ULKER')


def retry_not_before(value: str, now: datetime) -> datetime:
    if value.isdigit():
        return now + timedelta(seconds=max(60, int(value)))
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is not None:
            return max(parsed, now + timedelta(seconds=60))
    except (TypeError, ValueError):
        pass
    return now + timedelta(minutes=30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--request-delay', type=float, default=6,
                        help='Seconds between new requests; default 6')
    args = parser.parse_args()
    if not math.isfinite(args.request_delay) or args.request_delay < 2:
        parser.error('--request-delay must be finite and at least 2 seconds')
    root = Path('outputs/kap_capital_scope')
    root.mkdir(parents=True, exist_ok=True)
    access_log = root / 'access_status.json'
    network_allowed = not args.offline
    if access_log.exists():
        access = json.loads(access_log.read_text(encoding='utf-8'))
        network_allowed = network_allowed and datetime.now(ISTANBUL) >= datetime.fromisoformat(access['retry_not_before'])
    members = [json.loads(Path(f'.cache/kap/members/{ticker}.json').read_text(encoding='utf-8'))['mkkMemberOid']
               for ticker in COMPANIES]
    session = requests.Session()
    session.headers.update({'User-Agent': 'BIST-Scoring-research/1.1',
                            'Referer': 'https://www.kap.org.tr/tr/bildirim-sorgu'})
    coverage = []
    notices = {}
    for year in range(2023, 2027):
        body = {'fromDate': f'{year}-01-01', 'toDate': '2026-10-23' if year == 2026 else f'{year}-12-31',
                'mkkMemberOidList': members, 'subjectList': []}
        path = root / f'{year}.response.json'
        meta = root / f'{year}.query.json'
        if not path.exists():
            if not network_allowed:
                raise ValueError('Query response missing; network is disabled or rate-limited')
            response = session.post('https://www.kap.org.tr/tr/api/disclosure/members/byCriteria',
                                    json=body, timeout=(10, 60))
            if response.status_code in {403, 429}:
                print(f'HTTP {response.status_code}; stopped without retry', flush=True)
                return
            response.raise_for_status()
            payload = json.loads(response.content.decode('utf-8'))
            if not isinstance(payload, list) or len(payload) >= 2000:
                raise ValueError('Incomplete/limited response; narrow the date range')
            path.write_bytes(response.content)
            meta.write_text(json.dumps({'request': body, 'companies': COMPANIES,
                            'fetched_at': datetime.now(ISTANBUL).isoformat(),
                            'sha256': hashlib.sha256(response.content).hexdigest(),
                            'count': len(payload)}, ensure_ascii=False, indent=2), encoding='utf-8')
            time.sleep(args.request_delay)
        metadata = json.loads(meta.read_text(encoding='utf-8'))
        if metadata['request'] != body or hashlib.sha256(path.read_bytes()).hexdigest() != metadata['sha256']:
            raise ValueError('Query provenance mismatch')
        payload = json.loads(path.read_text(encoding='utf-8'))
        coverage.append({'from_date': body['fromDate'], 'to_date': body['toDate'],
                         'response_count': len(payload), 'sha256': metadata['sha256'],
                         'fetched_at': metadata['fetched_at'], 'status': 'QUERY_RESPONSE_ARCHIVED'})
        for notice in payload:
            codes = set((notice.get('stockCodes') or '').replace(',', ' ').split()) & set(COMPANIES)
            if len(codes) == 1:
                notices[str(notice['disclosureIndex'])] = (codes.pop(), dict(notice, source_kind='ISSUER'))
            elif notice.get('kapTitle') in {'BORSA İSTANBUL A.Ş.', 'MERKEZİ KAYIT KURULUŞU A.Ş.'}:
                related = set((notice.get('relatedStocks') or '').replace(',', ' ').split()) & set(COMPANIES)
                text = normalize_item_name((notice.get('subject') or '') + ' ' + (notice.get('summary') or ''))
                if len(related) == 1 and any(w in text for w in ('hak kullanim', 'ozsermaye', 'birles', 'bolun', 'yeni pay')):
                    notices[str(notice['disclosureIndex'])] = (related.pop(), dict(notice, source_kind='EXCHANGE_OR_MKK'))
        print(year, len(payload), flush=True)
    rows = []
    for disclosure_id, (ticker, notice) in sorted(notices.items(), key=lambda item:
            datetime.strptime(item[1][1]['publishDate'], '%d.%m.%Y %H:%M:%S'), reverse=True):
        text = normalize_item_name((notice.get('subject') or '') + ' ' + (notice.get('summary') or ''))
        if notice['source_kind'] == 'ISSUER' and not any(word in text for word in ('sermaye art', 'sermaye azal', 'sermaye tesc',
                                            'birles', 'bolun', 'pay iptal', 'paya donustur', 'esas sozlesme')):
            continue
        folder = root / 'notices' / ticker / disclosure_id
        raw = folder / 'notice.html'
        existing = Path('outputs/kap_capital_evidence/notices') / ticker / disclosure_id / 'notice.html'
        if not raw.exists():
            if existing.exists():
                content = existing.read_bytes()
            elif network_allowed:
                response = session.get(f'https://www.kap.org.tr/tr/Bildirim/{disclosure_id}', timeout=(10, 60))
                if response.status_code in {403, 429}:
                    print(f'HTTP {response.status_code}; stopped without retry', flush=True)
                    network_allowed = False
                    retry_after = response.headers.get('Retry-After', '')
                    now = datetime.now(ISTANBUL)
                    access_log.write_text(json.dumps({'status_code': response.status_code,
                        'observed_at': now.isoformat(), 'retry_after_header': response.headers.get('Retry-After'),
                        'retry_not_before': retry_not_before(retry_after, now).isoformat()}, indent=2), encoding='utf-8')
                    content = None
                else:
                    response.raise_for_status()
                    content = response.content
                    time.sleep(args.request_delay)
            else:
                content = None
            if content is not None:
                folder.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(content)
        rows.append({'company_code': ticker, 'disclosure_id': disclosure_id,
                     'source_kind': notice['source_kind'], 'publisher': notice.get('kapTitle'),
                     'published_at': datetime.strptime(notice['publishDate'], '%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL).isoformat(),
                     'subject': notice.get('subject'), 'summary': notice.get('summary'),
                     'source_url': f'https://www.kap.org.tr/tr/Bildirim/{disclosure_id}',
                     'download_status': 'DOWNLOADED' if raw.exists() else 'NOT_DOWNLOADED',
                     'sha256': hashlib.sha256(raw.read_bytes()).hexdigest() if raw.exists() else ''})
    for name, records in [('query_coverage.csv', coverage), ('candidate_manifest.csv', rows)]:
        if records:
            with (root / name).open('w', encoding='utf-8-sig', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
    print('Issuer notices:', len(notices), 'capital-related candidates:', len(rows),
          'archived:', sum(r['download_status'] == 'DOWNLOADED' for r in rows))


if __name__ == '__main__':
    main()

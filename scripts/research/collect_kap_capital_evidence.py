"""Collect capital notices, historical search coverage and supporting sources.

The tasks keep their original download opt-ins, limits and evidence formats.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import requests

from scripts.build_bist30_kap_dataset import pdf_payload, retry_not_before
from scripts.research import run_tool
from src.cli import run_main
from src.normalization.financial_items import normalize_item_name
from src.providers.kap_capital import ISTANBUL, index_capital_notices, parse_capital_html
from src.sectors import load_sector_catalog

SCOPE_COMPANIES = ('ISCTR', 'SAHOL', 'SASA', 'ULKER')

SOURCES = {
    'ISCTR_issuance_1254081.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d8df5d28f018dfade18d8432a',
    'SASA_amendment_1643990.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d9f52dddd019fd3395f833c2e',
    'SAHOL_2025_Q3_report.pdf': 'https://www.kap.org.tr/tr/api/file/download/4028328d998eebe8019a4e9ef3c418a5',
    'BIST_pay_procedure.pdf': 'https://www.borsaistanbul.com/files/pay-piyasasi-proseduru.pdf',
    'ISCTR_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/2425-turkiye-is-bankasi-a-s',
    'SAHOL_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/976-haci-omer-sabanci-holding-a-s',
    'SASA_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/1068-sasa-polyester-sanayi-a-s',
    'ULKER_current_profile.html': 'https://www.kap.org.tr/tr/sirket-bilgileri/genel/859-ulker-biskuvi-sanayi-a-s',
}

def collect_notices(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/kap_capital_evidence"))
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args(argv)
    if args.limit <= 0:
        parser.error("limit pozitif olmalı")
    notices = index_capital_notices(Path(".cache/kap/disclosures"),
                                   set(load_sector_catalog().company_codes),
                                   as_of=datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL))
    args.output.mkdir(parents=True, exist_ok=True)
    access_log = args.output / "access_status.json"
    if args.download and access_log.exists():
        last_access = json.loads(access_log.read_text(encoding="utf-8"))
        retry_at = datetime.fromisoformat(last_access["retry_not_before"])
        if datetime.now(ISTANBUL) < retry_at:
            parser.error(f"KAP hız sınırı: {retry_at.isoformat()} öncesi yeniden istek gönderilmeyecek")
    session = requests.Session()
    session.headers.update({"User-Agent": "BIST-Scoring-research/1.1", "Referer": "https://www.kap.org.tr/tr"})
    rows = []
    requested = 0
    downloads_stopped = False
    # Most recent documents first. Every document is retained; earlier versions
    # are distinct KAP IDs and are never overwritten by a later announcement.
    for notice in sorted(notices, key=lambda notice: notice.published_at, reverse=True):
        folder = args.output / "notices" / notice.company_code / notice.disclosure_id
        raw = folder / "notice.html"
        row = {"company_code": notice.company_code, "disclosure_id": notice.disclosure_id,
               "published_at": notice.published_at.isoformat(), "summary": notice.summary,
               "source_url": notice.source_url, "download_status": "NOT_DOWNLOADED",
               "sha256": "", "prior_capital": "", "target_capital": "",
               "registration_date": "", "rights_start_date": "", "capital_increase_date": "",
               "merger_registration_date": "", "capital_basis": "", "is_correction": "",
               "stage": "", "parse_status": "", "share_count_verified": False, "error": ""}
        try:
            if not raw.exists() and args.download and requested < args.limit and not downloads_stopped:
                requested += 1
                response = session.get(notice.source_url, timeout=(10, 35))
                # Respect rate limiting without issuing a sequence of retries.
                if response.status_code in {403, 429}:
                    row["error"] = f"HTTP {response.status_code}; collection stopped"
                    row["download_status"] = "RATE_LIMITED" if response.status_code == 429 else "ACCESS_DENIED"
                    downloads_stopped = True
                    retry_after = response.headers.get("Retry-After", "1800")
                    seconds = max(60, int(retry_after)) if retry_after.isdigit() else 1800
                    access_log.write_text(json.dumps({
                        "status_code": response.status_code, "source_url": notice.source_url,
                        "observed_at": datetime.now(ISTANBUL).isoformat(),
                        "retry_not_before": (datetime.now(ISTANBUL) + timedelta(seconds=seconds)).isoformat(),
                        "retry_after_header": response.headers.get("Retry-After"),
                    }, ensure_ascii=False, indent=2), encoding="utf-8")
                    rows.append(row)
                    print(row["error"], flush=True)
                    continue
                response.raise_for_status()
                folder.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(response.content)
                time.sleep(1.25)
            if raw.exists():
                content = raw.read_bytes()
                parsed = parse_capital_html(content)
                row.update({key: parsed[key] for key in (
                    "prior_capital", "target_capital", "registration_date", "rights_start_date",
                    "capital_increase_date", "merger_registration_date", "capital_basis",
                    "is_correction", "stage", "parse_status", "share_count_verified")})
                row["sha256"] = hashlib.sha256(content).hexdigest()
                row["download_status"] = "DOWNLOADED"
                (folder / "extracted.json").write_text(json.dumps(
                    {"source_url": notice.source_url, "published_at": notice.published_at,
                     "sha256": row["sha256"], "parsed": parsed},
                    ensure_ascii=False, indent=2, default=str), encoding="utf-8")
                print(notice.company_code, notice.disclosure_id, parsed["parse_status"], flush=True)
        except (requests.RequestException, ValueError, OSError) as error:
            row["download_status"] = "FAILED"
            row["error"] = f"{type(error).__name__}: {error}"
        rows.append(row)
    if rows:
        with (args.output / "notice_manifest.csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print("Index notices:", len(notices), "companies:", len({notice.company_code for notice in notices}))
    print("Statuses:", dict(Counter(row["download_status"] for row in rows)))
    print("Coverage: discovery from cached searches; absence of a notice is NOT a no-change certificate")

def collect_scope(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--request-delay', type=float, default=6,
                        help='Seconds between new requests; default 6')
    args = parser.parse_args(argv)
    if not math.isfinite(args.request_delay) or args.request_delay < 2:
        parser.error('--request-delay must be finite and at least 2 seconds')
    root = Path('data/kap_capital_scope')
    root.mkdir(parents=True, exist_ok=True)
    access_log = root / 'access_status.json'
    network_allowed = not args.offline
    if access_log.exists():
        access = json.loads(access_log.read_text(encoding='utf-8'))
        network_allowed = network_allowed and datetime.now(ISTANBUL) >= datetime.fromisoformat(access['retry_not_before'])
    members = [json.loads(Path(f'.cache/kap/members/{ticker}.json').read_text(encoding='utf-8'))['mkkMemberOid']
               for ticker in SCOPE_COMPANIES]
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
            meta.write_text(json.dumps({'request': body, 'companies': SCOPE_COMPANIES,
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
            codes = set((notice.get('stockCodes') or '').replace(',', ' ').split()) & set(SCOPE_COMPANIES)
            if len(codes) == 1:
                notices[str(notice['disclosureIndex'])] = (codes.pop(), dict(notice, source_kind='ISSUER'))
            elif notice.get('kapTitle') in {'BORSA İSTANBUL A.Ş.', 'MERKEZİ KAYIT KURULUŞU A.Ş.'}:
                related = set((notice.get('relatedStocks') or '').replace(',', ' ').split()) & set(SCOPE_COMPANIES)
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
        existing = Path('data/kap_capital_evidence/notices') / ticker / disclosure_id / 'notice.html'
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

def archive_support(argv=None):
    parser = argparse.ArgumentParser(description='Archive a small, explicit set of official supporting documents, byte for byte.\n\nObserved company pages are current snapshots, never historical PIT evidence.\nNo retry is attempted after an access denial or a rate-limit response.')
    parser.parse_args(argv)
    root = Path('data/kap_capital_evidence/support')
    root.mkdir(parents=True, exist_ok=True)
    status_path = root / 'manifest.json'
    status = json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {}
    session = requests.Session()
    session.headers['User-Agent'] = 'BIST-Scoring-research/1.1'
    for name, url in SOURCES.items():
        path = root / name
        if not path.exists():
            response = session.get(url, timeout=(10, 60))
            if response.status_code in {403, 429}:
                print(f'HTTP {response.status_code}; stopped, no retries')
                break
            response.raise_for_status()
            content = pdf_payload(response.content) if name.endswith('.pdf') else response.content
            # Keep original HTTP bytes as well when KAP wraps the PDF.
            (root / (name + '.response.bin')).write_bytes(response.content)
            path.write_bytes(content)
            status[name] = {'source_url': url, 'fetched_at': datetime.now(ISTANBUL).isoformat(),
                            'historical_available_at': None,
                            'sha256': hashlib.sha256(content).hexdigest(),
                            'response_sha256': hashlib.sha256(response.content).hexdigest()}
            status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
            time.sleep(2)
        if name.endswith('.pdf'):
            from pypdf import PdfReader
            pages = PdfReader(path).pages
            (root / (name + '.txt')).write_text('\n\n'.join(
                f'PAGE {i + 1}\n{page.extract_text() or ""}' for i, page in enumerate(pages)), encoding='utf-8')
        if name not in status or hashlib.sha256(path.read_bytes()).hexdigest() != status[name]['sha256']:
            raise ValueError(f'Support manifest/hash mismatch: {name}')
        parents = {'ISCTR_issuance_1254081.pdf': ('ISCTR', '1254081'),
                   'SASA_amendment_1643990.pdf': ('SASA', '1643990')}
        if name in parents:
            ticker, disclosure_id = parents[name]
            parent = root.parent / 'notices' / ticker / disclosure_id
            # Bind an attachment's knowledge time only after checking the
            # archived official parent really links to this exact file URL.
            if url in (parent / 'notice.html').read_text(encoding='utf-8'):
                evidence = json.loads((parent / 'extracted.json').read_text(encoding='utf-8'))
                status[name]['historical_available_at'] = evidence['published_at']
                status[name]['parent_disclosure_id'] = disclosure_id
        status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
        print(name, flush=True)

def main(argv=None):
    """Select one collection task; help never starts an HTTP request."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    commands = {'notices': collect_notices, 'scope': collect_scope, 'support': archive_support}
    # Retain the original command's flags and default operation.
    if not tokens or (tokens[0] not in commands and tokens[0] not in ('-h', '--help')):
        return collect_notices(tokens)
    return run_tool(commands, argv=tokens, passthrough=tuple(commands))


if __name__ == '__main__':
    run_main(main)

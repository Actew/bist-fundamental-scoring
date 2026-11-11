"""Archive official financial-report parents and their PDF attachment index."""
import argparse
import csv
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from scripts.archive_capital_support import pdf_payload
from scripts.collect_capital_scope import retry_not_before
from src.providers.kap_capital import ISTANBUL

ROOT = Path('outputs/financial_notes')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--download-selected', action='store_true')
    parser.add_argument('--inventory-path', type=Path,
                        default=Path('outputs/financial_input_audit/report_inventory.csv'),
                        help='Report inventory, including a separate comparison-only archive')
    parser.add_argument('--only-report-ids', nargs='+', default=[],
                        help='Restrict both indexing and downloads to these explicit filing IDs')
    parser.add_argument('--report-ids', nargs='*', default=[],
                        help='Explicit financial filing IDs to index in addition to selected documents')
    parser.add_argument('--backtest-gaps', action='store_true',
                        help='Index only the distinct filings behind these three issuers\' missing debt inputs')
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    access_path = Path('outputs/kap_capital_scope/access_status.json')
    if access_path.exists():
        previous = json.loads(access_path.read_text(encoding='utf-8'))
        if datetime.now(ISTANBUL) < datetime.fromisoformat(previous['retry_not_before']):
            raise RuntimeError('Recorded KAP cooldown has not expired')
    session = requests.Session()
    session.headers.update({'User-Agent': 'BIST-Scoring-research/1.2', 'Referer': 'https://www.kap.org.tr/tr'})

    def get(url):
        response = session.get(url, timeout=(10, 60))
        if response.status_code in {403, 429}:
            now = datetime.now(ISTANBUL)
            access_path.write_text(json.dumps({'status_code': response.status_code,
                'observed_at': now.isoformat(), 'retry_after_header': response.headers.get('Retry-After'),
                'retry_not_before': retry_not_before(response.headers.get('Retry-After', ''), now).isoformat()}, indent=2), encoding='utf-8')
            raise RuntimeError(f'HTTP {response.status_code}; stopped without retry')
        response.raise_for_status()
        time.sleep(6)
        return response.content

    with args.inventory_path.open(encoding='utf-8-sig', newline='') as stream:
        inventory = list(csv.DictReader(stream))
    selected = []
    if args.download_selected:
        with Path('config/financial_note_documents.csv').open(encoding='utf-8-sig', newline='') as stream:
            selected = list(csv.DictReader(stream))
    selected_reports = []
    for ticker in ('BIMAS', 'KOZAL', 'MGROS'):
        candidates = [r for r in inventory if r['company_code'] == ticker
                      and r['published_at'] <= '2026-10-23T23:59:59+03:00']
        if candidates:
            selected_reports.append(max(candidates,
                         key=lambda r: (r['period_end'], r['scope'] == 'consolidated', r['published_at'])))
    if args.backtest_gaps:
        with Path('outputs/financial_input_audit/missing_financial_input_details.csv').open(encoding='utf-8-sig', newline='') as stream:
            gap_ids = {r['current_report_id'] for r in csv.DictReader(stream)
                       if r['company_code'] in ('BIMAS', 'KOZAL', 'MGROS')
                       and r['missing_item_codes']}
        selected_reports += [r for r in inventory if r['source_id'] in gap_ids]
    # Reproduction must still include already resolved historical filings after
    # an audit has been refreshed and no longer lists them as gaps.
    selected_ids = {r['report_id'] for r in selected}
    selected_ids.update(args.report_ids)
    selected_reports += [r for r in inventory if r['source_id'] in selected_ids]
    selected_reports = {r['source_id']: r for r in selected_reports}.values()
    if args.only_report_ids:
        allowed = set(args.only_report_ids)
        selected_reports = [r for r in selected_reports if r['source_id'] in allowed]
        selected = [r for r in selected if r['report_id'] in allowed]
        found = {r['source_id'] for r in selected_reports}
        if allowed - found:
            raise ValueError('Requested financial filings not selected: ' + ', '.join(sorted(allowed - found)))
    rows = []
    for report in selected_reports:
        ticker = report['company_code']
        folder = ROOT / ticker / report['source_id']
        folder.mkdir(parents=True, exist_ok=True)
        parent = folder / 'notice.html'
        if not parent.exists():
            parent.write_bytes(get(report['source_url']))
        soup = BeautifulSoup(parent.read_bytes(), 'html.parser')
        for node in soup(['script', 'style']):
            node.decompose()
        expected_date = datetime.fromisoformat(report['published_at']).strftime('%d.%m.%Y %H:%M:%S')
        if expected_date not in soup.get_text(' ', strip=True):
            raise ValueError('Parent does not match financial manifest publication time')
        attachments = {}
        for anchor in soup.find_all('a', href=True):
            if '/api/file/download/' in anchor['href']:
                attachments[anchor['href']] = anchor.get_text(' ', strip=True)
        for url, label in attachments.items():
            rows.append({'company_code': ticker, 'report_id': report['source_id'], 'period_end': report['period_end'],
                         'published_at': report['published_at'], 'scope': report['scope'], 'label': label,
                         'source_url': url, 'parent_url': report['source_url'],
                         'parent_sha256': hashlib.sha256(parent.read_bytes()).hexdigest()})
        print(ticker, report['source_id'], 'attachments:', len(attachments), flush=True)
    if rows:
        index_path = ROOT / 'attachment_index.csv'
        if index_path.exists():
            with index_path.open(encoding='utf-8-sig', newline='') as stream:
                existing = list(csv.DictReader(stream))
            replaced = {(r['company_code'], r['report_id']) for r in rows}
            rows = [r for r in existing if (r['company_code'], r['report_id']) not in replaced] + rows
        with (ROOT / 'attachment_index.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    if args.download_selected:
        indexed = {(r['company_code'], r['report_id'], r['source_url']): r for r in rows}
        for item in selected:
            evidence = indexed[(item['company_code'], item['report_id'], item['source_url'])]
            folder = ROOT / item['company_code'] / item['report_id']
            pdf = folder / 'financial_report.pdf'
            if not pdf.exists():
                content = get(item['source_url'])
                (folder / 'financial_report.response.bin').write_bytes(content)
                pdf.write_bytes(pdf_payload(content))
                (folder / 'evidence.json').write_text(json.dumps(dict(evidence,
                    sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                    fetched_at=datetime.now(ISTANBUL).isoformat()), ensure_ascii=False, indent=2), encoding='utf-8')
            from pypdf import PdfReader
            (folder / 'pages.json').write_text(json.dumps(
                [{'page': index + 1, 'text': page.extract_text() or ''}
                 for index, page in enumerate(PdfReader(pdf).pages)], ensure_ascii=False), encoding='utf-8')
            print(item['company_code'], 'PDF archived', flush=True)


if __name__ == '__main__':
    main()

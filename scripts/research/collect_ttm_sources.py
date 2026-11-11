"""Resume the explicit measurement backlog, with shared KAP cooldown and no retries."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import uuid
import re
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from scripts.collect_peer_financials import CarefulClient
from scripts.archive_capital_support import pdf_payload
from src.providers.kap_capital import ISTANBUL

ROOT = Path('outputs/financial_notes')
PROGRESS = Path('outputs/ttm_source_collection')


def choose_attachment(links, scope, currency='TRY'):
    links = list({row['url']: row for row in links}.values())
    candidates = [r for r in links if not any(s in r['label'].casefold()
                  for s in ('english', 'eng.', 'eng_', 'eng-', 'cmb', 'faaliyet'))
                  and not re.search(r'(?:^|[\s_.()\[\]-])(?:eng|en|ing|ingilizce)(?:[\s_.()\[\]-]|$)',
                                    r['label'].casefold().replace('i\u0307','i'))]
    preferred = [r for r in candidates if any(s in r['label'].casefold()
                 for s in ('finansal', 'financial', 'tfrs', 'dipnot', 'spk', 'rapor'))]
    candidates = preferred or candidates
    if scope == 'consolidated':
        scoped = [r for r in candidates if 'konsolide' in r['label'].casefold()
                  and 'olmayan' not in r['label'].casefold()]
    else:
        scoped = [r for r in candidates if 'konsolide olmayan' in r['label'].casefold()
                  or 'solo' in r['label'].casefold()]
    candidates = scoped or candidates
    if currency=='TRY':
        explicit=[r for r in candidates if re.search(r'(?:^|[\s_.-])(?:tl|try)(?:[\s_.-]|$)',r['label'].casefold())]
        candidates=explicit or candidates
    if len(candidates) != 1:
        raise ValueError('Ambiguous financial PDF attachment; manual review required')
    return candidates[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--source-list',type=Path,default=Path('outputs/ttm_measurement_review/remaining_measurement_documents.csv'))
    args = parser.parse_args()
    PROGRESS.mkdir(parents=True, exist_ok=True)
    if (PROGRESS/'latest_run.json').exists():
        (PROGRESS/f'prior_run_{uuid.uuid4().hex[:10]}.json').write_bytes((PROGRESS/'latest_run.json').read_bytes())
    source = args.source_list
    with source.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    # Financial issuers can recover nominal TTM once all source periods are proved.
    banks = {'AKBNK', 'GARAN', 'ISCTR', 'YKBNK', 'DSTKF'}
    rows.sort(key=lambda r: (r['company_code'] not in banks, -int(r['affected_cut_count']),
                             r['company_code'], r['period_end']))
    seen, log = set(), []
    client = CarefulClient(Path('.cache/kap'))
    completed = 0
    for row in rows:
        key = row['company_code'], row['report_id']
        if key in seen:
            continue
        seen.add(key)
        folder = ROOT/key[0]/key[1]
        folder.mkdir(parents=True, exist_ok=True)
        parent, pdf = folder/'notice.html', folder/'financial_report.pdf'
        cached=all((folder/name).exists() for name in ('notice.html','financial_report.pdf','evidence.json','pages.json'))
        event = dict(company_code=key[0], report_id=key[1], period_end=row['period_end'])
        try:
            if not parent.exists():
                parent.write_bytes(client.request('GET', row['source_url']).content)
            soup = BeautifulSoup(parent.read_bytes(), 'html.parser')
            expected = datetime.fromisoformat(row['published_at']).strftime('%d.%m.%Y %H:%M:%S')
            if expected not in soup.get_text(' ', strip=True):
                raise ValueError('Publication time does not match requested financial report')
            links = [dict(url=a['href'], label=a.get_text(' ', strip=True))
                     for a in soup.find_all('a', href=True) if '/api/file/download/' in a['href']]
            (folder/'attachments.json').write_text(json.dumps(links, ensure_ascii=False, indent=2), encoding='utf-8')
            previous=folder/'evidence.json'
            prior=json.loads(previous.read_text(encoding='utf-8')) if previous.exists() else None
            proved_link=next((r for r in links if prior and r['url']==prior.get('source_url')),None)
            link = proved_link if proved_link and pdf.exists() else choose_attachment(links, row['scope'],row['currency'])
            if not pdf.exists():
                response = client.request('GET', link['url']).content
                content = pdf_payload(response)
                # Validate readability before the final PDF/evidence names appear.
                from io import BytesIO
                if not PdfReader(BytesIO(content)).pages:
                    raise ValueError('Empty financial PDF')
                (folder/'financial_report.response.bin').write_bytes(response)
                pdf.write_bytes(content)
            evidence = dict(company_code=key[0], report_id=key[1], period_end=row['period_end'],
                scope=row['scope'], published_at=datetime.fromisoformat(row['published_at']).isoformat(),
                label=link['label'], source_url=link['url'], parent_url=row['source_url'],
                sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                parent_sha256=hashlib.sha256(parent.read_bytes()).hexdigest(),
                fetched_at=datetime.now(ISTANBUL).isoformat())
            existing = folder/'evidence.json'
            if existing.exists():
                old = json.loads(existing.read_text(encoding='utf-8'))
                if old.get('sha256') != evidence['sha256'] or old.get('report_id') != key[1]:
                    raise ValueError('Existing archive evidence conflicts; no overwrite')
            else:
                existing.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
            pages = folder/'pages.json'
            if not pages.exists():
                pages.write_text(json.dumps([dict(page=i+1, text=p.extract_text() or '')
                    for i,p in enumerate(PdfReader(pdf).pages)], ensure_ascii=False), encoding='utf-8')
            event['status'] = 'CACHED' if cached else 'ARCHIVED'
            completed += 1
            print(key[0], key[1], event['status'], completed, '/', len(rows), flush=True)
        except Exception as exc:
            event.update(status='STOPPED', error=str(exc))
            print(key[0], key[1], 'STOPPED', str(exc), flush=True)
            log.append(event)
            (PROGRESS/'latest_run.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
            # An ambiguous document is left pending; access/network failures stop.
            if not isinstance(exc, ValueError):
                raise
            continue
        log.append(event)
        (PROGRESS/'latest_run.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
        if args.limit and completed >= args.limit:
            break


if __name__ == '__main__':
    main()

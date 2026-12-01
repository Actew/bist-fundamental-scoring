"""Collect KAP financial notes, TTM backlog and explicit supporting reports.

Each task retains its original source selection, cooldown and archive format.
Use --help before selecting a task; no task is run implicitly during import.
"""
import argparse
import csv
from datetime import datetime
import hashlib
import json
import re
import sys
import time
import uuid
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from scripts.build_bist30_kap_dataset import CarefulClient, PEER_ROOT, pdf_payload, retry_not_before, sha256
from scripts.research import run_tool
from src.cli import run_main
from src.providers.kap_capital import ISTANBUL

ROOT = Path('data/financial_notes')
TTM_PROGRESS = Path('data/ttm_source_collection')
PEER_ANNUAL = {'GARFA':1384762, 'LIDFA':1394194, 'AGHOL':1401791, 'ALARK':1403943,
               'DOHOL':1400523, 'KLGYO':1397833, 'OZKGY':1403913}


def collect_notes(argv=None):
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
    args = parser.parse_args(argv)
    ROOT.mkdir(parents=True, exist_ok=True)
    access_path = Path('data/kap_capital_scope/access_status.json')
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

def collect_ttm_sources(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--source-list',type=Path,default=Path('outputs/ttm_measurement_review/remaining_measurement_documents.csv'))
    args = parser.parse_args(argv)
    TTM_PROGRESS.mkdir(parents=True, exist_ok=True)
    if (TTM_PROGRESS/'latest_run.json').exists():
        (TTM_PROGRESS/f'prior_run_{uuid.uuid4().hex[:10]}.json').write_bytes((TTM_PROGRESS/'latest_run.json').read_bytes())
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
            (TTM_PROGRESS/'latest_run.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
            # An ambiguous document is left pending; access/network failures stop.
            if not isinstance(exc, ValueError):
                raise
            continue
        log.append(event)
        (TTM_PROGRESS/'latest_run.json').write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
        if args.limit and completed >= args.limit:
            break

def collect_fx_cash_support(argv=None):
    parser = argparse.ArgumentParser(description='Archive two official English counterparts to clarify outstanding CF policies.')
    parser.parse_args(argv)
    client=CarefulClient(Path('.cache/kap'))
    for company,rid,marker in [('THYAO','1565996','İng'),('PGSUS','1605480',' EN.')]:
        source=Path('data/financial_notes')/company/rid
        links=json.loads((source/'attachments.json').read_text(encoding='utf-8'))
        candidates={r['url']:r for r in links if marker in r['label']}
        if len(candidates)!=1:raise ValueError('Ambiguous official English counterpart')
        link=next(iter(candidates.values()))
        folder=Path('data/fx_cash_support')/company/rid;folder.mkdir(parents=True,exist_ok=True)
        pdf=folder/'english_report.pdf'
        if not pdf.exists():
            response=client.request('GET',link['url']).content
            content=pdf_payload(response)
            pdf.write_bytes(content)
            (folder/'response.bin').write_bytes(response)
        pages=folder/'pages.json'
        if not pages.exists():pages.write_text(json.dumps([dict(page=i+1,text=p.extract_text() or '') for i,p in enumerate(PdfReader(pdf).pages)],ensure_ascii=False),encoding='utf-8')
        proof=dict(source_url=link['url'],label=link['label'],parent_path=(source/'notice.html').as_posix(),
                   parent_sha256=hashlib.sha256((source/'notice.html').read_bytes()).hexdigest(),
                   sha256=hashlib.sha256(pdf.read_bytes()).hexdigest())
        (folder/'evidence.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
        print(company,rid,'ARCHIVED',flush=True)

def collect_peer_reviews(argv=None):
    parser = argparse.ArgumentParser(description='Archive dated 2024 annual KAP notices for the seven candidate reviews.')
    parser.parse_args(argv)
    client=CarefulClient(Path('.cache/kap'))
    for ticker,rid in PEER_ANNUAL.items():
        folder=PEER_ROOT/'reviews'/ticker;folder.mkdir(parents=True,exist_ok=True)
        metadata=[]
        for cache in Path('.cache/kap/disclosures').glob('2025-01-01*.json'):
            metadata.extend(r for r in json.loads(cache.read_text(encoding='utf-8')) if r.get('disclosureIndex')==rid)
        if not metadata or any(ticker not in str(r.get('stockCodes','')).replace(',',' ').split()
                               or r.get('year')!=2024 or r.get('period')!=4
                               or r.get('subject')!='Finansal Rapor' for r in metadata):
            raise ValueError(f'Annual financial filing identity not verified: {ticker} {rid}')
        url=f'https://www.kap.org.tr/tr/Bildirim/{rid}'
        parent=folder/'notice.html'
        if not parent.exists():parent.write_bytes(client.request('GET',url).content)
        soup=BeautifulSoup(parent.read_bytes(),'html.parser')
        links=[dict(label=a.get_text(' ',strip=True),url=a['href']) for a in soup.find_all('a',href=True) if '/api/file/download/' in a['href']]
        (folder/'attachments.json').write_text(json.dumps(links,ensure_ascii=False,indent=2),encoding='utf-8')
        # Explicitly select a Turkish report; index all links for manual verification.
        candidates=[a for a in links if not any(k in a['label'].lower() for k in ['eng','english','cmb'])]
        if not candidates:
            print(ticker,'no Turkish PDF found',flush=True);continue
        link=candidates[0];pdf=folder/'annual.pdf'
        if not pdf.exists():
            body=client.request('GET',link['url']).content
            (folder/'annual.response.bin').write_bytes(body);pdf.write_bytes(pdf_payload(body))
        (folder/'pages.json').write_text(json.dumps([dict(page=i+1,text=p.extract_text() or '') for i,p in enumerate(PdfReader(pdf).pages)],ensure_ascii=False),encoding='utf-8')
        evidence=dict(ticker=ticker,report_id=rid,parent_url=url,parent_sha256=sha256(parent),source_url=link['url'],pdf_sha256=sha256(pdf))
        (folder/'evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        print(ticker,'annual review source archived',flush=True)

def main(argv=None):
    """Select one collection task; help never starts an HTTP request."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    commands = {'notes': collect_notes, 'ttm': collect_ttm_sources, 'fx-cash': collect_fx_cash_support, 'peer-reviews': collect_peer_reviews}
    # Retain the original command's flags and default operation.
    if not tokens or (tokens[0] not in commands and tokens[0] not in ('-h', '--help')):
        return collect_notes(tokens)
    return run_tool(commands, argv=tokens, passthrough=tuple(commands))


if __name__ == '__main__':
    run_main(main)

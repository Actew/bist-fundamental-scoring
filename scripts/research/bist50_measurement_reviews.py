"""Measurement-basis reviews for the BIST 50 profile's new companies.

download: archive the KAP notice and its financial-report PDF for every
          unreviewed filing (period end on/after --since) of companies outside
          the base BIST 30 catalog, into data/financial_notes_bist50/<code>/<id>/.
          Waits 6 s after each request; stops on HTTP 403/429 without retrying.
          Already archived files are kept, so the command can be resumed.
turkish-copies: for archived filings whose chosen PDF is an English translation
          (first page in English) while the notice holds exactly one other PDF,
          archive that other PDF into a NEW notes folder (default
          data/financial_notes_bist50_turkish). Kept only if its first page is
          Turkish; marked with TRANSLATION_RULE. The original archive is untouched.
review:   look for the same dated purchasing-power evidence the BIST 30 review
          uses (header, dated policy, or nominal policy) and write
          review_results.csv. With --append-config, append only new matched rows
          to config/report_measurement_reviews.toml; existing rows are untouched.
"""
import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import time

from src.cli import run_main

ROOT = Path(__file__).resolve().parents[2]
NOTES = Path('data/financial_notes_bist50')
KAP_DATASET = Path('data/bist50_financial_inputs_20261124/kap_dataset')
REVIEWS = Path('config/report_measurement_reviews.toml')
PAUSE_SECONDS = 6
SHARED_GATE = Path('data/kap_capital_scope/access_status.json')


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def target_reports(since, kap_dataset=KAP_DATASET, reviews_path=REVIEWS):
    from src.providers.kap_dataset import load_financial_reports
    from src.providers.measurement_basis import parsed_measurement_reviews
    from src.sectors import load_sector_catalog
    reviewed = {(r['company_code'], r['report_id'], r['scope'])
                for r in parsed_measurement_reviews(Path(reviews_path).read_bytes())['reviews']}
    base = set(load_sector_catalog().company_codes)
    reports = [r for r in load_financial_reports(kap_dataset)
               if r.company_ticker not in base and r.period_end.isoformat() >= since
               and (r.company_ticker, r.source_report_id, scope(r)) not in reviewed]
    return sorted(reports, key=lambda r: (r.company_ticker, r.period_end, r.source_report_id))


def scope(report):
    return 'consolidated' if report.is_consolidated else 'solo'


def folder_for(report, notes=NOTES):
    return Path(notes) / report.company_ticker / report.source_report_id


def notice_attachments(html):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    for node in soup(['script', 'style']):
        node.decompose()
    links = [dict(url=a['href'], label=a.get_text(' ', strip=True))
             for a in soup.find_all('a', href=True) if '/api/file/download/' in a['href']]
    return soup.get_text(' ', strip=True), links


FALLBACK_RULE = 'bilingual_turkish_fallback'
TURKISH_WORDS = ('finansal', 'dipnot')
ENGLISH_WORDS = ('financial', 'statements', 'notes')


def turkish_report_fallback(links):
    """Pick the Turkish copy when a notice holds one report in Turkish and its English translation(s).

    Used only after the shared chooser refuses; picks are marked with FALLBACK_RULE in
    evidence.json, download_log.csv and review_results.csv.
    """
    unique = list({row['url']: row for row in links}.values())
    has = lambda row, words: any(w in row['label'].casefold() for w in words)
    turkish = [r for r in unique if has(r, TURKISH_WORDS) and not has(r, ENGLISH_WORDS)]
    others = [r for r in unique if r not in turkish]
    if len(turkish) == 1 and others and all(has(r, ENGLISH_WORDS) and not has(r, TURKISH_WORDS) for r in others):
        return turkish[0]
    raise ValueError('No single Turkish financial report attachment')


TRANSLATION_RULE = 'turkish_copy_of_english_translation'
TURKISH_NOTES = Path('data/financial_notes_bist50_turkish')


def first_page_language(text):
    """'en' for an English statement cover, 'tr' for a Turkish one, else ''."""
    plain = ' '.join(text[:1500].casefold().split())
    english = 'convenience translation' in plain or 'financial statements' in plain
    turkish = any(w in plain for w in ('finansal', 'tablolar', 'bilanço', 'dipnot'))
    return 'en' if english and not turkish else 'tr' if turkish and not english else ''


def other_attachment(links, chosen_url):
    """The single other PDF of a two-attachment notice, or None."""
    unique = list({row['url']: row for row in links}.values())
    others = [row for row in unique if row['url'] != chosen_url]
    return others[0] if len(unique) == 2 and len(others) == 1 else None


def turkish_copies(args):
    import requests
    from pypdf import PdfReader
    from scripts.build_bist30_kap_dataset import pdf_payload, retry_not_before
    from src.providers.kap_capital import ISTANBUL
    source, target = Path(args.notes), Path(args.output_notes)
    status_path = target / 'access_status.json'
    _gate_open(status_path)
    session = requests.Session()
    session.headers.update({'User-Agent': 'BIST-Scoring-research/1.2', 'Referer': 'https://www.kap.org.tr/tr'})

    def get(url):
        response = session.get(url, timeout=(10, 60))
        if response.status_code in {403, 429}:
            now = datetime.now(ISTANBUL)
            target.mkdir(parents=True, exist_ok=True)
            status_path.write_text(json.dumps(dict(status_code=response.status_code, observed_at=now.isoformat(),
                retry_not_before=retry_not_before(response.headers.get('Retry-After', ''), now).isoformat()),
                indent=2), encoding='utf-8')
            raise RuntimeError(f'HTTP {response.status_code}; stopped without retry')
        response.raise_for_status()
        time.sleep(PAUSE_SECONDS)
        return response.content

    log = []
    for report in target_reports(args.since):
        old = folder_for(report, source)
        if not (old / 'pages.json').exists():
            continue
        pages = json.loads((old / 'pages.json').read_text(encoding='utf-8'))
        evidence = json.loads((old / 'evidence.json').read_text(encoding='utf-8'))
        if not pages or first_page_language(pages[0]['text']) != 'en':
            continue
        _, links = notice_attachments((old / 'notice.html').read_bytes())
        other = other_attachment(links, evidence['source_url'])
        row = dict(company_code=report.company_ticker, report_id=report.source_report_id,
                   period_end=report.period_end.isoformat(), scope=scope(report),
                   english_label=evidence['label'], turkish_label=other['label'] if other else '')
        new = folder_for(report, target)
        if other is None:
            row['status'] = 'NO_SINGLE_OTHER_ATTACHMENT'
        elif (new / 'evidence.json').exists():
            row['status'] = 'ALREADY_ARCHIVED'
        else:
            new.mkdir(parents=True, exist_ok=True)
            pdf = new / 'financial_report.pdf'
            pdf.write_bytes(pdf_payload(get(other['url'])))
            extracted = [{'page': i + 1, 'text': page.extract_text() or ''} for i, page in enumerate(PdfReader(pdf).pages)]
            if not extracted or first_page_language(extracted[0]['text']) != 'tr':
                pdf.unlink()
                row['status'] = 'OTHER_ATTACHMENT_NOT_TURKISH'
            else:
                (new / 'notice.html').write_bytes((old / 'notice.html').read_bytes())
                (new / 'pages.json').write_text(json.dumps(extracted, ensure_ascii=False), encoding='utf-8')
                (new / 'evidence.json').write_text(json.dumps(dict(
                    company_code=report.company_ticker, report_id=report.source_report_id, scope=scope(report),
                    period_end=report.period_end.isoformat(), published_at=report.published_at.isoformat(),
                    label=other['label'], attachment_rule=TRANSLATION_RULE, replaced_label=evidence['label'],
                    source_url=other['url'], parent_url=report.source_url, sha256=sha256(pdf),
                    parent_sha256=sha256(new / 'notice.html'), fetched_at=datetime.now(ISTANBUL).isoformat()),
                    ensure_ascii=False, indent=2), encoding='utf-8')
                row['status'] = 'ARCHIVED_TURKISH_COPY'
        log.append(row)
        print(f"{len(log)} {row['company_code']} {row['report_id']} {row['status']}", flush=True)
    target.mkdir(parents=True, exist_ok=True)
    write_csv(target / 'translation_log.csv', log)


def _gate_open(status_path):
    for path in (SHARED_GATE, status_path):
        if path.exists():
            until = datetime.fromisoformat(json.loads(path.read_text(encoding='utf-8'))['retry_not_before'])
            if datetime.now(until.tzinfo) < until:
                raise RuntimeError(f'KAP cooldown recorded in {path} until {until.isoformat()}')


def download(args):
    import requests
    from pypdf import PdfReader
    from scripts.build_bist30_kap_dataset import pdf_payload, retry_not_before
    from scripts.research.collect_financial_notes import choose_attachment
    from src.providers.kap_capital import ISTANBUL
    notes = Path(args.notes)
    notes.mkdir(parents=True, exist_ok=True)
    status_path = notes / 'access_status.json'
    _gate_open(status_path)
    session = requests.Session()
    session.headers.update({'User-Agent': 'BIST-Scoring-research/1.2', 'Referer': 'https://www.kap.org.tr/tr'})

    def get(url):
        response = session.get(url, timeout=(10, 60))
        if response.status_code in {403, 429}:
            now = datetime.now(ISTANBUL)
            status_path.write_text(json.dumps(dict(status_code=response.status_code, observed_at=now.isoformat(),
                retry_not_before=retry_not_before(response.headers.get('Retry-After', ''), now).isoformat()),
                indent=2), encoding='utf-8')
            raise RuntimeError(f'HTTP {response.status_code}; stopped without retry')
        response.raise_for_status()
        time.sleep(PAUSE_SECONDS)
        return response.content

    reports = target_reports(args.since)
    if args.limit:
        reports = reports[:args.limit]
    log = []
    for number, report in enumerate(reports, start=1):
        folder = folder_for(report, notes)
        pdf, parent, pages, evidence = (folder / 'financial_report.pdf', folder / 'notice.html',
                                        folder / 'pages.json', folder / 'evidence.json')
        status = 'ARCHIVED'
        if not evidence.exists():
            folder.mkdir(parents=True, exist_ok=True)
            if not parent.exists():
                parent.write_bytes(get(report.source_url))
            text, links = notice_attachments(parent.read_bytes())
            expected = report.published_at.astimezone(ISTANBUL).strftime('%d.%m.%Y %H:%M:%S')
            if expected not in text:
                status = 'PUBLICATION_TIME_MISMATCH'
            else:
                rule = 'shared_chooser'
                try:
                    chosen = choose_attachment(links, scope(report), report.currency)
                except ValueError:
                    try:
                        chosen, rule = turkish_report_fallback(links), FALLBACK_RULE
                    except ValueError:
                        status = 'AMBIGUOUS_OR_MISSING_PDF'
                        chosen = None
                if chosen is not None:
                    pdf.write_bytes(pdf_payload(get(chosen['url'])))
                    pages.write_text(json.dumps([{'page': i + 1, 'text': page.extract_text() or ''}
                                                 for i, page in enumerate(PdfReader(pdf).pages)],
                                                ensure_ascii=False), encoding='utf-8')
                    evidence.write_text(json.dumps(dict(
                        company_code=report.company_ticker, report_id=report.source_report_id, scope=scope(report),
                        period_end=report.period_end.isoformat(), published_at=report.published_at.isoformat(),
                        label=chosen['label'], attachment_rule=rule, source_url=chosen['url'],
                        parent_url=report.source_url,
                        sha256=sha256(pdf), parent_sha256=sha256(parent),
                        fetched_at=datetime.now(ISTANBUL).isoformat()), ensure_ascii=False, indent=2), encoding='utf-8')
                    status = 'ARCHIVED_FALLBACK' if rule == FALLBACK_RULE else status
        log.append(dict(company_code=report.company_ticker, report_id=report.source_report_id,
                        period_end=report.period_end.isoformat(), scope=scope(report), status=status))
        print(f'{number}/{len(reports)} {report.company_ticker} {report.source_report_id} {status}', flush=True)
    write_csv(notes / 'download_log.csv', log)


def write_csv(path, rows):
    if not rows:
        return
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def review_report(report, folder):
    """Return (status, review row or None) using the BIST 30 review's evidence rules."""
    from src.providers.measurement_basis import (header_proves_restated_date, policy_proves_nominal_date,
                                                 policy_proves_restated_date)
    pdf, parent, pages, evidence_path = (folder / 'financial_report.pdf', folder / 'notice.html',
                                         folder / 'pages.json', folder / 'evidence.json')
    if not all(p.exists() for p in (pdf, parent, pages, evidence_path)):
        return 'NOT_ARCHIVED', None
    evidence = json.loads(evidence_path.read_text(encoding='utf-8'))
    if (evidence['report_id'] != report.source_report_id or evidence['company_code'] != report.company_ticker
            or evidence['scope'] != scope(report) or evidence['parent_url'] != report.source_url
            or sha256(pdf) != evidence['sha256'] or sha256(parent) != evidence['parent_sha256']):
        return 'EVIDENCE_IDENTITY_MISMATCH', None
    if report.currency != 'TRY':
        return 'NOT_TRY', None
    extracted = json.loads(pages.read_text(encoding='utf-8'))
    regime, kind = 'restated', 'header'
    match = next((p for p in extracted if header_proves_restated_date(p['text'], report.period_end)), None)
    if match is None:
        match = next((p for p in extracted if policy_proves_restated_date(p['text'], report.period_end)), None)
        kind = 'dated_policy'
    if match is None:
        match = next((p for p in extracted if policy_proves_nominal_date(p['text'], report.period_end)), None)
        regime = 'nominal'
    if match is None:
        return 'NO_DATED_EVIDENCE', None
    relative = lambda p: p.resolve().relative_to(ROOT).as_posix()
    row = dict(company_code=report.company_ticker, report_id=report.source_report_id,
               period_end=report.period_end.isoformat(), scope=scope(report), currency=report.currency,
               unit_multiplier=report.unit_multiplier, published_at=report.published_at.isoformat(),
               regime=regime, measurement_date=report.period_end.isoformat() if regime == 'restated' else '',
               basis_page=match['page'], source_url=evidence['source_url'], parent_url=report.source_url,
               pdf_path=relative(pdf), parent_path=relative(parent), pages_path=relative(pages),
               sha256=sha256(pdf), parent_sha256=sha256(parent), pages_sha256=sha256(pages))
    if regime == 'restated' and kind == 'dated_policy':
        row['basis_evidence_kind'] = kind
    return regime.upper(), row


def toml_rows(rows):
    text = []
    for row in rows:
        text.append('\n[[reviews]]')
        text.extend(f'{key} = {json.dumps(value, ensure_ascii=False)}' for key, value in row.items())
    return '\n'.join(text) + '\n'


def append_reviews(rows, reviews_path=REVIEWS):
    """Append rows after the existing text; refuse duplicates and verify the result parses."""
    from src.providers.measurement_basis import parsed_measurement_reviews
    path = Path(reviews_path)
    before = path.read_bytes()
    existing = parsed_measurement_reviews(before)['reviews']
    keys = {(r['company_code'], r['report_id'], r['scope']) for r in existing}
    new = [r for r in rows if (r['company_code'], r['report_id'], r['scope']) not in keys]
    if not new:
        return 0
    text = before.decode('utf-8')
    path.write_bytes((text if text.endswith('\n') else text + '\n').encode('utf-8') + toml_rows(new).encode('utf-8'))
    after = parsed_measurement_reviews(path.read_bytes())['reviews']
    if after[:len(existing)] != existing or len(after) != len(existing) + len(new):
        path.write_bytes(before)
        raise ValueError('Appending changed existing reviews; file restored')
    return len(new)


def review(args):
    notes = Path(args.notes)
    results, rows = [], []
    for report in target_reports(args.since):
        folder = folder_for(report, notes)
        status, row = review_report(report, folder)
        evidence = folder / 'evidence.json'
        rule = json.loads(evidence.read_text(encoding='utf-8')).get('attachment_rule', '') if evidence.exists() else ''
        results.append(dict(company_code=report.company_ticker, report_id=report.source_report_id,
                            period_end=report.period_end.isoformat(), scope=scope(report), status=status,
                            basis_page=row['basis_page'] if row else '', attachment_rule=rule))
        if row:
            rows.append(row)
    write_csv(notes / 'review_results.csv', results)
    counts = {}
    for r in results:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    appended = append_reviews(rows) if args.append_config else 0
    print(json.dumps(dict(filings=len(results), statuses=counts, matched_rows=len(rows), appended=appended)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('download', 'turkish-copies', 'review'):
        p = sub.add_parser(name)
        p.add_argument('--since', default='2024-03-31', help='first period end to cover (YYYY-MM-DD)')
        p.add_argument('--notes', type=Path, default=NOTES)
        if name == 'download':
            p.add_argument('--limit', type=int, default=0, help='archive only the first N filings')
        elif name == 'turkish-copies':
            p.add_argument('--output-notes', type=Path, default=TURKISH_NOTES,
                           help='new folder for the Turkish copies')
        else:
            p.add_argument('--append-config', action='store_true',
                           help=f'append new matched rows to {REVIEWS.as_posix()}')
    args = parser.parse_args(argv)
    {'download': download, 'turkish-copies': turkish_copies, 'review': review}[args.command](args)


if __name__ == '__main__':
    run_main(main)

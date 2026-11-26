"""Dated, statement-specific evidence for historical TRY presentation of FX flows."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup
from src.file_io import data_path
from src.providers.price_index import normalized

ROOT=Path(__file__).resolve().parents[2]
REVIEWS=ROOT/'config/fx_measurement_reviews.json'
INCOME_METRICS=('REVENUE_TTM','NET_INCOME_TTM','OPERATING_PROFIT_TTM')


def compact(text):
    return re.sub(r'\s+','',normalized(text))


def income_policy(text):
    """Recognize a specific presentation policy, never a balance closing-rate rule."""
    text=compact(text)
    if 'gelirvegiderleriseislemleringerceklestigitarihinkuruyla(tarihselkur)' in text:
        return 'transaction_or_period_average'
    if ('konsolidekarveyazarartablolari' in text and 'ortalama' in text
            and re.search(r'ortalama.{0,120}dovizkurlarikullanilaraktl',text)):
        return 'period_average'
    if ('gelirvegiderkalemleriilgiliislemtarihindekikayitlikurlarkullanilarak' in text
            and 'avro' in text and 'tl' in text):
        return 'transaction_date'
    if ('karveyazararvedigerkapsamligelirtablosuaylikortalamadovizkurlari' in text
            and 'sunumamacliyenidenduzenlemeyapilmamistir' in text):
        return 'monthly_average'
    if 'gelirvegiderlerdedoneminortalamadovizkurlarikullanilaraktl' in text:
        return 'period_average'
    return ''


def cash_policy(text):
    text=compact(text)
    if ('konsolidenakitakistablolarindagosterilenavrotutarlar' in text
            and 'islemtarihindekikurlarkullanilaraktl' in text):
        return 'transaction_date'
    if ('nakitakistablosu' in text and 'oncelikleabddolarifinansaltablolari' in text
            and 'sonrailgilikurlarkullanilaraktl' in text):
        return 'functional_currency_then_reported_try'
    if ('nakitakistablosununfonksiyonelparabirimindensunumparabiriminecevriminden' in text
            and 'farklarnakitakistablosundacevrimfarkiolarakgosterilmektedir' in text):
        return 'functional_to_presentation_separate_fx'
    return ''


def unchanged_policy(text):
    return 'muhasebepolitikalarindaherhangibirdegisiklikyapmamistir' in compact(text)


def policy_continuity(pages,annual_end):
    pieces=[compact(p['text']) for p in pages]
    body=''.join(pieces)
    declared=[m[1] for m in re.finditer(r'31aralik(20\d{2})',body)
              if 'muhasebepolitikalariylaaynidir' in body[m.end():m.end()+220].split('31aralik')[0]]
    if any(int(y)!=annual_end.year for y in declared):
        raise ValueError('Conflicting annual-policy year reference; no automatic correction')
    match=re.search(rf'31aralik{annual_end.year}.{{0,650}}muhasebepolitikalariylatutarliolanmuhasebepolitikalarininuygulanmasisuretiyle',body)
    if not match:raise ValueError('No explicit dated annual-policy continuity attestation')
    offset=0;source_pages=[]
    for page,piece in zip(pages,pieces):
        if offset<match.end() and offset+len(piece)>match.start():source_pages.append(page['page'])
        offset+=len(piece)
    return dict(annual_period_end=annual_end.isoformat(),pages=source_pages)


def load_verified_review(report, *, reviews_path=REVIEWS, archive_root=ROOT):
    """Return the exact reviewed row only while every document/policy still matches."""
    spec=json.loads(Path(reviews_path).read_text(encoding='utf-8'))
    if spec['schema_version']!=1:raise ValueError('Unsupported FX review schema')
    matches=[r for r in spec['reviews'] if r['company_code']==report.company_ticker
             and r['report_id']==report.source_report_id
             and r['scope']==('consolidated' if report.is_consolidated else 'solo')]
    if len(matches)!=1:raise ValueError('Missing or duplicate FX review')
    row=matches[0]
    if (row['period_end']!=report.period_end.isoformat() or row['currency']!=report.currency
            or row['unit_multiplier']!=report.unit_multiplier or row['currency']!='TRY'
            or datetime.fromisoformat(row['published_at'])!=report.published_at
            or report.published_at>report.available_at or row['source_url']!=report.source_url):
        raise ValueError('FX report metadata mismatch')
    documents={}
    for doc in row['documents']:
        if (doc['company_code']!=row['company_code'] or doc['scope']!=row['scope']
                or datetime.fromisoformat(doc['published_at'])>report.published_at
                or not doc['parent_url'].endswith('/'+doc['report_id'])):
            raise ValueError('FX policy document is from another issuer/scope or the future')
        for path,digest in [('pdf_path','sha256'),('parent_path','parent_sha256'),('pages_path','pages_sha256')]:
            if hashlib.sha256(data_path(doc[path], root=archive_root).read_bytes()).hexdigest()!=doc[digest]:
                raise ValueError('FX evidence source changed')
        parent=BeautifulSoup(data_path(doc['parent_path'], root=archive_root).read_bytes(),'html.parser').get_text(' ',strip=True)
        if datetime.fromisoformat(doc['published_at']).strftime('%d.%m.%Y %H:%M:%S') not in parent:
            raise ValueError('FX policy publication not bound to official notice')
        documents[doc['report_id']]=(doc,json.loads(data_path(doc['pages_path'], root=archive_root).read_text(encoding='utf-8')))
    if report.source_report_id not in documents:raise ValueError('Current FX document missing')
    current_doc,current_pages=documents[report.source_report_id]
    if (current_doc['parent_url']!=report.source_url or current_doc['period_end']!=row['period_end']
            or datetime.fromisoformat(current_doc['published_at'])!=report.published_at):
        raise ValueError('Wrong current FX source/period/publication')
    body=''.join(compact(p['text']) for p in current_pages)
    currency_token={'USD':'abddolari','EUR':'avro'}.get(row['functional_currency'])
    if not currency_token or not re.search(r'(?:fonksiyonel|gecerli)parabirim.{0,100}'+currency_token,body):
        raise ValueError('Unsupported FX functional currency evidence')
    for evidence in row['policy_evidence']:
        if evidence['kind']=='depreciation_expense':
            from src.providers.cash_flow_evidence import corroborate_depreciation
            if evidence['report_id']!=report.source_report_id:raise ValueError('D&A corroboration must be in same filing')
            if corroborate_depreciation(report,current_pages)!=evidence['reconciliation']:
                raise ValueError('D&A expense corroboration changed')
            continue
        if evidence['kind'] not in {'income','cash_flow'}:raise ValueError('Unknown FX statement policy kind')
        doc,pages=documents[evidence['report_id']]
        page=next(p['text'] for p in pages if p['page']==evidence['page'])
        actual=income_policy(page) if evidence['kind']=='income' else cash_policy(page)
        if not actual or actual!=evidence['method']:raise ValueError('FX translation policy does not reconcile')
        if evidence['kind']=='cash_flow':
            from src.providers.cash_flow_evidence import cash_bridge
            if cash_bridge(report)!=evidence['cash_bridge']:
                raise ValueError('Published cash bridge not corroborated in current filing')
        if evidence['report_id']!=report.source_report_id:
            # Only explicit unchanged-policy attestation permits a prior annual
            # policy to support a condensed interim. It never borrows next FY.
            if doc['period_end']!=f'{report.year-1}-12-31' or report.period=='FY':
                raise ValueError('Annual FX policy inheritance not proved')
            if evidence['kind']=='cash_flow':
                from datetime import date
                if policy_continuity(current_pages,date(report.year-1,12,31))!=evidence['continuity']:
                    raise ValueError('Cash-flow policy continuity changed')
            elif not any(unchanged_policy(p['text']) for p in current_pages):
                raise ValueError('Annual FX policy inheritance not proved')
    expected=set(INCOME_METRICS)
    if any(e['kind']=='cash_flow' for e in row['policy_evidence']):
        expected.update(('CFO_TTM','D_AND_A_TTM'))
    if any(e['kind']=='depreciation_expense' for e in row['policy_evidence']):
        expected.add('D_AND_A_TTM')
    method=('same_filing_expense_reconciliation' if any(e['kind']=='depreciation_expense' for e in row['policy_evidence']) else
            'whole_cash_statement_translation' if 'CFO_TTM' in expected else '')
    if row['depreciation_method']!=method:raise ValueError('Depreciation approval method exceeds source evidence')
    if set(row['allowed_metrics'])!=expected:raise ValueError('FX metric approval exceeds statement evidence')
    if not any(e['kind']=='income' for e in row['policy_evidence']):raise ValueError('No FX income policy proof')
    return row

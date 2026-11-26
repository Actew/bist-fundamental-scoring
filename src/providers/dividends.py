"""Source-locked KAP cash-dividend schedules, not bank-payment confirmations."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

from bs4 import BeautifulSoup

from src.file_io import data_path
from src.normalization.financial_items import normalize_item_name
from src.normalization.numbers import parse_financial_number
from src.providers.kap_capital import ISTANBUL

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEWS = ROOT/'config/dividend_event_reviews.json'


def _date(value):
    return datetime.strptime(value.strip(), '%d.%m.%Y').date()


def parse_cash_dividend(content, *, security_code, ex_date, issuer_profile_id):
    """Select the traded class and exact confirmed installment; reject proposals."""
    soup = BeautifulSoup(content, 'html.parser')
    for element in soup(['script', 'style']): element.decompose()
    text = soup.get_text(' ', strip=True)
    if 'Kar Payı Dağıtım İşlemlerine İlişkin Bildirim' not in text:
        raise ValueError('Wrong disclosure template')
    issuer_links = [a for a in soup.find_all('a', href=True)
                    if re.search(r'/sirket-bilgileri/ozet/'+re.escape(issuer_profile_id)+r'-', a['href'])]
    if not any(security_code in re.split(r'[,\s]+',a.get_text(' ',strip=True)) for a in issuer_links):
        raise ValueError('Issuer identity mismatch')
    published = re.search(r'Gönderim Tarihi\s+(\d{2}\.\d{2}\.\d{4}\s+\d{2}:\d{2}:\d{2})', text)
    if not published: raise ValueError('Missing publication timestamp')
    published_at = datetime.strptime(published[1],'%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL)
    fields = {}
    for row in soup.find_all('tr'):
        cells = [c.get_text(' ',strip=True) for c in row.find_all(['td','th'],recursive=False)]
        if len(cells)==2:
            key=normalize_item_name(cells[0])
            if key in fields and fields[key]!=cells[1]: raise ValueError('Ambiguous scalar field')
            fields[key]=cells[1]
    approved=fields.get('kar payi dagitimi konusu gorusuldu mu?')
    # Punctuation is retained by the shared name normalizer.
    if approved is None:
        approved=next((v for k,v in fields.items() if k.startswith('kar payi dagitimi konusu gorusuldu')),None)
    if approved!='Görüşüldü' or fields.get('para birimi')!='TRY':
        raise ValueError('Schedule is not shareholder-approved TRY cash')
    meeting=next((v for k,v in fields.items() if 'genel kurul tarihi' in k),None)
    if not meeting or _date(meeting)>published_at.date(): raise ValueError('Unproved approval date')
    amount_rows, schedules = [], []
    for table in soup.find_all('table'):
        rows = [[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)]
                for tr in table.find_all('tr') if tr.find_parent('table') is table]
        if not rows: continue
        headers=[normalize_item_name(c) for c in rows[0]]
        if headers and headers[0]=='pay grup bilgileri' and len(headers)==7:
            if not (headers[2].startswith('1 tl nominal ') and headers[2].endswith('brut tl')):
                continue
            if not (headers[5].startswith('1 tl nominal ') and headers[5].endswith('net tl')): continue
            for cells in rows[1:]:
                if len(cells)==7 and security_code in [p.strip() for p in cells[0].split(',')]:
                    if 'islem gormuyor' in normalize_item_name(cells[0]): continue
                    amount_rows.append(cells)
        if len(headers)==5 and headers[0]=='odeme' and headers[2].startswith('kesinlesen'):
            for cells in rows[1:]:
                if len(cells)==5 and cells[2] and _date(cells[2])==ex_date: schedules.append(cells)
    if len(schedules)!=1: raise ValueError('Missing or ambiguous confirmed ex-date')
    schedule=schedules[0]
    amounts=[r for r in amount_rows if r[1]==schedule[0] and normalize_item_name(r[1])!='toplam']
    if len(amounts)!=1: raise ValueError('Missing or ambiguous traded installment')
    row=amounts[0]
    gross,gross_pct,tax,net,net_pct = [parse_financial_number(v) for v in row[2:]]
    if any(v is None or not v.is_finite() for v in (gross,gross_pct,tax,net,net_pct)):
        raise ValueError('Invalid dividend amount')
    if gross<=0 or not Decimal(0)<=net<=gross or not Decimal(0)<=tax<=100:
        raise ValueError('Inconsistent dividend amount')
    if abs(gross*100-gross_pct)>Decimal('0.00001') or abs(net*100-net_pct)>Decimal('0.00001'):
        raise ValueError('Nominal percentage and TL amount disagree')
    if abs(gross*(1-tax/100)-net)>Decimal('0.0000001'):
        raise ValueError('Reported net amount and withholding disagree')
    isin=re.search(r'\bTR[A-Z0-9]{10}\b',row[0])
    if not isin: raise ValueError('Missing share-class ISIN')
    payment,record=_date(schedule[3]),_date(schedule[4])
    if not published_at.date()<=ex_date<record<=payment:
        raise ValueError('Inconsistent knowledge/ex/record/payment dates')
    return dict(security_code=security_code,isin=isin[0],ex_date=ex_date,
                record_date=record,payment_date=payment,published_at=published_at,
                gross_per_unit=gross,net_per_unit=net,withholding_pct=tax,
                quoted_nominal_unit_try=Decimal(1),installment=schedule[0],share_class=row[0],
                approval_date=_date(meeting),is_update=fields.get('yapilan aciklama guncelleme mi'),
                is_correction=fields.get('yapilan aciklama duzeltme mi'))


@dataclass(frozen=True)
class CashDividendEvent:
    company_code: str
    security_code: str
    isin: str
    ex_date: date
    record_date: date
    payment_date: date
    gross_per_unit: Decimal
    net_per_unit: Decimal
    withholding_pct: Decimal
    quoted_nominal_unit_try: Decimal
    available_at: datetime
    source_id: str
    source_url: str
    source_sha256: str
    installment: str


def load_reviewed_dividends(*, reviews_path=DEFAULT_REVIEWS, archive_root=ROOT, as_of=None,
                            ticker_history_path=None):
    """Fail closed on changed evidence; knowledge time is never inferred from download."""
    if as_of is not None and as_of.tzinfo is None: raise ValueError('Aware as_of required')
    reviews_path=Path(reviews_path)
    if not reviews_path.exists(): return ()
    data=json.loads(reviews_path.read_text(encoding='utf-8'))
    if data.get('schema_version')!=1: raise ValueError('Unknown dividend review schema')
    events=[];seen=set()
    for row in data['events']:
        key=(row['company_code'],row['ex_date'])
        if key in seen: raise ValueError('Duplicate dividend event review')
        seen.add(key)
        path=data_path(row['source_path'], root=archive_root)
        if not path.is_relative_to(Path(archive_root).resolve()): raise ValueError('Source path escapes archive')
        content=path.read_bytes()
        if hashlib.sha256(content).hexdigest()!=row['source_sha256']: raise ValueError('Dividend source hash changed')
        if row['source_url']!=f"https://www.kap.org.tr/tr/Bildirim/{row['source_id']}":
            raise ValueError('Invalid official source identity')
        soup=BeautifulSoup(content,'html.parser')
        if not soup.find('a',href=f"/tr/Bildirim/{row['source_id']}"):
            raise ValueError('Disclosure ID mismatch')
        parsed=parse_cash_dividend(content,security_code=row['security_code'],
                    ex_date=date.fromisoformat(row['ex_date']),issuer_profile_id=row['issuer_profile_id'])
        for name in ('isin','record_date','payment_date','gross_per_unit','net_per_unit',
                     'withholding_pct','quoted_nominal_unit_try','installment'):
            if str(parsed[name])!=row[name]: raise ValueError('Review/source mismatch: '+name)
        if parsed['published_at'].isoformat()!=row['published_at']:
            raise ValueError('Publication timestamp mismatch')
        if row['company_code']!=row['security_code']:
            from src.providers.datastore_identity import DEFAULT_TICKER_HISTORY, load_datastore_ticker_history
            history=load_datastore_ticker_history(ticker_history_path or DEFAULT_TICKER_HISTORY,
                                                 archive_root=archive_root)
            identity=history.apply(dict(company_code=row['security_code']),parsed['ex_date'])
            if identity['company_code']!=row['company_code']: raise ValueError('Unproved dividend ticker alias')
        if as_of is not None and parsed['published_at']>as_of: continue
        events.append(CashDividendEvent(row['company_code'],row['security_code'],parsed['isin'],
            parsed['ex_date'],parsed['record_date'],parsed['payment_date'],parsed['gross_per_unit'],
            parsed['net_per_unit'],parsed['withholding_pct'],parsed['quoted_nominal_unit_try'],
            parsed['published_at'],row['source_id'],row['source_url'],row['source_sha256'],parsed['installment']))
    return tuple(events)

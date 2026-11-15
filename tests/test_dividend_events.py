"""Dividend evidence gates: class, installment, dates, source bytes and knowledge time."""
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json

import pytest

from src.providers.dividends import parse_cash_dividend, load_reviewed_dividends
from src.providers.kap_capital import ISTANBUL


def notice():
    return '''<a href="/tr/sirket-bilgileri/ozet/888-demo">DEMO</a>
    <a href="/tr/Bildirim/42">EN</a>
    Gönderim Tarihi 01.02.2026 18:30:00
    Kar Payı Dağıtım İşlemlerine İlişkin Bildirim
    <table>
    <tr><td>Para Birimi</td><td>TRY</td></tr>
    <tr><td>Konunun Gündemde Yer Aldığı Genel Kurul Tarihi</td><td>30.01.2026</td></tr>
    <tr><td>Kar Payı Dağıtımı Konusu Görüşüldü mü?</td><td>Görüşüldü</td></tr>
    </table><table>
    <tr><td>Pay Grup Bilgileri</td><td>Ödeme</td>
    <td>1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Brüt(TL)</td>
    <td>Brüt(%)</td><td>Stopaj Oranı(%)</td>
    <td>1 TL Nominal Değerli Paya Ödenecek Nakit Kar Payı - Net(TL)</td><td>Net(%)</td></tr>
    <tr><td>A Grubu, DEMO, TRADEMO00011</td><td>1. Taksit</td><td>10,0000000</td><td>1000</td><td>15</td><td>8,5000000</td><td>850</td></tr>
    <tr><td>A Grubu, DEMO, TRADEMO00011</td><td>2. Taksit</td><td>3,0000000</td><td>300</td><td>15</td><td>2,5500000</td><td>255</td></tr>
    <tr><td>A Grubu, DEMO, TRADEMO00011</td><td>TOPLAM</td><td>13</td><td>1300</td><td>15</td><td>11,05</td><td>1105</td></tr>
    <tr><td>B Grubu, İşlem Görmüyor, TREDEMO00011</td><td>2. Taksit</td><td>3</td><td>300</td><td>0</td><td>3</td><td>300</td></tr>
    </table><table><tr><td>Ödeme</td><td>Teklif Edilen Nakit Kar Payı Hak Kullanım Tarihi (1)</td>
    <td>Kesinleşen Nakit Kar Payı Hak Kullanım Tarihi (2)</td><td>Ödeme Tarihi (3)</td><td>Kayıt Tarihi (4)</td></tr>
    <tr><td>1. Taksit</td><td>16.03.2026</td><td>16.03.2026</td><td>18.03.2026</td><td>17.03.2026</td></tr>
    <tr><td>2. Taksit</td><td>30.09.2026</td><td>30.09.2026</td><td>02.10.2026</td><td>01.10.2026</td></tr></table>'''.encode('utf-8')


def parse(content):
    return parse_cash_dividend(content,security_code='DEMO',ex_date=date(2026,9,30),issuer_profile_id='888')


def registry(tmp_path):
    content=notice();parsed=parse(content)
    path=tmp_path/'notice.html';path.write_bytes(content)
    row={k:str(parsed[k]) for k in ('isin','ex_date','record_date','payment_date','gross_per_unit',
             'net_per_unit','withholding_pct','quoted_nominal_unit_try','installment')}
    row.update(company_code='DEMO',security_code='DEMO',source_id='42',issuer_profile_id='888',
               source_url='https://www.kap.org.tr/tr/Bildirim/42',source_path='notice.html',
               source_sha256=hashlib.sha256(content).hexdigest(),published_at=parsed['published_at'].isoformat())
    review=tmp_path/'reviews.json'
    review.write_text(json.dumps(dict(schema_version=1,events=[row])))
    return review,path,row


def test_traded_class_and_second_installment_are_selected_without_summing_total():
    result=parse(notice())
    assert result['gross_per_unit']==Decimal(3)
    assert result['net_per_unit']==Decimal('2.55')
    assert result['installment']=='2. Taksit'
    assert result['quoted_nominal_unit_try']==Decimal(1)
    assert result['record_date']==date(2026,10,1)
    assert result['payment_date']==date(2026,10,2)
    assert result['published_at']==datetime(2026,2,1,18,30,tzinfo=ISTANBUL)


@pytest.mark.parametrize('old,new',[
    ('Görüşüldü</td>','Görüşülmedi</td>'),
    ('<td>30.09.2026</td><td>02.10.2026','<td></td><td>02.10.2026'),
    ('<td>02.10.2026</td>','<td></td>'),
    ('<td>2,5500000</td>','<td>2,0000000</td>'),
    ('30.01.2026','30.03.2026'),
    ('TRY</td>','USD</td>'),
    ('1 TL Nominal','100 TL Nominal'),
    ('<td>01.10.2026</td>','<td></td>'),
])
def test_invalid_proposal_amount_and_date_evidence_stays_blocked(old,new):
    with pytest.raises(ValueError): parse(notice().decode().replace(old,new).encode())


def test_ambiguous_share_class_installment_is_not_first_match():
    content=notice().decode()
    start=content.index('<tr><td>A Grubu, DEMO',content.index('1. Taksit</td>'))
    end=content.index('</tr>',start)+5
    duplicated=content[:end]+content[start:end]+content[end:]
    with pytest.raises(ValueError,match='ambiguous traded'): parse(duplicated.encode())


def test_source_rounded_net_is_retained_instead_of_recomputed_from_tax_rate():
    # GUBRF-like source precision: the published seven-place net is authoritative.
    original='<td>3,0000000</td><td>300</td><td>15</td><td>2,5500000</td><td>255</td>'
    reported='<td>4,4910179</td><td>449,10179</td><td>15</td><td>3,8173652</td><td>381,73652</td>'
    result=parse(notice().decode().replace(original,reported).encode())
    assert result['gross_per_unit']==Decimal('4.4910179')
    assert result['net_per_unit']==Decimal('3.8173652')
    assert result['net_per_unit']!=result['gross_per_unit']*Decimal('0.85')


def test_wrong_issuer_is_rejected():
    with pytest.raises(ValueError,match='Issuer identity'):
        parse_cash_dividend(notice(),security_code='DEMO',ex_date=date(2026,9,30),issuer_profile_id='999')


@pytest.mark.parametrize('mutation',['html','amount','publication','disclosure_id','duplicate'])
def test_changed_source_or_review_is_not_silently_used(tmp_path,mutation):
    review,path,row=registry(tmp_path)
    if mutation=='html':path.write_bytes(path.read_bytes()+b'changed')
    if mutation=='amount':row['net_per_unit']='9'
    if mutation=='publication':row['published_at']='2026-01-01T00:00:00+03:00'
    if mutation=='disclosure_id':row.update(source_id='99',source_url='https://www.kap.org.tr/tr/Bildirim/99')
    review.write_text(json.dumps(dict(schema_version=1,events=[row,row] if mutation=='duplicate' else [row])))
    with pytest.raises(ValueError):load_reviewed_dividends(reviews_path=review,archive_root=tmp_path)


def test_schedule_is_hidden_before_publication_and_payment_date_is_not_ex_date(tmp_path):
    review,_,_=registry(tmp_path)
    assert not load_reviewed_dividends(reviews_path=review,archive_root=tmp_path,
                                      as_of=datetime(2026,2,1,18,29,tzinfo=ISTANBUL))
    event,=load_reviewed_dividends(reviews_path=review,archive_root=tmp_path,
                                  as_of=datetime(2026,2,1,18,30,tzinfo=ISTANBUL))
    assert event.ex_date!=event.payment_date
    with pytest.raises(ValueError):load_reviewed_dividends(reviews_path=review,archive_root=tmp_path,
                                                         as_of=datetime(2026,2,1))


@pytest.mark.parametrize('evidence_state', ['verified', 'missing', 'changed'])
def test_dividend_alias_proof_uses_same_archive_root_and_keeps_source_gate(tmp_path,evidence_state):
    archive=tmp_path/'archive';archive.mkdir()
    review,_,row=registry(archive)
    row['company_code']='CANON'
    review.write_text(json.dumps(dict(schema_version=1,events=[row])),encoding='utf-8')
    proof=b'%PDF-synthetic-identity-proof'
    if evidence_state!='missing':
        (archive/'identity.pdf').write_bytes(proof if evidence_state=='verified' else b'%PDF-changed')
    policy=tmp_path/'separate_code_policy.toml'
    policy.write_text('''version="test-identity"
[[aliases]]
source_code="DEMO"
company_code="CANON"
valid_from=2026-02-01
announcement_date=2026-01-30
source_url="https://www.borsaistanbul.com/files/example.pdf"
evidence_path="identity.pdf"
evidence_sha256="'''+hashlib.sha256(proof).hexdigest()+'''"
confirmation_url="https://www.kap.org.tr/tr/Bildirim/example"
confirmation_published_at="2026-02-01T09:00:00+03:00"
''',encoding='utf-8')
    if evidence_state!='verified':
        with pytest.raises(ValueError):
            load_reviewed_dividends(reviews_path=review,archive_root=archive,ticker_history_path=policy)
        return
    event,=load_reviewed_dividends(reviews_path=review,archive_root=archive,ticker_history_path=policy)
    assert event.company_code=='CANON' and event.security_code=='DEMO'
    assert event.gross_per_unit==Decimal(3) and event.net_per_unit==Decimal('2.55')
    assert event.payment_date==date(2026,10,2)

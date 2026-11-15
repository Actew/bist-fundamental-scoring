"""Offline capital review commands preserve evidence gates and PIT output rules."""
import csv
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from scripts.research import build_capital_timeline as tools
from src.providers.capital_timeline import CapitalTimelineEvent
from src.providers.kap_capital import ISTANBUL


def rows(path,values,fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields or list(values[0]))
        writer.writeheader();writer.writerows(values)


@pytest.mark.parametrize('task',[None,'reconcile','discrepancies','audit-scope','timeline'])
def test_help_has_no_source_reads_or_network_or_output(task,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    def deny(*_args,**_kwargs):raise AssertionError('Help started work')
    for name in ('reconcile_sources','review_discrepancies','audit_scope','build_timeline'):
        # The leaf parser must remain available, so prohibit its source readers.
        assert callable(getattr(tools,name))
    for name in ('load_financial_reports','load_share_counts','load_capital_observations','load_reviewed_capital_timeline'):
        monkeypatch.setattr(tools,name,deny)
    monkeypatch.setattr(requests.sessions.Session,'request',deny)
    with pytest.raises(SystemExit) as result:
        tools.main(([task] if task else [])+['--help'])
    assert result.value.code==0 and not list(tmp_path.iterdir())


def test_no_argument_call_retains_original_timeline_operation(monkeypatch):
    calls=[]
    monkeypatch.setattr(tools,'build_timeline',lambda argv:calls.append(argv))
    tools.main([])
    assert calls==[[]]


def test_empty_optional_audit_output_retains_explicit_header(tmp_path):
    path=tmp_path/'empty.csv'
    tools.write_csv(path,[],fields=['source_id','status'])
    assert path.read_text(encoding='utf-8-sig')=='source_id,status\n'
    with pytest.raises(IndexError):tools.write_csv(tmp_path/'no_schema.csv',[])


@pytest.mark.parametrize('task',['discrepancies','audit-scope'])
def test_tampered_html_is_rejected_without_changing_source(task,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    relative='outputs/kap_capital_evidence' if task=='discrepancies' else 'outputs/kap_capital_scope'
    root=tmp_path/relative
    source=root/'notices/ISCTR/1/notice.html'
    source.parent.mkdir(parents=True)
    source.write_bytes(b'<html>modified evidence</html>')
    before=source.read_bytes()
    notice=dict(company_code='ISCTR',disclosure_id='1',download_status='DOWNLOADED',sha256='wrong',
                published_at='2025-10-23T12:00:00+03:00')
    rows(root/('notice_manifest.csv' if task=='discrepancies' else 'candidate_manifest.csv'),[notice])
    if task=='discrepancies':
        monkeypatch.setattr(tools,'load_capital_observations',lambda *_args:())
        monkeypatch.setattr(tools,'load_share_counts',lambda *_args:())
    else:
        rows(tmp_path/'config/capital_scope_body_reviews.csv',[],['company_code','disclosure_id'])
        rows(tmp_path/'config/capital_event_reviews.csv',[],['disclosure_id'])
    with pytest.raises(ValueError,match='integrity|hash mismatch'):
        tools.main([task])
    assert source.read_bytes()==before


def test_matching_capital_is_still_an_unverified_observation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    root=tmp_path/'outputs/kap_capital_evidence'
    notice=dict(company_code='AEFES',disclosure_id='1',download_status='DOWNLOADED',parse_status='PARSED',
                published_at='2025-10-10T12:00:00+03:00',registration_date='2025-10-09',target_capital='100',
                rights_start_date='2025-10-11',capital_increase_date='2025-10-09',source_url='https://kap.org.tr/1')
    rows(root/'notice_manifest.csv',[notice])
    report=SimpleNamespace(company_ticker='AEFES',period_end=date(2025,9,30),is_consolidated=True,
        available_at=datetime(2025,10,10,tzinfo=ISTANBUL),version=1,unit_multiplier=1,source_url='https://kap.org.tr/report',
        items=[SimpleNamespace(item_code='PAID_IN_CAPITAL',value=Decimal(100))])
    monkeypatch.setattr(tools,'load_financial_reports',lambda *_args:[report])
    monkeypatch.setattr(tools,'load_share_counts',lambda *_args:())
    monkeypatch.setattr(tools,'select_share_count_as_of',lambda *_args,**_kwargs:SimpleNamespace(paid_in_capital=Decimal(100)))
    monkeypatch.setattr(tools,'load_sector_catalog',lambda:SimpleNamespace(company_codes=('AEFES',)))
    tools.main(['reconcile'])
    result=list(csv.DictReader((root/'company_reconciliation.csv').open(encoding='utf-8-sig')))
    assert result[0]['registered_notice_comparison']=='EXACT_MATCH'
    assert result[0]['share_count_verified']=='False'
    assert 'FULL_EVENT_COVERAGE' in result[0]['remaining']


def test_timeline_preserves_publication_lag_and_unverified_classes(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    event=CapitalTimelineEvent('SASA','2',date(2026,5,15),datetime(2026,6,1,tzinfo=ISTANBUL),
        Decimal(200),'COMPLETED_ISSUE','https://kap.org.tr/2','fixture',None)
    monkeypatch.setattr(tools,'load_reviewed_capital_timeline',lambda *_args:[event])
    monkeypatch.setattr(tools,'load_share_counts',lambda *_args:())
    monkeypatch.setattr(tools,'load_daily_prices',lambda *_args:())
    rows(tmp_path/'outputs/kap_capital_scope/candidate_manifest.csv',
         [dict(company_code='SASA',download_status='NOT_DOWNLOADED')])
    root=tmp_path/'outputs/kap_capital_evidence'
    source=root/'notices/ISCTR/1267845/notice.html'
    source.parent.mkdir(parents=True)
    html='''<table><tr><td>Mevcut Sermaye (TL)</td><td>100</td></tr>
    <tr><td>Ulaşılacak Sermaye (TL)</td><td>200</td></tr></table>
    <table><tr><td>Pay Grup Bilgileri</td><td>Mevcut Sermaye (TL)</td><td>Verilecek Menkul</td></tr>
    <tr><td>A Grubu, ISATR, TRAISATR91N6</td><td>1</td><td></td></tr>
    <tr><td>B Grubu, ISBTR, TRAISBTR91N4</td><td>2</td><td></td></tr>
    <tr><td>C Grubu, ISCTR, TRAISCTR91N2</td><td>97</td><td></td></tr></table>'''.encode()
    source.write_bytes(html)
    (source.parent/'extracted.json').write_text(json.dumps(dict(sha256=hashlib.sha256(html).hexdigest(),
        published_at='2025-01-01T12:00:00+03:00',source_url='https://kap.org.tr/1267845')),encoding='utf-8')
    tools.main(['timeline'])
    monthly=list(csv.DictReader((root/'monthly_capital_timeline.csv').open(encoding='utf-8-sig')))
    assert len(monthly)==52 and all(r['share_count_verified']=='False' for r in monthly)
    sasa={r['as_of'][:7]:r for r in monthly if r['company_code']=='SASA'}
    assert sasa['2026-05']['capital']=='' and sasa['2026-06']['capital']=='200'
    lag=list(csv.DictReader((root/'late_publication_intervals.csv').open(encoding='utf-8-sig')))
    assert len(lag)==1 and lag[0]['disclosure_id']=='2'
    classes=json.loads((root/'isbank_class_inputs.json').read_text())
    assert classes['class_sets'][0]['verified'] is False
    assert all(r['capital_verified'] is False and r['unit_verified'] is False for r in classes['capital_records'])
    values=list(csv.DictReader((root/'monthly_isbank_valuation.csv').open(encoding='utf-8-sig')))
    assert all(r['status']!='OK' and r['market_cap']=='' for r in values)

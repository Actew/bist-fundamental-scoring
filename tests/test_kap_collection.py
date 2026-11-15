"""Archive contracts for the consolidated collectors; all HTTP is simulated."""
import csv
from datetime import date, datetime, timedelta
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time
from types import SimpleNamespace
import zipfile

import pytest
from pypdf import PdfWriter
import requests

from scripts import build_bist30_kap_dataset as tables
from scripts.research import collect_financial_notes as documents
from scripts.research import collect_kap_capital_evidence as capital
from src.providers.kap_capital import ISTANBUL


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        stamp = cls(2026, 11, 15, 12, tzinfo=ISTANBUL)
        return stamp.astimezone(tz) if tz else stamp.replace(tzinfo=None)


def put(root, name, value):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(value, bytes):
        path.write_bytes(value)
    else:
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    return path


def write_rows(root, name, rows):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def prepare_collection_case(module, task, root, monkeypatch):
    """Small source archives, also used for old/new differential verification."""
    root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(root)
    if hasattr(module, 'datetime'):
        monkeypatch.setattr(module, 'datetime', FixedClock)
    monkeypatch.setattr(time, 'sleep', lambda _: None)
    pdf_stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf_stream)
    pdf = pdf_stream.getvalue()
    envelope = bytes.fromhex('aced0005757200025b42acf317f8060854e00200007870')+len(pdf).to_bytes(4, 'big')+pdf
    calls = []
    parent_url = 'https://www.kap.org.tr/tr/Bildirim/9001'
    file_url = 'https://www.kap.org.tr/tr/api/file/download/fixture'
    parent = ('<html>10.10.2025 18:00:00 <a href="'+file_url+'">Konsolide finansal rapor TL.pdf</a></html>').encode()

    class Session:
        def __init__(self):
            self.headers = {}

        def request(self, method, url, **kwargs):
            calls.append((method, url))
            response = requests.Response()
            response.status_code = 200
            response.url = url
            response._content = envelope if '/api/file/download/' in url or url.endswith('.pdf') else parent
            return response

        def get(self, url, **kwargs):
            return self.request('GET', url, **kwargs)

        def post(self, url, **kwargs):
            return self.request('POST', url, **kwargs)

    monkeypatch.setattr(requests, 'Session', Session)
    if hasattr(module, 'CarefulClient'):
        class Client:
            def __init__(self, *_):
                self.session = Session()

            def request(self, method, url, **kwargs):
                return self.session.request(method, url, **kwargs)
        monkeypatch.setattr(module, 'CarefulClient', Client)
    args = []
    report = dict(company_code='BIMAS', source_id='9001', period_end='2025-09-30',
                  published_at='2025-10-10T18:00:00+03:00', scope='consolidated', source_url=parent_url)
    if task == 'notes':
        write_rows(root, 'inventory.csv', [report])
        selected = dict(company_code='BIMAS', report_id='9001', source_url=file_url)
        write_rows(root, 'config/financial_note_documents.csv', [selected])
        (root/'outputs/kap_capital_scope').mkdir(parents=True)
        args = ['--inventory-path', 'inventory.csv', '--download-selected', '--only-report-ids', '9001']
        expected = 'outputs/financial_notes/BIMAS/9001/financial_report.pdf'
    elif task == 'ttm':
        write_rows(root, 'sources.csv', [dict(report, report_id='9001', currency='TRY', affected_cut_count='2')])
        args = ['--source-list', 'sources.csv', '--limit', '1']
        expected = 'outputs/financial_notes/BIMAS/9001/financial_report.pdf'
    elif task == 'fx-cash':
        for ticker, rid, label in [('THYAO','1565996','Rapor İng'), ('PGSUS','1605480','Report EN.')]:
            put(root, f'outputs/financial_notes/{ticker}/{rid}/attachments.json', [dict(url=file_url, label=label)])
            put(root, f'outputs/financial_notes/{ticker}/{rid}/notice.html', parent)
        expected = 'outputs/fx_cash_support/THYAO/1565996/english_report.pdf'
    elif task == 'peer-reviews':
        annual = module.PEER_ANNUAL if hasattr(module, 'PEER_ANNUAL') else module.ANNUAL
        put(root, '.cache/kap/disclosures/2025-01-01_fixture.json', [dict(disclosureIndex=rid, stockCodes=ticker,
            year=2024, period=4, subject='Finansal Rapor') for ticker, rid in annual.items()])
        expected = 'outputs/peer_financials/reviews/GARFA/annual.pdf'
    elif task == 'support':
        monkeypatch.setattr(module, 'SOURCES', {'fixture.pdf':file_url})
        expected = 'outputs/kap_capital_evidence/support/fixture.pdf'
    elif task == 'notices':
        notices = [SimpleNamespace(company_code='SASA', disclosure_id='9001',
            published_at=FixedClock(2025,10,10,18,tzinfo=ISTANBUL), summary='Sermaye', source_url=parent_url)]
        monkeypatch.setattr(module, 'index_capital_notices', lambda *_args, **_kwargs: notices)
        monkeypatch.setattr(module, 'load_sector_catalog', lambda: SimpleNamespace(company_codes=('SASA',)))
        args = ['--download', '--limit', '1']
        expected = 'outputs/kap_capital_evidence/notices/SASA/9001/notice.html'
    elif task == 'scope':
        companies = module.SCOPE_COMPANIES if hasattr(module,'SCOPE_COMPANIES') else module.COMPANIES
        for ticker in companies:
            put(root, f'.cache/kap/members/{ticker}.json', dict(mkkMemberOid=ticker))
        for year in range(2023,2027):
            payload = [dict(disclosureIndex=9001, stockCodes='SASA', publishDate='10.10.2025 18:00:00',
                            subject='Sermaye Artırımı', summary='Sermaye', kapTitle='SASA')] if year==2025 else []
            raw = put(root, f'outputs/kap_capital_scope/{year}.response.json', payload)
            body = dict(fromDate=f'{year}-01-01', toDate='2026-10-23' if year==2026 else f'{year}-12-31',
                        mkkMemberOidList=list(companies), subjectList=[])
            put(root, f'outputs/kap_capital_scope/{year}.query.json',
                dict(request=body, sha256=hashlib.sha256(raw.read_bytes()).hexdigest(), fetched_at=FixedClock.now(ISTANBUL).isoformat()))
        put(root, 'outputs/kap_capital_evidence/notices/SASA/9001/notice.html', parent)
        args = ['--offline']
        expected = 'outputs/kap_capital_scope/notices/SASA/9001/notice.html'
    elif task in ('universe','peers'):
        ticker = 'AEFES' if task=='universe' else 'GARFA'
        html = ('<html><body><p>Sunum Para Birimi TL Finansal Tablo Niteliği Konsolide</p>'+
            ''.join('<table><tr><td>'+title+'</td></tr><tr><td>1.234,56</td><td>(7,89)</td></tr></table>'
                    for title in ('Finansal Durum Tablosu (Bilanço)','Kar veya Zarar Tablosu','Nakit Akış Tablosu'))+'</body></html>').encode()
        archive = root/'.cache/kap/period_zips/2025_3.zip'
        archive.parent.mkdir(parents=True)
        with zipfile.ZipFile(archive,'w') as bundle:
            entry = zipfile.ZipInfo(f'{ticker}_9001_2025_3.xls', (2025,10,10,18,0,0))
            bundle.writestr(entry,html)
        metadata = dict(disclosureIndex=9001, stockCodes=ticker, year=2025, period=3,
                        disclosureClass='FR', subject='Finansal Rapor', publishDate='10.10.2025 18:00:00')

        class TableClient(Session):
            def __init__(self, *_):
                super().__init__()

            def get_company(self, code):
                return dict(companyCode='fixture',title=code,mkkMemberOid=code)

            def get_disclosures(self, members, start, end):
                return [metadata] if start<=date(2025,10,10)<=end else []

            def download_period(self, year, period):
                return archive if (year,period)==(2025,3) else None
        if task=='universe':
            monkeypatch.setattr(module, 'BIST30', [('AEFES','AEFES')])
            monkeypatch.setattr(module, 'KapClient', TableClient)
            args=['--output-dir','outputs/fixture_universe']
            expected='outputs/fixture_universe/manifest.csv'
        else:
            monkeypatch.setattr(module, 'CarefulClient', TableClient)
            monkeypatch.setattr(module, 'PEER_CODES' if hasattr(module,'PEER_CODES') else 'EXPECTED_CODES', {ticker:'fixture'})
            monkeypatch.setattr(module, 'PEER_TICKERS' if hasattr(module,'PEER_TICKERS') else 'TICKERS', (ticker,))
            expected='outputs/peer_financials/manifest.csv'
    else:
        raise ValueError(task)
    return SimpleNamespace(args=args, expected=root/expected, pdf=pdf, parent=parent, calls=calls)


TASKS = [(tables,'universe','build_universe'),(tables,'peers','build_peer_dataset'),
         (documents,'notes','collect_notes'),(documents,'ttm','collect_ttm_sources'),
         (documents,'fx-cash','collect_fx_cash_support'),(documents,'peer-reviews','collect_peer_reviews'),
         (capital,'notices','collect_notices'),(capital,'scope','collect_scope'),(capital,'support','archive_support')]


@pytest.mark.parametrize('module,task,function', TASKS, ids=[row[1] for row in TASKS])
def test_each_collection_task_preserves_raw_sources_and_evidence(module,task,function,tmp_path,monkeypatch):
    case=prepare_collection_case(module,task,tmp_path,monkeypatch)
    getattr(module,function)(case.args)
    assert case.expected.is_file()
    if case.expected.suffix=='.pdf':
        assert case.expected.read_bytes()==case.pdf
        proofs=list(case.expected.parent.glob('*evidence.json')) or list(case.expected.parent.glob('manifest.json'))
        assert proofs
        assert hashlib.sha256(case.pdf).hexdigest() in proofs[0].read_text(encoding='utf-8')
    if case.expected.name=='notice.html':
        assert case.expected.read_bytes()==case.parent
    if task in ('universe','peers'):
        rows=list(csv.DictReader(case.expected.open(encoding='utf-8-sig')))
        assert len(rows)==3
        assert {r['statement_type'] for r in rows}==set(tables.STATEMENTS)
        assert {r['version'] for r in rows}=={'1'}
        assert {r['consolidation_scope'] for r in rows}=={'consolidated'}
        assert {r['report_publication_datetime'] for r in rows}=={'2025-10-10T18:00:00+03:00'}
        csv_path=case.expected.parent/rows[0]['csv_file']
        assert '1.234,56' in csv_path.read_text(encoding='utf-8-sig')
    if task=='scope':
        assert not case.calls


@pytest.mark.parametrize('module,task,_function', TASKS, ids=[row[1] for row in TASKS])
def test_help_never_creates_archives_or_opens_a_session(module,task,_function,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    def deny(*_args,**_kwargs):
        raise AssertionError('Help attempted HTTP')
    monkeypatch.setattr(requests,'Session',deny)
    with pytest.raises(SystemExit) as result:
        module.main([task,'--help'])
    assert result.value.code==0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('status',[403,429])
def test_careful_client_stops_after_one_denial_and_honors_saved_cooldown(status,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(tables,'datetime',FixedClock)
    client=tables.CarefulClient(tmp_path/'cache')
    calls=[]
    def denied(*args,**kwargs):
        calls.append(args)
        return SimpleNamespace(status_code=status,headers={'Retry-After':'3600'})
    monkeypatch.setattr(client.session,'request',denied)
    with pytest.raises(RuntimeError,match='no retry'):
        client.request('GET','https://www.kap.org.tr/fixture')
    gate=json.loads((tmp_path/'outputs/kap_capital_scope/access_status.json').read_text())
    assert datetime.fromisoformat(gate['retry_not_before'])==FixedClock.now(ISTANBUL)+timedelta(hours=1)
    with pytest.raises(RuntimeError,match='cooldown active'):
        client.request('GET','https://www.kap.org.tr/fixture')
    assert len(calls)==1


def test_ttm_conflicting_evidence_is_not_overwritten(tmp_path,monkeypatch):
    case=prepare_collection_case(documents,'ttm',tmp_path,monkeypatch)
    folder=tmp_path/'outputs/financial_notes/BIMAS/9001'
    put(tmp_path,str(folder.relative_to(tmp_path)/'financial_report.pdf'),case.pdf)
    evidence=put(tmp_path,str(folder.relative_to(tmp_path)/'evidence.json'),dict(sha256='wrong',report_id='9001'))
    before=evidence.read_bytes()
    documents.collect_ttm_sources(case.args)
    assert evidence.read_bytes()==before
    log=json.loads((tmp_path/'outputs/ttm_source_collection/latest_run.json').read_text())
    assert log[0]['status']=='STOPPED' and 'conflicts' in log[0]['error']


@pytest.mark.parametrize('module,default',[(tables,'build_universe'),(documents,'collect_notes'),(capital,'collect_notices')])
def test_existing_flags_and_default_operation_still_dispatch(module,default,monkeypatch):
    calls=[]
    monkeypatch.setattr(module,default,lambda argv:calls.append(argv))
    module.main([])
    module.main(['--fixture-option','value'])
    assert calls==[[],['--fixture-option','value']]


def test_universe_keeps_versions_per_scope_prior_revision_and_cutoff(tmp_path,monkeypatch):
    case=prepare_collection_case(tables,'universe',tmp_path,monkeypatch)
    client=tables.KapClient
    base=dict(disclosureClass='FR',subject='Finansal Rapor',stockCodes='AEFES',year=2025,period=3)
    specs=[(9000,'09.10.2025 18:00:00','DUZELTILEN'),(9001,'10.10.2025 18:00:00','DUZENLENEN'),
           (9002,'11.10.2025 18:00:00',''),(9003,'12.10.2025 18:00:00',''),(9004,'24.10.2026 18:00:00','')]
    notices=[dict(base,disclosureIndex=rid,publishDate=published,modifyStatus=status) for rid,published,status in specs]
    monkeypatch.setattr(client,'get_disclosures',lambda self,members,start,end:
                        notices if start==date(2025,10,1) else [])
    def revision(self,rid,folder):
        folder.mkdir(parents=True,exist_ok=True)
        raw=folder/'disclosure.json';raw.write_bytes(b'{"fixture_original":true}')
        pdf=folder/'report.pdf';pdf.write_bytes(case.pdf)
        return raw,pdf
    monkeypatch.setattr(client,'download_revision_assets',revision,raising=False)
    archive=tmp_path/'.cache/kap/period_zips/2025_3.zip'
    with zipfile.ZipFile(archive) as bundle:
        original=bundle.read('AEFES_9001_2025_3.xls')
    with zipfile.ZipFile(archive,'a') as bundle:
        for rid in (9002,9003,9004):
            bundle.writestr(f'AEFES_{rid}_2025_3.xls',original.replace(b'Konsolide',b'Konsolide Olmayan') if rid==9003 else original)
    tables.build_universe(case.args)
    rows=list(csv.DictReader(case.expected.open(encoding='utf-8-sig')))
    versions={(r['kap_disclosure_index'],r['consolidation_scope'],r['version']) for r in rows}
    assert versions=={('9001','consolidated','1'),('9002','consolidated','2'),('9003','solo','1')}
    revisions=list(csv.DictReader((case.expected.parent/'revisions.csv').open(encoding='utf-8-sig')))
    assert len(revisions)==1 and revisions[0]['original_kap_disclosure_index']=='9000'
    assert revisions[0]['corrected_kap_disclosure_index']=='9001'
    assert (case.expected.parent/revisions[0]['original_pdf_file']).read_bytes()==case.pdf


def test_capital_collection_does_not_retry_or_certify_after_denial(tmp_path,monkeypatch):
    prepare_collection_case(capital,'notices',tmp_path,monkeypatch)
    notices=[SimpleNamespace(company_code='SASA',disclosure_id=str(rid),published_at=FixedClock(2025,10,10,18,tzinfo=ISTANBUL),
             summary='Sermaye',source_url=f'https://www.kap.org.tr/tr/Bildirim/{rid}') for rid in (1,2,3)]
    monkeypatch.setattr(capital,'index_capital_notices',lambda *_args,**_kwargs:notices)
    calls=[]
    def denied(self,url,**kwargs):
        calls.append(url)
        return SimpleNamespace(status_code=429,headers={'Retry-After':'3600'})
    monkeypatch.setattr(requests.Session,'get',denied)
    capital.collect_notices(['--download'])
    assert len(calls)==1
    folder=tmp_path/'outputs/kap_capital_evidence'
    rows=list(csv.DictReader((folder/'notice_manifest.csv').open(encoding='utf-8-sig')))
    assert [r['download_status'] for r in rows]==['RATE_LIMITED','NOT_DOWNLOADED','NOT_DOWNLOADED']
    assert all(r['share_count_verified']=='False' for r in rows)
    with pytest.raises(SystemExit):
        capital.collect_notices(['--download'])
    assert len(calls)==1

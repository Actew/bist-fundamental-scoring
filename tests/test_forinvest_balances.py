"""Contract, metadata gates and an offline end-to-end balance shadow."""
import asyncio
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import AsyncMock

import pytest

from src.file_io import read_csv
from src.providers.data import FinancialItemData, FinancialReportData
from src.providers.forinvest import (
    BALANCE_LINES, ForInvestBalanceError, ReviewedBalanceMetadata,
    fetch_balance_archive, load_balance_snapshots,
)
from src.ratios.metrics import build_metric_snapshot
from src.ratios.financial_ratios import RawRatioEngine
from src.services.forinvest_balances import compare_forinvest_balances


OBSERVED = datetime(2026, 11, 22, 15, tzinfo=timezone.utc)
PUBLISHED = datetime(2026, 8, 17, 19, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def isolated_price_policy(tmp_path, monkeypatch):
    """Point the adjusted-price policy at temporary evidence files.

    The real evidence lives in the local, git-ignored data archive, so tests
    must not depend on it.
    """
    import src.company_data_rules as rules
    policy = rules.load_company_data_rules()['price_policies']['FORINVEST_DAILY']
    evidence_dir = tmp_path / 'price_policy_evidence'
    evidence_dir.mkdir()
    evidence = []
    for item in policy['evidence']:
        path = evidence_dir / Path(item['path']).name
        path.write_text('{}', encoding='utf-8')
        evidence.append({'path': str(path),
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    monkeypatch.setattr(rules, 'forinvest_price_policy',
                        lambda **_: {**policy, 'evidence': evidence})


def envelope():
    data = {}
    for company in ('ASTOR', 'EKGYO'):
        rows = [{'lineCodeId': key, 'description': label, 'value': 100000}
                for key, (_, label) in BALANCE_LINES.items()]
        next(r for r in rows if r['lineCodeId'] == 3)['value'] = 200000
        next(r for r in rows if r['lineCodeId'] == 51)['value'] = 0
        next(r for r in rows if r['lineCodeId'] == 114)['value'] = 0
        data[company] = {'periods': ['2026-6'], 'statements': {'2026-6': rows}}
    return {'request': {'type': 'balance', 'codes': ['ASTOR', 'EKGYO'],
                        'consolidated': True, 'limit': 2},
            'received_at': OBSERVED.isoformat(),
            'response': {'isError': False, 'structuredContent': data}}


def write_response(tmp_path, payload=None):
    path = tmp_path / 'response.json'
    path.write_text(json.dumps(payload if payload is not None else envelope()), encoding='utf-8')
    return path


def load(path, **kwargs):
    return load_balance_snapshots(path, companies=('ASTOR',), term='2026-6', **kwargs)[0]


def line(payload, key):
    return next(r for r in payload['response']['structuredContent']['ASTOR']['statements']['2026-6']
                if r['lineCodeId'] == key)


def metadata(**kwargs):
    return replace(ReviewedBalanceMetadata('TRY', PUBLISHED, 1, True,
                   'https://example.org/reviewed-source', ('explicit-review-1',)), **kwargs)


def test_existing_item_model_and_no_double_scaling(tmp_path):
    response = write_response(tmp_path); before = response.read_bytes()
    snapshot = load(response)
    assert len(snapshot.items) == 11
    assert all(isinstance(item, FinancialItemData) for item in snapshot.items)
    assert snapshot.period_end == date(2026, 6, 30)
    assert next(x for x in snapshot.items if x.item_code == 'TOTAL_CURRENT_ASSETS').value == Decimal(200000)
    assert response.read_bytes() == before


def test_zero_is_archived_but_not_activated(tmp_path):
    snapshot = load(write_response(tmp_path))
    zero = next(r for r in snapshot.lines if r.line_code_id == 51)
    assert zero.reported_value == 0
    assert zero.item.value is None
    assert zero.issue == 'ZERO_REQUIRES_REVIEW'


def test_missing_line_does_not_turn_into_zero(tmp_path):
    p = envelope(); p['response']['structuredContent']['ASTOR']['statements']['2026-6'].remove(line(p, 50))
    snapshot = load(write_response(tmp_path, p))
    missing = next(r for r in snapshot.lines if r.line_code_id == 50)
    assert missing.item.value is None and missing.reported_value is None
    assert missing.issue == 'MISSING_LINE'


@pytest.mark.parametrize('value', [None, ''])
def test_blank_values_remain_missing(tmp_path, value):
    p = envelope(); line(p, 3)['value'] = value
    assert next(r for r in load(write_response(tmp_path, p)).lines if r.line_code_id == 3).item.value is None


@pytest.mark.parametrize('value', [True, 'NaN', 'Infinity', '1.000,5', [], {}])
def test_invalid_values_are_rejected(tmp_path, value):
    p = envelope(); line(p, 3)['value'] = value
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))


def test_decimal_literals_are_read_without_float_round_trip(tmp_path):
    path = write_response(tmp_path)
    text = path.read_text().replace('"value": 200000', '"value": 200000.123456789123456789')
    path.write_text(text)
    value = next(x for x in load(path).items if x.item_code == 'TOTAL_CURRENT_ASSETS').value
    assert value == Decimal('200000.123456789123456789')


def test_duplicate_or_changed_label_is_rejected(tmp_path):
    p = envelope(); rows = p['response']['structuredContent']['ASTOR']['statements']['2026-6']
    rows.append(dict(line(p, 3)))
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))
    p = envelope(); line(p, 3)['description'] = 'TOPLAM VARLIKLAR'
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))


def test_period_does_not_fall_back_to_newer_result(tmp_path):
    p = envelope(); block = p['response']['structuredContent']['ASTOR']
    block['statements']['2026-9'] = block['statements'].pop('2026-6'); block['periods'] = ['2026-9']
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))


@pytest.mark.parametrize('term', ['2026-5', '2026-Q2', '2027-6'])
def test_invalid_or_future_reporting_periods_are_rejected(tmp_path, term):
    with pytest.raises(ForInvestBalanceError):
        load_balance_snapshots(write_response(tmp_path), companies=['ASTOR'], term=term)


def test_missing_scope_or_naive_observation_is_not_invented(tmp_path):
    p = envelope(); del p['request']['consolidated']
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))
    p = envelope(); p['received_at'] = '2026-11-22T15:00:00'
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))


def test_text_only_and_snake_case_responses_are_supported(tmp_path):
    p = envelope(); original = p['response']['structuredContent']
    p['response'] = {'is_error': False, 'content': [{'type': 'text', 'text': 'not JSON'},
                       {'type': 'text', 'text': json.dumps(original)}]}
    assert len(load(write_response(tmp_path, p)).items) == 11
    p['response'] = {'is_error': False, 'structured_content': original}
    assert len(load(write_response(tmp_path, p)).items) == 11


def test_provider_error_and_bank_template_are_rejected(tmp_path):
    p = envelope(); p['response']['isError'] = True
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path, p))
    p = envelope(); p['response']['structuredContent']['ASTOR']['statements']['2026-6'] = [
        {'lineCodeId': 208, 'description': 'AKTIF TOPLAMI', 'value': 1000}]
    with pytest.raises(ForInvestBalanceError, match='Unsupported'): load(write_response(tmp_path, p))


def test_reviewed_dto_uses_full_scale_and_observed_availability(tmp_path):
    snapshot = load(write_response(tmp_path))
    report = snapshot.to_financial_report(metadata())
    assert isinstance(report, FinancialReportData)
    assert report.available_at == OBSERVED and report.published_at == PUBLISHED
    assert report.unit_multiplier == 1 and report.source_name == 'FORINVEST_BALANCE_SNAPSHOT'
    old = build_metric_snapshot([report], company_code='ASTOR', as_of=PUBLISHED)
    assert RawRatioEngine().calculate(old, 'CURRENT_RATIO').value is None
    current = build_metric_snapshot([report], company_code='ASTOR', as_of=OBSERVED)
    assert RawRatioEngine().calculate(current, 'CURRENT_RATIO').value == 2


@pytest.mark.parametrize('change', [dict(currency=''), dict(version=0), dict(version=True),
    dict(is_consolidated=False), dict(evidence_ids=()), dict(published_at=OBSERVED.replace(year=2027)),
    dict(published_at=PUBLISHED.replace(tzinfo=None)), dict(source_url='')])
def test_incomplete_or_conflicting_metadata_blocks_report_conversion(tmp_path, change):
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path)).to_financial_report(metadata(**change))


def test_metadata_is_required_and_not_copied_from_reference(tmp_path):
    with pytest.raises(ForInvestBalanceError): load(write_response(tmp_path)).to_financial_report(None)


class FakeResult:
    def __init__(self, error=False): self.error = error
    def model_dump_json(self, **kwargs):
        response = envelope()['response']; response['isError'] = self.error
        return json.dumps(response)


def test_live_fetch_contract_archives_once_and_does_not_overwrite(tmp_path):
    client = type('Client', (), {})(); client.call_tool = AsyncMock(return_value=FakeResult())
    path = tmp_path / 'live.json'
    asyncio.run(fetch_balance_archive(client, companies=['ASTOR', 'EKGYO'], output_path=path))
    client.call_tool.assert_awaited_once_with('financialStatements', {
        'codes': ['ASTOR', 'EKGYO'], 'type': 'balance', 'consolidated': True, 'limit': 2})
    assert len(load_balance_snapshots(path, companies=['ASTOR'], term='2026-6')) == 1
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        asyncio.run(fetch_balance_archive(client, companies=['ASTOR'], output_path=path))
    assert path.read_bytes() == before and client.call_tool.await_count == 1


def test_live_error_is_archived_without_retry(tmp_path):
    client = type('Client', (), {})(); client.call_tool = AsyncMock(return_value=FakeResult(error=True))
    path = tmp_path / 'error.json'
    with pytest.raises(ForInvestBalanceError):
        asyncio.run(fetch_balance_archive(client, companies=['ASTOR'], output_path=path))
    assert path.exists() and client.call_tool.await_count == 1
    with pytest.raises(ForInvestBalanceError): load(path)


def kap_fixture(tmp_path):
    import csv
    from src.providers.kap_dataset import REQUIRED_MANIFEST_COLUMNS
    root = tmp_path / 'kap'; root.mkdir()
    rows = []
    for company in ('ASTOR', 'EKGYO'):
        scale = 1000 if company == 'EKGYO' else 1
        raw = root / (company + '.xls'); raw.write_bytes(b'fixture source')
        path = root / (company + '.csv')
        labels = {'TOTAL_CURRENT_ASSETS': 'TOPLAM DÖNEN VARLIKLAR',
                  'TOTAL_CURRENT_LIABILITIES': 'TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER',
                  'TOTAL_EQUITY': 'TOPLAM ÖZKAYNAKLAR'}
        with path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['', 'Cari Dönem 30.06.2026', '', '', ''])
            for row in envelope()['response']['structuredContent'][company]['statements']['2026-6']:
                code, label = BALANCE_LINES[row['lineCodeId']]
                value = str(row['value'] // scale)
                writer.writerow(['', labels.get(code, label), '', value, ''])
        row = {k: '' for k in REQUIRED_MANIFEST_COLUMNS}
        row.update(company_code=company, company_name=company, financial_period='2026-H1',
                   period_end='2026-06-30', report_publication_datetime=PUBLISHED.isoformat(),
                   statement_type='balance_sheet', consolidation_scope='consolidated',
                   version='1', kap_disclosure_index=company+'-REFERENCE',
                   source_url='https://example.org/'+company, csv_file=path.name,
                   presentation_currency_unit='1.000 TL' if scale==1000 else 'TL',
                   download_status='downloaded', raw_file=raw.name,
                   raw_sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
        rows.append(row)
    with (root/'manifest.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    return root


def test_separate_flow_preserves_source_scales_and_active_settings(tmp_path):
    path = write_response(tmp_path); root = kap_fixture(tmp_path); output = tmp_path/'run'
    active = Path('config/run_settings.toml'); before = active.read_bytes(); original = path.read_bytes()
    result = compare_forinvest_balances(response_path=path, kap_root=root,
        companies=iter(['ASTOR','EKGYO']), term='2026-6', output=output)
    assert result['mapped_items'] == 22 and result['financial_report_dtos_created'] == 0
    assert result['status'] == 'PASS_NUMERIC_COMPARISON_WITH_METADATA_BLOCKS'
    assert all(r['kap_value'] == r['forinvest_value'] == 2 for r in result['ratio_results'])
    assert path.read_bytes() == original == (output/'source_response.json').read_bytes()
    assert active.read_bytes() == before and result['database_written'] is False
    assert all(r['active_import_allowed'] is False for r in result['report_metadata'])
    assert all(r['forinvest_use_status'] == 'SHADOW_NUMERIC_ONLY' for r in result['ratio_results'])
    staged = read_csv(output/'normalized_items.csv')
    assert all(r['value']=='' for r in staged if r['item_issue']=='ZERO_REQUIRES_REVIEW')
    saved = (output/'summary.json').read_bytes()
    with pytest.raises(FileExistsError):
        compare_forinvest_balances(response_path=path, kap_root=root,
            companies=['ASTOR'], term='2026-6', output=output)
    assert (output/'summary.json').read_bytes() == saved


def test_tampered_kap_source_fails_before_output_creation(tmp_path):
    path = write_response(tmp_path); root = kap_fixture(tmp_path)
    (root/'ASTOR.xls').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='hash'):
        compare_forinvest_balances(response_path=path, kap_root=root, companies=['ASTOR'],
                                  term='2026-6', output=tmp_path/'new')
    assert not (tmp_path/'new').exists()


def test_value_mismatch_is_reported_without_changing_reference(tmp_path):
    p = envelope(); line(p, 3)['value'] = 300000
    path = write_response(tmp_path, p); root = kap_fixture(tmp_path)
    before = (root/'ASTOR.csv').read_bytes()
    result = compare_forinvest_balances(response_path=path, kap_root=root,
        companies=['ASTOR'], term='2026-6', output=tmp_path/'mismatch')
    assert result['status'] == 'REVIEW_REQUIRED'
    assert result['item_status_counts']['MISMATCH'] == 1
    assert result['ratio_results'][0]['forinvest_value'] == 3
    assert result['ratio_results'][0]['kap_value'] == 2
    assert (root/'ASTOR.csv').read_bytes() == before
    assert result['database_written'] is False


def test_zero_current_liabilities_block_numeric_shadow(tmp_path):
    p = envelope(); line(p, 49)['value'] = 0
    result = compare_forinvest_balances(response_path=write_response(tmp_path, p),
        kap_root=kap_fixture(tmp_path), companies=['ASTOR'], term='2026-6', output=tmp_path/'zero')
    ratio = result['ratio_results'][0]
    assert ratio['forinvest_value'] is None
    assert ratio['forinvest_numeric_engine_status'] == 'UNVERIFIED_INPUT'
    assert result['status'] == 'REVIEW_REQUIRED'


def test_missing_kap_reference_has_no_period_or_scope_fallback(tmp_path):
    path = write_response(tmp_path); root = kap_fixture(tmp_path)
    p = envelope(); p['request']['consolidated'] = False; path = write_response(tmp_path, p)
    with pytest.raises(ValueError, match='explicit KAP'):
        compare_forinvest_balances(response_path=path, kap_root=root, companies=['ASTOR'],
                                  term='2026-6', output=tmp_path/'new')


def test_command_help_starts_without_database_or_authentication():
    result = subprocess.run([sys.executable, '-m', 'scripts.compare_forinvest_balances', '--help'],
                            capture_output=True, timeout=30)
    assert result.returncode == 0 and b'usage:' in result.stdout.lower()


def test_new_command_does_not_import_database_module():
    result = subprocess.run([sys.executable, '-c',
        "import scripts.compare_forinvest_balances; import sys; assert 'src.database' not in sys.modules"],
        capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')


def collection_fixture(tmp_path):
    root=tmp_path/'collection';(root/'responses').mkdir(parents=True)
    plan=dict(universe_id='bist50_2025_10_23',canonical_companies=['ALARK'],provider_code_mapping={},
        price_start='2026-08-03',price_end='2026-08-04',financial_period_start='2026-6',financial_period_end='2026-6')
    (root/'collection_plan.json').write_text(json.dumps(plan),encoding='utf-8')
    def put(name,request,data):
        body=dict(request=request,received_at='2026-11-23T10:00:00+00:00',
            response=dict(isError=False,structuredContent=data,content=[dict(type='text',text=json.dumps(data))]))
        (root/'responses'/name).write_text(json.dumps(body),encoding='utf-8')
    rows=[dict(lineCodeId=3,description='DÖNEN VARLIKLAR',value=200),
          dict(lineCodeId=4,description='Nakit ve Nakit Benzerleri',value=0)]
    put('balance.json',dict(codes=['ALARK'],type='balance',consolidated=True,limit=1),
        {'ALARK':dict(periods=['2026-6'],statements={'2026-6':rows})})
    put('income.json',dict(codes=['ALARK'],type='income',consolidated=True,term='2026-6'),
        {'ALARK':[dict(lineCodeId=3,description='Hasılat',value=300)]})
    put('cashflow.json',dict(codes=['ALARK'],type='cashFlow',consolidated=True,limit=1),
        {'ALARK':dict(periods=['2026-6'],statements={'2026-6':[dict(lineCodeId=149,description='İŞLETME FAALİYETLERİNDEN NAKİT AKIŞLARI',value=50)]})})
    put('announcements.json',dict(codes=['ALARK'],type='announcements',term='2026-6',
        **{'from':'2026-08-01','to':'2026-08-04'}),dict(data=[
            dict(symbolCode='ALARK',year=2026,period=2,isConsolidated=False,announcementDate='2026-08-01T20:00:00+03:00'),
            dict(symbolCode='ALARK',year=2026,period=2,isConsolidated=True,announcementDate='2026-08-02T20:00:00+03:00')],
            meta=dict(limitReached=True,sources=[dict(limitReached=True)])))
    put('prices.json',dict(codes=['ALARK'],period='1440',**{'from':'20260803000000','to':'20260804235959'}),
        {'ALARK':[dict(date='2026-08-02T21:00:00+00:00',open=10,high=12,low=9,close=11),
                  dict(date='2026-08-04T00:00:00+03:00',open=11,high=13,low=10,close=12)]})
    collection_receipts(root)
    return root


def collection_receipts(root):
    # Windows and POSIX receipt separators both round-trip through the reader.
    receipt={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'responses').glob('*.json')}
    (root/'archive_sha256.json').write_text(json.dumps(receipt),encoding='utf-8')


def test_collection_exports_observed_values_and_keeps_publication_scope_separate(tmp_path):
    from src.services.forinvest_balances import review_forinvest_collection
    root=collection_fixture(tmp_path);before={p:p.read_bytes() for p in root.rglob('*.json')}
    output=tmp_path/'review';s=review_forinvest_collection(collection_root=root,output=output)
    assert s['daily_price_rows']==s['expected_daily_price_rows']==2
    assert s['financial_statement_snapshots']==s['expected_statement_snapshots']==3
    assert s['capped_publication_sources']==1 and s['periods_with_consolidated_publication']==1
    assert s['active_import_allowed'] is s['sql_writes'] is s['backtest_ready'] is False
    prices=read_csv(output/'daily_prices.csv')
    assert prices[0]['session_date']=='2026-08-03'  # Istanbul session, not UTC date.
    assert all(r['price_adjustment']=='CORPORATE_ACTION_ADJUSTED' and r['volume']=='' for r in prices)
    assert all(r['dividend_basis']=='EMBEDDED' and r['separate_dividend_cash_allowed']=='False' for r in prices)
    items=read_csv(output/'financial_items.csv')
    zero=next(r for r in items if r['line_code_id']=='4')
    assert zero['reported_value']=='0' and zero['value_issue']=='ZERO_REQUIRES_REVIEW'
    c=read_csv(output/'financial_period_coverage.csv')[0]
    assert c['publication_times_consolidated']=='2026-08-02T20:00:00+03:00'
    assert c['publication_times_solo']=='2026-08-01T20:00:00+03:00'
    assert c['publication_search_complete']=='False' and c['confirmed_period_end']==''
    assert all(p.read_bytes()==body for p,body in before.items())
    with pytest.raises(ValueError,match='new review'):
        review_forinvest_collection(collection_root=root,output=output)


def test_generic_reader_prefers_text_decimal_literals_over_rounded_structure(tmp_path):
    from src.providers.forinvest import read_forinvest_archive,statement_periods
    root=collection_fixture(tmp_path);path=root/'responses/balance.json'
    payload=json.loads(path.read_text())
    payload['response']['content'][0]['text']=payload['response']['content'][0]['text'].replace('"value": 200','"value": 200.123456789123456789')
    path.write_text(json.dumps(payload),encoding='utf-8')
    rows=list(statement_periods(read_forinvest_archive(path)))[0][3]
    assert rows[0]['value']==Decimal('200.123456789123456789')


@pytest.mark.parametrize('mutation',['intraday','summary','duplicate','outside_range','naive','unrequested'])
def test_generic_daily_reader_rejects_wrong_frequency_or_incomplete_shape(tmp_path,mutation):
    from src.providers.forinvest import read_forinvest_archive,daily_candles
    root=collection_fixture(tmp_path);path=root/'responses/prices.json';p=json.loads(path.read_text())
    data=p['response']['structuredContent']
    if mutation=='intraday':p['request']['period']='5'
    if mutation=='summary':data['ALARK']={'summary':True,'bars':data['ALARK']}
    if mutation=='duplicate':data['ALARK'].append(data['ALARK'][0])
    if mutation=='outside_range':data['ALARK'][0]['date']='2026-07-01T00:00:00+03:00'
    if mutation=='naive':data['ALARK'][0]['date']='2026-08-03T00:00:00'
    if mutation=='unrequested':data['OTHER']=data.pop('ALARK')
    p['response']['content'][0]['text']=json.dumps(data);path.write_text(json.dumps(p),encoding='utf-8')
    with pytest.raises(ValueError):list(daily_candles(read_forinvest_archive(path)))


def test_inconsistent_ohlc_is_flagged_without_rewriting_prices(tmp_path):
    from src.providers.forinvest import read_forinvest_archive,daily_candles
    root=collection_fixture(tmp_path);path=root/'responses/prices.json';p=json.loads(path.read_text())
    p['response']['structuredContent']['ALARK'][0]['high']=8
    p['response']['content'][0]['text']=json.dumps(p['response']['structuredContent'])
    path.write_text(json.dumps(p),encoding='utf-8')
    rows=list(daily_candles(read_forinvest_archive(path)))
    assert rows[0]['high']==8 and 'INCONSISTENT_OHLC' in rows[0]['quality_flags']


@pytest.mark.parametrize('mutation',['duplicate_period','missing_period','future_period','scope'])
def test_statement_reader_rejects_ambiguous_periods_and_scope(tmp_path,mutation):
    from src.providers.forinvest import read_forinvest_archive,statement_periods
    root=collection_fixture(tmp_path);path=root/'responses/balance.json';p=json.loads(path.read_text())
    data=p['response']['structuredContent']['ALARK']
    if mutation=='duplicate_period':data['periods'].append('2026-6')
    if mutation=='missing_period':data['periods'].append('2026-3')
    if mutation=='future_period':data['periods']=['2027-6'];data['statements']={'2027-6':data['statements']['2026-6']}
    if mutation=='scope':p['request']['consolidated']='true'
    p['response']['content'][0]['text']=json.dumps(p['response']['structuredContent'])
    path.write_text(json.dumps(p),encoding='utf-8')
    with pytest.raises(ValueError):list(statement_periods(read_forinvest_archive(path)))


def test_statement_reader_preserves_bank_template_without_industrial_interpretation(tmp_path):
    from src.providers.forinvest import read_forinvest_archive,statement_periods
    root=collection_fixture(tmp_path);path=root/'responses/balance.json';p=json.loads(path.read_text())
    bank_rows=[dict(lineCodeId=140,description='AKTİF KALEMLER',value=0),
               dict(lineCodeId=300,description='Net Finansal Varlıklar',value=1000000)]
    p['response']['structuredContent']['ALARK']['statements']['2026-6']=bank_rows
    p['response']['content'][0]['text']=json.dumps(p['response']['structuredContent'])
    path.write_text(json.dumps(p),encoding='utf-8')
    rows=list(statement_periods(read_forinvest_archive(path)))[0][3]
    assert rows==bank_rows  # No bank total is guessed from industrial IDs.


@pytest.mark.parametrize('mutation',['changed_source','missing_source','unreviewed_alias'])
def test_collection_integrity_and_identity_fail_before_writing(tmp_path,mutation):
    from src.services.forinvest_balances import review_forinvest_collection
    root=collection_fixture(tmp_path)
    if mutation=='changed_source':
        path=root/'responses/prices.json';path.write_bytes(path.read_bytes()+b' ')
    elif mutation=='missing_source':
        p=root/'archive_sha256.json';receipt=json.loads(p.read_text());receipt['responses/absent.json']='f'*64;p.write_text(json.dumps(receipt))
    else:
        p=root/'collection_plan.json';plan=json.loads(p.read_text());plan['provider_code_mapping']={'ALARK':'OTHER'};p.write_text(json.dumps(plan))
    with pytest.raises(ValueError):review_forinvest_collection(collection_root=root,output=tmp_path/'new')
    assert not (tmp_path/'new').exists()


def test_collection_keeps_distinct_observed_versions_and_reports_empty_templates(tmp_path):
    from src.services.forinvest_balances import review_forinvest_collection
    root=collection_fixture(tmp_path);p=root/'responses/balance.json';payload=json.loads(p.read_text())
    rows=payload['response']['structuredContent']['ALARK']['statements']['2026-6']
    for row in rows:row['value']=0
    payload['response']['content'][0]['text']=json.dumps(payload['response']['structuredContent'])
    (root/'responses/balance_second.json').write_text(json.dumps(payload),encoding='utf-8');collection_receipts(root)
    s=review_forinvest_collection(collection_root=root,output=tmp_path/'review')
    assert s['financial_statement_snapshots']==4 and s['blank_or_zero_statement_snapshots']==1
    assert s['issue_counts']['MULTIPLE_OBSERVED_FINANCIAL_SNAPSHOTS']==1
    assert len(read_csv(tmp_path/'review/financial_items.csv'))==6


def test_collection_reports_missing_prices_and_rejects_bad_source_atomically(tmp_path):
    from src.services.forinvest_balances import review_forinvest_collection
    root=collection_fixture(tmp_path);p=root/'responses/prices.json';payload=json.loads(p.read_text())
    payload['response']['structuredContent']['ALARK'][1]['date']='2026-08-03T00:00:00+03:00'
    payload['response']['content'][0]['text']=json.dumps(payload['response']['structuredContent'])
    p.write_text(json.dumps(payload),encoding='utf-8');collection_receipts(root)
    s=review_forinvest_collection(collection_root=root,output=tmp_path/'review')
    assert s['rejected_sources']==1 and s['daily_price_rows']==0
    assert s['issue_counts']['MISSING_DAILY_CANDLE']==2


def test_collection_help_requires_no_login_or_database():
    result=subprocess.run([sys.executable,'-m','scripts.compare_forinvest_balances','collection','--help'],
                          capture_output=True,timeout=30)
    assert result.returncode==0 and b'usage:' in result.stdout


def test_collection_kap_comparison_matches_unique_labels_in_another_template(tmp_path,monkeypatch):
    from src.services import forinvest_balances as service
    from src.providers.data import FinancialItemData
    root=collection_fixture(tmp_path);path=root/'responses/balance.json';p=json.loads(path.read_text())
    p['response']['structuredContent']['ALARK']['statements']['2026-6'][0]['lineCodeId']=1064
    p['response']['content'][0]['text']=json.dumps(p['response']['structuredContent'])
    path.write_text(json.dumps(p),encoding='utf-8');collection_receipts(root)
    reference=type('Reference',(),dict(unit_multiplier=1,items=(
        FinancialItemData('balance_sheet','TOTAL_CURRENT_ASSETS','Dönen Varlıklar',Decimal(200)),)))()
    monkeypatch.setattr(service,'_kap_reference',lambda *a:(reference,{'kap_url':'https://www.kap.org.tr/tr/Bildirim/1'}))
    s=service.review_forinvest_collection(collection_root=root,output=tmp_path/'review',kap_reference_root=tmp_path/'kap')
    compared=read_csv(tmp_path/'review/kap_comparison.csv')
    assert next(r for r in compared if r['item_code']=='TOTAL_CURRENT_ASSETS')['status']=='EXACT_MATCH'
    assert s['kap_reference_status_counts']['COMPARED']==1
    assert s['active_import_allowed'] is False


def test_mavi_provider_period_uses_july_end_and_preserves_fiscal_year_on_dto(tmp_path):
    p=envelope();p['request']['codes']=['MAVI']
    p['response']['structuredContent']={'MAVI':p['response']['structuredContent']['ASTOR']}
    p['received_at']='2026-11-23T10:00:00+00:00'
    path=write_response(tmp_path,p)
    snapshot=load_balance_snapshots(path,companies=('MAVI',),term='2026-6')[0]
    assert snapshot.period_end==date(2026,7,31)
    dto=snapshot.to_financial_report(metadata(published_at=datetime(2026,9,16,tzinfo=timezone.utc)))
    assert dto.year==2026 and dto.period=='H1' and dto.period_end==date(2026,7,31)
    assert dto.available_at==snapshot.observed_at


def test_mavi_unfinished_nine_month_period_not_reported_as_missing_at_cutoff(tmp_path):
    from src.services.forinvest_balances import review_forinvest_collection
    root=collection_fixture(tmp_path);p=root/'collection_plan.json';plan=json.loads(p.read_text())
    plan.update(canonical_companies=['MAVI'],price_start='2026-10-23',price_end='2026-10-23',
        financial_period_start='2026-9',financial_period_end='2026-9')
    p.write_text(json.dumps(plan),encoding='utf-8')
    # Use empty valid responses for MAVI: no unsupported fiscal date is invented.
    for p in (root/'responses').glob('*.json'):
        envelope=json.loads(p.read_text());envelope['request']['codes']=['MAVI']
        envelope['response']['structuredContent']={} if envelope['request'].get('type')!='announcements' else {'data':[],'meta':{}}
        envelope['response']['content']=[{'type':'text','text':json.dumps(envelope['response']['structuredContent'])}]
        p.write_text(json.dumps(envelope),encoding='utf-8')
    collection_receipts(root)
    s=review_forinvest_collection(collection_root=root,output=tmp_path/'review')
    r=read_csv(tmp_path/'review/financial_period_coverage.csv')[0]
    assert r['fiscal_period_end']=='2026-10-31' and r['period_ended_by_cutoff']=='False'
    assert s['requested_statement_snapshots']==3 and s['expected_statement_snapshots']==0
    company=read_csv(tmp_path/'review/company_coverage.csv')[0]
    assert company['requested_financial_periods']=='1' and company['expected_financial_periods']=='0'
    assert all('MISSING_BALANCE' not in k and 'MISSING_INCOME' not in k and 'MISSING_CASH' not in k for k in s['issue_counts'])


def test_mavi_january_fy_end_keeps_previous_fiscal_year_label(tmp_path):
    p=envelope();p['request']['codes']=['MAVI'];block=p['response']['structuredContent']['ASTOR']
    block['periods']=['2025-12'];block['statements']={'2025-12':block['statements']['2026-6']}
    p['response']['structuredContent']={'MAVI':block};p['received_at']='2026-11-23T10:00:00+00:00'
    snapshot=load_balance_snapshots(write_response(tmp_path,p),companies=('MAVI',),term='2025-12')[0]
    dto=snapshot.to_financial_report(metadata(published_at=datetime(2026,4,10,tzinfo=timezone.utc)))
    assert dto.year==2025 and dto.period=='FY' and dto.period_end==date(2026,1,31)


def test_adapter_keeps_reviewed_measurement_and_source_filing_dates_separate(tmp_path):
    snapshot=load(write_response(tmp_path))
    review=metadata(measurement_regime='restated',measurement_date=date(2026,9,30),
        value_origin='comparative_period',version_id='reviewed-comparative',
        source_filing_period_end=date(2026,9,30),origin_published_at=datetime(2026,11,5,tzinfo=timezone.utc))
    report=snapshot.to_financial_report(review)
    assert report.period_end==date(2026,6,30) and report.measurement_date==date(2026,9,30)
    assert report.source_filing_period_end==date(2026,9,30) and report.available_at==OBSERVED
    assert report.observed_at==OBSERVED and report.historical_version_certified is False
    assert report.origin_published_at==review.origin_published_at


@pytest.mark.parametrize('changes',[
    dict(measurement_regime='restated',measurement_date=None),
    dict(origin_published_at=OBSERVED.replace(year=2027)),
    dict(value_origin='comparative_period',source_filing_period_end=None),
])
def test_adapter_rejects_incomplete_or_future_version_evidence(tmp_path,changes):
    with pytest.raises(ForInvestBalanceError):load(write_response(tmp_path)).to_financial_report(metadata(**changes))


@pytest.mark.parametrize('problem',['changed_bytes','path_escape'])
def test_version_review_sources_must_match_pinned_hashes_and_archive_root(tmp_path,problem):
    from src.services.forinvest_balances import load_reviewed_balance_versions
    p=tmp_path/'source.txt';p.write_text('original')
    name='source.txt' if problem=='changed_bytes' else '../outside.txt'
    config=dict(schema_version=1,scope='REVIEWED_BALANCE_ITEMS_ONLY_NO_ACTIVE_IMPORT',
        source_sha256={name:hashlib.sha256(p.read_bytes()).hexdigest()})
    registry=tmp_path/'reviews.json';registry.write_text(json.dumps(config))
    p.write_text('changed')
    with pytest.raises(ValueError,match='hash/path'):
        load_reviewed_balance_versions(reviews_path=registry,archive_root=tmp_path)


def test_monthly_version_export_reuses_shared_selector_and_allows_later_observation(tmp_path,monkeypatch):
    from types import SimpleNamespace
    from src.services import forinvest_balances as service
    from tests.test_point_in_time import version_pair
    old,later=version_pair()
    item=FinancialItemData('balance_sheet','TOTAL_ASSETS','Assets',Decimal(100))
    old=replace(old,source_name='KAP',items=(item,))
    later=replace(later,source_name='KAP_REVIEWED_COMPARATIVE',items=(replace(item,value=Decimal(150)),))
    provider=replace(later,source_name='FORINVEST_REVIEWED_BALANCE_SNAPSHOT',version_id='provider',
        source_report_id='provider',historical_version_certified=False,observed_at=OBSERVED)
    monkeypatch.setattr(service,'load_reviewed_balance_versions',lambda **kwargs:(old,later,provider))
    reviews=tmp_path/'registry.json';reviews.write_text('{}')
    settings=SimpleNamespace(cutoffs=lambda:(datetime(2026,10,31,tzinfo=timezone.utc),datetime(2026,11,30,tzinfo=timezone.utc)))
    output=tmp_path/'versions'
    summary=service.review_balance_versions(output=output,reviews_path=reviews,run_settings=settings)
    rows=read_csv(output/'monthly_version_selection.csv')
    assert summary['report_versions']==summary['balance_item_versions']==3
    assert rows[0]['version_id']=='original'
    assert rows[1]['status']=='NO_KNOWN_VERSION'
    assert rows[2]['version_id']=='later-comparative' and rows[3]['version_id']=='provider'
    assert all(r['available_at']<=r['as_of'] for r in rows if r['available_at'])
    assert read_csv(output/'balance_versions.csv')[0]['value']=='100'
    with pytest.raises(FileExistsError):service.review_balance_versions(output=output,reviews_path=reviews,run_settings=settings)


def test_version_ledger_help_requires_no_login_or_database():
    result=subprocess.run([sys.executable,'-m','scripts.compare_forinvest_balances','versions','--help'],
        capture_output=True,timeout=30)
    assert result.returncode==0 and b'--reviews' in result.stdout

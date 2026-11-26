from pathlib import Path
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal as D
import json
import os
import subprocess
import sys
import pytest
from src.file_io import read_csv,write_csv
from src.providers.data import FinancialItemData,FinancialReportData
from src.services.database_ratios import load_local_ratio_inputs
from src.services.import_datastore import import_datastore_sources
from tests.test_datastore_import import valuation_fixture

@pytest.fixture
def archives(tmp_path,monkeypatch):
    source=tmp_path/'valuation.xlsx'
    valuation_fixture(source)
    folder=import_datastore_sources(valuation_paths=[source],company_codes=['TEST']).write(tmp_path/'staged')
    report=FinancialReportData('TEST',2025,'Q2',date(2025,6,30),1,
        datetime.fromisoformat('2025-08-01T20:00:00+03:00'),datetime.fromisoformat('2025-08-01T20:00:00+03:00'),
        True,'TRY',1,'KAP','1','https://www.kap.org.tr/tr/Bildirim/1',
        (FinancialItemData('BALANCE_SHEET','CASH','Nakit ve Nakit Benzerleri',D('123.5'),comparative_value=D('100')),))
    monkeypatch.setattr('src.providers.kap_dataset.load_financial_reports',lambda path:(report,))
    return folder,report

def load(folder):
    return load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST',))

def test_local_inputs_preserve_source_values_unknown_availability_and_db_representation(archives):
    folder,report=archives
    data=load(folder)
    assert len(data.reports)==len(data.valuations)==1 and data.prices==()
    item=data.reports[0].items[0]
    assert str(item.value)=='123.5000' and item.value==report.items[0].value
    assert str(item.comparative_value)=='100.0000'
    assert data.reports[0].published_at.tzinfo==timezone.utc
    assert data.reports[0].published_at==report.published_at
    assert data.valuations[0].available_at is None and data.valuations[0].published_at is None
    assert data.valuations[0].market_cap_try==D('1234567')


@pytest.mark.parametrize('database_url', [None, 'invalid-database://unused'])
def test_local_loading_and_calculation_do_not_use_database_configuration(archives, database_url):
    folder,_ = archives
    code = """
import sys, sqlalchemy
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch
def forbidden(*args, **kwargs):
    raise AssertionError('Local calculation must not create a database engine')
sqlalchemy.create_engine = forbidden
from src.services.database_ratios import load_local_ratio_inputs, calculate_database_ratios
with patch('src.providers.kap_dataset.load_financial_reports', return_value=()):
    data = load_local_ratio_inputs(kap_dataset='unused', datastore_dataset=sys.argv[1], company_codes=('TEST',))
assert data.valuations[0].market_cap_try == Decimal('1234567')
assert data.valuations[0].available_at is None
result = calculate_database_ratios(as_of=datetime(2026,10,23,tzinfo=timezone.utc),
    company_codes=('AEFES',), mode='research', database_inputs=data)
assert len(result.batch.results) == 13
"""
    environment = dict(os.environ, PYTHON_DOTENV_DISABLED='1')
    environment.pop('DATABASE_URL', None)
    if database_url is not None:
        environment['DATABASE_URL'] = database_url
    result = subprocess.run([sys.executable,'-B','-c',code,str(folder)],
        cwd=Path(__file__).resolve().parents[1],env=environment,capture_output=True,text=True,timeout=30)
    assert result.returncode == 0, result.stderr

@pytest.mark.parametrize('damage',['archive','csv','path','source_id'])
def test_modified_sources_or_staged_rows_are_not_silently_loaded(archives,damage):
    folder,_=archives
    manifest=json.loads((folder/'manifest.json').read_text())
    if damage=='archive':
        path=folder/manifest['sources'][0]['archived_path'];path.write_bytes(path.read_bytes()+b'changed')
    elif damage=='csv':
        path=folder/'monthly_valuations.csv';rows=read_csv(path);rows[0]['market_cap_try']='999';write_csv(path,rows)
    else:
        manifest['sources'][0]['archived_path' if damage=='path' else 'source_id']='../outside' if damage=='path' else 'f'*64
        (folder/'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match='differ|mismatch'):
        load(folder)

def test_excess_financial_precision_is_rejected_instead_of_rounded(archives,monkeypatch):
    folder,report=archives
    changed=replace(report,items=(replace(report.items[0],value=D('0.00001')),))
    monkeypatch.setattr('src.providers.kap_dataset.load_financial_reports',lambda path:(changed,))
    with pytest.raises(ValueError,match='precision'):
        load(folder)


def test_wider_requested_universe_keeps_gaps_and_does_not_expand_staged_archive(archives):
    folder,_=archives
    before=(folder/'monthly_valuations.csv').read_bytes()
    data=load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST','OTHER'))
    assert [r.company_code for r in data.valuations]==['TEST']
    assert {r.company_ticker for r in data.reports}=={'TEST'}
    assert (folder/'monthly_valuations.csv').read_bytes()==before


def test_narrower_request_still_checks_all_staged_rows(archives):
    folder,_=archives
    data=load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('ABSENT',))
    assert data.reports==data.valuations==data.prices==()
    rows=read_csv(folder/'monthly_valuations.csv');rows[0]['market_cap_try']='7'
    write_csv(folder/'monthly_valuations.csv',rows)
    with pytest.raises(ValueError,match='differ'):
        load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('ABSENT',))


def test_additional_financial_archives_are_opt_in_and_do_not_change_main_inputs(archives,monkeypatch):
    folder,report=archives
    extra=replace(report,company_ticker='OTHER',source_report_id='extra')
    monkeypatch.setattr('src.providers.kap_dataset.load_financial_reports',lambda p:(extra,) if str(p)=='extra' else (report,))
    before=load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST','OTHER'))
    after=load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST','OTHER'),additional_kap_datasets=('extra',))
    assert [r.company_ticker for r in before.reports]==['TEST']
    assert {r.company_ticker for r in after.reports}=={'TEST','OTHER'}
    assert after.reports[0]==before.reports[0]
    def values(rows):return [{c.name:getattr(row,c.name) for c in row.__table__.columns} for row in rows]
    assert values(after.valuations)==values(before.valuations)


def test_duplicate_archives_deduplicate_identical_versions_and_reject_conflicts(archives,monkeypatch):
    folder,report=archives
    same=load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST',),additional_kap_datasets=('extra',))
    assert len(same.reports)==1
    conflict=replace(report,items=(replace(report.items[0],value=D('999')),))
    monkeypatch.setattr('src.providers.kap_dataset.load_financial_reports',lambda p:(conflict,) if str(p)=='extra' else (report,))
    with pytest.raises(ValueError,match='Conflicting'):
        load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST',),additional_kap_datasets=('extra',))


@pytest.mark.parametrize('damage',['changed_source','path_escape'])
def test_additional_collection_receipt_checks_sources_before_loading(archives,tmp_path,damage):
    import hashlib
    folder,_=archives
    extra=tmp_path/'extra';extra.mkdir();(extra/'manifest.csv').write_text('manifest')
    source=extra/'source.csv';source.write_text('original')
    name='source.csv' if damage=='changed_source' else '../outside.csv'
    receipt=dict(manifest_sha256=hashlib.sha256((extra/'manifest.csv').read_bytes()).hexdigest(),
        source_file_sha256={name:hashlib.sha256(source.read_bytes()).hexdigest()})
    (extra/'collection_receipt.json').write_text(json.dumps(receipt))
    source.write_text('changed')
    with pytest.raises(ValueError,match='hash/path'):
        load_local_ratio_inputs(kap_dataset='unused',datastore_dataset=folder,company_codes=('TEST',),additional_kap_datasets=(extra,))

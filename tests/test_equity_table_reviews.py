import hashlib
import json
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

import pytest

from src.providers.equity_table_reviews import closing_amounts, closing_rows, reconcile_rows, resolve_equity_table_comparative
from src.providers.measurement_basis import MeasurementBasis, policy_proves_nominal_date
from tests.test_ratio_metric_snapshots import make_report


def test_parent_column_reconciles_components_and_group_total_for_both_dates():
    assert reconcile_rows(list(map(Decimal,[40,60,100,20,120])),
                          list(map(Decimal,[30,40,70,10,80])),Decimal(100),Decimal(120)) == 2
    with pytest.raises(ValueError):
        reconcile_rows(list(map(Decimal,[40,60,100,20,120])),
                       list(map(Decimal,[30,41,70,10,80])),Decimal(100),Decimal(120))
    with pytest.raises(ValueError):
        reconcile_rows(list(map(Decimal,[40,60,100,20,121])),
                       list(map(Decimal,[30,40,70,10,80])),Decimal(100),Decimal(120))


def test_date_bound_closing_rows_do_not_accept_headers_or_wrong_dates():
    line='31 Mart 2025 tarihi itibarıyla bakiyeler 30 40 70 10 80'
    assert closing_amounts(line,date(2025,3,31)) == list(map(Decimal,[30,40,70,10,80]))
    assert closing_amounts(line,date(2024,3,31)) is None
    assert closing_amounts('31 Mart 2025 30 40 70 10 80',date(2025,3,31)) is None
    assert closing_amounts(line+' NOT 4',date(2025,3,31)) is None


def test_wrapped_closing_row_does_not_absorb_numeric_page_footer():
    text='\n\n31 Mart 2025 İtibarıyla\nBakiyeler\n30 40 70 10 80\n\n5'
    rows=closing_rows(text,date(2025,3,31))
    assert len(rows)==1
    assert rows[0][1]==list(map(Decimal,[30,40,70,10,80]))


def test_split_pdf_policy_verb_requires_explicit_date_and_no_inflation_clause():
    text='30.06.2024 tarihli finansal tablolarda TMS 29 uygulanmam ış ve enflasyon düzeltmesi yapılmamıştır.'
    assert policy_proves_nominal_date(text,date(2024,6,30))
    assert not policy_proves_nominal_date(text,date(2025,6,30))
    assert not policy_proves_nominal_date(text.replace('ve enflasyon düzeltmesi yapılmamıştır.',''),date(2024,6,30))


@pytest.fixture
def reviewed(tmp_path):
    report=make_report(period='Q1',period_end=date(2026,3,31),
        available_at=datetime(2026,5,1,tzinfo=timezone.utc),source_report_id='110',
        values={'EQUITY_ATTRIBUTABLE_TO_OWNERS':100,'TOTAL_EQUITY':120},unit_multiplier=1000)
    report=replace(report,source_name='KAP',source_url='https://www.kap.org.tr/tr/Bildirim/110')
    folder=tmp_path/'outputs/financial_notes/ASELS/110';folder.mkdir(parents=True)
    pdf=b'reviewed-source-pdf';parent=b'reviewed-source-notice'
    (folder/'financial_report.pdf').write_bytes(pdf);(folder/'notice.html').write_bytes(parent)
    row=dict(company_code='ASELS',report_id='110',period_end='2026-03-31',scope='consolidated',
        published_at=report.published_at.isoformat(),source_url='https://www.kap.org.tr/tr/api/file/download/proof',
        sha256=hashlib.sha256(pdf).hexdigest(),parent_sha256=hashlib.sha256(parent).hexdigest(),
        currency='TRY',unit_multiplier=1000,lag_period_end='2025-03-31',page=1,owner_column=2,lag_equity='70',
        current_line='31 Mart 2026 itibarıyla bakiyeler 40 60 100 20 120',
        lag_line='31 Mart 2025 itibarıyla bakiyeler 30 40 70 10 80')
    (folder/'evidence.json').write_text(json.dumps(dict(row,parent_url=report.source_url)),encoding='utf-8')
    text=('KONSOLİDE ÖZKAYNAKLAR DEĞİŞİM TABLOSU\n'
          'Tutarlar bin Türk Lirası 31 Mart 2026 tarihindeki satın alma gücü ile ifade edilmiştir.\n'
          +row['current_line']+'\n'+row['lag_line'])
    pages=folder/'pages.json';pages.write_text(json.dumps([dict(page=1,text=text)]),encoding='utf-8')
    row['pages_sha256']=hashlib.sha256(pages.read_bytes()).hexdigest()
    registry=tmp_path/'reviews.json'
    registry.write_text(json.dumps(dict(schema_version=1,reviews=[row])),encoding='utf-8')
    return report,folder,registry,row


def test_source_locked_equity_comparative_preserves_parent_scope_and_units(reviewed,tmp_path):
    report,folder,registry,row=reviewed
    with patch('src.providers.equity_table_reviews.resolve_measurement_basis',
               return_value=MeasurementBasis('restated',report.period_end)):
        result=resolve_equity_table_comparative(report,period_end=date(2025,3,31),
            reviews_path=registry,archive_root=tmp_path)
    assert result.value == Decimal(70000)
    assert row['sha256'] in result.source_ids[-1]


@pytest.mark.parametrize('change',['pdf','pages','amount','scope','wrong_date'])
def test_changed_source_or_review_cannot_reopen_equity(reviewed,tmp_path,change):
    report,folder,registry,row=reviewed
    if change=='pdf': (folder/'financial_report.pdf').write_bytes(b'changed')
    elif change=='pages': (folder/'pages.json').write_text('[]',encoding='utf-8')
    elif change=='amount':
        row['lag_equity']='71';registry.write_text(json.dumps(dict(schema_version=1,reviews=[row])),encoding='utf-8')
    elif change=='scope': report=replace(report,is_consolidated=False)
    with patch('src.providers.equity_table_reviews.resolve_measurement_basis',
               return_value=MeasurementBasis('restated',report.period_end)):
        result=resolve_equity_table_comparative(report,
            period_end=date(2024 if change=='wrong_date' else 2025,3,31),reviews_path=registry,archive_root=tmp_path)
    assert result is None or result.value is None

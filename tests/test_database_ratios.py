import tempfile
import unittest
import pytest
from dataclasses import replace
from datetime import date,datetime,timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.datastore_models import DataStoreDailyPrice,DataStoreMonthlyValuation,DataStoreSource
from src.models import Company,FinancialReport,FinancialItem
from src.providers.database_ratios import normalize_stored_items, report_from_database, serialize_report_metadata
from src.normalization.financial_items import FinancialItemMapper
from src.ratios.results import RatioStatus
from src.services.database_ratios import calculate_database_ratios
from src.services.score_companies import score_companies


def _stored_report(report):
    from dataclasses import asdict
    from src.services.point_in_time import report_known_at
    values = {key: getattr(report, key) for key in (
        'year', 'period', 'period_end', 'version', 'published_at', 'is_consolidated',
        'currency', 'unit_multiplier', 'source_name', 'source_report_id', 'source_url', 'correction_status')}
    return SimpleNamespace(**values, available_at=report_known_at(report),
        report_metadata=serialize_report_metadata(report),
        items=[SimpleNamespace(id=i, **asdict(item)) for i,item in enumerate(report.items, 1)])


def test_sql_adapter_preserves_report_revision_and_measurement_metadata():
    from tests.test_point_in_time import version_pair
    from src.services.point_in_time import report_known_at, select_report_versions_as_of
    old,revised = version_pair()
    restored = report_from_database(_stored_report(revised), revised.company_ticker)
    assert restored == replace(revised, available_at=report_known_at(revised))
    assert restored.measurement_date != restored.period_end
    assert not select_report_versions_as_of((restored,), datetime(2026,10,23,tzinfo=timezone.utc))
    assert select_report_versions_as_of((restored,), datetime(2026,11,6,tzinfo=timezone.utc))


def test_sql_adapter_preserves_false_certification_and_exact_observation_boundary():
    from tests.test_point_in_time import version_pair
    from src.services.point_in_time import select_report_versions_as_of
    from datetime import timedelta
    _,revised = version_pair()
    observed = replace(revised, source_name='FORINVEST', historical_version_certified=False,
        observed_at=datetime(2026,11,26,12,tzinfo=timezone.utc))
    restored = report_from_database(_stored_report(observed), observed.company_ticker)
    assert restored.historical_version_certified is False
    assert restored.observed_at == observed.observed_at
    assert restored.version_id == observed.version_id
    assert not select_report_versions_as_of((restored,), observed.observed_at-timedelta(microseconds=1))
    assert select_report_versions_as_of((restored,), observed.observed_at)[0] == restored


@pytest.mark.parametrize('damage', ['missing', 'empty', 'schema', 'certification', 'observation', 'evidence'])
def test_sql_adapter_does_not_certify_missing_or_corrupt_provider_metadata(damage):
    from tests.test_point_in_time import version_pair
    _,report = version_pair()
    report = replace(report, source_name='FORINVEST', historical_version_certified=False,
        observed_at=datetime(2026,11,26,tzinfo=timezone.utc))
    row = _stored_report(report)
    if damage == 'missing': del row.report_metadata
    elif damage == 'empty': row.report_metadata = {}
    elif damage == 'schema': row.report_metadata['schema_version'] = True
    elif damage == 'certification': row.report_metadata['historical_version_certified'] = 'false'
    elif damage == 'observation': row.report_metadata['observed_at'] = None
    else: row.report_metadata['measurement_evidence'] = 'not-a-list'
    with pytest.raises(ValueError):
        report_from_database(row, report.company_ticker)


def test_postgresql_report_metadata_roundtrip_and_revision_selection():
    """Use real PostgreSQL temp tables; never write to finance source tables."""
    import os
    from unittest.mock import patch
    from sqlalchemy import MetaData, select
    from sqlalchemy.schema import CreateTable
    from src.database import Base, create_database_engine
    from src.services.import_financial_reports import import_kap_dataset
    from src.providers.database_ratios import load_database_ratio_inputs
    from src.services.point_in_time import report_known_at, select_report_as_of
    from src.providers.data import FinancialItemData
    from src.financial_report_queries import get_preferred_report_as_of, get_latest_report_as_of, get_universe_reports_as_of
    from tests.test_point_in_time import version_pair

    url = os.environ.get('SQL_TEST_POSTGRES_URL')
    if not url:
        pytest.skip('Set SQL_TEST_POSTGRES_URL for isolated PostgreSQL integration')
    engine = create_database_engine(url)
    assert engine.dialect.name == 'postgresql'
    old,revised = version_pair()
    item = FinancialItemData('balance_sheet', 'TOTAL_CURRENT_ASSETS', 'Dönen Varlıklar',
        Decimal('123.4567'), period_end=old.period_end, comparative_value=Decimal('100.0001'),
        comparative_period_end=date(2024,12,31), comparative_basis='same_filing_reported_comparative',
        comparative_source_column=4)
    old = replace(old, source_name='KAP', items=(item,))
    revised = replace(revised, source_name='KAP', items=(replace(item,value=Decimal('234.5678')),))
    observed = replace(revised, source_name='FORINVEST', source_report_id='provider-snapshot',
        version=99, version_id='provider-version', historical_version_certified=False,
        observed_at=datetime(2026,11,26,12,tzinfo=timezone.utc))
    correction = replace(old, source_report_id='correction', version=3, version_id='correction',
        published_at=datetime(2026,11,10,tzinfo=timezone.utc),
        available_at=datetime(2026,11,10,tzinfo=timezone.utc))
    reports = (old,revised,observed,correction)
    temporary = MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(temporary, schema='pg_temp', referred_schema_fn=lambda *args:'pg_temp')
    try:
        with engine.connect().execution_options(schema_translate_map={'finance':'pg_temp'}) as connection:
            transaction = connection.begin()
            try:
                for table in temporary.sorted_tables:
                    assert table.schema == 'pg_temp'
                    ddl = str(CreateTable(table).compile(dialect=connection.dialect))
                    assert 'CREATE TABLE' in ddl
                    connection.exec_driver_sql(ddl.replace('CREATE TABLE','CREATE TEMPORARY TABLE',1))
                factory = sessionmaker(bind=connection,expire_on_commit=False,join_transaction_mode='create_savepoint')
                companies = [dict(ticker='THYAO',company_name='Integration fixture',sector=None,kap_member_id=None)]
                with patch('src.services.import_financial_reports.load_company_rows',return_value=companies), \
                     patch('src.services.import_financial_reports.load_financial_reports',return_value=reports):
                    import_kap_dataset('unused',session_factory=factory)
                    import_kap_dataset('unused',session_factory=factory)
                with factory() as session:
                    rows = session.scalars(select(FinancialReport)).all()
                    assert len(rows) == 4
                    restored = {(r.source_name,r.source_report_id):report_from_database(r,'THYAO') for r in rows}
                    for original in reports:
                        actual = restored[original.source_name,original.source_report_id]
                        assert actual == replace(original,available_at=report_known_at(original))
                    for stamp,expected in [(datetime(2026,10,23,tzinfo=timezone.utc),old),
                        (datetime(2026,11,6,tzinfo=timezone.utc),revised),
                        (datetime(2026,11,27,tzinfo=timezone.utc),correction)]:
                        data = load_database_ratio_inputs(session,company_codes=('THYAO',),as_of=stamp)
                        assert select_report_as_of(data.reports,stamp).source_report_id == expected.source_report_id
                        assert get_preferred_report_as_of(session,'THYAO',stamp).source_report_id == expected.source_report_id
                        company_id = rows[0].company_id
                        assert get_latest_report_as_of(session,company_id,stamp).source_report_id == expected.source_report_id
                        assert get_universe_reports_as_of(session,('THYAO',),stamp)[0].source_report_id == expected.source_report_id
                    assert restored['FORINVEST','provider-snapshot'].historical_version_certified is False
            finally:
                transaction.rollback()
    finally:
        engine.dispose()

AS_OF=datetime(2026,10,23,20,59,59,tzinfo=timezone.utc)


class DatabaseRatioTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite+pysqlite:///:memory:')
        self.addCleanup(self.engine.dispose)
        with self.engine.connect() as connection:
            connection.exec_driver_sql("ATTACH DATABASE ':memory:' AS finance")
            for model in (Company,FinancialReport,FinancialItem,DataStoreSource,DataStoreMonthlyValuation,DataStoreDailyPrice):
                model.__table__.create(connection)
            connection.commit()
        self.factory=sessionmaker(bind=self.engine,expire_on_commit=False)
        with self.factory.begin() as s:
            s.add(DataStoreSource(source_id='a'*64,kind='fixture',metadata_json={}))
            s.add(self.valuation())
            s.add(DataStoreDailyPrice(source_id='a'*64,instrument_code='AEFES.E',company_code='AEFES',
                session_date=date(2026,10,23),verification_status='SOURCE_REPORTED',
                open=10,high=12,low=9,close=11,previous_close=10,traded_volume=100,traded_value_try=1100,
                price_adjustment='UNKNOWN',record_data={'source_row':3}))

    def valuation(self,**changes):
        values=dict(source_id='a'*64,instrument_code='AEFES.E',company_code='AEFES',snapshot_date=date(2026,9,30),
            verification_status='SOURCE_REPORTED',market_cap_try=Decimal('1000'),net_income_ttm_try=Decimal('100'),
            equity_try=Decimal('500'),net_cash_dividend_try=Decimal('20'),pe=Decimal('10'),pb=Decimal('2'),
            dividend_yield_pct=Decimal('2'),record_data={'source_row':7,'currency':'TRY'})
        values.update(changes)
        return DataStoreMonthlyValuation(**values)

    def calculate(self,**kwargs):
        return calculate_database_ratios(as_of=AS_OF,company_codes=['AEFES'],session_factory=self.factory,**kwargs)

    def test_research_reuses_engine_formulas_with_separate_monthly_and_daily_dates(self):
        batch=self.calculate(mode='research')
        values={r.ratio_code:r for r in batch.batch.results}
        self.assertEqual(len(values),13)
        for code,value in [('PRICE_TO_EARNINGS','10'),('PRICE_TO_BOOK','2'),('DIVIDEND_YIELD','0.02')]:
            self.assertEqual(values[code].value,Decimal(value))
            self.assertEqual(values[code].status,RatioStatus.RESEARCH_ONLY)
        self.assertEqual(values['DIVIDEND_YIELD'].unit,'percent')
        dividend_check=next(c for c in batch.comparisons if c['ratio_code']=='DIVIDEND_YIELD')
        self.assertEqual(dividend_check['source_reported'],Decimal('2'))
        self.assertEqual(dividend_check['source_in_result_unit'],Decimal('0.02'))
        self.assertEqual({c['comparison_status'] for c in batch.comparisons},{'MATCH'})
        context=batch.context[0]
        self.assertEqual(context['valuation_date'],date(2026,9,30))
        self.assertEqual(context['price_date'],date(2026,10,23))
        self.assertEqual(context['source_previous_close_change_pct'],Decimal('10'))
        self.assertIn('HISTORICAL_AVAILABILITY_UNKNOWN',values['DIVIDEND_YIELD'].flags)
        self.assertIsNone(values['DIVIDEND_YIELD'].report_available_at)

    def test_default_mode_blocks_unverified_source_snapshots(self):
        batch=self.calculate()
        for result in batch.batch.results:
            if result.ratio_code in ('PRICE_TO_EARNINGS','PRICE_TO_BOOK','DIVIDEND_YIELD'):
                self.assertEqual(result.status,RatioStatus.UNVERIFIED_INPUT)
                self.assertIsNone(result.value)

    def test_future_date_and_explicit_future_publication_are_excluded(self):
        with self.assertRaisesRegex(ValueError,'Future'):
            self.calculate(valuation_date=date(2026,10,31))
        with self.factory.begin() as s:
            s.add(self.valuation(snapshot_date=date(2026,10,31)))
            row=s.get(DataStoreMonthlyValuation,{'source_id':'a'*64,'instrument_code':'AEFES.E','snapshot_date':date(2026,9,30)})
            row.available_at=datetime(2026,10,24,tzinfo=timezone.utc)
        batch=self.calculate(mode='research')
        self.assertIsNone(batch.context[0]['valuation_date'])
        self.assertEqual(batch.comparisons,())

    def test_zero_missing_negative_dividends_and_loss_denominator(self):
        key={'source_id':'a'*64,'instrument_code':'AEFES.E','snapshot_date':date(2026,9,30)}
        for amount,status in [(Decimal(0),RatioStatus.RESEARCH_ONLY),(None,RatioStatus.MISSING_INPUT),
                              (Decimal(-1),RatioStatus.INVALID_DENOMINATOR)]:
            with self.subTest(amount=amount):
                with self.factory.begin() as s:
                    row=s.get(DataStoreMonthlyValuation,key)
                    row.net_cash_dividend_try=amount
                    row.net_income_ttm_try=-100
                results={r.ratio_code:r for r in self.calculate(mode='research').batch.results}
                self.assertEqual(results['DIVIDEND_YIELD'].status,status)
                if amount==0:self.assertEqual(results['DIVIDEND_YIELD'].value,0)
                self.assertEqual(results['PRICE_TO_EARNINGS'].status,RatioStatus.INVALID_DENOMINATOR)

    def test_ambiguous_same_date_versions_are_not_resolved_by_import_order(self):
        with self.factory.begin() as s:
            s.add(DataStoreSource(source_id='b'*64,kind='fixture',metadata_json={}))
            s.add(self.valuation(source_id='b'*64))
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            self.calculate(mode='research')

    def test_research_values_cannot_enter_a_dividend_score(self):
        result=next(r for r in self.calculate(mode='research').batch.results if r.ratio_code=='DIVIDEND_YIELD')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            strategy=Path(temp)/'strategy.toml'
            strategy.write_text('''schema_version=1
[strategy]
id="test"
version="1"
minimum_peers=3
minimum_ratios=1
top_n=3
missing_policy="exclude_company"
peer_policy="same_sector_group"
normalization="average_rank_percentile"
[weights]
DIVIDEND_YIELD="1"
''',encoding='utf-8')
            codes=['AEFES','ASELS','ASTOR']
            decisions,_=score_companies([replace(result,company_code=c) for c in codes],
                as_of=result.as_of,company_codes=codes,strategy_path=strategy)
        self.assertTrue(all(r['status']=='EXCLUDED' and r['score'] is None for r in decisions))

    def test_database_financial_adapter_keeps_comparative_period_scope_and_units(self):
        item=SimpleNamespace(statement_type='income_statement',item_code='REVENUE',item_name='Sales',
            value=Decimal('123.4567'),period_start=date(2026,1,1),period_end=date(2026,6,30),
            comparative_value=Decimal('100'),comparative_period_start=date(2025,1,1),
            comparative_period_end=date(2025,6,30),comparative_basis='same_filing_reported_comparative',comparative_source_column=4)
        row=SimpleNamespace(year=2026,period='H1',period_end=date(2026,6,30),version=2,
            published_at=AS_OF,available_at=AS_OF,is_consolidated=True,currency='TRY',unit_multiplier=1000,
            source_name='KAP',source_report_id='123',source_url='https://www.kap.org.tr/',
            correction_status='CORRECTED',items=[item])
        report=report_from_database(row,'AEFES')
        self.assertEqual(report.items[0].value,Decimal('123.4567'))
        self.assertEqual(report.items[0].comparative_period_start,date(2025,1,1))
        self.assertEqual(report.unit_multiplier,1000)
        self.assertTrue(report.is_consolidated)
        self.assertEqual(report.version,2)

    def test_legacy_raw_labels_are_renormalized_without_changing_values_or_order(self):
        def item(number,value):
            return SimpleNamespace(id=number,statement_type='balance_sheet',item_code='RAW_BALANCE_SHEET_abc',
                item_name='Kontrol Gücü Olmayan Paylar',value=value,period_start=None,period_end=None,
                comparative_value=None,comparative_period_start=None,comparative_period_end=None,
                comparative_basis='',comparative_source_column=None)
        first,second=item(1,Decimal(0)),item(2,None)
        result=normalize_stored_items([second,first],FinancialItemMapper.from_csv())
        self.assertEqual(result[0].item_code,'NONCONTROLLING_INTERESTS')
        self.assertEqual(result[1].item_code,'NONCONTROLLING_INTERESTS__2')
        self.assertEqual(result[0].value,0)
        self.assertIsNone(result[1].value)
        self.assertEqual(first.item_code,'RAW_BALANCE_SHEET_abc')


def test_monthly_input_audit_marks_inapplicable_bank_inputs_separately():
    from src.providers.database_ratios import DatabaseRatioInputs
    from src.services.database_ratios import summarize_monthly_metric_inputs
    from src.sectors import load_sector_catalog
    result=calculate_database_ratios(as_of=AS_OF,company_codes=('HALKB',),mode='historical',
        database_inputs=DatabaseRatioInputs((),(),()),sector_catalog=load_sector_catalog(universe_id='bist50_2025_10_23'),
        audit_company_codes=('HALKB',))
    rows=[r for r in result.metric_inputs if r['ratio_code']=='CURRENT_RATIO']
    assert rows and all(r['input_status']=='NOT_APPLICABLE' for r in rows)
    summary=summarize_monthly_metric_inputs(result.metric_inputs)[0]
    assert 'CURRENT_ASSETS' not in summary['missing_financial_inputs']
    assert summary['calculated_ratio_count']==0


def test_monthly_input_audit_does_not_change_ratio_results_and_uses_the_real_source_snapshot():
    fixture=DatabaseRatioTests()
    fixture.setUp()
    try:
        before=fixture.calculate(mode='research')
        after=fixture.calculate(mode='research',audit_company_codes=('AEFES',))
        assert after.batch.results==before.batch.results and after.context==before.context
        row=next(r for r in after.metric_inputs if r['ratio_code']=='PRICE_TO_EARNINGS' and r['input_code']=='MARKET_CAP')
        assert row['value']==Decimal('1000') and row['input_status']=='AVAILABLE'
        assert row['ratio_status']=='RESEARCH_ONLY' and 'datastore_security_snapshot' in row['metric_basis']
        assert before.metric_inputs==()
    finally:
        fixture.tearDown()


if __name__=='__main__':unittest.main()

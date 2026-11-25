"""Raw-price and dividend accounting gates, using offline synthetic evidence."""
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D
import hashlib
import json

import pytest

from src.providers.datastore import load_reviewed_price_bases, DataStoreValidationError
from src.providers.dividends import CashDividendEvent
from src.providers.kap_capital import ISTANBUL
from src.services.portfolio_policy import (
    load_portfolio_policy, dividend_cash_per_unit, dividend_day_end_balances,
)


def dividend():
    return CashDividendEvent(
        company_code='DEMO', security_code='DEMO', isin='TRADEMO00011',
        ex_date=date(2026,3,16), record_date=date(2026,3,17), payment_date=date(2026,3,18),
        gross_per_unit=D('3.1234567'), net_per_unit=D('2.6549382'), withholding_pct=D(15),
        quoted_nominal_unit_try=D(1), available_at=datetime(2026,2,1,tzinfo=ISTANBUL),
        source_id='42',source_url='https://www.kap.org.tr/tr/Bildirim/42',source_sha256='fixture',
        installment='Peşin',
    )


def test_default_policy_uses_reported_net_and_separate_gross_without_tax_recalculation():
    policy=load_portfolio_policy()
    assert policy.dividend_basis=='NET'
    assert dividend_cash_per_unit(dividend(),policy,price_basis='RAW_TRADED')==D('2.6549382')
    assert dividend_cash_per_unit(dividend(),policy.gross_comparison(),price_basis='RAW_TRADED')==D('3.1234567')
    assert policy.dividend_basis=='NET'  # Comparison does not mutate the primary run.


def test_adjusted_policy_never_adds_dividend_cash_or_capital_multiplier():
    from src.services.portfolio_policy import PortfolioPolicy,adjusted_interval_return
    policy=PortfolioPolicy('test','EMBEDDED','CORPORATE_ACTION_ADJUSTED')
    assert dividend_cash_per_unit(dividend(),policy,price_basis='CORPORATE_ACTION_ADJUSTED')==0
    result=adjusted_interval_return(D(100),D(110),policy=policy,dividends=[dividend()],capital_actions=['BONUS'])
    assert result['provider_adjusted_return']==D('0.1')
    assert result['separate_dividend_cash']==0 and result['separate_share_multiplier']==1
    assert result['cash_events_not_added']==result['capital_events_not_applied']==1
    assert result['net_return'] is result['gross_return'] is None
    assert result['raw_execution_allowed'] is False
    with pytest.raises(ValueError):policy.gross_comparison()
    with pytest.raises(ValueError):
        dividend_cash_per_unit(dividend(),load_portfolio_policy(),price_basis='CORPORATE_ACTION_ADJUSTED')


@pytest.mark.parametrize('basis',['NET','GROSS'])
def test_adjusted_series_cannot_claim_separate_net_or_gross(basis):
    from src.services.portfolio_policy import PortfolioPolicy
    with pytest.raises(ValueError):PortfolioPolicy('test',basis,'CORPORATE_ACTION_ADJUSTED')


@pytest.mark.parametrize('basis',['UNKNOWN','SPLIT_ADJUSTED','TOTAL_RETURN_ADJUSTED','UNSPECIFIED'])
def test_unproved_or_adjusted_prices_cannot_be_combined_with_explicit_actions(basis):
    with pytest.raises(ValueError,match='raw traded'):
        dividend_cash_per_unit(dividend(),load_portfolio_policy(),price_basis=basis)


def test_right_is_receivable_on_ex_date_and_cash_only_at_payment_day_end():
    policy=load_portfolio_policy()
    def balances(day):
        return dividend_day_end_balances(dividend(),quoted_units_before_ex=D(100),
            day=date(2026,3,day),policy=policy,price_basis='RAW_TRADED')
    assert set(balances(13).values())=={D(0)}
    for day in (16,17):
        assert balances(day)==dict(entitlement=D('265.4938200'),receivable=D('265.4938200'),
                                  paid_cash=D(0),cash_eligible_for_rebalance=D(0))
    assert balances(18)==dict(entitlement=D('265.4938200'),receivable=D(0),
                             paid_cash=D('265.4938200'),cash_eligible_for_rebalance=D(0))
    assert balances(19)['cash_eligible_for_rebalance']==D('265.4938200')
    # Post-ex-date sale is irrelevant: the caller retains the old-holder snapshot.
    assert balances(25)['paid_cash']==D('265.4938200')


def test_zero_right_on_entry_day_and_nominal_unit_is_not_legal_share_count():
    state=dividend_day_end_balances(dividend(),quoted_units_before_ex=D(0),day=date(2026,3,18),
        policy=load_portfolio_policy(),price_basis='RAW_TRADED')
    assert set(state.values())=={D(0)}
    with pytest.raises(ValueError,match='quoted-unit'):
        dividend_cash_per_unit(replace(dividend(),quoted_nominal_unit_try=D('0.01')),
                               load_portfolio_policy(),price_basis='RAW_TRADED')


@pytest.mark.parametrize('units',[D(-1),D('NaN'),D('Infinity'),100.0])
def test_invalid_quantity_is_not_used(units):
    with pytest.raises(ValueError,match='quoted units'):
        dividend_day_end_balances(dividend(),quoted_units_before_ex=units,day=date(2026,3,18),
            policy=load_portfolio_policy(),price_basis='RAW_TRADED')


def test_gross_and_net_nav_do_not_jump_again_when_receivable_turns_into_cash():
    event=replace(dividend(),gross_per_unit=D(10),net_per_unit=D('8.5'))
    for policy,expected in [(load_portfolio_policy(),D('9850')),
                            (load_portfolio_policy().gross_comparison(),D('10000'))]:
        values=[]
        for day in (16,17,18,19):
            b=dividend_day_end_balances(event,quoted_units_before_ex=D(100),day=date(2026,3,day),
                                      policy=policy,price_basis='RAW_TRADED')
            values.append(D(100)*D(90)+b['receivable']+b['paid_cash'])
        assert values==[expected]*4


@pytest.mark.parametrize('field,value',[('reinvestment','EX_DATE'),('required_price_basis','TOTAL_RETURN_ADJUSTED'),
                                       ('primary_dividend_basis','GUESS'),('comparison_dividend_basis','NET')])
def test_unsupported_policy_settings_are_rejected(tmp_path,field,value):
    from src.services.portfolio_policy import DEFAULT_POLICY
    lines=DEFAULT_POLICY.read_text(encoding='utf-8').splitlines()
    path=tmp_path/'policy.toml'
    path.write_text('\n'.join(f'{field} = "{value}"' if line.startswith(field+' =') else line for line in lines),encoding='utf-8')
    with pytest.raises(ValueError):load_portfolio_policy(path)


def basis_fixture(tmp_path):
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    dataset=tmp_path/'dataset';dataset.mkdir()
    source=dataset/'daily.csv';source.write_bytes(b'original-source-bytes')
    source_id=digest(source)
    (dataset/'manifest.json').write_text(json.dumps(dict(sources=[dict(kind='daily_prices',
        source_id=source_id,source_sha256=source_id,archived_path='daily.csv')])))
    (dataset/'datastore_daily_prices.csv').write_bytes(b'exact-export-bytes')
    spec=tmp_path/'format.pdf';spec.write_bytes(b'original-specification')
    review=dict(schema_version=1,ohlc_basis='RAW_TRADED',
        dataset_sha256={f:digest(dataset/f) for f in ['manifest.json','datastore_daily_prices.csv']},
        evidence=[dict(source_path='format.pdf',source_sha256=digest(spec),
            source_url='https://www.borsaistanbul.com/files/spec.pdf')],daily_source_sha256=[source_id])
    path=tmp_path/'review.json';path.write_text(json.dumps(review))
    return dataset,path,review,source_id


def test_review_is_an_overlay_on_exact_dataset_and_keeps_source_bytes(tmp_path):
    dataset,path,_,source_id=basis_fixture(tmp_path)
    assert load_reviewed_price_bases(dataset,reviews_path=path,archive_root=tmp_path)=={source_id:'RAW_TRADED'}
    assert (dataset/'datastore_daily_prices.csv').read_bytes()==b'exact-export-bytes'
    assert load_reviewed_price_bases(dataset,reviews_path=tmp_path/'absent.json',archive_root=tmp_path)=={}


@pytest.mark.parametrize('change',['csv','manifest','source','spec','unreviewed_source','duplicate_source',
                                  'evidence_path','nonofficial_url','incomplete_identity','missing_evidence'])
def test_changed_or_unreviewed_evidence_cannot_approve_raw_prices(tmp_path,change):
    dataset,path,review,source_id=basis_fixture(tmp_path)
    file_changes={'csv':dataset/'datastore_daily_prices.csv','manifest':dataset/'manifest.json',
                  'source':dataset/'daily.csv','spec':tmp_path/'format.pdf'}
    if change in file_changes:file_changes[change].write_bytes(b'changed')
    if change=='unreviewed_source':review['daily_source_sha256']=['unknown']
    if change=='duplicate_source':review['daily_source_sha256']=[source_id,source_id]
    if change=='evidence_path':review['evidence'][0]['source_path']='../outside.pdf'
    if change=='nonofficial_url':review['evidence'][0]['source_url']='https://example.com/spec.pdf'
    if change=='incomplete_identity':review['dataset_sha256'].pop('manifest.json')
    if change=='missing_evidence':review['evidence']=[]
    path.write_text(json.dumps(review))
    with pytest.raises(DataStoreValidationError):
        load_reviewed_price_bases(dataset,reviews_path=path,archive_root=tmp_path)

from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from src.providers.balance_measurement import guard_average_balances
from src.providers.measurement_basis import MeasurementBasis
from src.ratios.metrics import MetricValue, _item_value, _POINT_IN_TIME_ITEMS
from src.ratios.results import RatioStatus
from tests.test_ratio_metric_snapshots import make_report


def report(year, values, **kwargs):
    return make_report(period='H1', period_end=date(year, 6, 30),
        available_at=datetime(year, 8, 1, tzinfo=timezone.utc), values=values, **kwargs)


def test_consolidated_equity_subtracts_explicit_minority_and_never_fills_blank():
    current = report(2026, {'TOTAL_EQUITY': 540585, 'NONCONTROLLING_INTERESTS': 86540}, unit_multiplier=1000000)
    assert _item_value(current, _POINT_IN_TIME_ITEMS['OWNER_EQUITY']) == Decimal(454045000000)
    blank = replace(current, items=current.items[:1])
    assert _item_value(blank, _POINT_IN_TIME_ITEMS['OWNER_EQUITY']) is None
    solo = replace(blank, is_consolidated=False)
    assert _item_value(solo, _POINT_IN_TIME_ITEMS['OWNER_EQUITY']) == Decimal(540585000000)
    zero = report(2026, {'TOTAL_EQUITY': 100, 'NONCONTROLLING_INTERESTS': 0})
    assert _item_value(zero, _POINT_IN_TIME_ITEMS['OWNER_EQUITY']) == Decimal(100)


def inputs():
    current = report(2026, {'TOTAL_ASSETS': 1200})
    lag = report(2025, {'TOTAL_ASSETS': 800})
    base = dict(currency='TRY', period_end=current.period_end,
                available_at=current.available_at)
    metrics = {
        'TOTAL_ASSETS': MetricValue('TOTAL_ASSETS', Decimal(1200), source_ids=(current.source_report_id,), basis='point_in_time', **base),
        'AVERAGE_TOTAL_ASSETS': MetricValue('AVERAGE_TOTAL_ASSETS', Decimal(1000),
            source_ids=(current.source_report_id, lag.source_report_id), basis='average_current_and_lag_1y', **base)}
    return current, lag, metrics


def test_restated_average_scales_only_lag_and_keeps_evidence():
    current, lag, metrics = inputs()
    issues = {}
    with patch('src.providers.balance_measurement.resolve_measurement_basis',
               side_effect=lambda r: MeasurementBasis('restated', r.period_end, ('basis-proof',))), \
         patch('src.providers.balance_measurement.resolve_price_index_ratio',
               return_value=(Decimal('1.4'), ('index-proof',), ())):
        guard_average_balances(metrics, issues, [current, lag], current=current, as_of=current.available_at)
    assert metrics['AVERAGE_TOTAL_ASSETS'].value == Decimal(1160)
    assert 'index-proof' in metrics['AVERAGE_TOTAL_ASSETS'].source_ids
    assert metrics['TOTAL_ASSETS'].value == Decimal(1200)


def test_average_unknown_translation_or_missing_index_is_blocked():
    for regime in ('unknown', 'translated_historical', 'restated'):
        current, lag, metrics = inputs()
        issues = {}
        with patch('src.providers.balance_measurement.resolve_measurement_basis',
                   side_effect=lambda r: MeasurementBasis(regime, r.period_end)), \
             patch('src.providers.balance_measurement.resolve_price_index_ratio', return_value=None):
            guard_average_balances(metrics, issues, [current, lag], current=current, as_of=current.available_at)
        assert 'AVERAGE_TOTAL_ASSETS' not in metrics
        assert issues['AVERAGE_TOTAL_ASSETS'].status == RatioStatus.UNVERIFIED_INPUT


def test_nominal_average_requires_two_verified_nominal_sources():
    current, lag, metrics = inputs()
    issues = {}
    guard_average_balances(metrics, issues, [current, lag], current=current, as_of=current.available_at)
    assert metrics['AVERAGE_TOTAL_ASSETS'].value == Decimal(1000)
    assert 'AVERAGE_BALANCE_BASIS_VERIFIED' in metrics['AVERAGE_TOTAL_ASSETS'].flags
    current, lag, metrics = inputs()
    lag = replace(lag, measurement_regime='restated', measurement_date=lag.period_end)
    guard_average_balances(metrics, issues, [current, lag], current=current, as_of=current.available_at)
    assert 'AVERAGE_TOTAL_ASSETS' not in metrics


def test_same_filing_balance_does_not_require_external_index():
    current, lag, metrics = inputs()
    metrics['AVERAGE_TOTAL_ASSETS'] = replace(metrics['AVERAGE_TOTAL_ASSETS'],
        source_ids=(current.source_report_id,), basis='average_current_and_same_filing_lag_1y')
    issues = {}
    with patch('src.providers.balance_measurement.resolve_measurement_basis',
               return_value=MeasurementBasis('restated', current.period_end, ('dated-header',))), \
         patch('src.providers.balance_measurement.resolve_price_index_ratio') as index:
        guard_average_balances(metrics, issues, [current], current=current, as_of=current.available_at)
    assert metrics['AVERAGE_TOTAL_ASSETS'].value == Decimal(1000)
    index.assert_not_called()

"""Keep average balance denominators in the current report's measurement basis."""
from dataclasses import replace
from decimal import Decimal

from src.providers.measurement_basis import (resolve_measurement_basis, MeasurementBasis,
    DEFAULT_REVIEWS, parsed_measurement_reviews)
from src.providers.price_index import resolve_price_index_ratio

POLICY_VERSION = '1.1.0'


def balance_basis(report):
    # FX evidence currently approves flows by metric, never balance denominators.
    # Do not load/validate that unrelated evidence as a balance authorization.
    if report.source_name == 'KAP':
        rows = parsed_measurement_reviews(DEFAULT_REVIEWS.read_bytes()).get('reviews', [])
        if not any(r['company_code'] == report.company_ticker
                   and r['report_id'] == report.source_report_id
                   and r['scope'] == ('consolidated' if report.is_consolidated else 'solo') for r in rows):
            return MeasurementBasis(error='No balance measurement review')
    return resolve_measurement_basis(report)


def guard_average_balances(metrics, issues, reports, *, current, as_of):
    from src.ratios.metrics import MetricIssue
    from src.ratios.results import RatioStatus

    by_id = {r.source_report_id: r for r in reports
             if r.is_consolidated == current.is_consolidated}
    for code, point in (('AVERAGE_TOTAL_ASSETS', 'TOTAL_ASSETS'),
                        ('AVERAGE_OWNER_EQUITY', 'OWNER_EQUITY')):
        metric = metrics.get(code)
        if metric is None:
            continue
        basis = balance_basis(current)
        reason = ''
        evidence = basis.source_ids
        flags = ('AVERAGE_BALANCE_POLICY_V1',)
        checks = ()
        value = metric.value
        if basis.regime not in {'nominal', 'restated'}:
            reason = 'Ortalama bilanço için ölçüm/çevrim kanıtı doğrulanmadı'
        elif metric.basis == 'average_current_and_same_filing_lag_1y':
            # Both columns belong to the dated, source-locked current presentation.
            flags += ('SAME_FILING_BALANCE_BASIS',)
        else:
            lag = next((by_id[s] for s in metric.source_ids if s in by_id
                        and by_id[s].period_end.year == current.period_end.year - 1
                        and (by_id[s].period_end.month, by_id[s].period_end.day)
                        == (current.period_end.month, current.period_end.day)), None)
            prior = balance_basis(lag) if lag else None
            if prior is None or prior.regime != basis.regime:
                reason = 'Ortalama bakiyelerin ölçüm rejimleri doğrulanmadı veya farklı'
            else:
                evidence += prior.source_ids
                flags += ('AVERAGE_BALANCE_BASIS_VERIFIED',)
                if basis.regime == 'restated':
                    conversion = resolve_price_index_ratio(prior.measurement_date,
                        basis.measurement_date, as_of=as_of, preferred_company=current.company_ticker)
                    if conversion is None:
                        reason = 'Önceki bakiye için tarihsel kullanılabilir ortak endeks kaynağı yok'
                    else:
                        factor, sources, checks = conversion
                        lag_value = metric.value * Decimal(2) - metrics[point].value
                        value = (metrics[point].value + lag_value * factor) / Decimal(2)
                        evidence += sources
                        flags += ('AVERAGE_BALANCE_RESTATED_WITH_CPI',)
        if reason:
            del metrics[code]
            issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT, reason,
                flags=('UNVERIFIED_AVERAGE_BALANCE_BASIS',), source_ids=metric.source_ids + evidence)
        else:
            metrics[code] = replace(metric, value=value,
                source_ids=tuple(dict.fromkeys(metric.source_ids + evidence)),
                flags=tuple(dict.fromkeys(metric.flags + flags)), measurement_checks=checks)

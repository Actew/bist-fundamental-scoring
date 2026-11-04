"""Reconstruct TTM in the current filing's measurement unit from proved inputs."""
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import json

from src.providers.price_index import resolve_price_index_ratio

ITEM_CODES = {
    'REVENUE_TTM': ('REVENUE',),
    'NET_INCOME_TTM': ('NET_INCOME_ATTRIBUTABLE_TO_OWNERS', 'NET_INCOME'),
    'OPERATING_PROFIT_TTM': ('OPERATING_PROFIT',),
    'CFO_TTM': ('CASH_FLOW_FROM_OPERATING_ACTIVITIES',),
    'D_AND_A_TTM': ('DEPRECIATION_AND_AMORTIZATION',),
}


def item(report, code):
    rows = [i for i in report.items if i.item_code == code or i.item_code.startswith(code+'__')]
    if len(rows) != 1 or rows[0].value is None:
        return None
    return rows[0]


def reconstruct_ttm(metric, reports, *, as_of, resolver, index_resolver=resolve_price_index_ratio):
    current = max((r for r in reports if r.period_end == metric.period_end and r.period != 'FY'
                   and r.published_at <= as_of and r.available_at <= as_of),
                  key=lambda r: (r.available_at, r.version), default=None)
    if current is None:
        return None
    fy = max((r for r in reports if r.period_end == date(current.year-1, 12, 31)
              and r.is_consolidated == current.is_consolidated and r.currency == current.currency
              and r.published_at <= as_of and r.available_at <= as_of),
             key=lambda r: (r.available_at, r.version), default=None)
    if fy is None:
        return None
    current_basis, fy_basis = resolver(current), resolver(fy)
    if (current_basis.regime not in {'nominal','restated','translated_historical'} or fy_basis.regime != current_basis.regime
            or current_basis.error or fy_basis.error):
        return None
    translated=current_basis.regime=='translated_historical'
    if translated and any(metric.code not in b.allowed_metrics for b in (current_basis,fy_basis)):
        return None
    if translated and (current_basis.functional_currency not in {'USD','EUR'}
                       or fy_basis.functional_currency!=current_basis.functional_currency):
        return None
    chosen = next((code for code in ITEM_CODES[metric.code] if item(current, code) is not None), None)
    if chosen is None:
        return None
    current_item, fy_item = item(current, chosen), item(fy, chosen)
    if fy_item is None or fy_item.statement_type != current_item.statement_type:
        return None
    if (current_item.period_start != date(current.year,1,1)
            or current_item.period_end != current.period_end
            or fy_item.period_start not in {None,date(fy.year,1,1)}
            or fy_item.period_end not in {None,fy.period_end}):
        return None
    same_filing_prior = not (current_item.comparative_value is None
            or current_item.comparative_basis != 'same_filing_reported_comparative'
            or current_item.period_start != date(current.year, 1, 1)
            or current_item.period_end != current.period_end
            or current_item.comparative_period_start != date(current.year-1, 1, 1)
            or current_item.comparative_period_end != current.period_end.replace(year=current.year-1)
            or current_item.statement_type not in {'income_statement', 'cash_flow'})
    if current_item.statement_type not in {'income_statement','cash_flow'}:
        return None
    prior = None
    if not same_filing_prior:
        prior = max((r for r in reports if r.period_end == current.period_end.replace(year=current.year-1)
                     and r.is_consolidated == current.is_consolidated and r.currency == current.currency
                     and r.available_at <= as_of and r.published_at <= as_of),
                    key=lambda r:(r.available_at,r.version), default=None)
        if prior is None or item(prior,chosen) is None:
            return None
        prior_basis = resolver(prior)
        if (prior_basis.regime != current_basis.regime or prior_basis.error
                or translated and metric.code not in prior_basis.allowed_metrics
                or translated and prior_basis.functional_currency!=current_basis.functional_currency
                or item(prior,chosen).statement_type != current_item.statement_type
                or item(prior,chosen).period_start != date(prior.year,1,1)
                or item(prior,chosen).period_end != prior.period_end):
            return None
    factor, index_sources, index_checks = Decimal(1), (), ()
    available = max(current.available_at, fy.available_at)
    flags = ['CROSS_RELEASE_TTM', 'SAME_FILING_PRIOR_YTD' if same_filing_prior else 'REBASED_HISTORICAL_PRIOR_YTD', 'MEASUREMENT_BASIS_VERIFIED',
             'TTM_MEASUREMENT_POLICY_V2']
    if current_basis.regime == 'restated':
        if current_basis.measurement_date != current.period_end or fy_basis.measurement_date != fy.period_end:
            return None
        index = index_resolver(fy_basis.measurement_date, current_basis.measurement_date,
                               as_of=as_of, preferred_company=current.company_ticker)
        if index is None:
            return None
        factor, index_sources, index_checks = index
        for check in index_checks:
            observed = datetime.fromisoformat(json.loads(check[3])['published_at'])
            available = max(available, observed)
        flags.extend(('TTM_BASIS_REBASED', 'REPORTED_INDEX_ROUNDING'))
        basis = ('ttm_common_purchasing_power_same_filing_comparative' if same_filing_prior
                 else 'ttm_common_purchasing_power_three_filings')
    else:
        prefix='ttm_verified_translated_historical' if translated else 'ttm_verified_nominal'
        basis=prefix+('_same_filing_comparative' if same_filing_prior else '_three_filings')
        if translated:
            flags.extend(('FX_TRANSLATED_HISTORICAL_TRY','FX_TRANSLATION_EFFECTS_RETAINED','STATEMENT_SPECIFIC_FX_REVIEW'))
            if metric.code=='D_AND_A_TTM':
                for b in (current_basis,fy_basis):
                    if b.depreciation_method=='same_filing_expense_reconciliation':flags.append('DA_EXPENSE_RECONCILED')
                    elif b.depreciation_method=='whole_cash_statement_translation':flags.append('DA_CASH_STATEMENT_TRANSLATION_VERIFIED')
            if metric.code=='CFO_TTM':flags.append('CASH_FLOW_BRIDGE_RECONCILED')
    current_amount = current_item.value * current.unit_multiplier
    fy_amount = fy_item.value * fy.unit_multiplier
    prior_factor, prior_checks, prior_sources = Decimal(1), (), ()
    if same_filing_prior:
        prior_amount = current_item.comparative_value * current.unit_multiplier
    else:
        prior_amount = item(prior,chosen).value * prior.unit_multiplier
        if current_basis.regime == 'restated':
            if prior_basis.measurement_date != prior.period_end:
                return None
            prior_index = index_resolver(prior_basis.measurement_date,current_basis.measurement_date,
                                          as_of=as_of,preferred_company=current.company_ticker)
            if prior_index is None:
                return None
            prior_factor, prior_sources, prior_checks = prior_index
            for check in prior_checks:
                available=max(available,datetime.fromisoformat(json.loads(check[3])['published_at']))
        prior_sources += (prior.source_report_id,)+prior_basis.source_ids
    if available > as_of:
        return None
    if translated and metric.code=='D_AND_A_TTM':
        for b in (current_basis,fy_basis)+((prior_basis,) if prior is not None else ()):
            flags.extend(b.depreciation_warning_flags)
    sources = tuple(dict.fromkeys((current.source_report_id, fy.source_report_id)
                    +current_basis.source_ids+fy_basis.source_ids+index_sources+prior_sources))
    checks = ((current.source_report_id, current_basis.regime,
               current.period_end.isoformat() if current_basis.regime=='restated' else '',
               'same_filing_current_and_comparative' if same_filing_prior else 'current_filing_ytd'),
              (fy.source_report_id, fy_basis.regime,
               current.period_end.isoformat() if current_basis.regime=='restated' else '',
               json.dumps(dict(original_date=fy.period_end.isoformat(), factor=str(factor),
                   metric_code=metric.code, input_definition=chosen,
                   original_fy=str(fy_amount), adjusted_fy=str(fy_amount*factor),
                   current_ytd=str(current_amount), prior_ytd=str(prior_amount),
                   prior_factor=str(prior_factor), adjusted_prior_ytd=str(prior_amount*prior_factor)), sort_keys=True)))+index_checks+prior_checks
    return replace(metric, value=current_amount+fy_amount*factor-prior_amount*prior_factor,
                   available_at=available, source_ids=sources, basis=basis,
                   flags=tuple(dict.fromkeys(flags)), measurement_checks=checks)

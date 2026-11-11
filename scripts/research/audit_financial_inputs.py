"""Audit every required ratio input across the thirteen backtest snapshots."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from src.providers.kap_capital import ISTANBUL
from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices
from src.providers.share_counts import load_share_counts
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.issuer_market import build_issuer_market_data_point, load_issuer_class_inputs
from src.ratios.metrics import build_metric_snapshot
from src.sectors import load_sector_catalog
from src.services.market_data_pipeline import build_market_data_point

DATASET = Path('outputs/BIST30_KAP_2025-10-23_asof_2026-10-23')
DEPENDENCIES = {
    'ENTERPRISE_VALUE': ('MARKET_CAP', 'NET_DEBT'),
    'NET_DEBT': ('GROSS_FINANCIAL_DEBT', 'CASH_AND_EQUIVALENTS'),
    'EBITDA_TTM': ('OPERATING_PROFIT_TTM', 'D_AND_A_TTM'),
    'AVERAGE_OWNER_EQUITY': ('OWNER_EQUITY',),
    'AVERAGE_TOTAL_ASSETS': ('TOTAL_ASSETS',),
}


def expanded_inputs(direct):
    ordered = list(direct)
    for code in ordered:
        for dependency in DEPENDENCIES.get(code, ()):
            if dependency not in ordered:
                ordered.append(dependency)
    return ordered


def financial_gap_details(code, snapshot, reports):
    current = next((r for r in reports if r.period_end == snapshot.report_period_end
                    and r.available_at == snapshot.report_available_at and r.is_consolidated == snapshot.is_consolidated), None)
    if current is None:
        return {'current_report_id': '', 'current_source_url': '', 'scope': '',
                'missing_item_codes': '', 'missing_period_ends': '', 'other_scope_periods': ''}
    required_items = (('SHORT_TERM_BORROWINGS', 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'LONG_TERM_BORROWINGS')
                      if code in {'GROSS_FINANCIAL_DEBT', 'NET_DEBT'} else ())
    present = {i.item_code for i in current.items if i.value is not None}
    missing_items = [item for item in required_items if item not in present]
    lag = current.period_end.replace(year=current.year - 1)
    periods = []
    if code.startswith('AVERAGE_'):
        periods = [lag]
    elif code.endswith('_TTM') and current.period != 'FY':
        periods = [date(current.year - 1, 12, 31), lag]
    missing_periods, other_scope = [], []
    for period in periods:
        eligible = [r for r in reports if r.period_end == period and r.available_at <= snapshot.as_of]
        if not any(r.is_consolidated == current.is_consolidated for r in eligible):
            missing_periods.append(period.isoformat())
            if eligible:
                other_scope.append(period.isoformat())
    return {'current_report_id': current.source_report_id, 'current_source_url': current.source_url,
            'scope': 'consolidated' if current.is_consolidated else 'solo',
            'missing_item_codes': '|'.join(missing_items), 'missing_period_ends': '|'.join(missing_periods),
            'other_scope_periods': '|'.join(other_scope)}


def write_csv(path, records):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('outputs/financial_input_audit'))
    parser.add_argument('--with-market-data', action='store_true',
                        help='Also attach existing local price/share candidates; no downloads')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    reports = load_financial_reports(DATASET)
    sectors = load_sector_catalog()
    engine = RawRatioEngine(sectors)
    by_company = defaultdict(list)
    for report in reports:
        by_company[report.company_ticker].append(report)
    prices, shares, class_sets, class_capital = (), (), (), ()
    if args.with_market_data:
        prices = load_daily_prices('outputs/market_data/daily_prices.csv')
        prices += load_daily_prices('outputs/isbank_class_prices/daily_prices.csv')
        shares = load_share_counts('outputs/kap_capital_evidence/share_count_history_reviewed_candidates.csv')
        class_sets, class_capital = load_issuer_class_inputs('outputs/kap_capital_evidence/isbank_class_inputs.json')
    ratio_rows, input_rows, gaps = [], [], []
    for offset in range(13):
        year, month = divmod(2025 * 12 + 9 + offset, 12)
        cutoff = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        for ticker in sectors.company_codes:
            point = None
            if args.with_market_data:
                point = (build_issuer_market_data_point(prices, class_capital, class_sets[0], as_of=cutoff)
                         if ticker == 'ISCTR' else build_market_data_point(prices, shares, company_code=ticker, as_of=cutoff))
            snapshot = build_metric_snapshot(by_company[ticker], company_code=ticker, as_of=cutoff, market_data=point)
            for result in engine.calculate_all(snapshot):
                definition = sectors.ratio_catalog.ratios[result.ratio_code]
                ratio_rows.append({'company_code': ticker, 'as_of': cutoff.isoformat(), 'ratio_code': result.ratio_code,
                                   'status': result.status.value, 'value': result.value,
                                   'report_period_end': result.report_period_end,
                                   'report_available_at': result.report_available_at, 'reason': result.reason,
                                   'flags': '|'.join(result.flags)})
                if result.status.value == 'NOT_APPLICABLE':
                    continue
                for code in expanded_inputs(definition.inputs):
                    metric, issue = snapshot.metric(code), snapshot.issue(code)
                    input_rows.append({'company_code': ticker, 'as_of': cutoff.isoformat(), 'ratio_code': result.ratio_code,
                        'metric_code': code, 'input_role': 'DIRECT' if code in definition.inputs else 'DEPENDENCY',
                        'status': 'PRESENT' if metric else issue.status.value if issue else 'MISSING_INPUT',
                        'value': metric.value if metric else '', 'basis': metric.basis if metric else '',
                        'report_period_end': snapshot.report_period_end, 'report_available_at': snapshot.report_available_at,
                        'reason': issue.reason if issue else '',
                        'source_ids': '|'.join(metric.source_ids) if metric else ''})
                    if not metric and issue and issue.status.value == 'MISSING_INPUT' and code not in {'MARKET_CAP', 'ENTERPRISE_VALUE'}:
                        gaps.append(dict(input_rows[-1], **financial_gap_details(code, snapshot, by_company[ticker])))
        print(cutoff.date(), flush=True)
    inventory = [{'company_code': r.company_ticker, 'year': r.year, 'period': r.period,
                  'period_end': r.period_end, 'published_at': r.published_at.isoformat(),
                  'scope': 'consolidated' if r.is_consolidated else 'solo', 'version': r.version,
                  'source_id': r.source_report_id, 'source_url': r.source_url,
                  'statement_types': '|'.join(sorted({i.statement_type for i in r.items})),
                  'item_count': len(r.items), 'unmapped_count': sum(i.item_code.startswith('RAW_') for i in r.items)}
                 for r in reports]
    write_csv(args.output / 'report_inventory.csv', inventory)
    write_csv(args.output / 'monthly_ratios.csv', ratio_rows)
    write_csv(args.output / 'ratio_inputs.csv', input_rows)
    write_csv(args.output / 'missing_financial_input_details.csv', gaps)
    checks = []
    for report in reports:
        values = {i.item_code: i.value for i in report.items if i.value is not None and '__' not in i.item_code}
        for label, left, right, total in (
            ('ASSET_TOTAL', 'TOTAL_CURRENT_ASSETS', 'TOTAL_NON_CURRENT_ASSETS', 'TOTAL_ASSETS'),
            ('LIABILITY_TOTAL', 'TOTAL_CURRENT_LIABILITIES', 'TOTAL_NON_CURRENT_LIABILITIES', 'TOTAL_LIABILITIES'),
            ('BALANCE_EQUATION', 'TOTAL_LIABILITIES', 'TOTAL_EQUITY', 'TOTAL_ASSETS'),
        ):
            available = all(code in values for code in (left, right, total))
            residual = values[left] + values[right] - values[total] if available else None
            checks.append({'company_code': report.company_ticker, 'period_end': report.period_end,
                           'source_id': report.source_report_id, 'source_url': report.source_url,
                           'check': label, 'residual_in_reported_units': residual,
                           'status': 'EXACT_MATCH' if residual == 0 else 'SOURCE_REVIEW_REQUIRED' if available else 'NOT_AVAILABLE'})
    write_csv(args.output / 'balance_checks.csv', checks)
    latest = [r for r in ratio_rows if r['as_of'].startswith('2026-10-23')]
    summary = {'companies': len(by_company), 'reports': len(reports), 'items': sum(len(r.items) for r in reports),
               'monthly_status_counts': dict(Counter(r['status'] for r in ratio_rows)),
               'latest_status_counts': dict(Counter(r['status'] for r in latest)),
               'latest_missing_by_ratio': dict(Counter(r['ratio_code'] for r in latest if r['status'] == 'MISSING_INPUT')),
               'missing_financial_inputs': dict(Counter(r['metric_code'] for r in input_rows if r['status'] == 'MISSING_INPUT'
                                                       and r['metric_code'] not in {'MARKET_CAP', 'ENTERPRISE_VALUE'})),
               'mapping_sha256': hashlib.sha256(Path('config/financial_item_mappings.csv').read_bytes()).hexdigest()}
    reviews_path = Path('config/borrowing_note_reviews.toml')
    summary['borrowing_reviews_sha256'] = (hashlib.sha256(reviews_path.read_bytes()).hexdigest()
                                          if reviews_path.exists() else None)
    for label, name in [('equity_reviews_sha256', 'equity_comparative_reviews.toml'),
                        ('supplemental_reviews_sha256', 'supplemental_financial_reports.toml')]:
        path = Path('config') / name
        summary[label] = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    summary['balance_checks'] = dict(Counter(r['status'] for r in checks))
    summary['market_data_attached'] = args.with_market_data
    affected = {(r['company_code'], r['ratio_code']) for r in gaps if r['as_of'].startswith('2026-10-23')}
    summary['latest_ratios_with_missing_financial_dependencies'] = dict(Counter(code for _, code in affected))
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()

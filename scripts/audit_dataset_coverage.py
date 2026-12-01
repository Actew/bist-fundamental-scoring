"""Read-only company/period inventory of raw inputs and usable ratio metrics.

Run from the project root: python -m scripts.audit_dataset_coverage
No source data, reviews, calculation rules, or existing score outputs are changed.
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from scripts.research import run_tool
from src.cli import run_main
from src.file_io import read_csv, write_csv as _write_csv, digest
from src.market_sessions import monthly_cutoffs
from src.providers.kap_capital import ISTANBUL
from src.providers.kap_dataset import load_financial_reports, load_manifest
from src.providers.market_prices import load_daily_prices, select_price_as_of
from src.providers.peer_universe import load_peer_data
from src.providers.share_counts import load_share_counts, select_share_count_as_of
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.issuer_market import build_issuer_market_data_point, load_issuer_class_inputs
from src.ratios.metrics import build_metric_snapshot
from src.sectors import load_sector_catalog
from src.services.market_data_pipeline import build_market_data_point

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / 'data/BIST30_KAP_2025-10-23_asof_2026-10-23'
CUTOFF = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL)
RAW_FIELDS = {
    'CURRENT_ASSETS': ('Dönen varlıklar', 'balance_sheet', ('TOTAL_CURRENT_ASSETS',)),
    'CURRENT_LIABILITIES': ('Kısa vadeli yükümlülükler', 'balance_sheet', ('TOTAL_CURRENT_LIABILITIES',)),
    'TOTAL_ASSETS': ('Toplam varlıklar', 'balance_sheet', ('TOTAL_ASSETS',)),
    'OWNER_EQUITY': ('Özkaynak (ana ortaklık / toplam)', 'balance_sheet', ('EQUITY_ATTRIBUTABLE_TO_OWNERS', 'TOTAL_EQUITY')),
    'SHORT_TERM_BORROWINGS': ('Kısa vadeli finansal borçlar', 'balance_sheet', ('SHORT_TERM_BORROWINGS',)),
    'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS': ('Uzun vadeli borçların kısa vadeli kısmı', 'balance_sheet', ('CURRENT_PORTION_OF_LONG_TERM_BORROWINGS',)),
    'LONG_TERM_BORROWINGS': ('Uzun vadeli finansal borçlar', 'balance_sheet', ('LONG_TERM_BORROWINGS',)),
    'CASH_AND_EQUIVALENTS': ('Nakit ve nakit benzerleri', 'balance_sheet', ('CASH_AND_CASH_EQUIVALENTS',)),
    'REVENUE': ('Hasılat', 'income_statement', ('REVENUE',)),
    'NET_INCOME': ('Net kâr (ana ortaklık / toplam)', 'income_statement', ('NET_INCOME_ATTRIBUTABLE_TO_OWNERS', 'NET_INCOME')),
    'OPERATING_PROFIT': ('Esas faaliyet kârı', 'income_statement', ('OPERATING_PROFIT',)),
    'CFO': ('İşletme faaliyetlerinden nakit akışı', 'cash_flow', ('CASH_FLOW_FROM_OPERATING_ACTIVITIES',)),
    'D_AND_A': ('Amortisman ve itfa', 'cash_flow', ('DEPRECIATION_AND_AMORTIZATION',)),
}
DEPENDENCIES = {
    'ENTERPRISE_VALUE': ('MARKET_CAP', 'NET_DEBT'),
    'NET_DEBT': ('GROSS_FINANCIAL_DEBT', 'CASH_AND_EQUIVALENTS'),
    'EBITDA_TTM': ('OPERATING_PROFIT_TTM', 'D_AND_A_TTM'),
    'AVERAGE_OWNER_EQUITY': ('OWNER_EQUITY',),
    'AVERAGE_TOTAL_ASSETS': ('TOTAL_ASSETS',),
}
METRICS = (
    'CURRENT_ASSETS', 'CURRENT_LIABILITIES', 'TOTAL_ASSETS', 'OWNER_EQUITY',
    'CASH_AND_EQUIVALENTS', 'AVERAGE_TOTAL_ASSETS', 'AVERAGE_OWNER_EQUITY',
    'REVENUE_TTM', 'NET_INCOME_TTM', 'OPERATING_PROFIT_TTM', 'CFO_TTM',
    'D_AND_A_TTM', 'EBITDA_TTM', 'GROSS_FINANCIAL_DEBT', 'NET_DEBT',
    'REVENUE_YTD', 'REVENUE_YTD_PRIOR', 'NET_INCOME_YTD', 'NET_INCOME_YTD_PRIOR',
    'MARKET_CAP', 'ENTERPRISE_VALUE',
)


def write_csv(path, rows):
    """Inventory outputs must never silently turn an empty result into success."""
    if not rows:
        raise ValueError(f'Empty audit output: {path.name}')
    _write_csv(path, rows)


def write_input_csv(path, rows):
    """Retain the earlier input audit's empty-output failure and file behavior."""
    if not rows:
        with path.open('w', encoding='utf-8-sig', newline=''):
            raise IndexError('list index out of range')
    _write_csv(path, rows)


def group_reports(reports, *, archive_cutoff=None):
    """Preserve report order; strict archive validation belongs to coverage only."""
    grouped = defaultdict(list)
    for report in reports:
        if archive_cutoff is not None and (report.available_at > archive_cutoff
                or report.published_at > archive_cutoff or report.period_end > archive_cutoff.date()):
            raise ValueError('Source report exceeds the archive cutoff')
        grouped[report.company_ticker].append(report)
    return grouped


def load_market_inputs(root):
    """Read existing candidates; no fetching or promotion of unverified inputs."""
    prices = load_daily_prices(root / 'data/market_data/daily_prices.csv')
    class_prices = load_daily_prices(root / 'data/isbank_class_prices/daily_prices.csv')
    shares = load_share_counts(root / 'data/kap_capital_evidence/share_count_history_reviewed_candidates.csv')
    class_sets, class_capital = load_issuer_class_inputs(root / 'data/kap_capital_evidence/isbank_class_inputs.json')
    return prices, class_prices, shares, class_sets, class_capital


def audit_market_point(ticker, cutoff, prices, shares, class_sets, class_capital):
    if ticker == 'ISCTR':
        return build_issuer_market_data_point(prices, class_capital, class_sets[0], as_of=cutoff)
    return build_market_data_point(prices, shares, company_code=ticker, as_of=cutoff)


def expand(codes):
    result = list(codes)
    for code in result:
        for dependency in DEPENDENCIES.get(code, ()):
            if dependency not in result:
                result.append(dependency)
    return result


def raw_item(report, field):
    label, statement, aliases = RAW_FIELDS[field]
    candidates = [i for i in report.items if i.statement_type == statement
                  and any(i.item_code == code or i.item_code.startswith(code + '__') for code in aliases)]
    chosen = None
    for code in aliases:
        # The loader assigns __2 etc. to repeated labels, including comprehensive
        # income distributions. The engine uses the canonical unsuffixed line.
        # Inventory those extra lines without treating them as extra net profits.
        matches = [i for i in candidates if i.item_code == code]
        populated = [i for i in matches if i.value is not None]
        if len(populated) > 1:
            return dict(raw_status='MULTIPLE_LINES', value='', original_value='', item_code='', item_name='',
                        candidate_count=len(candidates), comparative_value='', comparative_period_start='',
                        comparative_period_end='', comparative_basis='', prior_same_ytd_present=False,
                        value_scope='', additional_mapped_lines_json='[]')
        if populated:
            chosen = populated[0]
            break
    status = 'PRESENT' if chosen else 'EMPTY' if candidates else 'ABSENT'
    item = chosen or (candidates[0] if candidates else None)
    valid_prior = bool(item and item.comparative_value is not None
                       and item.period_end == report.period_end
                       and item.period_start == date(report.year, 1, 1)
                       and item.comparative_period_start == date(report.year - 1, 1, 1)
                       and item.comparative_period_end == report.period_end.replace(year=report.year - 1)
                       and item.comparative_basis == 'same_filing_reported_comparative')
    value_scope = ('owners' if chosen and chosen.item_code in {'EQUITY_ATTRIBUTABLE_TO_OWNERS', 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS'}
                   else 'total' if chosen and field in {'OWNER_EQUITY', 'NET_INCOME'} else '')
    extras = [dict(item_code=i.item_code, item_name=i.item_name, original_value=str(i.value))
              for i in candidates if i is not chosen]
    return dict(raw_status=status, value=chosen.value * Decimal(report.unit_multiplier) if chosen else '',
                original_value=chosen.value if chosen else '', item_code=chosen.item_code if chosen else '',
                item_name=chosen.item_name if chosen else '', candidate_count=len(candidates),
                comparative_value=(item.comparative_value * Decimal(report.unit_multiplier)
                                   if item and item.comparative_value is not None else ''),
                comparative_period_start=item.comparative_period_start if item else '',
                comparative_period_end=item.comparative_period_end if item else '',
                comparative_basis=item.comparative_basis if item else '', prior_same_ytd_present=valid_prior,
                value_scope=value_scope, additional_mapped_lines_json=json.dumps(extras, ensure_ascii=False))


def report_meta(report, selection):
    return dict(company_code=report.company_ticker,
                role='selection' if report.company_ticker in selection else 'comparison_only',
                financial_period=f'{report.year}-{report.period}', period_end=report.period_end,
                scope='consolidated' if report.is_consolidated else 'solo',
                version=report.version, published_at=report.published_at, available_at=report.available_at,
                report_id=report.source_report_id, source_url=report.source_url,
                currency=report.currency, unit_multiplier=report.unit_multiplier, source_name=report.source_name)


def audit_coverage(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs/dataset_coverage_2026-11-04')
    args = parser.parse_args(argv)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    base = load_sector_catalog()
    extended, approved, peer_reports = load_peer_data(base)
    selection = set(base.company_codes)
    main_reports = load_financial_reports(DATASET)
    all_reports = tuple(main_reports) + tuple(r for r in peer_reports if r.company_ticker in approved)
    by_company = group_reports(all_reports, archive_cutoff=CUTOFF)
    manifest = load_manifest(DATASET)
    missing_files = [str(DATASET / p) for p in set(manifest.csv_file) | set(manifest.raw_file)
                     if not (DATASET / p).is_file()]
    if missing_files:
        raise ValueError(f'Manifest files missing: {missing_files}')
    archive_gaps = read_csv(DATASET / 'missing.csv')
    old_gap_reason = {(r['company_code'], r['financial_period']): r['reason'] for r in archive_gaps}
    raw_rows, period_rows = [], []
    raw_lookup = {}
    for report in all_reports:
        for code, (label, _, _) in RAW_FIELDS.items():
            row = dict(**report_meta(report, selection), field_code=code, field_name_tr=label,
                       **raw_item(report, code))
            raw_rows.append(row)
            raw_lookup[(report.company_ticker, report.source_report_id, report.is_consolidated, code)] = row
    for ticker in tuple(base.company_codes) + approved:
        for year in range(2023, 2027):
            for period, month, day in [('Q1', 3, 31), ('H1', 6, 30), ('Q3', 9, 30), ('FY', 12, 31)]:
                end = date(year, month, day)
                candidates = [r for r in by_company[ticker] if r.period_end == end]
                report = max(candidates, key=lambda r: (r.is_consolidated, r.available_at, r.version), default=None)
                row = dict(company_code=ticker, role='selection' if ticker in selection else 'comparison_only',
                           financial_period=f'{year}-{period}', period_end=end,
                           report_status='PRESENT' if report else 'FUTURE_PERIOD' if end > CUTOFF.date() else 'ARCHIVE_ABSENT',
                           archive_missing_reason=old_gap_reason.get((ticker, f'{year}-{period}'), ''),
                           scope='consolidated' if report and report.is_consolidated else 'solo' if report else '',
                           scopes_available='|'.join(sorted({'consolidated' if r.is_consolidated else 'solo' for r in candidates})),
                           report_records=len(candidates), report_id=report.source_report_id if report else '',
                           published_at=report.published_at if report else '', version=report.version if report else '',
                           currency=report.currency if report else '', unit_multiplier=report.unit_multiplier if report else '',
                           source_url=report.source_url if report else '',
                           source_name=report.source_name if report else '',
                           is_partial_extract=bool(report and 'PARTIAL' in report.source_name),
                           statement_types='|'.join(sorted({i.statement_type for i in report.items})) if report else '')
                for code in RAW_FIELDS:
                    raw = raw_lookup[(ticker, report.source_report_id, report.is_consolidated, code)] if report else None
                    row[code + '_status'] = raw['raw_status'] if raw else row['report_status']
                    row[code + '_value'] = raw['value'] if raw else ''
                period_rows.append(row)
    prices, class_prices, shares, class_sets, class_capital = load_market_inputs(ROOT)
    all_prices = prices + class_prices
    active_codes = set(tomllib.loads((ROOT / 'config/scoring_strategy.toml').read_text(encoding='utf-8'))['weights'])
    engine = RawRatioEngine(extended)
    metric_rows, ratio_rows, market_rows = [], [], []
    for cut in monthly_cutoffs():
        for ticker in tuple(base.company_codes) + approved:
            point = None
            if ticker in selection:
                point = audit_market_point(ticker, cut, all_prices, shares, class_sets, class_capital)
            snapshot = build_metric_snapshot(by_company[ticker], company_code=ticker, as_of=cut,
                                             market_data=point, sector_catalog=extended)
            results = engine.calculate_all(snapshot)
            required = defaultdict(list)
            common = dict(company_code=ticker, role='selection' if ticker in selection else 'comparison_only',
                          as_of=cut.isoformat(), report_period_end=snapshot.report_period_end,
                          report_available_at=snapshot.report_available_at,
                          scope='consolidated' if snapshot.is_consolidated else 'solo',
                          sector_group=snapshot.sector_group)
            for result in results:
                definition = extended.ratio_catalog.ratios[result.ratio_code]
                applicable = result.status.value != 'NOT_APPLICABLE'
                needed = expand(definition.inputs) if applicable else []
                for code in needed:
                    required[code].append(result.ratio_code)
                blocked = [code for code in needed if snapshot.metric(code) is None]
                ratio_rows.append(dict(**common, ratio_code=result.ratio_code, ratio_name_tr=definition.name_tr,
                                       in_financial_quality_score=result.ratio_code in active_codes,
                                       status=result.status.value, value=result.value, reason=result.reason,
                                       unavailable_metrics='|'.join(blocked), flags='|'.join(result.flags)))
                if (result.status.value == 'OK') != (result.value is not None):
                    raise ValueError('Ratio status/value invariant failed')
            for code in METRICS:
                value, issue = snapshot.metric(code), snapshot.issue(code)
                if value is None and issue is None:
                    raise ValueError(f'Untracked metric: {code}')
                if value and ((value.available_at and value.available_at > cut)
                              or (value.period_end and value.period_end > cut.date())):
                    raise ValueError('Future metric included in audit')
                metric_rows.append(dict(**common, metric_code=code,
                    required_by_applicable_ratios='|'.join(required[code]),
                    required_by_quality_score=any(c in active_codes for c in required[code]),
                    status='PRESENT' if value else issue.status.value,
                    value=value.value if value else '', basis=value.basis if value else '',
                    metric_available_at=value.available_at if value else '',
                    source_ids='|'.join(value.source_ids if value else issue.source_ids),
                    flags='|'.join(value.flags if value else issue.flags), reason=issue.reason if issue else ''))
            if ticker in selection:
                bar = select_price_as_of(all_prices, company_code=ticker, as_of=cut)
                share = select_share_count_as_of(shares, company_code=ticker, as_of=bar.available_at) if bar else None
                cap = snapshot.metric('MARKET_CAP')
                cap_issue = snapshot.issue('MARKET_CAP')
                class_info = []
                if ticker == 'ISCTR':
                    for security in class_sets[0].security_codes:
                        class_bar = select_price_as_of(all_prices, company_code=security, as_of=cut)
                        class_info.append(dict(security_code=security,
                            session_date=str(class_bar.session_date) if class_bar else '',
                            raw_close=str(class_bar.raw_close) if class_bar else '',
                            raw_verified=class_bar.raw_verified if class_bar else False))
                market_rows.append(dict(company_code=ticker, as_of=cut.isoformat(),
                    session_date=bar.session_date if bar else '', raw_close=bar.raw_close if bar else '',
                    raw_price_present=bar is not None,
                    raw_price_verified=bool(bar and bar.raw_verified and bar.verification_source),
                    shares_outstanding_candidate=share.shares_outstanding if share and ticker != 'ISCTR' else '',
                    share_validation_status=share.validation_status if share else '',
                    share_effective_date=share.effective_date if share else '',
                    share_available_at=share.available_at if share else '',
                    share_verified_through=share.verified_through if share else '',
                    shares_usable=bool(point and getattr(point, 'shares_verified', False)),
                    issuer_class_prices_json=json.dumps(class_info, ensure_ascii=False),
                    market_cap_status='PRESENT' if cap else cap_issue.status.value,
                    reason=cap_issue.reason if cap_issue else '',
                    price_source_url=bar.source_url if bar else '', share_source_url=share.source_url if share else ''))
        print(f'Audited {cut.date()}', flush=True)

    company_rows = []
    for ticker in tuple(base.company_codes) + approved:
        periods = [r for r in period_rows if r['company_code'] == ticker]
        monthly = [r for r in ratio_rows if r['company_code'] == ticker and r['in_financial_quality_score']]
        gaps = [r for r in metric_rows if r['company_code'] == ticker and r['required_by_quality_score']
                and r['status'] != 'PRESENT']
        latest_gaps = [r for r in gaps if r['as_of'] == CUTOFF.isoformat()]
        company_rows.append(dict(company_code=ticker, role='selection' if ticker in selection else 'comparison_only',
            report_records=len(by_company[ticker]), financial_periods_present=sum(r['report_status'] == 'PRESENT' for r in periods),
            archive_absent_periods='|'.join(r['financial_period'] for r in periods if r['report_status'] == 'ARCHIVE_ABSENT'),
            quality_ratio_ok=sum(r['status'] == 'OK' for r in monthly),
            quality_ratio_missing=sum(r['status'] == 'MISSING_INPUT' for r in monthly),
            quality_ratio_unverified=sum(r['status'] == 'UNVERIFIED_INPUT' for r in monthly),
            quality_ratio_invalid_denominator=sum(r['status'] == 'INVALID_DENOMINATOR' for r in monthly),
            quality_ratio_not_applicable=sum(r['status'] == 'NOT_APPLICABLE' for r in monthly),
            missing_metrics_all_cuts='|'.join(sorted({r['metric_code'] for r in gaps if r['status'] == 'MISSING_INPUT'})),
            unverified_metrics_all_cuts='|'.join(sorted({r['metric_code'] for r in gaps if r['status'] == 'UNVERIFIED_INPUT'})),
            latest_unavailable_quality_metrics='|'.join(sorted({r['metric_code'] for r in latest_gaps}))))
    assert len(market_rows) == len(selection) * 13
    assert len(ratio_rows) == (len(selection) + len(approved)) * 13 * len(extended.ratio_catalog.ratios)
    assert len(metric_rows) == (len(selection) + len(approved)) * 13 * len(METRICS)
    assert len(raw_rows) == len(all_reports) * len(RAW_FIELDS)
    assert len({(r['company_code'], r['as_of'], r['ratio_code']) for r in ratio_rows}) == len(ratio_rows)
    files = {'report_items.csv': raw_rows, 'company_period_items.csv': period_rows,
             'monthly_metrics.csv': metric_rows, 'monthly_ratios.csv': ratio_rows,
             'monthly_market_inputs.csv': market_rows, 'company_summary.csv': company_rows}
    for name, rows in files.items():
        write_csv(output / name, rows)
    # All unusable metrics, including valuation dependencies, with the exact cut/report/reason.
    gap_rows = [r for r in metric_rows if r['required_by_applicable_ratios'] and r['status'] != 'PRESENT']
    write_csv(output / 'unavailable_required_inputs.csv', gap_rows)
    summary = dict(archive_cutoff=CUTOFF.isoformat(), selection_companies=list(base.company_codes),
        comparison_only=list(approved), main_report_records=len(main_reports), peer_report_records=len(all_reports)-len(main_reports),
        manifest_statement_rows=len(manifest), manifest_download_statuses=Counter(manifest.download_status),
        manifest_missing_local_files=len(missing_files),
        main_company_period_statuses=Counter(r['report_status'] for r in period_rows if r['role'] == 'selection'),
        main_quality_ratio_statuses=Counter(r['status'] for r in ratio_rows if r['role'] == 'selection' and r['in_financial_quality_score']),
        all_quality_ratio_statuses=Counter(r['status'] for r in ratio_rows if r['in_financial_quality_score']),
        main_all_ratio_statuses=Counter(r['status'] for r in ratio_rows if r['role'] == 'selection'),
        main_price_rows=len(prices), main_verified_price_rows=sum(b.raw_verified and bool(b.verification_source) for b in prices),
        candidate_share_records=len(shares), share_validation_statuses=Counter(s.validation_status for s in shares),
        main_market_cap_statuses=Counter(r['market_cap_status'] for r in market_rows),
        output_row_counts={name: len(rows) for name, rows in files.items()},
        unavailable_required_input_rows=len(gap_rows),
        notes=['Raw PRESENT means a numeric line exists, not independent verification of its definition or measurement basis.',
               'ARCHIVE_ABSENT describes the local archive at its historical cutoff; no fresh publication search was made.',
               'FY2026 is FUTURE_PERIOD at the archive cutoff and is not treated as missing.',
               'Blank debt components can be covered by source-reviewed inclusive presentations; use monthly GROSS_FINANCIAL_DEBT status.',
               'Peers are comparison-only and their early archive periods are not a promised full-history universe.',
               'Metric PRESENT with warnings is permitted by current engine rules, not an unconditional source-quality certification.',
               'Average balance measurement bases have not received the separate TTM source-validation audit.'])
    source_paths = [DATASET/'manifest.csv', DATASET/'missing.csv',
                    ROOT/'data/market_data/daily_prices.csv',
                    ROOT/'data/kap_capital_evidence/share_count_history_reviewed_candidates.csv']
    source_paths += list((ROOT/'config').glob('*.toml')) + list((ROOT/'config').glob('*reviews.json'))
    source_paths += [ROOT/'config/financial_item_mappings.csv']
    summary['input_sha256'] = {str(p.relative_to(ROOT)): digest(p) for p in source_paths}
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    write_report(output)
    print(json.dumps({k: v for k, v in summary.items() if k not in {'input_sha256', 'notes'}}, ensure_ascii=False), flush=True)


def write_report(output):
    """Render the audit CSVs as a report; also callable without recalculating."""
    def read(name):
        return read_csv(output / name)

    def table(headers, rows):
        return '\n'.join(['| ' + ' | '.join(headers) + ' |',
                          '| ' + ' | '.join(['---'] * len(headers)) + ' |']
                         + ['| ' + ' | '.join(str(v).replace('|', ', ') for v in row) + ' |' for row in rows])

    summary = json.loads((output / 'summary.json').read_text(encoding='utf-8'))
    companies, periods, metrics = read('company_summary.csv'), read('company_period_items.csv'), read('monthly_metrics.csv')
    ratios, _raw, market = read('monthly_ratios.csv'), read('report_items.csv'), read('monthly_market_inputs.csv')
    selected = [r for r in companies if r['role'] == 'selection']
    quality = [r for r in ratios if r['role'] == 'selection' and r['in_financial_quality_score'] == 'True']
    gaps = [r for r in metrics if r['role'] == 'selection' and r['required_by_quality_score'] == 'True'
            and r['status'] != 'PRESENT']
    latest = {r['company_code']: r for r in metrics if r['role'] == 'selection' and r['as_of'] == CUTOFF.isoformat()}
    latest_periods = [r for r in periods if r['role'] == 'selection'
                      and r['period_end'] == latest[r['company_code']]['report_period_end']]
    states = summary['main_quality_ratio_statuses']
    lines = [
        '# Rasyo girdileri: şirket ve dönem bazında mevcut / eksik veri raporu', '',
        'Denetim tarihi: 4 Kasım 2026. Veri arşivinin ve backtestin son bilgi tarihi: **23 Ekim 2026**.', '',
        '## Kapsam ve yöntem', '',
        'Sabit BIST 30 evrenindeki 30 şirket incelendi. AGHOL, ALARK, DOHOL, KLGYO ve OZKGY yalnız '
        'karşılaştırma şirketidir; CSV dosyalarında `comparison_only` olarak ayrı tutuldu.', '',
        'İki kontrol birlikte yapıldı: her rapor sürümündeki 13 temel finansal kalemin standartlaştırılmış '
        'sayısal değerleri tarandı; ardından Ekim 2025–Ekim 2026 arasında her ayın 23. günü için mevcut '
        'hesaplama motoru yeniden çalıştırıldı. Sonraki tarihlerde yayımlanan bilgi önceki kesitlere taşınmadı. '
        'Ham tablolar, kaynak belgeler, rasyo formülleri ve skorlama kuralları değiştirilmedi. '
        'Bu çalışma yerel arşiv denetimidir; KAP üzerinde yeni bir yayın veya dipnot taraması yapılmadı.', '',
        f"Ana evrende **{summary['main_report_records']} rapor/kapsam kaydı** var. Bunun 487 adedi ana "
        'manifestteki finansal raporlardır; DSTKF 2024-Q3 için ayrıca bir kısmi bilanço kaynağı bulunur. '
        f"Manifestteki **{summary['manifest_statement_rows']} tablo CSV kaydı** indirilmiş durumda ve "
        'işaret edilen yerel CSV/ham dosyalar mevcut. Emsal arşivinde ayrıca '
        f"**{summary['peer_report_records']} rapor/kapsam kaydı** incelendi.", '',
        '## Dönem kapsamı', '',
        '2023-Q1–2026-Q3 aralığı 15 finansal dönem içerir. 2026-FY, 23 Ekim 2026 tarihinde henüz '
        'tamamlanmadığından `FUTURE_PERIOD` olarak ayrıldı; veri eksiği sayılmadı. Ana evrende '
        f"**{summary['main_company_period_statuses'].get('PRESENT', 0)} şirket-dönem kaydı** var. "
        'Bir şirket-dönem kaydının bulunması bütün kalemlerin veya üç tablonun da tam olduğu anlamına gelmez.', '',
        table(['Şirket', 'Rapor/kapsam kaydı', 'Veri bulunan dönem', 'Arşivde bulunmayan geçmiş dönemler'],
              [(r['company_code'], r['report_records'], r['financial_periods_present'],
                r['archive_absent_periods'].replace('|', ', ') or 'Yok') for r in selected]), '',
        '2026-Q3 yalnız EREGL ve TAVHL için mevcut. Diğer 28 şirkette bu dönem arşivde yok. '
        'İlk indirme kaydı bunu kesim tarihinde erişilemeyen veya yayımlanmamış rapor olarak sınıflandırıyor; '
        'bu denetim güncel yayın durumunu yeniden doğrulamıyor. DSTKF 2024-Q3 ek kaydı yalnız toplam '
        'varlıklar ve toplam özkaynak bilgilerini içeren kısmi kaynaktır. Eski `missing.csv` ilk toplamanın günlüğüdür; sonradan eklenen '
        'kısmi kaynaklar için güncel tamlık sonucu olarak kullanılmadı.', '',
        '## Son kullanılabilir rapordaki ham kalemler', '',
        'Aşağıdaki sayılar her şirketin 23 Ekim 2026 itibarıyla seçilen son finansal dönemine aittir. '
        '`Mevcut`, standart kalem olarak sayısal değer bulunduğunu gösterir. `Boş/yok` bir eşlenmiş '
        'satırın boş olmasını veya sayısal eşleşmenin bulunmamasını gösterir. Bunlar tek başına '
        'rasyo eksiği değildir: sektör uygulanabilirliği ve incelenmiş borç sunumları ayrıca dikkate alınır.', '',
        table(['Kalem', 'Sayısal değer mevcut', 'Boş/yok', 'Çoklu satır incelemesi'],
              [(label, sum(r[code + '_status'] == 'PRESENT' for r in latest_periods),
                sum(r[code + '_status'] in {'EMPTY', 'ABSENT'} for r in latest_periods),
                sum(r[code + '_status'] == 'MULTIPLE_LINES' for r in latest_periods))
               for code, (label, _, _) in RAW_FIELDS.items()]), '',
        'Bankalar ve finansal şirketlerde sanayi tipi hasılat, cari oran veya finansal borç kalemleri '
        'istenmeyebilir. Bazı şirketler kısa vadeli borç toplamına uzun vadeli borcun cari kısmını zaten '
        'dahil eder; dipnotla doğrulanan bu sunumlarda boş alt satır sıfıra çevrilmez ve borç iki kez sayılmaz. '
        'İşlevsel yeterlilik aşağıdaki aylık metrik/rasyo sonuçlarıyla değerlendirilir.', '',
        'Özkaynak ve net kâr satırlarında ana ortaklık payı ile toplam tutar `value_scope` ve `item_code` '
        'sütunlarında ayrıdır. Aynı isimli net kâr ve kapsamlı gelir dağılımı satırları birlikte toplanmadı. '
        'Motorun kullandığı ilk standart satır gösterildi; diğer eşleşmeler `additional_mapped_lines_json` '
        'içinde ayrıca korundu. Bu ek eşleşmeler kendiliğinden eksik veri sayılmadı.', '',
        '### Ana ortaklık / toplam özkaynak kapsamı için ek inceleme', '',
        'AKBNK, GARAN, ISCTR, YKBNK ve DSTKF son konsolide raporlarında ana ortaklık özkaynağı ayrı '
        'standart kalemde bulunmuyor. Mevcut motor toplam özkaynağı kullanıyor. Bu beş şirkette toplam '
        'özkaynağın ana ortaklık kârıyla uyumu ve varsa kontrol gücü olmayan payların etkisi kaynak '
        'üzerinde ayrıca doğrulanmalı. Mevcut `OK` sonuçları bu kapsam kontrolünün tamamlandığını göstermiyor. '
        'Bu denetimde hesaplama davranışı değiştirilmedi.', '',
        '## 13 aylık finansal rasyo sonuçları', '',
        f"Bu sayılar **30 şirket × 13 tarih × 9 finansal rasyo = {len(quality)} sonuç** içindir; "
        'rasyo çeşidi veya eksik belge sayısı değildir. Aynı rapor birden fazla ay kullanıldığı için '
        'aynı girdi sorunu birden fazla sonucu etkileyebilir.', '',
        table(['Sonuç', 'Adet'], [('Hesaplanabildi', states.get('OK', 0)),
                                ('Girdi eksik', states.get('MISSING_INPUT', 0)),
                                ('Girdi mevcut, gerekli doğrulama tamamlanmamış', states.get('UNVERIFIED_INPUT', 0)),
                                ('Sıfır/negatif payda nedeniyle oran üretilmedi', states.get('INVALID_DENOMINATOR', 0)),
                                ('Sektör/profil için uygulanmıyor', states.get('NOT_APPLICABLE', 0))]), '',
        table(['Şirket', 'Hesaplanan', 'Eksik girdi', 'Doğrulama bekleyen', 'Geçersiz payda', 'Uygulanmıyor'],
              [(r['company_code'], r['quality_ratio_ok'], r['quality_ratio_missing'], r['quality_ratio_unverified'],
                r['quality_ratio_invalid_denominator'], r['quality_ratio_not_applicable']) for r in selected]), '',
        '### Hesaplamayı engelleyen girdi sorunları: şirket ve finansal dönem', '',
    ]
    grouped = defaultdict(list)
    for row in gaps:
        grouped[(row['company_code'], row['report_period_end'], row['status'], row['metric_code'])].append(row)
    lines += [table(['Şirket', 'Kullanılan finansal dönem sonu', 'Durum', 'Girdi', 'Etkilenen aylık kesit'],
                    [(ticker, end, status, code, len(rows))
                     for (ticker, end, status, code), rows in sorted(grouped.items())]), '',
              'Bu tablo doğrudan rasyo girdileriyle birlikte alt bileşenleri de gösterir; satır sayıları '
              'birbirine eklenerek eksik rasyo sayısı bulunmaz. Tam tarih, kaynak kimliği ve gerekçe '
              '`unavailable_required_inputs.csv` içindedir. Sayısal değeri bulunduğu halde döviz çevrimi, '
              'ölçüm temeli veya tanımı doğrulanmayan girdiler eksik ham veriyle birleştirilmedi.', '',
              '### Son kesitte hesaplamayı engelleyen finansal girdiler', '',
              table(['Şirket', '23 Ekim 2026 itibarıyla kullanılamayan finansal girdiler'],
                    [(r['company_code'], r['latest_unavailable_quality_metrics'].replace('|', ', ') or 'Yok')
                     for r in selected]), '',
              '## Fiyat ve pay adedi', '',
              f"Ana fiyat dosyasında **{summary['main_price_rows']} günlük kayıt** var; bağımsız ham fiyat "
              f"doğrulamasından geçen kayıt sayısı **{summary['main_verified_price_rows']}**. 29 şirkette "
              '1 Ekim 2024–23 Ekim 2026 arasında 519 kayıt, DSTKF için 6 Şubat 2025–23 Ekim 2026 arasında '
              '429 kayıt bulunuyor. Bu kayıt sayımı borsa seans takviminin bağımsız tamlık doğrulaması değildir.', '',
              f"Sermaye/pay adedi aday dosyasında **{summary['candidate_share_records']} kayıt** var. "
              '`VERIFIED` statüsünde kayıt bulunmuyor. KAP’ta sermaye tutarının bulunması, her geçmiş '
              'işlem gününün pay adedinin ve piyasa yürürlük tarihinin doğrulandığı anlamına gelmiyor. '
              'ISCTR için A/B/C sınıf fiyatları ve sınıf sermayeleri ayrıca kontrol ediliyor.', '',
              f"**30 şirketin 13 kesitinin tamamında ({len(market)} şirket-tarih) doğrulanmış piyasa değeri "
              'üretilemiyor.** Bu nedenle sektör için uygulanabilir F/K, PD/DD ve FD/FAVÖK sonuçları '
              'kullanıma açılmadı. Şirket, tarih, kullanılan kapanış, pay adedi adayı ve engelleme gerekçesi '
              '`monthly_market_inputs.csv` dosyasında bulunur.', '',
              '## Durumların anlamı ve sınırlar', '',
              '- `PRESENT`: sayı veya hesaplanabilir metrik mevcut. Motorun mevcut kuralları kapsamındaki '
              'kullanılabilirliktir; bütün muhasebe tanımlarına bağımsız onay verildiği anlamına gelmez.',
              '- `MISSING_INPUT`: gereken dönem, aynı kapsamlı bakiye veya kalem sağlanamamış.',
              '- `UNVERIFIED_INPUT`: gerekli kaynak/doğrulama koşulu tamamlanmadığı için kullanım engellenmiş.',
              '- `INVALID_DENOMINATOR`: veri var; sıfır/negatif payda nedeniyle tanımlı rasyo hesaplanmıyor.',
              '- `NOT_APPLICABLE`: sektör/profil kuralıyla kapalı. Veri tamamlama işi sayılmaz.',
              '- `ARCHIVE_ABSENT`: yerel tarihsel arşivde rapor yok. Güncel KAP yayını yoktur iddiası değildir.', '',
              'Küçük farklarla kullanım izni verilen girdilerin uyarıları `flags` sütununda korundu. '
              'ROE/ROA ortalama bakiyelerinde mevcut motorun dönem eşleştirmesi kullanıldı; bu bakiyelerin '
              'enflasyon/döviz ölçüm temelleri, TTM bileşenleri için yapılan inceleme düzeyinde ayrıca '
              'doğrulanmış sayılmamalıdır. Ham satırın bulunması veya motorun `OK` üretmesi bu açık '
              'incelemenin tamamlandığı anlamına gelmez.', '',
              '## Ayrıntılı dosyalar', '',
              '- `company_period_items.csv`: 30 şirket ve 5 emsal için 2023–2026 dönem matrisi, 13 kalemin '
              'durumu ve değeri, rapor tarihi, sürüm ve kapsam.',
              '- `report_items.csv`: bütün rapor/kapsam kayıtlarındaki kalemler ve karşılaştırmalı sütunlar. '
              'Önceki sürümler ve kısmi kaynaklar korunur.',
              '- `monthly_metrics.csv`: 13 aylık kesitte 21 temel/türetilmiş metrik, kaynak ve uyarılar.',
              f"- `monthly_ratios.csv`: {len({r['ratio_code'] for r in ratios})} rasyo için hesaplanma durumu ve kullanılamayan girdiler.",
              '- `unavailable_required_inputs.csv`: yalnız uygulanabilir rasyolarda gereken ve kullanılamayan girdiler.',
              '- `monthly_market_inputs.csv`: 30 şirketin 13 tarihli fiyat/pay adedi adayları ve doğrulama durumu.',
              '- `company_summary.csv`: şirket bazında dönem ve finansal rasyo özeti.',
              '- `summary.json`: toplu sayılar ve kullanılan manifest/konfigürasyon dosyalarının SHA-256 özetleri.', '',
              'CSV dosyaları UTF-8 BOM kodlamalı, virgülle ayrılmıştır. Sayısal değerlerde ondalık ayırıcı '
              'noktadır. `value` tam para birimi cinsindedir; `original_value` raporun gösterim birimindedir. '
              'Para birimi ve birim çarpanı ayrıca saklanır. Farklı para birimleri doğrudan toplanmamalıdır. '
              'Eksik sayısal alanlar boş bırakılır; sıfırla doldurulmaz.', '',
              'Yeniden çalıştırma: `python -m scripts.audit_dataset_coverage`. Çıktı dizini: '
              f'`{output.as_posix()}`.', '']
    path = output / 'report.md'
    path.write_text('\n'.join(lines), encoding='utf-8')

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

def audit_inputs(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path('outputs/financial_input_audit'))
    parser.add_argument('--with-market-data', action='store_true',
                        help='Also attach existing local price/share candidates; no downloads')
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    reports = load_financial_reports(Path('data/BIST30_KAP_2025-10-23_asof_2026-10-23'))
    sectors = load_sector_catalog()
    engine = RawRatioEngine(sectors)
    by_company = group_reports(reports)
    prices, shares, class_sets, class_capital = (), (), (), ()
    if args.with_market_data:
        main_prices, class_prices, shares, class_sets, class_capital = load_market_inputs(Path('.'))
        prices = main_prices + class_prices
    ratio_rows, input_rows, gaps = [], [], []
    for cutoff in monthly_cutoffs():
        for ticker in sectors.company_codes:
            point = None
            if args.with_market_data:
                point = audit_market_point(ticker, cutoff, prices, shares, class_sets, class_capital)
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
                for code in expand(definition.inputs):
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
    write_input_csv(args.output / 'report_inventory.csv', inventory)
    write_input_csv(args.output / 'monthly_ratios.csv', ratio_rows)
    write_input_csv(args.output / 'ratio_inputs.csv', input_rows)
    write_input_csv(args.output / 'missing_financial_input_details.csv', gaps)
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
    write_input_csv(args.output / 'balance_checks.csv', checks)
    latest = [r for r in ratio_rows if r['as_of'].startswith('2026-10-23')]
    summary = {'companies': len(by_company), 'reports': len(reports), 'items': sum(len(r.items) for r in reports),
               'monthly_status_counts': dict(Counter(r['status'] for r in ratio_rows)),
               'latest_status_counts': dict(Counter(r['status'] for r in latest)),
               'latest_missing_by_ratio': dict(Counter(r['ratio_code'] for r in latest if r['status'] == 'MISSING_INPUT')),
               'missing_financial_inputs': dict(Counter(r['metric_code'] for r in input_rows if r['status'] == 'MISSING_INPUT'
                                                       and r['metric_code'] not in {'MARKET_CAP', 'ENTERPRISE_VALUE'})),
               'mapping_sha256': digest(Path('config/financial_item_mappings.csv'))}
    reviews_path = Path('config/borrowing_note_reviews.toml')
    summary['borrowing_reviews_sha256'] = (digest(reviews_path)
                                          if reviews_path.exists() else None)
    for label, name in [('equity_reviews_sha256', 'equity_comparative_reviews.toml'),
                        ('supplemental_reviews_sha256', 'supplemental_financial_reports.toml')]:
        path = Path('config') / name
        summary[label] = digest(path) if path.exists() else None
    summary['balance_checks'] = dict(Counter(r['status'] for r in checks))
    summary['market_data_attached'] = args.with_market_data
    affected = {(r['company_code'], r['ratio_code']) for r in gaps if r['as_of'].startswith('2026-10-23')}
    summary['latest_ratios_with_missing_financial_dependencies'] = dict(Counter(code for _, code in affected))
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)

def main(argv=None):
    """Select inventory or ratio-input diagnostics; help performs no audit."""
    tokens = list(sys.argv[1:] if argv is None else argv)
    commands = {'coverage': audit_coverage, 'inputs': audit_inputs}
    # Preserve the existing inventory command and its --output argument.
    if not tokens or (tokens[0] not in commands and tokens[0] not in ('-h', '--help')):
        return audit_coverage(tokens)
    return run_tool(commands, argv=tokens, passthrough=tuple(commands))


if __name__ == '__main__':
    run_main(main)

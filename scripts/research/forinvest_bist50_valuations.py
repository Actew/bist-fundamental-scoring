"""Month-end valuation rows for the BIST 50 research profile from archived evidence.

build:  for each selection cutoff, derive the four fields the engine reads from a
        DataStore monthly row, using only what was public at that cutoff:
          market cap   = official BIST close x ForInvest market capital candidate
                         (capital reconciled with KAP financial statements)
          dividends    = trailing 12-month net cash dividends per share (ForInvest
                         events matched to KAP notices) x shares on the ex-date
          net income   = owner net income TTM from KAP filings as first published
          equity       = owner equity from the latest published KAP filing
        ForInvest statement values are not used: they show later inflation
        restatements, which were not known at past cutoffs. Writes a new folder only.
scores: run scripts.build_research_scores unchanged, with in-memory additions only.
        The ratio engine and its rules are untouched.
        --valuations: add the rows written by build. Omit it when the dataset
        already has valuations for every company (the full BIST 50 run uses
        DataStore valuations from data/datastore_bist50_20261212).
        --ticker-history: re-check the archived DataStore sources with the ticker
        history the dataset was imported with (for BIST 50:
        config/datastore_ticker_history_bist50.toml); its hash must match the
        dataset manifest.
        --fill-zero-debt-lines: when a consolidated KAP filing of a new company
        omits a borrowing line, ForInvest shows 0 for it and the filing's other
        borrowing lines equal ForInvest's, add that line as 0 (in memory only).

Build rows are assumptions, not DataStore values: source_name=FORINVEST_DERIVED and
verification_status=PROVIDER_DERIVED_ASSUMED. Missing evidence leaves a field empty.
"""
import argparse
from collections import defaultdict
import csv
from dataclasses import replace
from datetime import date, datetime, time
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.cli import run_main

ISTANBUL = ZoneInfo('Europe/Istanbul')
REVIEW = Path('data/forinvest_market_review_20261125')
KAP_DATASET = Path('data/bist50_financial_inputs_20261124/kap_dataset')
SOURCE_NAME = 'FORINVEST_DERIVED'
STATUS = 'PROVIDER_DERIVED_ASSUMED'
# The close is known after the session; filings must be published before this time.
VALUATION_TIME = time(18, 30)
NET_INCOME = 'NET_INCOME_ATTRIBUTABLE_TO_OWNERS'
EQUITY = 'EQUITY_ATTRIBUTABLE_TO_OWNERS'
# Bank filings map only total equity; it is used with a flag when owner equity is absent.
TOTAL_EQUITY = 'TOTAL_EQUITY'
COLUMNS = ('source_id', 'source_row', 'source_name', 'source_url', 'verification_status', 'published_at',
           'available_at', 'snapshot_date', 'company_code', 'instrument_code', 'currency',
           'source_unit_multiplier', 'statement_scope', 'financial_period_end', 'raw_fields_json',
           'market_cap_try', 'net_income_ttm_try', 'net_cash_dividend_try', 'equity_try',
           'pe', 'dividend_yield_pct', 'pb', 'missing_fields_json')
AMOUNTS = ('market_cap_try', 'net_income_ttm_try', 'net_cash_dividend_try', 'equity_try')
EXPANSION = Path('data/forinvest_bist50_expansion_20261123/responses')
# ForInvest renamed KOZAA to TRMET; the archive requested both codes.
PROVIDER_ALIASES = {'KOZAA': ('KOZAA', 'TRMET')}
DEBT_LINES = {'SHORT_TERM_BORROWINGS': 'Kısa Vadeli Borçlanmalar',
              'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS': 'Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları',
              'LONG_TERM_BORROWINGS': 'Uzun Vadeli Borçlanmalar'}
ZERO_LINE_NAME = 'FORINVEST_ZERO_LINE: '


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_rows(path):
    with open(path, encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def year_before(day):
    """Same day one year earlier; 29 February maps to 28 February."""
    try:
        return day.replace(year=day.year - 1)
    except ValueError:
        return day.replace(year=day.year - 1, day=28)


def known_filings(filings, known_at):
    """Latest published version per (fiscal year, period); consolidated preferred."""
    chosen = {}
    for filing in filings:
        if filing['published_at'] > known_at:
            continue
        key = (filing['year'], filing['period'])
        rank = (filing['consolidated'], filing['version'], filing['published_at'])
        if key not in chosen or rank > chosen[key][0]:
            chosen[key] = (rank, filing)
    return {key: value[1] for key, value in chosen.items()}


def ttm_net_income(filings):
    """FY, or year-to-date + previous FY - previous same period; one scope throughout."""
    with_income = {k: f for k, f in filings.items() if f.get(NET_INCOME) is not None}
    if not with_income:
        return None, None
    order = {'Q1': 1, 'H1': 2, 'Q3': 3, 'FY': 4}
    year, period = max(with_income, key=lambda k: (k[0], order[k[1]]))
    latest = with_income[(year, period)]
    if period == 'FY':
        return latest[NET_INCOME], latest
    parts = [with_income.get((year - 1, 'FY')), with_income.get((year - 1, period))]
    if any(p is None or p['consolidated'] != latest['consolidated'] for p in parts):
        return None, latest
    return latest[NET_INCOME] + parts[0][NET_INCOME] - parts[1][NET_INCOME], latest


def shares_at(day, candidates, anchors):
    """Market capital candidate on/before a date; before the window, the latest reported anchor."""
    known = [d for d in candidates if d <= day]
    if known:
        return candidates[max(known)]
    reported = [d for d in anchors if d <= day]
    return anchors[max(reported)] if reported else None


def dividends_ttm(events, cutoff, candidates, anchors):
    start = year_before(cutoff)
    total, used = Decimal(0), []
    for event in events:
        if start < event['ex_date'] <= cutoff:
            shares = shares_at(event['ex_date'], candidates, anchors)
            if shares is None:
                return None, used
            total += event['net_amount'] * shares
            used.append(event['source_url'])
    return total, used


def load_filings(kap_dataset=KAP_DATASET):
    from src.normalization.financial_items import FinancialItemMapper
    from src.providers.kap_dataset import load_financial_reports
    mapper = FinancialItemMapper.from_csv()
    filings = defaultdict(list)
    for report in load_financial_reports(kap_dataset):
        values = {}
        for item in report.items:
            code = mapper.standard_code(item.statement_type, item.item_name)
            if code in (NET_INCOME, EQUITY, TOTAL_EQUITY) and item.value is not None and code not in values:
                values[code] = item.value * report.unit_multiplier
        filings[report.company_ticker].append(dict(
            year=report.year, period=report.period, period_end=report.period_end, version=report.version,
            consolidated=report.is_consolidated, published_at=report.published_at,
            report_id=report.source_report_id, currency=report.currency, **values))
    return filings


def load_evidence(review=REVIEW, kap_dataset=KAP_DATASET):
    files = [Path(review) / name for name in ('capital_followup.csv', 'daily_price_verification.csv',
                                              'dividend_verification.csv', 'capital_followup_report.json')]
    files.append(Path(kap_dataset) / 'manifest.csv')
    read = lambda name: read_rows(Path(review) / name)
    candidates, anchors = defaultdict(dict), defaultdict(dict)
    for row in read('capital_followup.csv'):
        if row['record_type'] == 'MONTHLY_MARKET_CAPITAL_CANDIDATE':
            candidates[row['company_code']][date.fromisoformat(row['observation_date'])] = Decimal(row['market_capital_candidate'])
        elif row['record_type'] == 'FINANCIAL_CAPITAL_ANCHOR' and row['consolidated'] == 'True':
            anchors[row['company_code']][date.fromisoformat(row['observation_date'])] = Decimal(row['reported_capital'])
    closes = {(r['company_code'], date.fromisoformat(r['session_date'])): Decimal(r['bist_close'])
              for r in read('daily_price_verification.csv') if r['status'] == 'MATCH_AFTER_ADJUSTMENT'}
    dividends = defaultdict(list)
    for row in read('dividend_verification.csv'):
        if row['status'] == 'MATCH_KAP_NOTICE_VIA_FORINVEST':
            dividends[row['company_code']].append(dict(ex_date=date.fromisoformat(row['ex_date']),
                net_amount=Decimal(row['net_amount']), source_url=row['source_url']))
    report = json.loads((Path(review) / 'capital_followup_report.json').read_text(encoding='utf-8'))
    return dict(files={p.as_posix(): sha256(p) for p in files}, filings=load_filings(kap_dataset),
                candidates=candidates, anchors=anchors, closes=closes, dividends=dividends,
                excluded=set(report.get('source_nominal_conflicts', [])))


def build_row(evidence, code, cutoff, source_id, row_number):
    known_at = datetime.combine(cutoff, VALUATION_TIME, tzinfo=ISTANBUL)
    missing, flags = {}, ['FORINVEST_DERIVED_MARKET_INPUTS', 'KAP_FIRST_PUBLISHED_FINANCIALS']
    close = evidence['closes'].get((code, cutoff))
    shares = evidence['candidates'][code].get(cutoff)
    if code in evidence['excluded']:
        missing['market_cap_try'] = 'source nominal capital conflict'
    elif close is None or shares is None:
        missing['market_cap_try'] = 'no official close or capital candidate on cutoff'
    market_cap = None if 'market_cap_try' in missing else close * shares

    filings = known_filings(evidence['filings'].get(code, []), known_at)
    net_income, income_filing = ttm_net_income(filings)
    if net_income is None:
        missing['net_income_ttm_try'] = 'TTM filings not published or missing'
    elif income_filing['period'] != 'FY':
        flags.append('CROSS_FILING_TTM_MEASUREMENT_UNVERIFIED')
    order = {'Q1': 1, 'H1': 2, 'Q3': 3, 'FY': 4}
    with_equity = [k for k, f in filings.items() if f.get(EQUITY, f.get(TOTAL_EQUITY)) is not None]
    equity_filing = filings[max(with_equity, key=lambda k: (k[0], order[k[1]]))] if with_equity else None
    equity = equity_filing.get(EQUITY, equity_filing.get(TOTAL_EQUITY)) if equity_filing else None
    if equity_filing and equity_filing.get(EQUITY) is None:
        flags.append('TOTAL_EQUITY_INCLUDES_MINORITY')
    if equity is None:
        missing['equity_try'] = 'owner equity filing not published or missing'
    if any(f and not f['consolidated'] for f in (income_filing, equity_filing)):
        flags.append('SOLO_FILING')

    dividends, notices = dividends_ttm(evidence['dividends'].get(code, []), cutoff,
                                       evidence['candidates'][code], evidence['anchors'][code])
    if dividends is None:
        missing['net_cash_dividend_try'] = 'shares unknown on an ex-date'
    raw = dict(close=close, shares=shares, flags=flags, dividend_notices=notices,
               income_report=income_filing and income_filing['report_id'],
               equity_report=equity_filing and equity_filing['report_id'])
    return dict(source_id=source_id, source_row=row_number, source_name=SOURCE_NAME, source_url='',
                verification_status=STATUS, published_at=known_at.isoformat(), available_at=known_at.isoformat(),
                snapshot_date=cutoff.isoformat(), company_code=code, instrument_code=code, currency='TRY',
                source_unit_multiplier=1, statement_scope='CONSOLIDATED_PREFERRED',
                financial_period_end=equity_filing['period_end'].isoformat() if equity_filing else '',
                raw_fields_json=json.dumps(raw, default=str, ensure_ascii=False),
                market_cap_try=market_cap, net_income_ttm_try=net_income, net_cash_dividend_try=dividends,
                equity_try=equity, pe='', dividend_yield_pct='', pb='',
                missing_fields_json=json.dumps(missing, ensure_ascii=False))


def build(args):
    from src.run_settings import load_run_settings
    from src.sectors import load_sector_catalog
    output = Path(args.output)
    if output.exists():
        raise FileExistsError('Use a new output folder')
    settings = load_run_settings(args.run_settings)
    codes = sorted(set(settings.sectors().company_codes) - set(load_sector_catalog().company_codes))
    evidence = load_evidence()
    source_id = hashlib.sha256(json.dumps(evidence['files'], sort_keys=True).encode()).hexdigest()
    pairs = [(cutoff.date(), code) for cutoff in settings.cutoffs() for code in codes]
    rows = [build_row(evidence, code, cutoff, source_id, i) for i, (cutoff, code) in enumerate(pairs, start=1)]
    output.mkdir(parents=True)
    with (output / 'monthly_valuations.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows({k: ('' if row[k] is None else row[k]) for k in COLUMNS} for row in rows)
    filled = {field: sum(row[field] is not None for row in rows) for field in AMOUNTS}
    receipt = dict(source_name=SOURCE_NAME, verification_status=STATUS, source_id=source_id,
                   companies=codes, cutoffs=[c.isoformat() for c in settings.cutoffs()], rows=len(rows),
                   filled=filled, excluded_market_cap=sorted(evidence['excluded'] & set(codes)),
                   input_sha256=evidence['files'], output_sha256=sha256(output / 'monthly_valuations.csv'),
                   research_only=True)
    (output / 'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(rows=len(rows), filled=filled, excluded=receipt['excluded_market_cap'])))


def load_models(folder):
    from src.datastore_models import DataStoreMonthlyValuation
    folder = Path(folder)
    receipt = json.loads((folder / 'receipt.json').read_text(encoding='utf-8'))
    if sha256(folder / 'monthly_valuations.csv') != receipt['output_sha256']:
        raise ValueError('ForInvest-derived valuations changed after build')
    models = []
    for row in read_rows(folder / 'monthly_valuations.csv'):
        if row['source_name'] != SOURCE_NAME or row['verification_status'] != STATUS:
            raise ValueError('Not a ForInvest-derived valuation row')
        amount = lambda key: Decimal(row[key]) if row[key] else None
        models.append(DataStoreMonthlyValuation(
            source_id=row['source_id'], instrument_code=row['instrument_code'], company_code=row['company_code'],
            verification_status=row['verification_status'],
            published_at=datetime.fromisoformat(row['published_at']), available_at=datetime.fromisoformat(row['available_at']),
            record_data=dict(row, source_row=int(row['source_row'])), snapshot_date=date.fromisoformat(row['snapshot_date']),
            **{key: amount(key) for key in AMOUNTS}, pe=None, dividend_yield_pct=None, pb=None))
    return tuple(models), receipt


def with_extra_valuations(data, models, company_codes):
    extra = tuple(m for m in models if m.company_code in set(company_codes))
    overlap = {v.company_code for v in data.valuations} & {m.company_code for m in extra}
    if overlap:
        raise ValueError(f'DataStore already has valuations for {sorted(overlap)}')
    return replace(data, valuations=tuple(data.valuations) + extra)


def load_forinvest_debt(expansion=EXPANSION):
    """{(provider_code, 'YYYY-M'): {debt code: value}} from consolidated ForInvest balance archives."""
    debt, files = {}, {}
    for path in sorted(Path(expansion).glob('balance_*.json')):
        envelope = json.loads(path.read_text(encoding='utf-8'))
        if not envelope['request'].get('consolidated') or envelope['response'].get('isError'):
            continue
        files[path.as_posix()] = sha256(path)
        for code, value in json.loads(envelope['response']['content'][0]['text'], parse_float=Decimal).items():
            if not isinstance(value, dict):
                continue
            for term, lines in value['statements'].items():
                found = {c: Decimal(line['value']) for c, name in DEBT_LINES.items()
                         for line in lines if line['description'].strip() == name}
                if len(found) == len(DEBT_LINES):
                    debt[(code, term)] = found
    return debt, files


def fill_zero_debt_lines(reports, debt, company_codes):
    """Add omitted borrowing lines as 0 only when both sources agree; return reports and a log."""
    from src.providers.data import FinancialItemData
    codes, result, log = set(company_codes), [], []
    for report in reports:
        present = {i.item_code: i for i in report.items if i.item_code in DEBT_LINES and i.value is not None}
        missing = [c for c in DEBT_LINES if c not in present]
        term = f'{report.period_end.year}-{report.period_end.month}'
        provider = next((debt[(alias, term)] for alias in PROVIDER_ALIASES.get(report.company_ticker,
                         (report.company_ticker,)) if (alias, term) in debt), None)
        if (report.company_ticker not in codes or not report.is_consolidated or not missing
                or not present or provider is None):
            result.append(report)
            continue
        unit = Decimal(report.unit_multiplier)
        agrees = all(abs(item.value * unit - provider[c]) <= unit for c, item in present.items())
        zeros = all(provider[c] == 0 for c in missing)
        status = 'FILLED' if agrees and zeros else 'KEPT_MISSING'
        log.append(dict(company_code=report.company_ticker, report_id=report.source_report_id,
                        period_end=report.period_end.isoformat(), missing=','.join(missing),
                        provider_values=','.join(str(provider[c]) for c in missing),
                        other_lines_agree=agrees, status=status))
        if status != 'FILLED':
            result.append(report)
            continue
        template = next(iter(present.values()))
        added = tuple(FinancialItemData(statement_type=template.statement_type, item_code=c,
                                        item_name=ZERO_LINE_NAME + DEBT_LINES[c], value=Decimal(0),
                                        period_end=template.period_end) for c in missing)
        result.append(replace(report, items=tuple(report.items) + added))
    return tuple(result), log


def ticker_history_patch(path, dataset):
    """Re-parse DataStore sources with the ticker history the dataset was imported with."""
    import src.services.import_datastore as importer
    from src.providers.datastore_identity import load_datastore_ticker_history
    policy = json.loads((Path(dataset) / 'manifest.json').read_text(encoding='utf-8'))['ticker_identity_policy']
    if load_datastore_ticker_history(path).policy_sha256 != policy['sha256']:
        raise ValueError(f'{path} is not the ticker history used for {dataset}')
    original = importer.import_datastore_sources
    return patch.object(importer, 'import_datastore_sources',
                        lambda **kwargs: original(**{'ticker_history_path': path, **kwargs}))


def scores(args, rest):
    import scripts.build_research_scores as research_scores
    from contextlib import nullcontext
    from src.run_settings import load_run_settings
    if '--input-source' in rest and rest[rest.index('--input-source') + 1] != 'local':
        raise ValueError('ForInvest-derived rows are added to local inputs only')
    models, receipt = load_models(args.valuations) if args.valuations else ((), None)
    original = research_scores.load_local_ratio_inputs

    debt, debt_files = load_forinvest_debt() if args.fill_zero_debt_lines else ({}, {})
    debt_log = []
    new_codes = {m.company_code for m in models}

    def load_with_derived(**kwargs):
        data = original(**kwargs)
        if models:
            data = with_extra_valuations(data, models, kwargs['company_codes'])
        if args.fill_zero_debt_lines:
            from src.sectors import load_sector_catalog
            codes = new_codes or set(kwargs['company_codes']) - set(load_sector_catalog().company_codes)
            reports, log = fill_zero_debt_lines(data.reports, debt, codes)
            debt_log.extend(log)
            data = replace(data, reports=reports)
        return data

    history = nullcontext()
    if args.ticker_history:
        settings_path = rest[rest.index('--run-settings') + 1] if '--run-settings' in rest else None
        settings = load_run_settings(Path(settings_path)) if settings_path else load_run_settings()
        history = ticker_history_patch(args.ticker_history, settings.path('dataset'))
    with patch.object(research_scores, 'load_local_ratio_inputs', load_with_derived), \
            patch.object(sys, 'argv', ['build_research_scores', *rest]), history:
        research_scores.main()
    output = Path(rest[rest.index('--output') + 1])
    (output / 'forinvest_valuations_receipt.json').write_text(json.dumps(dict(
        valuations=Path(args.valuations).as_posix() if args.valuations else None, receipt=receipt,
        zero_debt_lines=dict(enabled=args.fill_zero_debt_lines, input_sha256=debt_files,
                             filled=sum(r['status'] == 'FILLED' for r in debt_log),
                             kept_missing=sum(r['status'] != 'FILLED' for r in debt_log))),
        ensure_ascii=False, indent=2), encoding='utf-8')
    if args.fill_zero_debt_lines:
        with (output / 'forinvest_zero_debt_lines.csv').open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=['company_code', 'report_id', 'period_end', 'missing',
                                                        'provider_values', 'other_lines_agree', 'status'])
            writer.writeheader()
            writer.writerows(debt_log)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    b = sub.add_parser('build', help='derive month-end valuation rows into a new folder')
    b.add_argument('--output', type=Path, required=True)
    b.add_argument('--run-settings', type=Path, default=Path('config/run_settings_bist50.toml'))
    s = sub.add_parser('scores', help='run build_research_scores with the derived rows; other options pass through')
    s.add_argument('--valuations', type=Path,
                   help='folder written by build; omit when the dataset already has the valuations')
    s.add_argument('--ticker-history', type=Path,
                   help='ticker history the dataset was imported with (default: the shared file)')
    s.add_argument('--fill-zero-debt-lines', action='store_true',
                   help='add omitted KAP borrowing lines as 0 where ForInvest agrees (new companies only)')
    args, rest = parser.parse_known_args(argv)
    if args.command == 'build':
        if rest:
            parser.error(f'unrecognized arguments: {" ".join(rest)}')
        build(args)
    else:
        if '--output' not in rest:
            parser.error('scores needs --output (passed to build_research_scores)')
        scores(args, rest)


if __name__ == '__main__':
    run_main(main)

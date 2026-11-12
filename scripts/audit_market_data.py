"""Audit every input without promoting observations to verified history."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices
from src.providers.share_counts import load_share_counts, select_share_count_as_of
from src.sectors import load_sector_catalog


def audit(root: Path, kap_root: Path, output: Path) -> None:
    prices = load_daily_prices(root / "daily_prices.csv")
    shares = load_share_counts(root / "share_count_history.csv")
    reports = load_financial_reports(kap_root)
    as_of = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ZoneInfo("Europe/Istanbul"))
    output.mkdir(parents=True, exist_ok=True)
    with Path("config/price_validation_evidence.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        evidence = list(csv.DictReader(file))
    lookup = {(bar.company_code, bar.session_date.isoformat()): bar for bar in prices}
    checks = []
    for reference in evidence:
        bar = lookup.get((reference["company_code"], reference["session_date"]))
        match = bar is not None and all(
            getattr(bar, "raw_" + field) == Decimal(reference[field])
            for field in ("open", "high", "low", "close")
        )
        checks.append({
            "company_code": reference["company_code"],
            "session_date": reference["session_date"],
            "ohlc_match": match,
            "source": reference["source"],
            "status": "OBSERVED_MATCH_ADJUSTMENT_UNCONFIRMED" if match else "MISMATCH",
        })
    _write(output / "price_reference_checks.csv", checks)

    audit_rows = []
    for ticker in load_sector_catalog().company_codes:
        selected = select_share_count_as_of(shares, company_code=ticker, as_of=as_of)
        eligible = sorted(
            (report for report in reports if report.company_ticker == ticker
             and report.available_at <= as_of and report.period_end <= as_of.date()),
            key=lambda report: (report.period_end, report.is_consolidated,
                                report.available_at, report.version), reverse=True,
        )
        kap_report = None
        kap_capital = None
        for report in eligible:
            item = next((item for item in report.items
                         if item.item_code == "PAID_IN_CAPITAL" and item.value is not None), None)
            if item is not None:
                kap_report = report
                kap_capital = item.value * Decimal(report.unit_multiplier)
                break
        reasons = ["HISTORICAL_EFFECTIVE_DATE_AND_ANNOUNCEMENT_NOT_VERIFIED",
                   "NOMINAL_VALUE_NOT_VERIFIED", "SHARE_CLASS_NOT_VERIFIED"]
        if ticker in {"ISCTR", "KRDMD"}:
            reasons.append("MULTIPLE_SHARE_CLASSES_COMPANY_MARKET_CAP_REQUIRED")
        if selected is None:
            reasons.append("NO_SHARE_COUNT")
        else:
            if kap_report is None:
                reasons.append("KAP_CAPITAL_MISSING")
            elif selected.currency != kap_report.currency:
                reasons.append("CAPITAL_CURRENCY_MISMATCH")
            elif selected.paid_in_capital != kap_capital:
                reasons.append("CAPITAL_MISMATCH")
            if len(selected.paid_in_capital.as_tuple().digits) > 16:
                reasons.append("SOURCE_PRECISION_REQUIRES_REVIEW")
        ticker_prices = [bar for bar in prices if bar.company_code == ticker]
        audit_rows.append({
            "company_code": ticker,
            "price_rows": len(ticker_prices),
            "price_verified_rows": sum(bar.raw_verified for bar in ticker_prices),
            "candidate_shares": selected.shares_outstanding if selected else "",
            "candidate_capital": selected.paid_in_capital if selected else "",
            "candidate_status": selected.validation_status if selected else "",
            "kap_capital": kap_capital if kap_capital is not None else "",
            "kap_period_end": kap_report.period_end if kap_report else "",
            "kap_available_at": kap_report.available_at if kap_report else "",
            "kap_source_url": kap_report.source_url if kap_report else "",
            "capital_match": (selected is not None and kap_report is not None
                              and selected.currency == kap_report.currency
                              and selected.paid_in_capital == kap_capital),
            "valuation_allowed": False,
            "reasons": "|".join(reasons),
        })
    _write(output / "company_validation.csv", audit_rows)
    print("Audited companies:", len(audit_rows))
    print("Price reference checks:", Counter(row["status"] for row in checks))
    print("Capital matches:", sum(row["capital_match"] for row in audit_rows))
    print("Valuation enabled:", sum(row["valuation_allowed"] for row in audit_rows))


def _write(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Calendar manually checked against BIST's 2025/2026 equity-market tables.
# Deliberately bounded; this is not an inferred calendar for arbitrary years.
CALENDAR_START = date(2025, 10, 23)
CALENDAR_END = date(2026, 10, 31)
CLOSED = frozenset(date.fromisoformat(s) for s in (
    '2025-10-29', '2026-01-01', '2026-03-20', '2026-04-23', '2026-05-01',
    '2026-05-19', '2026-05-27', '2026-05-28', '2026-05-29', '2026-07-15', '2026-10-29'))
HALF_DAYS = frozenset(date.fromisoformat(s) for s in (
    '2025-10-28', '2026-03-19', '2026-05-26', '2026-10-28'))
ACTION_CODES = {'01':'RIGHTS_ISSUE', '02':'RESTRICTED_RIGHTS_ISSUE', '03':'BONUS_ISSUE',
                '04':'CAPITAL_REDUCTION', '05':'MERGER', '06':'CASH_DIVIDEND', '99':'OTHER'}


def expected_sessions(start, end):
    from datetime import timedelta
    if start < CALENDAR_START or end > CALENDAR_END or end < start:
        raise ValueError('Outside the reviewed calendar interval')
    return tuple(day for i in range((end-start).days+1)
                 if (day := start+timedelta(days=i)).weekday()<5 and day not in CLOSED)


def corporate_actions(code):
    """Blank is NO_FLAG, not independently certified absence of an event."""
    values = code.strip().split('-') if code.strip() else []
    return tuple(ACTION_CODES.get(value, 'UNKNOWN_CODE:'+value) for value in values if value!='00')


def holding_event_eligible(entry, event, exit_or_terminal):
    """Ex-date rights belong to the position held before that day's opening."""
    return entry < event <= exit_or_terminal


def price_issues(row):
    issues, numbers = [], {}
    for key in ('open','high','low','close','traded_volume','traded_value_try'):
        try:
            value = Decimal(row[key])
            if not value.is_finite(): raise ValueError('nonfinite')
            numbers[key] = value
            if value < 0 or (key in {'open','high','low','close'} and value==0):
                issues.append('NONPOSITIVE_PRICE' if key in {'open','high','low','close'} else 'NEGATIVE_ACTIVITY')
        except (KeyError, ValueError, ArithmeticError):
            issues.append('INVALID_'+key.upper())
    if all(k in numbers for k in ('open','high','low','close')):
        if numbers['high']<max(numbers[k] for k in ('open','low','close')) or numbers['low']>min(numbers[k] for k in ('open','high','close')):
            issues.append('INCONSISTENT_OHLC')
    if numbers.get('traded_volume')==0: issues.append('ZERO_TRADED_VOLUME')
    if row.get('suspended_code') not in {'','0'}: issues.append('SUSPENSION_FLAG')
    return tuple(dict.fromkeys(issues))


def audit_portfolio_inputs(dataset, output, *, with_database=False):
    """Read-only source/basis audit; does not certify history or calculate returns."""
    import hashlib
    import json
    from collections import defaultdict
    from datetime import timedelta
    from src.providers.datastore import read_daily_prices, load_reviewed_price_bases
    from src.providers.datastore_identity import load_datastore_ticker_history
    from src.providers.dividends import load_reviewed_dividends, DEFAULT_REVIEWS as DIVIDEND_REVIEWS
    from src.services.portfolio_policy import load_portfolio_policy, dividend_cash_per_unit, DEFAULT_POLICY

    project = Path(__file__).resolve().parents[1]
    dataset, output = dataset.resolve(), output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    def read(path):
        with path.open(encoding='utf-8-sig',newline='') as stream: return list(csv.DictReader(stream))
    def write(name, rows, fields):
        with (output/name).open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields)
            writer.writeheader();writer.writerows(rows)
    manifest=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    rows=read(dataset/'datastore_daily_prices.csv')
    price_bases=load_reviewed_price_bases(dataset)
    policy=load_portfolio_policy()
    effective_basis=lambda row:price_bases.get(row['source_id'],'UNKNOWN')
    basis_ready=bool(rows) and all(effective_basis(r)=='RAW_TRADED' for r in rows)
    companies=load_sector_catalog().company_codes
    start,end=date(2025,10,23),date(2026,10,23)
    sessions=expected_sessions(start,end)
    keyed=defaultdict(list)
    for row in rows: keyed[row['company_code'],row['session_date']].append(row)
    issues=[]
    for company in companies:
        for day in sessions:
            records=keyed.get((company,str(day)),[])
            if len(records)!=1: issues.append(dict(company_code=company,session_date=day,issue='MISSING_BAR' if not records else 'DUPLICATE_BAR'))
    for row in rows:
        for issue in price_issues(row): issues.append(dict(company_code=row['company_code'],session_date=row['session_date'],issue=issue))
        if date.fromisoformat(row['session_date']) not in sessions or row['company_code'] not in companies:
            issues.append(dict(company_code=row['company_code'],session_date=row['session_date'],issue='OUTSIDE_EXPECTED_GRID'))
    # Reparse archived daily source bytes and compare all normalized fields.
    history=load_datastore_ticker_history()
    parsed={};source_checks=[]
    def normalized(value): return '' if value is None else str(value)
    for source in manifest['sources']:
        path=dataset/source['archived_path']
        ok=path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==source['source_sha256']
        source_checks.append(dict(source_id=source['source_id'],kind=source['kind'],hash_matches=ok))
        if not ok: raise ValueError('Archived source hash mismatch')
        if source['kind']!='daily_prices': continue
        for record in read_daily_prices(path).records:
            record=history.apply(record,record['session_date'])
            if record['company_code'] not in companies or not start<=record['session_date']<=end: continue
            key=(record['source_id'],record['instrument_code'],str(record['session_date']))
            if key in parsed: raise ValueError('Duplicate reparsed source key')
            parsed[key]=record
    source_mismatches=[]
    for row in rows:
        key=(row['source_id'],row['instrument_code'],row['session_date'])
        original=parsed.pop(key,None)
        if original is None or any(normalized(original.get(field))!=value for field,value in row.items()):
            source_mismatches.append(dict(company_code=row['company_code'],session_date=row['session_date']))
    if parsed: raise ValueError('Daily export omitted retained source rows')
    # Compare secondary prices as a diagnostic, without promoting either source.
    secondary={(r['company_code'],r['session_date']):r for r in read(project/'outputs/market_data/daily_prices.csv')}
    secondary_missing=secondary_differences=0
    for row in rows:
        other=secondary.get((row['company_code'],row['session_date']))
        if not other: secondary_missing+=1;continue
        if abs(Decimal(row['close'])-Decimal(other['raw_close']))>Decimal('0.00000001')*abs(Decimal(row['close'])):
            secondary_differences+=1
    # Join only source-locked schedules. Daily flags and annual yields are not terms.
    dividends={(e.company_code,str(e.ex_date)):e for e in load_reviewed_dividends(
        as_of=datetime(2026,10,23,23,59,59,tzinfo=ZoneInfo('Europe/Istanbul')))}
    events=[]
    for row in rows:
        for kind in corporate_actions(row['corporate_action_code']):
            event=dict(company_code=row['company_code'],session_date=row['session_date'],
                instrument_code=row['instrument_code'],action_code=row['corporate_action_code'],kind=kind,
                source_id=row['source_id'],source_row=row['source_row'],source_url=row['source_url'],
                cash_per_quoted_unit='',payment_date='',share_multiplier='',subscription_price='',
                gross_cash_per_quoted_unit='',net_cash_per_quoted_unit='',cash_basis='NOT_SELECTED',
                record_date='',quoted_nominal_unit_try='',withholding_pct='',dividend_source_id='',
                dividend_source_url='',dividend_source_sha256='',dividend_available_at='',installment='',
                status='EVENT_TERMS_MISSING')
            reviewed=dividends.get((row['company_code'],row['session_date'])) if kind=='CASH_DIVIDEND' else None
            if reviewed:
                if row['instrument_code']!=reviewed.security_code+'.E':
                    raise ValueError('Dividend share class and daily instrument disagree')
                event.update(gross_cash_per_quoted_unit=reviewed.gross_per_unit,
                    net_cash_per_quoted_unit=reviewed.net_per_unit,payment_date=reviewed.payment_date,
                    record_date=reviewed.record_date,quoted_nominal_unit_try=reviewed.quoted_nominal_unit_try,
                    withholding_pct=reviewed.withholding_pct,dividend_source_id=reviewed.source_id,
                    dividend_source_url=reviewed.source_url,dividend_source_sha256=reviewed.source_sha256,
                    dividend_available_at=reviewed.available_at,installment=reviewed.installment,
                    status='VERIFIED_KAP_SCHEDULE')
                if effective_basis(row)=='RAW_TRADED':
                    event.update(cash_per_quoted_unit=dividend_cash_per_unit(reviewed,policy,price_basis=effective_basis(row)),
                                 cash_basis=policy.dividend_basis)
            events.append(event)
    timeline=read(project/'outputs/kap_capital_evidence/capital_timeline.csv')
    capital=[dict(r,portfolio_treatment='UNREVIEWED_DO_NOT_INFER_HOLDER_SHARE_CHANGE') for r in timeline
             if r['kind']=='COMPLETED_ISSUE' and str(start)<=r['effective_date']<=str(end)]
    scores=json.loads((project/'outputs/research_balanced_scores_20261108/summary.json').read_text(encoding='utf-8'))
    cuts=scores['months'];entries=[];exposure=[]
    for i,month in enumerate(cuts):
        cutoff=date.fromisoformat(month['as_of'][:10])
        day=expected_sessions(cutoff+timedelta(days=1),min(CALENDAR_END,cutoff+timedelta(days=7)))[0]
        entries.append(dict(as_of=month['as_of'],next_session=day,
            status='ENTRY_OHLC_PRESENT' if all(keyed.get((c,str(day))) and not price_issues(keyed[c,str(day)][0]) for c in month['selected']) else 'BEYOND_DATA_END' if day>end else 'ENTRY_INPUT_INVALID',
            selected='|'.join(month['selected']),research_only=scores['research_only']))
        if day>end: continue
        nextcut=date.fromisoformat(cuts[i+1]['as_of'][:10]) if i+1<len(cuts) else end
        nextsessions=expected_sessions(nextcut+timedelta(days=1),min(CALENDAR_END,nextcut+timedelta(days=7)))
        exitday=min(nextsessions[0],end)
        for event in events:
            if event['company_code'] in month['selected'] and holding_event_eligible(day,date.fromisoformat(event['session_date']),exitday):
                exposure.append(dict(as_of=month['as_of'],entry_session=day,exit_or_terminal_session=exitday,
                                     **event))
    company_summary=[]
    for company in companies:
        selected=[r for r in rows if r['company_code']==company]
        company_summary.append(dict(company_code=company,price_rows=len(selected),
            expected_sessions=len(sessions),missing_sessions=sum(not keyed.get((company,str(d))) for d in sessions),
            price_issues=sum(r['company_code']==company for r in issues),
            dividend_flags=sum(r['company_code']==company and r['kind']=='CASH_DIVIDEND' for r in events),
            bonus_flags=sum(r['company_code']==company and r['kind']=='BONUS_ISSUE' for r in events),
            selected_holding_events=sum(r['company_code']==company for r in exposure),
            selected_holding_unresolved_events=sum(r['company_code']==company and r['status']!='VERIFIED_KAP_SCHEDULE' for r in exposure),
            unknown_adjustment_rows=sum(effective_basis(r)=='UNKNOWN' for r in selected),
            source_reported_unknown_adjustment_rows=sum(r['price_adjustment']=='UNKNOWN' for r in selected),
            capital_events_needing_treatment=sum(r['company_code']==company for r in capital),
            readiness='BLOCKED_ACTION_COVERAGE_AND_HISTORY' if basis_ready else 'BLOCKED_UNREVIEWED_PRICE_BASIS_AND_ACTION_COVERAGE'))
    db=dict(status='NOT_REQUESTED')
    if with_database:
        from sqlalchemy import select,text
        from src.database import engine
        from src.datastore_models import DataStoreDailyPrice
        try:
            with engine.connect() as connection:
                connection.execute(text('SET TRANSACTION READ ONLY'))
                connection.execute(text('SET LOCAL statement_timeout = 15000'))
                stored=connection.execute(select(DataStoreDailyPrice.record_data)).scalars().all()
                connection.rollback()
            disk={(r['source_id'],r['instrument_code'],r['session_date']):r for r in rows}
            mismatches=0
            for record in stored:
                key=(record['source_id'],record['instrument_code'],record['session_date'])
                counterpart=disk.pop(key,None)
                if counterpart is None or any(normalized(record.get(k))!=v for k,v in counterpart.items()): mismatches+=1
            db=dict(status='MATCH' if not mismatches and not disk else 'MISMATCH',rows=len(stored),
                    row_mismatches=mismatches,missing_rows=len(disk))
        except Exception as error:
            db=dict(status='UNAVAILABLE',error_type=type(error).__name__)
    summary=dict(audit_date='2026-11-12',start=str(start),end=str(end),companies=len(companies),
        expected_sessions=len(sessions),observed_sessions=len({r['session_date'] for r in rows}),
        price_rows=len(rows),price_issue_rows=len(issues),source_count=len(source_checks),
        sources_hash_match=all(r['hash_matches'] for r in source_checks),source_row_mismatches=len(source_mismatches),
        duplicate_keys=sum(len(v)>1 for v in keyed.values()),database=db,
        adjustment_statuses=dict(Counter(r['price_adjustment'] for r in rows)),
        effective_adjustment_statuses=dict(Counter(effective_basis(r) for r in rows)),
        price_basis_review_status='VERIFIED_RAW_TRADED' if basis_ready and not source_mismatches and not issues else 'BLOCKED',
        verification_statuses=dict(Counter(r['verification_status'] for r in rows)),
        missing_availability_rows=sum(not r['available_at'] for r in rows),
        missing_previous_close=[dict(company_code=r['company_code'],session_date=r['session_date']) for r in rows if not r['previous_close']],
        corporate_action_flags=dict(Counter(e['kind'] for e in events)),
        verified_dividend_schedules=sum(e['status']=='VERIFIED_KAP_SCHEDULE' for e in events),
        missing_event_terms=sum(e['status']!='VERIFIED_KAP_SCHEDULE' for e in events),
        capital_events_needing_treatment=len(capital),selected_holding_events=len(exposure),
        selected_holding_event_gaps=sum(e['status']!='VERIFIED_KAP_SCHEDULE' for e in exposure),
        cash_policy='KAP_REPORTED_'+policy.dividend_basis+'_PRIMARY_GROSS_COMPARISON',
        portfolio_policy_version=policy.version,
        dividend_receivable_recognition='EX_DATE_POSITION_BEFORE_OPEN',
        dividend_cash_recognition='PAYMENT_DATE_END_OF_DAY',
        dividend_reinvestment='NEXT_REBALANCE_STRICTLY_AFTER_PAYMENT_DATE',
        portfolio_cash_calculated=False,
        entry_statuses=dict(Counter(r['status'] for r in entries)),
        secondary_close_comparison=dict(compared=len(rows)-secondary_missing,missing=secondary_missing,
                                        differences=secondary_differences,relative_tolerance='0.00000001'),
        returns_ready=False,historical_validated=False,
        blockers=([] if basis_ready and not source_mismatches and not issues else ['PRICE_ADJUSTMENT_UNREVIEWED'])+['ACTION_TERMS_AND_COMPLETENESS_UNREVIEWED',
                  'SIGNAL_SOURCE_HISTORICAL_AVAILABILITY_UNVERIFIED','TERMINAL_SIGNAL_HAS_NO_EXECUTION_BAR'],
        notes=['Opening price is the first traded price, not a guaranteed auction fill.',
               'Blank action flags do not certify an independently complete corporate-action ledger.',
               'Corporate-action effective date does not establish cash payment date.',
               'Last signal is terminal within this archive; future prices are not fabricated.'])
    outputs=[('company_readiness.csv',company_summary,list(company_summary[0])),
             ('price_basis.csv',[dict(company_code=r['company_code'],session_date=r['session_date'],
                 instrument_code=r['instrument_code'],source_id=r['source_id'],source_row=r['source_row'],
                 source_reported_basis=r['price_adjustment'],effective_ohlc_basis=effective_basis(r)) for r in rows],
                 ['company_code','session_date','instrument_code','source_id','source_row','source_reported_basis','effective_ohlc_basis']),
             ('price_issues.csv',issues,['company_code','session_date','issue']),
             ('corporate_actions.csv',events,list(events[0]) if events else ['company_code','session_date','kind','status']),
             ('corporate_action_gaps.csv',[e for e in events if e['status']!='VERIFIED_KAP_SCHEDULE'],list(events[0]) if events else ['company_code','session_date','kind','status']),
             ('capital_event_review.csv',capital,list(capital[0]) if capital else ['company_code','effective_date','portfolio_treatment']),
             ('rebalance_inputs.csv',entries,list(entries[0])),
             ('selected_holding_events.csv',exposure,list(exposure[0]) if exposure else ['as_of','company_code','session_date']),
             ('selected_holding_event_gaps.csv',[e for e in exposure if e['status']!='VERIFIED_KAP_SCHEDULE'],list(exposure[0]) if exposure else ['as_of','company_code','session_date']),
             ('source_integrity.csv',source_checks,list(source_checks[0])),
             ('source_row_mismatches.csv',source_mismatches,['company_code','session_date'])]
    for name,records,fields in outputs: write(name,records,fields)
    summary['input_sha256']={str(p.relative_to(project)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (
        dataset/'manifest.json',dataset/'datastore_daily_prices.csv',
        project/'outputs/kap_capital_evidence/capital_timeline.csv',
        project/'outputs/research_balanced_scores_20261108/summary.json',
        project/'config/datastore_ticker_history.toml',DEFAULT_POLICY)}
    if DIVIDEND_REVIEWS.exists():
        summary['input_sha256'][str(DIVIDEND_REVIEWS.relative_to(project))]=hashlib.sha256(DIVIDEND_REVIEWS.read_bytes()).hexdigest()
    basis_review=project/'config/price_basis_reviews.json'
    if basis_review.exists():
        summary['input_sha256'][str(basis_review.relative_to(project))]=hashlib.sha256(basis_review.read_bytes()).hexdigest()
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='input_sha256'},ensure_ascii=False))


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser(description='Piyasa verisi ve portföy girdileri denetimi')
    parser.add_argument('--portfolio-readiness',action='store_true')
    parser.add_argument('--dataset',type=Path,default=Path('outputs/datastore_identity_complete_20261108'))
    parser.add_argument('--output',type=Path)
    parser.add_argument('--with-database',action='store_true',help='PostgreSQL ile salt okunur karşılaştırma')
    args=parser.parse_args()
    if args.portfolio_readiness:
        audit_portfolio_inputs(args.dataset,args.output or Path('outputs/portfolio_data_review_20261112'),
                               with_database=args.with_database)
    else:
        audit(Path("outputs/market_data"),Path("outputs/BIST30_KAP_2025-10-23_asof_2026-10-23"),
              args.output or Path("outputs/market_validation"))

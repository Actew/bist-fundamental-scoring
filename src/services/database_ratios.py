"""Database-backed ratios with an explicit source-snapshot research mode."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from src.file_io import data_path
from src.database import get_session_factory
from src.providers.database_ratios import DatabaseRatioInputs, filter_database_ratio_inputs, load_database_ratio_inputs, normalize_stored_items
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import MetricIssue, MetricSnapshot, MetricValue, build_metric_snapshot
from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch

VALUATION_RATIOS = {"PRICE_TO_EARNINGS": "pe", "PRICE_TO_BOOK": "pb", "DIVIDEND_YIELD": "dividend_yield_pct"}
SOURCE_METRICS = {"MARKET_CAP": "market_cap_try", "NET_INCOME_TTM": "net_income_ttm_try",
                  "OWNER_EQUITY": "equity_try", "NET_CASH_DIVIDEND": "net_cash_dividend_try"}


def load_local_ratio_inputs(*, kap_dataset, datastore_dataset, company_codes, additional_kap_datasets=()):
    """Read archived sources into the same DTO used by the read-only DB engine.

    Reparse and compare DataStore rows, retain unknown availability, and reject
    financial precision loss. No database connection, persistence or promotion.
    """
    from datetime import timezone
    from src.datastore_models import DataStoreDailyPrice, DataStoreMonthlyValuation
    from src.file_io import read_csv
    from src.normalization.financial_items import DEFAULT_MAPPING_PATH, FinancialItemMapper
    from src.providers.kap_dataset import load_financial_reports
    from src.services.import_datastore import DAILY_COLUMNS, MONTHLY_COLUMNS, import_datastore_sources
    from src.services.persist_datastore import _json_value
    import hashlib
    root=data_path(datastore_dataset)
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    paths=defaultdict(list)
    for source in manifest['sources']:
        path=(root/source['archived_path']).resolve()
        if (not path.is_relative_to(root) or source['kind'] not in {'monthly_valuations','daily_prices'}
            or hashlib.sha256(path.read_bytes()).hexdigest()!=source['source_id']
            or source['source_id']!=source['source_sha256']):
            raise ValueError('Archived DataStore source identity/integrity mismatch')
        paths[source['kind']].append(path)
    def day(name):
        return date.fromisoformat(manifest[name]) if manifest.get(name) else None
    parsed=import_datastore_sources(valuation_paths=paths['monthly_valuations'],price_paths=paths['daily_prices'],
        company_codes=manifest.get('company_codes'),price_start=day('price_start'),price_end=day('price_end'),
        valuation_start=day('valuation_start'),valuation_end=day('valuation_end'))
    for filename,records,columns in [('monthly_valuations.csv',parsed.monthly_valuations,MONTHLY_COLUMNS),
                                    ('datastore_daily_prices.csv',parsed.daily_prices,DAILY_COLUMNS)]:
        def cell(value):
            if value is None:return ''
            return value.isoformat() if isinstance(value,(date,datetime)) else str(value)
        expected=[{key:cell(row.get(key,'')) for key in columns} for row in records]
        stored=read_csv(root/filename)
        if expected!=stored:
            raise ValueError('Staged DataStore rows differ from archived sources: '+filename)
    def models(model,records):
        return tuple(model(**{key:row[key] for key in model.__table__.columns.keys() if key!='record_data'},
                           record_data=json.loads(json.dumps(row,default=_json_value))) for row in records)
    mapper=FinancialItemMapper.from_csv()
    reports=[];changed=0;seen={}
    financial_reports=[]
    for dataset in (kap_dataset,*additional_kap_datasets):
        if dataset in additional_kap_datasets:
            financial_root=data_path(dataset)
            receipt_path=financial_root/'collection_receipt.json'
            if receipt_path.exists():
                receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
                if hashlib.sha256((financial_root/'manifest.csv').read_bytes()).hexdigest()!=receipt['manifest_sha256']:
                    raise ValueError('Additional KAP manifest hash mismatch')
                for name,expected_hash in receipt['source_file_sha256'].items():
                    path=(financial_root/name).resolve()
                    if not path.is_relative_to(financial_root) or hashlib.sha256(path.read_bytes()).hexdigest()!=expected_hash:
                        raise ValueError('Additional KAP source hash/path mismatch')
        financial_reports.extend(load_financial_reports(dataset))
    for report in financial_reports:
        if report.company_ticker not in company_codes:continue
        key=report.source_name,report.source_report_id
        if key in seen:
            if seen[key]!=report:
                raise ValueError('Conflicting archived financial report version')
            continue
        seen[key]=report
        items=[]
        for item in report.items:
            amounts={}
            for field in ('value','comparative_value'):
                value=getattr(item,field)
                fixed=value.quantize(Decimal('0.0001')) if value is not None else None
                if fixed!=value:raise ValueError('Archived financial precision exceeds stored DB precision')
                amounts[field]=fixed
            items.append(replace(item,**amounts))
        normalized=normalize_stored_items(items,mapper)
        changed+=sum(a.item_code!=b.item_code for a,b in zip(items,normalized))
        reports.append(replace(report,items=normalized,published_at=report.published_at.astimezone(timezone.utc),
                               available_at=report.available_at.astimezone(timezone.utc)))
    # Validate the entire staged archive first, then select. Missing members stay
    # missing; expanding a requested universe never invents or imports extra rows.
    return DatabaseRatioInputs(tuple(reports),models(DataStoreMonthlyValuation,
        [r for r in parsed.monthly_valuations if r['company_code'] in company_codes]),
        models(DataStoreDailyPrice,[r for r in parsed.daily_prices if r['company_code'] in company_codes]),
        changed,hashlib.sha256(DEFAULT_MAPPING_PATH.read_bytes()).hexdigest())


def universe_input_coverage(data, *, sectors, settings):
    """Inventory loading gaps only; presence does not certify ratio validity."""
    from calendar import monthrange
    from src.market_sessions import expected_sessions
    from src.providers.kap_capital import ISTANBUL
    cutoff=datetime.combine(settings.end,datetime.max.time(),tzinfo=ISTANBUL)
    sessions=set(expected_sessions(settings.start,settings.end))
    month=settings.start.replace(day=1)
    first=month.fromordinal(month.toordinal()-1).replace(day=1)
    snapshots=[]
    while first<=settings.end:
        last=first.replace(day=monthrange(first.year,first.month)[1])
        if last<settings.end:snapshots.append(last)
        first=date(first.year+first.month//12,first.month%12+1,1)
    rows=[]
    from src.services.point_in_time import known_reports_as_of, report_known_at
    for code in sectors.company_codes:
        reports=known_reports_as_of((r for r in data.reports if r.company_ticker==code),cutoff)
        days={r.session_date for r in data.prices if r.company_code==code}
        valuations={r.snapshot_date for r in data.valuations if r.company_code==code}
        missing_prices=sorted(sessions-days)
        missing_valuations=sorted(set(snapshots)-valuations)
        missing_financial_cutoffs=[stamp.date() for stamp in settings.cutoffs()
            if not any(report_known_at(r)<=stamp and r.period_end<=stamp.date() for r in reports)]
        reasons=[]
        if not reports:reasons.append('NO_FINANCIAL_REPORTS')
        elif missing_financial_cutoffs:reasons.append('MISSING_FINANCIAL_SELECTION_CUTOFFS')
        if missing_prices:reasons.append('MISSING_DAILY_PRICES')
        if missing_valuations:reasons.append('MISSING_MONTHLY_VALUATIONS')
        rows.append(dict(company_code=code,profile=sectors.profile_for_company(code,settings.end).code,
            financial_report_count=len(reports),financial_period_count=len({r.period_end for r in reports}),
            financial_periods='|'.join(str(d) for d in sorted({r.period_end for r in reports})),
            missing_financial_cutoffs='|'.join(map(str,missing_financial_cutoffs)),
            latest_financial_period=str(max((r.period_end for r in reports),default='')),
            daily_price_count=len(days & sessions),expected_daily_price_count=len(sessions),
            missing_daily_dates='|'.join(map(str,missing_prices)),
            monthly_valuation_count=len(valuations & set(snapshots)),expected_monthly_valuation_count=len(snapshots),
            missing_valuation_dates='|'.join(map(str,missing_valuations)),
            input_presence_complete=not reasons,missing_inputs='|'.join(reasons)))
    return tuple(rows)


def _latest(rows, day_key):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row.company_code].append(row)
    selected = {}
    for code, candidates in grouped.items():
        day = max(getattr(row, day_key) for row in candidates)
        latest = [row for row in candidates if getattr(row, day_key) == day]
        if len(latest) != 1:
            raise ValueError(f"Ambiguous source versions for {code} on {day}")
        selected[code] = latest[0]
    return selected


def _source_snapshot(row, *, as_of, mode, sectors):
    classification = sectors.classification_for(row.company_code, as_of)
    profile = sectors.profile_for_company(row.company_code, as_of)
    source_id = f"BIST_DATASTORE:{row.source_id}:{row.record_data['source_row']}"
    flags = ("DATASTORE_SOURCE_REPORTED", "SECURITY_LEVEL_VALUATION", "FINANCIAL_SCOPE_UNKNOWN")
    if row.available_at is None:
        flags += ("HISTORICAL_AVAILABILITY_UNKNOWN",)
    metrics, issues = {}, {}
    for code, column in SOURCE_METRICS.items():
        value = getattr(row, column)
        if mode == "historical":
            issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT,
                "DataStore kaydı tarihsel kullanılabilirlik ve finansal kapsam onayı taşımıyor",
                flags=flags, source_ids=(source_id,))
        elif value is None:
            issues[code] = MetricIssue(code, RatioStatus.MISSING_INPUT,
                f"DataStore alanı boş: {column}", flags=flags, source_ids=(source_id,))
        else:
            metrics[code] = MetricValue(code, value, row.record_data["currency"], row.snapshot_date,
                row.available_at, (source_id,), f"datastore_security_snapshot:{row.snapshot_date}", flags=flags)
    return MetricSnapshot(row.company_code, as_of, classification.sector_group, profile.code,
        report_period_end=None, report_available_at=None, is_consolidated=None,
        metrics=metrics, issues=issues, flags=flags)


@dataclass(frozen=True)
class DatabaseRatioBatch:
    batch: RawRatioBatch
    mode: str
    context: tuple[dict, ...]
    comparisons: tuple[dict, ...]
    financial_report_count: int
    normalized_item_count: int = 0
    mapping_sha256: str = ""
    metric_inputs: tuple[dict, ...] = ()

    def write(self, output_directory):
        root = Path(output_directory)
        root.mkdir(parents=True, exist_ok=False)
        self.batch.write_csv(root / "raw_ratios.csv")
        for name, rows in (("data_context", self.context), ("source_comparisons", self.comparisons)):
            with (root / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ["company_code"])
                writer.writeheader()
                writer.writerows(rows)
        summary = {"mode": self.mode, "as_of": self.batch.as_of.isoformat(),
            "companies": len(self.batch.company_codes), "ratio_results": len(self.batch.results),
            "status_counts": dict(self.batch.status_counts), "financial_reports_loaded": self.financial_report_count,
            "normalized_financial_item_codes": self.normalized_item_count,
            "financial_item_mapping_sha256": self.mapping_sha256,
            "comparison_counts": dict(Counter(row["comparison_status"] for row in self.comparisons)),
            "notes": ["RESEARCH_ONLY values cannot enter the existing score engine as OK results.",
                "Monthly values retain snapshot dates; daily prices do not manufacture market cap or adjusted prices."]}
        (root / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return root


def calculate_database_ratios(*, as_of: datetime, company_codes=None, mode="historical",
                              valuation_date: date | None = None, session_factory=None,
                              max_report_age_days=200, sector_catalog=None, database_inputs=None,
                              audit_company_codes=()) -> DatabaseRatioBatch:
    if mode not in {"historical", "research"} or as_of.tzinfo is None:
        raise ValueError("Explicit historical/research mode and timezone-aware as_of required")
    as_of = as_of.astimezone(ZoneInfo("Europe/Istanbul"))
    sectors = sector_catalog or load_sector_catalog()
    codes = tuple(code.strip().upper() for code in (sectors.company_codes if company_codes is None else company_codes))
    if not codes or len(codes) != len(set(codes)) or set(codes) - set(sectors.company_codes):
        raise ValueError("Unique companies from the fixed universe required")
    audited=set(audit_company_codes)
    if audited-set(codes):
        raise ValueError('Audited companies must be in the selected ratio universe')
    if database_inputs is None:
        if session_factory is None:
            session_factory = get_session_factory()
        with session_factory() as session:
            data = load_database_ratio_inputs(session, company_codes=codes, as_of=as_of, valuation_date=valuation_date)
    else:
        data = filter_database_ratio_inputs(database_inputs, company_codes=codes, as_of=as_of, valuation_date=valuation_date)
    valuations, prices = _latest(data.valuations, "snapshot_date"), _latest(data.prices, "session_date")
    reports = defaultdict(list)
    for report in data.reports:
        reports[report.company_ticker].append(report)
    engine = RawRatioEngine(sectors)
    results, contexts, comparisons, metric_inputs = [], [], [], []
    for code in codes:
        valuation, price = valuations.get(code), prices.get(code)
        financial = build_metric_snapshot(reports[code], company_code=code, as_of=as_of,
            sector_catalog=sectors, max_report_age_days=max_report_age_days)
        if price is not None:
            # A close alone does not establish issuer/class share quantities or adjustment type.
            issues = dict(financial.issues)
            for metric in ("MARKET_CAP", "ENTERPRISE_VALUE"):
                if metric not in financial.metrics:
                    issues[metric] = MetricIssue(metric, RatioStatus.UNVERIFIED_INPUT,
                        "Günlük fiyat mevcut; doğrulanmış pay adedi ve fiyat düzeltme türü eksik",
                        source_ids=(f"BIST_DATASTORE:{price.source_id}",))
            financial = replace(financial, issues=issues)
        calculated = {result.ratio_code: result for result in engine.calculate_all(financial)}
        valuation_snapshot = None
        if valuation is not None:
            snapshot = _source_snapshot(valuation, as_of=as_of, mode=mode, sectors=sectors)
            valuation_snapshot = snapshot
            for ratio in VALUATION_RATIOS:
                result = engine.calculate(snapshot, ratio)
                if mode == "research" and result.status is RatioStatus.OK:
                    result = replace(result, status=RatioStatus.RESEARCH_ONLY,
                        reason="Kaynak kesiti tutarlarından hesaplandı; tarihsel seçim onayı değildir")
                calculated[ratio] = result
                reported = getattr(valuation, VALUATION_RATIOS[ratio])
                reference = reported / 100 if ratio == "DIVIDEND_YIELD" and reported is not None else reported
                difference = abs(result.value - reference) if result.value is not None and reference is not None else None
                tolerance = Decimal("0.00000001") + (abs(reference) * Decimal("0.0000000001") if reference is not None else 0)
                check = ("MATCH" if difference <= tolerance else "MISMATCH") if difference is not None else (
                    "SOURCE_NOT_NUMERIC" if reported is None else "NOT_CALCULATED")
                comparisons.append(dict(company_code=code, ratio_code=ratio, snapshot_date=valuation.snapshot_date,
                    instrument_code=valuation.instrument_code, calculated=result.value, source_reported=reported,
                    source_in_result_unit=reference, result_unit=result.unit,
                    absolute_difference=difference, tolerance=tolerance, comparison_status=check,
                    calculation_status=result.status.value, source_id=valuation.source_id))
        results.extend(calculated.values())
        if code in audited:
            for ratio_code,result in calculated.items():
                snapshot = valuation_snapshot if valuation_snapshot is not None and ratio_code in VALUATION_RATIOS else financial
                for input_code in sectors.ratio_catalog.ratios[ratio_code].inputs:
                    metric,issue=snapshot.metric(input_code),snapshot.issue(input_code)
                    applicable=result.status is not RatioStatus.NOT_APPLICABLE
                    status=('NOT_APPLICABLE' if not applicable else 'AVAILABLE' if metric is not None
                            else issue.status.value if issue is not None else 'MISSING_INPUT')
                    metric_inputs.append(dict(as_of=as_of.isoformat(),company_code=code,ratio_code=ratio_code,
                        ratio_status=result.status.value,ratio_calculated=result.is_calculated,
                        ratio_reason=result.reason,profile_code=result.profile_code,applicable=applicable,
                        input_code=input_code,input_status=status,value=metric.value if metric else None,
                        currency=metric.currency if metric else None,metric_basis=metric.basis if metric else '',
                        metric_period_end=metric.period_end if metric else None,
                        metric_available_at=metric.available_at if metric else None,
                        input_reason=issue.reason if issue else '',
                        source_ids_json=json.dumps(metric.source_ids if metric else issue.source_ids if issue else (),ensure_ascii=False),
                        flags_json=json.dumps(metric.flags if metric else issue.flags if issue else (),ensure_ascii=False),
                        report_period_end=financial.report_period_end,report_available_at=financial.report_available_at,
                        consolidation_scope='consolidated' if financial.is_consolidated else 'solo' if financial.is_consolidated is False else '',
                        input_family='market_or_valuation' if input_code in {'MARKET_CAP','ENTERPRISE_VALUE','NET_CASH_DIVIDEND'} else 'financial'))
        # Price and monthly snapshot dates are deliberately distinct in the output.
        change = (Decimal(100) * (price.close / price.previous_close - 1)
                  if price is not None and price.close is not None and price.previous_close is not None
                  and price.close > 0 and price.previous_close > 0 else None)
        contexts.append(dict(company_code=code, valuation_date=valuation.snapshot_date if valuation else None,
            valuation_source=valuation.source_id if valuation else None,
            valuation_instrument=valuation.instrument_code if valuation else None,
            valuation_available_at=valuation.available_at if valuation else None,
            price_date=price.session_date if price else None, price_instrument=price.instrument_code if price else None,
            price_source=price.source_id if price else None, source_close=price.close if price else None,
            price_adjustment=price.price_adjustment if price else None,
            source_previous_close_change_pct=change,
            price_available_at=price.available_at if price else None,
            price_change_usage="SOURCE_REPORTED_DIAGNOSTIC_NOT_TOTAL_RETURN"))
    return DatabaseRatioBatch(RawRatioBatch(as_of, codes, tuple(results)), mode, tuple(contexts),
                              tuple(comparisons), len(data.reports), data.normalized_item_count, data.mapping_sha256,
                              tuple(metric_inputs))


def summarize_monthly_metric_inputs(rows):
    """Company-month gaps distinguish missing evidence from inapplicability."""
    grouped=defaultdict(list)
    for row in rows:
        grouped[row['as_of'],row['company_code']].append(row)
    result=[]
    for (stamp,code),items in sorted(grouped.items()):
        ratios={r['ratio_code']:r for r in items}
        missing=[r for r in items if r['applicable'] and r['input_status']!='AVAILABLE']
        result.append(dict(as_of=stamp,company_code=code,profile_code=items[0]['profile_code'],
            report_period_end=items[0]['report_period_end'],report_available_at=items[0]['report_available_at'],
            consolidation_scope=items[0]['consolidation_scope'],
            calculated_ratio_count=sum(r['ratio_calculated'] for r in ratios.values()),
            applicable_ratio_count=sum(r['applicable'] for r in ratios.values()),
            calculated_ratios='|'.join(sorted(k for k,r in ratios.items() if r['ratio_calculated'])),
            missing_financial_inputs='|'.join(sorted({r['input_code'] for r in missing if r['input_family']=='financial'})),
            missing_market_inputs='|'.join(sorted({r['input_code'] for r in missing if r['input_family']=='market_or_valuation'})),
            blocked_statuses='|'.join(sorted({r['input_status'] for r in missing})),
            ratio_status_counts=json.dumps(dict(Counter(r['ratio_status'] for r in ratios.values())),ensure_ascii=False)))
    return tuple(result)

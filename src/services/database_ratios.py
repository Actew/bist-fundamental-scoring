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

from src.database import SessionLocal
from src.providers.database_ratios import filter_database_ratio_inputs, load_database_ratio_inputs
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import MetricIssue, MetricSnapshot, MetricValue, build_metric_snapshot
from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch

VALUATION_RATIOS = {"PRICE_TO_EARNINGS": "pe", "PRICE_TO_BOOK": "pb", "DIVIDEND_YIELD": "dividend_yield_pct"}
SOURCE_METRICS = {"MARKET_CAP": "market_cap_try", "NET_INCOME_TTM": "net_income_ttm_try",
                  "OWNER_EQUITY": "equity_try", "NET_CASH_DIVIDEND": "net_cash_dividend_try"}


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
                              valuation_date: date | None = None, session_factory=SessionLocal,
                              max_report_age_days=200, sector_catalog=None, database_inputs=None) -> DatabaseRatioBatch:
    if mode not in {"historical", "research"} or as_of.tzinfo is None:
        raise ValueError("Explicit historical/research mode and timezone-aware as_of required")
    as_of = as_of.astimezone(ZoneInfo("Europe/Istanbul"))
    sectors = sector_catalog or load_sector_catalog()
    codes = tuple(code.strip().upper() for code in (sectors.company_codes if company_codes is None else company_codes))
    if not codes or len(codes) != len(set(codes)) or set(codes) - set(sectors.company_codes):
        raise ValueError("Unique companies from the fixed universe required")
    if database_inputs is None:
        with session_factory() as session:
            data = load_database_ratio_inputs(session, company_codes=codes, as_of=as_of, valuation_date=valuation_date)
    else:
        data = filter_database_ratio_inputs(database_inputs, company_codes=codes, as_of=as_of, valuation_date=valuation_date)
    valuations, prices = _latest(data.valuations, "snapshot_date"), _latest(data.prices, "session_date")
    reports = defaultdict(list)
    for report in data.reports:
        reports[report.company_ticker].append(report)
    engine = RawRatioEngine(sectors)
    results, contexts, comparisons = [], [], []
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
        if valuation is not None:
            snapshot = _source_snapshot(valuation, as_of=as_of, mode=mode, sectors=sectors)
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
                              tuple(comparisons), len(data.reports), data.normalized_item_count, data.mapping_sha256)

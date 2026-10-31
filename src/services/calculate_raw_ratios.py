from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Iterable, Mapping

from src.providers.data import FinancialReportData
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import MarketDataPoint, build_metric_snapshot
from src.ratios.issuer_market import IssuerMarketDataPoint
from src.ratios.results import RatioResult
from src.sectors import SectorCatalog, load_sector_catalog


CSV_COLUMNS = (
    "company_code",
    "ratio_code",
    "as_of",
    "status",
    "value",
    "unit",
    "sector_group",
    "profile_code",
    "reason",
    "report_period_end",
    "report_available_at",
    "consolidation_scope",
    "inputs_json",
    "input_bases_json",
    "input_currencies_json",
    "source_ids_json",
    "flags_json",
    "period_basis",
    "catalog_version",
)


@dataclass(frozen=True)
class RawRatioBatch:
    as_of: datetime
    company_codes: tuple[str, ...]
    results: tuple[RatioResult, ...]

    @property
    def status_counts(self) -> Mapping[str, int]:
        return MappingProxyType(
            dict(Counter(result.status.value for result in self.results))
        )

    @property
    def calculated_count(self) -> int:
        return sum(result.is_calculated for result in self.results)

    def write_csv(self, output_path: str | Path) -> Path:
        """Sonuçları Decimal değerlerini yuvarlamadan UTF-8 CSV'ye yazar."""
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(_csv_record(result) for result in self.results)
        return target


def calculate_raw_ratio_universe(
    reports: Iterable[FinancialReportData],
    *,
    as_of: datetime,
    company_codes: Iterable[str] | None = None,
    market_data_by_company: Mapping[str, MarketDataPoint | IssuerMarketDataPoint] | None = None,
    comparable_lag_metrics_by_company: Mapping[
        str,
        Mapping[str, Decimal | int | str],
    ]
    | None = None,
    sector_catalog: SectorCatalog | None = None,
    max_report_age_days: int | None = 200,
    max_market_age_days: int = 7,
) -> RawRatioBatch:
    """Sabit evren için point-in-time metrikleri ve 12 ham rasyoyu hesaplar."""
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")
    sectors = sector_catalog or load_sector_catalog()
    engine = RawRatioEngine(sectors)

    selected_companies = tuple(
        ticker.strip().upper()
        for ticker in (
            sectors.company_codes if company_codes is None else company_codes
        )
    )
    if not selected_companies or any(not ticker for ticker in selected_companies):
        raise ValueError("En az bir geçerli şirket kodu gerekli")
    if len(set(selected_companies)) != len(selected_companies):
        raise ValueError("Şirket listesi mükerrer kod içeremez")

    reports_by_company: defaultdict[str, list[FinancialReportData]] = defaultdict(list)
    for report in reports:
        reports_by_company[report.company_ticker.strip().upper()].append(report)

    market_lookup = {
        ticker.strip().upper(): point
        for ticker, point in (market_data_by_company or {}).items()
    }
    comparable_lookup = {
        ticker.strip().upper(): metrics
        for ticker, metrics in (comparable_lag_metrics_by_company or {}).items()
    }

    results: list[RatioResult] = []
    for ticker in selected_companies:
        snapshot = build_metric_snapshot(
            reports_by_company.get(ticker, ()),
            company_code=ticker,
            as_of=as_of,
            market_data=market_lookup.get(ticker),
            comparable_lag_metrics=comparable_lookup.get(ticker),
            sector_catalog=sectors,
            max_report_age_days=max_report_age_days,
            max_market_age_days=max_market_age_days,
        )
        results.extend(engine.calculate_all(snapshot))

    return RawRatioBatch(
        as_of=as_of,
        company_codes=selected_companies,
        results=tuple(results),
    )


def _decimal_text(value: Decimal | None) -> str:
    return "" if value is None else format(value, "f")


def _json_mapping(values: Mapping[str, object]) -> str:
    serializable = {
        key: _decimal_text(value) if isinstance(value, Decimal) else value
        for key, value in values.items()
    }
    return json.dumps(
        serializable,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _csv_record(result: RatioResult) -> dict[str, str]:
    if result.is_consolidated is True:
        scope = "consolidated"
    elif result.is_consolidated is False:
        scope = "solo"
    else:
        scope = ""
    return {
        "company_code": result.company_code,
        "ratio_code": result.ratio_code,
        "as_of": result.as_of.isoformat(),
        "status": result.status.value,
        "value": _decimal_text(result.value),
        "unit": result.unit,
        "sector_group": result.sector_group,
        "profile_code": result.profile_code,
        "reason": result.reason,
        "period_basis": result.period_basis,
        "catalog_version": result.catalog_version,
        "report_period_end": (
            result.report_period_end.isoformat()
            if result.report_period_end is not None
            else ""
        ),
        "report_available_at": (
            result.report_available_at.isoformat()
            if result.report_available_at is not None
            else ""
        ),
        "consolidation_scope": scope,
        "inputs_json": _json_mapping(result.inputs),
        "input_bases_json": _json_mapping(result.input_bases),
        "input_currencies_json": _json_mapping(result.input_currencies),
        "source_ids_json": json.dumps(
            result.source_report_ids,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "flags_json": json.dumps(
            result.flags,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    }

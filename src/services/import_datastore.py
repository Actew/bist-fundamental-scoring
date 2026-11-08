"""Reproducible local DataStore staging, without updating scores or PostgreSQL."""
from __future__ import annotations

import csv
import hashlib
import json
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable

from src.providers.datastore import (
    DAILY_FIELDS, MONTHLY_FIELDS, DataStoreValidationError, read_daily_prices, read_monthly_valuations,
)
from src.providers.datastore_identity import DEFAULT_TICKER_HISTORY, load_datastore_ticker_history


COMMON_COLUMNS = ["source_id", "source_row", "source_name", "source_url", "verification_status",
                  "published_at", "available_at"]
MONTHLY_COLUMNS = COMMON_COLUMNS + ["snapshot_date", "company_code", "instrument_code", "company_name",
    "currency", "source_unit_multiplier", "statement_scope", "financial_period_end", "raw_fields_json",
    *MONTHLY_FIELDS, "missing_fields_json", "identity_mapping_json"]
DAILY_COLUMNS = COMMON_COLUMNS + ["session_date", "company_code", "instrument_code", "company_name",
    "currency", "price_adjustment", "corporate_action_code", "suspended_code", "raw_fields_json",
    *DAILY_FIELDS, "quality_flags_json", "identity_mapping_json"]


@dataclass(frozen=True)
class DataStoreDataset:
    monthly_valuations: tuple[dict, ...]
    daily_prices: tuple[dict, ...]
    manifest: dict

    def write(self, output_directory: str | Path) -> Path:
        """Publish a new complete directory only; existing datasets stay intact."""
        root = Path(output_directory).resolve()
        if root.exists():
            raise FileExistsError(f"Use a new output directory: {root}")
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="datastore-", dir=root.parent) as temp:
            staging = Path(temp) / "dataset"
            sources = staging / "sources"
            sources.mkdir(parents=True)
            for source in self.manifest["sources"]:
                content = Path(source["source_path"]).read_bytes()
                if hashlib.sha256(content).hexdigest() != source["source_sha256"]:
                    raise DataStoreValidationError("Input changed after parsing")
                (staging / source["archived_path"]).write_bytes(content)
            for name, records in (("monthly_valuations", self.monthly_valuations),
                                  ("datastore_daily_prices", self.daily_prices)):
                # Empty datasets still have a useful schema for consumers.
                fields = MONTHLY_COLUMNS if name == "monthly_valuations" else DAILY_COLUMNS
                with (staging / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=fields)
                    writer.writeheader()
                    writer.writerows(records)
            (staging / "manifest.json").write_text(
                json.dumps(self.manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            staging.rename(root)
        return root


def import_datastore_sources(
    *, valuation_paths: Iterable[str | Path] = (), price_paths: Iterable[str | Path] = (),
    company_codes: Iterable[str] | None = None,
    price_start: date | None = None, price_end: date | None = None,
    valuation_start: date | None = None, valuation_end: date | None = None,
    ticker_history_path: str | Path = DEFAULT_TICKER_HISTORY,
) -> DataStoreDataset:
    if price_start and price_end and price_start > price_end:
        raise DataStoreValidationError("price_start must not follow price_end")
    if valuation_start and valuation_end and valuation_start > valuation_end:
        raise DataStoreValidationError("valuation_start must not follow valuation_end")
    ticker_history = load_datastore_ticker_history(ticker_history_path)
    wanted = None if company_codes is None else set(company_codes)
    if wanted is not None and (not wanted or any(not code.strip() for code in wanted)):
        raise DataStoreValidationError("Company universe must not be empty")
    monthly, daily, sources = [], [], []
    seen_sources, keys = set(), set()
    for kind, paths, reader in (
        ("monthly_valuations", valuation_paths, read_monthly_valuations),
        ("daily_prices", price_paths, read_daily_prices),
    ):
        for path in sorted({Path(value).resolve() for value in paths}):
            source = reader(path)
            identity = kind, source.metadata["source_id"]
            if identity in seen_sources:
                continue  # Identical copies of the same file import once.
            seen_sources.add(identity)
            date_column = "snapshot_date" if kind == "monthly_valuations" else "session_date"
            start, end = (valuation_start, valuation_end) if kind == "monthly_valuations" else (price_start, price_end)
            within_dates = [record for record in source.records if (
                (start is None or record[date_column] >= start)
                and (end is None or record[date_column] <= end)
            )]
            within_dates = [ticker_history.apply(record, record[date_column]) for record in within_dates]
            retained = [record for record in within_dates
                        if wanted is None or record["company_code"] in wanted]
            for record in retained:
                key = kind, record[date_column], record["company_code"]
                if key in keys:
                    raise DataStoreValidationError(f"Overlapping source records: {key}")
                keys.add(key)
            target = monthly if kind == "monthly_valuations" else daily
            target.extend(retained)
            counts = Counter(record["company_code"] for record in retained)
            observed = sorted({record[date_column].isoformat() for record in within_dates})
            present = {record["company_code"] for record in within_dates}
            coverage = [{"date": day,
                         "missing_company_codes": sorted(wanted - {
                             record["company_code"] for record in retained
                             if record[date_column].isoformat() == day
                         })} for day in observed] if wanted is not None else []
            sources.append({**source.metadata,
                "archived_path": "sources/" + source.metadata["source_id"] + path.suffix.lower(),
                "retained_records": len(retained), "rows_by_company": dict(sorted(counts.items())),
                "records_outside_price_dates": len(source.records) - len(within_dates) if kind == "daily_prices" else 0,
                "records_outside_valuation_dates": len(source.records) - len(within_dates) if kind == "monthly_valuations" else 0,
                "records_outside_universe": len(within_dates) - len(retained),
                "missing_company_codes": sorted(wanted - present) if wanted is not None else [],
                "coverage_by_observed_date": coverage,
                "quality_flagged_records": sum(record.get("quality_flags_json", "[]") != "[]"
                                               for record in retained),
                "identity_mapped_records": sum("identity_mapping_json" in record for record in retained),
            })
    if not sources:
        raise DataStoreValidationError("At least one source file is required")
    monthly.sort(key=lambda record: (record["snapshot_date"], record["company_code"]))
    daily.sort(key=lambda record: (record["session_date"], record["company_code"]))
    manifest = {
        "schema_version": "1.1.0", "imported_at": datetime.now(timezone.utc).isoformat(),
        "ticker_identity_policy": {"version": ticker_history.version, "sha256": ticker_history.policy_sha256},
        "verification_status": "SOURCE_REPORTED", "historical_availability": "UNKNOWN",
        "company_codes": sorted(wanted) if wanted is not None else None,
        "price_start": price_start.isoformat() if price_start else None,
        "price_end": price_end.isoformat() if price_end else None,
        "valuation_start": valuation_start.isoformat() if valuation_start else None,
        "valuation_end": valuation_end.isoformat() if valuation_end else None,
        "monthly_rows": len(monthly), "daily_rows": len(daily), "sources": sources,
        "notes": ["Availability is not inferred from source dates or import time.",
                  "Price adjustment type is unknown; no adjusted prices are manufactured.",
                  "Only effective, official-source-backed ticker aliases are applied; original instrument codes remain intact.",
                  "Coverage uses observed source dates, not an official exchange calendar.",
                  "Financial scores and verified market input registries are unchanged."],
    }
    return DataStoreDataset(tuple(monthly), tuple(daily), manifest)

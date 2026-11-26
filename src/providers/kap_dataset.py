from __future__ import annotations

import csv
import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Mapping

import pandas as pd

from src.file_io import data_path
from src.normalization.financial_items import FinancialItemMapper, normalize_item_name
from src.normalization.numbers import parse_financial_number
from src.providers.data import FinancialItemData, FinancialReportData
from src.providers.supplemental_financials import DEFAULT_REVIEWS as DEFAULT_SUPPLEMENTAL_REVIEWS, load_supplemental_reports
from src.company_data_rules import fiscal_period


REQUIRED_MANIFEST_COLUMNS: tuple[str, ...] = (
    "company_code",
    "company_name",
    "financial_period",
    "period_end",
    "report_publication_datetime",
    "statement_type",
    "consolidation_scope",
    "version",
    "correction_status",
    "kap_disclosure_index",
    "source_url",
    "csv_file",
    "presentation_currency_unit",
    "download_status",
)
VALID_PERIODS = frozenset({"Q1", "H1", "Q3", "FY"})
VALID_STATEMENT_TYPES = frozenset({"balance_sheet", "income_statement", "cash_flow"})
VALID_CONSOLIDATION_SCOPES = frozenset({"consolidated", "solo"})
_CURRENCY_CODES = {"TL": "TRY", "TRY": "TRY", "USD": "USD", "EUR": "EUR"}


@dataclass(frozen=True)
class KapManifestRecord:
    company_code: str
    company_name: str
    year: int
    period: str
    period_end: date
    published_at: datetime
    statement_type: str
    is_consolidated: bool
    version: int
    correction_status: str
    source_report_id: str
    source_url: str | None
    csv_path: Path
    currency: str
    unit_multiplier: int
    download_status: str


def validate_manifest_columns(manifest: pd.DataFrame) -> None:
    """Manifestin sonraki adımlar için gerekli kolonlara sahip olduğunu doğrula."""
    missing_columns = sorted(set(REQUIRED_MANIFEST_COLUMNS) - set(manifest.columns))
    if missing_columns:
        missing_text = ", ".join(missing_columns)
        raise ValueError(f"manifest.csv eksik kolonlar içeriyor: {missing_text}")


def load_manifest(dataset_root: str | Path) -> pd.DataFrame:
    """Veri seti kökündeki manifest.csv dosyasını ham metin değerleriyle oku."""
    manifest_path = data_path(dataset_root) / "manifest.csv"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"KAP manifesti bulunamadı: {manifest_path}")

    manifest = pd.read_csv(
        manifest_path,
        encoding="utf-8-sig",
        dtype=str,
        keep_default_na=False,
    )
    validate_manifest_columns(manifest)
    return manifest


def parse_currency_unit(value: str) -> tuple[str, int]:
    """Örneğin ``1.000 TL`` ifadesini ``("TRY", 1000)`` biçimine dönüştür."""
    parts = value.strip().upper().split()
    if not parts:
        raise ValueError("presentation_currency_unit boş olamaz")

    source_currency = parts[-1]
    try:
        currency = _CURRENCY_CODES[source_currency]
    except KeyError as error:
        raise ValueError(f"Desteklenmeyen para birimi: {source_currency!r}") from error

    if len(parts) == 1:
        return currency, 1
    if len(parts) != 2:
        raise ValueError(f"Geçersiz presentation_currency_unit: {value!r}")

    multiplier_decimal = parse_financial_number(parts[0])
    if multiplier_decimal is None or multiplier_decimal <= 0:
        raise ValueError(f"Geçersiz birim çarpanı: {value!r}")
    if multiplier_decimal != multiplier_decimal.to_integral_value():
        raise ValueError(f"Birim çarpanı tam sayı olmalı: {value!r}")
    return currency, int(multiplier_decimal)


def parse_manifest_record(
    row: Mapping[str, str],
    dataset_root: str | Path,
) -> KapManifestRecord:
    """Tek manifest satırını doğrulanmış ve güçlü tipli bir kayda dönüştür."""
    financial_period = row["financial_period"].strip()
    try:
        year_text, period = financial_period.rsplit("-", maxsplit=1)
        year = int(year_text)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Geçersiz financial_period: {financial_period!r}") from error

    period = period.upper()
    if period not in VALID_PERIODS:
        raise ValueError(f"Desteklenmeyen finansal dönem: {period!r}")

    statement_type = row["statement_type"].strip().lower()
    if statement_type not in VALID_STATEMENT_TYPES:
        raise ValueError(f"Desteklenmeyen statement_type: {statement_type!r}")

    consolidation_scope = row["consolidation_scope"].strip().lower()
    if consolidation_scope not in VALID_CONSOLIDATION_SCOPES:
        raise ValueError(f"Geçersiz consolidation_scope: {consolidation_scope!r}")

    try:
        period_end = date.fromisoformat(row["period_end"].strip())
    except ValueError as error:
        raise ValueError(f"Geçersiz period_end: {row['period_end']!r}") from error
    try:
        published_at = datetime.fromisoformat(row["report_publication_datetime"].strip())
    except ValueError as error:
        raise ValueError(
            f"Geçersiz report_publication_datetime: {row['report_publication_datetime']!r}"
        ) from error
    if published_at.tzinfo is None:
        raise ValueError("report_publication_datetime saat dilimi içermeli")

    try:
        version = int(row["version"].strip())
    except ValueError as error:
        raise ValueError(f"Geçersiz version: {row['version']!r}") from error
    if version <= 0:
        raise ValueError("version pozitif olmalı")

    dataset_root_path = data_path(dataset_root)
    csv_path = (dataset_root_path / row["csv_file"].strip()).resolve()
    try:
        csv_path.relative_to(dataset_root_path)
    except ValueError as error:
        raise ValueError(f"CSV yolu veri setinin dışına çıkıyor: {csv_path}") from error

    currency, unit_multiplier = parse_currency_unit(row["presentation_currency_unit"])
    source_url = row["source_url"].strip() or None
    return KapManifestRecord(
        company_code=row["company_code"].strip().upper(),
        company_name=row["company_name"].strip(),
        year=year,
        period=period,
        period_end=period_end,
        published_at=published_at,
        statement_type=statement_type,
        is_consolidated=consolidation_scope == "consolidated",
        version=version,
        correction_status=row["correction_status"].strip(),
        source_report_id=row["kap_disclosure_index"].strip(),
        source_url=source_url,
        csv_path=csv_path,
        currency=currency,
        unit_multiplier=unit_multiplier,
        download_status=row["download_status"].strip().lower(),
    )


def iter_manifest_records(
    dataset_root: str | Path,
    *,
    downloaded_only: bool = True,
) -> Iterable[KapManifestRecord]:
    """Manifest satırlarını tipli kayıtlara dönüştürerek sırayla üret."""
    manifest = load_manifest(dataset_root)
    for row in manifest.to_dict(orient="records"):
        if downloaded_only and row["download_status"].strip().lower() != "downloaded":
            continue
        if downloaded_only and not row["csv_file"].strip():
            continue
        yield parse_manifest_record(row, dataset_root)


def _current_value_column(rows: list[list[str]], statement_type: str) -> int:
    """KAP HTML tablosundaki cari dönem değer sütununun konumunu belirle."""
    if statement_type == "balance_sheet":
        header_text = [normalize_item_name(cell) for row in rows[:3] for cell in row]
        if header_text.count("toplam") >= 2 and "tp" in header_text and "yp" in header_text:
            return 5
    return 3


def load_statement_items(
    record: KapManifestRecord,
    mapper: FinancialItemMapper,
) -> tuple[FinancialItemData, ...]:
    """Bir KAP tablo CSV'sinden cari dönem finansal kalemlerini yükle."""
    if not record.csv_path.is_file():
        raise FileNotFoundError(f"Finansal tablo CSV dosyası bulunamadı: {record.csv_path}")

    with record.csv_path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))

    value_column = _current_value_column(rows, record.statement_type)
    comparison = _comparison_periods(rows, record, value_column)
    items: list[FinancialItemData] = []
    used_codes: defaultdict[str, int] = defaultdict(int)
    for row_number, row in enumerate(rows, start=1):
        if len(row) <= max(1, value_column):
            continue
        item_name = row[1].strip()
        raw_value = row[value_column].strip()
        if not item_name or not raw_value:
            continue

        try:
            value = parse_financial_number(raw_value)
        except ValueError as error:
            if row_number <= 3:
                continue
            raise ValueError(
                f"{record.csv_path} dosyasında {row_number}. satırın cari dönem değeri geçersiz: "
                f"{raw_value!r}"
            ) from error
        if value is None:
            continue

        mapped_code = mapper.standard_code(record.statement_type, item_name)
        normalized_name = normalize_item_name(item_name)
        raw_digest = hashlib.sha1(normalized_name.encode("utf-8")).hexdigest()[:16]
        base_code = mapped_code or f"RAW_{record.statement_type.upper()}_{raw_digest}"
        used_codes[base_code] += 1
        occurrence = used_codes[base_code]
        item_code = base_code if occurrence == 1 else f"{base_code}__{occurrence}"
        comparative_value = None
        if comparison is not None and len(row) > value_column + 1:
            try:
                comparative_value = parse_financial_number(row[value_column + 1].strip())
            except ValueError as error:
                raise ValueError(f"{record.csv_path}:{row_number}: karşılaştırmalı değer geçersiz") from error
        items.append(
            FinancialItemData(
                statement_type=record.statement_type,
                item_code=item_code,
                item_name=item_name,
                value=value,
                period_start=comparison[0] if comparison else None,
                period_end=record.period_end if comparison else None,
                comparative_value=comparative_value,
                comparative_period_start=comparison[1] if comparison else None,
                comparative_period_end=comparison[2] if comparison else None,
                comparative_basis=("same_filing_reported_balance" if record.statement_type == "balance_sheet"
                                   else "same_filing_reported_comparative") if comparison else "",
                comparative_source_column=value_column + 1 if comparison else None,
            )
        )
    return tuple(items)


def _comparison_periods(
    rows: list[list[str]], record: KapManifestRecord, value_column: int,
) -> tuple[date | None, date | None, date] | None:
    # Validate explicit balance dates or complete cumulative flow ranges.
    # Quarter-only income/cash-flow columns are never used.
    if record.statement_type not in VALID_STATEMENT_TYPES or value_column != 3:
        return None
    if not rows or len(rows[0]) < 3:
        return None
    header = rows[0]
    if "cari donem" not in normalize_item_name(header[1]) or "onceki donem" not in normalize_item_name(header[2]):
        return None
    def dates(cell: str) -> list[date]:
        return [date(int(y), int(m), int(d)) for d, m, y in re.findall(r"(\d{2})\.(\d{2})\.(\d{4})", cell)]
    try:
        current, prior = dates(header[1]), dates(header[2])
    except ValueError:
        return None
    if record.statement_type == "balance_sheet":
        if len(current) != 1 or len(prior) != 1 or current[0] != record.period_end:
            return None
        # A year-end comparative is not a previous-year same-quarter balance.
        valid_prior = {fiscal_period(record.company_code,record.year-1,'FY').end,
                       record.period_end.replace(year=record.year - 1)}
        return (None, None, prior[0]) if prior[0] in valid_prior else None
    if len(current) != 2 or len(prior) != 2:
        return None
    if current != [fiscal_period(record.company_code,record.year,record.period).start, record.period_end]:
        return None
    if prior[0] != fiscal_period(record.company_code,record.year-1,record.period).start:
        return None
    if prior[1] != fiscal_period(record.company_code,record.year-1,record.period).end:
        return None
    return current[0], prior[0], prior[1]


def load_financial_reports(
    dataset_root: str | Path,
    *,
    mapping_path: str | Path | None = None,
    supplemental_reviews_path: str | Path | None = DEFAULT_SUPPLEMENTAL_REVIEWS,
) -> tuple[FinancialReportData, ...]:
    """Load the manifest plus explicitly reviewed supplements into one model."""
    mapper = (
        FinancialItemMapper.from_csv(mapping_path)
        if mapping_path
        else FinancialItemMapper.from_csv()
    )
    groups: defaultdict[tuple[object, ...], list[KapManifestRecord]] = defaultdict(list)
    for record in iter_manifest_records(dataset_root):
        key = (
            record.company_code,
            record.year,
            record.period,
            record.period_end,
            record.published_at,
            record.is_consolidated,
            record.version,
            record.source_report_id,
            record.source_url,
            record.currency,
            record.unit_multiplier,
            record.correction_status,
        )
        groups[key].append(record)

    reports: list[FinancialReportData] = []
    for records in groups.values():
        first = records[0]
        items = tuple(
            item
            for record in sorted(records, key=lambda value: value.statement_type)
            for item in load_statement_items(record, mapper)
        )
        reports.append(
            FinancialReportData(
                company_ticker=first.company_code,
                year=first.year,
                period=first.period,
                period_end=first.period_end,
                version=first.version,
                published_at=first.published_at,
                available_at=first.published_at,
                is_consolidated=first.is_consolidated,
                currency=first.currency,
                unit_multiplier=first.unit_multiplier,
                source_name="KAP",
                source_report_id=first.source_report_id,
                source_url=first.source_url,
                items=items,
                correction_status=first.correction_status,
            )
        )

    if supplemental_reviews_path is not None:
        reports.extend(load_supplemental_reports(reports, reviews_path=supplemental_reviews_path))
    reports.sort(
        key=lambda report: (
            report.company_ticker,
            report.period_end,
            report.published_at,
            report.is_consolidated,
            report.version,
        )
    )
    return tuple(reports)

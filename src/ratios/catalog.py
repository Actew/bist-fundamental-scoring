from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_SOURCES_PATH = PROJECT_ROOT / "config" / "data_sources.toml"
DEFAULT_METRICS_PATH = PROJECT_ROOT / "config" / "metric_definitions.toml"
DEFAULT_RATIOS_PATH = PROJECT_ROOT / "config" / "ratio_definitions.toml"

ALLOWED_METRIC_KINDS = {"reported", "derived", "market"}
ALLOWED_DIRECTIONS = {
    "higher_is_better",
    "higher_is_better_with_cap",
    "lower_is_better",
    "lower_is_better_contextual",
}


class CatalogValidationError(ValueError):
    """Metrik veya rasyo kataloğu yapısal olarak geçersiz olduğunda yükseltilir."""


@dataclass(frozen=True)
class DataSourceDefinition:
    id: str
    name_tr: str
    status: str
    authority: str
    point_in_time_field: str
    fields: tuple[str, ...]
    notes: tuple[str, ...]
    official_references: tuple[str, ...]


@dataclass(frozen=True)
class MetricDefinition:
    code: str
    name_tr: str
    kind: str
    source: str
    period_basis: str
    unit: str
    standard_item_codes: tuple[str, ...]
    formula: str
    availability: str
    notes: tuple[str, ...]


@dataclass(frozen=True)
class RatioDefinition:
    code: str
    name_tr: str
    short_name: str
    category: str
    formula: str
    inputs: tuple[str, ...]
    period_basis: str
    unit: str
    score_direction: str
    availability: str
    applicable_sector_groups: tuple[str, ...]
    excluded_sector_groups: tuple[str, ...]
    invalid_when: tuple[str, ...]
    sector_notes: tuple[str, ...]


@dataclass(frozen=True)
class RatioCatalog:
    version: str
    expected_ratio_count: int
    sector_groups: tuple[str, ...]
    methodology: Mapping[str, str]
    official_references: tuple[str, ...]
    data_sources: Mapping[str, DataSourceDefinition]
    metrics: Mapping[str, MetricDefinition]
    ratios: Mapping[str, RatioDefinition]

    def required_sources_for_ratio(self, ratio_code: str) -> frozenset[str]:
        try:
            ratio = self.ratios[ratio_code]
        except KeyError as error:
            raise KeyError(f"Bilinmeyen rasyo kodu: {ratio_code}") from error
        return frozenset(self.metrics[input_code].source for input_code in ratio.inputs)


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Katalog dosyası bulunamadı: {path}")
    with path.open("rb") as file:
        return tomllib.load(file)


def _required_string(row: Mapping[str, Any], field: str, context: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CatalogValidationError(f"{context}: {field} boş veya metin değil")
    return value.strip()


def _string_tuple(row: Mapping[str, Any], field: str, context: str) -> tuple[str, ...]:
    value = row.get(field)
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise CatalogValidationError(f"{context}: {field} metin listesi olmalı")
    return tuple(item.strip() for item in value)


def _table_list(payload: Mapping[str, Any], field: str, context: str) -> list[dict[str, Any]]:
    value = payload.get(field)
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise CatalogValidationError(f"{context}: {field} tablo listesi olmalı")
    return value


def _validate_schema_version(payload: Mapping[str, Any], path: Path) -> None:
    if payload.get("schema_version") != 1:
        raise CatalogValidationError(f"{path}: desteklenmeyen schema_version")


def _load_data_sources(path: Path) -> dict[str, DataSourceDefinition]:
    payload = _load_toml(path)
    _validate_schema_version(payload, path)
    definitions: dict[str, DataSourceDefinition] = {}
    for index, row in enumerate(_table_list(payload, "sources", str(path)), start=1):
        context = f"{path}: sources[{index}]"
        source_id = _required_string(row, "id", context)
        if source_id in definitions:
            raise CatalogValidationError(f"{context}: mükerrer kaynak kodu {source_id}")
        definitions[source_id] = DataSourceDefinition(
            id=source_id,
            name_tr=_required_string(row, "name_tr", context),
            status=_required_string(row, "status", context),
            authority=_required_string(row, "authority", context),
            point_in_time_field=_required_string(row, "point_in_time_field", context),
            fields=_string_tuple(row, "fields", context),
            notes=_string_tuple(row, "notes", context),
            official_references=_string_tuple(row, "official_references", context),
        )
    if not definitions:
        raise CatalogValidationError(f"{path}: en az bir veri kaynağı tanımlanmalı")
    return definitions


def _load_metrics(
    path: Path,
    data_sources: Mapping[str, DataSourceDefinition],
) -> dict[str, MetricDefinition]:
    payload = _load_toml(path)
    _validate_schema_version(payload, path)
    definitions: dict[str, MetricDefinition] = {}
    for index, row in enumerate(_table_list(payload, "metrics", str(path)), start=1):
        context = f"{path}: metrics[{index}]"
        code = _required_string(row, "code", context)
        if code != code.upper():
            raise CatalogValidationError(f"{context}: metrik kodu büyük harf olmalı")
        if code in definitions:
            raise CatalogValidationError(f"{context}: mükerrer metrik kodu {code}")
        kind = _required_string(row, "kind", context)
        if kind not in ALLOWED_METRIC_KINDS:
            raise CatalogValidationError(f"{context}: geçersiz metrik türü {kind}")
        source = _required_string(row, "source", context)
        if source not in data_sources:
            raise CatalogValidationError(f"{context}: bilinmeyen veri kaynağı {source}")
        definitions[code] = MetricDefinition(
            code=code,
            name_tr=_required_string(row, "name_tr", context),
            kind=kind,
            source=source,
            period_basis=_required_string(row, "period_basis", context),
            unit=_required_string(row, "unit", context),
            standard_item_codes=_string_tuple(row, "standard_item_codes", context),
            formula=_required_string(row, "formula", context),
            availability=_required_string(row, "availability", context),
            notes=_string_tuple(row, "notes", context),
        )
    if not definitions:
        raise CatalogValidationError(f"{path}: en az bir metrik tanımlanmalı")
    return definitions


def _load_ratios(
    path: Path,
    metrics: Mapping[str, MetricDefinition],
) -> tuple[
    str,
    int,
    tuple[str, ...],
    dict[str, str],
    tuple[str, ...],
    dict[str, RatioDefinition],
]:
    payload = _load_toml(path)
    _validate_schema_version(payload, path)
    catalog = payload.get("catalog")
    methodology = payload.get("methodology")
    if not isinstance(catalog, dict) or not isinstance(methodology, dict):
        raise CatalogValidationError(f"{path}: catalog ve methodology tabloları zorunlu")

    version = _required_string(catalog, "version", f"{path}: catalog")
    expected_count = catalog.get("expected_ratio_count")
    if not isinstance(expected_count, int) or expected_count <= 0:
        raise CatalogValidationError(f"{path}: expected_ratio_count pozitif tam sayı olmalı")
    sector_groups = _string_tuple(catalog, "sector_groups", f"{path}: catalog")
    official_references = _string_tuple(
        catalog,
        "official_references",
        f"{path}: catalog",
    )

    normalized_methodology: dict[str, str] = {}
    for key, value in methodology.items():
        if not isinstance(key, str) or not isinstance(value, str) or not value.strip():
            raise CatalogValidationError(f"{path}: methodology yalnızca dolu metinler içermeli")
        normalized_methodology[key] = value.strip()

    definitions: dict[str, RatioDefinition] = {}
    known_sectors = set(sector_groups)
    for index, row in enumerate(_table_list(payload, "ratios", str(path)), start=1):
        context = f"{path}: ratios[{index}]"
        code = _required_string(row, "code", context)
        if code != code.upper():
            raise CatalogValidationError(f"{context}: rasyo kodu büyük harf olmalı")
        if code in definitions:
            raise CatalogValidationError(f"{context}: mükerrer rasyo kodu {code}")

        inputs = _string_tuple(row, "inputs", context)
        unknown_inputs = sorted(set(inputs) - set(metrics))
        if unknown_inputs:
            raise CatalogValidationError(
                f"{context}: bilinmeyen metrikler: {', '.join(unknown_inputs)}"
            )
        direction = _required_string(row, "score_direction", context)
        if direction not in ALLOWED_DIRECTIONS:
            raise CatalogValidationError(f"{context}: geçersiz skor yönü {direction}")
        applicable = _string_tuple(row, "applicable_sector_groups", context)
        excluded = _string_tuple(row, "excluded_sector_groups", context)
        unknown_sectors = (set(applicable) | set(excluded)) - known_sectors
        if unknown_sectors:
            raise CatalogValidationError(
                f"{context}: bilinmeyen sektör grupları: {', '.join(sorted(unknown_sectors))}"
            )
        overlap = set(applicable) & set(excluded)
        if overlap:
            raise CatalogValidationError(
                f"{context}: sektör hem uygulanabilir hem hariç: {', '.join(sorted(overlap))}"
            )

        definitions[code] = RatioDefinition(
            code=code,
            name_tr=_required_string(row, "name_tr", context),
            short_name=_required_string(row, "short_name", context),
            category=_required_string(row, "category", context),
            formula=_required_string(row, "formula", context),
            inputs=inputs,
            period_basis=_required_string(row, "period_basis", context),
            unit=_required_string(row, "unit", context),
            score_direction=direction,
            availability=_required_string(row, "availability", context),
            applicable_sector_groups=applicable,
            excluded_sector_groups=excluded,
            invalid_when=_string_tuple(row, "invalid_when", context),
            sector_notes=_string_tuple(row, "sector_notes", context),
        )

    if len(definitions) != expected_count:
        raise CatalogValidationError(
            f"{path}: {expected_count} rasyo bekleniyor, {len(definitions)} bulundu"
        )
    return (
        version,
        expected_count,
        sector_groups,
        normalized_methodology,
        official_references,
        definitions,
    )


def load_ratio_catalog(
    *,
    data_sources_path: str | Path = DEFAULT_DATA_SOURCES_PATH,
    metrics_path: str | Path = DEFAULT_METRICS_PATH,
    ratios_path: str | Path = DEFAULT_RATIOS_PATH,
) -> RatioCatalog:
    """Üç TOML dosyasını okuyup çapraz referansları doğrulanmış katalog döndürür."""
    sources = _load_data_sources(Path(data_sources_path))
    metrics = _load_metrics(Path(metrics_path), sources)
    (
        version,
        expected_count,
        sector_groups,
        methodology,
        official_references,
        ratios,
    ) = _load_ratios(Path(ratios_path), metrics)
    return RatioCatalog(
        version=version,
        expected_ratio_count=expected_count,
        sector_groups=sector_groups,
        methodology=methodology,
        official_references=official_references,
        data_sources=sources,
        metrics=metrics,
        ratios=ratios,
    )

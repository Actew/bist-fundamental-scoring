from __future__ import annotations

import csv
import hashlib
import json
import tomllib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Mapping

from src.ratios.catalog import RatioCatalog, load_ratio_catalog
from src.ratios.results import RatioStatus
from src.sectors.registry import (
    CompanyRegistry, DEFAULT_COMPANY_REGISTRY_PATH, load_company_registry,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COMPANY_SECTORS_PATH = PROJECT_ROOT / "config" / "company_sector_history.csv"
DEFAULT_SECTOR_PROFILES_PATH = PROJECT_ROOT / "config" / "sector_ratio_profiles.toml"
DEFAULT_ADDITIONAL_SECTORS_PATH = PROJECT_ROOT / "config" / "company_sector_extensions.csv"

REQUIRED_HISTORY_COLUMNS = frozenset(
    {
        "company_code",
        "company_name",
        "sector_group",
        "subsector",
        "valid_from",
        "valid_to",
        "classification_method",
        "source_name",
        "source_url",
        "notes",
    }
)


class SectorCatalogValidationError(ValueError):
    """Sektör tarihçesi veya profil kataloğu tutarsız olduğunda yükseltilir."""


@dataclass(frozen=True)
class CompanySectorRecord:
    company_code: str
    company_name: str
    sector_group: str
    subsector: str
    valid_from: date
    valid_to: date | None
    classification_method: str
    source_name: str
    source_url: str
    notes: str

    def is_effective_on(self, as_of: date) -> bool:
        """Tarih aralığını ``[valid_from, valid_to)`` olarak değerlendir."""
        return self.valid_from <= as_of and (
            self.valid_to is None or as_of < self.valid_to
        )


@dataclass(frozen=True)
class SectorRatioProfile:
    code: str
    name_tr: str
    sector_groups: tuple[str, ...]
    status: str
    statement_scope_policy: str
    peer_universe: str
    minimum_coverage: float
    enabled_ratios: tuple[str, ...]
    disabled_ratios: tuple[str, ...]
    caution_ratios: tuple[str, ...]
    replacement_ratios: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class RatioApplicability:
    ratio_code: str
    company_code: str
    sector_group: str
    profile_code: str
    status: RatioStatus
    caution: bool
    reason: str

    @property
    def applicable(self) -> bool:
        return self.status is RatioStatus.OK


@dataclass(frozen=True)
class SectorCatalog:
    version: str
    selection_universe: str
    minimum_coverage: float
    default_profile: str
    history_by_ticker: Mapping[str, tuple[CompanySectorRecord, ...]]
    profiles: Mapping[str, SectorRatioProfile]
    profile_by_sector_group: Mapping[str, SectorRatioProfile]
    ratio_catalog: RatioCatalog
    company_registry: CompanyRegistry | None = None
    universe_id: str | None = None
    selection_registry_sha256: str = ''
    selection_sector_history_sha256: str = ''

    @property
    def company_codes(self) -> tuple[str, ...]:
        return tuple(sorted(self.history_by_ticker))

    def classification_for(
        self,
        company_code: str,
        as_of: date | datetime,
    ) -> CompanySectorRecord:
        ticker = company_code.strip().upper()
        effective_date = as_of.date() if isinstance(as_of, datetime) else as_of
        try:
            records = self.history_by_ticker[ticker]
        except KeyError as error:
            raise KeyError(f"Sektör tarihçesinde şirket bulunamadı: {ticker}") from error

        matches = [record for record in records if record.is_effective_on(effective_date)]
        if not matches:
            raise KeyError(
                f"{ticker} için {effective_date.isoformat()} tarihinde geçerli sektör kaydı yok"
            )
        if len(matches) != 1:
            raise SectorCatalogValidationError(
                f"{ticker} için {effective_date.isoformat()} tarihinde birden fazla sektör kaydı var"
            )
        return matches[0]

    def latest_classification(self, company_code: str) -> CompanySectorRecord:
        ticker = company_code.strip().upper()
        try:
            records = self.history_by_ticker[ticker]
        except KeyError as error:
            raise KeyError(f"Sektör tarihçesinde şirket bulunamadı: {ticker}") from error
        open_records = [record for record in records if record.valid_to is None]
        if len(open_records) != 1:
            raise SectorCatalogValidationError(
                f"{ticker} için tam bir açık uçlu güncel sektör kaydı olmalı"
            )
        return open_records[0]

    def profile_for_sector(self, sector_group: str) -> SectorRatioProfile:
        try:
            return self.profile_by_sector_group[sector_group]
        except KeyError as error:
            raise KeyError(f"Sektör grubu için profil bulunamadı: {sector_group}") from error

    def profile_for_company(
        self,
        company_code: str,
        as_of: date | datetime,
    ) -> SectorRatioProfile:
        classification = self.classification_for(company_code, as_of)
        return self.profile_for_sector(classification.sector_group)

    def ratio_applicability(
        self,
        company_code: str,
        ratio_code: str,
        as_of: date | datetime,
    ) -> RatioApplicability:
        normalized_ratio = ratio_code.strip().upper()
        if normalized_ratio not in self.ratio_catalog.ratios:
            raise KeyError(f"Bilinmeyen rasyo kodu: {normalized_ratio}")

        classification = self.classification_for(company_code, as_of)
        profile = self.profile_for_sector(classification.sector_group)
        if normalized_ratio in profile.enabled_ratios:
            return RatioApplicability(
                ratio_code=normalized_ratio,
                company_code=classification.company_code,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                status=RatioStatus.OK,
                caution=normalized_ratio in profile.caution_ratios,
                reason=(
                    "Sektör profilinde uygulanabilir; ekonomik geçerlilik ve veri kontrolleri "
                    "ayrıca çalıştırılmalıdır."
                ),
            )
        return RatioApplicability(
            ratio_code=normalized_ratio,
            company_code=classification.company_code,
            sector_group=classification.sector_group,
            profile_code=profile.code,
            status=RatioStatus.NOT_APPLICABLE,
            caution=False,
            reason=f"{profile.name_tr} profilinde bu çekirdek rasyo uygulanmaz.",
        )

    def sector_counts(self, as_of: date | datetime) -> Mapping[str, int]:
        return dict(
            Counter(
                self.classification_for(ticker, as_of).sector_group
                for ticker in self.company_codes
            )
        )


def _required_string(row: Mapping[str, Any], field: str, context: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise SectorCatalogValidationError(f"{context}: {field} boş veya metin değil")
    return value.strip()


def _string_tuple(row: Mapping[str, Any], field: str, context: str) -> tuple[str, ...]:
    value = row.get(field)
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise SectorCatalogValidationError(f"{context}: {field} metin listesi olmalı")
    normalized = tuple(item.strip() for item in value)
    if len(set(normalized)) != len(normalized):
        raise SectorCatalogValidationError(f"{context}: {field} mükerrer değer içeriyor")
    return normalized


def _parse_iso_date(value: str, *, field: str, context: str) -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError as error:
        raise SectorCatalogValidationError(
            f"{context}: {field} ISO tarih olmalı: {value!r}"
        ) from error


def _load_profiles(
    path: Path,
    ratio_catalog: RatioCatalog,
) -> tuple[str, str, float, str, dict[str, SectorRatioProfile], dict[str, SectorRatioProfile], int]:
    if not path.is_file():
        raise FileNotFoundError(f"Sektör profil dosyası bulunamadı: {path}")
    with path.open("rb") as file:
        payload = tomllib.load(file)
    if payload.get("schema_version") != 1:
        raise SectorCatalogValidationError(f"{path}: desteklenmeyen schema_version")

    catalog = payload.get("catalog")
    rows = payload.get("profiles")
    if not isinstance(catalog, dict) or not isinstance(rows, list):
        raise SectorCatalogValidationError(f"{path}: catalog ve profiles zorunlu")
    if any(not isinstance(row, dict) for row in rows):
        raise SectorCatalogValidationError(f"{path}: profiles tablo listesi olmalı")

    version = _required_string(catalog, "version", f"{path}: catalog")
    selection_universe = _required_string(
        catalog, "selection_universe", f"{path}: catalog"
    )
    default_profile = _required_string(
        catalog, "default_profile", f"{path}: catalog"
    )
    minimum_coverage = catalog.get("minimum_coverage")
    if not isinstance(minimum_coverage, (int, float)) or not 0 < minimum_coverage <= 1:
        raise SectorCatalogValidationError(
            f"{path}: minimum_coverage 0 ile 1 arasında olmalı"
        )
    expected_profile_count = catalog.get("expected_profile_count")
    expected_company_count = catalog.get("expected_company_count")
    if not isinstance(expected_profile_count, int) or expected_profile_count <= 0:
        raise SectorCatalogValidationError(f"{path}: expected_profile_count geçersiz")
    if not isinstance(expected_company_count, int) or expected_company_count <= 0:
        raise SectorCatalogValidationError(f"{path}: expected_company_count geçersiz")
    if len(rows) != expected_profile_count:
        raise SectorCatalogValidationError(
            f"{path}: {expected_profile_count} profil bekleniyor, {len(rows)} bulundu"
        )

    ratio_codes = set(ratio_catalog.ratios)
    known_sector_groups = set(ratio_catalog.sector_groups)
    profiles: dict[str, SectorRatioProfile] = {}
    profile_by_sector: dict[str, SectorRatioProfile] = {}
    for index, row in enumerate(rows, start=1):
        context = f"{path}: profiles[{index}]"
        code = _required_string(row, "code", context)
        if code in profiles:
            raise SectorCatalogValidationError(f"{context}: mükerrer profil kodu {code}")
        sectors = _string_tuple(row, "sector_groups", context)
        unknown_sectors = set(sectors) - known_sector_groups
        if unknown_sectors:
            raise SectorCatalogValidationError(
                f"{context}: bilinmeyen sektör grupları: {', '.join(sorted(unknown_sectors))}"
            )
        enabled = _string_tuple(row, "enabled_ratios", context)
        disabled = _string_tuple(row, "disabled_ratios", context)
        caution = _string_tuple(row, "caution_ratios", context)
        overlap = set(enabled) & set(disabled)
        if overlap:
            raise SectorCatalogValidationError(
                f"{context}: rasyo hem açık hem kapalı: {', '.join(sorted(overlap))}"
            )
        covered = set(enabled) | set(disabled)
        if covered != ratio_codes:
            missing = sorted(ratio_codes - covered)
            unknown = sorted(covered - ratio_codes)
            details = []
            if missing:
                details.append("eksik=" + ",".join(missing))
            if unknown:
                details.append("bilinmeyen=" + ",".join(unknown))
            raise SectorCatalogValidationError(
                f"{context}: bütün çekirdek rasyolar sınıflandırılmalı ({'; '.join(details)})"
            )
        if not set(caution) <= set(enabled):
            raise SectorCatalogValidationError(
                f"{context}: caution_ratios yalnızca açık rasyolardan seçilebilir"
            )

        profile = SectorRatioProfile(
            code=code,
            name_tr=_required_string(row, "name_tr", context),
            sector_groups=sectors,
            status=_required_string(row, "status", context),
            statement_scope_policy=_required_string(
                row, "statement_scope_policy", context
            ),
            peer_universe=_required_string(row, "peer_universe", context),
            minimum_coverage=float(minimum_coverage),
            enabled_ratios=enabled,
            disabled_ratios=disabled,
            caution_ratios=caution,
            replacement_ratios=_string_tuple(row, "replacement_ratios", context),
            notes=_string_tuple(row, "notes", context),
        )
        profiles[code] = profile
        for sector in sectors:
            if sector in profile_by_sector:
                raise SectorCatalogValidationError(
                    f"{context}: {sector} için birden fazla profil tanımlı"
                )
            profile_by_sector[sector] = profile

    if default_profile not in profiles:
        raise SectorCatalogValidationError(
            f"{path}: default_profile bulunamadı: {default_profile}"
        )
    if set(profile_by_sector) != known_sector_groups:
        missing_sectors = sorted(known_sector_groups - set(profile_by_sector))
        raise SectorCatalogValidationError(
            f"{path}: profilsiz sektör grupları: {', '.join(missing_sectors)}"
        )

    for sector, profile in profile_by_sector.items():
        for ratio_code, ratio in ratio_catalog.ratios.items():
            expected_enabled = sector in ratio.applicable_sector_groups
            expected_disabled = sector in ratio.excluded_sector_groups
            profile_enabled = ratio_code in profile.enabled_ratios
            profile_disabled = ratio_code in profile.disabled_ratios
            if (
                expected_enabled != profile_enabled
                or expected_disabled != profile_disabled
            ):
                raise SectorCatalogValidationError(
                    f"{path}: {profile.code}/{ratio_code} profil ve rasyo kataloğunda tutarsız"
                )

    return (
        version,
        selection_universe,
        float(minimum_coverage),
        default_profile,
        profiles,
        profile_by_sector,
        expected_company_count,
    )


def _load_history(
    path: Path,
    profile_by_sector: Mapping[str, SectorRatioProfile],
    expected_company_count: int | None,
) -> dict[str, tuple[CompanySectorRecord, ...]]:
    if not path.is_file():
        raise FileNotFoundError(f"Şirket sektör tarihçesi bulunamadı: {path}")

    grouped: defaultdict[str, list[CompanySectorRecord]] = defaultdict(list)
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing_columns = REQUIRED_HISTORY_COLUMNS - set(reader.fieldnames or ())
        if missing_columns:
            raise SectorCatalogValidationError(
                f"{path}: eksik kolonlar: {', '.join(sorted(missing_columns))}"
            )
        for row_number, row in enumerate(reader, start=2):
            context = f"{path}:{row_number}"
            ticker = _required_string(row, "company_code", context).upper()
            sector_group = _required_string(row, "sector_group", context)
            if sector_group not in profile_by_sector:
                raise SectorCatalogValidationError(
                    f"{context}: profilsiz sektör grubu {sector_group}"
                )
            valid_from = _parse_iso_date(
                _required_string(row, "valid_from", context),
                field="valid_from",
                context=context,
            )
            valid_to_text = str(row.get("valid_to", "")).strip()
            valid_to = (
                _parse_iso_date(valid_to_text, field="valid_to", context=context)
                if valid_to_text
                else None
            )
            if valid_to is not None and valid_to <= valid_from:
                raise SectorCatalogValidationError(
                    f"{context}: valid_to valid_from tarihinden sonra olmalı"
                )
            source_url = _required_string(row, "source_url", context)
            if not source_url.startswith(("https://", "http://")):
                raise SectorCatalogValidationError(f"{context}: source_url geçersiz")
            record = CompanySectorRecord(
                company_code=ticker,
                company_name=_required_string(row, "company_name", context),
                sector_group=sector_group,
                subsector=_required_string(row, "subsector", context),
                valid_from=valid_from,
                valid_to=valid_to,
                classification_method=_required_string(
                    row, "classification_method", context
                ),
                source_name=_required_string(row, "source_name", context),
                source_url=source_url,
                notes=str(row.get("notes", "")).strip(),
            )
            grouped[ticker].append(record)

    if expected_company_count is not None and len(grouped) != expected_company_count:
        raise SectorCatalogValidationError(
            f"{path}: {expected_company_count} şirket bekleniyor, {len(grouped)} bulundu"
        )

    normalized: dict[str, tuple[CompanySectorRecord, ...]] = {}
    for ticker, records in grouped.items():
        ordered = sorted(records, key=lambda record: record.valid_from)
        for previous, current in zip(ordered, ordered[1:]):
            if previous.valid_to is None or previous.valid_to > current.valid_from:
                raise SectorCatalogValidationError(
                    f"{path}: {ticker} sektör tarih aralıkları çakışıyor"
                )
        if sum(record.valid_to is None for record in ordered) != 1:
            raise SectorCatalogValidationError(
                f"{path}: {ticker} için tam bir açık uçlu güncel kayıt olmalı"
            )
        normalized[ticker] = tuple(ordered)
    return normalized


def load_sector_catalog(
    *,
    company_sectors_path: str | Path = DEFAULT_COMPANY_SECTORS_PATH,
    sector_profiles_path: str | Path = DEFAULT_SECTOR_PROFILES_PATH,
    ratio_catalog: RatioCatalog | None = None,
    company_registry_path: str | Path = DEFAULT_COMPANY_REGISTRY_PATH,
    universe_id: str | None = None,
    company_codes: tuple[str, ...] | None = None,
    additional_company_sectors_path: str | Path | None = DEFAULT_ADDITIONAL_SECTORS_PATH,
) -> SectorCatalog:
    """Default selection stays fixed; registered additions require explicit selection."""
    if universe_id is not None and company_codes is not None:
        raise SectorCatalogValidationError('Choose an explicit universe or company list, not both')
    registry = load_company_registry(company_registry_path)
    ratios = ratio_catalog or load_ratio_catalog()
    (
        version,
        selection_universe,
        minimum_coverage,
        default_profile,
        profiles,
        profile_by_sector,
        expected_company_count,
    ) = _load_profiles(Path(sector_profiles_path), ratios)
    all_history = _load_history(
        Path(company_sectors_path),
        profile_by_sector,
        None,
    )
    if additional_company_sectors_path is not None:
        extra = _load_history(Path(additional_company_sectors_path), profile_by_sector, None)
        overlap = set(extra) & set(all_history)
        if overlap:
            raise SectorCatalogValidationError('Additional history must not override preserved companies: ' + ', '.join(sorted(overlap)))
        all_history.update(extra)
    unknown = set(all_history) - set(registry.companies)
    if unknown:
        raise SectorCatalogValidationError('Sector history contains unregistered companies: ' + ', '.join(sorted(unknown)))
    selected_universe = None
    if company_codes is None:
        selected_universe = registry.universe(universe_id)
        codes = registry.require_active(selected_universe.company_codes)
        if selected_universe.id == registry.default_universe and (
                len(codes) != expected_company_count or selected_universe.name != selection_universe):
            raise SectorCatalogValidationError('Default universe differs from the preserved sector profile contract')
        selection_universe = selected_universe.name
    else:
        codes = registry.require_active(company_codes)
        selection_universe = 'Explicit registered company selection'
    missing = set(codes) - set(all_history)
    if missing:
        raise SectorCatalogValidationError('Registered company needs reviewed sector history: ' + ', '.join(sorted(missing)))
    history = {code: all_history[code] for code in codes}
    return SectorCatalog(
        version=version,
        selection_universe=selection_universe,
        minimum_coverage=minimum_coverage,
        default_profile=default_profile,
        history_by_ticker=history,
        profiles=profiles,
        profile_by_sector_group=profile_by_sector,
        ratio_catalog=ratios,
        company_registry=registry,
        universe_id=selected_universe.id if selected_universe else None,
        selection_registry_sha256=registry.selection_fingerprint(codes,
            universe_id=selected_universe.id if selected_universe else None),
        selection_sector_history_sha256=hashlib.sha256(json.dumps(
            {code: [vars(row) for row in history[code]] for code in codes},
            sort_keys=True, ensure_ascii=False, default=str).encode('utf-8')).hexdigest(),
    )

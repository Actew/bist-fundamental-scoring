from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from types import MappingProxyType
from typing import Mapping


class RatioStatus(str, Enum):
    OK = "OK"
    RESEARCH_ONLY = "RESEARCH_ONLY"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    MISSING_INPUT = "MISSING_INPUT"
    UNVERIFIED_INPUT = "UNVERIFIED_INPUT"
    INVALID_DENOMINATOR = "INVALID_DENOMINATOR"
    STALE_DATA = "STALE_DATA"
    CURRENCY_MISMATCH = "CURRENCY_MISMATCH"
    SCOPE_MISMATCH = "SCOPE_MISMATCH"


@dataclass(frozen=True)
class RatioResult:
    company_code: str
    ratio_code: str
    as_of: datetime
    status: RatioStatus
    value: Decimal | None
    unit: str
    sector_group: str
    profile_code: str
    reason: str
    inputs: Mapping[str, Decimal] = field(default_factory=dict)
    input_bases: Mapping[str, str] = field(default_factory=dict)
    input_currencies: Mapping[str, str | None] = field(default_factory=dict)
    source_report_ids: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()
    report_period_end: date | None = None
    report_available_at: datetime | None = None
    is_consolidated: bool | None = None
    period_basis: str = ""
    catalog_version: str = ""

    def __post_init__(self) -> None:
        if self.as_of.tzinfo is None:
            raise ValueError("RatioResult as_of saat dilimi içermeli")
        if self.report_available_at is not None:
            if self.report_available_at.tzinfo is None:
                raise ValueError("report_available_at saat dilimi içermeli")
            if self.report_available_at > self.as_of:
                raise ValueError("Rasyo sonucu gelecekte yayımlanan raporu kullanamaz")
        normalized_company = self.company_code.strip().upper()
        normalized_ratio = self.ratio_code.strip().upper()
        if not normalized_company or not normalized_ratio:
            raise ValueError("Şirket ve rasyo kodları boş olamaz")
        object.__setattr__(self, "company_code", normalized_company)
        object.__setattr__(self, "ratio_code", normalized_ratio)
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(
            self,
            "input_bases",
            MappingProxyType(dict(self.input_bases)),
        )
        object.__setattr__(
            self,
            "input_currencies",
            MappingProxyType(dict(self.input_currencies)),
        )
        object.__setattr__(
            self,
            "source_report_ids",
            tuple(dict.fromkeys(self.source_report_ids)),
        )
        object.__setattr__(self, "flags", tuple(dict.fromkeys(self.flags)))
        if self.status in {RatioStatus.OK, RatioStatus.RESEARCH_ONLY} and self.value is None:
            raise ValueError("Hesaplanan rasyo sonucu değer içermeli")
        if self.status not in {RatioStatus.OK, RatioStatus.RESEARCH_ONLY} and self.value is not None:
            raise ValueError("Başarısız rasyo sonucu sayısal değer içeremez")
        if self.value is not None and (
            not isinstance(self.value, Decimal) or not self.value.is_finite()
        ):
            raise ValueError("Rasyo değeri sonlu bir Decimal olmalı")
        for code, value in self.inputs.items():
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError(f"{code} girdisi sonlu bir Decimal olmalı")
        unknown_basis = set(self.input_bases) - set(self.inputs)
        unknown_currency = set(self.input_currencies) - set(self.inputs)
        if unknown_basis or unknown_currency:
            raise ValueError("Girdi meta verileri mevcut rasyo girdileriyle eşleşmiyor")

    @property
    def is_calculated(self) -> bool:
        return self.status in {RatioStatus.OK, RatioStatus.RESEARCH_ONLY}

    def to_record(self) -> dict[str, object]:
        """Pandas DataFrame'e doğrudan verilebilen, ham değeri koruyan kayıt."""
        return {
            "company_code": self.company_code,
            "ratio_code": self.ratio_code,
            "as_of": self.as_of,
            "status": self.status.value,
            "value": self.value,
            "unit": self.unit,
            "sector_group": self.sector_group,
            "profile_code": self.profile_code,
            "reason": self.reason,
            "inputs": dict(self.inputs),
            "input_bases": dict(self.input_bases),
            "input_currencies": dict(self.input_currencies),
            "source_report_ids": self.source_report_ids,
            "flags": self.flags,
            "report_period_end": self.report_period_end,
            "report_available_at": self.report_available_at,
            "is_consolidated": self.is_consolidated,
            "period_basis": self.period_basis,
            "catalog_version": self.catalog_version,
        }

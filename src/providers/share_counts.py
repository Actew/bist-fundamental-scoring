from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Iterable, Protocol
from zoneinfo import ZoneInfo

import pandas as pd

from src.file_io import data_path
from src.providers.data import FinancialReportData


ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_SOURCE_URL = "https://github.com/saidsurucu/borsapy"


class ShareCountValidationError(ValueError):
    """Pay adedi geçmişi eksik veya tutarsız olduğunda."""


class TickerLike(Protocol):
    @property
    def splits(self) -> pd.DataFrame: ...

    @property
    def info(self) -> object: ...


@dataclass(frozen=True)
class ShareCountRecord:
    company_code: str
    effective_date: date
    available_at: datetime
    shares_outstanding: Decimal
    paid_in_capital: Decimal
    nominal_value: Decimal
    currency: str
    source_name: str
    source_id: str
    source_url: str
    fetched_at: datetime
    validation_status: str
    verification_source: str = ""
    share_class_verified: bool = False
    nominal_value_verified: bool = False
    verified_through: date | None = None
    # nominal_value is the nominal amount represented by ONE quoted price unit,
    # not necessarily the legal nominal value of one share (often 0.01 TRY).
    legal_share_nominal_value: Decimal | None = None
    quantity_basis: str = "UNSPECIFIED"
    valuation_scope: str = "UNSPECIFIED"

    def __post_init__(self) -> None:
        ticker = self.company_code.strip().upper()
        if not ticker:
            raise ShareCountValidationError("Şirket kodu boş olamaz")
        numeric_values = (
            self.shares_outstanding,
            self.paid_in_capital,
            self.nominal_value,
        )
        if any(not value.is_finite() or value <= 0 for value in numeric_values):
            raise ShareCountValidationError("Pay ve sermaye değerleri pozitif olmalı")
        expected_shares = self.paid_in_capital / self.nominal_value
        if self.shares_outstanding != expected_shares:
            raise ShareCountValidationError(
                "Pay adedi çıkarılmış sermaye / nominal değer ile uyuşmuyor"
            )
        if self.available_at.tzinfo is None or self.fetched_at.tzinfo is None:
            raise ShareCountValidationError(
                "available_at ve fetched_at saat dilimi içermeli"
            )
        if self.available_at.date() < self.effective_date:
            raise ShareCountValidationError(
                "Pay adedi bilinme zamanı geçerlilik tarihinden önce olamaz"
            )
        if len(self.currency.strip()) != 3:
            raise ShareCountValidationError("Para birimi üç harfli olmalı")
        if self.validation_status not in {
            "CURRENT_MATCH",
            "HISTORICAL_UNVERIFIED",
            "KAP_REPORTED",
            "VERIFIED",
        }:
            raise ShareCountValidationError("Bilinmeyen pay adedi doğrulama durumu")
        if self.validation_status == "VERIFIED" and not (
            self.verification_source.strip()
            and self.share_class_verified
            and self.nominal_value_verified
            and self.verified_through is not None
            and self.verified_through >= self.effective_date
            and self.legal_share_nominal_value is not None
            and self.legal_share_nominal_value > 0
            and self.quantity_basis == "QUOTED_NOMINAL_UNITS"
            and self.valuation_scope == "SINGLE_PRICE_ISSUER"
        ):
            raise ShareCountValidationError("VERIFIED kaydı tarih, kaynak, nominal fiyat birimi ve tek fiyatlı şirket kapsamı kanıtı gerektirir")
        if self.legal_share_nominal_value is not None and (
            not self.legal_share_nominal_value.is_finite() or self.legal_share_nominal_value <= 0
        ):
            raise ShareCountValidationError("Hukuki nominal değer sonlu ve pozitif olmalı")
        object.__setattr__(self, "company_code", ticker)
        object.__setattr__(self, "currency", self.currency.strip().upper())


def _decimal(value: object, *, field: str) -> Decimal:
    if isinstance(value, bool):
        raise ShareCountValidationError(f"{field} boolean olamaz")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ShareCountValidationError(f"{field} geçersiz sayı: {value!r}") from error
    if not result.is_finite():
        raise ShareCountValidationError(f"{field} sonlu olmalı")
    return result


def _default_ticker_factory(company_code: str) -> TickerLike:
    import borsapy as bp

    return bp.Ticker(company_code)


def _info_value(info: object, key: str) -> object | None:
    if isinstance(info, dict):
        return info.get(key)
    get_method = getattr(info, "get", None)
    if callable(get_method):
        return get_method(key)
    return getattr(info, key, None)


class BorsaPyShareCountProvider:
    """Sermaye işlemlerinden tarihsel pay adedi başlangıç serisi üretir."""

    source_name = "borsapy_corporate_actions"
    source_url = DEFAULT_SOURCE_URL

    def __init__(
        self,
        *,
        ticker_factory: Callable[[str], TickerLike] | None = None,
        now: Callable[[], datetime] | None = None,
        nominal_value: Decimal = Decimal("1"),
    ) -> None:
        if nominal_value <= 0:
            raise ValueError("nominal_value pozitif olmalı")
        self._ticker_factory = ticker_factory or _default_ticker_factory
        self._now = now or (lambda: datetime.now(ISTANBUL))
        self._nominal_value = nominal_value

    def fetch(self, company_code: str) -> tuple[ShareCountRecord, ...]:
        ticker = company_code.strip().upper()
        if not ticker:
            raise ValueError("Şirket kodu boş olamaz")
        stock = self._ticker_factory(ticker)
        splits = stock.splits
        if not isinstance(splits, pd.DataFrame) or splits.empty:
            raise ShareCountValidationError(f"{ticker} sermaye işlemi geçmişi boş")
        if "Capital" not in splits.columns:
            raise ShareCountValidationError(
                f"{ticker} sermaye geçmişinde Capital kolonu yok"
            )

        fetched_at = self._now()
        if fetched_at.tzinfo is None:
            raise ShareCountValidationError("İndirme zamanı saat dilimi içermeli")
        capital_by_date: dict[date, Decimal] = {}
        for index, row in splits.iterrows():
            capital = _decimal(row["Capital"], field=f"{ticker}.Capital")
            if capital <= 0:
                continue
            effective_date = pd.Timestamp(index).date()
            if effective_date in capital_by_date:
                raise ShareCountValidationError(
                    f"{ticker} için mükerrer sermaye tarihi: {effective_date}"
                )
            capital_by_date[effective_date] = capital
        if not capital_by_date:
            raise ShareCountValidationError(
                f"{ticker} sermaye geçmişinde pozitif Capital değeri yok"
            )

        current_shares_raw = _info_value(stock.info, "sharesOutstanding")
        current_shares = (
            _decimal(current_shares_raw, field=f"{ticker}.sharesOutstanding")
            if current_shares_raw is not None
            else None
        )
        latest_date = max(capital_by_date)
        latest_shares = capital_by_date[latest_date] / self._nominal_value
        current_matches = current_shares is not None and current_shares == latest_shares

        return tuple(
            ShareCountRecord(
                company_code=ticker,
                effective_date=effective_date,
                available_at=datetime.combine(
                    effective_date,
                    time(0, 0),
                    tzinfo=ISTANBUL,
                ),
                shares_outstanding=capital / self._nominal_value,
                paid_in_capital=capital,
                nominal_value=self._nominal_value,
                currency="TRY",
                source_name=self.source_name,
                source_id=f"corporate_action:{effective_date.isoformat()}",
                source_url=self.source_url,
                fetched_at=fetched_at,
                validation_status=(
                    "CURRENT_MATCH"
                    if effective_date == latest_date and current_matches
                    else "HISTORICAL_UNVERIFIED"
                ),
            )
            for effective_date, capital in sorted(capital_by_date.items())
        )


SHARE_CSV_COLUMNS = (
    "company_code",
    "effective_date",
    "available_at",
    "shares_outstanding",
    "paid_in_capital",
    "nominal_value",
    "currency",
    "source_name",
    "source_id",
    "source_url",
    "fetched_at",
    "validation_status",
    "verification_source",
    "share_class_verified",
    "nominal_value_verified",
    "verified_through",
    "legal_share_nominal_value",
    "quantity_basis",
    "valuation_scope",
)


def write_share_counts(
    records: Iterable[ShareCountRecord],
    output_path: str | Path,
) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(
        records,
        key=lambda record: (record.company_code, record.effective_date),
    )
    with target.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=SHARE_CSV_COLUMNS)
        writer.writeheader()
        for record in ordered:
            writer.writerow(
                {
                    "company_code": record.company_code,
                    "effective_date": record.effective_date.isoformat(),
                    "available_at": record.available_at.isoformat(),
                    "shares_outstanding": format(record.shares_outstanding, "f"),
                    "paid_in_capital": format(record.paid_in_capital, "f"),
                    "nominal_value": format(record.nominal_value, "f"),
                    "currency": record.currency,
                    "source_name": record.source_name,
                    "source_id": record.source_id,
                    "source_url": record.source_url,
                    "fetched_at": record.fetched_at.isoformat(),
                    "validation_status": record.validation_status,
                    "verification_source": record.verification_source,
                    "share_class_verified": str(record.share_class_verified).lower(),
                    "nominal_value_verified": str(record.nominal_value_verified).lower(),
                    "verified_through": record.verified_through.isoformat() if record.verified_through else "",
                    "legal_share_nominal_value": format(record.legal_share_nominal_value, "f") if record.legal_share_nominal_value is not None else "",
                    "quantity_basis": record.quantity_basis,
                    "valuation_scope": record.valuation_scope,
                }
            )
    return target


def load_share_counts(input_path: str | Path) -> tuple[ShareCountRecord, ...]:
    source = data_path(input_path)
    if not source.is_file():
        raise FileNotFoundError(f"Pay adedi CSV dosyası bulunamadı: {source}")
    records: list[ShareCountRecord] = []
    with source.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = (set(SHARE_CSV_COLUMNS) - {"verification_source", "share_class_verified", "nominal_value_verified", "verified_through", "legal_share_nominal_value", "quantity_basis", "valuation_scope"}) - set(reader.fieldnames or ())
        if missing:
            raise ShareCountValidationError(
                "Pay adedi CSV dosyasında eksik kolonlar: "
                + ", ".join(sorted(missing))
            )
        for row in reader:
            records.append(
                ShareCountRecord(
                    company_code=row["company_code"],
                    effective_date=date.fromisoformat(row["effective_date"]),
                    available_at=datetime.fromisoformat(row["available_at"]),
                    shares_outstanding=_decimal(
                        row["shares_outstanding"],
                        field="shares_outstanding",
                    ),
                    paid_in_capital=_decimal(
                        row["paid_in_capital"],
                        field="paid_in_capital",
                    ),
                    nominal_value=_decimal(
                        row["nominal_value"],
                        field="nominal_value",
                    ),
                    currency=row["currency"],
                    source_name=row["source_name"],
                    source_id=row["source_id"],
                    source_url=row["source_url"],
                    fetched_at=datetime.fromisoformat(row["fetched_at"]),
                    validation_status=row["validation_status"],
                    verification_source=row.get("verification_source", ""),
                    share_class_verified=row.get("share_class_verified", "false").lower() == "true",
                    nominal_value_verified=row.get("nominal_value_verified", "false").lower() == "true",
                    verified_through=date.fromisoformat(row["verified_through"]) if row.get("verified_through") else None,
                    legal_share_nominal_value=_decimal(row["legal_share_nominal_value"], field="legal_share_nominal_value") if row.get("legal_share_nominal_value") else None,
                    quantity_basis=row.get("quantity_basis", "UNSPECIFIED"),
                    valuation_scope=row.get("valuation_scope", "UNSPECIFIED"),
                )
            )
    return tuple(records)


def select_share_count_as_of(
    records: Iterable[ShareCountRecord],
    *,
    company_code: str,
    as_of: date | datetime,
) -> ShareCountRecord | None:
    ticker = company_code.strip().upper()
    if isinstance(as_of, datetime):
        if as_of.tzinfo is None:
            raise ValueError("as_of saat dilimi içermeli")
        effective_date = as_of.date()
        known_at = as_of
    else:
        effective_date = as_of
        known_at = datetime.combine(as_of, time.max, tzinfo=ISTANBUL)
    return max(
        (
            record
            for record in records
            if record.company_code == ticker
            and record.effective_date <= effective_date
            and record.available_at <= known_at
        ),
        key=lambda record: (
            record.effective_date,
            record.available_at,
            record.fetched_at,
        ),
        default=None,
    )


def share_counts_from_kap_reports(
    reports: Iterable[FinancialReportData],
    *,
    company_code: str,
    fetched_at: datetime | None = None,
    nominal_value: Decimal = Decimal("1"),
) -> tuple[ShareCountRecord, ...]:
    """KAP finansal raporlarındaki ödenmiş sermayeden temkinli pay tarihi üret."""
    ticker = company_code.strip().upper()
    if not ticker:
        raise ValueError("Şirket kodu boş olamaz")
    if nominal_value <= 0:
        raise ValueError("nominal_value pozitif olmalı")
    downloaded_at = fetched_at or datetime.now(ISTANBUL)
    if downloaded_at.tzinfo is None:
        raise ValueError("fetched_at saat dilimi içermeli")

    candidates: list[tuple[FinancialReportData, Decimal]] = []
    for report in reports:
        if report.company_ticker.strip().upper() != ticker:
            continue
        paid_in_capital = next(
            (
                item.value
                for item in report.items
                if item.item_code == "PAID_IN_CAPITAL"
                and item.value is not None
            ),
            None,
        )
        if paid_in_capital is None:
            continue
        capital = paid_in_capital * Decimal(report.unit_multiplier)
        if capital > 0:
            candidates.append((report, capital))
    if not candidates:
        raise ShareCountValidationError(
            f"{ticker} KAP raporlarında PAID_IN_CAPITAL bulunamadı"
        )

    # Aynı yayımlanma anındaki solo/konsolide kayıtlar arasından konsolide ve
    # yüksek sürümü tercih et; değer değişmedikçe yeni tarihçe satırı üretme.
    by_available_at: dict[datetime, tuple[FinancialReportData, Decimal]] = {}
    for report, capital in candidates:
        existing = by_available_at.get(report.available_at)
        if existing is None or (
            report.is_consolidated,
            report.version,
        ) > (
            existing[0].is_consolidated,
            existing[0].version,
        ):
            by_available_at[report.available_at] = (report, capital)

    records: list[ShareCountRecord] = []
    last_capital: Decimal | None = None
    for report, capital in sorted(
        by_available_at.values(),
        key=lambda value: (
            value[0].available_at,
            value[0].period_end,
            value[0].version,
        ),
    ):
        if capital == last_capital:
            continue
        records.append(
            ShareCountRecord(
                company_code=ticker,
                effective_date=report.period_end,
                available_at=report.available_at,
                shares_outstanding=capital / nominal_value,
                paid_in_capital=capital,
                nominal_value=nominal_value,
                currency=report.currency,
                source_name="KAP_FINANCIAL_REPORT",
                source_id=report.source_report_id,
                source_url=report.source_url or "https://www.kap.org.tr",
                fetched_at=downloaded_at,
                validation_status="KAP_REPORTED",
            )
        )
        last_capital = capital
    return tuple(records)

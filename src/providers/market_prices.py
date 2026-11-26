from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from src.file_io import data_path
from typing import Callable, Iterable, Protocol
from zoneinfo import ZoneInfo

import pandas as pd


ISTANBUL = ZoneInfo("Europe/Istanbul")
DEFAULT_SOURCE_URL = "https://github.com/saidsurucu/borsapy"
PRICE_COLUMNS = ("Open", "High", "Low", "Close", "Volume")


class MarketPriceValidationError(ValueError):
    """Fiyat kaynağı eksik veya kendi içinde tutarsız veri döndürdüğünde."""


class TickerLike(Protocol):
    def history(
        self,
        *,
        start: str,
        end: str,
        interval: str,
        adjust: bool,
    ) -> pd.DataFrame: ...


@dataclass(frozen=True)
class DailyPriceBar:
    company_code: str
    session_date: date
    available_at: datetime
    raw_open: Decimal
    raw_high: Decimal
    raw_low: Decimal
    raw_close: Decimal
    adjusted_open: Decimal
    adjusted_high: Decimal
    adjusted_low: Decimal
    adjusted_close: Decimal
    raw_volume: Decimal
    adjusted_volume: Decimal
    currency: str
    source_name: str
    source_url: str
    fetched_at: datetime
    raw_verified: bool = False
    verification_source: str = ""

    def __post_init__(self) -> None:
        ticker = self.company_code.strip().upper()
        currency = self.currency.strip().upper()
        if not ticker:
            raise MarketPriceValidationError("Şirket kodu boş olamaz")
        if len(currency) != 3:
            raise MarketPriceValidationError("Para birimi üç harfli olmalı")
        if self.available_at.tzinfo is None or self.fetched_at.tzinfo is None:
            raise MarketPriceValidationError("Fiyat zamanları saat dilimi içermeli")
        if self.available_at.date() != self.session_date:
            raise MarketPriceValidationError(
                "available_at işlem günüyle aynı yerel tarihte olmalı"
            )
        raw = (self.raw_open, self.raw_high, self.raw_low, self.raw_close)
        adjusted = (
            self.adjusted_open,
            self.adjusted_high,
            self.adjusted_low,
            self.adjusted_close,
        )
        _validate_ohlc(raw, "ham")
        _validate_ohlc(adjusted, "düzeltilmiş")
        if any(
            not value.is_finite() or value < 0
            for value in (self.raw_volume, self.adjusted_volume)
        ):
            raise MarketPriceValidationError(
                "Ham ve düzeltilmiş hacimler sonlu ve negatif olmayan olmalı"
            )
        if not self.source_name.strip() or not self.source_url.startswith(
            ("https://", "http://")
        ):
            raise MarketPriceValidationError("Fiyat kaynağı ve bağlantısı zorunlu")
        object.__setattr__(self, "company_code", ticker)
        object.__setattr__(self, "currency", currency)


def _decimal(value: object, *, field: str) -> Decimal:
    if isinstance(value, bool):
        raise MarketPriceValidationError(f"{field} boolean olamaz")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise MarketPriceValidationError(f"{field} geçersiz sayı: {value!r}") from error
    if not result.is_finite():
        raise MarketPriceValidationError(f"{field} sonlu olmalı")
    return result


def _validate_ohlc(values: tuple[Decimal, ...], label: str) -> None:
    open_value, high, low, close = values
    if any(not value.is_finite() or value <= 0 for value in values):
        raise MarketPriceValidationError(f"{label} OHLC değerleri pozitif olmalı")
    if high < max(open_value, low, close):
        raise MarketPriceValidationError(f"{label} yüksek fiyat OHLC ile tutarsız")
    if low > min(open_value, high, close):
        raise MarketPriceValidationError(f"{label} düşük fiyat OHLC ile tutarsız")


def _default_ticker_factory(company_code: str) -> TickerLike:
    import borsapy as bp

    return bp.Ticker(company_code)


def _normalize_frame(frame: pd.DataFrame, *, label: str) -> dict[date, dict[str, Decimal]]:
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise MarketPriceValidationError(f"{label} fiyat serisi boş")
    missing_columns = set(PRICE_COLUMNS) - set(frame.columns)
    if missing_columns:
        raise MarketPriceValidationError(
            f"{label} fiyat serisinde eksik kolonlar: "
            + ", ".join(sorted(missing_columns))
        )

    normalized: dict[date, dict[str, Decimal]] = {}
    for index, row in frame.iterrows():
        try:
            session_date = pd.Timestamp(index).date()
        except (TypeError, ValueError) as error:
            raise MarketPriceValidationError(
                f"{label} fiyat serisinde geçersiz tarih: {index!r}"
            ) from error
        if session_date in normalized:
            raise MarketPriceValidationError(
                f"{label} fiyat serisinde mükerrer gün: {session_date}"
            )
        normalized[session_date] = {
            column: _decimal(row[column], field=f"{label}.{column}")
            for column in PRICE_COLUMNS
        }
    return normalized


class BorsaPyPriceProvider:
    """borsapy üzerinden ham ve split-düzeltilmiş günlük OHLCV indirir."""

    source_name = "borsapy"
    source_url = DEFAULT_SOURCE_URL

    def __init__(
        self,
        *,
        ticker_factory: Callable[[str], TickerLike] | None = None,
        now: Callable[[], datetime] | None = None,
        market_close_time: time = time(18, 10),
    ) -> None:
        self._ticker_factory = ticker_factory or _default_ticker_factory
        self._now = now or (lambda: datetime.now(ISTANBUL))
        self._market_close_time = market_close_time

    def fetch(
        self,
        company_code: str,
        *,
        start_date: date,
        end_date: date,
    ) -> tuple[DailyPriceBar, ...]:
        if end_date < start_date:
            raise ValueError("end_date start_date tarihinden önce olamaz")
        ticker = company_code.strip().upper()
        if not ticker:
            raise ValueError("Şirket kodu boş olamaz")

        stock = self._ticker_factory(ticker)
        # borsapy bitiş tarihini hariç tuttuğu için sözleşmemizdeki dahil bitiş
        # tarihinin ertesi gününü gönderiyoruz.
        provider_end = end_date + timedelta(days=1)
        query = {
            "start": start_date.isoformat(),
            "end": provider_end.isoformat(),
            "interval": "1d",
        }
        adjusted = _normalize_frame(
            stock.history(**query, adjust=True),
            label=f"{ticker}.adjusted",
        )
        raw = _normalize_frame(
            stock.history(**query, adjust=False),
            label=f"{ticker}.raw",
        )
        if set(adjusted) != set(raw):
            missing_raw = sorted(set(adjusted) - set(raw))
            missing_adjusted = sorted(set(raw) - set(adjusted))
            raise MarketPriceValidationError(
                f"{ticker} ham/düzeltilmiş işlem günleri uyuşmuyor; "
                f"hamda_yok={missing_raw}, düzeltilmişte_yok={missing_adjusted}"
            )

        fetched_at = self._now()
        if fetched_at.tzinfo is None:
            raise MarketPriceValidationError("İndirme zamanı saat dilimi içermeli")
        bars: list[DailyPriceBar] = []
        for session_date in sorted(raw):
            if not start_date <= session_date <= end_date:
                continue
            raw_row = raw[session_date]
            adjusted_row = adjusted[session_date]
            bars.append(
                DailyPriceBar(
                    company_code=ticker,
                    session_date=session_date,
                    available_at=datetime.combine(
                        session_date,
                        self._market_close_time,
                        tzinfo=ISTANBUL,
                    ),
                    raw_open=raw_row["Open"],
                    raw_high=raw_row["High"],
                    raw_low=raw_row["Low"],
                    raw_close=raw_row["Close"],
                    adjusted_open=adjusted_row["Open"],
                    adjusted_high=adjusted_row["High"],
                    adjusted_low=adjusted_row["Low"],
                    adjusted_close=adjusted_row["Close"],
                    raw_volume=raw_row["Volume"],
                    adjusted_volume=adjusted_row["Volume"],
                    currency="TRY",
                    source_name=self.source_name,
                    source_url=self.source_url,
                    fetched_at=fetched_at,
                )
            )
        if not bars:
            raise MarketPriceValidationError(
                f"{ticker} için istenen tarih aralığında fiyat bulunamadı"
            )
        return tuple(bars)


PRICE_CSV_COLUMNS = (
    "company_code",
    "session_date",
    "available_at",
    "raw_open",
    "raw_high",
    "raw_low",
    "raw_close",
    "adjusted_open",
    "adjusted_high",
    "adjusted_low",
    "adjusted_close",
    "raw_volume",
    "adjusted_volume",
    "currency",
    "source_name",
    "source_url",
    "fetched_at",
    "raw_verified",
    "verification_source",
)


def _decimal_text(value: Decimal) -> str:
    return format(value, "f")


def write_daily_prices(
    bars: Iterable[DailyPriceBar],
    output_path: str | Path,
) -> Path:
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(bars, key=lambda bar: (bar.company_code, bar.session_date))
    with target.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=PRICE_CSV_COLUMNS)
        writer.writeheader()
        for bar in ordered:
            writer.writerow(
                {
                    "company_code": bar.company_code,
                    "session_date": bar.session_date.isoformat(),
                    "available_at": bar.available_at.isoformat(),
                    "raw_open": _decimal_text(bar.raw_open),
                    "raw_high": _decimal_text(bar.raw_high),
                    "raw_low": _decimal_text(bar.raw_low),
                    "raw_close": _decimal_text(bar.raw_close),
                    "adjusted_open": _decimal_text(bar.adjusted_open),
                    "adjusted_high": _decimal_text(bar.adjusted_high),
                    "adjusted_low": _decimal_text(bar.adjusted_low),
                    "adjusted_close": _decimal_text(bar.adjusted_close),
                    "raw_volume": _decimal_text(bar.raw_volume),
                    "adjusted_volume": _decimal_text(bar.adjusted_volume),
                    "currency": bar.currency,
                    "source_name": bar.source_name,
                    "source_url": bar.source_url,
                    "fetched_at": bar.fetched_at.isoformat(),
                    "raw_verified": str(bar.raw_verified).lower(),
                    "verification_source": bar.verification_source,
                }
            )
    return target


def load_daily_prices(input_path: str | Path) -> tuple[DailyPriceBar, ...]:
    source = data_path(input_path)
    if not source.is_file():
        raise FileNotFoundError(f"Fiyat CSV dosyası bulunamadı: {source}")
    bars: list[DailyPriceBar] = []
    with source.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = (set(PRICE_CSV_COLUMNS) - {"raw_verified", "verification_source"}) - set(reader.fieldnames or ())
        if missing:
            raise MarketPriceValidationError(
                "Fiyat CSV dosyasında eksik kolonlar: " + ", ".join(sorted(missing))
            )
        for row in reader:
            bars.append(
                DailyPriceBar(
                    company_code=row["company_code"],
                    session_date=date.fromisoformat(row["session_date"]),
                    available_at=datetime.fromisoformat(row["available_at"]),
                    raw_open=_decimal(row["raw_open"], field="raw_open"),
                    raw_high=_decimal(row["raw_high"], field="raw_high"),
                    raw_low=_decimal(row["raw_low"], field="raw_low"),
                    raw_close=_decimal(row["raw_close"], field="raw_close"),
                    adjusted_open=_decimal(
                        row["adjusted_open"],
                        field="adjusted_open",
                    ),
                    adjusted_high=_decimal(
                        row["adjusted_high"],
                        field="adjusted_high",
                    ),
                    adjusted_low=_decimal(
                        row["adjusted_low"],
                        field="adjusted_low",
                    ),
                    adjusted_close=_decimal(
                        row["adjusted_close"],
                        field="adjusted_close",
                    ),
                    raw_volume=_decimal(row["raw_volume"], field="raw_volume"),
                    adjusted_volume=_decimal(
                        row["adjusted_volume"],
                        field="adjusted_volume",
                    ),
                    currency=row["currency"],
                    source_name=row["source_name"],
                    source_url=row["source_url"],
                    fetched_at=datetime.fromisoformat(row["fetched_at"]),
                    raw_verified=row.get("raw_verified", "false").lower() == "true",
                    verification_source=row.get("verification_source", ""),
                )
            )
    return tuple(bars)


def select_price_as_of(
    bars: Iterable[DailyPriceBar],
    *,
    company_code: str,
    as_of: datetime,
) -> DailyPriceBar | None:
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")
    ticker = company_code.strip().upper()
    return max(
        (
            bar
            for bar in bars
            if bar.company_code == ticker and bar.available_at <= as_of
        ),
        key=lambda bar: (bar.available_at, bar.fetched_at),
        default=None,
    )

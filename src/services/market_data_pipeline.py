from __future__ import annotations

import csv
import time as time_module
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Iterable, Mapping, Protocol

from src.providers.market_prices import (
    BorsaPyPriceProvider,
    DailyPriceBar,
    select_price_as_of,
    write_daily_prices,
)
from src.providers.share_counts import (
    BorsaPyShareCountProvider,
    ShareCountRecord,
    select_share_count_as_of,
    write_share_counts,
)
from src.providers.data import FinancialReportData
from src.ratios.metrics import MarketDataPoint


class PriceProvider(Protocol):
    def fetch(
        self,
        company_code: str,
        *,
        start_date: date,
        end_date: date,
    ) -> tuple[DailyPriceBar, ...]: ...


class ShareProvider(Protocol):
    def fetch(self, company_code: str) -> tuple[ShareCountRecord, ...]: ...


@dataclass(frozen=True)
class MarketDownloadRecord:
    company_code: str
    price_status: str
    price_rows: int
    first_price_date: date | None
    last_price_date: date | None
    price_error: str
    share_status: str
    share_rows: int
    share_error: str


@dataclass(frozen=True)
class MissingPriceSession:
    company_code: str
    session_date: date
    reason: str = "NO_BAR_ON_OBSERVED_MARKET_SESSION"


@dataclass(frozen=True)
class MarketDataset:
    start_date: date
    end_date: date
    company_codes: tuple[str, ...]
    prices: tuple[DailyPriceBar, ...]
    share_counts: tuple[ShareCountRecord, ...]
    manifest: tuple[MarketDownloadRecord, ...]
    missing_sessions: tuple[MissingPriceSession, ...]

    @property
    def price_rows_by_company(self) -> Mapping[str, int]:
        counts: defaultdict[str, int] = defaultdict(int)
        for bar in self.prices:
            counts[bar.company_code] += 1
        return MappingProxyType(dict(counts))

    @property
    def successful_price_companies(self) -> int:
        return sum(row.price_status == "downloaded" for row in self.manifest)

    @property
    def successful_share_companies(self) -> int:
        return sum(row.share_status == "downloaded" for row in self.manifest)

    def write(self, output_directory: str | Path) -> Mapping[str, Path]:
        root = Path(output_directory)
        root.mkdir(parents=True, exist_ok=True)
        paths = {
            "prices": write_daily_prices(
                self.prices,
                root / "daily_prices.csv",
            ),
            "share_counts": write_share_counts(
                self.share_counts,
                root / "share_count_history.csv",
            ),
            "manifest": _write_manifest(
                self.manifest,
                root / "download_manifest.csv",
            ),
            "missing_sessions": _write_missing_sessions(
                self.missing_sessions,
                root / "missing_price_sessions.csv",
            ),
        }
        return MappingProxyType(paths)


def _with_retries(
    operation: Callable[[], tuple],
    *,
    attempts: int,
    retry_delay_seconds: float,
) -> tuple:
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except Exception as error:
            last_error = error
            if attempt < attempts and retry_delay_seconds > 0:
                time_module.sleep(retry_delay_seconds * attempt)
    assert last_error is not None
    raise last_error


def download_market_dataset(
    company_codes: Iterable[str],
    *,
    start_date: date,
    end_date: date,
    price_provider: PriceProvider | None = None,
    share_provider: ShareProvider | None = None,
    kap_reports: Iterable[FinancialReportData] | None = None,
    attempts: int = 2,
    retry_delay_seconds: float = 1.0,
    progress: Callable[[MarketDownloadRecord], None] | None = None,
) -> MarketDataset:
    if end_date < start_date:
        raise ValueError("end_date start_date tarihinden önce olamaz")
    if attempts <= 0:
        raise ValueError("attempts pozitif olmalı")
    tickers = tuple(code.strip().upper() for code in company_codes)
    if not tickers or any(not ticker for ticker in tickers):
        raise ValueError("En az bir geçerli şirket kodu gerekli")
    if len(set(tickers)) != len(tickers):
        raise ValueError("Şirket listesi mükerrer kod içeremez")

    prices_client = price_provider or BorsaPyPriceProvider()
    shares_client = share_provider or BorsaPyShareCountProvider()
    kap_reports_by_company: defaultdict[str, list[FinancialReportData]] = defaultdict(list)
    for report in kap_reports or ():
        kap_reports_by_company[report.company_ticker.strip().upper()].append(report)
    prices: list[DailyPriceBar] = []
    share_counts: list[ShareCountRecord] = []
    manifest: list[MarketDownloadRecord] = []

    for ticker in tickers:
        price_error = ""
        share_error = ""
        ticker_prices: tuple[DailyPriceBar, ...] = ()
        ticker_shares: tuple[ShareCountRecord, ...] = ()
        try:
            ticker_prices = _with_retries(
                lambda: prices_client.fetch(
                    ticker,
                    start_date=start_date,
                    end_date=end_date,
                ),
                attempts=attempts,
                retry_delay_seconds=retry_delay_seconds,
            )
            prices.extend(ticker_prices)
        except Exception as error:
            price_error = f"{type(error).__name__}: {error}"

        try:
            ticker_shares = _with_retries(
                lambda: shares_client.fetch(ticker),
                attempts=attempts,
                retry_delay_seconds=retry_delay_seconds,
            )
            share_counts.extend(ticker_shares)
        except Exception as error:
            share_error = f"{type(error).__name__}: {error}"
            if kap_reports_by_company.get(ticker):
                try:
                    from src.providers.share_counts import share_counts_from_kap_reports

                    ticker_shares = share_counts_from_kap_reports(
                        kap_reports_by_company[ticker],
                        company_code=ticker,
                    )
                    share_counts.extend(ticker_shares)
                    share_error = (
                        "borsapy başarısız; KAP finansal rapor yedeği kullanıldı | "
                        + share_error
                    )
                except Exception as fallback_error:
                    share_error += (
                        " | KAP fallback: "
                        f"{type(fallback_error).__name__}: {fallback_error}"
                    )

        row = MarketDownloadRecord(
            company_code=ticker,
            price_status="downloaded" if ticker_prices else "failed",
            price_rows=len(ticker_prices),
            first_price_date=(
                min(bar.session_date for bar in ticker_prices)
                if ticker_prices
                else None
            ),
            last_price_date=(
                max(bar.session_date for bar in ticker_prices)
                if ticker_prices
                else None
            ),
            price_error=price_error,
            share_status="downloaded" if ticker_shares else "failed",
            share_rows=len(ticker_shares),
            share_error=share_error,
        )
        manifest.append(row)
        if progress is not None:
            progress(row)

    ordered_prices = tuple(
        sorted(prices, key=lambda bar: (bar.company_code, bar.session_date))
    )
    return MarketDataset(
        start_date=start_date,
        end_date=end_date,
        company_codes=tickers,
        prices=ordered_prices,
        share_counts=tuple(
            sorted(
                share_counts,
                key=lambda record: (
                    record.company_code,
                    record.effective_date,
                ),
            )
        ),
        manifest=tuple(manifest),
        missing_sessions=find_missing_price_sessions(ordered_prices),
    )


def find_missing_price_sessions(
    bars: Iterable[DailyPriceBar],
) -> tuple[MissingPriceSession, ...]:
    dates_by_company: defaultdict[str, set[date]] = defaultdict(set)
    for bar in bars:
        dates_by_company[bar.company_code].add(bar.session_date)
    observed_market_sessions = set().union(*dates_by_company.values()) if dates_by_company else set()

    missing: list[MissingPriceSession] = []
    for ticker, dates in dates_by_company.items():
        first_date = min(dates)
        last_date = max(dates)
        for session_date in sorted(observed_market_sessions):
            if first_date <= session_date <= last_date and session_date not in dates:
                missing.append(
                    MissingPriceSession(
                        company_code=ticker,
                        session_date=session_date,
                    )
                )
    return tuple(
        sorted(missing, key=lambda value: (value.company_code, value.session_date))
    )


def build_market_data_point(
    prices: Iterable[DailyPriceBar],
    share_counts: Iterable[ShareCountRecord],
    *,
    company_code: str,
    as_of: datetime,
) -> MarketDataPoint | None:
    price = select_price_as_of(
        prices,
        company_code=company_code,
        as_of=as_of,
    )
    if price is None:
        return None
    shares = select_share_count_as_of(
        share_counts,
        company_code=company_code,
        as_of=price.available_at,
    )
    if shares is None:
        return None
    return MarketDataPoint(
        company_code=company_code,
        session_date=price.session_date,
        available_at=price.available_at,
        raw_close_price=price.raw_close,
        shares_outstanding=shares.shares_outstanding,
        currency=price.currency,
        source_name=f"{price.source_name}+{shares.source_name}",
        source_url=price.source_url,
        price_verified=price.raw_verified and bool(price.verification_source),
        shares_verified=(
            shares.validation_status == "VERIFIED"
            and shares.share_class_verified
            and shares.nominal_value_verified
            and shares.verified_through is not None
            and price.session_date <= shares.verified_through
            and bool(shares.verification_source)
            and shares.currency == price.currency
        ),
        verification_sources=tuple(
            value for value in (price.verification_source, shares.verification_source)
            if value
        ),
        validation_reason=(
            "Ham fiyat için tarih bazlı bağımsız kaynak doğrulaması; pay adedi için "
            "tarihsel sermaye, nominal değer ve pay grubu doğrulaması zorunlu. "
            f"pay_durumu={shares.validation_status}; pay_kaynagi={shares.source_id}"
        ),
    )


def _write_manifest(
    rows: Iterable[MarketDownloadRecord],
    output_path: Path,
) -> Path:
    columns = (
        "company_code",
        "price_status",
        "price_rows",
        "first_price_date",
        "last_price_date",
        "price_error",
        "share_status",
        "share_rows",
        "share_error",
    )
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "company_code": row.company_code,
                    "price_status": row.price_status,
                    "price_rows": row.price_rows,
                    "first_price_date": (
                        row.first_price_date.isoformat()
                        if row.first_price_date is not None
                        else ""
                    ),
                    "last_price_date": (
                        row.last_price_date.isoformat()
                        if row.last_price_date is not None
                        else ""
                    ),
                    "price_error": row.price_error,
                    "share_status": row.share_status,
                    "share_rows": row.share_rows,
                    "share_error": row.share_error,
                }
            )
    return output_path


def _write_missing_sessions(
    rows: Iterable[MissingPriceSession],
    output_path: Path,
) -> Path:
    with output_path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=("company_code", "session_date", "reason"),
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "company_code": row.company_code,
                    "session_date": row.session_date.isoformat(),
                    "reason": row.reason,
                }
            )
    return output_path

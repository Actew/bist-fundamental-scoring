from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

from src.cli import run_main
from src.sectors import load_sector_catalog
from src.providers.kap_dataset import load_financial_reports
from src.services.market_data_pipeline import (
    MarketDownloadRecord,
    download_market_dataset,
)


def _iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("Tarih YYYY-MM-DD biçiminde olmalı") from error


def _print_progress(row: MarketDownloadRecord) -> None:
    print(
        f"{row.company_code}: fiyat={row.price_status} ({row.price_rows}), "
        f"pay_adedi={row.share_status} ({row.share_rows})"
    )
    if row.price_error:
        print(f"  fiyat hatası: {row.price_error}")
    if row.share_error:
        print(f"  pay adedi hatası: {row.share_error}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Sabit BIST 30 evreni için günlük ham/düzeltilmiş fiyatları ve "
            "sermaye işlemlerinden pay adedi tarihçesini indir."
        )
    )
    parser.add_argument("--start", required=True, type=_iso_date)
    parser.add_argument("--end", required=True, type=_iso_date)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/market_data"),
    )
    parser.add_argument(
        "--tickers",
        nargs="+",
        help="Yalnızca verilen şirketleri indir; varsayılan sabit 30 şirket",
    )
    parser.add_argument("--attempts", type=int, default=2)
    parser.add_argument(
        "--kap-dataset-root",
        type=Path,
        help=(
            "borsapy pay adedi veremezse PAID_IN_CAPITAL için kullanılacak "
            "manifest.csv içeren KAP veri seti"
        ),
    )
    arguments = parser.parse_args()

    catalog = load_sector_catalog()
    tickers = arguments.tickers or catalog.company_codes
    kap_reports = (
        load_financial_reports(arguments.kap_dataset_root)
        if arguments.kap_dataset_root is not None
        else ()
    )
    dataset = download_market_dataset(
        tickers,
        start_date=arguments.start,
        end_date=arguments.end,
        kap_reports=kap_reports,
        attempts=arguments.attempts,
        progress=_print_progress,
    )
    paths = dataset.write(arguments.output)

    print(f"Şirket: {len(dataset.company_codes)}")
    print(f"Fiyatı indirilen: {dataset.successful_price_companies}")
    print(f"Pay adedi indirilen: {dataset.successful_share_companies}")
    print(f"Günlük fiyat satırı: {len(dataset.prices)}")
    print(f"Pay adedi tarihçe satırı: {len(dataset.share_counts)}")
    print(f"Kontrol gerektiren fiyat boşluğu: {len(dataset.missing_sessions)}")
    for name, path in paths.items():
        print(f"{name}: {path.resolve()}")


if __name__ == "__main__":
    run_main(main)

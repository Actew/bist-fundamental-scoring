from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices
from src.providers.share_counts import load_share_counts
from src.services.calculate_raw_ratios import calculate_raw_ratio_universe
from src.services.market_data_pipeline import build_market_data_point
from src.sectors import load_sector_catalog


def _aware_datetime(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "Tarih ISO-8601 biçiminde olmalı"
        ) from error
    if result.tzinfo is None:
        raise argparse.ArgumentTypeError(
            "Tarih saat dilimi içermeli; örnek: 2026-10-23T23:59:59+03:00"
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "KAP veri setinden sabit BIST 30 evreni için point-in-time ham "
            "rasyo CSV'si üret."
        )
    )
    parser.add_argument(
        "dataset_root",
        type=Path,
        help="manifest.csv içeren KAP veri seti klasörü",
    )
    parser.add_argument(
        "--as-of",
        required=True,
        type=_aware_datetime,
        help="Hesaplama anı; örnek 2026-10-23T23:59:59+03:00",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/raw_ratios.csv"),
        help="Yazılacak CSV yolu",
    )
    parser.add_argument(
        "--max-report-age-days",
        type=int,
        default=200,
        help="Son finansal rapor için azami yaş; varsayılan 200 gün",
    )
    parser.add_argument(
        "--prices",
        type=Path,
        help="download_market_data çıktısı daily_prices.csv",
    )
    parser.add_argument(
        "--share-counts",
        type=Path,
        help="download_market_data çıktısı share_count_history.csv",
    )
    arguments = parser.parse_args()
    if (arguments.prices is None) != (arguments.share_counts is None):
        parser.error("--prices ve --share-counts birlikte verilmelidir")

    reports = load_financial_reports(arguments.dataset_root)
    market_data_by_company = {}
    if arguments.prices is not None and arguments.share_counts is not None:
        prices = load_daily_prices(arguments.prices)
        share_counts = load_share_counts(arguments.share_counts)
        sector_catalog = load_sector_catalog()
        market_data_by_company = {
            ticker: point
            for ticker in sector_catalog.company_codes
            if (
                point := build_market_data_point(
                    prices,
                    share_counts,
                    company_code=ticker,
                    as_of=arguments.as_of,
                )
            )
            is not None
        }
    batch = calculate_raw_ratio_universe(
        reports,
        as_of=arguments.as_of,
        market_data_by_company=market_data_by_company,
        max_report_age_days=arguments.max_report_age_days,
    )
    output_path = batch.write_csv(arguments.output)

    print(f"Şirket: {len(batch.company_codes)}")
    print(f"Rasyo sonucu: {len(batch.results)}")
    print(f"Hesaplanan: {batch.calculated_count}")
    print(f"Piyasa girdisi bulunan şirket: {len(market_data_by_company)}")
    print(
        "Durumlar: "
        + ", ".join(
            f"{status}={count}"
            for status, count in sorted(batch.status_counts.items())
        )
    )
    print(f"CSV: {output_path.resolve()}")
    print(
        "Not: Piyasa verisi ve KAP karşılaştırmalı sütunları sağlanmadıysa "
        "ilgili rasyolar MISSING_INPUT kalır."
    )


if __name__ == "__main__":
    main()

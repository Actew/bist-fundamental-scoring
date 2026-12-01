from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from src.cli import run_main
from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices
from src.providers.share_counts import load_share_counts
from src.ratios.issuer_market import build_issuer_market_data_point, load_issuer_class_inputs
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
    parser.add_argument('--additional-prices', type=Path, action='append', default=[],
                        help='Additional raw class-price CSV, e.g. ISATR/ISBTR')
    parser.add_argument('--issuer-class-inputs', type=Path,
                        help='Evidence-tagged issuer class sets and capital JSON')
    selection=parser.add_mutually_exclusive_group()
    selection.add_argument('--companies', nargs='+', help='Açıkça seçilen kayıtlı şirketler; verilmezse sabit BIST 30')
    selection.add_argument('--universe',help='Kayıtlı sabit evren kimliği')
    arguments = parser.parse_args()
    if (arguments.prices is None) != (arguments.share_counts is None):
        parser.error("--prices ve --share-counts birlikte verilmelidir")
    if (arguments.additional_prices or arguments.issuer_class_inputs) and arguments.prices is None:
        parser.error('Class inputs require --prices and --share-counts')

    sector_catalog = load_sector_catalog(universe_id=arguments.universe,
        company_codes=tuple(arguments.companies) if arguments.companies else None)
    reports = load_financial_reports(arguments.dataset_root)
    market_data_by_company = {}
    if arguments.prices is not None and arguments.share_counts is not None:
        prices = load_daily_prices(arguments.prices)
        for path in arguments.additional_prices:
            prices += load_daily_prices(path)
        share_counts = load_share_counts(arguments.share_counts)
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
        if arguments.issuer_class_inputs:
            class_sets, capital_records = load_issuer_class_inputs(arguments.issuer_class_inputs)
            for ticker in {c.issuer_code for c in class_sets}:
                eligible = [c for c in class_sets if c.issuer_code == ticker
                            and c.available_at <= arguments.as_of and c.effective_date <= arguments.as_of.date()]
                if not eligible:
                    continue
                membership = max(eligible, key=lambda c: (c.effective_date, c.available_at))
                market_data_by_company[ticker] = build_issuer_market_data_point(
                    prices, capital_records, membership, as_of=arguments.as_of)
    batch = calculate_raw_ratio_universe(
        reports,
        as_of=arguments.as_of,
        market_data_by_company=market_data_by_company,
        max_report_age_days=arguments.max_report_age_days,
        sector_catalog=sector_catalog,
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
    run_main(main)

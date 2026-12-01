"""Export the thirteen monthly point-in-time growth validation snapshots."""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from src.cli import parse_no_arguments, run_main
from src.providers.kap_dataset import load_financial_reports
from src.services.calculate_raw_ratios import RawRatioBatch, calculate_raw_ratio_universe


def main():
    reports = load_financial_reports("data/BIST30_KAP_2025-10-23_asof_2026-10-23")
    results = []
    for offset in range(13):
        month_number = 2025 * 12 + 9 + offset
        year, month = divmod(month_number, 12)
        as_of = datetime(year, month + 1, 23, 23, 59, 59, tzinfo=ZoneInfo("Europe/Istanbul"))
        batch = calculate_raw_ratio_universe(reports, as_of=as_of)
        growth = [result for result in batch.results if result.ratio_code in {
            "REVENUE_GROWTH_YOY", "NET_INCOME_GROWTH_YOY"}]
        results.extend(growth)
        print(as_of.date(), "OK", sum(result.is_calculated for result in growth),
              "of", len(growth))
    target = Path("outputs/growth_validation/monthly_growth_ratios.csv")
    combined = RawRatioBatch(as_of=as_of, company_codes=batch.company_codes, results=tuple(results))
    combined.write_csv(target)
    print("Statuses:", dict(combined.status_counts))
    print("CSV:", target.resolve())


if __name__ == "__main__":
    parse_no_arguments(__doc__)
    run_main(main)

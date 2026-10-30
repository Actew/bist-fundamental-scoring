from __future__ import annotations

import argparse
from pathlib import Path

from src.services.import_financial_reports import import_kap_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="KAP veri setini PostgreSQL'e aktar.")
    parser.add_argument("dataset_root", type=Path, help="manifest.csv içeren veri seti klasörü")
    arguments = parser.parse_args()

    summary = import_kap_dataset(arguments.dataset_root)
    print(f"Şirket: {summary.companies_upserted}")
    print(f"Sektör tarihçesi: {summary.sector_history_upserted}")
    print(f"Finansal rapor: {summary.reports_upserted}")
    print(f"Finansal kalem: {summary.items_replaced}")


if __name__ == "__main__":
    main()

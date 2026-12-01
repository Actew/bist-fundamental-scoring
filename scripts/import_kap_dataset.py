from __future__ import annotations

import argparse
from pathlib import Path

from src.cli import run_main
from src.services.import_financial_reports import import_kap_dataset, load_company_rows
from src.sectors import load_sector_catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="KAP veri setini PostgreSQL'e aktar.")
    parser.add_argument("dataset_root", type=Path, help="manifest.csv içeren veri seti klasörü")
    selection=parser.add_mutually_exclusive_group()
    selection.add_argument('--registered-companies', action='store_true',
                        help='Veri setindeki şirketler için sicil/profil seçimini açıkça yap; yatırım evreni değişmez')
    selection.add_argument('--universe',help='Yalnız seçilen sabit evrenin arşivdeki raporlarını aktar')
    arguments = parser.parse_args()

    sectors = None
    if arguments.registered_companies:
        codes = tuple(str(row['ticker']) for row in load_company_rows(arguments.dataset_root))
        sectors = load_sector_catalog(company_codes=codes)
    elif arguments.universe:
        sectors=load_sector_catalog(universe_id=arguments.universe)
    summary = import_kap_dataset(arguments.dataset_root, sector_catalog=sectors,
                                 selected_company_codes=sectors.company_codes if arguments.universe else None)
    print(f"Şirket: {summary.companies_upserted}")
    print(f"Sektör tarihçesi: {summary.sector_history_upserted}")
    print(f"Finansal rapor: {summary.reports_upserted}")
    print(f"Finansal kalem: {summary.items_replaced}")


if __name__ == "__main__":
    run_main(main)

from src.services.import_company_sectors import import_company_sector_history


def main() -> None:
    summary = import_company_sector_history()
    print(f"Güncellenen şirket: {summary.companies_updated}")
    print(f"Sektör tarihçesi: {summary.history_rows_upserted}")


if __name__ == "__main__":
    main()

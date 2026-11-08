import argparse
from datetime import date
from pathlib import Path

from scripts.calculate_raw_ratios import _aware_datetime
from src.services.database_ratios import calculate_database_ratios


def main():
    parser = argparse.ArgumentParser(description="PostgreSQL KAP/DataStore girdilerinden 13 rasyo hesapla")
    parser.add_argument("--as-of", required=True, type=_aware_datetime)
    parser.add_argument("--mode", choices=("historical", "research"), default="historical")
    parser.add_argument("--valuation-date", type=date.fromisoformat)
    parser.add_argument("--tickers", nargs="+")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    batch = calculate_database_ratios(as_of=args.as_of, mode=args.mode,
        valuation_date=args.valuation_date, company_codes=args.tickers)
    output = batch.write(args.output)
    print(f"Şirket: {len(batch.batch.company_codes)}; rasyo sonucu: {len(batch.batch.results)}")
    print(f"Durumlar: {dict(batch.batch.status_counts)}")
    print(f"Çıktı: {output.resolve()}")


if __name__ == "__main__":
    main()

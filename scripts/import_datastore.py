from __future__ import annotations

import argparse
from fnmatch import fnmatchcase
from datetime import date
from pathlib import Path

from src.cli import run_main
from src.sectors import load_sector_catalog
from src.services.import_datastore import import_datastore_sources


def _expand(paths: list[Path], kind: str) -> list[Path]:
    result = []
    for path in paths:
        if path.is_dir():
            patterns = ("degoran*.zip", "oran*.xlsx") if kind == "valuations" else (
                "PP_GUNSONUFIYATHACIM*.csv", "PP_GUNSONUFIYATHACIM*.zip")
            matches = [item for item in path.iterdir() if item.is_file() and any(
                fnmatchcase(item.name.lower(), pattern.lower()) for pattern in patterns)]
            if not matches:
                raise ValueError(f"No {kind} files in {path}")
            result.extend(matches)
        else:
            result.append(path)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="DataStore aylık değerleme ve günlük fiyat aktarımı")
    parser.add_argument("--valuations", nargs="+", type=Path, default=[], help="XLSX/ZIP dosyaları veya klasör")
    parser.add_argument("--prices", nargs="+", type=Path, default=[], help="CSV/ZIP dosyaları veya klasör")
    parser.add_argument("--output", type=Path, required=True, help="Henüz var olmayan çıktı klasörü")
    parser.add_argument("--database", action="store_true", help="CSV yanında PostgreSQL'e de kaydet (önce migration)")
    parser.add_argument("--valuation-start", type=date.fromisoformat)
    parser.add_argument("--valuation-end", type=date.fromisoformat)
    parser.add_argument("--price-start", type=date.fromisoformat, default=date(2025, 10, 23),
                        help="Dahil ilk fiyat tarihi (varsayılan: 2025-10-23)")
    parser.add_argument("--price-end", type=date.fromisoformat, default=date(2026, 10, 23),
                        help="Dahil son fiyat tarihi (varsayılan: 2026-10-23)")
    universe = parser.add_mutually_exclusive_group()
    universe.add_argument("--tickers", nargs="+")
    universe.add_argument("--all-securities", action="store_true")
    universe.add_argument('--universe',help='Şirket sicilindeki sabit evren kimliği')
    args = parser.parse_args()
    if not args.valuations and not args.prices:
        parser.error("En az bir --valuations veya --prices kaynağı gerekli")
    tickers = None if args.all_securities else (
        [code.strip().upper() for code in args.tickers] if args.tickers
        else load_sector_catalog(universe_id=args.universe).company_codes)
    dataset = import_datastore_sources(
        valuation_paths=_expand(args.valuations, "valuations"),
        price_paths=_expand(args.prices, "prices"), company_codes=tickers,
        price_start=args.price_start, price_end=args.price_end,
        valuation_start=args.valuation_start, valuation_end=args.valuation_end)
    output = dataset.write(args.output)
    if args.database:
        from src.services.persist_datastore import persist_datastore
        summary = persist_datastore(dataset)
        print(f"Veritabanı: {summary.monthly_inserted} aylık, {summary.daily_inserted} günlük yeni kayıt; "
              f"{summary.records_existing} kayıt zaten mevcut")
    print(f"Aylık değerleme: {len(dataset.monthly_valuations)} satır")
    print(f"Günlük fiyat: {len(dataset.daily_prices)} satır")
    for source in dataset.manifest["sources"]:
        print(f"{Path(source['source_path']).name}: eksik kodlar={source['missing_company_codes']}; "
              f"kontrol gerektiren satır={source['quality_flagged_records']}")
    print(f"Çıktı: {output}")
    print("Kaynak verisi aktarıldı; finansal skorlar ve doğrulama sicilleri değiştirilmedi.")


if __name__ == "__main__":
    run_main(main)

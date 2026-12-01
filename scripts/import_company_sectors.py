import argparse
from datetime import date
from pathlib import Path

from src.cli import run_main
from src.file_io import write_csv
from src.sectors import load_company_registry, load_sector_catalog
from src.sectors.catalog import DEFAULT_COMPANY_SECTORS_PATH, DEFAULT_ADDITIONAL_SECTORS_PATH
from src.sectors.registry import DEFAULT_COMPANY_REGISTRY_PATH


def main() -> None:
    parser = argparse.ArgumentParser(description='Merkezi şirket sicili ve tarihli profil kontrolü/aktarımı')
    parser.add_argument('--validate-only', action='store_true', help='Yalnız kontrol et; veritabanına bağlanma')
    parser.add_argument('--list-registered', action='store_true', help='Kimlik kayıtlarını listele; profil/veri onayı sayılmaz')
    parser.add_argument('--registry', type=Path, default=DEFAULT_COMPANY_REGISTRY_PATH)
    parser.add_argument('--sector-history', type=Path, default=DEFAULT_COMPANY_SECTORS_PATH)
    parser.add_argument('--extra-sector-history', type=Path, default=DEFAULT_ADDITIONAL_SECTORS_PATH)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--companies', nargs='+', help='Yalnız açıkça belirtilen kayıtlı şirketleri seç')
    selection.add_argument('--universe', help='Sicildeki ayrı, açık üyeli evrenin kimliği')
    parser.add_argument('--as-of', type=date.fromisoformat, help='Profil kontrol tarihi; varsayılan sabit evrenin tarihi')
    parser.add_argument('--output', type=Path, help='Kontrol/liste için yeni CSV dosyası')
    args = parser.parse_args()
    if args.output and not (args.validate_only or args.list_registered):
        parser.error('--output requires --validate-only or --list-registered')
    if args.list_registered and (args.companies or args.universe):
        parser.error('--list-registered lists identities only; omit selection flags')
    registry = load_company_registry(args.registry)
    if args.list_registered:
        fixed = set(registry.universe().company_codes)
        rows = [dict(company_code=c.company_code, company_name=c.company_name,
                     registration_status=c.status, in_default_universe=c.company_code in fixed,
                     source_url=c.source_url) for c in sorted(registry.companies.values(), key=lambda c:c.company_code)]
    else:
        sectors = load_sector_catalog(company_registry_path=args.registry,
            company_sectors_path=args.sector_history, universe_id=args.universe,
            additional_company_sectors_path=args.extra_sector_history,
            company_codes=tuple(args.companies) if args.companies else None)
        if args.validate_only:
            day = args.as_of or registry.universe().snapshot_date
            rows = []
            for code in sectors.company_codes:
                classification = sectors.classification_for(code, day)
                profile = sectors.profile_for_company(code, day)
                rows.append(dict(company_code=code, company_name=registry.company(code).company_name,
                    as_of=day, sector_group=classification.sector_group, profile_code=profile.code,
                    statement_scope_policy=profile.statement_scope_policy,
                    in_default_universe=code in registry.universe().company_codes,
                    status='CLASSIFICATION_AND_PROFILE_READY_NOT_FINANCIAL_DATA_APPROVAL',
                    selection_registry_sha256=sectors.selection_registry_sha256))
        else:
            if args.as_of:
                parser.error('--as-of is a read-only profile check; use --validate-only')
            from src.services.import_company_sectors import import_company_sector_history
            summary = import_company_sector_history(sector_catalog=sectors)
            print(f"Güncellenen şirket: {summary.companies_updated}")
            print(f"Sektör tarihçesi: {summary.history_rows_upserted}")
            return
    if args.output:
        if args.output.exists():
            raise FileExistsError('Önceki kontrol dosyası korunur; yeni çıktı adı seçin')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_csv(args.output, rows)
    for row in rows:
        print(row['company_code'], row.get('profile_code', row.get('registration_status')))
    print('READ_ONLY', len(rows), 'records; financial source gates and selection universe preserved')


if __name__ == "__main__":
    run_main(main)

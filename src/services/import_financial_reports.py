from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from sqlalchemy import delete, insert, select, tuple_
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.orm import Session, sessionmaker

from src.database import get_session_factory
from src.models import Company, CompanySectorHistory, FinancialItem, FinancialReport
from src.providers.data import FinancialReportData
from src.providers.database_ratios import serialize_report_metadata
from src.providers.kap_dataset import load_financial_reports
from src.services.point_in_time import report_known_at
from src.sectors import SectorCatalog, load_sector_catalog


REQUIRED_COMPANY_COLUMNS = {
    "company_code",
    "company_name",
    "kap_company_code",
}


@dataclass(frozen=True)
class ImportSummary:
    companies_upserted: int
    sector_history_upserted: int
    reports_upserted: int
    items_replaced: int


def load_company_rows(dataset_root: str | Path) -> list[dict[str, object]]:
    """Veri setindeki resmî şirket evrenini veritabanı satırlarına dönüştür."""
    companies_path = Path(dataset_root) / "companies.csv"
    if not companies_path.is_file():
        raise FileNotFoundError(f"Şirket dosyası bulunamadı: {companies_path}")

    rows: list[dict[str, object]] = []
    with companies_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = REQUIRED_COMPANY_COLUMNS - set(reader.fieldnames or ())
        if missing:
            raise ValueError(
                "companies.csv eksik kolonlar içeriyor: " + ", ".join(sorted(missing))
            )
        for row_number, row in enumerate(reader, start=2):
            ticker = row["company_code"].strip().upper()
            company_name = row["company_name"].strip()
            if not ticker or not company_name:
                raise ValueError(f"companies.csv içinde boş şirket alanı var; satır {row_number}")
            rows.append(
                {
                    "ticker": ticker,
                    "company_name": company_name,
                    "sector": None,
                    "kap_member_id": row["kap_company_code"].strip() or None,
                }
            )

    if len({row["ticker"] for row in rows}) != len(rows):
        raise ValueError("companies.csv mükerrer şirket kodu içeriyor")
    return rows


def _chunks(values: list[dict[str, object]], size: int) -> Iterable[list[dict[str, object]]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def apply_latest_sector_classifications(
    company_rows: list[dict[str, object]],
    sector_catalog: SectorCatalog,
) -> None:
    """Şirket satırlarına güncel grubu ekle; eksik sınıflandırmayı sessizce geçme."""
    tickers = [str(row["ticker"]) for row in company_rows]
    missing_sector_history = sorted(set(tickers) - set(sector_catalog.company_codes))
    if missing_sector_history:
        raise ValueError(
            "Şirketler için sektör tarihçesi bulunamadı: "
            + ", ".join(missing_sector_history)
        )
    for company_row in company_rows:
        ticker = str(company_row["ticker"])
        company_row["sector"] = sector_catalog.latest_classification(
            ticker
        ).sector_group


def import_kap_dataset(
    dataset_root: str | Path,
    *,
    session_factory: sessionmaker[Session] | None = None,
    sector_catalog: SectorCatalog | None = None,
    selected_company_codes: tuple[str, ...] | None = None,
) -> ImportSummary:
    """KAP veri setini tek transaction içinde idempotent olarak PostgreSQL'e aktar."""
    company_rows = load_company_rows(dataset_root)
    sectors = sector_catalog or load_sector_catalog()
    reports = load_financial_reports(dataset_root)
    if selected_company_codes is not None:
        selected=sectors.company_registry.require_active(selected_company_codes)
        if set(selected)-set(sectors.company_codes):
            raise ValueError('Import selection differs from sector catalog')
        company_rows=[r for r in company_rows if r['ticker'] in selected]
        reports=tuple(r for r in reports if r.company_ticker in selected)
        if not company_rows or not reports:
            raise ValueError('No financial reports for the selected universe')
    tickers = [str(row["ticker"]) for row in company_rows]
    report_references = [(report.source_name, report.source_report_id) for report in reports]
    apply_latest_sector_classifications(company_rows, sectors)

    company_statement = postgresql_insert(Company).values(company_rows)
    company_statement = company_statement.on_conflict_do_update(
        index_elements=[Company.ticker],
        set_={
            "company_name": company_statement.excluded.company_name,
            "sector": company_statement.excluded.sector,
            "kap_member_id": company_statement.excluded.kap_member_id,
        },
    )

    if session_factory is None:
        session_factory = get_session_factory()
    with session_factory.begin() as session:
        session.execute(company_statement)
        company_ids = dict(
            session.execute(
                select(Company.ticker, Company.id).where(Company.ticker.in_(tickers))
            ).all()
        )
        missing_companies = sorted(set(tickers) - set(company_ids))
        if missing_companies:
            raise RuntimeError(
                "Veritabanında şirket kimliği oluşturulamadı: " + ", ".join(missing_companies)
            )

        sector_history_rows = [
            {
                "company_id": company_ids[ticker],
                "sector_group": record.sector_group,
                "subsector": record.subsector,
                "valid_from": record.valid_from,
                "valid_to": record.valid_to,
                "classification_method": record.classification_method,
                "source_name": record.source_name,
                "source_url": record.source_url,
                "notes": record.notes,
            }
            for ticker in tickers
            for record in sectors.history_by_ticker[ticker]
        ]
        sector_statement = postgresql_insert(CompanySectorHistory).values(
            sector_history_rows
        )
        sector_statement = sector_statement.on_conflict_do_update(
            constraint="uq_company_sector_history_company_valid_from",
            set_={
                "sector_group": sector_statement.excluded.sector_group,
                "subsector": sector_statement.excluded.subsector,
                "valid_to": sector_statement.excluded.valid_to,
                "classification_method": sector_statement.excluded.classification_method,
                "source_name": sector_statement.excluded.source_name,
                "source_url": sector_statement.excluded.source_url,
                "notes": sector_statement.excluded.notes,
            },
        )
        session.execute(sector_statement)

        report_rows = [
            {
                "company_id": company_ids[report.company_ticker],
                "year": report.year,
                "period": report.period,
                "period_end": report.period_end,
                "version": report.version,
                "published_at": report.published_at,
                "available_at": report_known_at(report),
                "is_consolidated": report.is_consolidated,
                "currency": report.currency,
                "unit_multiplier": report.unit_multiplier,
                "source_name": report.source_name,
                "source_report_id": report.source_report_id,
                "source_url": report.source_url,
                "correction_status": report.correction_status,
                "report_metadata": serialize_report_metadata(report),
            }
            for report in reports
        ]
        report_statement = postgresql_insert(FinancialReport).values(report_rows)
        report_statement = report_statement.on_conflict_do_update(
            constraint="uq_financial_reports_source_reference",
            set_={
                "company_id": report_statement.excluded.company_id,
                "year": report_statement.excluded.year,
                "period": report_statement.excluded.period,
                "period_end": report_statement.excluded.period_end,
                "version": report_statement.excluded.version,
                "published_at": report_statement.excluded.published_at,
                "available_at": report_statement.excluded.available_at,
                "is_consolidated": report_statement.excluded.is_consolidated,
                "currency": report_statement.excluded.currency,
                "unit_multiplier": report_statement.excluded.unit_multiplier,
                "source_url": report_statement.excluded.source_url,
                "correction_status": report_statement.excluded.correction_status,
                "report_metadata": report_statement.excluded.report_metadata,
            },
        )
        session.execute(report_statement)

        report_ids = {
            (source_name, source_id): database_id
            for source_name, source_id, database_id in session.execute(
                select(FinancialReport.source_name, FinancialReport.source_report_id, FinancialReport.id).where(
                    tuple_(FinancialReport.source_name, FinancialReport.source_report_id).in_(report_references),
                )
            ).all()
        }
        missing_reports = sorted(set(report_references) - set(report_ids))
        if missing_reports:
            raise RuntimeError(
                "Veritabanında rapor kimliği oluşturulamadı: " + ", ".join(f"{name}:{ref}" for name, ref in missing_reports)
            )

        database_report_ids = list(report_ids.values())
        session.execute(
            delete(FinancialItem).where(FinancialItem.report_id.in_(database_report_ids))
        )
        item_rows = [
            {
                "report_id": report_ids[(report.source_name, report.source_report_id)],
                "statement_type": item.statement_type,
                "item_code": item.item_code,
                "item_name": item.item_name,
                "value": item.value,
                "period_start": item.period_start,
                "period_end": item.period_end,
                "comparative_value": item.comparative_value,
                "comparative_period_start": item.comparative_period_start,
                "comparative_period_end": item.comparative_period_end,
                "comparative_basis": item.comparative_basis,
                "comparative_source_column": item.comparative_source_column,
            }
            for report in reports
            for item in report.items
        ]
        for chunk in _chunks(item_rows, 5_000):
            session.execute(insert(FinancialItem), chunk)

    return ImportSummary(
        companies_upserted=len(company_rows),
        sector_history_upserted=len(sector_history_rows),
        reports_upserted=len(reports),
        items_replaced=len(item_rows),
    )

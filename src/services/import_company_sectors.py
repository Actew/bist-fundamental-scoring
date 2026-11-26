from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.orm import Session, sessionmaker

from src.database import get_session_factory
from src.models import Company, CompanySectorHistory
from src.sectors import SectorCatalog, load_sector_catalog


@dataclass(frozen=True)
class SectorImportSummary:
    companies_updated: int
    history_rows_upserted: int


def import_company_sector_history(
    *,
    session_factory: sessionmaker[Session] | None = None,
    sector_catalog: SectorCatalog | None = None,
) -> SectorImportSummary:
    """Doğrulanmış sektör kataloğunu mevcut şirketlere idempotent olarak aktar."""
    sectors = sector_catalog or load_sector_catalog()
    tickers = list(sectors.company_codes)

    if session_factory is None:
        session_factory = get_session_factory()
    with session_factory.begin() as session:
        company_ids = dict(
            session.execute(
                select(Company.ticker, Company.id).where(Company.ticker.in_(tickers))
            ).all()
        )
        missing_companies = sorted(set(tickers) - set(company_ids))
        if missing_companies:
            raise RuntimeError(
                "Sektör aktarımından önce veritabanında bulunması gereken şirketler eksik: "
                + ", ".join(missing_companies)
            )

        for ticker in tickers:
            latest = sectors.latest_classification(ticker)
            session.execute(
                update(Company)
                .where(Company.id == company_ids[ticker])
                .values(sector=latest.sector_group)
            )

        history_rows = [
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
        statement = postgresql_insert(CompanySectorHistory).values(history_rows)
        statement = statement.on_conflict_do_update(
            constraint="uq_company_sector_history_company_valid_from",
            set_={
                "sector_group": statement.excluded.sector_group,
                "subsector": statement.excluded.subsector,
                "valid_to": statement.excluded.valid_to,
                "classification_method": statement.excluded.classification_method,
                "source_name": statement.excluded.source_name,
                "source_url": statement.excluded.source_url,
                "notes": statement.excluded.notes,
            },
        )
        session.execute(statement)

    return SectorImportSummary(
        companies_updated=len(tickers),
        history_rows_upserted=len(history_rows),
    )

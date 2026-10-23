from datetime import datetime

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from src.models import FinancialReport

def build_latest_report_as_of_query(
    company_id: int,
    as_of: datetime,
    is_consolidated: bool = True,
) -> Select[tuple[FinancialReport]]:
    return (
        select(FinancialReport)
        .where(
            FinancialReport.company_id == company_id,
            FinancialReport.is_consolidated == is_consolidated,
            FinancialReport.period_end <= as_of.date(),
            FinancialReport.available_at <= as_of,
        )
        .order_by(
            FinancialReport.period_end.desc(),
            FinancialReport.version.desc(),
            FinancialReport.available_at.desc(),
        )
        .limit(1)
    )


def get_latest_report_as_of(
    session: Session,
    company_id: int,
    as_of: datetime,
    is_consolidated: bool = True,
) -> FinancialReport | None:
    query = build_latest_report_as_of_query(
        company_id=company_id,
        as_of=as_of,
        is_consolidated=is_consolidated,
    )

    return session.scalar(query)
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from src.providers.data import FinancialReportData


def select_report_as_of(
    reports: Iterable[FinancialReportData],
    as_of: datetime,
) -> FinancialReportData | None:
    """Bellekteki raporlardan belirtilen anda bilinen doğru raporu seç."""
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")

    eligible = (
        report
        for report in reports
        if report.period_end <= as_of.date() and report.available_at <= as_of
    )
    return max(
        eligible,
        key=lambda report: (
            report.period_end,
            report.is_consolidated,
            report.available_at,
            report.version,
        ),
        default=None,
    )

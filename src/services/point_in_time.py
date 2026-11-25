from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from typing import Iterable

from src.providers.data import FinancialReportData


def report_known_at(report: FinancialReportData) -> datetime:
    """Publication, source revision and observation are separate time bounds.

    A source-locked historical filing may use its publication time. An observed
    provider snapshot cannot be backdated merely by attaching an old filing date.
    """
    stamps = [report.published_at, report.available_at]
    if report.origin_published_at is not None:
        stamps.append(report.origin_published_at)
    if type(report.historical_version_certified) is not bool:
        raise ValueError('Historical version certification must be explicit')
    if report.observed_at is not None and (report.observed_at.tzinfo is None or report.observed_at.utcoffset() is None):
        raise ValueError('observed_at saat dilimi içermeli')
    if not report.historical_version_certified:
        if report.observed_at is None:
            raise ValueError('Uncertified provider version requires observed_at')
        stamps.append(report.observed_at)
    if any(s.tzinfo is None or s.utcoffset() is None for s in stamps):
        raise ValueError('Rapor yayımlanma ve erişim tarihleri saat dilimi içermeli')
    if report.value_origin not in {'current_period', 'comparative_period', 'observed_snapshot'}:
        raise ValueError('Unknown report value origin')
    known = max(stamps)
    if report.source_filing_period_end is not None and report.source_filing_period_end > known.date():
        raise ValueError('Source filing period cannot end after knowledge time')
    if report.measurement_date is not None and report.measurement_date > known.date():
        raise ValueError('Measurement date cannot be after knowledge time')
    if report.value_origin == 'comparative_period':
        if (not report.version_id or report.origin_published_at is None
                or report.source_filing_period_end is None or report.source_filing_period_end <= report.period_end
                or report.measurement_date is None or not report.measurement_evidence):
            raise ValueError('Comparative version needs its own filing, measurement date and evidence')
    return known


def known_reports_as_of(reports: Iterable[FinancialReportData], as_of: datetime) -> tuple[FinancialReportData, ...]:
    """Keep every eligible immutable version; never mutate or overwrite history."""
    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError('as_of saat dilimi içermeli')
    result = []
    for report in reports:
        known = report_known_at(report)
        if report.period_end <= as_of.date() and known <= as_of:
            result.append(report if known == report.available_at else replace(report, available_at=known))
    explicit = {}
    for report in result:
        if not report.version_id:
            continue
        key = (report.company_ticker, report.period_end, report.is_consolidated, version_order_key(report))
        previous = explicit.setdefault(key, report)
        if report != previous:
            raise ValueError('Ambiguous equally ranked financial report versions')
    return tuple(result)


def version_order_key(report: FinancialReportData):
    known = report_known_at(report)
    # Eligibility uses observation, but downloading an OLD revision later must
    # not make it newer than a more recently published source revision.
    revision_time = report.origin_published_at or (report.published_at if report.version_id else known)
    return (revision_time, report.version, known)


def select_report_versions_as_of(reports: Iterable[FinancialReportData], as_of: datetime) -> tuple[FinancialReportData, ...]:
    """One known version per company, accounting period and consolidation scope.

    Measurement dates deliberately do not form separate groups: a newer known
    restatement supersedes an older version, while both remain in the archive.
    Ambiguous equally ranked amounts fail rather than depending on input order.
    """
    selected = {}
    for report in known_reports_as_of(reports, as_of):
        key = (report.company_ticker, report.year, report.period, report.period_end, report.is_consolidated)
        previous = selected.get(key)
        if previous is None or version_order_key(report) > version_order_key(previous):
            selected[key] = report
        elif version_order_key(report) == version_order_key(previous) and report != previous:
            raise ValueError('Ambiguous equally ranked financial report versions')
    return tuple(selected[k] for k in sorted(selected))


def select_report_as_of(
    reports: Iterable[FinancialReportData],
    as_of: datetime,
) -> FinancialReportData | None:
    """Bellekteki raporlardan belirtilen anda bilinen doğru raporu seç."""
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")

    eligible = known_reports_as_of(reports, as_of)
    return max(
        eligible,
        key=lambda report: (
            report.period_end,
            report.is_consolidated,
            *version_order_key(report),
        ),
        default=None,
    )

"""Audit every input without promoting observations to verified history."""
from __future__ import annotations

import csv
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from src.providers.kap_dataset import load_financial_reports
from src.providers.market_prices import load_daily_prices
from src.providers.share_counts import load_share_counts, select_share_count_as_of
from src.sectors import load_sector_catalog


def audit(root: Path, kap_root: Path, output: Path) -> None:
    prices = load_daily_prices(root / "daily_prices.csv")
    shares = load_share_counts(root / "share_count_history.csv")
    reports = load_financial_reports(kap_root)
    as_of = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ZoneInfo("Europe/Istanbul"))
    output.mkdir(parents=True, exist_ok=True)
    with Path("config/price_validation_evidence.csv").open(
        encoding="utf-8-sig", newline=""
    ) as file:
        evidence = list(csv.DictReader(file))
    lookup = {(bar.company_code, bar.session_date.isoformat()): bar for bar in prices}
    checks = []
    for reference in evidence:
        bar = lookup.get((reference["company_code"], reference["session_date"]))
        match = bar is not None and all(
            getattr(bar, "raw_" + field) == Decimal(reference[field])
            for field in ("open", "high", "low", "close")
        )
        checks.append({
            "company_code": reference["company_code"],
            "session_date": reference["session_date"],
            "ohlc_match": match,
            "source": reference["source"],
            "status": "OBSERVED_MATCH_ADJUSTMENT_UNCONFIRMED" if match else "MISMATCH",
        })
    _write(output / "price_reference_checks.csv", checks)

    audit_rows = []
    for ticker in load_sector_catalog().company_codes:
        selected = select_share_count_as_of(shares, company_code=ticker, as_of=as_of)
        eligible = sorted(
            (report for report in reports if report.company_ticker == ticker
             and report.available_at <= as_of and report.period_end <= as_of.date()),
            key=lambda report: (report.period_end, report.is_consolidated,
                                report.available_at, report.version), reverse=True,
        )
        kap_report = None
        kap_capital = None
        for report in eligible:
            item = next((item for item in report.items
                         if item.item_code == "PAID_IN_CAPITAL" and item.value is not None), None)
            if item is not None:
                kap_report = report
                kap_capital = item.value * Decimal(report.unit_multiplier)
                break
        reasons = ["HISTORICAL_EFFECTIVE_DATE_AND_ANNOUNCEMENT_NOT_VERIFIED",
                   "NOMINAL_VALUE_NOT_VERIFIED", "SHARE_CLASS_NOT_VERIFIED"]
        if ticker in {"ISCTR", "KRDMD"}:
            reasons.append("MULTIPLE_SHARE_CLASSES_COMPANY_MARKET_CAP_REQUIRED")
        if selected is None:
            reasons.append("NO_SHARE_COUNT")
        else:
            if kap_report is None:
                reasons.append("KAP_CAPITAL_MISSING")
            elif selected.currency != kap_report.currency:
                reasons.append("CAPITAL_CURRENCY_MISMATCH")
            elif selected.paid_in_capital != kap_capital:
                reasons.append("CAPITAL_MISMATCH")
            if len(selected.paid_in_capital.as_tuple().digits) > 16:
                reasons.append("SOURCE_PRECISION_REQUIRES_REVIEW")
        ticker_prices = [bar for bar in prices if bar.company_code == ticker]
        audit_rows.append({
            "company_code": ticker,
            "price_rows": len(ticker_prices),
            "price_verified_rows": sum(bar.raw_verified for bar in ticker_prices),
            "candidate_shares": selected.shares_outstanding if selected else "",
            "candidate_capital": selected.paid_in_capital if selected else "",
            "candidate_status": selected.validation_status if selected else "",
            "kap_capital": kap_capital if kap_capital is not None else "",
            "kap_period_end": kap_report.period_end if kap_report else "",
            "kap_available_at": kap_report.available_at if kap_report else "",
            "kap_source_url": kap_report.source_url if kap_report else "",
            "capital_match": (selected is not None and kap_report is not None
                              and selected.currency == kap_report.currency
                              and selected.paid_in_capital == kap_capital),
            "valuation_allowed": False,
            "reasons": "|".join(reasons),
        })
    _write(output / "company_validation.csv", audit_rows)
    print("Audited companies:", len(audit_rows))
    print("Price reference checks:", Counter(row["status"] for row in checks))
    print("Capital matches:", sum(row["capital_match"] for row in audit_rows))
    print("Valuation enabled:", sum(row["valuation_allowed"] for row in audit_rows))


def _write(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    audit(
        Path("outputs/market_data"),
        Path("outputs/BIST30_KAP_2025-10-23_asof_2026-10-23"),
        Path("outputs/market_validation"),
    )

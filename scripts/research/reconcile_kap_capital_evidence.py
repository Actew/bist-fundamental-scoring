"""Reconcile observed source amounts without certifying unexplored intervals."""
import csv
import json
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from src.providers.kap_capital import ISTANBUL, presentation_comparison
from src.providers.kap_dataset import load_financial_reports
from src.providers.share_counts import load_share_counts, select_share_count_as_of
from src.sectors import load_sector_catalog


def main():
    root = Path("outputs/kap_capital_evidence")
    with (root / "notice_manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        notices = list(csv.DictReader(file))
    reports = load_financial_reports("outputs/BIST30_KAP_2025-10-23_asof_2026-10-23")
    shares = load_share_counts("outputs/market_data/share_count_history.csv")
    as_of = datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL)
    rows = []
    for ticker in load_sector_catalog().company_codes:
        candidate = select_share_count_as_of(shares, company_code=ticker, as_of=as_of)
        financial = next((report for report in sorted(reports,
                         key=lambda r: (r.period_end, r.is_consolidated, r.available_at, r.version), reverse=True)
                         if report.company_ticker == ticker and report.available_at <= as_of
                         and report.period_end <= as_of.date()
                         and any(i.item_code == "PAID_IN_CAPITAL" for i in report.items)), None)
        reported = next((i.value for i in financial.items if i.item_code == "PAID_IN_CAPITAL"), None) if financial else None
        reported = reported * Decimal(financial.unit_multiplier) if reported is not None else None
        relevant = [notice for notice in notices if notice["company_code"] == ticker
                    and datetime.fromisoformat(notice['published_at']) <= as_of]
        group_isins = set()
        for notice in relevant:
            extracted = root / 'notices' / ticker / notice['disclosure_id'] / 'extracted.json'
            if notice['download_status'] == 'DOWNLOADED' and extracted.exists():
                parsed = json.loads(extracted.read_text(encoding='utf-8'))['parsed']
                group_isins.update(re.findall(r'\bTR[A-Z0-9]{10}\b',
                                             json.dumps(parsed['group_rows'])))
        registered = sorted((notice for notice in relevant
                      if notice["download_status"] == "DOWNLOADED" and notice["parse_status"] == "PARSED"
                      and notice["registration_date"] and notice["target_capital"]
                      and notice["registration_date"] <= as_of.date().isoformat()),
                      key=lambda notice: (notice["registration_date"], notice["published_at"]), reverse=True)
        latest = registered[0] if registered else None
        observed = Decimal(latest["target_capital"]) if latest else None
        comparison = presentation_comparison(candidate.paid_in_capital, reported, financial.unit_multiplier) if candidate and reported is not None else "NO_COMPARABLE_CAPITAL"
        if observed is not None and candidate:
            notice_match = "EXACT_MATCH" if candidate.paid_in_capital == observed else "DIFFERS_FROM_REGISTERED_NOTICE"
        else:
            notice_match = "NO_REGISTERED_NOTICE_IN_ARCHIVE"
        rows.append({
            "company_code": ticker,
            "candidate_capital": candidate.paid_in_capital if candidate else "",
            "kap_financial_capital": reported if reported is not None else "",
            "financial_comparison": comparison,
            "kap_financial_source": financial.source_url if financial else "",
            "capital_notice_count": len(relevant),
            "downloaded_notices": sum(n["download_status"] == "DOWNLOADED" for n in relevant),
            "unparsed_notices": sum(n["download_status"] == "DOWNLOADED" and n['parse_status'] != 'PARSED' for n in relevant),
            "observed_group_isins": '|'.join(sorted(group_isins)),
            "merger_total_observations": sum(n.get('capital_basis') == 'MERGER_TOTAL_TABLE' for n in relevant),
            "latest_registered_target_observation": observed if observed is not None else "",
            "registered_notice_comparison": notice_match,
            "registration_date": latest["registration_date"] if latest else "",
            "market_rights_start_date": latest["rights_start_date"] if latest else "",
            "capital_increase_date": latest["capital_increase_date"] if latest else "",
            "notice_published_at": latest["published_at"] if latest else "",
            "notice_source": latest["source_url"] if latest else "",
            "share_count_verified": False,
            "remaining": "QUOTE_UNIT_AND_LEGAL_NOMINAL|ISSUER_VS_CLASS_SCOPE|FULL_EVENT_COVERAGE|HISTORICAL_EFFECTIVE_DATES",
        })
    with (root / "company_reconciliation.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Financial comparisons:", dict(Counter(row["financial_comparison"] for row in rows)))
    print("Registered-notice comparisons:", dict(Counter(row["registered_notice_comparison"] for row in rows)))
    print("Verified:", sum(row["share_count_verified"] for row in rows))


if __name__ == "__main__":
    main()

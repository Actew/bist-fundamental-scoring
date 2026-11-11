"""Archive official KAP capital notices without promoting unverified inputs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import time
from datetime import timedelta
from collections import Counter
from datetime import datetime
from pathlib import Path

import requests

from src.providers.kap_capital import ISTANBUL, index_capital_notices, parse_capital_html
from src.sectors import load_sector_catalog


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("outputs/kap_capital_evidence"))
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("limit pozitif olmalı")
    notices = index_capital_notices(Path(".cache/kap/disclosures"),
                                   set(load_sector_catalog().company_codes),
                                   as_of=datetime(2026, 10, 23, 23, 59, 59, tzinfo=ISTANBUL))
    args.output.mkdir(parents=True, exist_ok=True)
    access_log = args.output / "access_status.json"
    if args.download and access_log.exists():
        last_access = json.loads(access_log.read_text(encoding="utf-8"))
        retry_at = datetime.fromisoformat(last_access["retry_not_before"])
        if datetime.now(ISTANBUL) < retry_at:
            parser.error(f"KAP hız sınırı: {retry_at.isoformat()} öncesi yeniden istek gönderilmeyecek")
    session = requests.Session()
    session.headers.update({"User-Agent": "BIST-Scoring-research/1.1", "Referer": "https://www.kap.org.tr/tr"})
    rows = []
    requested = 0
    downloads_stopped = False
    # Most recent documents first. Every document is retained; earlier versions
    # are distinct KAP IDs and are never overwritten by a later announcement.
    for notice in sorted(notices, key=lambda notice: notice.published_at, reverse=True):
        folder = args.output / "notices" / notice.company_code / notice.disclosure_id
        raw = folder / "notice.html"
        row = {"company_code": notice.company_code, "disclosure_id": notice.disclosure_id,
               "published_at": notice.published_at.isoformat(), "summary": notice.summary,
               "source_url": notice.source_url, "download_status": "NOT_DOWNLOADED",
               "sha256": "", "prior_capital": "", "target_capital": "",
               "registration_date": "", "rights_start_date": "", "capital_increase_date": "",
               "merger_registration_date": "", "capital_basis": "", "is_correction": "",
               "stage": "", "parse_status": "", "share_count_verified": False, "error": ""}
        try:
            if not raw.exists() and args.download and requested < args.limit and not downloads_stopped:
                requested += 1
                response = session.get(notice.source_url, timeout=(10, 35))
                # Respect rate limiting without issuing a sequence of retries.
                if response.status_code in {403, 429}:
                    row["error"] = f"HTTP {response.status_code}; collection stopped"
                    row["download_status"] = "RATE_LIMITED" if response.status_code == 429 else "ACCESS_DENIED"
                    downloads_stopped = True
                    retry_after = response.headers.get("Retry-After", "1800")
                    seconds = max(60, int(retry_after)) if retry_after.isdigit() else 1800
                    access_log.write_text(json.dumps({
                        "status_code": response.status_code, "source_url": notice.source_url,
                        "observed_at": datetime.now(ISTANBUL).isoformat(),
                        "retry_not_before": (datetime.now(ISTANBUL) + timedelta(seconds=seconds)).isoformat(),
                        "retry_after_header": response.headers.get("Retry-After"),
                    }, ensure_ascii=False, indent=2), encoding="utf-8")
                    rows.append(row)
                    print(row["error"], flush=True)
                    continue
                response.raise_for_status()
                folder.mkdir(parents=True, exist_ok=True)
                raw.write_bytes(response.content)
                time.sleep(1.25)
            if raw.exists():
                content = raw.read_bytes()
                parsed = parse_capital_html(content)
                row.update({key: parsed[key] for key in (
                    "prior_capital", "target_capital", "registration_date", "rights_start_date",
                    "capital_increase_date", "merger_registration_date", "capital_basis",
                    "is_correction", "stage", "parse_status", "share_count_verified")})
                row["sha256"] = hashlib.sha256(content).hexdigest()
                row["download_status"] = "DOWNLOADED"
                (folder / "extracted.json").write_text(json.dumps(
                    {"source_url": notice.source_url, "published_at": notice.published_at,
                     "sha256": row["sha256"], "parsed": parsed},
                    ensure_ascii=False, indent=2, default=str), encoding="utf-8")
                print(notice.company_code, notice.disclosure_id, parsed["parse_status"], flush=True)
        except (requests.RequestException, ValueError, OSError) as error:
            row["download_status"] = "FAILED"
            row["error"] = f"{type(error).__name__}: {error}"
        rows.append(row)
    if rows:
        with (args.output / "notice_manifest.csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print("Index notices:", len(notices), "companies:", len({notice.company_code for notice in notices}))
    print("Statuses:", dict(Counter(row["download_status"] for row in rows)))
    print("Coverage: discovery from cached searches; absence of a notice is NOT a no-change certificate")


if __name__ == "__main__":
    main()

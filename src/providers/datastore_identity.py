"""Date-bound issuer identity aliases with archived official evidence."""
from __future__ import annotations

import hashlib
import json
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from src.providers.datastore import DataStoreValidationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TICKER_HISTORY = PROJECT_ROOT / "config/datastore_ticker_history.toml"


@dataclass(frozen=True)
class TickerAlias:
    source_code: str
    company_code: str
    valid_from: date
    valid_to: date | None
    announcement_date: date
    source_url: str
    evidence_path: Path
    evidence_sha256: str
    confirmation_url: str
    confirmation_published_at: datetime

    def effective_on(self, day: date) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day < self.valid_to)


@dataclass
class DataStoreTickerHistory:
    version: str
    policy_sha256: str
    aliases: tuple[TickerAlias, ...]
    _verified_evidence: set[tuple[Path, str]] = field(default_factory=set, repr=False)

    def apply(self, record: dict, day: date) -> dict:
        matches = [alias for alias in self.aliases
                   if alias.source_code == record["company_code"] and alias.effective_on(day)]
        if not matches:
            return record  # Old rows retain byte-for-byte equivalent normalized payloads.
        if len(matches) != 1:
            raise DataStoreValidationError("Ambiguous ticker identity")
        alias = matches[0]
        evidence_key = alias.evidence_path, alias.evidence_sha256
        if evidence_key not in self._verified_evidence:
            try:
                evidence = alias.evidence_path.read_bytes()
            except OSError as error:
                raise DataStoreValidationError("Archived ticker evidence is unavailable") from error
            if not evidence.startswith(b"%PDF-") or hashlib.sha256(evidence).hexdigest() != alias.evidence_sha256:
                raise DataStoreValidationError("Ticker identity evidence hash differs")
            self._verified_evidence.add(evidence_key)
        mapping = {
            "policy_version": self.version, "policy_sha256": self.policy_sha256,
            "source_code": alias.source_code, "company_code": alias.company_code,
            "valid_from": alias.valid_from.isoformat(),
            "valid_to": alias.valid_to.isoformat() if alias.valid_to else None,
            "announcement_date": alias.announcement_date.isoformat(),
            "source_url": alias.source_url, "evidence_sha256": alias.evidence_sha256,
            "confirmation_url": alias.confirmation_url,
            "confirmation_published_at": alias.confirmation_published_at.isoformat(),
        }
        return {**record, "company_code": alias.company_code,
                "identity_mapping_json": json.dumps(mapping, ensure_ascii=False, sort_keys=True)}


def load_datastore_ticker_history(path: str | Path = DEFAULT_TICKER_HISTORY,
                                 *, archive_root: str | Path = PROJECT_ROOT) -> DataStoreTickerHistory:
    content = Path(path).read_bytes()
    data = tomllib.loads(content.decode("utf-8"))
    if not isinstance(data.get("version"), str) or not data["version"].strip():
        raise DataStoreValidationError("Ticker policy version required")
    aliases = []
    for value in data.get("aliases", []):
        try:
            confirmed = datetime.fromisoformat(value["confirmation_published_at"])
            evidence_path = Path(value["evidence_path"])
            alias = TickerAlias(
                source_code=value["source_code"], company_code=value["company_code"],
                valid_from=value["valid_from"], valid_to=value.get("valid_to"),
                announcement_date=value["announcement_date"], source_url=value["source_url"],
                evidence_path=evidence_path if evidence_path.is_absolute() else Path(archive_root) / evidence_path,
                evidence_sha256=value["evidence_sha256"], confirmation_url=value["confirmation_url"],
                confirmation_published_at=confirmed)
            valid = (
                all(re.fullmatch(r"[A-Z0-9]{3,6}", code) for code in (alias.source_code, alias.company_code))
                and alias.source_code != alias.company_code
                and type(alias.valid_from) is date and type(alias.announcement_date) is date
                and alias.announcement_date <= alias.valid_from
                and (alias.valid_to is None or type(alias.valid_to) is date and alias.valid_to > alias.valid_from)
                and confirmed.tzinfo is not None and confirmed.date() <= alias.valid_from
                and re.fullmatch(r"[a-f0-9]{64}", alias.evidence_sha256)
                and alias.source_url.startswith("https://www.borsaistanbul.com/")
                and alias.confirmation_url.startswith("https://www.kap.org.tr/"))
        except (KeyError, TypeError, ValueError) as error:
            raise DataStoreValidationError("Invalid ticker history rule") from error
        if not valid:
            raise DataStoreValidationError("Invalid ticker history rule")
        for previous in aliases:
            if previous.source_code == alias.source_code and (
                previous.valid_to is None or alias.valid_from < previous.valid_to
            ) and (alias.valid_to is None or previous.valid_from < alias.valid_to):
                raise DataStoreValidationError("Overlapping ticker history rules")
        aliases.append(alias)
    return DataStoreTickerHistory(data["version"], hashlib.sha256(content).hexdigest(), tuple(aliases))

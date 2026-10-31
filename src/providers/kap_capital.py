"""KAP capital notices: evidence, not an automatic share-count certificate."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from src.normalization.financial_items import normalize_item_name
from src.normalization.numbers import parse_financial_number


ISTANBUL = ZoneInfo("Europe/Istanbul")
ALIASES = {"TRALT": "KOZAL"}


@dataclass(frozen=True)
class CapitalNotice:
    company_code: str
    disclosure_id: str
    published_at: datetime
    summary: str
    source_url: str


def index_capital_notices(cache_dir: Path, tickers: set[str], *, as_of: datetime) -> tuple[CapitalNotice, ...]:
    """Read issuer notices from existing official search caches, deduplicated by ID.

    A cache is a discovery index, not proof of complete date-range coverage.
    Related securities in fund reports never count as issuer capital notices.
    """
    if as_of.tzinfo is None:
        raise ValueError("as_of saat dilimi içermeli")
    notices: dict[str, CapitalNotice] = {}
    for path in sorted(cache_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            continue
        for row in payload:
            if not isinstance(row, dict):
                continue
            subject = normalize_item_name(row.get("subject") or "")
            is_capital = "sermaye artirimi" in subject and "azaltimi" in subject
            is_merger = "birlesme islemlerine" in subject or "bolunme islemlerine" in subject
            if not (is_capital or is_merger):
                continue
            codes = {ALIASES.get(value, value) for value in re.split(r"[,;\s]+", row.get("stockCodes") or "") if value}
            codes &= tickers
            if len(codes) != 1:
                continue
            published = datetime.strptime(row["publishDate"], "%d.%m.%Y %H:%M:%S").replace(tzinfo=ISTANBUL)
            if published > as_of:
                continue
            disclosure_id = str(row["disclosureIndex"])
            notice = CapitalNotice(codes.pop(), disclosure_id, published,
                                   row.get("summary") or "",
                                   f"https://www.kap.org.tr/tr/Bildirim/{disclosure_id}")
            if disclosure_id in notices and notices[disclosure_id] != notice:
                raise ValueError(f"KAP indeks kaydı uyuşmuyor: {disclosure_id}")
            notices[disclosure_id] = notice
    return tuple(sorted(notices.values(), key=lambda value: (value.company_code, value.published_at)))


def parse_capital_html(content: bytes) -> dict:
    soup = BeautifulSoup(content, "html.parser")
    # Embedded hydration scripts can duplicate or quote other notices. Only
    # rendered table cells are evidence for the scalar fields below.
    for element in soup(["script", "style"]):
        element.decompose()
    fields: dict[str, str] = {}
    group_rows = []
    capital_groups = []
    ambiguous = set()
    wanted = {
        "mevcut sermaye tl", "ulasilacak sermaye tl", "sermaye tescil tarihi",
        "bedelsiz pay alma hakki kullanim baslangic tarihi", "sermaye artirim tarihi",
        "bedelli pay alma hakki kullanim baslangic tarihi", "spk onay tarihi",
        "yapilan aciklama duzeltme mi", "kayitli sermaye tavani tl",
        "kolaylastirilmis usulde birlesmeye iliskin tescil tarihi",
        "birlesmeye iliskin tescil tarihi",
    }
    merger_totals = set()
    for tr in soup.find_all("tr"):
        cells = [" ".join(cell.stripped_strings) for cell in tr.find_all(["td", "th"], recursive=False)]
        if len(cells) == 2:
            key = normalize_item_name(cells[0])
            if key in wanted and cells[1]:
                if key in fields and fields[key] != cells[1]:
                    ambiguous.add(key)
                fields[key] = cells[1]
        if any(re.search(r"\bTR[A-Z0-9]{10}\b", cell) for cell in cells):
            group_rows.append(cells)
        if len(cells) >= 2 and re.search(r"\bTR[A-Z0-9]{10}\b", cells[0]):
            table = tr.find_parent('table')
            header_row = table.find('tr') if table else None
            headers = [normalize_item_name(c.get_text(' ', strip=True))
                       for c in header_row.find_all(['th', 'td'], recursive=False)] if header_row else []
            if len(headers) == len(cells) and headers[0] == 'pay grup bilgileri':
                current_index = next((i for i, h in enumerate(headers)
                                      if h in {'mevcut sermaye', 'mevcut sermaye tl'}), None)
                target_index = next((i for i, h in enumerate(headers)
                                     if h in {'ulasilacak sermaye', 'ulasilacak sermaye tl'}), None)
                if current_index is not None:
                    current = parse_financial_number(cells[current_index])
                    isin = re.search(r'\bTR[A-Z0-9]{10}\b', cells[0]).group()
                    capital_groups.append({'label': cells[0], 'isin': isin,
                                           'current_capital': current,
                                           'target_capital': parse_financial_number(cells[target_index])
                                           if target_index is not None else None})
        # Merger totals have their own five-column table. Never interpret an
        # arbitrary TOPLAM row as issuer capital without the expected headers.
        if len(cells) == 5 and normalize_item_name(cells[0]) == "toplam":
            table = tr.find_parent("table")
            header_row = table.find("tr") if table else None
            headers = [normalize_item_name(c.get_text(" ", strip=True))
                       for c in header_row.find_all(["th", "td"], recursive=False)] if header_row else []
            if headers and not headers[0]:
                headers = headers[1:]
            if headers == ["mevcut sermaye", "birlesme nedeniyle artirilacak sermaye tutari tl",
                           "azaltilacak sermaye tutari tl", "ulasilacak sermaye"]:
                values = tuple(parse_financial_number(re.sub(r"\s*TL$", "", c).strip())
                               for c in cells[1:])
                if all(v is not None for v in values) and values[0] + values[1] - values[2] == values[3]:
                    merger_totals.add((values[0], values[3]))
    for key in ambiguous:
        fields.pop(key, None)

    def amount(key):
        return parse_financial_number(fields[key]) if key in fields else None

    def day(key):
        try:
            return datetime.strptime(fields[key], "%d.%m.%Y").date() if key in fields else None
        except ValueError:
            return None

    prior = amount("mevcut sermaye tl")
    target = amount("ulasilacak sermaye tl")
    capital_basis = "CAPITAL_SCALAR_FIELDS"
    if prior is None and target is None and len(merger_totals) == 1:
        prior, target = next(iter(merger_totals))
        capital_basis = "MERGER_TOTAL_TABLE"
    if len(merger_totals) > 1:
        ambiguous.add("merger_totals")
    registration = day("sermaye tescil tarihi")
    merger_registration = (day("kolaylastirilmis usulde birlesmeye iliskin tescil tarihi")
                           or day("birlesmeye iliskin tescil tarihi"))
    rights_start = day("bedelsiz pay alma hakki kullanim baslangic tarihi") or day("bedelli pay alma hakki kullanim baslangic tarihi")
    increase_date = day("sermaye artirim tarihi")
    correction = fields.get("yapilan aciklama duzeltme mi")
    return {
        "prior_capital": prior,
        "target_capital": target,
        "registration_date": registration,
        "merger_registration_date": merger_registration,
        "capital_basis": capital_basis,
        "rights_start_date": rights_start,
        "capital_increase_date": increase_date,
        "spk_approval_date": day("spk onay tarihi"),
        "is_correction": correction,
        "stage": "REGISTERED" if registration else "DATED_EVENT" if (rights_start or increase_date) else "PROPOSAL_OR_APPROVAL",
        "parse_status": "PARSED" if prior is not None and target is not None else "MISSING_FIELDS",
        "ambiguous_fields": sorted(ambiguous),
        "group_rows": group_rows,
        "capital_groups": capital_groups,
        "fields": fields,
        # A future target and registration alone never certify the market's
        # per-date share count, nominal unit, group composition or event coverage.
        "share_count_verified": False,
    }


def presentation_comparison(exact_capital: Decimal, reported_capital: Decimal, unit: int) -> str:
    if unit <= 0:
        raise ValueError("Sunum birimi pozitif olmalı")
    if exact_capital == reported_capital:
        return "EXACT_MATCH"
    if abs(exact_capital - reported_capital) < Decimal(unit):
        return "PRESENTATION_PRECISION_REVIEW"
    return "CAPITAL_MISMATCH_REQUIRES_EVENT_REVIEW"

"""BIST DataStore source readers; deliberately separate from verified market data."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from src.file_io import data_path

from openpyxl import load_workbook


SOURCE_NAME = "BIST_DATASTORE"
SOURCE_URL = "https://datastore.borsaistanbul.com/"
MAX_SOURCE_BYTES = 256 * 1024 * 1024
MISSING_MARKERS = {"", "VY", "HY", "---", "--", "-"}
MONTHLY_FIELDS = {
    "market_cap_try": 3, "net_income_ttm_try": 4,
    "net_cash_dividend_try": 6, "equity_try": 7,
    "pe": 10, "dividend_yield_pct": 12, "pb": 14,
}
DAILY_FIELDS = {
    "previous_close": "ONCEKI KAPANIS FIYATI", "open": "ACILIS FIYATI",
    "high": "EN YUKSEK FIYAT", "low": "EN DUSUK FIYAT",
    "close": "KAPANIS FIYATI", "traded_value_try": "TOPLAM ISLEM HACMI",
    "traded_volume": "TOPLAM ISLEM ADEDI",
}


class DataStoreValidationError(ValueError):
    """Unsupported or inconsistent source; never silently guess its meaning."""


@dataclass(frozen=True)
class ParsedDataStoreSource:
    kind: str
    metadata: dict
    records: tuple[dict, ...]


def _number(value: object) -> Decimal | None:
    # DataStore CSV and numeric XLSX cells use a decimal point, not grouping.
    # In particular 16.370 must remain 16.370, not 16370.
    if value is None or str(value).strip().upper() in MISSING_MARKERS:
        return None
    if isinstance(value, bool):
        raise DataStoreValidationError("Boolean numeric value")
    try:
        result = Decimal(str(value).strip())
    except InvalidOperation as error:
        raise DataStoreValidationError(f"Invalid numeric value: {value!r}") from error
    if not result.is_finite():
        raise DataStoreValidationError(f"Non-finite numeric value: {value!r}")
    return result


def _source(path: str | Path, kind: str, extension: str) -> tuple[bytes, dict]:
    path = Path(path).resolve()
    if path.stat().st_size > MAX_SOURCE_BYTES:
        raise DataStoreValidationError(f"Source too large: {path.name}")
    original = path.read_bytes()
    payload = original
    member = ""
    supplemental = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(io.BytesIO(original)) as archive:
            entries = [item for item in archive.infolist() if not item.is_dir()]
            data_entries = [item for item in entries if item.filename.lower().endswith(extension)]
            others = [item for item in entries if item not in data_entries]
            if len(data_entries) != 1 or any(Path(item.filename).name.lower() != "readme.txt" for item in others):
                raise DataStoreValidationError(f"Expected one {extension} ZIP member, optionally readme.txt")
            if sum(item.file_size for item in entries) > MAX_SOURCE_BYTES:
                raise DataStoreValidationError("ZIP member too large")
            member = data_entries[0].filename
            payload = archive.read(data_entries[0])
            supplemental = [{"name": item.filename, "sha256": hashlib.sha256(archive.read(item)).hexdigest()}
                            for item in others]
    elif path.suffix.lower() != extension:
        raise DataStoreValidationError(f"Unsupported source type: {path.name}")
    digest = hashlib.sha256(original).hexdigest()
    return payload, {
        "source_id": digest, "kind": kind, "source_path": str(path),
        "source_sha256": digest, "source_bytes": len(original),
        "archive_member": member,
        "supplemental_files": supplemental,
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "source_name": SOURCE_NAME, "source_url": SOURCE_URL,
    }


def _base(metadata: dict, row_number: int) -> dict:
    return {
        "source_id": metadata["source_id"], "source_row": row_number,
        "source_name": SOURCE_NAME, "source_url": SOURCE_URL,
        "verification_status": "SOURCE_REPORTED",
        # Download/import time does not prove historical availability.
        "published_at": None, "available_at": None,
    }


def _unique(records: list[dict], date_column: str) -> None:
    seen = set()
    for record in records:
        key = record[date_column], record["instrument_code"]
        if key in seen:
            raise DataStoreValidationError(f"Duplicate source key: {key}")
        seen.add(key)


def read_monthly_valuations(path: str | Path) -> ParsedDataStoreSource:
    """Read the supplied ORAN XLSX layout (directly or inside a ZIP).

    Monetary fields are normalized from Bin TL to full TRY. Report periods,
    statement scope and publication times remain unknown rather than inferred.
    """
    payload, metadata = _source(path, "monthly_valuations", ".xlsx")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if sum(item.file_size for item in archive.infolist()) > MAX_SOURCE_BYTES:
            raise DataStoreValidationError("Expanded XLSX too large")
    workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=False,
                             keep_links=False)
    try:
        if not workbook.worksheets:
            raise DataStoreValidationError("Empty valuation workbook")
        sheet = workbook.worksheets[0]
        # Some actual 2026 files advertise A1:A1 despite containing a full table.
        # Ignore only the dimension hint; all real cell coordinates are preserved.
        sheet.reset_dimensions()
        rows = list(sheet.iter_rows(values_only=True))
        metadata["sheet"] = sheet.title
        if rows and rows[0][:2] == ("TARIH", "PAY KODU"):
            return _read_equity_valuation_table(rows, metadata, path)
        if len(rows) < 6 or len(rows[5]) < 15:
            raise DataStoreValidationError("Unsupported valuation layout")
        normalize = lambda text: " ".join(str(text).split())
        expected = {3: "PİYASA DEĞERİ", 4: "NET KAR (SON 4 ÇEYREK)",
                    6: "NAKİT NET TEMETTÜ", 7: "ÖZSERMAYE", 10: "F/K",
                    12: "TV (%)", 14: "PD/DD"}
        if any(normalize(rows[5][column]) != label for column, label in expected.items()):
            raise DataStoreValidationError("Valuation headers differ from supported layout")
        intro = " ".join(str(value) for row in rows[:5] for value in row if value is not None)
        dates = set(re.findall(r"\b(\d{2}\.\d{2}\.\d{4})\b", intro))
        if len(dates) != 1 or "(Bin TL)" not in intro:
            raise DataStoreValidationError("Unclear valuation date or unit")
        day, month, year = next(iter(dates)).split(".")
        snapshot = date(int(year), int(month), int(day))
        hint = re.search(r"(?:oran|degoran_M_)(\d{6})", metadata["archive_member"] or Path(path).name,
                         re.IGNORECASE)
        if hint and snapshot.strftime("%Y%m") != hint.group(1):
            raise DataStoreValidationError("Valuation date differs from package month")
        metadata["snapshot_date"] = snapshot.isoformat()
        records = []
        for row_number, row in enumerate(rows[6:], 7):
            if not row:
                continue
            code = str(row[0] or "").strip()
            if not re.fullmatch(r"[A-Z0-9]{3,6}", code):
                continue  # Index/market/sector aggregates are not securities.
            if not row[2]:
                raise DataStoreValidationError(f"Missing company name at row {row_number}")
            record = _base(metadata, row_number)
            record.update(snapshot_date=snapshot, company_code=code, instrument_code=code,
                          company_name=str(row[2]), currency="TRY", source_unit_multiplier=1000,
                          statement_scope="UNKNOWN", financial_period_end=None,
                          raw_fields_json=json.dumps(list(row[:15]), ensure_ascii=False, default=str))
            for name, column in MONTHLY_FIELDS.items():
                value = _number(row[column])
                record[name] = value * 1000 if value is not None and name.endswith("_try") else value
            record["missing_fields_json"] = json.dumps({
                name: row[column] for name, column in MONTHLY_FIELDS.items()
                if record[name] is None
            }, ensure_ascii=False)
            records.append(record)
        if not records:
            raise DataStoreValidationError("No valuation security records")
        _unique(records, "snapshot_date")
        metadata.update(source_records=len(records), unit_multiplier=1000, layout="legacy_bin_try")
        return ParsedDataStoreSource("monthly_valuations", metadata, tuple(records))
    finally:
        workbook.close()


def _read_equity_valuation_table(rows: list, metadata: dict, path: str | Path) -> ParsedDataStoreSource:
    """The observed 2026 table layout reports full TRY, not the legacy Bin TL."""
    expected = ("TARIH", "PAY KODU", "BULTEN ADI", "PAZAR", "SEKTOR", "ALT SEKTOR",
                "PIYASA DEGERI", "NET KAR (SON 4 CEYREK)", "OZSERMAYE", "NAKIT NET TEMETTU",
                "F/K", "PD/DD", "TV (%)")
    if tuple(str(v).strip() for v in rows[0]) != expected or len(rows) < 3 or rows[1][0] != "DATE":
        raise DataStoreValidationError("Unsupported equity valuation table headers")
    columns = {"market_cap_try": 6, "net_income_ttm_try": 7, "equity_try": 8,
               "net_cash_dividend_try": 9, "pe": 10, "pb": 11, "dividend_yield_pct": 12}
    records, snapshots = [], set()
    for row_number, row in enumerate(rows[2:], 3):
        if not any(value is not None for value in row):
            continue
        if len(row) != len(expected):
            raise DataStoreValidationError(f"Wrong valuation column count at row {row_number}")
        value = row[0]
        if isinstance(value, datetime):
            snapshot = value.date()
        elif isinstance(value, date):
            snapshot = value
        else:
            snapshot = datetime.strptime(str(value).strip(), "%d.%m.%Y").date()
        snapshots.add(snapshot)
        code = str(row[1]).strip()
        if not re.fullmatch(r"[A-Z0-9]{3,6}\.E", code) or not row[2]:
            raise DataStoreValidationError(f"Invalid valuation instrument at row {row_number}")
        record = _base(metadata, row_number)
        record.update(snapshot_date=snapshot, company_code=code[:-2], instrument_code=code,
                      company_name=str(row[2]), currency="TRY", source_unit_multiplier=1,
                      statement_scope="UNKNOWN", financial_period_end=None,
                      raw_fields_json=json.dumps(dict(zip(expected, row)), ensure_ascii=False, default=str))
        for name, column in columns.items():
            number = row[column]
            if isinstance(number, str) and "," in number:
                if not re.fullmatch(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", number.strip()):
                    raise DataStoreValidationError(f"Invalid grouped valuation number: {number!r}")
                number = number.replace(",", "")
            record[name] = _number(number)
        record["missing_fields_json"] = json.dumps({name: row[column] for name, column in columns.items()
                                                    if record[name] is None}, ensure_ascii=False)
        records.append(record)
    if len(snapshots) != 1 or not records:
        raise DataStoreValidationError("Expected one valuation snapshot per package")
    snapshot = next(iter(snapshots))
    hint = re.search(r"(?:oran|degoran_M_)(\d{6})", metadata["archive_member"] or Path(path).name, re.IGNORECASE)
    if hint and snapshot.strftime("%Y%m") != hint.group(1):
        raise DataStoreValidationError("Valuation date differs from package month")
    _unique(records, "snapshot_date")
    metadata.update(source_records=len(records), unit_multiplier=1, layout="equity_table_full_try",
                    snapshot_date=snapshot.isoformat())
    return ParsedDataStoreSource("monthly_valuations", metadata, tuple(records))


def read_daily_prices(path: str | Path) -> ParsedDataStoreSource:
    """Read daily .E equity rows from a monthly CSV package; keep other rows in source."""
    payload, metadata = _source(path, "daily_prices", ".csv")
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = payload.decode("cp1254")
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    headers = next(reader, [])
    required = {"TARIH", "ISLEM KODU", "BULTEN ADI", "ENSTRUMAN TIPI",
                "OZSERMAYE HALI", "GECICI DURDURMA", *DAILY_FIELDS.values()}
    normalized = [" ".join(value.split()) for value in headers]
    if len(set(normalized)) != len(normalized) or not required <= set(normalized):
        raise DataStoreValidationError("Missing or duplicate daily price headers")
    records = []
    total = skipped = 0
    all_dates = set()
    for row_number, cells in enumerate(reader, 2):
        if not cells or not any(cells):
            continue
        if row_number == 2 and cells[0] == "TRADE DATE":
            continue  # The real sample has a second, English header.
        if len(cells) != len(headers):
            raise DataStoreValidationError(f"Wrong daily column count at row {row_number}")
        total += 1
        row = dict(zip(normalized, cells))
        try:
            session = date.fromisoformat(row["TARIH"])
        except ValueError as error:
            raise DataStoreValidationError(f"Invalid daily date at row {row_number}") from error
        all_dates.add(session.isoformat())
        month_hint = re.search(r"\.M\.(\d{6})\.", metadata["archive_member"] or Path(path).name,
                               re.IGNORECASE)
        if month_hint and session.strftime("%Y%m") != month_hint.group(1):
            raise DataStoreValidationError(f"Date outside package month at row {row_number}")
        code = row["ISLEM KODU"].strip()
        if not code.endswith(".E") or row["ENSTRUMAN TIPI"] != "MSPOTEQT":
            skipped += 1
            continue
        record = _base(metadata, row_number)
        record.update(session_date=session, company_code=code[:-2], instrument_code=code,
                      company_name=row["BULTEN ADI"], currency="TRY",
                      price_adjustment="UNKNOWN", corporate_action_code=row["OZSERMAYE HALI"],
                      suspended_code=row["GECICI DURDURMA"],
                      raw_fields_json=json.dumps(row, ensure_ascii=False))
        for name, label in DAILY_FIELDS.items():
            record[name] = _number(row[label])
        issues = []
        ohlc = [record[name] for name in ("open", "high", "low", "close")]
        if any(value is None or value <= 0 for value in ohlc):
            issues.append("MISSING_OR_NONPOSITIVE_OHLC")
        elif record["high"] < max(ohlc) or record["low"] > min(ohlc):
            issues.append("INCONSISTENT_OHLC")
        if any(record[name] is not None and record[name] < 0
               for name in ("traded_volume", "traded_value_try")):
            issues.append("NEGATIVE_TRADING_ACTIVITY")
        record["quality_flags_json"] = json.dumps(issues)
        records.append(record)
    if not records:
        raise DataStoreValidationError("No daily equity records")
    _unique(records, "session_date")
    metadata.update(source_records=total, equity_records=len(records),
                    excluded_non_equity_records=skipped, observed_dates=sorted(all_dates))
    return ParsedDataStoreSource("daily_prices", metadata, tuple(records))


def load_reviewed_price_bases(dataset, *, reviews_path=None, archive_root=None):
    """Overlay a reviewed OHLC meaning on exact bytes; never rewrite source rows.

    This certifies the price *basis*, not historical publication, action-ledger
    completeness, guaranteed fills or the separate secondary price provider.
    """
    root = Path(archive_root or Path(__file__).resolve().parents[2]).resolve()
    review_path = Path(reviews_path or root / "config/price_basis_reviews.json")
    if not review_path.exists():
        return {}
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if review.get("schema_version") != 1 or review.get("ohlc_basis") != "RAW_TRADED":
        raise DataStoreValidationError("Unsupported price-basis review")
    dataset = data_path(dataset)
    for filename, expected in review["dataset_sha256"].items():
        if filename not in {"manifest.json", "datastore_daily_prices.csv"}:
            raise DataStoreValidationError("Invalid reviewed dataset file")
        if hashlib.sha256((dataset / filename).read_bytes()).hexdigest() != expected:
            raise DataStoreValidationError("Reviewed price dataset changed")
    if set(review["dataset_sha256"]) != {"manifest.json", "datastore_daily_prices.csv"}:
        raise DataStoreValidationError("Incomplete reviewed dataset identity")
    for evidence in review["evidence"]:
        path = data_path(evidence["source_path"], root=root)
        if not path.is_relative_to(root):
            raise DataStoreValidationError("Evidence path escapes archive")
        if hashlib.sha256(path.read_bytes()).hexdigest() != evidence["source_sha256"]:
            raise DataStoreValidationError("Price-basis evidence changed")
        if not evidence["source_url"].startswith("https://www.borsaistanbul.com/"):
            raise DataStoreValidationError("Non-exchange price-basis evidence")
    if not review["evidence"]:
        raise DataStoreValidationError("Missing price-basis evidence")
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    reviewed = review["daily_source_sha256"]
    if not reviewed or len(set(reviewed)) != len(reviewed):
        raise DataStoreValidationError("Missing or duplicate reviewed daily sources")
    sources = [s for s in manifest["sources"] if s["kind"] == "daily_prices"]
    if len(sources) != len(reviewed) or {s["source_id"] for s in sources} != set(reviewed):
        raise DataStoreValidationError("Unreviewed daily source set")
    for source in sources:
        path = (dataset / source["archived_path"]).resolve()
        if not path.is_relative_to(dataset.resolve()):
            raise DataStoreValidationError("Daily source path escapes dataset")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != source["source_id"] or digest != source["source_sha256"]:
            raise DataStoreValidationError("Reviewed daily source changed")
    return {source_id: "RAW_TRADED" for source_id in reviewed}


def load_reviewed_bonus_issues(*, reviews_path, archive_root):
    """Pure integer bonus issues only, locked to original KAP HTML and dates."""
    from bs4 import BeautifulSoup
    from src.providers.kap_capital import parse_capital_html, ISTANBUL
    from src.normalization.financial_items import normalize_item_name
    from src.normalization.numbers import parse_financial_number
    root=Path(archive_root).resolve()
    review=json.loads(Path(reviews_path).read_text(encoding='utf-8'))
    result={}
    for row in review.get('bonus_events',[]):
        path=data_path(row['source_path'], root=root)
        if (not path.is_relative_to(root) or not row['source_url'].startswith('https://www.kap.org.tr/tr/Bildirim/')
            or row['source_url'].rsplit('/',1)[-1]!=str(row['source_id'])):
            raise DataStoreValidationError('Invalid bonus evidence location')
        content=path.read_bytes()
        if hashlib.sha256(content).hexdigest()!=row['source_sha256']:
            raise DataStoreValidationError('Bonus source changed')
        soup=BeautifulSoup(content,'html.parser')
        for node in soup(['script','style']):node.decompose()
        if not any('/ozet/'+row['issuer_profile_id']+'-' in a['href']
                   and a.get_text(' ',strip=True)==row['company_code'] for a in soup.find_all('a',href=True)):
            raise DataStoreValidationError('Bonus issuer mismatch')
        text=soup.get_text(' ',strip=True)
        match=re.search(r'Gönderim Tarihi\s+(\d{2}\.\d{2}\.\d{4}\s+\d{2}:\d{2}:\d{2})',text)
        if match is None:raise DataStoreValidationError('Missing bonus publication')
        published=datetime.strptime(match[1],'%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL)
        parsed=parse_capital_html(content)
        prior,target=parsed['prior_capital'],parsed['target_capital']
        if prior is None or target is None or prior<=0:
            raise DataStoreValidationError('Missing bonus capital')
        factor=target/prior
        rows=[];delivery=set()
        for tr in soup.find_all('tr'):
            cells=[c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)]
            if len(cells)==2 and normalize_item_name(cells[0])=='odeme tarihi':
                d=re.match(r'\d{2}\.\d{2}\.\d{4}',cells[1])
                if d:delivery.add(datetime.strptime(d[0],'%d.%m.%Y').date())
            if len(cells)==11 and row['company_code'] in cells[0] and row['isin'] in cells[0]:
                rows.append(cells)
        if (len(rows)!=1 or len(delivery)!=1 or parsed['rights_start_date'] is None
            or parsed['spk_approval_date'] is None or parsed['spk_approval_date']>published.date()
            or parsed['ambiguous_fields'] or factor<=1 or factor!=factor.to_integral_value()
            or parse_financial_number(rows[0][3])!=(factor-1)*100
            or rows[0][4] or rows[0][5]):
            raise DataStoreValidationError('Not an unambiguous pure integer bonus issue')
        ex_date=parsed['rights_start_date'];payment=next(iter(delivery))
        if (str(ex_date)!=row['ex_date'] or str(payment)!=row['delivery_date']
            or factor!=Decimal(row['share_multiplier']) or published.isoformat()!=row['published_at']
            or not published.date()<ex_date<=payment):
            raise DataStoreValidationError('Bonus terms/publication differ')
        key=row['company_code'],ex_date
        if key in result:raise DataStoreValidationError('Duplicate bonus review')
        result[key]=dict(row,share_multiplier=factor,available_at=published,delivery_date=payment)
    return result

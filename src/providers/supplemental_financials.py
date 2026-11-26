"""Source-locked, explicitly partial extracts supplement the KAP manifest.

Publication date precision is preserved; an unknown time is conservatively
available only on the next day. The audited PDF date is not its release date.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import hashlib
from pathlib import Path
import tomllib

from src.file_io import data_path
from src.providers.data import FinancialItemData, FinancialReportData

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEWS = ROOT / 'config/supplemental_financial_reports.toml'


def load_supplemental_reports(base_reports, *, reviews_path=DEFAULT_REVIEWS, archive_root=ROOT):
    if not Path(reviews_path).exists():
        return ()
    records = tomllib.loads(Path(reviews_path).read_text(encoding='utf-8')).get('reports', [])
    result = []
    for row in records:
        # Never inject production supplements into unrelated datasets/fixtures.
        if not any(r.company_ticker == row['company_code'] and r.source_report_id == row['anchor_report_id']
                   for r in base_reports):
            continue
        folder = data_path(row['archive_folder'], root=archive_root)
        for source in row['sources']:
            path = folder / source['file']
            if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
                raise ValueError(f"Supplemental source hash mismatch: {row['source_id']} {source['file']}")
        if row['scope'] != 'consolidated' or row['publication_precision'] != 'date':
            raise ValueError('Unsupported supplemental scope/publication precision')
        published_date = date.fromisoformat(row['published_date'])
        tz = timezone(timedelta(hours=3))
        published = datetime.combine(published_date, time.min, tzinfo=tz)
        available = published + timedelta(days=1)
        period_end = date.fromisoformat(row['period_end'])
        items = tuple(FinancialItemData(
            statement_type='balance_sheet', item_code=i['code'], item_name=i['name'],
            value=Decimal(i['value']), period_end=period_end,
        ) for i in row['items'])
        if len({i.item_code for i in items}) != len(items) or any(not i.value.is_finite() for i in items):
            raise ValueError('Duplicate or invalid supplemental balance')
        if available.date() <= period_end or row['unit_multiplier'] <= 0:
            raise ValueError('Invalid supplemental period/unit')
        result.append(FinancialReportData(
            company_ticker=row['company_code'], year=period_end.year, period=row['period'],
            period_end=period_end, version=1, published_at=published, available_at=available,
            is_consolidated=True, currency=row['currency'], unit_multiplier=row['unit_multiplier'],
            source_name='ISSUER_IPO_PARTIAL_BALANCE_DATE_ONLY', source_report_id=row['source_id'],
            source_url=row['source_url'], items=items,
        ))
    return tuple(result)

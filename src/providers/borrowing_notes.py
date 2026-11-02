"""Report-specific, source-locked borrowing presentation reviews.

These reviews describe aggregation, never populate missing raw financial cells.
Amounts in the review remain in the original CSV presentation unit.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tomllib

from src.providers.data import FinancialReportData

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEWS = PROJECT_ROOT / 'config/borrowing_note_reviews.toml'


def validate_note_source(report, row, *, archive_root=PROJECT_ROOT):
    expected = (row['period_end'], row['scope'], row['currency'], row['unit_multiplier'])
    actual = (report.period_end.isoformat(), 'consolidated' if report.is_consolidated else 'solo',
              report.currency, report.unit_multiplier)
    if expected != actual or report.source_name != 'KAP':
        raise ValueError('Dipnot rapor/dönem/kapsam/birim eşleşmesi başarısız')
    published = datetime.fromisoformat(row['published_at'])
    if published != report.published_at or published > report.available_at:
        raise ValueError('Dipnot yayımlanma tarihi raporla eşleşmiyor')
    folder = archive_root / 'outputs/financial_notes' / row['company_code'] / row['report_id']
    evidence = json.loads((folder / 'evidence.json').read_text(encoding='utf-8'))
    for field in ('company_code', 'report_id', 'period_end', 'scope', 'published_at', 'source_url', 'parent_sha256'):
        if evidence[field] != row[field]:
            raise ValueError(f'Dipnot arşiv kanıtı eşleşmiyor: {field}')
    if evidence['sha256'] != row['sha256']:
        raise ValueError('Dipnot PDF kanıt özeti eşleşmiyor')
    for filename, digest in [('financial_report.pdf', row['sha256']), ('notice.html', row['parent_sha256'])]:
        if hashlib.sha256((folder / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Dipnot kaynak dosyası doğrulanamadı: {filename}')
    if report.source_url != evidence['parent_url']:
        raise ValueError('Dipnot ana bildirim bağlantısı eşleşmiyor')


@dataclass(frozen=True)
class BorrowingResolution:
    value: Decimal | None
    source_ids: tuple[str, ...] = ()
    flags: tuple[str, ...] = ()
    error: str = ''


def resolve_reviewed_borrowings(
    report: FinancialReportData, *, reviews_path: Path = DEFAULT_REVIEWS,
    archive_root: Path = PROJECT_ROOT,
) -> BorrowingResolution | None:
    """None means no reviewed alternative: retain the normal three-line rule.

    A failed existing review returns an error, never a numeric fallback.
    Only the matching filing, scope, publication time and original PDF qualify.
    """
    if not reviews_path.exists():
        return None
    reviews = tomllib.loads(reviews_path.read_text(encoding='utf-8')).get('reviews', [])
    matching = [r for r in reviews if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id]
    if not matching:
        return None
    try:
        if len(matching) != 1:
            raise ValueError('Tek rapor için birden fazla dipnot incelemesi var')
        row = matching[0]
        validate_note_source(report, row, archive_root=archive_root)
        # Duplicate canonical lines cannot silently choose a convenient value.
        presentation = row['presentation']
        if presentation == 'current_total_includes_maturities':
            codes = ('SHORT_TERM_BORROWINGS', 'LONG_TERM_BORROWINGS')
            absent_code = 'CURRENT_PORTION_OF_LONG_TERM_BORROWINGS'
        elif presentation == 'all_current_borrowings_in_maturities':
            codes = ('CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'LONG_TERM_BORROWINGS')
            absent_code = 'SHORT_TERM_BORROWINGS'
        else:
            raise ValueError('Desteklenmeyen borç sunumu')
        totals = []
        for code, key in zip(codes, ('short_total', 'long_total')):
            values = [i.value for i in report.items if i.item_code == code or i.item_code.startswith(code + '__')]
            if len(values) != 1 or values[0] is None or values[0] != Decimal(row[key]):
                raise ValueError(f'Dipnot ve bilanço toplamı uzlaşmıyor: {code}')
            totals.append(values[0])
        absent = [i.value for i in report.items if i.item_code == absent_code or i.item_code.startswith(absent_code + '__')]
        if any(v is not None for v in absent):
            raise ValueError('İncelenen boş borç kaleminin sunumu değişmiş; yeniden inceleme gerekli')
        for expected_total, components in zip(totals, (row['short_components'], row['long_components'])):
            amounts = [Decimal(part['amount']) for part in components]
            if not amounts or any(not a.is_finite() or a < 0 for a in amounts) or sum(amounts) != expected_total:
                raise ValueError('Dipnot alt bileşenleri bilanço toplamına eşit değil')
        return BorrowingResolution(
            value=sum(totals) * Decimal(report.unit_multiplier),
            source_ids=(report.source_report_id, row['source_url'] + '#sha256=' + row['sha256']),
            flags=tuple(['BORROWINGS_NOTE_RECONCILED'] + row.get('flags', [])),
        )
    except (OSError, KeyError, ValueError, TypeError, ArithmeticError) as exc:
        return BorrowingResolution(value=None, error=str(exc))

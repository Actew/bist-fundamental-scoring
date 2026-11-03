"""Evidence-locked purchasing-power bases; currency equality alone is insufficient."""
from dataclasses import dataclass
from dataclasses import replace
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import tomllib
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEWS = ROOT / 'config/report_measurement_reviews.toml'
POLICY_VERSION = '1.0.0'
MONTHS = ('ocak', 'subat', 'mart', 'nisan', 'mayis', 'haziran',
          'temmuz', 'agustos', 'eylul', 'ekim', 'kasim', 'aralik')


def header_proves_restated_date(text, period_end):
    header = ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text[:1100].lower().replace('ı', 'i'))
                            if not unicodedata.combining(c)).split())
    for marker in ('satin alma gucu', 'satinalma gucu'):
        at = header.find(marker)
        if at < 0:
            continue
        before = header[max(0, at-210):at]
        pattern = rf'\b{period_end.day}\s+{MONTHS[period_end.month-1]}\s+{period_end.year}\b'
        if (re.search(pattern, before) and 'tutar' in header[:at]
                and ('turk lirasi' in header[:at] or 'tl' in header[:at])):
            return True
    return False


def policy_proves_nominal_date(text, period_end):
    normalized = ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
                                  if not unicodedata.combining(c)).split())
    period = rf'\b{period_end.day}\s+{MONTHS[period_end.month-1]}\s+{period_end.year}\b'
    # Require an explicit statement about THIS report, not a generic bank exemption.
    return bool(re.search(period+r'.{0,180}tms\s*29\s+uygulanmamis.{0,100}'
                          r'enflasyon\s+duzeltmesi\s+yapilmamistir', normalized))


@dataclass(frozen=True)
class MeasurementBasis:
    regime: str = 'unknown'
    measurement_date: date | None = None
    source_ids: tuple[str, ...] = ()
    error: str = ''


def resolve_measurement_basis(report, *, reviews_path=DEFAULT_REVIEWS, archive_root=ROOT):
    if report.source_name != 'KAP':
        if (report.measurement_evidence and report.measurement_regime in {'nominal', 'restated'}
                and (report.measurement_regime != 'restated' or report.measurement_date is not None
                     and report.measurement_date <= report.available_at.date())):
            return MeasurementBasis(report.measurement_regime, report.measurement_date,
                                    report.measurement_evidence)
        return MeasurementBasis(error='Source adapter supplied no verified measurement basis')
    try:
        config = tomllib.loads(Path(reviews_path).read_text(encoding='utf-8'))
        if config['schema_version'] != 1:
            raise ValueError('Unknown measurement review schema')
        rows = [r for r in config.get('reviews', []) if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id
                and r['scope'] == ('consolidated' if report.is_consolidated else 'solo')]
        if len(rows) != 1:
            raise ValueError('Missing or duplicate source-locked measurement review')
        row = rows[0]
        if (row['period_end'] != report.period_end.isoformat() or row['currency'] != report.currency
                or row['unit_multiplier'] != report.unit_multiplier
                or datetime.fromisoformat(row['published_at']) != report.published_at
                or report.published_at > report.available_at or row['parent_url'] != report.source_url):
            raise ValueError('Measurement source identity/scope/unit/publication mismatch')
        for key, digest in [('pdf_path', 'sha256'), ('parent_path', 'parent_sha256')]:
            path = Path(archive_root) / row[key]
            if hashlib.sha256(path.read_bytes()).hexdigest() != row[digest]:
                raise ValueError('Measurement source file hash mismatch')
        pages = Path(archive_root) / row['pages_path']
        if hashlib.sha256(pages.read_bytes()).hexdigest() != row['pages_sha256']:
            raise ValueError('Measurement header extraction changed')
        page = next(p for p in json.loads(pages.read_text(encoding='utf-8')) if p['page'] == row['basis_page'])
        if row['regime'] == 'restated':
            if not header_proves_restated_date(page['text'], report.period_end):
                raise ValueError('Unverified purchasing-power date in report header')
            when = date.fromisoformat(row['measurement_date'])
            if when != report.period_end:
                raise ValueError('Reviewed purchasing-power date differs from header')
        elif row['regime'] == 'nominal':
            if row['measurement_date'] or not policy_proves_nominal_date(page['text'], report.period_end):
                raise ValueError('Unverified nominal accounting policy for this period')
            when = None
        else:
            raise ValueError('Unverified measurement regime')
        return MeasurementBasis(row['regime'], when,
                                (row['source_url']+'#sha256='+row['sha256'],))
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        return MeasurementBasis(error=str(exc))


def compare_measurement_bases(reports, *, resolver=resolve_measurement_basis):
    """Return status, explanatory flags, and per-component evidence."""
    evidence = [(r, resolver(r)) for r in reports]
    if not evidence:
        return 'UNVERIFIED', ('UNVERIFIED_MEASUREMENT_BASIS',), evidence
    known = [b for _, b in evidence if b.regime != 'unknown']
    # A demonstrated mismatch stays a mismatch even if another source is unknown.
    signatures = {(b.regime, b.measurement_date if b.regime == 'restated' else None) for b in known}
    if len(signatures) > 1:
        return 'MISMATCH', ('MEASUREMENT_BASIS_MISMATCH',), evidence
    if len(known) != len(evidence):
        return 'UNVERIFIED', ('UNVERIFIED_MEASUREMENT_BASIS',), evidence
    if len({r.currency for r, _ in evidence}) != 1 or len({r.is_consolidated for r, _ in evidence}) != 1:
        return 'MISMATCH', ('MEASUREMENT_BASIS_MISMATCH',), evidence
    return 'VERIFIED', ('MEASUREMENT_BASIS_VERIFIED',), evidence


def guard_ttm_measurement_bases(metrics, issues, eligible_reports, *, is_consolidated):
    """Fail closed for unproved cross-filing TTM, without restating raw values."""
    from src.ratios.metrics import MetricIssue
    from src.ratios.results import RatioStatus
    cross = {'ttm_ytd_plus_previous_fy_minus_previous_ytd',
             'ttm_ytd_plus_previous_fy_minus_same_filing_comparative'}
    reports = {r.source_report_id: r for r in eligible_reports if r.is_consolidated == is_consolidated}
    resolved = {}
    for code in ('REVENUE_TTM', 'OPERATING_PROFIT_TTM', 'NET_INCOME_TTM', 'CFO_TTM', 'D_AND_A_TTM'):
        metric = metrics.get(code)
        if metric is None:
            continue
        if metric.basis not in cross:
            if metric.basis in {'fy', 'ttm_same_filing_prior_fy_profit_from_equity'}:
                metrics[code] = replace(metric, flags=tuple(dict.fromkeys(metric.flags+('SINGLE_FILING_TTM',
                                                                          'TTM_MEASUREMENT_POLICY_V1'))))
            else:
                metrics.pop(code)
                issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT,
                    'Desteklenmeyen TTM hesaplama / ölçüm bazı',
                    ('UNVERIFIED_MEASUREMENT_BASIS', 'TTM_MEASUREMENT_POLICY_V1'), metric.source_ids)
            continue
        components = [reports[s] for s in metric.source_ids if s in reports]
        for report in components:
            if report.source_report_id not in resolved:
                resolved[report.source_report_id] = resolve_measurement_basis(report)
        status, flags, evidence = compare_measurement_bases(
            components, resolver=lambda r: resolved[r.source_report_id])
        unresolved = [s for s in metric.source_ids if s not in reports
                      and not s.startswith(('https://', 'http://'))]
        if status != 'MISMATCH' and (len(components) < 2 or unresolved):
            status, flags = 'UNVERIFIED', ('UNVERIFIED_MEASUREMENT_BASIS',)
        checks = tuple((r.source_report_id, b.regime,
                        b.measurement_date.isoformat() if b.measurement_date else '', b.error)
                       for r, b in evidence)
        flags = tuple(dict.fromkeys(metric.flags+('CROSS_RELEASE_TTM', 'TTM_MEASUREMENT_POLICY_V1')+flags))
        if status == 'VERIFIED':
            metrics[code] = replace(metric, flags=flags, measurement_checks=checks)
        else:
            metrics.pop(code)
            issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT,
                'TTM ölçüm bazı doğrulanamadı' if status == 'UNVERIFIED' else
                'TTM bileşenleri farklı satın alma gücü / ölçüm bazlarında',
                flags, metric.source_ids, checks)
    leaves = ('OPERATING_PROFIT_TTM', 'D_AND_A_TTM')
    rejected = [issues[c] for c in leaves if c in issues
                and {'UNVERIFIED_MEASUREMENT_BASIS', 'MEASUREMENT_BASIS_MISMATCH'} & set(issues[c].flags)]
    ebitda = metrics.get('EBITDA_TTM')
    if rejected:
        metrics.pop('EBITDA_TTM', None)
        issues['EBITDA_TTM'] = MetricIssue('EBITDA_TTM', RatioStatus.UNVERIFIED_INPUT,
            'FAVÖK alt bileşenlerinin TTM ölçüm bazı doğrulanamadı',
            tuple(dict.fromkeys(('APPROXIMATE_EBITDA',)+tuple(f for issue in rejected for f in issue.flags))),
            tuple(dict.fromkeys(tuple(s for issue in rejected for s in issue.source_ids))),
            tuple(dict.fromkeys(tuple(c for issue in rejected for c in issue.measurement_checks))))
    elif ebitda is not None:
        children = [metrics[c] for c in leaves if c in metrics]
        metrics['EBITDA_TTM'] = replace(ebitda,
            flags=tuple(dict.fromkeys(ebitda.flags+('APPROXIMATE_EBITDA',)
                                      +tuple(f for m in children for f in m.flags))),
            measurement_checks=tuple(dict.fromkeys(tuple(c for m in children for c in m.measurement_checks))))

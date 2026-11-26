"""Evidence-locked purchasing-power bases; currency equality alone is insufficient."""
from dataclasses import dataclass
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from src.file_io import data_path
import tomllib
import re
import unicodedata
from functools import lru_cache

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REVIEWS = ROOT / 'config/report_measurement_reviews.toml'
POLICY_VERSION = '2.3.1'
MONTHS = ('ocak', 'subat', 'mart', 'nisan', 'mayis', 'haziran',
          'temmuz', 'agustos', 'eylul', 'ekim', 'kasim', 'aralik')


@lru_cache(maxsize=4)
def parsed_measurement_reviews(content):
    return tomllib.loads(content.decode('utf-8'))


def header_proves_restated_date(text, period_end):
    header = ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text[:1100].lower().replace('ı', 'i'))
                            if not unicodedata.combining(c)).split())
    for marker in re.finditer(r'(?:satin\s*alma|alim)\s*gucu',header):
        at = marker.start()
        before = header[max(0, at-210):at]
        day=r'\s*'.join(str(period_end.day))
        pattern = rf'\b{day}\s+{MONTHS[period_end.month-1]}\s+{period_end.year}\b'
        caption=header[:at+130]
        currency=(re.search(r'\bturk\s*lirasi',caption)
                  or re.search(r'\b(?:bin|milyon)\s+tl\b|\btl\s+olarak\b',caption))
        if re.search(pattern, before) and 'tutar' in header[:at] and currency:
            return True
    return False


def policy_proves_restated_date(text, period_end):
    """Explicit own-period consolidation statement, not a generic TMS 29 rule."""
    plain = ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
                            if not unicodedata.combining(c)).split())
    when = rf'\b{period_end.day}\s+{MONTHS[period_end.month-1]}\s+{period_end.year}\b'
    header = plain[:650]
    if (not re.search(when, header) or 'finansal tablolar' not in header
            or not re.search(r'turk\s*lirasi', header) or not re.search(r'tms\s*29', plain)):
        return False
    # The reporting entity says that THESE consolidated financial statements
    # were presented in purchasing power at the exact current balance date.
    return bool(re.search(r'(?:sirket|grup) bu nedenle,\s*[^.]{0,180}'
        r'konsolide finansal tablolarini da,\s*'+when+
        r'\s+tarihi itibariyla\s+(?:satin\s*alma|alim)\s+gucu esasina gore sunmustur\b', plain))


def policy_proves_nominal_date(text, period_end):
    normalized = ' '.join(''.join(c for c in unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
                                  if not unicodedata.combining(c)).split())
    # Some PDF fonts insert a word break inside this explicit policy verb.
    normalized = re.sub(r'\buygulanmam\s+is\b', 'uygulanmamis', normalized)
    day=r'\s*'.join(str(period_end.day));month=r'\s*'.join(f'{period_end.month:02d}')
    period = (rf'\b(?:{day}\s+{MONTHS[period_end.month-1]}\s+{period_end.year}'
              rf'|{day}\s*[./]\s*{month}\s*[./]\s*{period_end.year})\b')
    # Require an explicit statement about THIS report, not a generic bank exemption.
    explicit = bool(re.search(period+r'.{0,180}tms\s*29\s+uygulanmamis.{0,100}'
                          r'enflasyon\s+duzeltmesi\s+yapilmamistir', normalized)
                or re.search(period+r'.{0,160}finansal tablolar.{0,80}tms\s*29.{0,90}'
                             r'(?:uygulamamistir|uygulanmamistir)', normalized))
    if explicit:
        return True
    # Own-period consolidation policy, rather than a generic regulator exemption.
    if (re.search(period, normalized[:650]) and re.search(
            r'konsolide finansal tablolar hazirlanirken.{0,240}ana ortaklik.{0,220}'
            r'tms\s*29.{0,45}enflasyon muhasebesi uygulanmamis finansal tablolar.{0,35}kullanmistir',
            normalized)):
        return True
    # A banking policy explicitly covering named years qualifies only in that
    # bank's own dated report, not in another issuer's generic exemption note.
    bank_header=('bankasi' in normalized[:450] or 'akbank' in normalized[:450]
                 or 'ana ortaklik banka' in normalized[:650])
    if not bank_header or not re.search(period, normalized[:650]):
        return False
    rule = re.search(r'((?:20\d{2}(?:,|\s|ve)*)+)yillarinda.{0,330}tms\s*29.{0,140}'
                     r'enflasyon duzeltmesine tabi tutulmamasina', normalized)
    if rule and str(period_end.year) in re.findall(r'20\d{2}', rule.group(1)):
        return True
    # Explicit adoption of the no-restatement decision in THIS dated bank policy.
    return bool('11340' in normalized and 'bddk' in normalized
                and re.search(r'11340.{0,450}tms\s*29.{0,140}enflasyon duzeltmesine tabi tutulmamasina',normalized))


@dataclass(frozen=True)
class MeasurementBasis:
    regime: str = 'unknown'
    measurement_date: date | None = None
    source_ids: tuple[str, ...] = ()
    error: str = ''
    allowed_metrics: tuple[str, ...] = ()
    functional_currency: str | None = None
    depreciation_method: str = ''
    depreciation_warning_flags: tuple[str, ...] = ()


def resolve_measurement_basis(report, *, reviews_path=DEFAULT_REVIEWS, archive_root=ROOT):
    if report.source_name != 'KAP':
        if (report.measurement_evidence and report.measurement_regime in {'nominal', 'restated'}
                and (report.measurement_regime != 'restated' or report.measurement_date is not None
                     and report.measurement_date <= report.available_at.date())):
            return MeasurementBasis(report.measurement_regime, report.measurement_date,
                                    report.measurement_evidence)
        return MeasurementBasis(error='Source adapter supplied no verified measurement basis')
    try:
        config = parsed_measurement_reviews(Path(reviews_path).read_bytes())
        if config['schema_version'] != 1:
            raise ValueError('Unknown measurement review schema')
        rows = [r for r in config.get('reviews', []) if r['company_code'] == report.company_ticker
                and r['report_id'] == report.source_report_id
                and r['scope'] == ('consolidated' if report.is_consolidated else 'solo')]
        if not rows:
            from src.providers.fx_measurement import load_verified_review
            review=load_verified_review(report,archive_root=archive_root)
            sources=tuple(d['source_url']+'#sha256='+d['sha256'] for d in review['documents'])
            return MeasurementBasis('translated_historical',source_ids=sources,
                                    allowed_metrics=tuple(review['allowed_metrics']),
                                    functional_currency=review['functional_currency'],
                                    depreciation_method=review['depreciation_method'],
                                    depreciation_warning_flags=tuple(f for e in review['policy_evidence'] if e['kind']=='depreciation_expense'
                                                                      for f in e['reconciliation']['warnings']))
        if len(rows) != 1:
            raise ValueError('Missing or duplicate source-locked measurement review')
        row = rows[0]
        if (row['period_end'] != report.period_end.isoformat() or row['currency'] != report.currency
                or row['unit_multiplier'] != report.unit_multiplier
                or datetime.fromisoformat(row['published_at']) != report.published_at
                or report.published_at > report.available_at or row['parent_url'] != report.source_url):
            raise ValueError('Measurement source identity/scope/unit/publication mismatch')
        for key, digest in [('pdf_path', 'sha256'), ('parent_path', 'parent_sha256')]:
            path = data_path(row[key], root=archive_root)
            if hashlib.sha256(path.read_bytes()).hexdigest() != row[digest]:
                raise ValueError('Measurement source file hash mismatch')
        pages = data_path(row['pages_path'], root=archive_root)
        if hashlib.sha256(pages.read_bytes()).hexdigest() != row['pages_sha256']:
            raise ValueError('Measurement header extraction changed')
        page = next(p for p in json.loads(pages.read_text(encoding='utf-8')) if p['page'] == row['basis_page'])
        if row['regime'] == 'restated':
            kind = row.get('basis_evidence_kind', 'header')
            checker = {'header': header_proves_restated_date,
                       'dated_policy': policy_proves_restated_date}.get(kind)
            if checker is None or not checker(page['text'], report.period_end):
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


def guard_ttm_measurement_bases(metrics, issues, eligible_reports, *, is_consolidated, as_of):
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
                                                                          'TTM_MEASUREMENT_POLICY_V2'))))
            else:
                metrics.pop(code)
                issues[code] = MetricIssue(code, RatioStatus.UNVERIFIED_INPUT,
                    'Desteklenmeyen TTM hesaplama / ölçüm bazı',
                    ('UNVERIFIED_MEASUREMENT_BASIS', 'TTM_MEASUREMENT_POLICY_V2'), metric.source_ids)
            continue
        components = [reports[s] for s in metric.source_ids if s in reports]
        for report in components:
            if report.source_report_id not in resolved:
                resolved[report.source_report_id] = resolve_measurement_basis(report)
        from src.providers.ttm_restatement import reconstruct_ttm
        def resolve_cached(report):
            if report.source_report_id not in resolved:
                resolved[report.source_report_id] = resolve_measurement_basis(report)
            return resolved[report.source_report_id]
        reconstructed = reconstruct_ttm(metric, list(reports.values()), as_of=as_of,
                                         resolver=resolve_cached)
        if reconstructed is not None:
            metrics[code] = reconstructed
            continue
        status, flags, evidence = compare_measurement_bases(
            components, resolver=lambda r: resolved[r.source_report_id])
        unresolved = [s for s in metric.source_ids if s not in reports
                      and not s.startswith(('https://', 'http://'))]
        if status != 'MISMATCH' and (len(components) < 2 or unresolved):
            status, flags = 'UNVERIFIED', ('UNVERIFIED_MEASUREMENT_BASIS',)
        if status == 'VERIFIED' and any(r.source_name == 'KAP' for r in components):
            # A matching nominal regime does not override a failed reconstruction
            # (e.g. owner profit mixed with total profit, invalid flow dates).
            status, flags = 'UNVERIFIED', ('UNVERIFIED_MEASUREMENT_BASIS', 'TTM_RECONSTRUCTION_INPUTS_UNVERIFIED')
        checks = tuple((r.source_report_id, b.regime,
                        b.measurement_date.isoformat() if b.measurement_date else '', b.error)
                       for r, b in evidence)
        flags = tuple(dict.fromkeys(metric.flags+('CROSS_RELEASE_TTM', 'TTM_MEASUREMENT_POLICY_V2')+flags))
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
            value=sum((m.value for m in children), Decimal(0)) if len(children)==2 else ebitda.value,
            available_at=max(m.available_at for m in children) if children else ebitda.available_at,
            source_ids=tuple(dict.fromkeys(tuple(s for m in children for s in m.source_ids))) if children else ebitda.source_ids,
            flags=tuple(dict.fromkeys(ebitda.flags+('APPROXIMATE_EBITDA',)
                                      +tuple(f for m in children for f in m.flags))),
            measurement_checks=tuple(dict.fromkeys(tuple(c for m in children for c in m.measurement_checks))))

"""Audit all 13 cuts under the evidence-locked TTM policy, preserving prior results."""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import tomllib

from src.cli import parse_no_arguments, run_main
from src.providers.kap_dataset import load_financial_reports
from src.providers.peer_universe import load_peer_data
from src.providers.measurement_basis import resolve_measurement_basis, POLICY_VERSION
from src.providers.kap_capital import ISTANBUL
from src.ratios.metrics import build_metric_snapshot
from src.ratios.financial_ratios import RawRatioEngine
from src.sectors import load_sector_catalog
from src.services.calculate_raw_ratios import RawRatioBatch
from src.services.score_companies import score_companies

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT/'outputs/ttm_measurement_review'


def write(path, rows, *, fields=None):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader();writer.writerows(rows)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    sectors = load_sector_catalog()
    extended, approved, peer_reports = load_peer_data(sectors)
    reports = load_financial_reports(ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23')
    by_company = defaultdict(list)
    for report in reports+peer_reports:
        by_company[report.company_ticker].append(report)
    basis = {}
    engine = RawRatioEngine(extended)
    details, results_rows, decisions, monthly, reviews = [], [], [], [], {}
    reconstruction_count=0
    component_usage = defaultdict(set)
    ratio_lookup = {}
    for offset in range(13):
        year, month = divmod(2025*12+9+offset, 12)
        cut = datetime(year, month+1, 23, 23, 59, 59, tzinfo=ISTANBUL)
        selected_results, peer_results = [], []
        for ticker in sectors.company_codes+approved:
            snapshot = build_metric_snapshot(by_company[ticker], company_code=ticker, as_of=cut,
                                             sector_catalog=extended)
            rows = engine.calculate_all(snapshot)
            ratio_lookup.update({(cut.isoformat(), ticker, r.ratio_code): r for r in rows})
            results_rows.extend(rows)
            (selected_results if ticker in sectors.company_codes else peer_results).extend(rows)
            sources = {r.source_report_id: r for r in by_company[ticker] if r.available_at <= cut
                       and r.published_at <= cut and r.period_end <= cut.date()
                       and r.is_consolidated == snapshot.is_consolidated}
            for code in ('REVENUE_TTM', 'NET_INCOME_TTM', 'CFO_TTM',
                         'OPERATING_PROFIT_TTM', 'D_AND_A_TTM', 'EBITDA_TTM'):
                value = snapshot.metrics.get(code)
                issue = snapshot.issues.get(code)
                flags = value.flags if value else issue.flags if issue else ()
                checks = value.measurement_checks if value else issue.measurement_checks if issue else ()
                if value and value.basis.startswith(('ttm_common_purchasing_power','ttm_verified_nominal','ttm_verified_translated_historical')):
                    equations=[]
                    for check in checks:
                        try:proof=json.loads(check[3])
                        except (ValueError,TypeError):continue
                        if proof.get('metric_code')==code:equations.append(proof)
                    if len(equations)!=1:
                        raise ValueError('Missing or duplicate common-basis reconstruction equation')
                    proof=equations[0]
                    if (Decimal(proof['adjusted_fy']) != Decimal(proof['original_fy'])*Decimal(proof['factor'])
                            or Decimal(proof['adjusted_prior_ytd']) != Decimal(proof['prior_ytd'])*Decimal(proof['prior_factor'])):
                        raise ValueError('Stored conversion factors do not reproduce adjusted inputs')
                    expected=(Decimal(proof['current_ytd'])+Decimal(proof['adjusted_fy'])
                              -Decimal(proof['adjusted_prior_ytd']))
                    if expected!=value.value or value.available_at>cut:
                        raise ValueError('Reconstruction arithmetic or availability failed')
                    reconstruction_count+=1
                if code=='EBITDA_TTM' and value:
                    if value.value != snapshot.metrics['OPERATING_PROFIT_TTM'].value+snapshot.metrics['D_AND_A_TTM'].value:
                        raise ValueError('Derived EBITDA retained stale pre-rebasing inputs')
                source_ids = value.source_ids if value else issue.source_ids if issue else ()
                state = ('MISMATCH' if 'MEASUREMENT_BASIS_MISMATCH' in flags else
                         'UNVERIFIED' if 'UNVERIFIED_MEASUREMENT_BASIS' in flags else
                         'REBASED' if 'TTM_BASIS_REBASED' in flags else
                         'VERIFIED' if 'MEASUREMENT_BASIS_VERIFIED' in flags else
                         'SINGLE_FILING' if 'SINGLE_FILING_TTM' in flags else 'NOT_AVAILABLE')
                details.append(dict(as_of=cut.isoformat(), company_code=ticker,
                    role='selection' if ticker in sectors.company_codes else 'comparison_only',
                    metric_code=code, measurement_status=state,
                    status='OK' if value else issue.status.value if issue else 'MISSING_INPUT',
                    value=value.value if value else None, basis=value.basis if value else '',
                    metric_available_at=value.available_at if value else None,
                    flags='|'.join(flags), source_ids='|'.join(source_ids),
                    component_checks_json=json.dumps(checks, ensure_ascii=False),
                    reason=issue.reason if issue else ''))
                for source in source_ids:
                    if source not in sources:
                        continue
                    report = sources[source]
                    key = (ticker, source, report.is_consolidated)
                    if key not in basis:
                        basis[key] = resolve_measurement_basis(report)
                    evidence = basis[key]
                    reviews[key] = dict(company_code=ticker, report_id=source,
                        scope='consolidated' if report.is_consolidated else 'solo',
                        period_end=report.period_end, published_at=report.published_at,
                        currency=report.currency, unit_multiplier=report.unit_multiplier,
                        regime=evidence.regime, measurement_date=evidence.measurement_date,
                        allowed_metrics='|'.join(evidence.allowed_metrics),
                        source_url=report.source_url, evidence='|'.join(evidence.source_ids), error=evidence.error)
                    if 'CROSS_RELEASE_TTM' in flags:
                        component_usage[key].add(cut.isoformat())
        company_rows, _ = score_companies(selected_results, as_of=cut, sector_catalog=sectors,
                                         peer_results=peer_results, peer_sector_catalog=extended)
        decisions.extend(company_rows)
        monthly.append(dict(as_of=cut.isoformat(), eligible=sum(r['status']=='ELIGIBLE' for r in company_rows),
                            selected=sum(r['selected'] for r in company_rows)))
    write(OUTPUT/'metric_measurement_checks.csv', details)
    write(OUTPUT/'source_measurement_inventory.csv', list(reviews.values()))
    pending = [dict(row, affected_cut_count=len(component_usage[key])) for key,row in reviews.items()
               if (row['regime']=='unknown' or row['regime']=='translated_historical'
                   and not {'CFO_TTM','D_AND_A_TTM'}<=set(row['allowed_metrics'].split('|'))) and component_usage[key]]
    write(OUTPUT/'remaining_measurement_documents.csv', pending,
          fields=list(next(iter(reviews.values())))+['affected_cut_count'])
    write(OUTPUT/'company_scores.csv', decisions)
    write(OUTPUT/'monthly_summary.csv', monthly)
    # Use the batch exporter for the existing Decimal-preserving ratio CSV format.
    for cut in {r.as_of for r in results_rows}:
        RawRatioBatch(cut, sectors.company_codes+approved,
                      tuple(r for r in results_rows if r.as_of==cut)).write_csv(OUTPUT/'ratios'/f'{cut.date()}.csv')
    gaps_path = ROOT/'outputs/score_sensitivity/transitive_ttm_flag_gaps.csv'
    prior_gaps = []
    if gaps_path.exists():
        with gaps_path.open(encoding='utf-8-sig') as stream:
            prior_gaps = list(csv.DictReader(stream))
    recovered = []
    for old in prior_gaps:
        cut = datetime.fromisoformat(old['as_of']).isoformat()
        current = ratio_lookup[cut, old['company_code'], old['ratio_code']]
        if 'CROSS_RELEASE_TTM' not in current.flags:
            raise ValueError('Nested TTM warning still lost')
        recovered.append(dict(as_of=cut, company_code=old['company_code'], ratio_code=old['ratio_code'],
                              current_status=current.status.value, flags='|'.join(current.flags),
                              source_ids='|'.join(current.source_report_ids)))
    if recovered:
        write(OUTPUT/'ttm_warning_recovery.csv', recovered)
    baseline_spec = tomllib.loads((ROOT/'outputs/score_sensitivity/strategies/baseline.toml').read_text(encoding='utf-8'))
    current_spec = tomllib.loads((ROOT/'config/scoring_strategy.toml').read_text(encoding='utf-8'))
    weights_unchanged = baseline_spec['weights'] == current_spec['weights']
    if not weights_unchanged:
        raise ValueError('TTM validation must not silently change strategy weights')
    summary = dict(policy_version=POLICY_VERSION, strategy_version=current_spec['strategy']['version'],
        months=13, selection_companies=30,
        comparison_companies=list(approved), metric_statuses=dict(Counter(r['measurement_status'] for r in details)),
        source_inventory=len(reviews), reviewed_sources_in_use=sum(r['regime']!='unknown' for r in reviews.values()),
        missing_source_documents=len(pending), corrected_prior_warning_rows=len(prior_gaps),
        decision_statuses=dict(Counter(r['status'] for r in decisions)), selected=sum(r['selected'] for r in decisions),
        weights_unchanged=weights_unchanged,
        reconstruction_equations_verified=reconstruction_count,
        purchasing_power_rescaling_performed=any(r['measurement_status']=='REBASED' for r in details),
        price_index_review_sha256=hashlib.sha256((ROOT/'config/price_index_reviews.toml').read_bytes()).hexdigest(),
        fx_measurement_review_sha256=hashlib.sha256((ROOT/'config/fx_measurement_reviews.json').read_bytes()).hexdigest(),
        materiality_policy_sha256=hashlib.sha256((ROOT/'config/materiality_policy.toml').read_bytes()).hexdigest(),
        review_config_sha256=hashlib.sha256((ROOT/'config/report_measurement_reviews.toml').read_bytes()).hexdigest())
    (OUTPUT/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    parse_no_arguments(__doc__)
    run_main(main)

"""Review explicit dated purchasing-power headers in already archived KAP PDFs."""
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
from src.cli import parse_no_arguments, run_main
from src.providers.measurement_basis import header_proves_restated_date, policy_proves_nominal_date, policy_proves_restated_date

ROOT = Path(__file__).resolve().parents[2]


def main():
    from src.providers.kap_dataset import load_financial_reports
    from src.providers.peer_universe import load_peer_data
    from src.sectors import load_sector_catalog
    reports = load_financial_reports(ROOT/'data/BIST30_KAP_2025-10-23_asof_2026-10-23')
    _, _, peers = load_peer_data(load_sector_catalog())
    reports += peers
    rows = []
    for report in reports:
        # Only inspect existing archived documents, including ASTOR's existing
        # reports; this does not resume the paused historical-source search.
        folder = ROOT/'data/financial_notes'/report.company_ticker/report.source_report_id
        pdf, parent, pages, evidence_path = (folder/'financial_report.pdf', folder/'notice.html',
                                            folder/'pages.json', folder/'evidence.json')
        if not evidence_path.exists():
            folder = ROOT/'data/peer_financials/reviews'/report.company_ticker
            pdf, parent, pages, evidence_path = (folder/'annual.pdf', folder/'notice.html',
                                                folder/'pages.json', folder/'evidence.json')
        if not all(p.exists() for p in (pdf, parent, pages, evidence_path)):
            continue
        evidence = json.loads(evidence_path.read_text(encoding='utf-8'))
        if str(evidence.get('report_id')) != report.source_report_id:
            continue
        if evidence.get('company_code', evidence.get('ticker')) != report.company_ticker:
            continue
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        parent_sha = hashlib.sha256(parent.read_bytes()).hexdigest()
        if (sha != evidence.get('sha256', evidence.get('pdf_sha256'))
                or parent_sha != evidence['parent_sha256'] or evidence['parent_url'] != report.source_url):
            raise ValueError('Archived measurement source identity/hash mismatch')
        if 'scope' in evidence and evidence['scope'] != ('consolidated' if report.is_consolidated else 'solo'):
            continue
        # The peer annual archive is the consolidated document for OZKGY.
        if 'scope' not in evidence and report.company_ticker == 'OZKGY' and not report.is_consolidated:
            continue
        extracted = json.loads(pages.read_text(encoding='utf-8'))
        match = next((p for p in extracted
                      if header_proves_restated_date(p['text'], report.period_end)), None)
        regime = 'restated'
        evidence_kind = 'header'
        if match is None:
            match = next((p for p in extracted if policy_proves_restated_date(p['text'], report.period_end)), None)
            if match is not None:
                evidence_kind = 'dated_policy'
        if match is None:
            match = next((p for p in extracted if policy_proves_nominal_date(p['text'], report.period_end)), None)
            regime = 'nominal'
        if match is None or report.currency != 'TRY':
            continue
        rows.append(dict(company_code=report.company_ticker, report_id=report.source_report_id,
            period_end=report.period_end.isoformat(), scope='consolidated' if report.is_consolidated else 'solo',
            currency=report.currency, unit_multiplier=report.unit_multiplier,
            published_at=report.published_at.isoformat(), regime=regime,
            measurement_date=report.period_end.isoformat() if regime=='restated' else '', basis_page=match['page'],
            source_url=evidence['source_url'], parent_url=report.source_url,
            pdf_path=pdf.relative_to(ROOT).as_posix(), parent_path=parent.relative_to(ROOT).as_posix(),
            pages_path=pages.relative_to(ROOT).as_posix(), sha256=sha, parent_sha256=parent_sha,
            pages_sha256=hashlib.sha256(pages.read_bytes()).hexdigest()))
        if regime == 'restated' and evidence_kind == 'dated_policy':
            rows[-1]['basis_evidence_kind'] = evidence_kind
    text = ['schema_version = 1', '# Explicit dated KAP purchasing-power captions/policies; no nominal default.']
    for row in rows:
        text.append('\n[[reviews]]')
        text.extend(f'{key} = {json.dumps(value, ensure_ascii=False)}' for key, value in row.items())
    (ROOT/'config/report_measurement_reviews.toml').write_text('\n'.join(text)+'\n', encoding='utf-8')
    print(json.dumps(dict(reviewed_sources=len(rows), companies=sorted({r['company_code'] for r in rows}))))


if __name__ == '__main__':
    parse_no_arguments(__doc__)
    run_main(main)

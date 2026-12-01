"""Extract and reconcile CPI levels and displayed factors from reviewed KAP reports."""
import csv
from datetime import date
import json
from pathlib import Path
import tomllib

from src.cli import parse_no_arguments, run_main
from src.providers.price_index import extract_cpi_table

ROOT = Path(__file__).resolve().parents[2]


def main():
    sources = tomllib.loads((ROOT/'config/report_measurement_reviews.toml').read_text(encoding='utf-8'))['reviews']
    accepted, audit = [], []
    for source in sources:
        if source['regime'] != 'restated':
            continue
        for page in json.loads((ROOT/source['pages_path']).read_text(encoding='utf-8')):
            result = extract_cpi_table(page['text'], date.fromisoformat(source['period_end']))
            if result is None:
                continue
            audit.append(dict(company_code=source['company_code'], report_id=source['report_id'],
                page=page['page'], status=result['status'], reason=result['reason']))
            if result['status'] == 'VERIFIED':
                accepted.append(dict(**{k:source[k] for k in ('company_code','report_id','published_at','source_url','parent_url',
                    'pdf_path','parent_path','pages_path','sha256','parent_sha256','pages_sha256')},
                    index_page=page['page'], table_target=source['period_end'], observations=result['observations']))
                break
    lines = ['schema_version = 1', '# Each conversion uses two levels from a single dated official KAP table.']
    for row in accepted:
        observations = row['observations']
        lines.append('\n[[reviews]]')
        lines.extend(f'{k}={json.dumps(v, ensure_ascii=False)}' for k,v in row.items() if k!='observations')
        lines.append('observations = ['+', '.join('{'+', '.join(f'{k}={json.dumps(v)}' for k,v in o.items())+'}'
                                                  for o in observations)+']')
    (ROOT/'config/price_index_reviews.toml').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    folder=ROOT/'outputs/ttm_price_index_review';folder.mkdir(parents=True, exist_ok=True)
    if audit:
        with (folder/'table_checks.csv').open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(audit[0]));writer.writeheader();writer.writerows(audit)
    print(json.dumps(dict(verified_tables=len(accepted), rejected_tables=sum(r['status']=='REJECTED' for r in audit))))


if __name__=='__main__':
    parse_no_arguments(__doc__)
    run_main(main)

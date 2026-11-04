"""Offline evidence inventory for the thirty outstanding FX-report reviews."""
import csv
import json
from pathlib import Path
import re

from src.providers.price_index import normalized

ROOT=Path(__file__).resolve().parents[1]
OUTPUT=ROOT/'outputs/fx_ttm_review'


def main():
    with (ROOT/'outputs/ttm_source_collection/required_sources.csv').open(encoding='utf-8-sig') as stream:
        rows=[r for r in csv.DictReader(stream) if r['company_code'] in {'ENKAI','EREGL','PGSUS','TAVHL','THYAO'}]
    OUTPUT.mkdir(parents=True,exist_ok=True)
    matches=[]
    for row in rows:
        pages=json.loads((ROOT/'outputs/financial_notes'/row['company_code']/row['report_id']/'pages.json').read_text(encoding='utf-8'))
        lines=[]
        for page in pages:
            if page['page']>40:continue
            plain=' '.join(normalized(page['text']).split())
            snippets=[m.group(0) for m in re.finditer(
                r'.{0,90}(?:gelir ve gider|kar veya zarar tabl|nakit akis).{0,220}(?:kur|cevr).{0,120}',plain)]
            lines.extend(f"page {page['page']}: {s}" for s in snippets)
        matches.append(f"{row['company_code']} {row['report_id']} {row['period_end']}\n"+'\n'.join(lines))
    (OUTPUT/'method_matches.txt').write_text('\n\n'.join(matches),encoding='utf-8')
    print('\n\n'.join(matches))


if __name__=='__main__':main()

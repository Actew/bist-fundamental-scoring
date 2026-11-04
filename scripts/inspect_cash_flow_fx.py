"""Search archived FX filings for explicit cash translation and D&A corroboration."""
import json
from pathlib import Path
import re

from src.providers.kap_dataset import load_financial_reports
from src.providers.fx_measurement import compact

ROOT=Path(__file__).resolve().parents[1]


def main():
    reviews=json.loads((ROOT/'config/fx_measurement_reviews.json').read_text(encoding='utf-8'))['reviews']
    reports={r.source_report_id:r for r in load_financial_reports(ROOT/'outputs/BIST30_KAP_2025-10-23_asof_2026-10-23')}
    output=[]
    for row in reviews:
        report=reports[row['report_id']]
        pages=json.loads((ROOT/row['documents'][0]['pages_path']).read_text(encoding='utf-8'))
        da=next(i for i in report.items if i.item_code=='DEPRECIATION_AND_AMORTIZATION')
        token=f'{da.value:,.0f}'.replace(',','.')
        matches=[]
        for p in pages:
            text=p['text'];plain=compact(text)
            for match in re.finditer(re.escape(token),text):
                if 'nakitakis' not in compact(text[:550]):
                    matches.append(dict(kind='DA_AMOUNT',page=p['page'],text=text[max(0,match.start()-250):match.end()+120]))
            for match in re.finditer(r'(?:nakitakis|nakitakim).{0,350}(?:kur|cevr)',plain):
                matches.append(dict(kind='CASH_POLICY',page=p['page'],text=match.group(0)))
        output.append(dict(company_code=row['company_code'],report_id=row['report_id'],da=str(da.value),matches=matches))
    target=ROOT/'outputs/fx_ttm_review/cash_flow_deep_search.json'
    target.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    for row in output:
        print(row['company_code'],row['report_id'],'DA',row['da'],
              [(m['kind'],m['page']) for m in row['matches'] if m['kind']=='DA_AMOUNT'])


if __name__=='__main__':main()

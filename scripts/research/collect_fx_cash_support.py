"""Archive two official English counterparts to clarify outstanding CF policies."""
import hashlib
import json
from pathlib import Path
from pypdf import PdfReader
from scripts.collect_peer_financials import CarefulClient
from scripts.archive_capital_support import pdf_payload


def main():
    client=CarefulClient(Path('.cache/kap'))
    for company,rid,marker in [('THYAO','1565996','İng'),('PGSUS','1605480',' EN.')]:
        source=Path('outputs/financial_notes')/company/rid
        links=json.loads((source/'attachments.json').read_text(encoding='utf-8'))
        candidates={r['url']:r for r in links if marker in r['label']}
        if len(candidates)!=1:raise ValueError('Ambiguous official English counterpart')
        link=next(iter(candidates.values()))
        folder=Path('outputs/fx_cash_support')/company/rid;folder.mkdir(parents=True,exist_ok=True)
        pdf=folder/'english_report.pdf'
        if not pdf.exists():
            response=client.request('GET',link['url']).content
            content=pdf_payload(response)
            pdf.write_bytes(content)
            (folder/'response.bin').write_bytes(response)
        pages=folder/'pages.json'
        if not pages.exists():pages.write_text(json.dumps([dict(page=i+1,text=p.extract_text() or '') for i,p in enumerate(PdfReader(pdf).pages)],ensure_ascii=False),encoding='utf-8')
        proof=dict(source_url=link['url'],label=link['label'],parent_path=(source/'notice.html').as_posix(),
                   parent_sha256=hashlib.sha256((source/'notice.html').read_bytes()).hexdigest(),
                   sha256=hashlib.sha256(pdf.read_bytes()).hexdigest())
        (folder/'evidence.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
        print(company,rid,'ARCHIVED',flush=True)


if __name__=='__main__':main()

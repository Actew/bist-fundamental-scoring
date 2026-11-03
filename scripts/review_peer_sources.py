"""Archive dated 2024 annual KAP notices for the seven candidate reviews."""
import json
from pathlib import Path
from bs4 import BeautifulSoup
from scripts.collect_peer_financials import CarefulClient, ROOT

ANNUAL = {'GARFA':1384762,'LIDFA':1394194,'AGHOL':1401791,'ALARK':1403943,
          'DOHOL':1400523,'KLGYO':1397833,'OZKGY':1403913}


def main():
    from scripts.archive_capital_support import pdf_payload
    from scripts.build_bist30_kap_dataset import sha256
    from pypdf import PdfReader
    client=CarefulClient(Path('.cache/kap'))
    for ticker,rid in ANNUAL.items():
        folder=ROOT/'reviews'/ticker;folder.mkdir(parents=True,exist_ok=True)
        metadata=[]
        for cache in Path('.cache/kap/disclosures').glob('2025-01-01*.json'):
            metadata.extend(r for r in json.loads(cache.read_text(encoding='utf-8')) if r.get('disclosureIndex')==rid)
        if not metadata or any(ticker not in str(r.get('stockCodes','')).replace(',',' ').split()
                               or r.get('year')!=2024 or r.get('period')!=4
                               or r.get('subject')!='Finansal Rapor' for r in metadata):
            raise ValueError(f'Annual financial filing identity not verified: {ticker} {rid}')
        url=f'https://www.kap.org.tr/tr/Bildirim/{rid}'
        parent=folder/'notice.html'
        if not parent.exists():parent.write_bytes(client.request('GET',url).content)
        soup=BeautifulSoup(parent.read_bytes(),'html.parser')
        links=[dict(label=a.get_text(' ',strip=True),url=a['href']) for a in soup.find_all('a',href=True) if '/api/file/download/' in a['href']]
        (folder/'attachments.json').write_text(json.dumps(links,ensure_ascii=False,indent=2),encoding='utf-8')
        # Explicitly select a Turkish report; index all links for manual verification.
        candidates=[a for a in links if not any(k in a['label'].lower() for k in ['eng','english','cmb'])]
        if not candidates:
            print(ticker,'no Turkish PDF found',flush=True);continue
        link=candidates[0];pdf=folder/'annual.pdf'
        if not pdf.exists():
            body=client.request('GET',link['url']).content
            (folder/'annual.response.bin').write_bytes(body);pdf.write_bytes(pdf_payload(body))
        (folder/'pages.json').write_text(json.dumps([dict(page=i+1,text=p.extract_text() or '') for i,p in enumerate(PdfReader(pdf).pages)],ensure_ascii=False),encoding='utf-8')
        evidence=dict(ticker=ticker,report_id=rid,parent_url=url,parent_sha256=sha256(parent),source_url=link['url'],pdf_sha256=sha256(pdf))
        (folder/'evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
        print(ticker,'annual review source archived',flush=True)


if __name__=='__main__':main()

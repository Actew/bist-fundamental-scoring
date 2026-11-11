"""Archive seven comparison candidates separately from the fixed BIST30 universe."""
import csv
import json
import re
import time
import zipfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
import requests

from scripts.build_bist30_kap_dataset import KapClient, quarter_slices, parse_publish_date, iso_istanbul, report_scope, extract_statements, sha256, PERIODS, PERIOD_ENDS, STATEMENTS, KAP_COMPANY_CODE_OVERRIDES
from scripts.collect_capital_scope import retry_not_before
from src.providers.kap_capital import ISTANBUL

TICKERS = ('GARFA','LIDFA','AGHOL','ALARK','DOHOL','KLGYO','OZKGY')
EXPECTED_CODES = dict(GARFA='959',LIDFA='1509',AGHOL='1131',ALARK='846',DOHOL='919',KLGYO='1541',OZKGY='1575')
ROOT = Path('outputs/peer_financials')


class CarefulClient(KapClient):
    def get_company(self,ticker):
        if ticker not in EXPECTED_CODES:raise ValueError('Unreviewed peer identity')
        KAP_COMPANY_CODE_OVERRIDES[ticker]=EXPECTED_CODES[ticker]
        member=super().get_company(ticker)
        if str(member['companyCode'])!=EXPECTED_CODES[ticker]:raise ValueError('Peer company identity mismatch')
        return member

    def request(self, method, url, **kwargs):
        gate = Path('outputs/kap_capital_scope/access_status.json')
        if gate.exists() and datetime.now(ISTANBUL) < datetime.fromisoformat(json.loads(gate.read_text())['retry_not_before']):
            raise RuntimeError('KAP cooldown active')
        response = self.session.request(method, url, timeout=(15,90), **kwargs)
        if response.status_code in (403,429):
            now = datetime.now(ISTANBUL)
            gate.parent.mkdir(parents=True, exist_ok=True)
            gate.write_text(json.dumps(dict(status_code=response.status_code, observed_at=now.isoformat(),
                retry_not_before=retry_not_before(response.headers.get('Retry-After',''),now).isoformat())),encoding='utf-8')
            raise RuntimeError(f'KAP HTTP {response.status_code}; no retry')
        response.raise_for_status()
        time.sleep(6)
        return response

    def request_json(self, method, url, **kwargs):
        return json.loads(self.request(method,url,**kwargs).content.decode('utf-8'))


def main():
    ROOT.mkdir(parents=True,exist_ok=True)
    client = CarefulClient(Path('.cache/kap'))
    KAP_COMPANY_CODE_OVERRIDES.update(EXPECTED_CODES)
    members = {}
    for ticker in TICKERS:
        members[ticker] = client.get_company(ticker)
        if str(members[ticker]['companyCode']) != EXPECTED_CODES[ticker]:
            raise ValueError(f'Company identity mismatch: {ticker}')
        print('Member',ticker,flush=True)
    disclosures = []
    for start,end in quarter_slices(date(2023,1,1),date(2026,10,23)):
        disclosures.extend(client.get_disclosures([m['mkkMemberOid'] for m in members.values()],start,end))
        print('Metadata through',end,flush=True)
    meta = {int(r['disclosureIndex']):r for r in disclosures if r.get('disclosureClass')=='FR'}
    (ROOT/'disclosures.json').write_text(json.dumps(disclosures,ensure_ascii=False,indent=2),encoding='utf-8')
    (ROOT/'members.json').write_text(json.dumps(members,ensure_ascii=False,indent=2),encoding='utf-8')
    records = []
    for archive in sorted(Path('.cache/kap/period_zips').glob('*.zip')):
        with zipfile.ZipFile(archive) as z:
            for entry in z.namelist():
                m = re.match(r'^(.+)_(\d+)_(\d{4})_([1-4])\.xls$',Path(entry).name,re.I)
                if not m:
                    continue
                ticker = next((t for t in TICKERS if re.search(rf'(?:^|-){t}(?:$|-)',m[1].upper())),None)
                if ticker is None:
                    continue
                rid,year,period = map(int,m.group(2,3,4))
                info = meta.get(rid)
                if info and (ticker not in str(info.get('stockCodes','')).replace(',',' ').split()
                             or info.get('year')!=year or info.get('period')!=period):
                    raise ValueError(f'Archive/notice identity mismatch {ticker} {rid}')
                published = parse_publish_date(info.get('publishDate')) if info else None
                if published is None or published.date()>date(2026,10,23):
                    continue
                folder = ROOT/'reports'/ticker/str(year)/PERIODS[period]/str(rid)
                folder.mkdir(parents=True,exist_ok=True)
                raw = folder/'report.xls'
                if not raw.exists():
                    raw.write_bytes(z.read(entry))
                elif raw.read_bytes()!=z.read(entry):
                    raise ValueError(f'Existing raw source differs from cached official archive: {rid}')
                unit,scope,consolidated = report_scope(raw)
                extracted = extract_statements(raw,folder)
                if consolidated is None:
                    raise ValueError(f'Unknown scope {rid}')
                records.append(dict(ticker=ticker,year=year,period=period,rid=rid,published=published,
                                    scope='consolidated' if consolidated else 'solo',unit=unit,
                                    raw=raw,extracted=extracted,info=info))
        print('Cached archive processed',archive.name,flush=True)
    versions = defaultdict(int)
    manifest=[]
    for r in sorted(records,key=lambda r:(r['ticker'],r['year'],r['period'],r['scope'],r['published'],r['rid'])):
        key=(r['ticker'],r['year'],r['period'],r['scope']);versions[key]+=1
        for statement in STATEMENTS:
            paths=r['extracted'].get(statement,[])
            for path in paths or [None]:
                month,day=PERIOD_ENDS[r['period']]
                manifest.append(dict(company_code=r['ticker'],company_name=members[r['ticker']]['title'],
                    financial_period=f"{r['year']}-{PERIODS[r['period']]}",period_end=date(r['year'],month,day).isoformat(),
                    report_publication_datetime=iso_istanbul(r['published']),statement_type=statement,
                    consolidation_scope=r['scope'],version=versions[key],correction_status=r['info'].get('modifyStatus') or '',
                    kap_disclosure_index=r['rid'],source_url=f"https://www.kap.org.tr/tr/Bildirim/{r['rid']}",
                    raw_file=r['raw'].relative_to(ROOT).as_posix(),csv_file=path.relative_to(ROOT).as_posix() if path else '',
                    presentation_currency_unit=r['unit'],raw_sha256=sha256(r['raw']),
                    download_status='downloaded' if path else 'raw_downloaded_csv_extract_missing',error=''))
    with (ROOT/'manifest.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(manifest[0]));writer.writeheader();writer.writerows(manifest)
    (ROOT/'members.json').write_text(json.dumps(members,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Archived',len(records),'financial filings;',len(manifest),'statement rows',flush=True)


if __name__=='__main__':
    main()

"""Source-reviewed comparison-only companies; never extend selection universe."""
import csv
from dataclasses import replace
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import tomllib
from types import MappingProxyType

from src.file_io import data_path
from src.providers.kap_dataset import load_financial_reports
from src.sectors.catalog import CompanySectorRecord

ROOT = Path(__file__).resolve().parents[2]
REVIEWS = ROOT/'config/peer_company_reviews.toml'
DATASET = ROOT/'data/peer_financials'


def load_peer_data(base_catalog, *, reviews_path=REVIEWS, dataset=DATASET):
    dataset=data_path(dataset)
    config=tomllib.loads(Path(reviews_path).read_text(encoding='utf-8'))
    if config.get('schema_version')!=1:raise ValueError('Unsupported peer schema')
    for file,field in [('manifest.csv','manifest_sha256'),('disclosures.json','disclosures_sha256')]:
        if hashlib.sha256((Path(dataset)/file).read_bytes()).hexdigest()!=config['archive'][field]:
            raise ValueError('Peer archive differs from reviewed snapshot')
    reviews=config['companies']
    metadata=json.loads((Path(dataset)/'disclosures.json').read_text(encoding='utf-8'))
    reports=load_financial_reports(dataset,supplemental_reviews_path=None)
    history=dict(base_catalog.history_by_ticker)
    approved=[]
    for row in reviews:
        if row['status']!='APPROVED_WITH_CAUTION':continue
        ticker=row['company_code']
        if ticker in history:raise ValueError('Peer may not be a selection constituent')
        matches=[m for m in metadata if str(m.get('disclosureIndex'))==row['source_report_id']]
        publication=datetime.fromisoformat(row['source_published_at'])
        if (not matches or any(ticker not in str(m.get('stockCodes','')).replace(',',' ').split()
                              or m.get('year')!=2024 or m.get('period')!=4
                              or m.get('subject')!='Finansal Rapor'
                              or m.get('publishDate')!=publication.strftime('%d.%m.%Y %H:%M:%S') for m in matches)):
            raise ValueError(f'Unverified peer classification source: {ticker}')
        start,end=date.fromisoformat(row['valid_from']),date.fromisoformat(row['valid_to'])
        if publication.date()>start or end<=start:
            raise ValueError('Classification source was not available before validity')
        folder=Path(dataset)/'reviews'/ticker
        evidence=json.loads((folder/'evidence.json').read_text(encoding='utf-8'))
        if evidence['ticker']!=ticker or str(evidence['report_id'])!=row['source_report_id']:
            raise ValueError('Peer review identity mismatch')
        for filename,field in [('annual.pdf','pdf_sha256'),('notice.html','parent_sha256')]:
            actual=hashlib.sha256((folder/filename).read_bytes()).hexdigest()
            if actual!=row[field] or evidence[field]!=actual:
                raise ValueError(f'Peer review source changed: {ticker}')
        history[ticker]=(CompanySectorRecord(ticker,row['name'],row['sector_group'],
            row['subsector'],start,end,'reviewed_comparison_only','KAP',row['parent_url'],row['notes']),)
        approved.append(ticker)
    # Raw table checks are independent of classification-note checks.
    with (Path(dataset)/'manifest.csv').open(encoding='utf-8-sig',newline='') as stream:
        manifest=list(csv.DictReader(stream))
    seen=set()
    for row in manifest:
        if row['company_code'] not in approved or row['raw_file'] in seen:continue
        seen.add(row['raw_file'])
        if hashlib.sha256((Path(dataset)/row['raw_file']).read_bytes()).hexdigest()!=row['raw_sha256']:
            raise ValueError('Peer raw statement hash mismatch')
    return replace(base_catalog,history_by_ticker=MappingProxyType(history)),tuple(approved),reports

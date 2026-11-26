"""Isolated balance comparison. No database imports and no strategy changes."""
from dataclasses import asdict
from decimal import Decimal
from html import escape
import json
from pathlib import Path

from src.file_io import data_path, digest, read_csv, write_csv
from src.normalization.financial_items import FinancialItemMapper
from src.providers.data import FinancialReportData
from src.providers.forinvest import load_balance_snapshots
from src.providers.kap_dataset import iter_manifest_records, load_statement_items
from src.ratios.financial_ratios import RawRatioEngine
from src.ratios.metrics import MetricIssue, MetricSnapshot, MetricValue, build_metric_snapshot
from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog


DEFAULT_VERSION_REVIEWS = Path(__file__).resolve().parents[2] / 'config/financial_version_reviews.json'


def load_reviewed_balance_versions(*, reviews_path=DEFAULT_VERSION_REVIEWS, archive_root=None):
    """Load original, later comparative and observed provider versions separately.

    Only explicitly reviewed balance cells are loaded. This is an isolated
    ledger, not a replacement for complete KAP reports or permission to import
    provider figures into a historical strategy.
    """
    import csv
    from dataclasses import replace
    from datetime import date, datetime
    from bs4 import BeautifulSoup
    from src.normalization.numbers import parse_financial_number
    from src.normalization.financial_items import normalize_item_name
    from src.providers.data import FinancialItemData
    from src.providers.forinvest import BALANCE_LINES, read_forinvest_archive, statement_periods
    from src.providers.kap_dataset import load_financial_reports
    from src.providers.measurement_basis import resolve_measurement_basis, header_proves_restated_date
    from src.services.point_in_time import report_known_at

    root = Path(archive_root or Path(__file__).resolve().parents[2]).resolve()
    config = json.loads(Path(reviews_path).read_text(encoding='utf-8'))
    if config.get('schema_version') != 1 or config.get('scope') != 'REVIEWED_BALANCE_ITEMS_ONLY_NO_ACTIVE_IMPORT':
        raise ValueError('Unsupported financial version review registry')

    def source(name):
        path = data_path(name, root=root)
        if not path.is_relative_to(root) or name not in config['source_sha256'] or digest(path) != config['source_sha256'][name]:
            raise ValueError('Financial version source hash/path mismatch')
        return path

    for name in config['source_sha256']:
        source(name)
    source(config['kap_dataset'] + '/manifest.csv')
    originals = load_financial_reports(data_path(config['kap_dataset'], root=root), supplemental_reviews_path=None)
    comparisons = read_csv(source(config['comparison_path']))
    mapper = FinancialItemMapper.from_csv()
    wanted = set(config['item_xbrl_tags'])
    provider_values = {}
    provider_sources = {}
    for company, name in config['forinvest_archives'].items():
        archive = read_forinvest_archive(source(name))
        if archive['request'].get('consolidated') is not True:
            raise ValueError('Reviewed versions require the explicit consolidated request')
        provider_sources[company] = archive
        for code, term, end, lines in statement_periods(archive):
            if code != company:
                continue
            for item_code, label in BALANCE_LINES.values():
                hits = [r for r in lines if normalize_item_name(r['description']) == normalize_item_name(label)]
                if len(hits) == 1 and hits[0].get('value') is not None:
                    provider_values[company, term, item_code] = Decimal(str(hits[0]['value']))
    result = []
    seen = set()
    for review in config['reviews']:
        company, year = review['company_code'], review['year']
        period_end = date.fromisoformat(review['period_end'])
        measurement = date.fromisoformat(review['measurement_date'])
        filing_end = date.fromisoformat(review['source_filing_period_end'])
        published = datetime.fromisoformat(review['origin_published_at'])
        key = company, period_end
        if key in seen or review['scope'] != 'consolidated' or review['currency'] != 'TRY' or review['measurement_regime'] != 'restated':
            raise ValueError('Duplicate or unsupported reviewed version identity')
        seen.add(key)
        if (period_end != date(year, 12, 31) or review['period'] != 'FY' or measurement != filing_end
                or filing_end <= period_end or published.tzinfo is None or published.date() < filing_end
                or review['source_url'] != 'https://www.kap.org.tr/tr/Bildirim/' + review['origin_report_id']):
            raise ValueError('Conflicting accounting, source filing or publication dates')
        pages = json.loads(source(review['pages_path']).read_text(encoding='utf-8'))
        header = next(p['text'] for p in pages if p['page'] == review['basis_page'])
        if not header_proves_restated_date(header, measurement):
            raise ValueError('Unverified version measurement date')
        matches = [r for r in originals if r.company_ticker == company and r.year == year and r.period == 'FY' and r.is_consolidated]
        if len(matches) != 1:
            raise ValueError('Original financial version is ambiguous')
        original = matches[0]
        basis = resolve_measurement_basis(original, archive_root=root)
        original = replace(original, items=tuple(i for i in original.items if i.statement_type == 'balance_sheet' and i.item_code in wanted),
            value_origin='current_period', version_id=f'KAP:{original.source_report_id}:current:{period_end}',
            source_filing_period_end=period_end, origin_published_at=original.published_at,
            measurement_regime=basis.regime, measurement_date=basis.measurement_date, measurement_evidence=basis.source_ids)
        if {i.item_code for i in original.items} != wanted:
            raise ValueError('Incomplete reviewed original balance items')
        values = {}
        if review['values_format'] == 'kap_csv_comparative':
            with source(review['values_path']).open(encoding='utf-8-sig', newline='') as stream:
                cells = list(csv.reader(stream))
            if str(period_end.year) not in cells[0][2]:
                raise ValueError('Comparative accounting year differs from CSV header')
            for row in cells:
                if len(row) > 4:
                    code = mapper.standard_code('balance_sheet', row[1])
                    if code in wanted and row[4].strip():
                        if code in values:
                            raise ValueError('Duplicate reviewed balance item')
                        values[code] = parse_financial_number(row[4])
        elif review['values_format'] == 'kap_html_comparative':
            tags = {v: k for k, v in config['item_xbrl_tags'].items()}
            soup = BeautifulSoup(source(review['values_path']).read_bytes(), 'html.parser')
            for tr in soup.find_all('tr'):
                cells = [' '.join(c.get_text(' ', strip=True).split()) for c in tr.find_all(['td', 'th'], recursive=False)]
                if len(cells) == 6 and cells[0].split('|')[0] in tags:
                    code = tags[cells[0].split('|')[0]]
                    if code in values:
                        raise ValueError('Duplicate reviewed XBRL balance tag')
                    values[code] = parse_financial_number(cells[5])
        else:
            raise ValueError('Unknown version source table format')
        if set(values) != wanted or any(v is None for v in values.values()):
            raise ValueError('Incomplete later comparative balance items')
        evidence = tuple(str(source(review[k])) + '#sha256=' + digest(source(review[k])) for k in ('values_path', 'pdf_path', 'parent_path'))
        revision_id = f"KAP:{review['origin_report_id']}:comparative:{period_end}"
        revised = replace(original, source_name='KAP_REVIEWED_COMPARATIVE', source_report_id=revision_id,
            source_url=review['source_url'], version=original.version+1, version_id=revision_id,
            value_origin='comparative_period', source_filing_period_end=filing_end,
            published_at=published, available_at=published, origin_published_at=published,
            measurement_regime='restated', measurement_date=measurement, measurement_evidence=evidence,
            unit_multiplier=review['unit_multiplier'],
            items=tuple(FinancialItemData('balance_sheet', c, c, v, period_end=period_end) for c, v in sorted(values.items())))
        term = f'{year}-12'
        check_rows = [r for r in comparisons if r['company_code'] == company and r['provider_term'] == term]
        if len(check_rows) != len(wanted):
            raise ValueError('No complete item-level version review')
        for row in check_rows:
            code = row['item_code']
            if (Decimal(row['forinvest_value']) != values[code]*revised.unit_multiplier
                    or provider_values[company, term, code] != Decimal(row['forinvest_value'])
                    or row['later_kap_report_id'] != review['origin_report_id']
                    or row['later_kap_published_at'] != published.isoformat()):
                raise ValueError('Version source differs from reviewed amounts or publication')
        archive = provider_sources[company]
        snapshot_id = f"FORINVEST:{archive['sha256']}:{company}:{term}"
        # Value provenance is the matching KAP revision; provider availability
        # remains bounded by observation. The match does not backdate the API.
        observed = replace(revised, source_name='FORINVEST_REVIEWED_BALANCE_SNAPSHOT', source_report_id=snapshot_id,
            version_id=snapshot_id, available_at=max(published, archive['observed_at']),
            observed_at=archive['observed_at'], historical_version_certified=False,
            unit_multiplier=1, correction_status='REVIEWED_CELLS_ONLY_NOT_FULL_REPORT_CERTIFICATION',
            items=tuple(replace(i, value=provider_values[company, term, i.item_code]) for i in revised.items))
        for report in (original, revised, observed):
            report_known_at(report)
            result.append(report)
    return tuple(result)


def review_balance_versions(*, output, reviews_path=DEFAULT_VERSION_REVIEWS, archive_root=None, run_settings=None):
    """Produce a version ledger and the same monthly temporal selection as ratios."""
    from src.run_settings import load_run_settings
    from src.services.point_in_time import report_known_at, select_report_versions_as_of

    target = Path(output)
    if target.exists():
        raise FileExistsError('Use a new version-review output directory')
    reports = load_reviewed_balance_versions(reviews_path=reviews_path, archive_root=archive_root)
    settings = run_settings or load_run_settings()
    ledger = []
    for report in reports:
        for item in report.items:
            ledger.append(dict(company_code=report.company_ticker, accounting_period_end=report.period_end,
                statement_type=item.statement_type, item_code=item.item_code, value=item.value*report.unit_multiplier,
                currency=report.currency, consolidation_scope='consolidated' if report.is_consolidated else 'solo',
                version_id=report.version_id, source_name=report.source_name, source_report_id=report.source_report_id,
                value_origin=report.value_origin, source_filing_period_end=report.source_filing_period_end,
                published_at=report.published_at, origin_published_at=report.origin_published_at,
                observed_at=report.observed_at, available_at=report_known_at(report),
                measurement_regime=report.measurement_regime, measurement_date=report.measurement_date,
                historical_version_certified=report.historical_version_certified, source_url=report.source_url))
    groups = sorted({(r.company_ticker, r.period_end) for r in reports})
    monthly = []
    for cutoff in settings.cutoffs():
        for family in ('KAP', 'FORINVEST'):
            pool = tuple(r for r in reports if r.source_name.startswith(family))
            selected = {(r.company_ticker, r.period_end): r for r in select_report_versions_as_of(pool, cutoff)}
            for company, end in groups:
                chosen = selected.get((company, end))
                monthly.append(dict(as_of=cutoff, source_family=family, company_code=company, accounting_period_end=end,
                    status='KNOWN_VERSION_SELECTED' if chosen else 'NO_KNOWN_VERSION',
                    version_id=chosen.version_id if chosen else '', available_at=report_known_at(chosen) if chosen else '',
                    measurement_date=chosen.measurement_date if chosen else '', value_origin=chosen.value_origin if chosen else '',
                    source_report_id=chosen.source_report_id if chosen else ''))
    # Explicit before/at-publication checks catch backdating at the exact instant.
    boundaries = []
    from datetime import timedelta
    for report in reports:
        if report.value_origin != 'comparative_period':
            continue
        stamp = report_known_at(report)
        for label, cutoff in [('BEFORE', stamp-timedelta(microseconds=1)), ('AT', stamp)]:
            visible = select_report_versions_as_of((report,), cutoff)
            if bool(visible) != (label == 'AT'):
                raise AssertionError('Version knowledge boundary failed')
            boundaries.append(dict(version_id=report.version_id, source_name=report.source_name,
                as_of=cutoff, boundary=label, visible=bool(visible)))
    observed_by_id={r.version_id:r.observed_at for r in reports if not r.historical_version_certified}
    if any(r['status']=='KNOWN_VERSION_SELECTED' and r['version_id'] in observed_by_id
           and r['as_of']<observed_by_id[r['version_id']] for r in monthly):
        raise AssertionError('Provider version selected before observation')
    summary = dict(status='PASS_VERSION_AND_MEASUREMENT_LEDGER', report_versions=len(reports), balance_item_versions=len(ledger),
        monthly_rows=len(monthly), selection_cutoffs=len(settings.cutoffs()),
        provider_versions_used_before_observation=0, publication_boundary_checks=len(boundaries),
        missing_original_measurement_versions=sum(r.measurement_regime=='unknown' for r in reports if r.value_origin=='current_period'),
        active_import_allowed=False, database_writes=False, strategy_changed=False,
        registry_sha256=digest(Path(reviews_path)))
    target.mkdir(parents=True, exist_ok=False)
    write_csv(target/'balance_versions.csv', ledger)
    write_csv(target/'monthly_version_selection.csv', monthly)
    write_csv(target/'knowledge_boundaries.csv', boundaries)
    (target/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


def review_forinvest_collection(*, collection_root, output, kap_reference_root=None):
    """Export observed financial lines and daily candles without activating them.

    Publication events are separate evidence, never permission to backdate the
    currently observed figures. Provider fiscal labels are not confirmed ends.
    """
    from collections import Counter, defaultdict
    from calendar import monthrange
    from datetime import date, datetime
    from zoneinfo import ZoneInfo
    from src.market_sessions import expected_sessions
    from src.company_data_rules import fiscal_period,reviewed_trading_halts,forinvest_price_policy,DEFAULT_RULES
    from src.services.portfolio_policy import PortfolioPolicy,adjusted_interval_return
    from src.providers.forinvest import (read_forinvest_archive,statement_periods,
                                         daily_candles,ForInvestBalanceError)
    root,target=data_path(Path(collection_root)/'responses').parent,Path(output).resolve()
    if target.exists() or root==target or root.is_relative_to(target) or target.is_relative_to(root/'responses'):
        raise ValueError('Choose a new review directory outside the source files')
    plan=json.loads((root/'collection_plan.json').read_text(encoding='utf-8'))
    codes=tuple(plan['canonical_companies'])
    sectors=load_sector_catalog(universe_id=plan['universe_id'])
    sectors.company_registry.require_active(codes)
    if len(codes)!=len(set(codes)) or set(codes)-set(sectors.company_codes):
        raise ValueError('Collection companies differ from the registered universe')
    aliases=plan.get('provider_code_mapping',{})
    evidence_path=Path(__file__).resolve().parents[2]/'config/universe_evidence/bist50_2025_10_23.json'
    evidence=json.loads(evidence_path.read_text(encoding='utf-8'))
    approved=evidence['identity_changes']['mapping']
    if any(approved.get(provider)!=canonical for canonical,provider in aliases.items()):
        raise ValueError('Collection alias needs official identity evidence')
    canonical_by_provider={c:c for c in codes}
    canonical_by_provider.update({provider:canonical for canonical,provider in aliases.items()})
    expected=json.loads((root/'archive_sha256.json').read_text(encoding='utf-8'))
    original_count=len(expected)
    expected={Path(name).as_posix():value for name,value in expected.items()}
    if len(expected)!=original_count or any((root/name).resolve().parent!=(root/'responses') for name in expected):
        raise ValueError('Invalid archive receipt paths')
    paths=sorted((root/'responses').glob('*.json'))
    if set(expected)!={p.relative_to(root).as_posix() for p in paths}:
        raise ValueError('Archive inventory differs from recorded receipts')
    if any(digest(root/name)!=value for name,value in expected.items()):
        raise ValueError('ForInvest archive changed after collection')
    protected={str(root/name):value for name,value in expected.items()}
    protected.update({str(root/'collection_plan.json'):digest(root/'collection_plan.json'),
                      str(root/'archive_sha256.json'):digest(root/'archive_sha256.json'),
                      str(evidence_path):digest(evidence_path)})
    start,end=(date.fromisoformat(plan[k]) for k in ('price_start','price_end'))
    sessions=set(expected_sessions(start,end))
    halts=tuple(h for h in reviewed_trading_halts(company_codes=codes) if start<=h.session_date<=end)
    price_policy=forinvest_price_policy()
    protected[str(DEFAULT_RULES)]=digest(DEFAULT_RULES)
    for evidence in price_policy['evidence']:
        p=Path(__file__).resolve().parents[2]/evidence['path'];protected[str(p)]=evidence['sha256']
    first,last=(tuple(map(int,plan[k].split('-'))) for k in ('financial_period_start','financial_period_end'))
    terms=[f'{y}-{m}' for y in range(first[0],last[0]+1) for m in (3,6,9,12)
           if first<=(y,m)<=last]
    mapper=FinancialItemMapper.from_csv()
    sources,issues,prices,items,statements,publications=[],[],[],[],[],[]
    pub_keys=set();financial_presence=defaultdict(list);price_by_key={}

    def company(provider):
        if provider not in canonical_by_provider:
            raise ForInvestBalanceError('Unselected provider symbol: '+str(provider))
        return canonical_by_provider[provider]

    for path in paths:
        source=dict(source_path=str(path),source_sha256=digest(path),request_type='',status='OK',records=0,
                    upstream_limit_reached=False,observed_at='')
        try:
            a=read_forinvest_archive(path);request=a['request'];kind=request.get('type','daily_prices')
            source.update(request_type=kind,observed_at=a['observed_at'].isoformat())
            common=dict(source_id=a['sha256'],source_path=str(path),observed_at=a['observed_at'].isoformat())
            if kind=='announcements':
                meta=a['data'].get('meta',{})
                capped=meta.get('limitReached') is True or any(s.get('limitReached') is True for s in meta.get('sources',[]))
                source['upstream_limit_reached']=capped
                batch=[]
                for row in a['data'].get('data',[]):
                    provider=row['symbolCode'];code=company(provider)
                    if provider not in request['codes'] or type(row.get('isConsolidated')) is not bool:
                        raise ForInvestBalanceError('Unrequested or ambiguous publication event')
                    term=f"{row['year']}-{int(row['period'])*3}"
                    stamp=datetime.fromisoformat(row['announcementDate'])
                    if stamp.tzinfo is None:raise ForInvestBalanceError('Publication timestamp needs timezone')
                    day=stamp.astimezone(ZoneInfo('Europe/Istanbul')).date()
                    if not date.fromisoformat(request['from'])<=day<=date.fromisoformat(request['to']):
                        raise ForInvestBalanceError('Publication outside requested window')
                    if request.get('term') and term!=request['term']:
                        raise ForInvestBalanceError('Publication reporting term differs from request')
                    batch.append(dict(company_code=code,provider_code=provider,provider_term=term,
                        published_at=stamp.isoformat(),is_consolidated=row['isConsolidated'],
                        upstream_limit_reached=capped,**common))
                for row in batch:
                    key=tuple(row[k] for k in ('company_code','provider_term','published_at','is_consolidated'))
                    if key not in pub_keys:publications.append(row);pub_keys.add(key)
                source['records']=len(batch)
            elif kind=='daily_prices':
                batch=list(daily_candles(a))
                normalized=[]
                for row in batch:
                    code=company(row['provider_code']);day=row['session_date']
                    if not start<=day<=end:raise ForInvestBalanceError('Daily candle outside collection period')
                    if day>a['observed_at'].astimezone(ZoneInfo('Europe/Istanbul')).date():
                        raise ForInvestBalanceError('Future daily candle')
                    flags=row['quality_flags'].split('|') if row['quality_flags'] else []
                    if day not in sessions:flags.append('NOT_A_REVIEWED_EXCHANGE_SESSION')
                    key=code,day
                    if key in price_by_key:
                        flags.append('MULTIPLE_OBSERVED_PRICE_VERSIONS')
                        issues.append(dict(company_code=code,period=str(day),issue='MULTIPLE_OBSERVED_PRICE_VERSIONS',source_path=str(path)))
                    result=dict(company_code=code,**row,currency='',price_adjustment=price_policy['price_basis'],
                        dividend_basis='EMBEDDED',separate_dividend_cash_allowed=False,separate_capital_action_allowed=False,
                        raw_execution_allowed=False,price_policy_status=price_policy['validation_status'],
                        bar_period='1D',bar_timestamp_semantics='SESSION_LABEL_NOT_CLOSE_TIME',
                        historical_version_certified=False,**common)
                    result['quality_flags']='|'.join(flags)
                    normalized.append(result)
                for row in normalized:
                    prices.append(row);price_by_key[row['company_code'],row['session_date']]=row
                source['records']=len(batch)
            else:
                batch=list(statement_periods(a))
                normalized=[];metadata=[]
                statement_type={'balance':'balance_sheet','income':'income_statement','cashFlow':'cash_flow'}[kind]
                for provider,term,label_end,rows in batch:
                    code=company(provider)
                    if term not in terms:continue
                    fiscal_year,month=map(int,term.split('-'))
                    mapped=fiscal_period(code,fiscal_year,{3:'Q1',6:'H1',9:'Q3',12:'FY'}[month])
                    nonzero=sum(r.get('value') is not None and Decimal(str(r['value']))!=0 for r in rows)
                    metadata.append(dict(company_code=code,provider_code=provider,provider_term=term,
                        provider_term_end_label=date(fiscal_year,month,monthrange(fiscal_year,month)[1]),confirmed_period_end='',
                        fiscal_period_start=mapped.start,fiscal_period_end=mapped.end,
                        period_end_mapping='REVIEWED_ISSUER_CALENDAR',statement_type=statement_type,
                        requested_consolidated=request['consolidated'],scope_verified=False,
                        line_count=len(rows),nonzero_line_count=nonzero,currency='',source_unit_multiplier=1,
                        historical_version_certified=False,active_import_allowed=False,
                        value_origin='observed_snapshot',version_id=f"{a['sha256']}:{code}:{term}:{statement_type}",
                        available_at=a['observed_at'].isoformat(),published_at='',origin_published_at='',
                        source_filing_period_end='',measurement_regime='unknown',measurement_date='',**common))
                    for index,row in enumerate(rows):
                        value=row.get('value')
                        normalized.append(dict(company_code=code,provider_code=provider,provider_term=term,
                            statement_type=statement_type,line_code_id=row['lineCodeId'],item_name=row['description'],
                            reported_value=value,standard_code_candidate=mapper.standard_code(statement_type,row['description']) or '',
                            value_issue='MISSING_VALUE' if value is None else 'ZERO_REQUIRES_REVIEW' if value==0 else '',
                            source_id=a['sha256'],source_row=index))
                items.extend(normalized);statements.extend(metadata)
                for row in metadata:financial_presence[row['company_code'],row['provider_term'],row['statement_type']].append(row)
                source['records']=len(normalized)
        except (ValueError,KeyError,TypeError) as exc:
            source['status']='REJECTED_SOURCE'
            issues.append(dict(company_code='',period='',issue=str(exc),source_path=str(path)))
        sources.append(source)

    publication_lookup=defaultdict(list)
    for row in publications:
        publication_lookup[row['company_code'],row['provider_term'],row['is_consolidated']].append(row['published_at'])
    coverage=[]
    for code in codes:
        for term in terms:
            fiscal_year,month=map(int,term.split('-'))
            mapped=fiscal_period(code,fiscal_year,{3:'Q1',6:'H1',9:'Q3',12:'FY'}[month])
            row=dict(company_code=code,provider_term=term,confirmed_period_end='',
                fiscal_period_start=mapped.start,fiscal_period_end=mapped.end,
                period_ended_by_cutoff=mapped.end<=end,
                publication_times_consolidated='|'.join(sorted(publication_lookup[code,term,True])),
                publication_times_solo='|'.join(sorted(publication_lookup[code,term,False])),
                publication_search_complete=False,historical_version_certified=False,active_import_allowed=False)
            for kind in ('balance_sheet','income_statement','cash_flow'):
                candidates=financial_presence[code,term,kind]
                row[kind+'_present']=bool(candidates)
                row[kind+'_all_zero_or_blank']=bool(candidates) and all(c['nonzero_line_count']==0 for c in candidates)
                if len(candidates)>1:
                    issues.append(dict(company_code=code,period=term,issue='MULTIPLE_OBSERVED_FINANCIAL_SNAPSHOTS',source_path=''))
                if not candidates and mapped.end<=end:
                    issues.append(dict(company_code=code,period=term,issue='MISSING_'+kind.upper(),source_path=''))
            coverage.append(row)
    company_rows=[]
    for code in codes:
        days={day for c,day in price_by_key if c==code}
        no_trade={h.session_date for h in halts if h.company_code==code}
        missing=sorted(sessions-no_trade-days)
        for day in missing:issues.append(dict(company_code=code,period=str(day),issue='MISSING_DAILY_CANDLE',source_path=''))
        company_rows.append(dict(company_code=code,profile=sectors.profile_for_company(code,end).code,
            daily_candle_count=len(days & sessions),expected_daily_candles=len(sessions-no_trade),
            confirmed_nontrading_sessions=len(no_trade),
            missing_daily_dates='|'.join(map(str,missing)),
            **{kind+'_periods':sum(r[kind+'_present'] for r in coverage if r['company_code']==code)
               for kind in ('balance_sheet','income_statement','cash_flow')},
            requested_financial_periods=len(terms),
            expected_financial_periods=sum(r['period_ended_by_cutoff'] for r in coverage if r['company_code']==code),
            periods_with_consolidated_publication=sum(bool(r['publication_times_consolidated']) for r in coverage if r['company_code']==code)))
    adjusted_returns=[]
    for code in codes:
        first_row=price_by_key.get((code,start));last_row=price_by_key.get((code,end))
        if first_row is not None and last_row is not None:
            result=adjusted_interval_return(first_row['close'],last_row['close'],
                policy=PortfolioPolicy('1.0.0','EMBEDDED','CORPORATE_ACTION_ADJUSTED'))
            adjusted_returns.append(dict(company_code=code,start_date=start,end_date=end,**result))
    kap_comparisons=[];kap_scope=[]
    if kap_reference_root is not None:
        reference=Path(kap_reference_root).resolve()
        from types import SimpleNamespace
        from src.providers.forinvest import BALANCE_LINES,read_forinvest_archive,statement_periods
        from src.normalization.financial_items import normalize_item_name
        # Same labels can have different provider IDs in holding templates.
        # Compare only unique exact labels; never apply industrial bank ratios.
        for code in ('ALARK','DOHOL'):
            for term in terms:
                candidates=financial_presence[code,term,'balance_sheet']
                if code not in codes:continue
                review=dict(company_code=code,provider_term=term,status='',reason='')
                if len(candidates)!=1:
                    review.update(status='NO_UNIQUE_FORINVEST_SNAPSHOT',reason='No single observed balance snapshot')
                    kap_scope.append(review);continue
                try:
                    archive=read_forinvest_archive(candidates[0]['source_path'])
                    blocks=[b for b in statement_periods(archive) if b[0]==candidates[0]['provider_code'] and b[1]==term]
                    if len(blocks)!=1:raise ValueError('No unique exact provider company/term')
                    snapshot=SimpleNamespace(company_code=code,period_end=blocks[0][2],
                        requested_consolidated=archive['request']['consolidated'],observed_at=archive['observed_at'])
                    report,evidence=_kap_reference(reference,snapshot,mapper)
                except (ValueError,FileNotFoundError) as exc:
                    review.update(status='KAP_REFERENCE_UNAVAILABLE_OR_AMBIGUOUS',reason=str(exc))
                    kap_scope.append(review);continue
                review['status']='COMPARED';kap_scope.append(review)
                for item_code,label in BALANCE_LINES.values():
                    provider_matches=[r for r in blocks[0][3] if normalize_item_name(r['description'])==normalize_item_name(label)]
                    provider_value=Decimal(str(provider_matches[0]['value'])) if len(provider_matches)==1 and provider_matches[0].get('value') is not None else None
                    matches=[i for i in report.items if i.item_code==item_code or i.item_code.startswith(item_code+'__')]
                    value=matches[0].value*Decimal(report.unit_multiplier) if len(matches)==1 and matches[0].value is not None else None
                    status=('NO_UNAMBIGUOUS_KAP_VALUE' if value is None else 'NO_UNAMBIGUOUS_PROVIDER_VALUE' if provider_value is None
                            else 'MISMATCH' if value!=provider_value else 'ZERO_MATCH_REQUIRES_REVIEW' if provider_value==0 else 'EXACT_MATCH')
                    kap_comparisons.append(dict(company_code=code,provider_term=term,item_code=item_code,
                        forinvest_reported_value=provider_value,kap_full_value=value,status=status,
                        difference=provider_value-value if provider_value is not None and value is not None else None,**evidence))
    if any(digest(path)!=value for path,value in protected.items()):
        raise ValueError('Source receipts changed during review')
    target.mkdir(parents=True,exist_ok=False)
    tables=[('sources.csv',sources,['source_path','status']),('financial_items.csv',items,['company_code','reported_value']),
            ('financial_statements.csv',statements,['company_code','provider_term']),('daily_prices.csv',prices,['company_code','session_date']),
            ('publications.csv',publications,['company_code','provider_term','published_at']),
            ('financial_period_coverage.csv',coverage,['company_code','provider_term']),('company_coverage.csv',company_rows,['company_code']),
            ('issues.csv',issues,['company_code','period','issue','source_path']),
            ('nontrading_sessions.csv',[dict(company_code=h.company_code,session_date=h.session_date,
                available_at=h.available_at,source_id=h.source_id,source_url=h.source_url) for h in halts],
                ['company_code','session_date','available_at','source_id','source_url']),
            ('adjusted_interval_returns.csv',adjusted_returns,['company_code','start_date','end_date']),
            ('kap_reference_scope.csv',kap_scope,['company_code','provider_term','status','reason']),
            ('kap_comparison.csv',kap_comparisons,['company_code','provider_term','status'])]
    for filename,rows,fields in tables:write_csv(target/filename,rows,fallback_fields=fields)
    summary=dict(status='COLLECTED_REVIEW_REQUIRED',company_count=len(codes),source_count=len(sources),
        rejected_sources=sum(r['status']!='OK' for r in sources),daily_price_rows=len(prices),
        expected_daily_price_rows=sum(r['expected_daily_candles'] for r in company_rows),
        market_session_combinations=len(codes)*len(sessions),confirmed_nontrading_sessions=len(halts),
        financial_statement_snapshots=len(statements),requested_statement_snapshots=len(codes)*len(terms)*3,
        expected_statement_snapshots=sum(r['period_ended_by_cutoff'] for r in coverage)*3,
        financial_item_rows=len(items),financial_period_rows=len(coverage),
        publication_events=len(publications),periods_with_consolidated_publication=sum(bool(r['publication_times_consolidated']) for r in coverage),
        capped_publication_sources=sum(r['upstream_limit_reached'] for r in sources),
        blank_or_zero_statement_snapshots=sum(r['nonzero_line_count']==0 for r in statements),
        price_quality_flag_counts=dict(Counter(flag for r in prices for flag in r['quality_flags'].split('|') if flag)),
        issue_counts=dict(Counter(r['issue'] for r in issues)),kap_comparison_counts=dict(Counter(r['status'] for r in kap_comparisons)),
        kap_reference_status_counts=dict(Counter(r['status'] for r in kap_scope)),
        active_import_allowed=False,sql_writes=False,backtest_ready=False,price_adjustment=price_policy['price_basis'],
        dividend_basis='EMBEDDED',separate_dividend_cash_allowed=False,net_gross_returns_available=False,
        company_coverage=company_rows,source_sha256=protected,
        limitations=['Observed figures are not certified historical versions.',
            'Publication queries are capped; a missing event is not proof of nonpublication.',
            'Fiscal ends follow reviewed issuer calendars; currency, measurement basis and historical versions remain unverified.',
            'Requested consolidation is not a confirmed source scope.',
            'Adjusted-price project policy uses sample evidence, not full provider-method certification; no separate dividend/capital cash flow or raw-price execution.',
            'Zero template lines and label mapping candidates need review; bank templates are not industrial templates.'])
    (target/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    _collection_report(target,summary)
    return summary


def _collection_report(target,summary):
    from html import escape
    cells=''.join('<tr>'+''.join('<td>'+escape(str(r[k]))+'</td>' for k in
        ('company_code','profile','daily_candle_count','expected_daily_candles','missing_daily_dates',
         'balance_sheet_periods','income_statement_periods','cash_flow_periods','periods_with_consolidated_publication'))+'</tr>'
        for r in summary['company_coverage'])
    page='''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ForInvest BIST 50 veri toplama</title><style>body{font:16px/1.5 system-ui;max-width:1250px;margin:36px auto;padding:0 20px;color:#193047}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left}.scroll{overflow:auto}.notice{background:#fff2d8;padding:18px;border-left:4px solid #bd7d13}code{background:#eef3f7}a{color:#075aa0}</style>
<h1>ForInvest BIST 50 veri toplama</h1><p>23 Kasım 2026 · Yeni 20 şirket · Fiyat dönemi: 23 Ekim 2025–23 Ekim 2026</p>
<p><b>SOURCES</b> kaynak yanıtı; <b>PRICES / EXPECTED_PRICES</b> günlük fiyat; <b>STATEMENTS / EXPECTED_STATEMENTS</b> finansal tablo kesiti.</p>
<div class="notice"><b>Veriler ayrı arşiv ve CSV akışındadır.</b> Ana BIST 30 ve BIST 50 skor/portföy girdileri değiştirilmedi. Bu rapor, yeni evrenin doğrulanmış bir backteste hazır olduğunu söylemez.</div>
<h2>Kapsam</h2><div class="scroll"><table><thead><tr><th>Şirket</th><th>Profil</th><th>Günlük</th><th>Beklenen</th><th>Eksik gün</th><th>Bilanço</th><th>Gelir</th><th>Nakit akışı</th><th>Konsolide yayın tarihi bulunan dönem</th></tr></thead><tbody>CELLS</tbody></table></div>
<p>Finansal sütunlar, 2023/3–2026/9 arası 15 sağlayıcı dönem etiketindeki varlığı gösterir. MAVI için mali yıl Şubat–Ocak olarak eşlendi: 2026/6 dönemi 31 Temmuz, 2026/9 dönemi 31 Ekim'de biter. 23 Ekim kesitinde bitmemiş dönem eksik rapor sayılmaz. Ham yanıtlardaki ek eski dönemler korunmuştur.</p>
<h2>Veri kalitesi</h2><p>ISSUES</p><p>Fiyat alanı uyarıları: PRICE_FLAGS</p>
<p>KAP örnek karşılaştırmaları: KAP_COUNTS. ALARK ve DOHOL'un mevcut emsal arşivindeki bilanço kalemleriyle sayısal karşılaştırmadır. Eşit tutar, para birimi/ölçüm bazı ve tarihsel sürüm onayı yerine geçmez; farklı tutarlar otomatik düzeltilmedi.</p>
<h2>Uygulanan kurallar ve kalanlar</h2><ul><li>ForInvest günlük seri politikası: CORPORATE_ACTION_ADJUSTED / EMBEDDED. Ayrı nakit temettü ve sermaye çarpanı eklenmez. Bu politika örnek katsayı eşleşmeleriyle desteklenir; ham fiyatla alış/satış yetkisi veya ayrı net/brüt getiri anlamına gelmez.</li><li>KONTR 17 Haziran seansı resmen kapalıdır; o gün eksik fiyat beklenmez, sahte fiyat satırı üretilmez.</li><li>Yayımlanma tarihi sorguları 500 kayıt sınırına ulaşıyor. Dönmeyen tarihler yayımlanmamış sayılmaz.</li><li>Bugünkü finansal tutarların eski yayımlanma anındaki sürümü doğrulanmadı. Gözlem tarihi geriye taşınmaz. Para birimi, ölçüm bazı ve kapsam teyidi sürer.</li><li>Sıfırlar ham değer olarak korunur; otomatik rasyo girdisi yapılmaz. Etiket sözlüğü eşleşmeleri yalnız adaydır.</li></ul>
<h2>Dosyalar</h2><ul>LINKS</ul><p>Kaynaklar yalnız ForInvest MCP ve örnek doğrulama için mevcut resmî KAP arşividir. Gün içi fiyat istenmedi. SQL'e aktarım ve strateji değişikliği yapılmadı.</p></html>'''
    replacements={'SOURCES':summary['source_count'],'EXPECTED_PRICES':summary['expected_daily_price_rows'],
        'EXPECTED_STATEMENTS':summary['expected_statement_snapshots'],'PRICES':summary['daily_price_rows'],
        'STATEMENTS':summary['financial_statement_snapshots'],'CELLS':cells,
        'ISSUES':escape(str(summary['issue_counts'])),'PRICE_FLAGS':escape(str(summary['price_quality_flag_counts'])),
        'KAP_COUNTS':escape(str(summary['kap_comparison_counts'])),
        'LINKS':''.join('<li><a href="'+name+'">'+label+'</a></li>' for name,label in
            [('financial_items.csv','Finansal kalemler'),('financial_statements.csv','Finansal tablo üst bilgileri'),
             ('daily_prices.csv','Günlük fiyatlar'),('publications.csv','Yayımlanma tarihleri'),
             ('financial_period_coverage.csv','Şirket/dönem kapsamı'),('company_coverage.csv','Şirket özeti'),
             ('issues.csv','Eksikler ve inceleme notları'),('kap_comparison.csv','KAP örnek karşılaştırmaları'),
             ('nontrading_sessions.csv','Teyitli işlem yapılmayan seanslar'),
             ('adjusted_interval_returns.csv','Ayrı temettü eklenmeyen sağlayıcı fiyat değişimi'),
             ('kap_reference_scope.csv','KAP karşılaştırma kapsamı ve atlanan dönemler'),
             ('sources.csv','Kaynak dosyaları'),('summary.json','Makine tarafından okunabilir özet')])}
    for key in sorted(replacements,key=len,reverse=True):page=page.replace(key,str(replacements[key]))
    (target/'report.html').write_text(page,encoding='utf-8')


def _kap_reference(root, snapshot, mapper):
    records = [r for r in iter_manifest_records(root)
               if r.company_code == snapshot.company_code and r.period_end == snapshot.period_end
               and r.statement_type == 'balance_sheet'
               and r.is_consolidated == snapshot.requested_consolidated
               and r.published_at <= snapshot.observed_at]
    if len(records) != 1:
        raise ValueError('Expected one explicit KAP company/period/scope reference; no fallback')
    record = records[0]
    source = [r for r in read_csv(root / 'manifest.csv')
              if r['company_code'] == record.company_code
              and r['kap_disclosure_index'] == record.source_report_id
              and r['statement_type'] == 'balance_sheet']
    if len(source) != 1:
        raise ValueError('Ambiguous KAP manifest source')
    source = source[0]
    raw = (root / source['raw_file']).resolve()
    raw.relative_to(root.resolve())
    if digest(raw) != source['raw_sha256']:
        raise ValueError('KAP raw-source hash mismatch')
    report = FinancialReportData(
        company_ticker=record.company_code, year=record.year, period=record.period,
        period_end=record.period_end, version=record.version, published_at=record.published_at,
        available_at=record.published_at, is_consolidated=record.is_consolidated,
        currency=record.currency, unit_multiplier=record.unit_multiplier, source_name='KAP',
        source_report_id=record.source_report_id, source_url=record.source_url,
        items=tuple(load_statement_items(record, mapper)), correction_status=record.correction_status)
    return report, {'kap_report_id': record.source_report_id, 'kap_url': record.source_url,
                    'kap_currency': record.currency, 'kap_unit_multiplier': record.unit_multiplier,
                    'kap_raw_sha256': digest(raw), 'kap_csv_sha256': digest(record.csv_path)}


def _numeric_current_ratio(snapshot, engine):
    """An observed numeric shadow, never a historical FinancialReportData stub."""
    catalog = engine.sector_catalog
    classification = catalog.classification_for(snapshot.company_code, snapshot.observed_at)
    profile = catalog.profile_for_sector(classification.sector_group)
    metrics, issues = {}, {}
    for target, standard in [('CURRENT_ASSETS', 'TOTAL_CURRENT_ASSETS'),
                             ('CURRENT_LIABILITIES', 'TOTAL_CURRENT_LIABILITIES')]:
        line = next(line for line in snapshot.lines if line.item.item_code == standard)
        if line.issue:
            issues[target] = MetricIssue(target, RatioStatus.UNVERIFIED_INPUT, line.issue,
                                        source_ids=(snapshot.source_id,))
        else:
            metrics[target] = MetricValue(target, line.item.value, None, snapshot.period_end,
                                          snapshot.observed_at, (snapshot.source_id,),
                                          'forinvest_observed_full_units')
    shadow = MetricSnapshot(
        company_code=snapshot.company_code, as_of=snapshot.observed_at,
        sector_group=classification.sector_group, profile_code=profile.code,
        report_period_end=snapshot.period_end, report_available_at=snapshot.observed_at,
        is_consolidated=None, metrics=metrics, issues=issues,
        flags=('FORINVEST_SHADOW_ONLY', 'REPORT_METADATA_NOT_CERTIFIED'))
    return engine.calculate(shadow, 'CURRENT_RATIO')


def compare_forinvest_balances(*, response_path, kap_root, companies, term, output):
    """Read staged snapshots, compare every mapped field, then write a new run."""
    target, root = Path(output).resolve(), Path(kap_root).resolve()
    if target.exists():
        raise FileExistsError('Choose a new output directory')
    companies = tuple(companies)
    snapshots = load_balance_snapshots(response_path, companies=companies, term=term)
    sectors = load_sector_catalog(company_codes=tuple(companies))
    engine, mapper = RawRatioEngine(sectors), FinancialItemMapper.from_csv()
    items, comparisons, ratios, sources, metadata = [], [], [], [], []
    for snapshot in snapshots:
        report, evidence = _kap_reference(root, snapshot, mapper)
        sources.append(dict(company_code=snapshot.company_code, **evidence))
        metadata.append({
            'company_code': snapshot.company_code, 'period_end': snapshot.period_end,
            'requested_consolidated': snapshot.requested_consolidated,
            'observed_at': snapshot.observed_at, 'source_id': snapshot.source_id,
            'source_sha256': snapshot.response_sha256,
            'missing_metadata': ['currency', 'published_at', 'version', 'confirmed_consolidation_scope'],
            'financial_report_dto_created': False, 'active_import_allowed': False})
        for line in snapshot.lines:
            item = line.item
            items.append(dict(company_code=snapshot.company_code, term=term,
                              line_code_id=line.line_code_id, **asdict(item),
                              reported_value=line.reported_value, item_issue=line.issue))
            matches = [i for i in report.items if i.item_code == item.item_code
                       or i.item_code.startswith(item.item_code + '__')]
            kap = (matches[0].value * Decimal(report.unit_multiplier)
                   if len(matches) == 1 and matches[0].value is not None else None)
            if kap is None:
                status = 'NO_UNAMBIGUOUS_KAP_VALUE'
            elif line.reported_value is None:
                status = 'MISSING_PROVIDER_VALUE'
            elif line.reported_value != kap:
                status = 'MISMATCH'
            elif line.issue:
                status = 'ZERO_MATCH_REQUIRES_REVIEW'
            else:
                status = 'EXACT_MATCH'
            comparisons.append({
                'company_code': snapshot.company_code, 'period_end': snapshot.period_end,
                'requested_scope': 'consolidated' if snapshot.requested_consolidated else 'solo',
                'item_code': item.item_code, 'forinvest_reported_value': line.reported_value,
                'forinvest_model_value': item.value, 'kap_full_value': kap,
                'difference': line.reported_value - kap if kap is not None and line.reported_value is not None else None,
                'status': status, 'item_issue': line.issue, **evidence})
        kap_snapshot = build_metric_snapshot([report], company_code=snapshot.company_code,
                                             as_of=snapshot.observed_at, sector_catalog=sectors,
                                             max_report_age_days=None)
        kap_ratio = engine.calculate(kap_snapshot, 'CURRENT_RATIO')
        fi_ratio = _numeric_current_ratio(snapshot, engine)
        same = kap_ratio.value is not None and fi_ratio.value is not None and kap_ratio.value == fi_ratio.value
        ratios.append({
            'company_code': snapshot.company_code, 'period_end': snapshot.period_end,
            'ratio_code': 'CURRENT_RATIO', 'kap_value': kap_ratio.value,
            'forinvest_value': fi_ratio.value,
            'difference': fi_ratio.value - kap_ratio.value if same or (fi_ratio.value is not None and kap_ratio.value is not None) else None,
            'kap_status': kap_ratio.status.value, 'forinvest_numeric_engine_status': fi_ratio.status.value,
            'comparison': 'EXACT_MATCH' if same else 'NOT_MATCHED_OR_NOT_CALCULABLE',
            'forinvest_use_status': 'SHADOW_NUMERIC_ONLY',
            'forinvest_flags': '|'.join(fi_ratio.flags), 'kap_flags': '|'.join(kap_ratio.flags)})
    from collections import Counter
    counts = dict(Counter(row['status'] for row in comparisons))
    summary = {
        'schema_version': 1, 'mode': 'ISOLATED_BALANCE_SHADOW', 'period': term,
        'companies': [s.company_code for s in snapshots], 'new_mcp_calls_in_this_run': 0,
        'normalized_model': 'FinancialItemData', 'mapped_items': len(items),
        'source_rows': sum(s.source_row_count for s in snapshots),
        'item_status_counts': counts, 'ratio_results': ratios, 'source_evidence': sources,
        'report_metadata': metadata, 'financial_report_dtos_created': 0,
        'active_source_changed': False, 'database_written': False,
        'historical_availability_certified': False,
        'status': 'PASS_NUMERIC_COMPARISON_WITH_METADATA_BLOCKS'
                  if not counts.get('MISMATCH') and all(r['comparison'] == 'EXACT_MATCH' for r in ratios)
                  else 'REVIEW_REQUIRED',
    }
    # All validation above finishes before the exclusive output directory exists.
    target.mkdir(parents=True, exist_ok=False)
    (target / 'source_response.json').write_bytes(Path(response_path).read_bytes())
    write_csv(target / 'normalized_items.csv', items)
    write_csv(target / 'kap_comparison.csv', comparisons)
    write_csv(target / 'current_ratios.csv', ratios)
    (target / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    (target / 'report.html').write_text(_report(summary), encoding='utf-8')
    return summary


def _report(summary):
    rows = ''.join('<tr>' + ''.join(f'<td>{escape(str(v))}</td>' for v in
                   (r['company_code'], r['kap_value'], r['forinvest_value'], r['comparison'])) + '</tr>'
                   for r in summary['ratio_results'])
    return f'''<!doctype html><html lang="tr"><meta charset="utf-8">
<title>ForInvest ayrı bilanço akışı</title><style>
body{{font:16px/1.6 system-ui;max-width:1100px;margin:35px auto;padding:20px;color:#183143}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #ddd}}
th{{background:#eef5f8}}code,pre{{background:#f5f7f9}}pre{{overflow:auto;padding:15px}}
</style><h1>ForInvest bilanço akışı — ayrı karşılaştırma</h1>
<p>Dönem: <b>{escape(summary['period'])}</b>. Ana strateji ve veri kaynakları değiştirilmedi.</p>
<p>{summary['source_rows']} kaynak satırından {summary['mapped_items']} ortak FinancialItemData kaydı hazırlandı.
Alan sonuçları: {escape(str(summary['item_status_counts']))}.</p>
<table><tr><th>Şirket</th><th>KAP cari oran</th><th>ForInvest sayısal deneme</th><th>Karşılaştırma</th></tr>{rows}</table>
<h2>Ne bağlandı?</h2><p>Yeni ortak sağlayıcı, mevcut oturum istemcisiyle bilanço isteği gönderebilir;
bu çalışmada bugün arşivlenmiş yanıt yeniden kullanıldı, yeni MCP çağrısı yapılmadı.
11 temel sanayi/GYO bilanço kalemi tablo kodu ve açıklaması birlikte doğrulanarak ortak kalem modeline çevrildi.
Kaynak yanıtı değiştirilmeden korundu; ForInvest value tam tutardır, model ölçeği 1’dir.
KAP’ın sunum çarpanı yalnız KAP değerlerine bir kez uygulanmıştır.</p>
<h2>Hangi sınırlar korundu?</h2><p>Şablon sıfırları kaynakta sıfır olarak korunur, fakat modelde eksik değer
ve inceleme uyarısı olarak tutulur. KAP’ta açık sıfırla eşleşmesi otomatik kullanıma yükseltilmez.
Eksik KAP azınlık satırı sıfır kabul edilmez. Banka bilançosu için sanayi eşlemesi kullanılmaz.</p>
<p>Para birimi, yayın tarihi, sürüm ve teyitli kapsam eksik olduğu için gerçek veriden
FinancialReportData oluşturulmadı; SQL’e aktarım yok. Açık üst bilgi ve kanıt sağlanırsa adaptör mevcut rapor
modelini oluşturabilir; available_at daima yanıtın gözlendiği zamandır. Bugünkü yanıt geçmişe taşınmaz.
KAP referans üst bilgileri ForInvest raporuna otomatik kopyalanmaz.</p>
<p>Cari oran için mevcut motor ayrı bir gözlem kesitinde kullanıldı. Sayısal motorun OK sonucu,
ForInvest girdisinin tarihsel olarak onaylandığı anlamına gelmez: dış kullanım durumu SHADOW_NUMERIC_ONLY.
KAP mevcut sektör uyarıları korunur. Gelir, nakit akışı ve TTM girdileri bu ilk akışa dahil edilmedi.</p>
<h2>Dosyalar</h2><ul><li><a href="normalized_items.csv">Standart kalemler</a></li>
<li><a href="kap_comparison.csv">Kalem bazında KAP karşılaştırması ve kaynak bağlantıları</a></li>
<li><a href="current_ratios.csv">Cari oran sonuçları</a></li>
<li><a href="summary.json">Tam çalışma özeti ve kanıt dosya özetleri</a></li>
<li><a href="source_response.json">Özgün MCP yanıtı</a></li></ul></html>'''

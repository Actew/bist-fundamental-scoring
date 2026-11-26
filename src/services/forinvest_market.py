"""Offline market evidence review. Never promotes observations into strategy inputs.

Raw provider messages and official reference files stay unchanged. A numerical
match does not certify a historical publication date, legal share class or the
net/gross methodology of a provider's adjusted price series.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
import json
from pathlib import Path
import hashlib
import time
import zipfile
import re

from src.file_io import data_path, digest, write_csv
from src.providers.datastore import read_daily_prices
from src.providers.forinvest import daily_candles, read_forinvest_archive
from src.providers.kap_dataset import load_financial_reports


CAPITAL_FIELDS = ('RightsIssuePercent', 'BonusIssuePercent',
                  'RestrictedToExistingShareIssuePercent', 'MergerAcquisitionIssuePercent')


def collect_capital_evidence(review_root, sources, *, pause_seconds=3):
    """Fetch explicit official KAP evidence into one ZIP; stop on 403/429.

    Existing successful members are reused. The archive records bytes, URL,
    observation time and status; it does not assign historical availability.
    """
    import requests
    from datetime import timezone
    from urllib.parse import urlparse
    if pause_seconds < 1:
        raise ValueError('At least one second between new KAP requests')
    root = data_path(Path(review_root)/'responses').parent
    bundle = root / 'capital_evidence.zip'
    with zipfile.ZipFile(bundle, 'a', compression=zipfile.ZIP_DEFLATED) as archive:
        names = set(archive.namelist())
        if len(names) != len(archive.namelist()):
            raise ValueError('Duplicate evidence ZIP member')
        previous = {name: json.loads(archive.read(name)) for name in names if name.endswith('.meta.json')}
        if any(m['status_code'] in (403, 429) for m in previous.values()):
            raise ValueError('Previous KAP access limit requires a separate retry decision')
    for name, specification in sources.items():
        specification = {'url': specification} if isinstance(specification, str) else specification
        url, method, body = specification['url'], specification.get('method', 'GET'), specification.get('json')
        if (not re.fullmatch(r'(profiles|notices|reports|queries)/[A-Za-z0-9_.-]+\.(html|pdf|json)', name)
                or urlparse(url).scheme != 'https'
                or urlparse(url).netloc != 'www.kap.org.tr'
                or method not in {'GET', 'POST'}
                or (method == 'POST' and urlparse(url).path != '/tr/api/disclosure/members/byCriteria')):
            raise ValueError('Explicit official KAP URL and safe member name required')
        meta_name = name.rsplit('.', 1)[0] + '.meta.json'
        if name in names and meta_name in names:
            meta = previous[meta_name]
            with zipfile.ZipFile(bundle) as archive:
                if (meta['source_url'] != url or meta.get('method', 'GET') != method
                        or meta.get('request_json') != body
                        or hashlib.sha256(archive.read(name)).hexdigest() != meta['sha256']):
                    raise ValueError('Archived evidence identity mismatch')
            if meta['status_code'] == 200:
                continue
            raise ValueError('Previous failed response requires a separate retry decision')
        kwargs = dict(headers={'User-Agent': 'BIST-Scoring-research/1.1',
            'Referer': 'https://www.kap.org.tr/tr'}, timeout=(10, 30))
        if method == 'POST':
            kwargs['json'] = body
        response = (requests.post if method == 'POST' else requests.get)(url, **kwargs)
        meta = dict(source_url=url, retrieved_at=datetime.now(timezone.utc).isoformat(),
                    status_code=response.status_code, method=method, request_json=body,
                    sha256=hashlib.sha256(response.content).hexdigest())
        with zipfile.ZipFile(bundle, 'a', compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(name, response.content)
            archive.writestr(meta_name, json.dumps(meta, ensure_ascii=False))
        print(name, response.status_code, flush=True)
        if response.status_code in (403, 429):
            raise ValueError('KAP access limit; stopped without retries')
        response.raise_for_status()
        time.sleep(pause_seconds)
    return bundle


def _kap_stream_soup(content):
    """Materialize literal server-streamed table inserts without running JS.

    KAP sends some cells/rows in hidden S: containers with literal $RS calls.
    Only these same-document fragment moves are read; arbitrary script text,
    hydration JSON and executable browser code are never evaluated as evidence.
    """
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(content, 'html.parser')
    moves = []
    definition = ('$RS=function(a,b){a=document.getElementById(a);b=document.getElementById(b);'
        'for(a.parentNode.removeChild(a);a.firstChild;)b.parentNode.insertBefore(a.firstChild,b);'
        'b.parentNode.removeChild(b)};')
    for script in soup.find_all('script'):
        literal = script.get_text().strip()
        if literal.startswith(definition):
            literal = literal[len(definition):]
        move = re.fullmatch(r'\$RS\("(S:[0-9a-f]+)","(P:[0-9a-f]+)"\);?', literal)
        if move:
            moves.append(move.groups())
    if len(moves) > 10000:
        raise ValueError('Too many KAP stream fragments')
    completed, unresolved = 0, []
    for source_id, target_id in moves:
        sources, targets = soup.find_all(id=source_id), soup.find_all(id=target_id)
        if len(sources) != 1 or len(targets) != 1:
            unresolved.append((source_id, target_id))
            continue
        source, target = sources[0], targets[0]
        if source is target or source in target.parents or target in source.parents:
            raise ValueError('Invalid nested KAP stream fragment')
        for node in list(source.contents):
            target.insert_before(node.extract())
        source.decompose()
        target.decompose()
        completed += 1
    return soup, dict(fragment_moves=completed, unresolved_fragments=unresolved)


def parse_share_profile(content):
    """Read full KAP rows without inventing absent columns or merging classes."""
    from src.normalization.financial_items import normalize_item_name as norm
    from src.normalization.numbers import parse_financial_number as number
    soup, stream = _kap_stream_soup(content)
    for node in soup(['script', 'style']):
        node.decompose()
    capital_nodes = soup.find_all(string=lambda t: t and norm(t) == 'odenmis cikarilmis sermaye')
    capital_values = set()
    for node in capital_nodes:
        container = node.parent.parent.parent
        values = container.find_all('span', recursive=False)
        if len(values) == 1:
            capital_values.add(number(values[0].get_text(' ', strip=True)))
    capital = next(iter(capital_values)) if len(capital_values) == 1 else None
    tables = [t for t in soup.find_all('table') if
              'beher payin nominal degeri tl' in norm(t.get_text(' ', strip=True))]
    groups, incomplete = [], False
    if len(tables) == 1:
        for tr in tables[0].find_all('tr'):
            cells = [c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'], recursive=False)]
            if not cells or norm(cells[0]) == 'pay grubu':
                continue
            if len(cells) != 9:
                incomplete = True
                continue
            groups.append(dict(group=cells[0], legal_nominal=number(cells[2]),
                nominal_capital=number(cells[4]), currency=cells[5],
                percentage=number(cells[6]), privileges=cells[7],
                traded=(True if norm(cells[8]) == 'islem goruyor' else
                        False if norm(cells[8]) == 'islem gormuyor' else None)))
    else:
        incomplete = True
    scalar_capital = capital
    group_total = (sum(g['nominal_capital'] for g in groups) if groups and
                   all(g['nominal_capital'] is not None for g in groups) else None)
    precision_warning = False
    if capital is not None and group_total is not None and group_total != capital:
        display_half_unit = Decimal(1).scaleb(capital.as_tuple().exponent) / 2
        if abs(capital - group_total) <= display_half_unit:
            capital, precision_warning = group_total, True
    reconciled = (capital is not None and capital > 0 and bool(groups)
        and all(g['nominal_capital'] is not None and g['nominal_capital'] >= 0 for g in groups)
        and sum(g['nominal_capital'] for g in groups) == capital)
    complete = reconciled and not incomplete and len({g['group'] for g in groups}) == len(groups) and all(g['currency'] == 'TRY'
        and g['legal_nominal'] is not None and g['legal_nominal'] > 0
        and g['traded'] is not None for g in groups)
    return dict(capital=capital, scalar_capital=scalar_capital, groups=groups, **stream,
                scalar_display_precision_warning=precision_warning,
                group_capital_reconciled=reconciled,
                current_profile_complete=complete,
                traded_group_count=sum(g['traded'] is True for g in groups),
                historical_scope_certified=False)


def reviewed_capital_candidate(capital, snapshot_date, target_date, actions, reviews, *, basis):
    """Exact reviewed amounts override rounded ratios only in an isolated review.

    The registered-capital and market-action clocks are distinct. Neither clock
    establishes that a full share history was known to the strategy at the time.
    """
    if basis not in {'registered', 'market'}:
        raise ValueError('Explicit registered or market capital basis required')
    value = capital
    by_date = {r['market_date']: r for r in reviews}
    if len(by_date) != len(reviews):
        raise ValueError('Conflicting reviewed event date')
    present = {e['Date'][:10] for e in actions}
    if set(by_date) - present:
        raise ValueError('Reviewed event missing from provider ledger')
    switches = []
    for event in actions:
        day = event['Date'][:10]
        amounts = [Decimal(str(event.get(k) or 0)) for k in CAPITAL_FIELDS]
        if not any(amounts):
            continue
        review = by_date.get(day)
        if review:
            prior, target = Decimal(review['prior_capital']), Decimal(review['target_capital'])
            if not prior.is_finite() or not target.is_finite() or min(prior, target) <= 0:
                raise ValueError('Invalid reviewed capital')
            # A missing registration date remains unknown. For a date before
            # the market action it cannot affect the older observation.
            switched = review.get('registration_date') if basis == 'registered' else day
            if switched is None and target_date >= date.fromisoformat(day):
                raise ValueError('Registration date is unknown in this interval')
            switches.append((switched or day, target / prior))
        else:
            if any(v < 0 for v in amounts):
                raise ValueError('Ambiguous unreviewed negative event')
            switches.append((day, 1 + sum(amounts) / 100))
    for switched, factor in sorted(switches, reverse=True):
        if target_date < date.fromisoformat(switched) <= snapshot_date:
            value /= factor
    return value


def scope_interval_complete(intervals, start, end):
    """Require continuous, bounded query coverage; a truncated query is no proof."""
    from datetime import timedelta
    cursor = start
    for first, last, count in sorted(intervals):
        if last < cursor:
            continue
        if count >= 2000 or first > cursor or last < first:
            return False
        cursor = max(cursor, last + timedelta(days=1))
        if cursor > end:
            return True
    return False


def make_scope_share_record(*, company_code, capital, legal_nominal, quoted_nominal,
                           effective_date, published_at, through, fetched_at,
                           class_count, group_capital, prior_capital, scope_complete,
                           source_id, source_url, verification_source):
    """Approval requires source checks; legal shares and quoted units stay distinct."""
    from src.providers.kap_capital import ISTANBUL
    from src.providers.share_counts import ShareCountRecord
    from datetime import time
    if not scope_complete or class_count != 1 or group_capital != prior_capital:
        raise ValueError('Incomplete class set or event scope')
    if any(not isinstance(v, Decimal) or not v.is_finite() or v <= 0 for v in (capital, legal_nominal, quoted_nominal)):
        raise ValueError('Capital and both nominal units must be positive')
    if not published_at or fetched_at.utcoffset() is None or any(p.utcoffset() is None for p in published_at):
        raise ValueError('Dated evidence is required')
    available = max(*published_at, datetime.combine(effective_date, time.min, tzinfo=ISTANBUL))
    if available.date() > through or fetched_at < available:
        raise ValueError('Evidence is outside the verified window')
    return ShareCountRecord(company_code=company_code, effective_date=effective_date,
        available_at=available, shares_outstanding=capital / quoted_nominal,
        paid_in_capital=capital, nominal_value=quoted_nominal, currency='TRY',
        source_name='KAP_FORINVEST_SCOPED_REVIEW', source_id=source_id, source_url=source_url,
        fetched_at=fetched_at, validation_status='VERIFIED', verification_source=verification_source,
        share_class_verified=True, nominal_value_verified=True, verified_through=through,
        legal_share_nominal_value=legal_nominal, quantity_basis='QUOTED_NOMINAL_UNITS',
        valuation_scope='SINGLE_PRICE_ISSUER')


def select_scope_share_record(records, *, company_code, as_of):
    from src.providers.share_counts import select_share_count_as_of, ISTANBUL
    if as_of.utcoffset() is None:
        raise ValueError('Timezone required')
    local = as_of.astimezone(ISTANBUL)
    row = select_share_count_as_of(records, company_code=company_code, as_of=local)
    return (row if row and row.validation_status == 'VERIFIED' and row.verified_through
            and local.date() <= row.verified_through else None)


def _kap_bundle_source(archive, name):
    from urllib.parse import urlparse
    body = archive.read(name)
    meta = json.loads(archive.read(name.rsplit('.', 1)[0] + '.meta.json'))
    if (urlparse(meta['source_url']).scheme != 'https' or urlparse(meta['source_url']).netloc != 'www.kap.org.tr'
            or meta['status_code'] != 200 or hashlib.sha256(body).hexdigest() != meta['sha256']
            or datetime.fromisoformat(meta['retrieved_at']).utcoffset() is None):
        raise ValueError('Invalid KAP bundle source')
    return body, meta


def _kap_notice_view(archive, notice_id):
    from src.providers.kap_capital import ISTANBUL
    from src.normalization.financial_items import normalize_item_name as norm
    body, meta = _kap_bundle_source(archive, 'notices/' + str(notice_id) + '.html')
    if meta['source_url'].rsplit('/', 1)[-1] != str(notice_id):
        raise ValueError('Notice identity mismatch')
    soup, _ = _kap_stream_soup(body)
    for node in soup(['script', 'style']):
        node.decompose()
    text = ' '.join(soup.get_text(' ', strip=True).split())
    stamp = re.search(r'Gönderim Tarihi\s+(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2})', text)
    if not stamp:
        raise ValueError('Missing KAP publication')
    return soup, text, norm(text), datetime.strptime(stamp[1], '%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL), meta


def _kap_pdf_page(archive, name, page):
    import pymupdf
    body, meta = _kap_bundle_source(archive, name)
    prefix = bytes.fromhex('aced0005757200025b42acf317f8060854e00200007870')
    if body.startswith(prefix):
        length = int.from_bytes(body[len(prefix):len(prefix)+4], 'big')
        body = body[len(prefix)+4:]
        if len(body) != length:
            raise ValueError('Invalid KAP PDF envelope')
    if not body.startswith(b'%PDF-'):
        raise ValueError('Invalid KAP PDF')
    with pymupdf.open(stream=body, filetype='pdf') as document:
        text = document[page-1].get_text()
    return text, meta


def build_class_scope_review(*, review_root, kap_dataset, companies, start, end, cutoffs):
    """Approve only source-supported intervals; no current metadata backfill."""
    from dataclasses import asdict
    from datetime import time
    from src.providers.kap_capital import ISTANBUL, parse_capital_html
    from src.normalization.financial_items import normalize_item_name as norm
    from src.normalization.numbers import parse_financial_number as number
    root, dataset = data_path(Path(review_root)/'responses').parent, data_path(kap_dataset)
    codes, aliases = set(companies), {'TRMET': 'KOZAA'}
    members = json.loads((dataset/'members.json').read_text(encoding='utf-8'))
    wanted_oids = {members[c]['mkkMemberOid'] for c in codes}
    records, profiles, sources, reviewed_bodies, notes = [], {}, {}, {}, []
    profile_updates = {}
    with zipfile.ZipFile(root/'capital_evidence.zip') as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate evidence member')
        config = json.loads(archive.read('class_scope_review.json'))
        if config.get('schema_version') != 1:
            raise ValueError('Unsupported class/scope registry')

        def source(name):
            body, meta = _kap_bundle_source(archive, name)
            sources[name] = meta
            return body, meta

        def view(notice_id):
            data = _kap_notice_view(archive, notice_id)
            sources['notices/'+str(notice_id)+'.html'] = data[-1]
            return data

        def issuer_scope(soup, code):
            prefix = '/'+str(members[code]['companyCode'])+'-'
            return (any(prefix in a.get('href','') for a in soup.find_all('a',href=True))
                    or bool(re.search(r'\[\s*'+re.escape(code)+r'\s*\]', soup.get_text(' ',strip=True))))

        intervals, disclosures = [], {}
        for name in names:
            if not name.startswith('queries/capital_') or not name.endswith('.json') or name.endswith('.meta.json'):
                continue
            body, meta = source(name)
            request = meta.get('request_json', {})
            if (meta.get('method') != 'POST' or request.get('subjectList') != []
                    or set(request.get('mkkMemberOidList', [])) != wanted_oids):
                raise ValueError('Query scope is not the unfiltered requested universe')
            first, last = map(date.fromisoformat, (request['fromDate'], request['toDate']))
            payload = json.loads(body)
            if not isinstance(payload, list) or len(payload) >= 2000:
                raise ValueError('Unsupported or capped KAP scope query')
            intervals.append((first,last,len(payload)))
            for row in payload:
                published = datetime.strptime(row['publishDate'],'%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL)
                if not first <= published.date() <= last:
                    raise ValueError('KAP result outside requested dates')
                key = str(row['disclosureIndex'])
                if key in disclosures and disclosures[key] != row:
                    raise ValueError('Conflicting disclosure index versions')
                disclosures[key] = row
        if not scope_interval_complete(intervals, start, end):
            raise ValueError('Gap in KAP event-search coverage')

        candidates = {}
        for key,row in disclosures.items():
            subject = norm(row.get('subject') or '')
            owned = {aliases.get(c,c) for c in re.split(r'[,;\s]+',row.get('stockCodes') or '')}&codes
            if owned and any(s in subject for s in ('sermaye artirimi','sermaye azaltimi',
                    'birlesme islemleri','bolunme islemleri','diger pay ihraci')):
                if len(owned) != 1:
                    raise ValueError('Ambiguous capital-notice issuer')
                candidates[key] = (next(iter(owned)),row)
        in_window = {k for k,(_,r) in candidates.items() if start <=
                     datetime.strptime(r['publishDate'],'%d.%m.%Y %H:%M:%S').date() <= end}
        decisions = {str(r['disclosure_id']):r for r in config['body_reviews']}
        if set(decisions) != in_window:
            raise ValueError('Unreviewed or unexpected capital notice in backtest window')
        allowed = set(config['decision_categories'])
        for key,review in decisions.items():
            code,row = candidates[key]
            soup,_,text,published,_ = view(key)
            if (review['company_code'] != code or not issuer_scope(soup,code)
                    or review['category'] not in allowed or norm(review['evidence_phrase']) not in text
                    or published.strftime('%d.%m.%Y %H:%M:%S') != row['publishDate']):
                raise ValueError('Capital-body review identity or evidence mismatch')
            parsed = parse_capital_html(str(soup).encode('utf-8'))
            if review['category'] == 'MERGER_WITHOUT_CAPITAL_CHANGE' and parsed['prior_capital'] != parsed['target_capital']:
                raise ValueError('A capital-changing merger was classified as unchanged')
            if review['category'] == 'REGISTERED' and not (parsed['registration_date'] or parsed['merger_registration_date']):
                raise ValueError('Unproved capital registration')
            reviewed_bodies[key] = dict(review, published_at=published.isoformat(),
                prior_capital=parsed['prior_capital'], target_capital=parsed['target_capital'],
                registration_date=parsed['registration_date'] or parsed['merger_registration_date'])

        _, history = read_message(root/'responses/actions_full_current.json')
        pinned = json.loads((root/'review_summary.json').read_text(encoding='utf-8'))['source_sha256']
        history_path = root/'responses/actions_full_current.json'
        expected_hashes = {h for name,h in pinned.items() if data_path(name)==history_path.resolve()}
        if expected_hashes != {digest(history_path)}:
            raise ValueError('ForInvest event history no longer matches the reviewed source')
        history = {aliases.get(c,c):rows for c,rows in history.items()}
        _, dates = read_message(content=archive.read('forinvest/class_scope_history_by_date.json'))
        fields = {'RightsIssuePercent':'RightIssuesPercent','BonusIssuePercent':'BonusIssuesPercent',
                  'RestrictedToExistingShareIssuePercent':'RestrictedToExistingShareIssuePercent',
                  'MergerAcquisitionIssuePercent':'MergerAcquisitionIssuePercent',
                  'GrossDividendAmount':'GrossDividendAmount','NetDividendAmount':'NetDividendAmount',
                  'AdjustmentRatio':'SplitRatio'}
        expected = {(c,e['Date'][:10]):tuple(e.get(f) for f in fields)
                    for c,rows in history.items() for e in rows
                    if start <= date.fromisoformat(e['Date'][:10]) <= end}
        actual = {(aliases.get(e['SymbolCode'].split('.')[0],e['SymbolCode'].split('.')[0]),e['Date'][:10]):
                  tuple(e.get(f) for f in fields.values()) for e in dates}
        if expected != actual or len(actual) != len(dates):
            raise ValueError('ForInvest date/code event histories differ')
        nominal_envelope, nominal_rows = read_message(content=archive.read('forinvest/class_scope_nominal_current.json'))
        current_nominal = {aliases.get(r['Code'],r['Code']):r.get('Nominal') for r in nominal_rows}
        if set(current_nominal) != codes:
            raise ValueError('Incomplete current nominal universe')
        for code in codes:
            body,meta = source('profiles/'+code+'.html')
            if meta['source_url'].rsplit('/',1)[-1] != members[code]['permaLink']:
                raise ValueError('Profile issuer mismatch')
            profiles[code] = parse_share_profile(body)

        for note in config['nominal_notes']:
            text,meta = _kap_pdf_page(archive,note['source_member'],note['page'])
            sources[note['source_member']] = meta
            if any(norm(p) not in norm(text) for p in note['evidence_phrases']):
                raise ValueError('Nominal note evidence missing: '+note['company_code'])
            _,raw,_,pub,_ = view(note['notice_id'])
            body,_ = source('notices/'+str(note['notice_id'])+'.html')
            attachment_id = meta['source_url'].rsplit('/',1)[-1]
            if attachment_id.encode() not in body:
                raise ValueError('Nominal PDF is not the disclosure attachment')
            notes.append(dict(note,published_at=pub.isoformat()))
        note_by_id = {n['key']:n for n in notes}

        for certificate in config['certificates']:
            code = certificate['company_code']
            soup,_,_,cap_pub,cap_meta = view(certificate['capital_notice_id'])
            if not issuer_scope(soup,code):
                raise ValueError('Certificate issuer mismatch')
            capital = parse_capital_html(str(soup).encode('utf-8'))
            groups = capital['capital_groups']
            if any(capital.get(k) is None or capital[k] <= 0 for k in ('prior_capital','target_capital')):
                raise ValueError('Certificate has no positive exact capital')
            if (len(groups) != 1 or not groups[0]['label'].startswith(code+',')
                    or groups[0]['isin'] != certificate['isin']):
                raise ValueError('Certificate requires one fully identified quoted class')
            nominal = note_by_id[certificate['nominal_note_key']]
            if nominal['company_code'] != code:
                raise ValueError('Nominal evidence belongs to another company')
            ref_soup,_,_,ref_cap_pub,_ = view(certificate['unit_capital_notice_id'])
            ref = parse_capital_html(str(ref_soup).encode('utf-8'))
            index_soup,index_text,_,index_pub,_ = view(certificate['unit_index_notice_id'])
            if not issuer_scope(index_soup,code):
                raise ValueError('Index quantity belongs to another company')
            reference_date = date.fromisoformat(certificate['unit_reference_date'])
            if norm(reference_date.strftime('%d.%m.%Y')+' tarihinden itibaren') not in norm(index_text):
                raise ValueError('Index reference date is not supported')
            quantities = re.findall(r'paylar[ıi]n[ıi]n say[ıi]s[ıi]\s+([\d.,]+)',index_text,flags=re.I)
            if len(quantities) != 1:
                raise ValueError('Missing unique dated index quantity')
            quantity = number(quantities[0].rstrip('.,'))
            if ref['target_capital'] is None or quantity is None or min(ref['target_capital'],quantity)<=0:
                raise ValueError('Invalid reference capital or index quantity')
            quoted_unit = ref['target_capital']/quantity
            if quoted_unit != Decimal(certificate['expected_quoted_nominal']):
                raise ValueError('Quoted unit does not reconcile with index and capital')
            _,_,completion_text,completion_pub,_ = view(certificate['completion_notice_id'])
            if norm(certificate['completion_phrase']) not in completion_text:
                raise ValueError('No executed completion evidence')
            scope_start = date.fromisoformat(certificate['scope_start'])
            active_from = max(start,date.fromisoformat(certificate['market_date']))
            if not scope_interval_complete(intervals,scope_start,end):
                raise ValueError('Gap in certificate event coverage')
            if any(k not in reviewed_bodies for k,(c,r) in candidates.items() if c==code and
                   scope_start <= datetime.strptime(r['publishDate'],'%d.%m.%Y %H:%M:%S').date() <= end):
                raise ValueError('Unreviewed issuer event inside certificate scope')
            # General-information updates may contain a changed nominal/class
            # table even when they are not capital-action notices. Inspect all
            # updates in the certified interval; blank cells remain absent.
            for key,row in disclosures.items():
                owned = {aliases.get(c,c) for c in re.split(r'[,;\s]+',row.get('stockCodes') or '')}
                stamp = datetime.strptime(row['publishDate'],'%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL)
                if (code not in owned or norm(row.get('subject') or '') != 'sirket genel bilgi formu'
                        or not scope_start <= stamp.date() <= end):
                    continue
                update,_,_,published,_ = view(key)
                if not issuer_scope(update,code) or published != stamp:
                    raise ValueError('Historical profile update identity mismatch')
                tables = [t for t in update.find_all('table') if not t.find('table')
                    and 'beher payin nominal degeri tl' in norm(t.get_text(' ',strip=True))]
                if len(tables)>1:
                    raise ValueError('Ambiguous historical class table')
                observed = []
                if tables:
                    for tr in tables[0].find_all('tr'):
                        cells = [c.get_text(' ',strip=True) for c in tr.find_all(['td','th'],recursive=False)]
                        if not cells or norm(cells[0]) == 'pay grubu':
                            continue
                        if len(cells)!=9:
                            raise ValueError('Incomplete historical class row')
                        observed.append(dict(group=cells[0],legal_nominal=number(cells[2]),
                            nominal_capital=number(cells[4]),currency=cells[5],traded=cells[8]))
                    if (len(observed)!=1
                            or observed[0]['legal_nominal'] not in (None,Decimal(nominal['legal_nominal']))
                            or observed[0]['nominal_capital'] not in (None,capital['target_capital'])
                            or observed[0]['currency'] not in ('','TRY')
                            or norm(observed[0]['traded']) not in ('','islem goruyor')):
                        raise ValueError('Historical profile contradicts the class/unit certificate')
                profile_updates[key] = dict(company_code=code,published_at=published.isoformat(),
                    source_url=sources['notices/'+key+'.html']['source_url'],observed_groups=observed,
                    status='NO_CONTRADICTORY_REPORTED_CLASS_FIELDS' if tables else 'NO_CLASS_TABLE_IN_UPDATE')
            for body in reviewed_bodies.values():
                if body['company_code'] != code or body['target_capital'] in (None,capital['target_capital']):
                    continue
                registered = body['registration_date']
                if registered and scope_start <= registered <= end:
                    raise ValueError('Different registered capital inside certificate scope')
            if any(any(e.get(f) for f in CAPITAL_FIELDS) for e in history[code]
                   if active_from < date.fromisoformat(e['Date'][:10]) <= end):
                raise ValueError('Certificate crosses another market capital event')
            # A bonus changes the quantity, not the quoted nominal unit. Its
            # exact KAP capital ratio must agree with the provider price factor.
            continuity_dates = {r['date'] for r in certificate.get('unit_preserving_bonus',[])}
            intervening_dates = {e['Date'][:10] for e in history[code] if
                reference_date < date.fromisoformat(e['Date'][:10]) <= date.fromisoformat(certificate['market_date'])
                and any(e.get(f) for f in CAPITAL_FIELDS)}
            if continuity_dates != intervening_dates:
                raise ValueError('Unreviewed quotation-unit continuity event')
            for continuity in certificate.get('unit_preserving_bonus',[]):
                event = next(e for e in history[code] if e['Date'][:10]==continuity['date'])
                ratio = capital['target_capital']/capital['prior_capital']
                if (not event.get('BonusIssuePercent') or event.get('RightsIssuePercent')
                        or event.get('DividendPercent') or abs(ratio-event['AdjustmentRatio'])>Decimal('0.0000001')):
                    raise ValueError('Bonus does not support unchanged quotation unit')
            published = [cap_pub,ref_cap_pub,index_pub,completion_pub,datetime.fromisoformat(nominal['published_at'])]
            records.append(make_scope_share_record(company_code=code, capital=capital['target_capital'],
                legal_nominal=Decimal(nominal['legal_nominal']), quoted_nominal=quoted_unit,
                effective_date=active_from,published_at=published,through=end,
                fetched_at=max(datetime.fromisoformat(m['retrieved_at']) for m in sources.values()),
                class_count=len(groups),group_capital=groups[0]['current_capital'],prior_capital=capital['prior_capital'],
                scope_complete=True,source_id=str(certificate['capital_notice_id']),source_url=cap_meta['source_url'],
                verification_source='KAP_SCOPED_QUANTITY:'+certificate['key']))

    rows = []
    for kind,stamp in [('MONTH_END',d) for d in cutoffs]+[('TERMINAL',datetime.combine(end,time.max,tzinfo=ISTANBUL))]:
        for code in sorted(codes):
            record = select_scope_share_record(records,company_code=code,as_of=stamp)
            rows.append(dict(record_type=kind,company_code=code,as_of=stamp.isoformat(),
                historical_shares_verified=record is not None,
                paid_in_capital=record.paid_in_capital if record else None,
                quoted_nominal_value=record.nominal_value if record else None,
                legal_share_nominal_value=record.legal_share_nominal_value if record else None,
                shares_outstanding=record.shares_outstanding if record else None,
                source_available_at=record.available_at if record else None,
                status='VERIFIED_SCOPED_QUANTITY' if record else 'MISSING_DATED_CLASS_OR_QUOTATION_UNIT_CERTIFICATE'))
    write_csv(root/'class_scope.csv',rows)
    monthly = [r for r in rows if r['record_type']=='MONTH_END']
    summary = dict(source_scope='KAP_AND_FORINVEST_ONLY',company_count=len(codes),
        kap_query_count=len(intervals),backtest_capital_notices_reviewed=len(reviewed_bodies),
        forinvest_matching_events=len(dates),current_nominal_reported=sum(v is not None for v in current_nominal.values()),
        current_nominal_missing=sorted(c for c,v in current_nominal.items() if v is None),
        incomplete_current_profiles=sorted(c for c,p in profiles.items() if not p['current_profile_complete']),
        nominal_note_companies=len({n['company_code'] for n in notes}),
        verified_company_months=sum(r['historical_shares_verified'] for r in monthly),
        full_window_companies=sorted(c for c in codes if all(r['historical_shares_verified'] for r in monthly if r['company_code']==c)),
        terminal_verified=sorted(r['company_code'] for r in rows if r['record_type']=='TERMINAL' and r['historical_shares_verified']),
        share_count_records=[asdict(r) for r in records],body_reviews=reviewed_bodies,nominal_notes=notes,
        certificates=config['certificates'],historical_profile_updates=profile_updates,
        profiles=profiles,current_nominal=current_nominal,current_nominal_observed_at=nominal_envelope['received_at'],
        sources=sources,active_inputs_changed=False,
        archive_sha256=digest(root/'capital_evidence.zip'),registry_sha256=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest())
    (root/'class_scope_report.json').write_text(json.dumps(summary,default=str,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary


def build_capital_followup(*, review_root, kap_dataset, companies, cutoffs):
    """Continue the review using only pinned KAP documents and ForInvest messages.

    The evidence review inside the ZIP is data, not company-specific Python.
    Earlier output tables, strategy settings and database records stay intact.
    """
    from bs4 import BeautifulSoup
    from src.normalization.financial_items import normalize_item_name as norm
    from src.normalization.numbers import parse_financial_number as number
    from src.providers.kap_capital import ISTANBUL, parse_capital_html
    from urllib.parse import urlparse
    root, financial = data_path(Path(review_root)/'responses').parent, data_path(kap_dataset)
    codes = set(companies)
    source_hashes = {}
    receipt = json.loads((financial / 'collection_receipt.json').read_text(encoding='utf-8'))
    _checked_source(financial, 'manifest.csv', receipt['manifest_sha256'])
    source_hashes[str(financial / 'manifest.csv')] = receipt['manifest_sha256']
    for name, expected in receipt['source_file_sha256'].items():
        source_hashes[str(_checked_source(financial, name, expected))] = expected
    members = json.loads((financial / 'members.json').read_text(encoding='utf-8'))
    previous = json.loads((root / 'review_summary.json').read_text(encoding='utf-8'))
    forinvest = {}
    for name in ('actions_full_current.json', 'current_market_anchor.json'):
        path = root / 'responses' / name
        hashes = [h for p, h in previous['source_sha256'].items() if data_path(p) == path.resolve()]
        if hashes != [digest(path)]:
            raise ValueError('ForInvest source changed since the first review')
        source_hashes[str(path)] = digest(path)
        forinvest[name] = read_message(path)
    aliases = {'TRMET': 'KOZAA'}
    _, histories = forinvest['actions_full_current.json']
    actions = {aliases.get(c, c): es for c, es in histories.items()}
    _, market = forinvest['current_market_anchor.json']
    market = {aliases.get(r['Code'], r['Code']): r for r in market}
    if set(actions) != codes or set(market) != codes:
        raise ValueError('Follow-up universe mismatch')
    bundle = root / 'capital_evidence.zip'
    profiles, events, evidence = {}, defaultdict(list), {}
    with zipfile.ZipFile(bundle) as archive:
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError('Duplicate evidence member')
        registry = json.loads(archive.read('capital_review.json'))
        if registry.get('schema_version') != 1 or registry.get('scope') != 'RETROSPECTIVE_REVIEW_NO_ACTIVE_PROMOTION':
            raise ValueError('Unsupported capital evidence review')

        def read_source(name):
            meta = json.loads(archive.read(name.rsplit('.', 1)[0] + '.meta.json'))
            content = archive.read(name)
            if (urlparse(meta['source_url']).netloc != 'www.kap.org.tr'
                    or urlparse(meta['source_url']).scheme != 'https'
                    or meta['status_code'] != 200 or hashlib.sha256(content).hexdigest() != meta['sha256']):
                raise ValueError('KAP evidence identity mismatch')
            evidence[name] = meta
            return content, meta

        def notice(disclosure_id):
            content, meta = read_source('notices/' + str(disclosure_id) + '.html')
            if meta['source_url'].rsplit('/', 1)[-1] != str(disclosure_id):
                raise ValueError('Notice URL does not identify the reviewed disclosure')
            soup = BeautifulSoup(content, 'html.parser')
            for node in soup(['script', 'style']):
                node.decompose()
            text = soup.get_text(' ', strip=True)
            stamp = re.search(r'Gönderim Tarihi\s+(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2})', text)
            if not stamp:
                raise ValueError('Missing KAP publication date')
            published = datetime.strptime(stamp[1], '%d.%m.%Y %H:%M:%S').replace(tzinfo=ISTANBUL)
            return content, soup, norm(text), published

        for code in sorted(codes):
            content, meta = read_source('profiles/' + code + '.html')
            if meta['source_url'].rsplit('/', 1)[-1] != members[code]['permaLink']:
                raise ValueError('KAP profile identity mismatch')
            profile = parse_share_profile(content)
            profile.update(observed_at=meta['retrieved_at'], source_url=meta['source_url'],
                source_sha256=meta['sha256'], nominal_source_conflict=False)
            current_capital = market[code].get('Capital')
            if profile['capital'] is None or profile['capital'] <= 0:
                raise ValueError('Missing exact KAP current capital')
            if current_capital is not None and abs(current_capital - profile['capital']) > Decimal('0.01'):
                raise ValueError('KAP / ForInvest current capital conflict: ' + code)
            profiles[code] = profile

        for review in registry['events']:
            code = review['company_code']
            if code not in codes:
                raise ValueError('Review outside requested universe')
            content, soup, _, published = notice(review['capital_notice_id'])
            issuer_id = '/' + str(members[code]['companyCode']) + '-'
            if not any(issuer_id in a.get('href', '') for a in soup.find_all('a', href=True)):
                raise ValueError('Capital notice belongs to a different issuer')
            parsed = parse_capital_html(content)
            if (parsed['prior_capital'] != Decimal(review['prior_capital'])
                    or parsed['target_capital'] != Decimal(review['target_capital'])
                    or str(parsed['registration_date'] or '') != str(review.get('registration_date') or '')):
                raise ValueError('Reviewed capital amounts or registration date conflict')
            _, market_soup, text, market_published = notice(review['market_notice_id'])
            market_date = date.fromisoformat(review['market_date'])
            scoped = (any(issuer_id in a.get('href', '') for a in market_soup.find_all('a', href=True))
                      or re.search(r'\[\s*' + re.escape(code) + r'\s*\]', market_soup.get_text(' ', strip=True)))
            if (not scoped or market_published.date() > market_date
                    or norm(market_date.strftime('%d.%m.%Y')) not in norm(review['market_evidence_phrase'])
                    or norm(review['market_evidence_phrase']) not in text):
                raise ValueError('Reviewed market date lacks the quoted evidence')
            event = dict(review, registration_published_at=published.isoformat(),
                         market_published_at=market_published.isoformat())
            events[code].append(event)

        # Exact amounts in dated KAP profit-allocation forms are anchors, not
        # automatic declarations of capital effective on the publication day.
        dated_anchors = []
        for anchor in registry.get('dated_capital_notices', []):
            _, soup, _, published = notice(anchor['disclosure_id'])
            found = set()
            for tr in soup.find_all('tr'):
                cells = [c.get_text(' ', strip=True) for c in tr.find_all(['th', 'td'], recursive=False)]
                if len(cells) == 2 and norm(cells[0]) in {
                        '1 odenmis cikarilmis sermaye', 'odenmis cikarilmis sermaye'}:
                    found.add(number(cells[1]))
            if found != {Decimal(anchor['capital'])}:
                raise ValueError('Dated KAP capital field differs from review')
            dated_anchors.append(dict(anchor, published_at=published.isoformat()))

        # Reviewed PDF notes supplement incomplete current profile fields. Their
        # dates remain the original financial-report dates, not today's profile.
        notes = []
        for note in registry.get('nominal_notes', []):
            content, _ = read_source(note['source_member'])
            # Decode only the exact KAP Java byte[] envelope, never deserialize.
            prefix = bytes.fromhex('aced0005757200025b42acf317f8060854e00200007870')
            if content.startswith(prefix):
                length = int.from_bytes(content[len(prefix):len(prefix) + 4], 'big')
                content = content[len(prefix) + 4:]
                if len(content) != length:
                    raise ValueError('Invalid KAP PDF envelope length')
            if not content.startswith(b'%PDF-'):
                raise ValueError('Invalid financial PDF')
            import pymupdf
            with pymupdf.open(stream=content, filetype='pdf') as pdf:
                text = norm(pdf[note['page'] - 1].get_text())
            if any(norm(phrase) not in text for phrase in note['evidence_phrases']):
                raise ValueError('Financial note evidence was not found')
            _, _, _, published = notice(note['financial_notice_id'])
            source, _ = read_source('notices/' + str(note['financial_notice_id']) + '.html')
            if note['attachment_id'].encode() not in source:
                raise ValueError('PDF is not an attachment of the financial disclosure')
            notes.append(dict(note, published_at=published.isoformat()))
            profile = profiles[note['company_code']]
            current_values = {g['legal_nominal'] for g in profile['groups'] if g['legal_nominal'] is not None}
            profile['nominal_source_conflict'] = bool(current_values and current_values != {Decimal(note['legal_nominal'])})

    records = []
    for report in load_financial_reports(financial, supplemental_reviews_path=None):
        code = report.company_ticker
        if code not in codes:
            continue
        amounts = [i.value for i in report.items if i.item_code == 'PAID_IN_CAPITAL' and i.value is not None]
        if len(amounts) != 1 or report.currency != 'TRY':
            continue
        reported = amounts[0] * report.unit_multiplier
        day = date.fromisoformat(market[code]['Date'][:10])
        current = profiles[code]['capital']
        registered = reviewed_capital_candidate(current, day, report.period_end, actions[code], events[code], basis='registered')
        traded = reviewed_capital_candidate(current, day, report.period_end, actions[code], events[code], basis='market')
        tolerance = Decimal(report.unit_multiplier) / 2
        # Unknown registration dates cannot certify capital after an event.
        records.append(dict(record_type='FINANCIAL_CAPITAL_ANCHOR', company_code=code,
            observation_date=report.period_end, published_at=report.published_at, source_id=report.source_report_id,
            consolidated=report.is_consolidated, reported_capital=reported,
            registered_capital_candidate=registered, market_capital_candidate=traded,
            reporting_unit=report.unit_multiplier, difference=registered - reported,
            status='MATCH_AT_REPORTING_PRECISION' if abs(registered - reported) <= tolerance else 'SOURCE_REVIEW_REQUIRED',
            historical_shares_verified=False, source_url=report.source_url))
    for cutoff in cutoffs:
        for code in sorted(codes):
            candidate = reviewed_capital_candidate(profiles[code]['capital'],
                date.fromisoformat(market[code]['Date'][:10]), cutoff.date(), actions[code], events[code], basis='market')
            records.append(dict(record_type='MONTHLY_MARKET_CAPITAL_CANDIDATE', company_code=code,
                observation_date=cutoff.date(), market_capital_candidate=candidate,
                status='NOT_APPROVED_FOR_HISTORICAL_BACKTEST', historical_shares_verified=False,
                published_at=profiles[code]['observed_at'],
                source_url=profiles[code]['source_url']))
    fields = list(dict.fromkeys(k for row in records for k in row))
    write_csv(root / 'capital_followup.csv', records, fields=fields)
    source_hashes[str(bundle)] = digest(bundle)
    summary = dict(scope='KAP_AND_FORINVEST_ONLY_RETROSPECTIVE_REVIEW',
        companies=len(codes), current_exact_capital_companies=len(profiles),
        reviewed_market_events=sum(map(len, events.values())),
        anchor_statuses=dict(Counter(r['status'] for r in records if r['record_type']=='FINANCIAL_CAPITAL_ANCHOR')),
        monthly_candidates=sum(r['record_type']=='MONTHLY_MARKET_CAPITAL_CANDIDATE' for r in records),
        source_nominal_conflicts=[c for c,p in profiles.items() if p['nominal_source_conflict']],
        incomplete_current_profiles=[c for c,p in profiles.items() if not p['current_profile_complete']],
        historical_shares_verified_companies=0, active_inputs_changed=False,
        profiles=profiles, events=dict(events), dated_anchors=dated_anchors, nominal_notes=notes,
        evidence=evidence, source_sha256=source_hashes,
        remaining=['Historical quote-unit/class scope and event-body coverage are not yet fully certified.',
                   'Current observations and retrospective source matches are not backdated.',
                   'Rights start, allotment, registered capital and index effective dates are different clocks.'])
    (root / 'capital_followup_report.json').write_text(json.dumps(summary, default=str,
        ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


def read_message(path=None, *, content=None):
    """Read both list and object responses, preserving decimal JSON literals."""
    if (path is None) == (content is None):
        raise ValueError('Supply one message path or byte payload')
    label = Path(path).name if path is not None else 'ZIP message'
    text = data_path(path).read_text(encoding='utf-8-sig') if path is not None else content.decode('utf-8-sig')
    envelope = json.loads(text, parse_float=Decimal)
    stamp = datetime.fromisoformat(envelope['received_at'])
    if stamp.utcoffset() is None:
        raise ValueError('Observation timezone is required')
    response = envelope['response']
    if response.get('isError', response.get('is_error', False)):
        raise ValueError('Provider error: ' + label)
    for block in response.get('content', []):
        if block.get('type') == 'text':
            try:
                data = json.loads(block['text'], parse_float=Decimal)
            except (ValueError, TypeError):
                continue
            if isinstance(data, (dict, list)):
                return envelope, data
    raise ValueError('No full JSON data: ' + label)


def compare_adjusted_bar(bar, reference, actions, observed_date):
    """Compare OHLC in their own units; use only subsequent observed actions."""
    factor = Decimal(1)
    for event in actions:
        event_date = date.fromisoformat(event['Date'][:10])
        if bar['session_date'] < event_date <= observed_date:
            ratio = event.get('AdjustmentRatio')
            if ratio is None or Decimal(str(ratio)) <= 0:
                return dict(status='UNKNOWN_ADJUSTMENT_FACTOR', adjustment_factor='')
            factor *= Decimal(str(ratio))
    result = dict(adjustment_factor=factor)
    for field in ('open', 'high', 'low', 'close'):
        value, raw = bar[field], reference[field]
        if value is None or raw is None or value <= 0 or raw <= 0:
            return dict(status='INVALID_OHLC', adjustment_factor=factor)
        expected = raw / factor
        result[field + '_difference'] = value - expected
        result['forinvest_' + field] = value
        result['bist_' + field] = raw
    result['status'] = ('MATCH_AFTER_ADJUSTMENT' if all(
        abs(result[field + '_difference']) <= Decimal('0.0001')
        for field in ('open', 'high', 'low', 'close')) else 'UNEXPLAINED_DIFFERENCE')
    return result


def review_dividend_event(event, notice):
    """Match the actual listed group and installment, not the TOPLAM row."""
    day = event['Date'][:10]
    code = event['Code'].split('.')[0]
    result = dict(ex_date=day, gross_amount=event.get('GrossDividendAmount'),
                  net_amount=event.get('NetDividendAmount'), payment_date='',
                  published_at='', source_url='', status='MISSING_NOTICE')
    if notice is None:
        return result
    result.update(published_at=notice['publishDate'], source_url=notice['kapUrl'])
    if (notice.get('code') != code or notice.get('parseStatus') != 'parsed'
            or notice.get('currency') != 'TRY' or notice.get('isDeferred')
            or notice['publishDate'][:10] >= day):
        result['status'] = 'NOTICE_IDENTITY_OR_AVAILABILITY_UNVERIFIED'
        return result
    schedules = [r for r in notice.get('paymentSchedule', []) if r.get('finalExDate') == day]
    if len(schedules) != 1:
        result['status'] = 'SCHEDULE_UNVERIFIED'
        return result
    schedule = schedules[0]
    rows = [r for r in notice.get('cashDividends', [])
            if r.get('tradingCode') == code and r.get('payment') == schedule.get('payment')]
    if (len(rows) != 1 or not schedule.get('paymentDate') or not schedule.get('recordDate')
            or schedule['paymentDate'] < day or schedule['recordDate'] < day):
        result['status'] = 'LISTED_GROUP_OR_PAYMENT_UNVERIFIED'
        return result
    row = rows[0]
    if any(event.get(a) is None or row.get(b) is None or abs(
            Decimal(str(event[a])) - Decimal(str(row[b]))) > Decimal('0.0000001')
           for a, b in [('GrossDividendAmount', 'grossAmount'), ('NetDividendAmount', 'netAmount')]):
        result['status'] = 'AMOUNT_MISMATCH'
        return result
    gross, net = Decimal(str(row['grossAmount'])), Decimal(str(row['netAmount']))
    tax = row.get('withholdingRatePercent')
    if gross <= 0 or net < 0 or net > gross or tax is None or not 0 <= Decimal(str(tax)) <= 100:
        result['status'] = 'INVALID_DIVIDEND'
        return result
    if abs(gross * (1 - Decimal(str(tax)) / 100) - net) > Decimal('0.0000001'):
        result['status'] = 'TAX_ARITHMETIC_MISMATCH'
        return result
    result.update(status='MATCH_KAP_NOTICE_VIA_FORINVEST', payment_date=schedule['paymentDate'],
                  record_date=schedule['recordDate'], withholding_rate_percent=tax,
                  installment=schedule['payment'], share_group=row.get('shareGroup', ''))
    return result


def review_current_capital(row):
    """Snapshot consistency only; does not return historical shares."""
    capital, value, price = row.get('Capital'), row.get('MarketValue'), row.get('Close')
    if capital is None:
        return 'MISSING_CAPITAL'
    if capital <= 0 or value is None or price is None or price <= 0:
        return 'INVALID_CURRENT_SNAPSHOT'
    return ('CURRENT_SNAPSHOT_CONSISTENT' if abs(capital * price - value) <= Decimal('0.01')
            else 'CURRENT_SNAPSHOT_MISMATCH')


def reconcile_capital_anchor(capital, snapshot_date, anchor_date, reported, unit, actions):
    """Reconstruct a *candidate* capital, not verified shares or availability.

    Reverse all executed-history capital fields, including changes after the
    backtest end. A negative provider percentage has ambiguous units and blocks
    reconstruction instead of being guessed as a fractional cancellation.
    """
    if capital is None:
        return dict(status='MISSING_CURRENT_CAPITAL', candidate_capital='')
    factor = Decimal(1)
    factor_low = factor_high = Decimal(1)
    for event in actions:
        day = date.fromisoformat(event['Date'][:10])
        if not anchor_date < day <= snapshot_date:
            continue
        values = [Decimal(str(event.get(k) or 0)) for k in CAPITAL_FIELDS]
        if any(v < 0 for v in values):
            return dict(status='AMBIGUOUS_NEGATIVE_EVENT_UNITS', candidate_capital='')
        factor *= 1 + sum(values) / 100
        # A non-integral percentage is rounded by the provider. Bound its last
        # reported digit explicitly; never turn the difference into exact shares.
        uncertainty = sum((Decimal(1).scaleb(v.as_tuple().exponent) / 2
                           for v in values if v and v.as_tuple().exponent < 0), Decimal(0))
        factor_low *= 1 + (sum(values) - uncertainty) / 100
        factor_high *= 1 + (sum(values) + uncertainty) / 100
    candidate = capital / factor
    # Reporting-rounding tolerance only. It is never an exact legal quantity.
    status = ('CAPITAL_RECONCILES_AT_REPORTING_PRECISION' if
              abs(candidate - reported) <= Decimal(str(unit)) / 2
              else 'CAPITAL_REQUIRES_SOURCE_REVIEW')
    if (status == 'CAPITAL_REQUIRES_SOURCE_REVIEW' and factor_low > 0
            and capital / factor_high <= reported + Decimal(str(unit)) / 2
            and capital / factor_low >= reported - Decimal(str(unit)) / 2):
        status = 'PROVIDER_RATIO_ROUNDING_WARNING_NOT_EXACT_SHARES'
    return dict(status=status, candidate_capital=candidate,
                difference=candidate - reported, reporting_unit=unit,
                candidate_lower_bound=capital / factor_high,
                candidate_upper_bound=capital / factor_low)


def _checked_source(root, relative, expected):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or digest(path) != expected:
        raise ValueError('Source identity mismatch: ' + str(relative))
    return path


def notice_coverage_complete(coverages, start, end):
    """An incomplete first page is usable only with overlapping continuations."""
    frontier = end
    for coverage in sorted(coverages, key=lambda c: c['to'], reverse=True):
        upper = date.fromisoformat(coverage['to'])
        lower = date.fromisoformat((coverage['from'] if coverage.get('complete')
                                   else coverage['scannedBackTo'][:10]))
        if upper < frontier or coverage.get('contentUnavailableCount', 0):
            return False
        if lower <= frontier:
            frontier = lower
        if frontier <= start:
            return True
    return False


def build_market_review(*, review_root, price_archive, datastore, kap_dataset, companies,
                        aliases, start, end):
    """Reproducible isolated CSV review; no SQL, strategy or default config writes."""
    root = data_path(Path(review_root)/'responses').parent
    prices_root = data_path(Path(price_archive)/'responses').parent
    datastore, kap_dataset = data_path(datastore), data_path(kap_dataset)
    codes = set(companies)
    if set(aliases.values()) - codes:
        raise ValueError('Alias target is outside the requested universe')
    canonical = lambda code: aliases.get(code, code)
    responses = root / 'responses'
    source_hashes = {}

    def message(name):
        path = responses / name
        source_hashes[str(path)] = digest(path)
        return read_message(path)

    action_envelope, histories = message('actions_full_current.json')
    if set(map(canonical, histories)) != codes:
        raise ValueError('Corporate-action universe is incomplete')
    actions = {canonical(c): rows for c, rows in histories.items()}
    action_rows = [dict(company_code=canonical(code), **event) for code, rows in histories.items()
                   for event in rows if start <= date.fromisoformat(event['Date'][:10]) <= end]
    write_csv(root / 'corporate_actions.csv', action_rows)

    source_index = json.loads((prices_root / 'archive_sha256.json').read_text(encoding='utf-8'))
    bars, bar_keys = [], set()
    for name, expected in source_index.items():
        if not Path(name).name.startswith('prices_'):
            continue
        path = _checked_source(prices_root, name, expected)
        source_hashes[str(path)] = expected
        archive = read_forinvest_archive(path)
        for bar in daily_candles(archive):
            bar['company_code'] = canonical(bar['provider_code'])
            if bar['company_code'] not in codes or not start <= bar['session_date'] <= end:
                continue
            key = bar['company_code'], bar['session_date']
            if key in bar_keys:
                raise ValueError('Duplicate price across archives')
            bar_keys.add(key)
            bars.append(dict(bar, observed_at=archive['observed_at'], source_id=archive['sha256']))

    manifest = json.loads((datastore / 'manifest.json').read_text(encoding='utf-8'))
    references = {}
    for source in manifest['sources']:
        if source['kind'] != 'daily_prices':
            continue
        path = _checked_source(datastore, source['archived_path'], source['source_id'])
        source_hashes[str(path)] = source['source_id']
        for reference in read_daily_prices(path).records:
            code = canonical(reference['company_code'])
            key = code, reference['session_date']
            if code in codes and start <= key[1] <= end:
                if key in references:
                    raise ValueError('Duplicate official daily reference')
                references[key] = reference
    price_rows = []
    for bar in sorted(bars, key=lambda r: (r['company_code'], r['session_date'])):
        reference = references.get((bar['company_code'], bar['session_date']))
        comparison = (compare_adjusted_bar(bar, reference, actions[bar['company_code']],
                                           bar['observed_at'].date()) if reference else
                      dict(status='MISSING_OFFICIAL_REFERENCE'))
        price_rows.append(dict(company_code=bar['company_code'], session_date=bar['session_date'],
            **comparison, forinvest_source_id=bar['source_id'],
            bist_source_id=reference['source_id'] if reference else '',
            volume_reported=bar['volume'] is not None, price_basis='CORPORATE_ACTION_ADJUSTED',
            dividend_policy='EMBEDDED_NO_EXTRA_CASH',
            historical_version_certified=False, execution_approved=False))
    fields = list(dict.fromkeys(k for r in price_rows for k in r))
    write_csv(root / 'daily_price_verification.csv', price_rows, fields=fields)
    missing = [dict(company_code=c, session_date=d, suspended_code=r['suspended_code'],
                    close=r['close'], status='OFFICIAL_ROW_WITHOUT_PROVIDER_BAR')
               for (c, d), r in sorted(references.items()) if (c, d) not in bar_keys]
    write_csv(root / 'missing_price_bars.csv', missing,
              fallback_fields=['company_code', 'session_date', 'suspended_code', 'close', 'status'])

    notices, dividend_sources = {}, {}
    coverages = []
    for path in sorted(responses.glob('dividend_index_*.json')):
        # Keep failed requests in the archive; never count them as coverage.
        try:
            _, data = message(path.name)
        except ValueError:
            continue
        if isinstance(data, dict) and 'coverage' in data:
            coverages.append(data['coverage'])
    for path in sorted(responses.glob('dividend_detail_*.json')):
        envelope, data = message(path.name)
        if not data.get('coverage', {}).get('complete'):
            raise ValueError('Incomplete targeted dividend response')
        for notice in data.get('notices', []):
            notices[notice['kapUrl']] = notice
            dividend_sources[notice['kapUrl']] = digest(path)
    dividend_rows = []
    # A one-year lookback is required for the earliest month-end dividend yield.
    dividend_start = date(start.year - 1, start.month, start.day)
    index_complete = notice_coverage_complete(coverages, dividend_start, end)
    for provider, events in histories.items():
        for event in events:
            if not dividend_start <= date.fromisoformat(event['Date'][:10]) <= end:
                continue
            if not (event.get('GrossDividendAmount') or event.get('NetDividendAmount')):
                continue
            candidates = [n for n in notices.values() if n.get('code') == provider and any(
                s.get('finalExDate') == event['Date'][:10] for s in n.get('paymentSchedule', []))]
            notice = max(candidates, key=lambda n: n['publishDate']) if candidates else None
            row = review_dividend_event(event, notice)
            dividend_rows.append(dict(company_code=canonical(provider), **row,
                notice_source_sha256=dividend_sources.get(row['source_url'], ''),
                verification_scope='KAP_TABLE_PARSED_BY_FORINVEST_NOT_INDEPENDENT_FETCH',
                add_cash_to_adjusted_prices=False))
    fields = list(dict.fromkeys(k for r in dividend_rows for k in r))
    write_csv(root / 'dividend_verification.csv', dividend_rows, fields=fields)

    _, current = message('current_market_anchor.json')
    _, future = message('future_capital.json')
    proposals = [dict(company_code=canonical(code), **event, applied_to_history=False,
                      review_status='PROPOSAL_NOT_HISTORICAL_EVIDENCE')
                 for code, events in future.items() for event in events]
    write_csv(root / 'capital_proposals.csv', proposals)
    anchors = []
    for report in load_financial_reports(kap_dataset, supplemental_reviews_path=None):
        if report.company_ticker not in codes:
            continue
        values = [i.value for i in report.items if i.item_code == 'PAID_IN_CAPITAL' and i.value is not None]
        if len(values) != 1:
            continue
        anchors.append(dict(company_code=report.company_ticker, period_end=report.period_end,
            published_at=report.published_at, consolidated=report.is_consolidated,
            version=report.version, paid_in_capital=values[0] * report.unit_multiplier,
            currency=report.currency, reporting_unit=report.unit_multiplier,
            source_id=report.source_report_id, source_url=report.source_url,
            effective_market_date='', shares_verified=False))
    write_csv(root / 'kap_capital_anchors.csv', anchors)
    capital_rows = []
    capital_history = []
    for row in current:
        code = canonical(row['Code'])
        own = sorted((a for a in anchors if a['company_code'] == code), key=lambda a: (a['period_end'], a['published_at']))
        latest = own[-1] if own else {}
        for anchor in own:
            if anchor['currency'] != 'TRY':
                continue
            comparison = reconcile_capital_anchor(row.get('Capital'), date.fromisoformat(row['Date'][:10]),
                anchor['period_end'], anchor['paid_in_capital'], anchor['reporting_unit'], actions[code])
            capital_history.append(dict(company_code=code, period_end=anchor['period_end'],
                published_at=anchor['published_at'], source_id=anchor['source_id'],
                consolidated=anchor['consolidated'], reported_capital=anchor['paid_in_capital'],
                **comparison, historical_shares_verified=False))
        capital_rows.append(dict(company_code=code, snapshot_date=row.get('Date', ''),
            capital=row.get('Capital'), current_consistency=review_current_capital(row),
            latest_kap_capital=latest.get('paid_in_capital'), latest_kap_period=latest.get('period_end'),
            kap_anchor_count=len(own), historical_shares_verified=False,
            blockers='MARKET_EFFECTIVE_DATES|QUOTED_UNIT_NOMINAL|SHARE_CLASS|HISTORY_COVERAGE'))
    write_csv(root / 'share_count_review.csv', capital_rows)
    # A separate screener response may expose only rounded capital. Preserve it
    # as supplementary evidence without replacing the missing exact CP value.
    if (responses / 'arclk_capital.json').exists():
        envelope, supplemental = message('arclk_capital.json')
        write_csv(root / 'supplemental_capital_snapshot.csv', [dict(**row,
            observed_at=envelope['received_at'], precision='SOURCE_REPORTED_UNCERTIFIED',
            historical_shares_verified=False) for row in supplemental])
    write_csv(root / 'capital_history_comparison.csv', capital_history,
              fields=list(dict.fromkeys(k for r in capital_history for k in r)))
    # Pin each KAP CSV/raw source as well as its manifest; no unreviewed file changes.
    receipt = json.loads((kap_dataset / 'collection_receipt.json').read_text(encoding='utf-8'))
    _checked_source(kap_dataset, 'manifest.csv', receipt['manifest_sha256'])
    source_hashes[str(kap_dataset / 'manifest.csv')] = receipt['manifest_sha256']
    for name, expected in receipt['source_file_sha256'].items():
        path = _checked_source(kap_dataset, name, expected)
        source_hashes[str(path)] = digest(path)
    summary = dict(status='ISOLATED_EVIDENCE_REVIEW_NO_ACTIVE_PROMOTION', companies=len(codes),
        daily_bars=len(price_rows), price_statuses=dict(Counter(r['status'] for r in price_rows)),
        official_rows_without_provider_bar=len(missing), dividend_events=len(dividend_rows),
        dividend_statuses=dict(Counter(r['status'] for r in dividend_rows)),
        dividend_notice_index_coverage_complete=index_complete,
        dividend_notice_index_batches=len(coverages),
        current_capital_statuses=dict(Counter(r['current_consistency'] for r in capital_rows)),
        kap_capital_anchors=len(anchors), historical_shares_verified=0,
        capital_history_statuses=dict(Counter(r['status'] for r in capital_history)),
        proposals_not_applied=len(proposals), source_sha256=source_hashes,
        limitations=['Adjusted series net/gross methodology is not certified.',
                     'A notice match is not a complete no-dividend proof.',
                     'Current capital is never backdated; historical share proof remains required.',
                     'No daily bars, volumes, zero dividends or share counts are fabricated.'])
    (root / 'review_summary.json').write_text(json.dumps(summary, default=str, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary

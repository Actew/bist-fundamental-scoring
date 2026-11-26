"""ForInvest balance staging; importing this module never connects or writes to SQL.

The response is kept unchanged. Only explicitly mapped industrial/REIT lines
become FinancialItemData. Missing report metadata never comes from a KAP
reference implicitly. A reviewed DTO cannot be available before observation.

For an existing authenticated MCP client:
    await fetch_balance_archive(client, companies=['ASTOR', 'EKGYO'],
                                output_path='data/new_balance/response.json')
The separate scripts.compare_forinvest_balances command reads that archive.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

from src.file_io import data_path
from src.normalization.financial_items import normalize_item_name
from src.providers.data import FinancialItemData, FinancialReportData
from src.company_data_rules import fiscal_period


BALANCE_LINES = {
    3: ('TOTAL_CURRENT_ASSETS', 'DÖNEN VARLIKLAR'),
    4: ('CASH_AND_CASH_EQUIVALENTS', 'Nakit ve Nakit Benzerleri'),
    46: ('TOTAL_ASSETS', 'TOPLAM VARLIKLAR'),
    49: ('TOTAL_CURRENT_LIABILITIES', 'KISA VADELİ YÜKÜMLÜLÜKLER'),
    50: ('SHORT_TERM_BORROWINGS', 'Kısa Vadeli Borçlanmalar'),
    51: ('CURRENT_PORTION_OF_LONG_TERM_BORROWINGS', 'Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları'),
    75: ('LONG_TERM_BORROWINGS', 'Uzun Vadeli Borçlanmalar'),
    96: ('TOTAL_EQUITY', 'Ö Z K A Y N A K L A R'),
    97: ('EQUITY_ATTRIBUTABLE_TO_OWNERS', 'ANA ORTAKLIĞA AİT ÖZKAYNAKLAR'),
    98: ('PAID_IN_CAPITAL', 'Ödenmiş Sermaye'),
    114: ('NONCONTROLLING_INTERESTS', 'KONTROL GÜCÜ OLMAYAN PAYLAR'),
}


class ForInvestBalanceError(ValueError):
    pass


def _aware(value, name):
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ForInvestBalanceError(f'{name} requires an aware datetime')
    return value


def _period(term):
    if not isinstance(term, str) or not re.fullmatch(r'\d{4}-(3|6|9|12)', term):
        raise ForInvestBalanceError('Period must be YYYY-3/6/9/12')
    year, month = map(int, term.split('-'))
    return date(year, month, 31 if month in (3, 12) else 30)


def _codes(companies):
    values = tuple(companies)
    if not values or any(not isinstance(c, str) or not re.fullmatch(r'[A-Z0-9]{2,10}', c) for c in values):
        raise ForInvestBalanceError('Use explicit uppercase BIST company codes')
    if len(set(values)) != len(values):
        raise ForInvestBalanceError('Duplicate company codes')
    return values


def _amount(value):
    if value is None or isinstance(value, str) and not value.strip():
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ForInvestBalanceError('Invalid monetary value')
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ForInvestBalanceError('Invalid monetary value') from exc
    if not result.is_finite():
        raise ForInvestBalanceError('Non-finite monetary value')
    return result


@dataclass(frozen=True)
class ForInvestBalanceLine:
    line_code_id: int
    item: FinancialItemData
    reported_value: Decimal | None
    issue: str = ''


@dataclass(frozen=True)
class ReviewedBalanceMetadata:
    """Explicit external review, not inferred from an amount match or request."""
    currency: str
    published_at: datetime
    version: int
    is_consolidated: bool
    source_url: str
    evidence_ids: tuple[str, ...]
    measurement_regime: str = 'unknown'
    measurement_date: date | None = None
    value_origin: str = 'observed_snapshot'
    version_id: str = ''
    source_filing_period_end: date | None = None
    origin_published_at: datetime | None = None


@dataclass(frozen=True)
class ForInvestBalanceSnapshot:
    company_code: str
    term: str
    period_end: date
    requested_consolidated: bool
    observed_at: datetime
    response_sha256: str
    source_path: Path
    source_row_count: int
    lines: tuple[ForInvestBalanceLine, ...]

    @property
    def items(self):
        return tuple(line.item for line in self.lines)

    @property
    def source_id(self):
        scope = 'C' if self.requested_consolidated else 'S'
        return f'{self.company_code}:{self.term}:{scope}:{self.response_sha256}'

    def to_financial_report(self, metadata: ReviewedBalanceMetadata) -> FinancialReportData:
        """Opt-in DTO conversion; still unavailable before this snapshot was seen.

        Template zero lines remain missing. Publication/version/currency/scope
        must be explicitly reviewed. This method does not import into SQL.
        """
        if not isinstance(metadata, ReviewedBalanceMetadata):
            raise ForInvestBalanceError('Reviewed report metadata is required')
        _aware(metadata.published_at, 'published_at')
        _aware(self.observed_at, 'observed_at')
        if (not isinstance(metadata.currency, str) or not re.fullmatch(r'[A-Z]{3}', metadata.currency)
                or type(metadata.version) is not int or metadata.version < 1
                or type(metadata.is_consolidated) is not bool
                or metadata.is_consolidated != self.requested_consolidated
                or not isinstance(metadata.source_url, str) or not metadata.source_url.startswith('https://')
                or not isinstance(metadata.evidence_ids, tuple) or not metadata.evidence_ids
                or any(not isinstance(x, str) or not x.strip() for x in metadata.evidence_ids)):
            raise ForInvestBalanceError('Incomplete or conflicting reviewed metadata')
        if metadata.published_at > self.observed_at or metadata.published_at.date() < self.period_end:
            raise ForInvestBalanceError('Inconsistent publication/observation dates')
        if metadata.measurement_regime not in {'unknown', 'nominal', 'restated'}:
            raise ForInvestBalanceError('Unknown measurement regime')
        if metadata.measurement_regime == 'restated' and metadata.measurement_date is None:
            raise ForInvestBalanceError('Restated values require an explicit measurement date')
        if metadata.origin_published_at is not None:
            _aware(metadata.origin_published_at, 'origin_published_at')
            if metadata.origin_published_at > self.observed_at:
                raise ForInvestBalanceError('Source revision was not published at observation')
        report = FinancialReportData(
            company_ticker=self.company_code, year=int(self.term.split('-')[0]),
            period={3: 'Q1', 6: 'H1', 9: 'Q3', 12: 'FY'}[int(self.term.split('-')[1])],
            period_end=self.period_end, version=metadata.version,
            published_at=metadata.published_at, available_at=self.observed_at,
            is_consolidated=metadata.is_consolidated, currency=metadata.currency,
            unit_multiplier=1, source_name='FORINVEST_BALANCE_SNAPSHOT',
            source_report_id=self.source_id, source_url=metadata.source_url, items=self.items,
            correction_status='OBSERVED_SNAPSHOT_NOT_HISTORICAL_VERSION_CERTIFICATION',
            measurement_evidence=metadata.evidence_ids,
            measurement_regime=metadata.measurement_regime, measurement_date=metadata.measurement_date,
            value_origin=metadata.value_origin, version_id=metadata.version_id or self.source_id,
            source_filing_period_end=metadata.source_filing_period_end,
            origin_published_at=metadata.origin_published_at, observed_at=self.observed_at,
            historical_version_certified=False,
        )
        from src.services.point_in_time import report_known_at
        try:
            report_known_at(report)
        except ValueError as exc:
            raise ForInvestBalanceError(str(exc)) from exc
        return report


def load_balance_snapshots(response_path, *, companies, term):
    """Read an archived request/response; exact period only, no latest fallback."""
    path = data_path(response_path)
    body = path.read_bytes()
    try:
        archive = json.loads(body.decode('utf-8-sig'), parse_float=Decimal)
        request, response = archive['request'], archive['response']
        observed = datetime.fromisoformat(archive['received_at'])
    except (ValueError, KeyError, TypeError) as exc:
        raise ForInvestBalanceError('Expected an archived request, response and received_at') from exc
    _aware(observed, 'received_at')
    codes, period_end = _codes(companies), _period(term)
    if period_end > observed.date():
        raise ForInvestBalanceError('Future reporting period')
    if not isinstance(request, dict) or not isinstance(response, dict):
        raise ForInvestBalanceError('Request and response must be objects')
    if request.get('type') != 'balance' or type(request.get('consolidated')) is not bool:
        raise ForInvestBalanceError('An explicit balance scope is required')
    if not isinstance(request.get('codes'), list) or not set(codes).issubset(request['codes']):
        raise ForInvestBalanceError('Company is outside the archived request')
    if response.get('isError', response.get('is_error', False)):
        raise ForInvestBalanceError('Provider returned an error')
    data = response.get('structuredContent', response.get('structured_content'))
    if data is None:
        for block in response.get('content', []):
            if block.get('type') == 'text':
                try:
                    data = json.loads(block['text'], parse_float=Decimal)
                    break
                except (ValueError, KeyError):
                    continue
    if not isinstance(data, dict):
        raise ForInvestBalanceError('No structured balance response')
    snapshots = []
    for company in codes:
        mapped=fiscal_period(company,int(term.split('-')[0]),{3:'Q1',6:'H1',9:'Q3',12:'FY'}[int(term.split('-')[1])])
        period_end=mapped.end
        if period_end>observed.date():raise ForInvestBalanceError('Future issuer fiscal period')
        block = data.get(company, {})
        if not isinstance(block, dict):
            raise ForInvestBalanceError('Invalid company response')
        if term not in block.get('periods', []) or term not in block.get('statements', {}):
            raise ForInvestBalanceError(f'{company}: exact period {term} is unavailable')
        rows = block['statements'][term]
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ForInvestBalanceError('Invalid balance rows')
        if not any(row.get('lineCodeId') in (3, 46, 49) for row in rows):
            raise ForInvestBalanceError('Unsupported balance template; bank mapping is not enabled')
        lines = []
        for line_id, (code, label) in BALANCE_LINES.items():
            matches = [r for r in rows if r.get('lineCodeId') == line_id]
            if len(matches) > 1:
                raise ForInvestBalanceError(f'{company}: duplicate line {line_id}')
            if not matches:
                value, issue, name = None, 'MISSING_LINE', label
            else:
                row = matches[0]
                name = row.get('description', '')
                if not isinstance(name, str) or normalize_item_name(name) != normalize_item_name(label):
                    raise ForInvestBalanceError(f'{company}: code/label mismatch for {line_id}')
                value = _amount(row.get('value'))
                issue = 'MISSING_VALUE' if value is None else 'ZERO_REQUIRES_REVIEW' if value == 0 else ''
            # Keep original zero in reported_value; never activate a template zero.
            item = FinancialItemData(
                statement_type='balance_sheet', item_code=code, item_name=name,
                value=value if not issue else None, period_end=period_end,
            )
            lines.append(ForInvestBalanceLine(line_id, item, value, issue))
        snapshots.append(ForInvestBalanceSnapshot(
            company, term, period_end, request['consolidated'], observed,
            hashlib.sha256(body).hexdigest(), path, len(rows), tuple(lines)))
    return tuple(snapshots)


async def fetch_balance_archive(client, *, companies, output_path, consolidated=True, limit=2):
    """Use an already authenticated MCP client. No login, SQL or retry side effects.

    Output must be new. Full MCP content and exact serialized number literals
    are preserved; do not supply OAuth tokens or credentials in this archive.
    """
    codes = _codes(companies)
    if type(consolidated) is not bool or type(limit) is not int or not 1 <= limit <= 20:
        raise ForInvestBalanceError('Invalid scope or period limit')
    path = Path(output_path)
    if path.exists():
        raise FileExistsError(path)
    request = {'codes': list(codes), 'type': 'balance', 'consolidated': consolidated, 'limit': limit}
    result = await client.call_tool('financialStatements', request)
    if not hasattr(result, 'model_dump_json'):
        raise ForInvestBalanceError('Expected an MCP CallToolResult')
    serialized = result.model_dump_json(by_alias=True)
    # Validate before storing, without converting the response's number literals.
    decoded = json.loads(serialized, parse_float=Decimal)
    observed = datetime.now(timezone.utc)
    envelope = ('{"request":' + json.dumps(request, ensure_ascii=False)
                + ',"response":' + serialized
                + ',"received_at":' + json.dumps(observed.isoformat()) + '}')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        stream.write(envelope)
    if decoded.get('isError', decoded.get('is_error', False)):
        raise ForInvestBalanceError('Provider error archived; no automatic retry')
    return path


def read_forinvest_archive(path):
    """Prefer the provider's JSON text so decimal literals survive transport.

    This reads staged evidence only. Observation is not historical publication,
    requested scope is not verified scope, and a present value is not approval.
    """
    path=data_path(path);body=path.read_bytes()
    try:
        envelope=json.loads(body.decode('utf-8-sig'),parse_float=Decimal)
        request,response=envelope['request'],envelope['response']
        observed=_aware(datetime.fromisoformat(envelope['received_at']),'received_at')
        if not isinstance(request,dict) or not isinstance(response,dict):
            raise ValueError('Expected request and response objects')
        _codes(request['codes'])
        if response.get('isError',response.get('is_error',False)):
            raise ValueError('Provider returned an error')
        data=None
        for block in response.get('content',[]):
            if block.get('type')=='text':
                try:data=json.loads(block['text'],parse_float=Decimal)
                except (ValueError,TypeError,KeyError):continue
                break
        if data is None:data=response.get('structuredContent',response.get('structured_content'))
        if not isinstance(data,dict):raise ValueError('No complete JSON object')
    except (ValueError,TypeError,KeyError) as exc:
        raise ForInvestBalanceError('Invalid ForInvest archive: '+path.name) from exc
    return dict(path=path,sha256=hashlib.sha256(body).hexdigest(),request=request,
                observed_at=observed,data=data)


def statement_periods(archive):
    """Yield exact provider periods and all rows, including blanks and zeros."""
    request,data=archive['request'],archive['data']
    kind=request.get('type')
    if kind not in {'balance','income','cashFlow'} or type(request.get('consolidated')) is not bool:
        raise ForInvestBalanceError('Explicit financial statement type and scope required')
    unexpected=set(data)-set(request['codes'])
    if unexpected:raise ForInvestBalanceError('Unrequested statement company')
    for code,block in data.items():
        if kind=='income':
            periods={request.get('term'):block}
        else:
            if not isinstance(block,dict) or not isinstance(block.get('periods'),list) or not isinstance(block.get('statements'),dict):
                raise ForInvestBalanceError('Invalid financial period structure')
            if len(block['periods'])!=len(set(block['periods'])) or set(block['periods'])!=set(block['statements']):
                raise ForInvestBalanceError('Declared financial periods disagree with rows')
            periods=block['statements']
        for term,rows in periods.items():
            _period(term)  # Validate the provider label before mapping fiscal ends.
            year,month=map(int,term.split('-'))
            end=fiscal_period(code,year,{3:'Q1',6:'H1',9:'Q3',12:'FY'}[month]).end
            if end>archive['observed_at'].date():raise ForInvestBalanceError('Future financial period')
            if not isinstance(rows,list) or any(not isinstance(row,dict) for row in rows):
                raise ForInvestBalanceError('Invalid financial rows')
            for row in rows:
                if type(row.get('lineCodeId')) is not int or not isinstance(row.get('description'),str):
                    raise ForInvestBalanceError('Missing financial row identity')
                _amount(row.get('value'))
            yield code,term,end,rows


def daily_candles(archive):
    """Validate daily session labels; never infer raw/adjusted or fill a gap."""
    from zoneinfo import ZoneInfo
    request=archive['request']
    if request.get('period')!='1440' or 'type' in request:
        raise ForInvestBalanceError('Only explicit daily candles are allowed')
    try:
        start=datetime.strptime(request['from'],'%Y%m%d%H%M%S').date()
        end=datetime.strptime(request['to'],'%Y%m%d%H%M%S').date()
    except (ValueError,KeyError,TypeError) as exc:
        raise ForInvestBalanceError('Explicit daily date range required') from exc
    if end<start:raise ForInvestBalanceError('Reversed daily date range')
    seen=set()
    for code,rows in archive['data'].items():
        if code not in request['codes']:raise ForInvestBalanceError('Unrequested daily company')
        if not isinstance(rows,list):
            raise ForInvestBalanceError('Summarized or unsupported price response; request smaller daily windows')
        for index,row in enumerate(rows):
            try:
                stamp=_aware(datetime.fromisoformat(row['date']),'bar timestamp')
                day=stamp.astimezone(ZoneInfo('Europe/Istanbul')).date()
            except (ValueError,TypeError,KeyError) as exc:
                raise ForInvestBalanceError('Invalid daily timestamp') from exc
            if not start<=day<=end:raise ForInvestBalanceError('Daily candle outside requested range')
            if (code,day) in seen:raise ForInvestBalanceError('Duplicate daily candle')
            seen.add((code,day))
            values={key:_amount(row.get(key)) for key in ('open','high','low','close','volume','amount')}
            flags=[]
            if any(values[k] is None or values[k]<=0 for k in ('open','high','low','close')):
                flags.append('MISSING_OR_NONPOSITIVE_OHLC')
            elif (values['high']<max(values[k] for k in ('open','low','close'))
                    or values['low']>min(values[k] for k in ('open','high','close'))):
                flags.append('INCONSISTENT_OHLC')
            if values['volume'] is None:flags.append('VOLUME_NOT_REPORTED')
            elif values['volume']<0:flags.append('NEGATIVE_VOLUME')
            yield dict(provider_code=code,session_date=day,bar_timestamp=row['date'],
                       source_row=index,**values,quality_flags='|'.join(flags))

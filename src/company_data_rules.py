"""Reviewed issuer calendars, security halts and provider cash-flow treatment."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from src.file_io import data_path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_RULES=ROOT/'config/company_data_rules.json'
PERIOD_MONTHS={'Q1':3,'H1':6,'Q3':9,'FY':12}


@dataclass(frozen=True)
class FiscalPeriod:
    fiscal_year: int
    period: str
    start: date
    end: date


@dataclass(frozen=True)
class TradingHalt:
    company_code: str
    session_date: date
    available_at: datetime
    source_id: str
    source_url: str


@lru_cache(maxsize=8)
def _rules_content(path,mtime_ns,size):
    content=Path(path).read_bytes();data=json.loads(content)
    if set(data)!={'schema_version','fiscal_calendars','trading_halts','price_policies'} or data['schema_version']!=1:
        raise ValueError('Unsupported company data rules')
    for code,rule in data['fiscal_calendars'].items():
        if (not code or type(rule.get('start_month')) is not int or not 1<=rule['start_month']<=12
            or rule.get('year_label')!='START_YEAR'
            or not isinstance(rule.get('first_fiscal_year'),int) or not isinstance(rule.get('last_fiscal_year'),int)
            or rule['first_fiscal_year']>rule['last_fiscal_year'] or not rule.get('source_urls')):
            raise ValueError('Invalid fiscal calendar rule')
    seen=set()
    for rule in data['trading_halts']:
        day=date.fromisoformat(rule['session_date']);stamp=datetime.fromisoformat(rule['available_at'])
        key=rule['company_code'],day
        if (key in seen or stamp.tzinfo is None or stamp.date()>day or not rule['source_id']
            or rule.get('valuation')!='LAST_VALID_CLOSE' or rule.get('execution')!='DEFER_WHOLE_REBALANCE'
            or urlparse(rule['source_url']).hostname not in {'kap.org.tr','www.kap.org.tr','www.borsaistanbul.com'}):
            raise ValueError('Invalid or duplicate reviewed trading halt')
        seen.add(key)
    for policy in data['price_policies'].values():
        if (policy.get('price_basis')!='CORPORATE_ACTION_ADJUSTED' or policy.get('dividend_basis')!='EMBEDDED'
            or policy.get('cash_dividends')!='DO_NOT_ADD' or policy.get('capital_actions')!='DO_NOT_APPLY_AGAIN'
            or policy.get('execution')!='NOT_RAW_EXECUTION_PRICES' or not policy.get('evidence')):
            raise ValueError('Unsafe adjusted-price cash-flow policy')
    return content


def load_company_data_rules(path=DEFAULT_RULES):
    # Callers receive a copy, so one experiment cannot mutate another's rules.
    path=Path(path).resolve();stat=path.stat()
    return json.loads(_rules_content(str(path),stat.st_mtime_ns,stat.st_size))


def fiscal_period(company,year,period,*,rules_path=DEFAULT_RULES):
    if type(year) is not int or period not in PERIOD_MONTHS:raise ValueError('Invalid fiscal year/period')
    rule=load_company_data_rules(rules_path)['fiscal_calendars'].get(company.strip().upper())
    month=1
    if rule:
        if not rule['first_fiscal_year']<=year<=rule['last_fiscal_year']:
            raise ValueError('Fiscal year outside reviewed issuer calendar')
        month=rule['start_month']
    end_index=year*12+month-1+PERIOD_MONTHS[period]-1
    end_year,end_month=divmod(end_index,12);end_month+=1
    return FiscalPeriod(year,period,date(year,month,1),date(end_year,end_month,monthrange(end_year,end_month)[1]))


def validate_issuer_report_period(report,*,rules_path=DEFAULT_RULES):
    rules=load_company_data_rules(rules_path)
    if report.company_ticker not in rules['fiscal_calendars']:return
    period=fiscal_period(report.company_ticker,report.year,report.period,rules_path=rules_path)
    if report.period_end!=period.end:raise ValueError('Report end differs from reviewed issuer fiscal calendar')
    for item in report.items:
        if item.period_end is not None and item.period_end!=period.end:
            raise ValueError('Item end differs from reviewed issuer fiscal calendar')
        if item.statement_type in {'income_statement','cash_flow'} and item.period_start is not None and item.period_start!=period.start:
            raise ValueError('Item YTD start differs from reviewed issuer fiscal calendar')


def reviewed_trading_halts(*,company_codes=None,rules_path=DEFAULT_RULES):
    return tuple(TradingHalt(r['company_code'],date.fromisoformat(r['session_date']),
        datetime.fromisoformat(r['available_at']),r['source_id'],r['source_url'])
        for r in load_company_data_rules(rules_path)['trading_halts']
        if company_codes is None or r['company_code'] in company_codes)


def forinvest_price_policy(*,rules_path=DEFAULT_RULES,evidence_root=ROOT):
    policy=load_company_data_rules(rules_path)['price_policies']['FORINVEST_DAILY']
    root=Path(evidence_root).resolve()
    for evidence in policy['evidence']:
        path=data_path(evidence['path'], root=root)
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=evidence['sha256']:
            raise ValueError('Adjusted-price policy evidence changed or escaped archive')
    return policy

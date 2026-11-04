"""Statement-specific numerical corroboration; never infer an unreported FX rate."""
from datetime import date
from decimal import Decimal
import re

from src.providers.price_index import normalized, MONTHS
from src.providers.fx_measurement import compact
from src.providers.materiality import load_policy, compare_amounts, WARNING

TOKEN=r'\(?-?\d[\d.]*\)?|-'


def amount(token):
    return Decimal(0) if token=='-' else Decimal(token.replace('.','').replace('(','-').replace(')',''))


def da_item(report):
    items=[i for i in report.items if i.item_code=='DEPRECIATION_AND_AMORTIZATION' and i.statement_type=='cash_flow']
    if len(items)!=1 or items[0].value is None or items[0].comparative_value is None:
        raise ValueError('Missing unique current/comparative cash-flow depreciation')
    return items[0]


def dated_columns(text,end,count):
    # Most recent header before a row. First occurrence of each year's end date
    # is cumulative YTD; later repeated dates are quarter-only columns.
    pattern=r'(\d{1,2})\s+('+'|'.join(MONTHS)+r')\s+(20\d{2})'
    dates=[date(int(y),MONTHS.index(m)+1,int(d)) for d,m,y in re.findall(pattern,text)]
    dates=dates[-count:]
    prior=end.replace(year=end.year-1)
    if len(dates)!=count or not dates or dates[0]!=end or prior not in dates or '1ocak' not in compact(text):
        raise ValueError('D&A expense column dates not bound to cumulative source periods')
    return 0,dates.index(prior)


def corroborate_depreciation(report,pages,*,materiality_policy=None):
    """Reconcile reported CF D&A with expense rows, both current and comparative."""
    source=da_item(report)
    policy=materiality_policy or load_policy()
    if (source.period_start!=date(report.year,1,1) or source.period_end!=report.period_end
            or source.comparative_period_start!=date(report.year-1,1,1)
            or source.comparative_period_end!=report.period_end.replace(year=report.year-1)):
        raise ValueError('D&A cash-flow periods not verified')
    matches=[];components=[]
    for page in pages:
        text=normalized(page['text'])
        if 'nakit akis' in text[:650]:continue
        offset=0
        for line in text.splitlines(keepends=True):
            # A clean D&A expense line excludes impairment and asset rollforwards.
            label=re.match(r'^\s*(amortisman ve itfa (?:payi\s*)?(?:giderleri)?|kullanim hakki varliklari itfa payi)\s*(?:\(-\))?\s+((?:\(?-?\d[\d.]*\)?\s*|\-\s*)+)\s*$',line)
            if label:
                tokens=re.findall(TOKEN,label[2]);numbers=[amount(t) for t in tokens]
                if len(numbers) in (2,4):
                    try:ci,pi=dated_columns(text[:offset],report.period_end,len(numbers))
                    except ValueError:offset+=len(line);continue
                    proof=dict(page=page['page'],label=label[1].strip(),current=str(abs(numbers[ci])),prior=str(abs(numbers[pi])),
                               current_column=ci,prior_column=pi)
                    if label[1].strip() in {'amortisman ve itfa payi','amortisman ve itfa payi giderleri'}:
                        # Require the group expenses-by-nature note. A near-match
                        # in a cost-of-sales/segment subtotal is a scope change.
                        if 'niteliklerinegoregiderler' in compact(text[:1100]):
                            checks=[compare_amounts(v,n,unit_multiplier=report.unit_multiplier,policy=policy)
                                    for v,n in ((source.value,abs(numbers[ci])),(source.comparative_value,abs(numbers[pi])))]
                            if all(c is not None for c in checks):
                                proof['pair_checks']=checks
                                matches.append(proof)
                    elif report.company_ticker=='EREGL':
                        components.append(proof)
            offset+=len(line)
        # ENKA's expenses-by-nature note prints an unlabeled grand total, after
        # separate depreciation and amortisation/depletion subtotals.
        if ('niteliklerine gore giderler' in text and 'itfa ve tukenme paylari' in text
                and 'personel giderlerinin' in text):
            section=text[:text.index('personel giderlerinin')]
            pairs=[re.findall(TOKEN,line) for line in section.splitlines()
                   if re.fullmatch(r'\s*\d[\d.]*\s+\d[\d.]*\s*',line)]
            if len(pairs)>=3:
                dep,amort,total=([amount(t) for t in pair] for pair in pairs[-3:])
                if (all(dep[i]+amort[i]==total[i] for i in (0,1))
                        and total==[source.value,source.comparative_value]):
                    dated_columns(section,report.period_end,2)
                    matches.append(dict(page=page['page'],label='reconciled_expense_note_total',current=str(total[0]),prior=str(total[1])))
    if components and (sum(Decimal(x['current']) for x in components)==source.value
                       and sum(Decimal(x['prior']) for x in components)==source.comparative_value):
        matches.append(dict(label='sum_of_expense_and_rou_rows',components=components,
                            current=str(source.value),prior=str(source.comparative_value)))
    if not matches:raise ValueError('D&A expense and cash-flow amounts do not reconcile')
    pairs={(m['current'],m['prior']) for m in matches}
    if len(pairs)>1:raise ValueError('Ambiguous D&A expense counterparts')
    proof=matches[0]
    warning=any(c['status']=='ACCEPTED_WITH_WARNING' for c in proof.get('pair_checks',[]))
    return dict(method='same_filing_expense_reconciliation',current=str(source.value),prior=str(source.comparative_value),proof=proof,
                warnings=[WARNING] if warning else [],materiality_policy_version=policy.version,materiality_policy_sha256=policy.sha256)


def cash_bridge(report):
    """Check current/prior cash rollforwards including separately reported FX/inflation."""
    names={
        'opening':'donem basi nakit ve nakit benzerleri',
        'closing':'donem sonu nakit ve nakit benzerleri',
        'fx':'yabanci para cevrim farklarinin nakit ve nakit benzerleri uzerindeki etkisi',
        'inflation':'enflasyon etkisi',
    }
    rows=[i for i in report.items if i.statement_type=='cash_flow']
    def get(code=None,name=None,optional=False):
        found=[i for i in rows if i.item_code==code] if code else [i for i in rows if normalized(i.item_name).strip()==name]
        if not found and optional:return None
        if len(found)!=1 or found[0].value is None or found[0].comparative_value is None:
            raise ValueError('Cash bridge missing/ambiguous published input: '+str(code or name))
        if (found[0].period_start!=date(report.year,1,1) or found[0].period_end!=report.period_end
                or found[0].comparative_period_start!=date(report.year-1,1,1)
                or found[0].comparative_period_end!=report.period_end.replace(year=report.year-1)):
            raise ValueError('Cash bridge column periods differ')
        return found[0]
    inputs={key:get(name=name,optional=key=='inflation') for key,name in names.items()}
    for key,code in [('operating','CASH_FLOW_FROM_OPERATING_ACTIVITIES'),('investing','CASH_FLOW_FROM_INVESTING_ACTIVITIES'),('financing','CASH_FLOW_FROM_FINANCING_ACTIVITIES')]:
        inputs[key]=get(code=code)
    checks=[]
    for field in ('value','comparative_value'):
        amounts={key:getattr(item,field) if item else Decimal(0) for key,item in inputs.items()}
        residual=amounts['closing']-sum(amounts[k] for k in ('opening','operating','investing','financing','fx','inflation'))
        if residual!=0:raise ValueError('Published cash rollforward does not reconcile: '+str(residual))
        checks.append(dict(column=field,inputs={k:str(v) for k,v in amounts.items()},residual=str(residual)))
    return checks

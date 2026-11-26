"""Explicit research-only quality/value screen; does not weaken strict scoring."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from decimal import InvalidOperation, localcontext
import hashlib
import json
from pathlib import Path
import tomllib

from src.file_io import data_path
from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog

DEFAULT_STRATEGY = Path(__file__).resolve().parents[2] / "config/research_balanced_strategy.toml"
FINANCIAL_CODES = frozenset(("RETURN_ON_EQUITY", "RETURN_ON_ASSETS", "NET_PROFIT_MARGIN",
    "REVENUE_GROWTH_YOY", "NET_INCOME_GROWTH_YOY", "CURRENT_RATIO", "DEBT_TO_EQUITY",
    "NET_DEBT_TO_EBITDA", "CFO_TO_NET_INCOME"))


def _decimal_setting(value):
    try:
        if isinstance(value,bool):raise ValueError('Boolean is not a numeric setting')
        number=Decimal(str(value))
    except (InvalidOperation,ValueError) as error:
        raise ValueError('Invalid numeric strategy setting') from error
    if not number.is_finite():raise ValueError('Finite numeric strategy setting required')
    return number


def load_research_strategy(path=DEFAULT_STRATEGY):
    content = Path(path).read_bytes()
    config = tomllib.loads(content.decode("utf-8"))
    settings, weights = config["strategy"], {k: _decimal_setting(v) for k,v in config["weights"].items()}
    coverage=_decimal_setting(settings['minimum_coverage'])
    expected_settings={'id','version','mode','minimum_peers','minimum_coverage','minimum_financial_ratios',
        'max_valuation_age_days','top_n','coverage_penalty','peer_policy','research_ratio_codes'}
    if (set(config)-{'schema_version','strategy','weights','filters','caps','momentum'}
        or set(settings)!=expected_settings
        or set(weights)!=FINANCIAL_CODES|{'PRICE_TO_EARNINGS','PRICE_TO_BOOK','EV_TO_EBITDA','DIVIDEND_YIELD'}):
        raise ValueError('Unknown/missing strategy setting or ratio weight')
    if (config.get("schema_version") != 1 or settings["mode"] != "research_only"
        or settings["coverage_penalty"] != "multiply_available_score_by_coverage"
        or settings["peer_policy"] not in {"same_sector_group_fixed_30", "same_sector_group_selection_universe"}
        or any(not v.is_finite() or v < 0 for v in weights.values()) or sum(weights.values()) != 1
        or type(settings["minimum_peers"]) is not int or settings["minimum_peers"] < 3
        or not Decimal(0) < coverage <= 1
        or type(settings['top_n']) is not int or settings["top_n"] != 5):
        raise ValueError("Invalid research strategy")
    research = set(settings["research_ratio_codes"])
    if research - {"PRICE_TO_EARNINGS","PRICE_TO_BOOK","DIVIDEND_YIELD"}:
        raise ValueError("Only explicitly sourced valuation ratios may use research values")
    if (not isinstance(settings.get('id'),str) or not settings['id']
        or not isinstance(settings.get('version'),str) or not settings['version']
        or type(settings['minimum_financial_ratios']) is not int or settings['minimum_financial_ratios'] < 2
        or type(settings['max_valuation_age_days']) is not int or settings['max_valuation_age_days'] < 0
        or not Decimal(settings['minimum_coverage']).is_finite()):
        raise ValueError('Invalid strategy identity or coverage/age/financial-count rule')
    filters = config['filters']
    if set(filters) != {'positive_roe_required','positive_pe_required','positive_pb_required',
                        'debt_to_equity_max_when_available','net_debt_to_ebitda_max_when_available'}:
        raise ValueError('Unknown or missing strategy filter')
    if any(type(filters[k]) is not bool for k in ('positive_roe_required','positive_pe_required','positive_pb_required')):
        raise ValueError('Positive-value filters must be booleans')
    for name in ('debt_to_equity_max_when_available','net_debt_to_ebitda_max_when_available'):
        limit = _decimal_setting(filters[name])
        if not limit.is_finite() or limit < 0:
            raise ValueError('Leverage filter limits must be finite and nonnegative')
    for code, limits in config.get('caps',{}).items():
        if code not in weights or not limits or set(limits)-{'minimum','maximum'}:
            raise ValueError('Invalid scoring cap')
        bounds={k:_decimal_setting(v) for k,v in limits.items()}
        if any(not v.is_finite() for v in bounds.values()) or bounds.get('minimum',Decimal('-Infinity')) > bounds.get('maximum',Decimal('Infinity')):
            raise ValueError('Invalid scoring cap bounds')
    momentum=config.get('momentum')
    if momentum is not None:
        if (not isinstance(momentum,dict) or set(momentum)!={'lookback_sessions','minimum_return','return_basis','missing_policy'}
            or type(momentum['lookback_sessions']) is not int or not 1<=momentum['lookback_sessions']<=252
            or momentum['return_basis']!='reviewed_gross_total_return'
            or momentum['missing_policy']!='exclude_company'
            or _decimal_setting(momentum['minimum_return'])<0):
            raise ValueError('Invalid momentum policy')
    return config, weights, hashlib.sha256(content).hexdigest()


def score_research_companies(database_batch, *, strategy_path=DEFAULT_STRATEGY, sector_catalog=None, momentum_inputs=None):
    sectors = sector_catalog or load_sector_catalog()
    config, weights, digest = load_research_strategy(strategy_path)
    settings, filters = config["strategy"], config["filters"]
    if (sectors.universe_id is not None and sectors.company_registry is not None
        and sectors.universe_id!=sectors.company_registry.default_universe
        and settings['peer_policy']=='same_sector_group_fixed_30'):
        raise ValueError('Nondefault universe requires same_sector_group_selection_universe peer policy')
    if 'momentum' in config and momentum_inputs is None:
        raise ValueError('Momentum strategy requires verified daily input context')
    if set(weights) != set(sectors.ratio_catalog.ratios):
        raise ValueError("Research weights must explicitly cover all catalog ratios")
    batch = database_batch.batch
    if database_batch.mode != "research":
        raise ValueError("Research scoring requires an explicit research batch")
    expected = {(company,code) for company in batch.company_codes for code in weights}
    lookup = {}
    for result in batch.results:
        key = result.company_code, result.ratio_code
        if key in lookup or key not in expected or result.as_of != batch.as_of or result.catalog_version != sectors.ratio_catalog.version:
            raise ValueError("Duplicate, mixed-date, unexpected or stale-catalog result")
        lookup[key] = result
    if set(lookup) != expected:
        raise ValueError("A full ratio decision set is required")
    context = {row["company_code"]: row for row in database_batch.context}
    if len(context) != len(batch.company_codes) or set(context) != set(batch.company_codes):
        raise ValueError("Missing or duplicate source context")
    groups = {c: sectors.classification_for(c,batch.as_of).sector_group for c in batch.company_codes}
    sector_applicable = {c: [r for r in weights if sectors.ratio_applicability(c,r,batch.as_of).applicable] for c in batch.company_codes}
    applicable = {c: [r for r in sector_applicable[c] if weights[r] > 0] for c in batch.company_codes}
    accepted, scoring_values, distributions = {}, {}, defaultdict(list)
    for (company,code),result in lookup.items():
        if result.sector_group != groups[company] or result.profile_code != sectors.profile_for_company(company,batch.as_of).code:
            raise ValueError("Result sector/profile mismatch")
        valid = result.status is RatioStatus.OK or (result.status is RatioStatus.RESEARCH_ONLY and code in settings["research_ratio_codes"])
        if code not in sector_applicable[company] or not valid:
            continue
        value = result.value
        limits = config.get("caps",{}).get(code,{})
        if "minimum" in limits:value = max(value,_decimal_setting(limits["minimum"]))
        if "maximum" in limits:value = min(value,_decimal_setting(limits["maximum"]))
        accepted[company,code] = result.value
        scoring_values[company,code] = value
        distributions[groups[company],code].append((company,value))
    decisions,components = [],[]
    for company in batch.company_codes:
        reasons,warnings = [],[]
        for code,enabled in (("RETURN_ON_EQUITY",filters["positive_roe_required"]),
                             ("PRICE_TO_EARNINGS",filters["positive_pe_required"]),
                             ("PRICE_TO_BOOK",filters["positive_pb_required"])):
            if enabled and ((company,code) not in accepted or accepted[company,code] <= 0):
                reasons.append(code+":POSITIVE_VALUE_REQUIRED")
        for code,limit in (("DEBT_TO_EQUITY",filters["debt_to_equity_max_when_available"]),
                           ("NET_DEBT_TO_EBITDA",filters["net_debt_to_ebitda_max_when_available"])):
            if code not in sector_applicable[company]:continue
            value = accepted.get((company,code))
            if value is None:warnings.append(code+":NOT_EVALUABLE")
            elif value > _decimal_setting(limit) or code == "DEBT_TO_EQUITY" and value < 0:
                reasons.append(code+":LEVERAGE_LIMIT")
        valuation_date = context[company]["valuation_date"]
        if valuation_date is None or not 0 <= (batch.as_of.date()-valuation_date).days <= settings["max_valuation_age_days"]:
            reasons.append("VALUATION_SNAPSHOT_MISSING_OR_STALE")
        total_weight = sum((weights[c] for c in applicable[company]),Decimal(0))
        scored_weight = weighted_sum = Decimal(0)
        financial_count = 0
        for code in weights:
            result = lookup[company,code]
            peers = distributions[groups[company],code]
            value = scoring_values.get((company,code))
            percentile = None
            if code in applicable[company] and value is not None and len(peers) >= settings["minimum_peers"]:
                less = sum(v < value for _,v in peers)
                tied = sum(v == value for _,v in peers)
                percentile = (Decimal(less)+Decimal(tied-1)/2)*100/Decimal(len(peers)-1)
                direction = sectors.ratio_catalog.ratios[code].score_direction
                if direction in {"lower_is_better","lower_is_better_contextual"}:
                    if direction == "lower_is_better_contextual" and code != "PRICE_TO_BOOK":
                        raise ValueError("Context-dependent scoring needs an explicit policy")
                    percentile = 100-percentile
                weighted_sum += percentile*weights[code]
                scored_weight += weights[code]
                financial_count += code in FINANCIAL_CODES
            components.append(dict(company_code=company,as_of=batch.as_of.isoformat(),ratio_code=code,
                raw_value=result.value,scoring_value=value,ratio_status=result.status.value,
                percentile=percentile,peer_count=len(peers),peer_companies="|".join(c for c,_ in peers),
                configured_weight=weights[code],applicable=code in applicable[company],
                applicable_weight=weights[code]/total_weight if code in applicable[company] and total_weight else Decimal(0),
                component_state="DISABLED_WEIGHT" if weights[code] == 0 else "SCORED" if percentile is not None else "INSUFFICIENT_PEERS" if value is not None else result.status.value,
                source_ids="|".join(result.source_report_ids),flags="|".join(result.flags)))
        coverage = scored_weight/total_weight if total_weight else Decimal(0)
        if coverage < _decimal_setting(settings["minimum_coverage"]):reasons.append("INSUFFICIENT_WEIGHTED_COVERAGE")
        if financial_count < settings["minimum_financial_ratios"]:reasons.append("INSUFFICIENT_FINANCIAL_RATIOS")
        available_score = weighted_sum/scored_weight if scored_weight else None
        penalized_score = available_score*coverage if available_score is not None else None
        momentum=None
        financial_score=penalized_score if not reasons else None
        if 'momentum' in config:
            momentum=momentum_decision(company,batch.as_of,config['momentum'],momentum_inputs)
            if momentum['momentum_status']!='PASS':reasons.append('MOMENTUM:'+momentum['momentum_status'])
        decisions.append(dict(company_code=company,as_of=batch.as_of.isoformat(),sector_group=groups[company],
            status="RESEARCH_EXCLUDED" if reasons else "RESEARCH_ELIGIBLE",
            score=penalized_score if not reasons else None,available_score=available_score,coverage=coverage,
            applicable_weight=total_weight,scored_weight=scored_weight,financial_ratio_count=financial_count,
            reasons="|".join(reasons),warnings="|".join(warnings),rank=None,selected=False,
            valuation_date=valuation_date,research_only=True,strategy_id=settings["id"],strategy_version=settings["version"],
            strategy_sha256=digest,catalog_version=sectors.ratio_catalog.version))
        if momentum is not None:
            decisions[-1].update(financial_score=financial_score,**momentum)
    ranked = sorted((d for d in decisions if d["status"] == "RESEARCH_ELIGIBLE"),key=lambda d:(-d["score"],d["company_code"]))
    for rank,row in enumerate(ranked,1):row.update(rank=rank,selected=rank <= settings["top_n"])
    return tuple(decisions),tuple(components)


@dataclass(frozen=True)
class MomentumInputs:
    sessions: tuple
    prices: dict
    dividends: dict
    capital_events: frozenset
    input_sha256: dict


def load_momentum_inputs(dataset, *, settings):
    """Verify existing archives; retain raw prices and source-locked dividends."""
    from src.file_io import read_csv, digest
    from src.market_sessions import expected_sessions
    from src.providers.datastore import load_reviewed_price_bases
    from src.providers.dividends import load_reviewed_dividends
    from src.providers.datastore_identity import DEFAULT_TICKER_HISTORY,load_datastore_ticker_history
    dataset=data_path(dataset)
    identity=load_datastore_ticker_history(archive_root=settings.path('evidence_root'))
    paths=[dataset/'manifest.json',dataset/'datastore_daily_prices.csv',settings.path('capital_timeline'),
           settings.path('dividend_reviews'),settings.path('price_basis_reviews'),DEFAULT_TICKER_HISTORY]
    paths.extend(a.evidence_path for a in identity.aliases)
    for name,key in [('dividend_reviews','events'),('price_basis_reviews','evidence')]:
        review=json.loads(settings.path(name).read_text(encoding='utf-8'))
        paths.extend(data_path(r['source_path'], root=settings.path('evidence_root')) for r in review[key])
    hashes={str(p.resolve()):digest(p) for p in paths}
    if any(digest(a.evidence_path)!=a.evidence_sha256 for a in identity.aliases):
        raise ValueError('Momentum ticker identity evidence changed')
    manifest=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    settings.require_dataset_period(manifest)
    bases=load_reviewed_price_bases(dataset,reviews_path=settings.path('price_basis_reviews'),archive_root=settings.path('evidence_root'))
    if manifest['ticker_identity_policy']['sha256']!=identity.policy_sha256:
        raise ValueError('Momentum ticker identity differs from reviewed dataset')
    prices={}
    for row in read_csv(dataset/'datastore_daily_prices.csv'):
        key=row['company_code'],date.fromisoformat(row['session_date'])
        if key in prices:raise ValueError('Duplicate momentum daily price')
        prices[key]=dict(row,reviewed_basis=bases.get(row['source_id'],'UNKNOWN'))
    dividends={}
    for event in load_reviewed_dividends(reviews_path=settings.path('dividend_reviews'),archive_root=settings.path('evidence_root')):
        key=event.company_code,event.ex_date
        if key in dividends:raise ValueError('Duplicate momentum dividend')
        dividends[key]=event
    capital=frozenset((r['company_code'],date.fromisoformat(r['effective_date']))
        for r in read_csv(settings.path('capital_timeline')) if r['kind']=='COMPLETED_ISSUE')
    if any(digest(p)!=value for p,value in hashes.items()):
        raise ValueError('Momentum sources changed while reading')
    return MomentumInputs(expected_sessions(settings.start,settings.end),prices,dividends,capital,hashes)


def momentum_decision(company, as_of, policy, data):
    """63 close-to-close intervals; gross cash reinvested at ex-date close.

    Known cash rights need published evidence by the signal. Other actions,
    absent bars and unreviewed adjustments exclude the candidate, never guess.
    """
    from src.market_sessions import ISTANBUL, corporate_actions, price_issues
    if as_of.tzinfo is None:raise ValueError('Aware momentum cutoff required')
    local=as_of.astimezone(ISTANBUL)
    if (local.hour,local.minute,local.second)!=(23,59,59):
        raise ValueError('Momentum requires an end-of-day cutoff')
    day=local.date()
    sessions=tuple(d for d in data.sessions if d<=day)
    count=policy['lookback_sessions']
    result=dict(momentum_status='INSUFFICIENT_HISTORY',momentum_return=None,momentum_start=None,
                momentum_end=sessions[-1] if sessions else None,momentum_dividends=0)
    if len(sessions)<count+1:return result
    window=sessions[-count-1:]
    result['momentum_start']=window[0]
    def fail(status):
        return dict(result,momentum_status=status)
    factor=Decimal(1);previous=None
    with localcontext() as context:
        context.prec=40
        for index,d in enumerate(window):
            row=data.prices.get((company,d))
            if row is None:return fail('MISSING_PRICE')
            if row.get('reviewed_basis')!='RAW_TRADED' or row.get('currency')!='TRY':
                return fail('UNVERIFIED_PRICE_BASIS')
            for name in ('available_at','published_at'):
                if row.get(name):
                    stamp=datetime.fromisoformat(row[name])
                    if stamp.tzinfo is None or stamp>as_of:return fail('UNAVAILABLE_PRICE')
            if price_issues(row):return fail('INVALID_PRICE')
            close=Decimal(row['close'])
            cash=Decimal(0)
            if index:
                actions=corporate_actions(row['corporate_action_code'])
                if any(a!='CASH_DIVIDEND' for a in actions) or (company,d) in data.capital_events:
                    return fail('UNVERIFIED_CAPITAL_ACTION')
                event=data.dividends.get((company,d))
                if 'CASH_DIVIDEND' in actions or event is not None:
                    if event is None or event.available_at>as_of:return fail('UNVERIFIED_DIVIDEND')
                    cash=event.gross_per_unit/event.quoted_nominal_unit_try
                    if not cash.is_finite() or cash<0:return fail('UNVERIFIED_DIVIDEND')
                    result['momentum_dividends']+=1
                factor*=(close+cash)/previous
            previous=close
        value=factor-1
    return dict(result,momentum_return=value,
                momentum_status='PASS' if value>_decimal_setting(policy['minimum_return']) else 'NONPOSITIVE_MOMENTUM')

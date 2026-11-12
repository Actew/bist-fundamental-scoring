"""Explicit research-only quality/value screen; does not weaken strict scoring."""
from collections import defaultdict
from decimal import Decimal
from decimal import InvalidOperation
import hashlib
import json
from pathlib import Path
import tomllib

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
    if (set(config)-{'schema_version','strategy','weights','filters','caps'}
        or set(settings)!=expected_settings
        or set(weights)!=FINANCIAL_CODES|{'PRICE_TO_EARNINGS','PRICE_TO_BOOK','EV_TO_EBITDA','DIVIDEND_YIELD'}):
        raise ValueError('Unknown/missing strategy setting or ratio weight')
    if (config.get("schema_version") != 1 or settings["mode"] != "research_only"
        or settings["coverage_penalty"] != "multiply_available_score_by_coverage"
        or settings["peer_policy"] != "same_sector_group_fixed_30"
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
    return config, weights, hashlib.sha256(content).hexdigest()


def score_research_companies(database_batch, *, strategy_path=DEFAULT_STRATEGY, sector_catalog=None):
    sectors = sector_catalog or load_sector_catalog()
    config, weights, digest = load_research_strategy(strategy_path)
    settings, filters = config["strategy"], config["filters"]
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
        decisions.append(dict(company_code=company,as_of=batch.as_of.isoformat(),sector_group=groups[company],
            status="RESEARCH_EXCLUDED" if reasons else "RESEARCH_ELIGIBLE",
            score=penalized_score if not reasons else None,available_score=available_score,coverage=coverage,
            applicable_weight=total_weight,scored_weight=scored_weight,financial_ratio_count=financial_count,
            reasons="|".join(reasons),warnings="|".join(warnings),rank=None,selected=False,
            valuation_date=valuation_date,research_only=True,strategy_id=settings["id"],strategy_version=settings["version"],
            strategy_sha256=digest,catalog_version=sectors.ratio_catalog.version))
    ranked = sorted((d for d in decisions if d["status"] == "RESEARCH_ELIGIBLE"),key=lambda d:(-d["score"],d["company_code"]))
    for rank,row in enumerate(ranked,1):row.update(rank=rank,selected=rank <= settings["top_n"])
    return tuple(decisions),tuple(components)

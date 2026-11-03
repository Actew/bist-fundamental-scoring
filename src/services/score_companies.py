"""Strict, point-in-time cross-sectional scoring of validated ratio results."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import hashlib
from pathlib import Path
import tomllib

from src.ratios.results import RatioStatus
from src.sectors import load_sector_catalog

DEFAULT_STRATEGY = Path(__file__).resolve().parents[2] / 'config/scoring_strategy.toml'


def load_strategy(path=DEFAULT_STRATEGY):
    content = Path(path).read_bytes()
    spec = tomllib.loads(content.decode('utf-8'))
    if spec.get('schema_version') != 1:
        raise ValueError('Unsupported scoring schema')
    settings = spec['strategy']
    for field, expected in [('missing_policy', 'exclude_company'), ('peer_policy', 'same_sector_group'),
                            ('normalization', 'average_rank_percentile')]:
        if settings[field] != expected:
            raise ValueError(f'Unsupported {field}')
    for field in ('minimum_peers', 'minimum_ratios', 'top_n'):
        if type(settings[field]) is not int or settings[field] < (2 if field == 'minimum_peers' else 1):
            raise ValueError(f'Invalid {field}')
    weights = {k: Decimal(v) for k, v in spec['weights'].items()}
    if not weights or any(not v.is_finite() or v <= 0 for v in weights.values()) or sum(weights.values()) != 1:
        raise ValueError('Positive weights must sum to one')
    caps = {}
    for code, limits in spec.get('caps', {}).items():
        if code not in weights or set(limits) - {'minimum', 'maximum'}:
            raise ValueError('Invalid cap definition')
        caps[code] = {k: Decimal(v) for k, v in limits.items()}
        if any(not v.is_finite() for v in caps[code].values()):
            raise ValueError('Non-finite cap')
        if caps[code].get('minimum', Decimal('-Infinity')) > caps[code].get('maximum', Decimal('Infinity')):
            raise ValueError('Reversed cap')
    return settings, weights, caps, hashlib.sha256(content).hexdigest()


def score_companies(results, *, as_of: datetime, company_codes=None,
                    strategy_path=DEFAULT_STRATEGY, sector_catalog=None,
                    peer_results=(), peer_sector_catalog=None):
    """Return company decisions and auditable per-ratio components.

    All valid peers contribute per ratio, including issuers excluded for another
    ratio. There is no replacement with zeros, historic values or other sectors.
    """
    if as_of.tzinfo is None:
        raise ValueError('as_of must contain a timezone')
    sectors = sector_catalog or load_sector_catalog()
    settings, weights, caps, digest = load_strategy(strategy_path)
    catalog = sectors.ratio_catalog
    for code in weights:
        if code not in catalog.ratios:
            raise ValueError(f'Unknown ratio: {code}')
        direction = catalog.ratios[code].score_direction
        if direction not in {'higher_is_better', 'higher_is_better_with_cap', 'lower_is_better'}:
            raise ValueError(f'Context-dependent direction requires a separate strategy: {code}')
        if direction == 'higher_is_better_with_cap' and 'maximum' not in caps.get(code, {}):
            raise ValueError(f'Saturation cap required: {code}')
    universe = tuple(sorted(sectors.company_codes if company_codes is None else company_codes))
    if not universe or len(set(universe)) != len(universe):
        raise ValueError('Empty or duplicate company universe')
    peers = tuple(peer_results)
    peer_catalog = peer_sector_catalog or sectors
    peer_codes = {r.company_code for r in peers}
    if peer_codes & set(universe):
        raise ValueError('Comparison-only issuers overlap selection universe')
    if peer_catalog.ratio_catalog.version != catalog.version:
        raise ValueError('Peer catalog version mismatch')
    all_codes = universe + tuple(sorted(peer_codes))
    classifications = {t: (sectors if t in universe else peer_catalog).classification_for(t, as_of) for t in all_codes}
    lookup = {}
    for result in tuple(results) + peers:
        if result.as_of != as_of or result.company_code not in classifications:
            raise ValueError('Mixed date or unexpected issuer in scoring snapshot')
        key = (result.company_code, result.ratio_code)
        if key in lookup:
            raise ValueError('Duplicate ratio result')
        if (result.catalog_version != catalog.version
                or result.sector_group != classifications[result.company_code].sector_group
                or result.profile_code != (sectors if result.company_code in universe else peer_catalog).profile_for_company(result.company_code, as_of).code):
            raise ValueError('Ratio catalog/sector/profile mismatch')
        lookup[key] = result
    applicable = {t: tuple(code for code in weights if (sectors if t in universe else peer_catalog).ratio_applicability(t, code, as_of).applicable)
                  for t in all_codes}
    peer_values = defaultdict(list)
    peer_members = defaultdict(list)
    transformed = {}
    for ticker in all_codes:
        group = classifications[ticker].sector_group
        for code in applicable[ticker]:
            result = lookup.get((ticker, code))
            if result is None or result.status != RatioStatus.OK:
                continue
            value = result.value
            limits = caps.get(code, {})
            if 'minimum' in limits:
                value = max(value, limits['minimum'])
            if 'maximum' in limits:
                value = min(value, limits['maximum'])
            transformed[ticker, code] = value
            peer_values[group, code].append(value)
            peer_members[group, code].append(ticker)
    decisions, components = [], []
    for ticker in universe:
        group = classifications[ticker].sector_group
        codes = applicable[ticker]
        total_weight = sum((weights[c] for c in codes), Decimal(0))
        valid_weight, weighted_score = Decimal(0), Decimal(0)
        reasons = []
        if len(codes) < settings['minimum_ratios']:
            reasons.append('INSUFFICIENT_APPLICABLE_RATIOS')
        for code in codes:
            result = lookup.get((ticker, code))
            peers = peer_values[group, code]
            value = transformed.get((ticker, code))
            score = None
            state = result.status.value if result else 'MISSING_RESULT'
            if value is None:
                reasons.append(f'{code}:{state}')
            else:
                valid_weight += weights[code]
                if len(peers) < settings['minimum_peers']:
                    state = 'INSUFFICIENT_PEERS'
                    reasons.append(f'{code}:{state}')
                else:
                    less = sum(v < value for v in peers)
                    tied = sum(v == value for v in peers)
                    score = (Decimal(less) + Decimal(tied - 1)/2) * 100 / Decimal(len(peers)-1)
                    if catalog.ratios[code].score_direction == 'lower_is_better':
                        score = 100 - score
                    weighted_score += weights[code] * score
            components.append(dict(company_code=ticker, as_of=as_of, ratio_code=code, sector_group=group,
                                   raw_value=result.value if result else None, scoring_value=value,
                                   status=state, peer_count=len(peers), percentile=score,
                                   peer_company_codes='|'.join(peer_members[group,code]),
                                   effective_weight=weights[code]/total_weight if total_weight else None,
                                   source_ids='|'.join(result.source_report_ids) if result else '',
                                   flags='|'.join(result.flags) if result else ''))
        decisions.append(dict(company_code=ticker, as_of=as_of, sector_group=group,
                              status='EXCLUDED' if reasons else 'ELIGIBLE',
                              score=None if reasons else weighted_score/total_weight,
                              coverage=valid_weight/total_weight if total_weight else Decimal(0),
                              reasons='|'.join(reasons), applicable_ratio_count=len(codes),
                              rank=None, selected=False, strategy_id=settings['id'],
                              strategy_version=settings['version'], strategy_sha256=digest,
                              catalog_version=catalog.version))
    ranked = sorted((r for r in decisions if r['status'] == 'ELIGIBLE'), key=lambda r: (-r['score'], r['company_code']))
    for rank, row in enumerate(ranked, 1):
        row.update(rank=rank, selected=rank <= settings['top_n'])
    return tuple(decisions), tuple(components)

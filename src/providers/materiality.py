"""Versioned, bounded reconciliation tolerance; never repair original values."""
from dataclasses import dataclass
from decimal import Decimal
import hashlib
from pathlib import Path
import tomllib

POLICY_PATH=Path(__file__).resolve().parents[2]/'config/materiality_policy.toml'
WARNING='IMMATERIAL_RECONCILIATION_DIFFERENCE'


@dataclass(frozen=True)
class MaterialityPolicy:
    version: str
    enabled: bool
    absolute_limit_try: Decimal
    relative_limit: Decimal
    sha256: str


def load_policy(path=POLICY_PATH):
    content=Path(path).read_bytes();spec=tomllib.loads(content.decode('utf-8'))
    if (spec['schema_version']!=1 or spec['scope']!='same_filing_depreciation_crosscheck'
            or spec['relative_denominator']!='max_absolute_reported_pair'
            or spec['cash_bridge_policy']!='exact'
            or spec['source_value_policy']!='retain_reported_cash_flow_value'
            or not isinstance(spec['enabled'],bool)):
        raise ValueError('Unsupported materiality policy')
    absolute,relative=Decimal(spec['absolute_limit_try']),Decimal(spec['relative_limit'])
    if not absolute.is_finite() or not relative.is_finite() or absolute<0 or not 0<=relative<1:
        raise ValueError('Invalid materiality limits')
    return MaterialityPolicy(spec['version'],spec['enabled'],absolute,relative,hashlib.sha256(content).hexdigest())


def compare_amounts(reported,corroborating,*,unit_multiplier=1,policy=None):
    """Return pair evidence only for exact or demonstrably immaterial differences."""
    policy=policy or load_policy()
    if (not reported.is_finite() or not corroborating.is_finite() or unit_multiplier<=0):
        raise ValueError('Invalid reconciliation amount/scale')
    difference=abs(reported-corroborating)*unit_multiplier
    denominator=max(abs(reported),abs(corroborating))*unit_multiplier
    relative=difference/denominator if denominator else Decimal(0)
    exact=difference==0
    accepted=exact or (policy.enabled and reported*corroborating>0
                      and difference<=policy.absolute_limit_try and relative<=policy.relative_limit)
    if not accepted:return None
    return dict(reported=str(reported),corroborating=str(corroborating),difference_try=str(difference),
                relative_difference=str(relative),unit_multiplier=unit_multiplier,
                status='EXACT' if exact else 'ACCEPTED_WITH_WARNING')

"""Explicit run paths, period and cost defaults, anchored to the project root."""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import tomllib

from src.services.portfolio import PortfolioSettings
from src.market_sessions import expected_sessions

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_SETTINGS = ROOT / 'config/run_settings.toml'
PATH_NAMES = frozenset(('dataset','scores','strategy','portfolio_policy','capital_timeline',
    'dividend_reviews','price_basis_reviews','evidence_root','secondary_market_data',
    'kap_dataset','portfolio_audit_output','market_audit_output'))


@dataclass(frozen=True)
class RunSettings:
    source_path: Path
    start: date
    end: date
    paths: dict[str, Path]
    portfolio: PortfolioSettings
    variants: tuple[Path, ...]

    def path(self, name):
        return self.paths[name]

    def require_dataset_period(self, manifest):
        if (str(self.start),str(self.end)) != (manifest['price_start'],manifest['price_end']):
            raise ValueError('Run period differs from the reviewed dataset; use matching settings and evidence')


def load_run_settings(path=DEFAULT_RUN_SETTINGS, *, root=ROOT):
    path,root=Path(path).resolve(),Path(root).resolve()
    data=tomllib.loads(path.read_text(encoding='utf-8'))
    if (data.get('schema_version')!=1 or set(data)!={'schema_version','period','paths','portfolio','comparison'}
        or set(data['period'])!={'start','end'} or set(data['paths'])!=PATH_NAMES
        or set(data['portfolio'])!={'initial_cash','commission_bps','slippage_bps','lot_size'}
        or set(data['comparison'])!={'variants'}):
        raise ValueError('Unknown or missing run setting')
    def resolved(value):
        if not isinstance(value,str) or not value.strip():
            raise ValueError('Run paths must be nonempty strings')
        return (root/Path(value)).resolve()
    start,end=(date.fromisoformat(data['period'][k]) for k in ('start','end'))
    if end<start:raise ValueError('Reversed run period')
    expected_sessions(start,end)  # Configuration cannot expand the reviewed calendar.
    variants=data['comparison']['variants']
    if not isinstance(variants,list):raise ValueError('Comparison variants must be a list')
    try:
        if any(isinstance(v,bool) for v in data['portfolio'].values()):
            raise ValueError('Boolean portfolio cost setting')
        settings=PortfolioSettings(**{k:Decimal(str(v)) for k,v in data['portfolio'].items()})
    except InvalidOperation as error:
        raise ValueError('Invalid portfolio numeric setting') from error
    return RunSettings(path,start,end,{k:resolved(v) for k,v in data['paths'].items()},
                       settings,tuple(resolved(v) for v in variants))


def portfolio_settings_from_args(args, defaults):
    """CLI values override configured defaults, including an explicit zero cost."""
    values={name:getattr(args,name,None) for name in ('initial_cash','commission_bps','slippage_bps','lot_size')}
    return PortfolioSettings(**{name:value if value is not None else getattr(defaults,name)
                                for name,value in values.items()})

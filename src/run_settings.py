"""Explicit run paths, period and cost defaults, anchored to the project root."""
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
import tomllib

from src.file_io import data_path
from src.services.portfolio import PortfolioSettings
from src.market_sessions import expected_sessions, selection_cutoffs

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
    selection_rule: str | None = None
    first_selection: date | None = None
    universe_id: str | None = None
    additional_kap_datasets: tuple[Path, ...] = ()

    def path(self, name):
        return self.paths[name]

    def sectors(self, universe_id=None):
        from src.sectors import load_sector_catalog
        sectors=load_sector_catalog(universe_id=universe_id or self.universe_id)
        if sectors.company_registry.universe(sectors.universe_id).snapshot_date>self.start:
            raise ValueError('Universe snapshot is later than the run start; historical membership is required')
        return sectors

    def require_dataset_period(self, manifest):
        if (str(self.start),str(self.end)) != (manifest['price_start'],manifest['price_end']):
            raise ValueError('Run period differs from the reviewed dataset; use matching settings and evidence')

    def cutoffs(self, *, as_of=None):
        return selection_cutoffs(self.start, self.end, rule=self.selection_rule or 'day_23', as_of=as_of)

    @property
    def simulation_start(self):
        return self.first_selection or self.start

    def require_selection_calendar(self, stamps, *, declared_rule=None, evaluated=False):
        if self.selection_rule is None and self.first_selection is None:
            return  # Existing profiles without a selection section retain their legacy behavior.
        if declared_rule is not None and declared_rule != (self.selection_rule or 'day_23'):
            raise ValueError('Saved snapshot selection calendar differs from run settings')
        expected=self.cutoffs()
        if evaluated and self.first_selection is not None:
            expected=tuple(s for s in expected if s.date()>=self.first_selection)
        if tuple(stamps) != expected:
            raise ValueError('Saved snapshot selection calendar differs; rebuild ratios at the configured cutoffs')


def load_run_settings(path=DEFAULT_RUN_SETTINGS, *, root=ROOT):
    path,root=Path(path).resolve(),Path(root).resolve()
    data=tomllib.loads(path.read_text(encoding='utf-8'))
    if (data.get('schema_version')!=1 or set(data)-{'selection','evaluation','universe','financial_sources'}!={'schema_version','period','paths','portfolio','comparison'}
        or set(data['period'])!={'start','end'} or set(data['paths'])!=PATH_NAMES
        or set(data['portfolio'])!={'initial_cash','commission_bps','slippage_bps','lot_size'}
        or set(data['comparison'])!={'variants'}):
        raise ValueError('Unknown or missing run setting')
    universe=data.get('universe')
    if universe is not None:
        if not isinstance(universe,dict) or set(universe)!={'id'} or not isinstance(universe['id'],str):
            raise ValueError('Unknown or missing universe setting')
        from src.sectors import load_company_registry
        load_company_registry().universe(universe['id'])
    selection=data.get('selection')
    if selection is not None and (not isinstance(selection,dict) or set(selection)!={'rule'}
                                  or not isinstance(selection['rule'],str)
                                  or selection['rule'] not in {'month_end','day_23'}):
        raise ValueError('Unknown or missing selection calendar rule')
    def resolved(value):
        if not isinstance(value,str) or not value.strip():
            raise ValueError('Run paths must be nonempty strings')
        return data_path(value, root=root)
    financial_sources=data.get('financial_sources',{'kap_datasets':[]})
    if (not isinstance(financial_sources,dict) or set(financial_sources)!={'kap_datasets'}
            or not isinstance(financial_sources['kap_datasets'],list)):
        raise ValueError('Unknown additional financial sources')
    additional=tuple(resolved(v) for v in financial_sources['kap_datasets'])
    if len(set(additional))!=len(additional):
        raise ValueError('Duplicate additional financial datasets')
    start,end=(date.fromisoformat(data['period'][k]) for k in ('start','end'))
    if end<start:raise ValueError('Reversed run period')
    expected_sessions(start,end)  # Configuration cannot expand the reviewed calendar.
    evaluation=data.get('evaluation')
    first_selection=None
    if evaluation is not None:
        if not isinstance(evaluation,dict) or set(evaluation)!={'first_selection'} or not isinstance(evaluation['first_selection'],str):
            raise ValueError('Unknown or missing evaluation setting')
        first_selection=date.fromisoformat(evaluation['first_selection'])
        if first_selection not in {s.date() for s in selection_cutoffs(start,end,rule=selection['rule'] if selection else 'day_23')}:
            raise ValueError('Evaluation must begin at a configured selection cutoff')
    variants=data['comparison']['variants']
    if not isinstance(variants,list):raise ValueError('Comparison variants must be a list')
    try:
        if any(isinstance(v,bool) for v in data['portfolio'].values()):
            raise ValueError('Boolean portfolio cost setting')
        settings=PortfolioSettings(**{k:Decimal(str(v)) for k,v in data['portfolio'].items()})
    except InvalidOperation as error:
        raise ValueError('Invalid portfolio numeric setting') from error
    return RunSettings(path,start,end,{k:resolved(v) for k,v in data['paths'].items()},
                       settings,tuple(resolved(v) for v in variants),selection['rule'] if selection is not None else None,first_selection,
                       universe['id'] if universe is not None else None,additional)


def run_settings_from_args(args):
    configured=getattr(args,'run_settings',None)
    settings=configured if isinstance(configured,RunSettings) else load_run_settings(configured or DEFAULT_RUN_SETTINGS)
    universe=getattr(args,'universe',None)
    if universe is not None:
        settings=replace(settings,universe_id=universe)
    settings.sectors()  # Reject unknown selections before loading data or creating outputs.
    return settings


def require_snapshot_universe(summary, sectors):
    """A saved BIST 30 selection cannot silently serve a BIST 50 run."""
    declared=summary.get('selection_universe',[])
    if (len(declared)!=len(sectors.company_codes) or set(declared)!=set(sectors.company_codes)
            or summary.get('universe_id',sectors.universe_id)!=sectors.universe_id):
        raise ValueError('Saved snapshot universe differs from selected universe')
    for key in ('selection_registry_sha256','selection_sector_history_sha256'):
        if key in summary and summary[key]!=getattr(sectors,key):
            raise ValueError('Saved snapshot selected registry/profile changed')
    if sectors.universe_id!=sectors.company_registry.default_universe:
        required=('universe_id','selection_registry_sha256','selection_sector_history_sha256','universe_data_complete')
        if any(key not in summary for key in required):
            raise ValueError('Nondefault snapshot needs explicit universe identity and data coverage')


def portfolio_settings_from_args(args, defaults):
    """CLI values override configured defaults, including an explicit zero cost."""
    values={name:getattr(args,name,None) for name in ('initial_cash','commission_bps','slippage_bps','lot_size')}
    return PortfolioSettings(**{name:value if value is not None else getattr(defaults,name)
                                for name,value in values.items()})

"""Net/gross research simulations of existing ranked selections; no re-scoring."""
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path

from src.market_sessions import expected_sessions, corporate_actions, CALENDAR_END
from src.file_io import data_path, read_csv, write_csv, digest
from src.run_settings import RunSettings, load_run_settings, require_snapshot_universe
from src.providers.datastore import load_reviewed_price_bases,load_reviewed_bonus_issues
from src.providers.dividends import load_reviewed_dividends
from src.providers.datastore_identity import DEFAULT_TICKER_HISTORY, load_datastore_ticker_history
from src.company_data_rules import DEFAULT_RULES, reviewed_trading_halts
from src.services.portfolio import PortfolioBar, SelectionSignal, ActionFlag, PortfolioSettings, run_portfolio
from src.services.portfolio_policy import load_portfolio_policy
from src.services.research_scoring import DEFAULT_STRATEGY, load_research_strategy,load_momentum_inputs,momentum_decision

ROOT = Path(__file__).resolve().parents[2]


def load_frozen_signals(folder, *, strategy_path=DEFAULT_STRATEGY, sector_catalog=None):
    """Cross-check frozen decisions/first-five order; never recompute a ratio."""
    folder = Path(folder)
    summary = json.loads((folder/'summary.json').read_text(encoding='utf-8'))
    if sector_catalog is not None:
        require_snapshot_universe(summary,sector_catalog)
    strategy, weights, strategy_hash = load_research_strategy(strategy_path)
    if (digest(folder/'strategy.toml') != strategy_hash or summary['strategy_sha256'] != strategy_hash
        or summary['weights'] != {k: str(v) for k,v in weights.items()}
        or summary['filters'] != strategy['filters']):
        raise ValueError('Existing strategy weights/filters/snapshot disagree')
    if summary.get('momentum')!=strategy.get('momentum'):
        raise ValueError('Momentum strategy/snapshot policy disagrees')
    decisions = read_csv(folder/'company_scores.csv')
    selected = read_csv(folder/'selected_candidates.csv')
    by_month, chosen_by_month = defaultdict(list), defaultdict(list)
    for row in decisions:
        by_month[row['as_of']].append(row)
    for row in selected:
        chosen_by_month[row['as_of']].append(row)
    expected_dates = {month['as_of'] for month in summary['months']}
    if set(by_month) != expected_dates or set(chosen_by_month) - expected_dates:
        raise ValueError('Selection dates differ from the saved score summary')
    signals = []
    for month in summary['months']:
        stamp = month['as_of']
        rows = by_month[stamp]
        if (len(rows) != len(summary['selection_universe'])
            or {r['company_code'] for r in rows} != set(summary['selection_universe'])
            or any(r['strategy_sha256'] != strategy_hash for r in rows)):
            raise ValueError('Incomplete, duplicate or mixed-strategy score decisions')
        eligible = sorted((r for r in rows if r['status'] == 'RESEARCH_ELIGIBLE'),
                          key=lambda r: (-Decimal(r['score']), r['company_code']))
        first_five = eligible[:5]
        expected = [r['company_code'] for r in first_five]
        declared = sorted(chosen_by_month[stamp], key=lambda r: int(r['rank']))
        if ([r['company_code'] for r in declared] != expected or expected != month['selected']
            or [r['score'] for r in declared] != [r['score'] for r in first_five]
            or [int(r['rank']) for r in declared] != list(range(1,len(expected)+1))
            or {r['company_code'] for r in rows if r['selected'].lower() == 'true'} != set(expected)):
            raise ValueError('Saved ranked first-five selection changed or disagrees')
        signals.append(SelectionSignal(datetime.fromisoformat(stamp), tuple(expected)))
    return tuple(signals), summary


@dataclass(frozen=True)
class PortfolioRunRequest:
    dataset: Path
    scores: Path
    output: Path
    strategy: Path
    initial_cash: Decimal
    commission_bps: Decimal
    slippage_bps: Decimal
    lot_size: Decimal
    run_settings: RunSettings | None = None


def run(args: PortfolioRunRequest, *, quiet=False):
    settings=args.run_settings or load_run_settings()
    dataset, scores, output = data_path(args.dataset), args.scores.resolve(), args.output.resolve()
    if output.exists():
        raise FileExistsError('Use a new output directory; previous results are preserved')
    strategy_path=Path(getattr(args,'strategy',DEFAULT_STRATEGY)).resolve()
    sectors=settings.sectors()
    signals, saved = load_frozen_signals(scores,strategy_path=strategy_path,sector_catalog=sectors)
    if (sectors.universe_id!=sectors.company_registry.default_universe
            and saved.get('universe_data_complete') is not True):
        raise ValueError('Selected universe has missing inputs; review universe_coverage.csv before portfolio simulation')
    settings.require_selection_calendar(tuple(signal.as_of for signal in signals), declared_rule=saved.get('selection_rule'),evaluated=True)
    momentum_inputs=None
    if 'momentum' in saved:
        momentum_inputs=load_momentum_inputs(dataset,settings=settings)
        if saved.get('momentum_input_sha256')!=momentum_inputs.input_sha256:
            raise ValueError('Momentum inputs differ from frozen selection')
        for row in read_csv(scores/'company_scores.csv'):
            decision=momentum_decision(row['company_code'],datetime.fromisoformat(row['as_of']),saved['momentum'],momentum_inputs)
            for key,value in decision.items():
                actual=row.get(key,'')
                expected='' if value is None else str(value)
                if key=='momentum_return' and actual and expected:
                    if Decimal(actual)==Decimal(expected):continue
                if actual!=expected:raise ValueError('Saved momentum decision differs from reviewed prices')
            if row['status']=='RESEARCH_ELIGIBLE' and decision['momentum_status']!='PASS':
                raise ValueError('Momentum filter bypass in frozen selection')
    policy=load_portfolio_policy(settings.path('portfolio_policy'))
    if policy.dividend_basis != 'NET':
        raise ValueError('Current project primary policy must remain NET')
    price_bases=load_reviewed_price_bases(dataset,reviews_path=settings.path('price_basis_reviews'),archive_root=settings.path('evidence_root'))
    bonus_reviews=load_reviewed_bonus_issues(reviews_path=settings.path('price_basis_reviews'),archive_root=settings.path('evidence_root'))
    manifest=json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    settings.require_dataset_period(manifest)
    start,end=settings.simulation_start,settings.end
    sessions=expected_sessions(start,min(CALENDAR_END,end+timedelta(days=7)))
    trading_halts=reviewed_trading_halts(company_codes=sectors.company_codes)
    bars, actions = [], []
    price_rows=read_csv(dataset/'datastore_daily_prices.csv')
    for row in price_rows:
        day=date.fromisoformat(row['session_date'])
        bars.append(PortfolioBar(row['company_code'],day,
            *(Decimal(row[k]) for k in ('open','high','low','close','traded_volume')),
            price_bases.get(row['source_id'],'UNKNOWN'), row['instrument_code'],row['source_id'],
            row['currency'],row['suspended_code'] not in {'','0'}))
        for kind in corporate_actions(row['corporate_action_code']):
            terms=bonus_reviews.get((row['company_code'],day)) if kind=='BONUS_ISSUE' else None
            actions.append(ActionFlag(row['company_code'],day,kind,row['source_id']) if terms is None else
                ActionFlag(row['company_code'],day,kind,terms['source_id'],terms['share_multiplier'],terms['available_at'],terms['delivery_date']))
    capital_path=settings.path('capital_timeline')
    for row in read_csv(capital_path):
        day=date.fromisoformat(row['effective_date'])
        if row['kind']=='COMPLETED_ISSUE' and start<=day<=end:
            actions.append(ActionFlag(row['company_code'],day,'UNREVIEWED_CAPITAL_EVENT',row['disclosure_id']))
    for (code,day),terms in bonus_reviews.items():
        if not any(a.company_code==code and a.ex_date==day and a.kind=='BONUS_ISSUE' for a in actions):
            actions.append(ActionFlag(code,day,'BONUS_ISSUE',terms['source_id'],terms['share_multiplier'],terms['available_at'],terms['delivery_date']))
    dividends=load_reviewed_dividends(reviews_path=settings.path('dividend_reviews'),archive_root=settings.path('evidence_root'))
    portfolio_settings=PortfolioSettings(args.initial_cash,args.commission_bps,args.slippage_bps,args.lot_size)
    evidence_paths=[dataset/'manifest.json',dataset/'datastore_daily_prices.csv',
        *(scores/name for name in ('summary.json','strategy.toml','company_scores.csv','selected_candidates.csv')),
        DEFAULT_STRATEGY, strategy_path, settings.path('portfolio_policy'), settings.path('dividend_reviews'), settings.path('price_basis_reviews'),capital_path,settings.source_path,
        ROOT/'src/file_io.py',ROOT/'src/run_settings.py',ROOT/'src/market_sessions.py',ROOT/'src/services/portfolio_runs.py',
        ROOT/'src/services/research_scoring.py', ROOT/'src/services/portfolio.py',
        ROOT/'src/services/portfolio_policy.py', ROOT/'scripts/run_portfolio.py', ROOT/'config/data_sources.toml']
    evidence_paths.extend([ROOT/'config/company_registry.toml',ROOT/'config/company_sector_extensions.csv',
                           ROOT/'src/sectors/registry.py',ROOT/'src/sectors/catalog.py'])
    evidence_paths.extend([DEFAULT_TICKER_HISTORY, ROOT/'src/providers/datastore_identity.py', ROOT/'src/providers/dividends.py'])
    evidence_paths.extend([DEFAULT_RULES,ROOT/'src/company_data_rules.py'])
    if any(event.company_code != event.security_code for event in dividends):
        identity = load_datastore_ticker_history(archive_root=settings.path('evidence_root'))
        evidence_paths.extend(alias.evidence_path for alias in identity.aliases
                              if any(event.security_code == alias.source_code and alias.effective_on(event.ex_date)
                                     for event in dividends))
    review=json.loads(settings.path('price_basis_reviews').read_text(encoding='utf-8'))
    evidence_paths.extend(data_path(e['source_path'], root=settings.path('evidence_root')) for e in review['evidence'])
    evidence_paths.extend(data_path(e['source_path'], root=settings.path('evidence_root')) for e in review.get('bonus_events',[]))
    dividend_review=json.loads(settings.path('dividend_reviews').read_text(encoding='utf-8'))
    evidence_paths.extend(data_path(e['source_path'], root=settings.path('evidence_root')) for e in dividend_review['events'])
    input_hashes={str(p):digest(p) for p in evidence_paths}
    if momentum_inputs is not None:
        input_hashes.update(momentum_inputs.input_sha256)
    results=[]
    for scenario in (policy,policy.gross_comparison()):
        results.append(run_portfolio(bars=bars,signals=signals,dividends=dividends,actions=actions,
            sessions=sessions,end_date=end,policy=scenario,settings=portfolio_settings,trading_halts=trading_halts))
    if any(digest(path)!=value for path,value in input_hashes.items()):
        raise ValueError('Inputs or strategy changed during simulation')
    output.mkdir(parents=True,exist_ok=False)
    for result in results:
        folder=output/result.summary['dividend_basis'].lower();folder.mkdir()
        for name,records,fields in (
            ('daily_nav.csv',result.daily,['session_date','nav','daily_return']),
            ('trades.csv',result.trades,['session_date','company_code','side','units','fill_price']),
            ('positions.csv',result.positions,['session_date','company_code','units','close','market_value']),
            ('dividend_rights.csv',result.dividends,['company_code','event_id','ex_date','payment_date','amount','paid']),
            ('cash_movements.csv',result.cash_movements,['session_date','effective_date','kind','amount']),
            ('rebalances.csv',result.rebalances,['as_of','next_session','selected','status']),
            ('monthly_returns.csv',result.monthly,['month','opening_nav','closing_nav','monthly_return']),
            ('issues.csv',result.issues,['session_date','issue']),
        ):write_csv(folder/name,records,fallback_fields=fields)
        (folder/'summary.json').write_text(json.dumps(result.summary,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    complete=all(r.summary['status']=='COMPLETE' for r in results)
    summary=dict(status='COMPLETE_RESEARCH_SIMULATION' if complete else 'BLOCKED',
        engine_version='1.0.0',strategy_id=saved['strategy'],strategy_version=saved['strategy_version'],
        strategy_sha256=saved['strategy_sha256'],weights_and_selections_preserved=True,
        selection_rule=settings.selection_rule or saved.get('selection_rule','day_23'),
        research_only=True,historical_validated=False,returns_simulation_complete=complete,
        fully_validated_backtest=False,selection_signals=len(signals),
        settings=asdict(portfolio_settings),scenarios={r.summary['dividend_basis']:r.summary for r in results},
        gross_minus_net_final_nav=(results[1].summary['final_nav']-results[0].summary['final_nav']) if complete else None,
        limitations=['SIGNAL_SOURCE_HISTORICAL_AVAILABILITY_UNVERIFIED',
            'CORPORATE_ACTION_LEDGER_COMPLETENESS_NOT_INDEPENDENTLY_CERTIFIED',
            'OPENING_PRICE_FILLS_ARE_SIMULATION_ASSUMPTIONS',
            *(['TERMINAL_SIGNAL_PENDING_BEYOND_OBSERVED_PRICES'] if any(
                row['status']=='PENDING_BEYOND_END' for row in results[0].rebalances) else []),
            'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED'],
        flagged_actions=len(actions),reviewed_dividend_schedules=len(dividends),
        input_sha256=input_hashes)
    if 'momentum' in saved:
        summary['momentum']=saved['momentum']
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
    if not quiet:
        print(json.dumps({k:v for k,v in summary.items() if k!='input_sha256'},ensure_ascii=False,default=str))
    return summary


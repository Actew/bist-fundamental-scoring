"""Report acceptance tests using the real scorer and portfolio engine."""
from datetime import date
from decimal import Decimal as D
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from src.file_io import digest, read_csv, write_csv
from src.run_settings import load_run_settings
from src.services.portfolio import ActionFlag, PortfolioBar, run_portfolio, PortfolioSettings
from src.services.portfolio_policy import load_portfolio_policy
from src.services.portfolio_runs import load_frozen_signals
from src.services.research_report import REPORT_FILES, write_combined_report
from src.services.strategy_experiments import StrategyComparisonRequest, compare_strategy_runs
from tests.test_strategy_experiments import snapshot_fixture, variant


def comparison_fixture(tmp_path, *, blocked=False, fee=D(0)):
    snapshot, _, _ = snapshot_fixture(tmp_path)
    strategy = variant(tmp_path)
    from dataclasses import replace
    settings = replace(load_run_settings(), selection_rule=None)  # One legacy fixture cutoff.

    def runner(args, quiet=False):
        signals, saved = load_frozen_signals(args.scores, strategy_path=args.strategy)
        sessions = tuple(date(2026, 10, d) for d in (23, 26, 27, 28, 30))
        bars = [PortfolioBar(c, day, D(10), D(11), D(9), D(10), D(100000), 'RAW_TRADED', c+'.E')
                for c in saved['selection_universe'] for day in sessions]
        actions = [ActionFlag(signals[0].companies[0], date(2026, 10, 27), 'BONUS_ISSUE')] if blocked else []
        scenarios = {}
        for policy in (load_portfolio_policy(), load_portfolio_policy().gross_comparison()):
            result = run_portfolio(bars=bars, signals=signals, dividends=[], actions=actions,
                                   sessions=sessions, end_date=sessions[-1], policy=policy,
                                   settings=PortfolioSettings(args.initial_cash, args.commission_bps,
                                                              args.slippage_bps, args.lot_size))
            out = args.output / policy.dividend_basis.lower()
            out.mkdir(parents=True)
            for name, rows, fields in (
                ('daily_nav', result.daily, ['session_date', 'nav']),
                ('monthly_returns', result.monthly, ['month', 'monthly_return']),
                ('rebalances', result.rebalances, ['as_of', 'status']),
                ('issues', result.issues, ['session_date', 'issue']),
            ):
                write_csv(out / (name+'.csv'), rows, fallback_fields=fields)
            # The production writer stores Decimal/date values as strings too.
            scenarios[policy.dividend_basis] = json.loads(json.dumps(result.summary, default=str))
        metadata = dict(strategy_id=saved['strategy'], strategy_sha256=saved['strategy_sha256'],
                        research_only=True, historical_validated=False, fully_validated_backtest=False,
                        scenarios=scenarios, settings=dict(commission_bps=str(args.commission_bps), slippage_bps='0'),
                        limitations=['SIGNAL_SOURCE_HISTORICAL_AVAILABILITY_UNVERIFIED',
                                     'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED'],
                        reviewed_dividend_schedules=0, flagged_actions=len(actions),
                        input_sha256={str(args.scores/'strategy.toml'): digest(args.scores/'strategy.toml')})
        # Existing comparison aggregation needs Decimal values in memory.
        (args.output / 'summary.json').write_text(json.dumps(metadata), encoding='utf-8')
        return dict(metadata, status='BLOCKED' if blocked else 'COMPLETE_RESEARCH_SIMULATION',
                    scenarios={key: dict(row, **{k: None if row[k] is None else D(row[k])
                               for k in ('total_return', 'final_nav', 'max_drawdown')}) for key, row in scenarios.items()})

    output = tmp_path / 'comparison'
    compare_strategy_runs(StrategyComparisonRequest(snapshot, tmp_path/'dataset', output, (strategy,),
                          D(10000), fee, D(0), D(1), settings), portfolio_runner=runner)
    return output


def model(folder):
    return json.loads((folder/'report.json').read_text(encoding='utf-8'))


def test_report_preserves_exact_numbers_and_sources_and_captures_artifact_hashes(tmp_path):
    folder = comparison_fixture(tmp_path)
    before = {p: digest(p) for p in tmp_path.rglob('*') if p.is_file()}
    receipt = write_combined_report(folder)
    assert receipt['status'] == 'COMPLETE_RESEARCH_WORKFLOW'
    assert all(digest(p) == h for p, h in before.items())
    data = model(folder)
    assert data['complete_scenarios'] == 4 and data['blocked_scenarios'] == 0
    assert data['research_only'] and not data['historical_validated'] and not data['automatic_winner_selection']
    for strategy in data['strategies']:
        root = folder/'strategies'/strategy['id']
        assert strategy['selected'] == read_csv(root/'scores/selected_candidates.csv')
        assert strategy['components'] == read_csv(root/'scores/ratio_score_components.csv')
        for basis, scenario in strategy['scenarios'].items():
            original = json.loads((root/'portfolio/summary.json').read_text(encoding='utf-8'))['scenarios'][basis]
            assert scenario['summary'] == original
            assert scenario['daily_nav'] == read_csv(root/'portfolio'/basis.lower()/'daily_nav.csv')
    for path, h in receipt['input_sha256'].items():
        assert digest(path) == h
    for path, h in receipt['output_sha256'].items():
        assert digest(folder/path) == h
    assert 'workflow.json' not in receipt['output_sha256']  # No self-referential hash.
    with pytest.raises(FileExistsError):
        write_combined_report(folder)


def test_blocked_runs_keep_partial_series_without_full_period_metrics(tmp_path):
    folder = comparison_fixture(tmp_path, blocked=True)
    receipt = write_combined_report(folder)
    assert receipt['status'] == 'COMPLETE_WITH_BLOCKED_SCENARIOS'
    data = model(folder)
    assert data['complete_scenarios'] == 0 and data['blocked_scenarios'] == 4
    for strategy in data['strategies']:
        for scenario in strategy['scenarios'].values():
            assert scenario['issues'] and scenario['daily_nav']
            assert scenario['summary']['total_return'] is None
            assert scenario['summary']['final_nav'] is None
            assert scenario['summary']['max_drawdown'] is None
            assert scenario['monthly_returns'][-1]['period_status'] == 'PARTIAL_BEFORE_GAP'
    assert all(r['total_return'] == '' and r['final_nav'] == '' for r in data['comparison'])


@pytest.mark.parametrize('tamper', ['fingerprint', 'number', 'duplicate', 'missing', 'validation_state', 'nan'])
def test_inconsistent_or_missing_report_inputs_fail_without_publishing(tmp_path, tamper):
    folder = comparison_fixture(tmp_path)
    path = folder/'comparison.csv'
    rows = read_csv(path)
    if tamper == 'fingerprint':
        saved = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
        first = next(iter(saved['input_sha256']))
        Path(first).write_bytes(Path(first).read_bytes()+b'\n')
    elif tamper == 'missing':
        # A moved required file simulates an incomplete export without deleting it.
        path.rename(folder/'comparison_unavailable.csv')
    elif tamper == 'validation_state':
        manifest = folder/'manifest.json'
        data = json.loads(manifest.read_text(encoding='utf-8'))
        data['historical_validated'] = True
        manifest.write_text(json.dumps(data), encoding='utf-8')
    else:
        if tamper == 'number':
            rows[0]['final_nav'] = '999999999'
        elif tamper == 'nan':
            rows[0]['total_return'] = 'NaN'
        else:
            rows.append(rows[0])
        write_csv(path, rows)
    with pytest.raises((ValueError, FileNotFoundError)):
        write_combined_report(folder)
    assert all(not (folder/name).exists() for name in REPORT_FILES)


def test_fee_warning_reflects_actual_settings_without_mutating_engine_warning(tmp_path):
    folder = comparison_fixture(tmp_path, fee=D(10))
    write_combined_report(folder)
    for strategy in model(folder)['strategies']:
        assert 'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED' not in [r['code'] for r in strategy['limitations']]
        original = json.loads((folder/'strategies'/strategy['id']/'portfolio/summary.json').read_text(encoding='utf-8'))
        assert 'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED' in original['limitations']


def test_embedded_source_text_cannot_terminate_script_and_needs_no_network_assets(tmp_path):
    folder = comparison_fixture(tmp_path)
    path = folder/'strategy_parameters.csv'
    rows = read_csv(path)
    attack = '</script><script>alert("x")</script>&<img src=x onerror=alert(1)>'
    rows[0]['value'] = attack
    write_csv(path, rows)
    write_combined_report(folder)
    html = (folder/'report.html').read_text(encoding='utf-8')
    assert attack not in html
    payload = re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S)[1]
    assert json.loads(payload)['parameters'][0]['value'] == attack
    assert not re.search(r'<(?:script|link|img)\b[^>]*(?:src|href)\s*=', html, re.I)


# This exercises our UI logic in a standalone JS VM, not a browser or OS window.
# It requires no network, browser access or third-party DOM package.
DOM_CHECK = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const html=fs.readFileSync(process.argv[2],'utf8');
const scripts=[...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
const data=JSON.parse(scripts[0][2]);
class Element {
 constructor(tag){this.tag=tag;this.children=[];this.listeners={};this.attrs={};this.style={};this._text='';this._value=''}
 append(...items){this.children.push(...items)}
 replaceChildren(...items){this.children=items;this._text='';this._value=''}
 set textContent(text){this._text=String(text);this.children=[]}
 get textContent(){return this._text+this.children.map(c=>c.textContent??String(c)).join(' ')}
 set value(v){this._value=v}
 get value(){return this._value||(this.tag==='select'?this.children[0]?.value:'')}
 setAttribute(k,v){this.attrs[k]=String(v)}
 addEventListener(k,fn){this.listeners[k]=fn}
 change(value){this.value=value;this.listeners.change()}
}
const elements={};
for(const id of [...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]))elements[id]=new Element(['strategy','month','company'].includes(id)?'select':'div');
elements.payload.textContent=scripts[0][2];
const context={Node:Element,document:{getElementById:id=>{assert.ok(elements[id],id);return elements[id]},
createElement:tag=>new Element(tag),createElementNS:(ns,tag)=>new Element(tag),createTextNode:text=>({textContent:String(text)})},Intl,console};
vm.runInNewContext(scripts[1][2],context,{timeout:15000});
assert.equal(elements.error.style.display,undefined);
assert.equal(elements.comparison.children[1].children.length,data.comparison.length);
for(const strategy of data.strategies){
 elements.strategy.change(strategy.id);
 for(const month of [strategy.months[0],strategy.months.at(-1)]){
  elements.month.change(month.as_of);
  assert.equal(elements.selected.children.length,month.selected.length||1);
  assert.equal(elements.decisions.children[1].children.length,strategy.decisions.filter(r=>r.as_of===month.as_of).length);
  const codes=[...new Set(strategy.components.filter(r=>r.as_of===month.as_of).map(r=>r.company_code))];
  const company=codes.at(-1);elements.company.change(company);
  assert.ok(elements.component_title.textContent.includes(company));
  assert.equal(elements.components.children[1].children.length,strategy.components.filter(r=>r.as_of===month.as_of&&r.company_code===company).length);
 }
 assert.ok(elements.downloads.children.some(a=>a.attrs.href==='strategies/'+strategy.id+'/scores/selected_candidates.csv'));
 if(strategy.scenarios.NET.daily_nav.length)assert.equal(elements.chart.children[0].tag,'svg');
 if(strategy.scenarios.NET.summary.status==='BLOCKED')assert.ok(elements.chart_note.textContent.includes('kısmi grafik'));
}
console.log(JSON.stringify({status:'PASS',strategies:data.strategies.length,scenarios:data.comparison.length,checks:'strategy/month/company/events/chart/links'}));
'''


@pytest.mark.skipif(not shutil.which('node'), reason='Optional standalone JS runtime is not installed')
@pytest.mark.parametrize('blocked', [False, True])
def test_report_selection_controls_and_chart_logic_without_browser(tmp_path, blocked):
    folder = comparison_fixture(tmp_path, blocked=blocked)
    write_combined_report(folder)
    script = tmp_path/'check_report.js'
    script.write_text(DOM_CHECK, encoding='utf-8')
    result = subprocess.run([shutil.which('node'), str(script), str(folder/'report.html')],
                            capture_output=True, text=True, encoding='utf-8', timeout=30)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)['status'] == 'PASS'

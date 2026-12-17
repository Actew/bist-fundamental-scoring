"""Read-only, offline presentation of the existing research comparison outputs."""
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import tomllib

from src.file_io import data_path, digest, display_path, read_csv

REPORT_FILES = ('report.html', 'report.json', 'workflow.json')
LIMITATIONS = {
    'SIGNAL_SOURCE_HISTORICAL_AVAILABILITY_UNVERIFIED':
        'Sinyal kaynaklarının geçmişteki erişilebilirliği bütünüyle doğrulanmış değil.',
    'CORPORATE_ACTION_LEDGER_COMPLETENESS_NOT_INDEPENDENTLY_CERTIFIED':
        'Şirket işlemleri tarihçesinin tamlığı bağımsız olarak onaylanmış değil.',
    'OPENING_PRICE_FILLS_ARE_SIMULATION_ASSUMPTIONS':
        'İşlemlerin sonraki seans açılış fiyatından gerçekleştiği varsayılıyor.',
    'TERMINAL_SIGNAL_PENDING_BEYOND_OBSERVED_PRICES':
        'Son sinyalin işlem günü gözlenen fiyat aralığı dışında; bu sinyal beklemede.',
    'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED':
        'Komisyon ve fiyat kayması sıfır; maliyetli sonuç olarak yorumlanmamalı.',
    'PRICE_INDEX_DIVIDENDS_EXCLUDED':
        'Endeks fiyat endeksidir ve temettü içermez; portföy ise temettü alır. '
        'Endeks ilk seanstan itibaren tutulur, portföy ilk dengelemeye kadar nakittedir.',
}


def write_combined_report(folder):
    """Publish only after source fingerprints and scenario identities agree.

    Financial figures are copied verbatim as strings. No ratio, score, selection,
    portfolio return or risk statistic is calculated by this reporting layer.
    """
    folder = Path(folder).resolve()
    if any((folder / name).exists() for name in REPORT_FILES):
        raise FileExistsError('Report already exists; preserve earlier runs')
    inputs = {}

    def track(path):
        path = data_path(path)
        actual = digest(path)
        if str(path) in inputs and inputs[str(path)] != actual:
            raise ValueError('Report source changed while reading: ' + str(path))
        inputs[str(path)] = actual
        return path

    def document(path):
        return json.loads(track(path).read_text(encoding='utf-8'))

    def table(path):
        return read_csv(track(path))

    def verify_hashes(mapping):
        for name, expected in mapping.items():
            if digest(track(name)) != expected:
                raise ValueError('Report source fingerprint differs: ' + name)

    def numeric_equal(actual, expected):
        if expected is None:
            return actual == ''
        try:
            a, b = Decimal(str(actual)), Decimal(str(expected))
            return a.is_finite() and b.is_finite() and a == b
        except InvalidOperation:
            return False

    manifest = document(folder / 'manifest.json')
    if (manifest['research_only'] is not True or manifest['historical_validated'] is not False
            or manifest['baseline_preserved'] is not True
            or manifest['baseline_parity'] != 'EXACT_NUMERIC_AND_METADATA_MATCH'):
        raise ValueError('Expected a preserved research comparison')
    verify_hashes(manifest['input_sha256'])
    comparison = table(folder / 'comparison.csv')
    parameters = table(folder / 'strategy_parameters.csv')
    strategies, periods, keys = [], set(), []
    for spec in manifest['strategies']:
        name = spec['id']
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,79}', name):
            raise ValueError('Unsafe strategy identifier')
        base = folder / 'strategies' / name
        scores = document(base / 'scores/summary.json')
        portfolio = document(base / 'portfolio/summary.json')
        if (digest(track(base / 'scores/strategy.toml')) != spec['strategy_sha256']
                or scores['strategy_sha256'] != spec['strategy_sha256']
                or portfolio['strategy_sha256'] != spec['strategy_sha256']
                or scores['strategy'] != name or portfolio['strategy_id'] != name
                or portfolio['research_only'] is not True
                or portfolio['historical_validated'] is not False
                or portfolio['fully_validated_backtest'] is not False):
            raise ValueError('Mixed strategy or validation state in report sources')
        verify_hashes(portfolio['input_sha256'])
        scenarios = {}
        if set(portfolio['scenarios']) != {'NET', 'GROSS'}:
            raise ValueError('Both dividend scenarios are required')
        for basis, summary in portfolio['scenarios'].items():
            matching = [r for r in comparison if r['strategy_id'] == name and r['dividend_basis'] == basis]
            if len(matching) != 1 or matching[0]['status'] != summary['status']:
                raise ValueError('Scenario missing, duplicated or inconsistent')
            row = matching[0]
            if row['strategy_sha256'] != spec['strategy_sha256'] or summary['status'] not in {'COMPLETE', 'BLOCKED'}:
                raise ValueError('Invalid scenario identity or status')
            for field in ('initial_cash', 'final_nav', 'total_return', 'max_drawdown', 'trades',
                          'dividend_rights', 'commissions', 'slippage_cost', 'commission_bps',
                          'slippage_bps', 'simulated_sessions', 'expected_sessions'):
                if not numeric_equal(row[field], summary[field]):
                    raise ValueError('Comparison differs from scenario: ' + field)
            if summary['status'] == 'BLOCKED' and any(summary[k] is not None for k in ('final_nav', 'total_return', 'max_drawdown')):
                raise ValueError('Blocked scenario must not expose full-period metrics')
            periods.add((summary['start_date'], summary['end_date']))
            data = {key: table(base / 'portfolio' / basis.lower() / (key + '.csv'))
                    for key in ('daily_nav', 'monthly_returns', 'rebalances', 'issues')}
            if len(data['daily_nav']) != summary['simulated_sessions']:
                raise ValueError('Daily report coverage differs from scenario')
            if summary['status'] == 'COMPLETE' and data['issues']:
                raise ValueError('Complete scenario contains blocking issues')
            scenarios[basis] = dict(summary=summary, **data)
            keys.append((name, basis))
        limitations = list(portfolio['limitations'])
        if any(Decimal(str(portfolio['settings'][k])) != 0 for k in ('commission_bps', 'slippage_bps')):
            limitations = [k for k in limitations if k != 'NO_FEES_OR_SLIPPAGE_UNLESS_EXPLICITLY_CONFIGURED']
        strategies.append(dict(
            id=name, version=spec['version'], strategy_sha256=spec['strategy_sha256'],
            is_baseline=spec['is_baseline'], weights=scores['weights'], filters=scores['filters'],
            minimum_coverage=scores['minimum_coverage'], months=scores['months'],
            decisions=table(base / 'scores/company_scores.csv'),
            selected=table(base / 'scores/selected_candidates.csv'),
            components=table(base / 'scores/ratio_score_components.csv'), scenarios=scenarios,
            limitations=[dict(code=k, message=LIMITATIONS.get(k, k)) for k in limitations],
            reviewed_dividend_schedules=portfolio['reviewed_dividend_schedules'],
            flagged_actions=portfolio['flagged_actions']))
        if (base / 'benchmark/benchmark_summary.json').exists():
            strategies[-1]['benchmark'] = benchmark = read_benchmark(base, scenarios, document, table, numeric_equal)
            if benchmark['basis'] in LIMITATIONS:
                strategies[-1]['limitations'].append(dict(code=benchmark['basis'], message=LIMITATIONS[benchmark['basis']]))
        if 'momentum' in scores:
            if scores['momentum']!=portfolio.get('momentum'):
                raise ValueError('Mixed momentum policy in report sources')
            strategies[-1]['momentum']=scores['momentum']
            strategies[-1]['momentum_checks']=table(base/'scores/momentum_checks.csv')
    if (not strategies or len({s['id'] for s in strategies}) != len(strategies)
            or len(keys) != len(comparison) or len(set(keys)) != len(keys) or len(periods) != 1
            or len(strategies) != manifest['strategy_count']):
        raise ValueError('Mixed period or extra/missing report scenarios')
    complete = sum(r['status'] == 'COMPLETE' for r in comparison)
    if (complete != manifest['complete_scenarios']
            or len(comparison) - complete != manifest['blocked_scenarios']):
        raise ValueError('Scenario counts differ from manifest')
    start, end = next(iter(periods))
    catalog = tomllib.loads(track(Path(__file__).resolve().parents[2] / 'config/ratio_definitions.toml').read_text(encoding='utf-8'))
    model = dict(
        schema_version=1, status=manifest['status'], research_only=True,
        historical_validated=False, fully_validated_backtest=False,
        automatic_winner_selection=False, start_date=start, end_date=end,
        selection_rule=manifest.get('selection_rule','day_23'),
        ratio_snapshot=display_path(manifest['snapshot']), ratio_months=manifest['ratio_months'],
        selection_universe=scores['selection_universe'],
        ratio_catalog={r['code']: {k: r[k] for k in ('name_tr', 'unit', 'formula', 'sector_notes')}
                       for r in catalog['ratios']},
        ratio_results=manifest['ratio_results'], baseline_parity=manifest['baseline_parity'],
        complete_scenarios=complete, blocked_scenarios=len(comparison) - complete,
        common_cost_settings=manifest['common_cost_settings'], comparison=comparison,
        parameters=parameters, strategies=strategies,
        ratio_status_counts=dict(Counter(r['ratio_status'] for r in strategies[0]['components'])),
        stages=[dict(stage='SAVED_RATIO_SNAPSHOT', action='REUSED_WITH_EXISTING_GATES'),
                dict(stage='SCORE_AND_FIRST_FIVE', action='REPLAYED_BASELINE_AND_SCORED_VARIANTS'),
                dict(stage='NET_GROSS_PORTFOLIO', action='EXISTING_ENGINE'),
                dict(stage='COMBINED_REPORT', action='READ_ONLY_PRESENTATION')])
    if 'first_selection' in manifest:
        model.update(first_selection=manifest['first_selection'],source_ratio_months=manifest['source_ratio_months'])
    payload = json.dumps(model, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    # Escape script terminators and HTML metacharacters in embedded source text.
    embedded = payload.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
    html = HTML.replace('/*REPORT_PAYLOAD*/', embedded)
    if any(digest(path) != expected for path, expected in inputs.items()):
        raise ValueError('Report inputs changed; no report published')
    (folder / 'report.json').write_text(payload + '\n', encoding='utf-8')
    (folder / 'report.html').write_text(html, encoding='utf-8')
    outputs = {str(p.relative_to(folder)): digest(p) for p in sorted(folder.rglob('*'))
               if p.is_file() and p.suffix in {'.csv', '.json', '.toml', '.md', '.html'}}
    receipt = dict(schema_version=1, status='COMPLETE_RESEARCH_WORKFLOW' if not model['blocked_scenarios']
                   else 'COMPLETE_WITH_BLOCKED_SCENARIOS', research_only=True,
                   historical_validated=False, fully_validated_backtest=False,
                   baseline_preserved=True, ratio_recalculation=False,
                   complete_scenarios=complete, blocked_scenarios=model['blocked_scenarios'],
                   stages=model['stages'], report='report.html', data='report.json',
                   input_sha256={**inputs, str(Path(__file__).resolve()): digest(__file__)},
                   output_sha256=outputs)
    (folder / 'workflow.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt


def read_benchmark(base, scenarios, document, table, numeric_equal):
    """Attach an existing benchmark comparison only if it was made from these exact NAV files."""
    summary = document(base / 'benchmark/benchmark_summary.json')
    if summary.get('status') != 'COMPLETE' or summary.get('research_only') is not True:
        raise ValueError('Benchmark comparison is not a complete research output')
    expected = {f'{b.lower()}/daily_nav.csv': digest(data_path(base / 'portfolio' / b.lower() / 'daily_nav.csv'))
                for b in scenarios}
    if summary['portfolio_inputs_sha256'] != expected or set(summary['scenarios']) != set(scenarios):
        raise ValueError('Benchmark comparison was made from other portfolio files')
    daily, monthly = {}, {}
    for basis, scenario in scenarios.items():
        daily[basis] = table(base / f'benchmark/benchmark_daily_{basis.lower()}.csv')
        monthly[basis] = table(base / f'benchmark/benchmark_monthly_{basis.lower()}.csv')
        navs = scenario['daily_nav']
        if (len(daily[basis]) != len(navs) or any(
                b['session_date'] != n['session_date'] or not numeric_equal(b['portfolio_nav'], n['nav'])
                for b, n in zip(daily[basis], navs))):
            raise ValueError('Benchmark sessions or NAV differ from the portfolio')
    return dict(code=summary['benchmark_code'], basis=summary['benchmark_basis'],
                sources_sha256=summary['benchmark_sources_sha256'], scenarios=summary['scenarios'],
                daily={b: [{k: r[k] for k in ('session_date', 'index_close', 'benchmark_nav')} for r in rows]
                       for b, rows in daily.items()},
                monthly=monthly)


HTML = r'''<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>BIST Scoring · Birleşik araştırma raporu</title>
<style>
:root{color-scheme:light;--ink:#182f3c;--muted:#536976;--line:#d8e3e7;--blue:#096c86;--orange:#ac5310}
*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:var(--ink);font:15px/1.5 system-ui,sans-serif}
main{max-width:1400px;margin:auto;padding:32px}h1{font-size:32px;margin:4px 0}h2{font-size:21px;margin:0 0 14px}h3{font-size:16px}
p{margin:8px 0}.muted,small{color:var(--muted)}.eyebrow{color:var(--blue);font-weight:700;letter-spacing:.08em;font-size:12px}
.panel{background:#fff;border:1px solid var(--line);border-radius:12px;padding:22px;margin:20px 0}
.notice{background:#fff4df;border-left:4px solid #ba761b;padding:16px 20px;border-radius:6px;margin:20px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.metric{background:#f1f7f8;padding:15px;border-radius:8px}.metric strong{display:block;font-size:22px}
.toolbar{display:flex;gap:18px;flex-wrap:wrap;align-items:end}.toolbar label{display:grid;gap:6px;min-width:190px;flex:1}select{font:inherit;background:white;border:1px solid #a7bdc7;border-radius:6px;padding:9px;width:100%;color:var(--ink)}
.scroll{overflow:auto;max-height:520px}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}th{background:#eff5f6;position:sticky;top:0;white-space:nowrap}td{overflow-wrap:anywhere}a{color:#086981}button{font:inherit;color:#086981;border:0;background:none;cursor:pointer;text-align:left;text-decoration:underline;padding:0}
code{font-size:12px;overflow-wrap:anywhere}.picked{background:#eaf6f0}.pill{display:inline-block;padding:3px 9px;border-radius:5px;background:#e7f3f0;color:#246050;font-size:12px}.bad{background:#fff0db;color:#874008}.cards{display:flex;gap:10px;flex-wrap:wrap}.choice{padding:12px;border:1px solid var(--line);border-radius:8px;min-width:145px}.choice strong{display:block}summary{cursor:pointer;color:#086981}details{margin:8px 0}li{margin:5px 0}svg{width:100%;height:auto;display:block}.legend{display:flex;gap:20px}.legend span:before{content:'━';font-weight:900;margin-right:6px;color:var(--blue)}.legend span+span:before{color:var(--orange)}.legend span.index:before{content:'┅';color:#6b7c85}.filelinks{display:flex;flex-wrap:wrap;gap:12px}footer{font-size:13px;color:var(--muted);margin:25px 0}#error{display:none}
@media(max-width:650px){main{padding:16px}.panel{padding:14px}h1{font-size:26px}th,td{padding:8px}select{font-size:14px}}
@media print{body{background:white}main{padding:0}.scroll{max-height:none}select{border:0}.panel{break-inside:avoid}button{color:inherit}}
</style></head><body><main>
<header><div class="eyebrow">BIST SCORING / YEREL ARAŞTIRMA</div><h1>Stratejiden portföy sonucuna</h1>
<p class="muted" id="period"></p></header>
<div class="notice"><strong>Araştırma simülasyonu · tarihsel doğrulama tamamlanmış değil</strong>
<p>Net ve brüt, temettü tutarının iki ayrı senaryosudur. Maliyetler her ikisine de aynı uygulanır.
Bu rapor ağırlıkları, seçimleri veya getirileri değiştirmez; otomatik kazanan seçmez.</p></div>
<noscript><div class="notice">Etkileşimli tablolar için JavaScript gerekir. Aynı klasördeki comparison.md, comparison.csv ve report.json dosyaları kullanılabilir.</div></noscript>
<div id="error" class="notice" role="alert"></div>
<section class="panel"><h2>Çalışma özeti</h2><div class="grid" id="overview"></div>
<p class="muted">Kayıtlı ham rasyo kesiti → mevcut skor ve ilk beş motoru → mevcut net/brüt portföy motoru → bu rapor.
Ham rasyolar yeniden hesaplanmadı; veritabanına veya internete bağlanılmadı.</p>
<div class="scroll"><table id="comparison"></table></div></section>
<section class="panel"><h2>Strateji ve aylık inceleme</h2><div class="toolbar">
<label>Strateji<select id="strategy"></select></label><label>Bilgi kesiti<select id="month"></select></label>
<label>Şirket / rasyo ayrıntısı<select id="company"></select></label></div>
<p class="muted">Ay seçimi şirket ve rasyo tablolarını değiştirir. Aşağıdaki grafik ve dönem sonuçları seçilen stratejinin tüm gözlenen dönemini gösterir.</p>
<h3>Kesitte ilk beş</h3><div id="selected" class="cards"></div><p id="execution" class="muted"></p>
<details><summary>Ağırlıklar, filtreler ve parametreler</summary><div class="scroll"><table id="parameters"></table></div></details>
<h3>Şirket kararları</h3><div class="scroll"><table id="decisions"></table></div>
<h3 id="component_title">Rasyo bileşenleri</h3><div class="scroll"><table id="components"></table></div></section>
<section class="panel"><h2>Portföy değeri</h2><div class="legend"><span>Net temettü</span><span>Brüt temettü</span><span class="index" id="legend_index" style="display:none"></span></div>
<p id="chart_note" class="muted"></p><div id="chart"></div><div class="grid" id="scenario_metrics"></div>
<h3>Takvim ayı getirileri</h3><p class="muted">Aylık seçim getirisi değildir. İlk ve son takvim ayı, yalnız çalışma aralığındaki seansları kapsar.
Engellenen hesaplarda son gözlenen parça tam ay gibi sunulmaz.</p><div class="scroll"><table id="monthly"></table></div></section>
<section class="panel"><h2>Veri kapsamı ve açık kontroller</h2><div id="coverage"></div>
<div id="limitations"></div><h3>Hesabı engelleyen kayıtlar</h3><div class="scroll"><table id="issues"></table></div></section>
<section class="panel"><h2>Dosyalara erişim</h2><p class="muted">CSV ve JSON dosyaları kaynak hassasiyetini korur. Görünümdeki yuvarlama dosyalardaki değerleri değiştirmez.</p>
<div class="filelinks" id="downloads"></div><details><summary>Kaynak ve sürüm izi</summary><pre id="provenance" style="white-space:pre-wrap;overflow-wrap:anywhere"></pre></details></section>
<footer id="footer">Rapor yerel ve çevrimdışı çalışır. Eksik veri sıfır kabul edilmez. Endeks karşılaştırması için uygun seri bu çalışmaya bağlanmadığından endeks üstü başarı iddiası üretilmez.</footer>
</main><script id="payload" type="application/json">/*REPORT_PAYLOAD*/</script>
<script>
'use strict';
try {
const data=JSON.parse(document.getElementById('payload').textContent), $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
const nf=new Intl.NumberFormat('tr-TR',{maximumFractionDigits:2}), pf=new Intl.NumberFormat('tr-TR',{maximumFractionDigits:4});
const number=v=>v===null||v===undefined||v===''?'—':nf.format(Number(v));
const percent=v=>v===null||v===undefined||v===''?'—':'%'+pf.format(Number(v)*100);
const labels={balanced_quality_value_research_v1:'Dengeli · mevcut',quality_focus_v1:'Kalite ağırlıklı',stricter_filters_v1:'Sıkı filtreli',momentum_positive_63_v1:'Dengeli + 63 seans momentum'};
const name=id=>labels[id]||id, basis=b=>b==='NET'?'Net':'Brüt', status=s=>s==='COMPLETE'?'Tamamlandı':'Engellendi';
const states={RESEARCH_ELIGIBLE:'Araştırmaya uygun',RESEARCH_EXCLUDED:'Dışlandı',OK:'Kullanılabilir',SCORED:'Puanlandı',MISSING_INPUT:'Eksik girdi',UNVERIFIED_INPUT:'Doğrulanmamış girdi',NOT_APPLICABLE:'Sektöre uygulanmıyor',INSUFFICIENT_PEERS:'Yetersiz emsal',INVALID_DENOMINATOR:'Geçersiz payda',EXECUTED:'İşlendi',PENDING_BEYOND_END:'Dönem dışında; bekliyor',BLOCKED:'Engellendi',NOT_RUN_AFTER_GAP:'Engel sonrası çalıştırılmadı'};
const state=k=>states[k]||k;
const momentumState=k=>({PASS:'Pozitif',NONPOSITIVE_MOMENTUM:'Pozitif değil',INSUFFICIENT_HISTORY:'Yetersiz geçmiş',UNVERIFIED_DIVIDEND:'Temettü düzeltmesi doğrulanmadı',UNVERIFIED_CAPITAL_ACTION:'Sermaye işlemi düzeltmesi doğrulanmadı',MISSING_PRICE:'Eksik fiyat',INVALID_PRICE:'Geçersiz fiyat',UNVERIFIED_PRICE_BASIS:'Fiyat türü doğrulanmadı',UNAVAILABLE_PRICE:'Kesitte erişilebilir değil'}[k]||k);
function table(id,headers,rows){const t=$(id);t.replaceChildren();const h=el('thead'),tr=el('tr');headers.forEach(x=>tr.append(el('th',x)));h.append(tr);t.append(h);const body=el('tbody');rows.forEach(row=>{const r=el('tr');row.forEach(value=>{const td=el('td');td.append(value instanceof Node?value:document.createTextNode(String(value??'—')));r.append(td)});body.append(r)});if(!rows.length){const tr=el('tr'),td=el('td','Kayıt yok');td.colSpan=headers.length;tr.append(td);body.append(tr)}t.append(body)}
function options(select,values){select.replaceChildren();values.forEach(([value,text])=>{const o=el('option',text);o.value=value;select.append(o)})}
function metric(parent,title,value){const card=el('div',undefined,'metric');card.append(el('small',title),el('strong',value));parent.append(card)}
function link(href,text){const a=el('a',text);a.setAttribute('href',href);return a}
function details(text){const d=el('details'),s=el('summary','Ayrıntı');d.append(s,el('code',text||'—'));return d}
$('period').textContent=data.start_date+' — '+data.end_date+' · '+data.ratio_months+' bilgi kesiti · '+data.selection_universe.length+' şirketlik sabit yatırım evreni · '+(data.selection_rule==='month_end'?'Ayın son işlem günü gün sonu → sonraki seans açılışı':'Ayın 23’ü gün sonu → sonraki seans açılışı');
metric($('overview'),'Tamamlanan / engellenen senaryo',data.complete_scenarios+' / '+data.blocked_scenarios);
metric($('overview'),'Kayıtlı ham rasyo sonucu',data.ratio_results);
metric($('overview'),'Başlangıç (TL)',number(data.common_cost_settings.initial_cash));
metric($('overview'),'Komisyon / kayma (baz puan)',data.common_cost_settings.commission_bps+' / '+data.common_cost_settings.slippage_bps);
table('comparison',['Strateji','Temettü','Durum','Son değer (TL)','Getiri','Azami düşüş','Seans','Engel'],data.comparison.map(r=>[name(r.strategy_id),basis(r.dividend_basis),status(r.status),number(r.final_nav),percent(r.total_return),percent(r.max_drawdown),r.simulated_sessions+'/'+r.expected_sessions,r.blocked_reason||'—']));
options($('strategy'),data.strategies.map(s=>[s.id,name(s.id)]));
let current;
function chart(s){const svgNS='http://www.w3.org/2000/svg',svg=document.createElementNS(svgNS,'svg');svg.setAttribute('viewBox','0 0 1000 300');svg.setAttribute('role','img');svg.setAttribute('aria-label','Seçilen stratejinin gözlenen net ve brüt portföy değerleri');
const series=['NET','GROSS'].map(b=>s.scenarios[b].daily_nav), index_rows=s.benchmark?s.benchmark.daily.NET.map(r=>({session_date:r.session_date,nav:r.benchmark_nav})):[], values=[...series.flat(),...index_rows].map(r=>Number(r.nav));
if(!values.length){$('chart').replaceChildren(el('p','Gözlenen portföy değeri yok.'));return}
const lo=Math.min(...values),hi=Math.max(...values),range=hi-lo||1,left=100,top=20,w=870,h=230;
const dates=[...new Set(series.flat().map(r=>r.session_date))].sort(),index=new Map(dates.map((d,i)=>[d,i]));
const x=d=>left+(index.get(d)/(dates.length-1||1))*w,y=n=>top+h-(n-lo)/range*h;
function node(tag,attrs,text){const n=document.createElementNS(svgNS,tag);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,String(v)));if(text!==undefined)n.textContent=text;svg.append(n);return n}
for(let i=0;i<=4;i++){const v=lo+range*i/4,yy=y(v);node('line',{x1:left,y1:yy,x2:left+w,y2:yy,stroke:'#dae5e8'});node('text',{x:left-10,y:yy+4,'text-anchor':'end',fill:'#536976','font-size':12},number(v))}
series.forEach((rows,i)=>{if(rows.length)node('polyline',{points:rows.map(r=>x(r.session_date)+','+y(Number(r.nav))).join(' '),fill:'none',stroke:i?'#ac5310':'#096c86','stroke-width':2.5})});
if(index_rows.length)node('polyline',{points:index_rows.map(r=>x(r.session_date)+','+y(Number(r.nav))).join(' '),fill:'none',stroke:'#6b7c85','stroke-width':2,'stroke-dasharray':'6 4'});
node('text',{x:left,y:282,fill:'#536976','font-size':12},dates[0]);node('text',{x:left+w,y:282,'text-anchor':'end',fill:'#536976','font-size':12},dates.at(-1));$('chart').replaceChildren(svg)}
function renderStrategy(){current=data.strategies.find(s=>s.id===$('strategy').value);const s=current;
options($('month'),s.months.map(m=>[m.as_of,m.as_of.slice(0,10)]));
table('parameters',['Bölüm','Parametre','Değer'],data.parameters.filter(r=>r.strategy_id===s.id).map(r=>[r.section,r.parameter,r.value]));
$('scenario_metrics').replaceChildren();['NET','GROSS'].forEach(b=>{const r=s.scenarios[b].summary;metric($('scenario_metrics'),basis(b)+' · '+status(r.status),percent(r.total_return));metric($('scenario_metrics'),basis(b)+' · toplam temettü (TL)',number(r.dividends_paid))});
const bm=s.benchmark;$('legend_index').style.display=bm?'':'none';$('legend_index').textContent=bm?bm.code+' (aynı başlangıç değerine ölçeklendi)':'';
if(bm){metric($('scenario_metrics'),bm.code+' getirisi',percent(bm.scenarios.NET.benchmark_total_return));metric($('scenario_metrics'),bm.code+' azami düşüş',percent(bm.scenarios.NET.benchmark_max_drawdown));['NET','GROSS'].forEach(b=>metric($('scenario_metrics'),basis(b)+' · '+bm.code+' farkı',percent(bm.scenarios[b].excess_return)));metric($('scenario_metrics'),'Net · '+bm.code+' üstü ay',bm.scenarios.NET.months_beating_benchmark+' / '+bm.scenarios.NET.months);metric($('scenario_metrics'),'Net · beta / korelasyon',number(bm.scenarios.NET.beta)+' / '+number(bm.scenarios.NET.correlation))}
$('footer').textContent=bm?'Rapor yerel ve çevrimdışı çalışır. Eksik veri sıfır kabul edilmez. '+bm.code+' arşivlenmiş günlük kapanışlardan, portföyle aynı seanslarda karşılaştırıldı'+(bm.basis==='PRICE_INDEX_DIVIDENDS_EXCLUDED'?'; fiyat endeksi temettü içermez, portföy temettü alır':'')+'. Karşılaştırma araştırma amaçlıdır.':'Rapor yerel ve çevrimdışı çalışır. Eksik veri sıfır kabul edilmez. Endeks karşılaştırması için uygun seri bu çalışmaya bağlanmadığından endeks üstü başarı iddiası üretilmez.';
$('chart_note').textContent=['NET','GROSS'].map(b=>{const r=s.scenarios[b];return basis(b)+': '+status(r.summary.status)+', '+r.summary.simulated_sessions+'/'+r.summary.expected_sessions+' seans'+(r.summary.status==='BLOCKED'?' (kısmi grafik; tam dönem getirisi yok)':'')}).join(' · ');chart(s);
const months=[...new Set(['NET','GROSS'].flatMap(b=>s.scenarios[b].monthly_returns.map(r=>r.month)))].sort();
table('monthly',['Ay','Net getiri','Brüt getiri',...(bm?[bm.code+' getirisi']:[]),'Net kapanış (TL)','Brüt kapanış (TL)','Kapsam'],months.map(m=>{const n=s.scenarios.NET.monthly_returns.find(r=>r.month===m),g=s.scenarios.GROSS.monthly_returns.find(r=>r.month===m),i=bm?.monthly.NET.find(r=>r.month===m);return[m,percent(n?.monthly_return),percent(g?.monthly_return),...(bm?[percent(i?.benchmark_return)]:[]),number(n?.closing_nav),number(g?.closing_nav),[n,g].filter(Boolean).map(r=>r.period_status+' / '+r.end_date).join(' · ')]}));
const counts=Object.entries(data.ratio_status_counts).map(([k,v])=>k+': '+v).join(' · ');
$('coverage').replaceChildren(el('p','Kayıtlı rasyo durumları: '+counts),el('p','Doğrulanmış temettü takvimi: '+s.reviewed_dividend_schedules+'. İşaretli şirket işlemi kaydı: '+s.flagged_actions+'. Bu sayılar bütün olay tarihçesinin tamlığını onaylamaz.'));
const ul=el('ul');s.limitations.forEach(r=>ul.append(el('li',r.message)));$('limitations').replaceChildren(ul);
table('issues',['Temettü','Tarih','Engelleme nedeni'],['NET','GROSS'].flatMap(b=>s.scenarios[b].issues.map(r=>[basis(b),r.session_date,r.issue])));
const downloads=$('downloads');downloads.replaceChildren(link('comparison.csv','Karşılaştırma CSV'),link('report.json','Birleşik JSON'),link('workflow.json','Çalışma ve kaynak kaydı'));
const base='strategies/'+s.id+'/';downloads.append(link(base+'scores/company_scores.csv','Şirket kararları'),link(base+'scores/ratio_score_components.csv','Rasyo ayrıntıları'),link(base+'scores/selected_candidates.csv','İlk beş seçimleri'));
if(s.momentum)downloads.append(link(base+'scores/momentum_checks.csv','Momentum kontrolleri'));
if(bm)['benchmark_summary.json','benchmark_daily_net.csv','benchmark_daily_gross.csv','benchmark_monthly_net.csv','benchmark_monthly_gross.csv'].forEach(file=>downloads.append(link(base+'benchmark/'+file,bm.code+' / '+file)));
['net','gross'].forEach(b=>['daily_nav','monthly_returns','trades','positions','cash_movements','dividend_rights','rebalances','issues'].forEach(file=>downloads.append(link(base+'portfolio/'+b+'/'+file+'.csv',b+' / '+file))));
$('provenance').textContent=JSON.stringify({strategy:s.id,version:s.version,strategy_sha256:s.strategy_sha256,baseline_parity:data.baseline_parity,ratio_snapshot:data.ratio_snapshot,stages:data.stages,research_only:true,historical_validated:false,fully_validated_backtest:false},null,2);renderMonth()}
function renderMonth(){const s=current,m=$('month').value,month=s.months.find(r=>r.as_of===m),rows=s.decisions.filter(r=>r.as_of===m);options($('company'),[...rows].sort((a,b)=>a.company_code.localeCompare(b.company_code)).map(r=>[r.company_code,r.company_code]));
if(month.selected.length)$('company').value=month.selected[0];$('selected').replaceChildren();
s.selected.filter(r=>r.as_of===m).sort((a,b)=>Number(a.rank)-Number(b.rank)).forEach(r=>{const card=el('div',undefined,'choice'),btn=el('button',r.rank+'. '+r.company_code);btn.addEventListener('click',()=>{$('company').value=r.company_code;renderCompany()});card.append(btn,el('strong',number(r.score)+' puan'),el('small','Kapsama '+percent(r.coverage)));$('selected').append(card)});
if(!month.selected.length)$('selected').append(el('p','Bu kesitte seçim yok; boş dilimler nakitte kalır.'));
$('execution').textContent=['NET','GROSS'].map(b=>{const r=s.scenarios[b].rebalances.find(r=>r.as_of===m);return basis(b)+': '+(r?state(r.status)+' · sonraki seans '+r.next_session:'Bu kesit için işlenmiş dengeleme yok')}).join(' | ');
table('decisions',['Şirket','Durum','Skor','Kapsama','Sıra','Seçildi','Değerleme tarihi',...(s.momentum?['63 seans getirisi','Momentum']:[]),'Dışlama / uyarı'],[...rows].sort((a,b)=>(Number(a.rank)||999)-(Number(b.rank)||999)||a.company_code.localeCompare(b.company_code)).map(r=>{const btn=el('button',r.company_code);btn.addEventListener('click',()=>{$('company').value=r.company_code;renderCompany()});return[btn,state(r.status),number(r.score),percent(r.coverage),r.rank||'—',r.selected==='True'?'Evet':'Hayır',r.valuation_date||'—',...(s.momentum?[percent(r.momentum_return),momentumState(r.momentum_status)]:[]),details([r.reasons,r.warnings].filter(Boolean).join(' | '))]}));renderCompany()}
function renderCompany(){const s=current,m=$('month').value,c=$('company').value;$('component_title').textContent=c+' · '+m.slice(0,10)+' · rasyo bileşenleri';
table('components',['Rasyo','Görünüm','Ham değer','Durum','Ağırlık','Yüzdelik puan','Bileşen durumu','Kaynak ve uyarı'],s.components.filter(r=>r.as_of===m&&r.company_code===c).map(r=>{const def=data.ratio_catalog[r.ratio_code];return[def?.name_tr||r.ratio_code,def?.unit==='percent'?percent(r.raw_value):number(r.raw_value)+(def?.unit==='multiple'&&r.raw_value?' x':''),r.raw_value||'—',state(r.ratio_status),percent(r.configured_weight),r.percentile||'—',state(r.component_state),details('Kod: '+r.ratio_code+' | Formül: '+(def?.formula||'')+' | Sektör notu: '+(def?.sector_notes||[]).join(' ')+' | Kaynak: '+r.source_ids+' | Uyarı: '+r.flags)]}))}
$('strategy').addEventListener('change',renderStrategy);$('month').addEventListener('change',renderMonth);$('company').addEventListener('change',renderCompany);renderStrategy();
}catch(error){document.getElementById('error').style.display='block';document.getElementById('error').textContent='Rapor gösterilemedi: '+error.message+'. CSV dosyalarına başvurun.';throw error}
</script></body></html>
'''

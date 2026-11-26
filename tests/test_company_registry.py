"""Onboarding cannot silently widen fixed selection or change sector/scope rules."""
import csv
from dataclasses import replace
from datetime import date, datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.file_io import digest, read_csv, write_csv
from src.sectors import CompanyRegistryValidationError, load_company_registry, load_sector_catalog, RatioStatus
from src.sectors.catalog import DEFAULT_COMPANY_SECTORS_PATH, SectorCatalogValidationError
from src.sectors.registry import DEFAULT_COMPANY_REGISTRY_PATH
from src.services.calculate_raw_ratios import calculate_raw_ratio_universe
from tests.test_ratio_metric_snapshots import make_report

ROOT = Path(__file__).resolve().parents[1]
DAY = date(2026, 10, 23)
STAMP = datetime(2026, 10, 23, 18, tzinfo=timezone.utc)

BIST50 = 'bist50_2025_10_23'
BIST50_SETTINGS = ROOT/'config/run_settings_bist50.toml'
BIST50_STRATEGY = ROOT/'config/strategy_variants/bist50_balanced_v1.toml'


def test_bist50_is_separate_and_preserves_bist30_projection_and_weights():
    from src.services.research_scoring import load_research_strategy
    small=load_sector_catalog();large=load_sector_catalog(universe_id=BIST50)
    assert len(small.company_codes)==30 and len(large.company_codes)==50
    assert set(small.company_codes)<set(large.company_codes)
    assert small.selection_registry_sha256=='892bd5e7ca407ab07eab9cd7f3dd8dd4889d05581a82ce8a7ded3d8c76936968'
    assert small.selection_sector_history_sha256=='13e47393238fa514dbc70993fa978cfcbc52f5021c3e22b2b23e4ac5f5e9a868'
    old,weights,_=load_research_strategy();new,new_weights,_=load_research_strategy(BIST50_STRATEGY)
    assert weights==new_weights and old['filters']==new['filters'] and old['caps']==new['caps']
    assert old['strategy']['top_n']==new['strategy']['top_n']==5
    for c in small.company_codes:
        assert small.profile_for_company(c,DAY)==large.profile_for_company(c,DAY)


@pytest.mark.parametrize('code',['HALKB','TSKB','VAKBN'])
def test_new_banks_keep_bank_ratio_exceptions(code):
    sectors=load_sector_catalog(universe_id=BIST50)
    for ratio in ('CURRENT_RATIO','DEBT_TO_EQUITY','NET_DEBT_TO_EBITDA','EV_TO_EBITDA'):
        assert not sectors.ratio_applicability(code,ratio,DAY).applicable
    for ratio in ('PRICE_TO_BOOK','RETURN_ON_EQUITY'):
        assert sectors.ratio_applicability(code,ratio,DAY).applicable


@pytest.mark.parametrize('code',['ALARK','DOHOL','TKFEN'])
def test_new_holdings_use_existing_holding_scope_rules(code):
    sectors=load_sector_catalog(universe_id=BIST50)
    assert sectors.classification_for(code,DAY).sector_group=='holding'
    assert sectors.profile_for_company(code,DAY)==load_sector_catalog().profile_for_company('KCHOL',DAY)
    assert sectors.classification_for('KUYAS',DAY).sector_group=='non_financial'


def test_bist50_source_reconstruction_uses_only_chosen_sources():
    evidence=json.loads((ROOT/'config/universe_evidence/bist50_2025_10_23.json').read_text(encoding='utf-8'))
    current=set(evidence['current_response']['structuredContent'])
    assert len(current)==50
    for event in evidence['reverse_changes']:
        assert set(event['added'])<=current and not set(event['removed'])&current
        assert event['source'].startswith(('https://www.kap.org.tr/','https://www.borsaistanbul.com/'))
        current.difference_update(event['added']);current.update(event['removed'])
        assert len(current)==50
    for new,old in evidence['identity_changes']['mapping'].items():
        current.remove(new);current.add(old)
    assert current==set(load_sector_catalog(universe_id=BIST50).company_codes)
    assert current==set(evidence['historical_company_codes'])


def test_run_profile_and_explicit_universe_precedence():
    from src.run_settings import load_run_settings,run_settings_from_args
    assert len(load_run_settings().sectors().company_codes)==30
    settings=load_run_settings(BIST50_SETTINGS)
    assert settings.universe_id==BIST50 and len(settings.sectors().company_codes)==50
    selected=run_settings_from_args(SimpleNamespace(run_settings=settings,universe='bist30_2025_10_23'))
    assert len(selected.sectors().company_codes)==30 and settings.universe_id==BIST50
    with pytest.raises(ValueError,match='Unknown selection universe'):
        run_settings_from_args(SimpleNamespace(universe='TYPO'))


def test_snapshot_universe_identity_and_missing_metadata_are_rejected():
    from src.run_settings import require_snapshot_universe
    sectors=load_sector_catalog(universe_id=BIST50)
    summary=dict(selection_universe=list(sectors.company_codes),universe_id=BIST50,
        selection_registry_sha256=sectors.selection_registry_sha256,
        selection_sector_history_sha256=sectors.selection_sector_history_sha256,universe_data_complete=False)
    require_snapshot_universe(summary,sectors)
    with pytest.raises(ValueError,match='universe'):
        require_snapshot_universe(summary,load_sector_catalog())
    for key in ('universe_id','selection_registry_sha256','selection_sector_history_sha256','universe_data_complete'):
        damaged=dict(summary);damaged.pop(key)
        with pytest.raises(ValueError):require_snapshot_universe(damaged,sectors)


def test_fifty_company_scoring_keeps_missing_members_excluded_and_selects_five():
    from decimal import Decimal
    from src.ratios.results import RatioResult
    from src.services.calculate_raw_ratios import RawRatioBatch
    from src.services.research_scoring import score_research_companies
    sectors=load_sector_catalog(universe_id=BIST50);results=[]
    for n,company in enumerate(sectors.company_codes):
        for code,definition in sectors.ratio_catalog.ratios.items():
            applicable=sectors.ratio_applicability(company,code,STAMP).applicable
            status=RatioStatus.MISSING_INPUT if company=='ALARK' and applicable else RatioStatus.OK if applicable else RatioStatus.NOT_APPLICABLE
            results.append(RatioResult(company,code,STAMP,status,Decimal(n+1)/100 if status is RatioStatus.OK else None,
                definition.unit,sectors.classification_for(company,STAMP).sector_group,
                sectors.profile_for_company(company,STAMP).code,'TEST',catalog_version=sectors.ratio_catalog.version))
    batch=SimpleNamespace(batch=RawRatioBatch(STAMP,sectors.company_codes,tuple(results)),mode='research',
        context=tuple(dict(company_code=c,valuation_date=date(2026,9,30)) for c in sectors.company_codes))
    decisions,components=score_research_companies(batch,strategy_path=BIST50_STRATEGY,sector_catalog=sectors)
    assert len(decisions)==50 and len(components)==650
    assert sum(r['selected'] for r in decisions)==5
    assert next(r for r in decisions if r['company_code']=='ALARK')['status']=='RESEARCH_EXCLUDED'
    assert all(r['company_code'] in sectors.company_codes for r in decisions if r['selected'])
    with pytest.raises(ValueError,match='peer policy'):
        score_research_companies(batch,sector_catalog=sectors)


def test_universe_coverage_counts_absent_members_and_does_not_treat_late_reports_as_history():
    from src.providers.database_ratios import DatabaseRatioInputs
    from src.run_settings import load_run_settings
    from src.services.database_ratios import universe_input_coverage
    sectors=load_sector_catalog(universe_id=BIST50);settings=load_run_settings(BIST50_SETTINGS)
    report=make_report(company_code='ALARK',period='H1',period_end=date(2026,6,30),
        available_at=datetime(2026,8,1,tzinfo=timezone.utc),values={'TOTAL_ASSETS':100})
    rows=universe_input_coverage(DatabaseRatioInputs((report,),(),()),sectors=sectors,settings=settings)
    assert len(rows)==50
    present=next(r for r in rows if r['company_code']=='ALARK')
    absent=next(r for r in rows if r['company_code']=='MAVI')
    assert present['financial_report_count']==1 and '2025-10-31' in present['missing_financial_cutoffs']
    assert present['expected_daily_price_count']==252 and present['expected_monthly_valuation_count']==13
    assert not any(r['input_presence_complete'] for r in rows)
    assert absent['financial_report_count']==0 and 'NO_FINANCIAL_REPORTS' in absent['missing_inputs']


def test_portfolio_rejects_incomplete_fifty_universe_before_reading_prices(tmp_path,monkeypatch):
    from decimal import Decimal
    from src.run_settings import load_run_settings
    from src.services import portfolio_runs
    settings=load_run_settings(BIST50_SETTINGS);seen=[]
    def signals(folder,**kwargs):
        seen.append(kwargs['sector_catalog'].universe_id)
        return (),dict(universe_data_complete=False)
    monkeypatch.setattr(portfolio_runs,'load_frozen_signals',signals)
    monkeypatch.setattr(portfolio_runs,'load_reviewed_price_bases',lambda *a,**kw:pytest.fail('Prices must not be loaded'))
    request=portfolio_runs.PortfolioRunRequest(tmp_path/'data',tmp_path/'scores',tmp_path/'output',
        BIST50_STRATEGY,Decimal(1000000),Decimal(0),Decimal(0),Decimal(1),settings)
    with pytest.raises(ValueError,match='missing inputs'):
        portfolio_runs.run(request)
    assert seen==[BIST50] and not request.output.exists()


def test_data_import_commands_pass_fifty_members_without_database_writes(tmp_path,monkeypatch):
    from scripts import import_datastore as market,import_kap_dataset as financial
    captured=[]
    dataset=SimpleNamespace(monthly_valuations=(),daily_prices=(),manifest={'sources':[]},write=lambda path:path)
    monkeypatch.setattr(market,'import_datastore_sources',lambda **kw:captured.append(kw) or dataset)
    monkeypatch.setattr(sys,'argv',['import_datastore','--prices',str(tmp_path/'source.csv'),
        '--output',str(tmp_path/'staged'),'--universe',BIST50])
    market.main()
    assert len(captured[-1]['company_codes'])==50 and 'ARCLK' in captured[-1]['company_codes']
    def importer(path,**kw):
        captured.append(kw)
        return SimpleNamespace(companies_upserted=0,sector_history_upserted=0,reports_upserted=0,items_replaced=0)
    monkeypatch.setattr(financial,'import_kap_dataset',importer)
    monkeypatch.setattr(sys,'argv',['import_kap_dataset',str(tmp_path/'kap'),'--universe',BIST50])
    financial.main()
    assert captured[-1]['sector_catalog'].universe_id==BIST50
    assert len(captured[-1]['selected_company_codes'])==50


def test_portfolio_and_comparison_commands_propagate_universe(tmp_path,monkeypatch):
    from scripts import run_portfolio,compare_strategies
    captured=[]
    monkeypatch.setattr(run_portfolio,'run_portfolio_analysis',lambda request,**kw:captured.append(request))
    monkeypatch.setattr(compare_strategies,'compare_strategy_runs',lambda request,**kw:captured.append(request))
    args=SimpleNamespace(output=tmp_path/'result',run_settings=BIST50_SETTINGS,universe=BIST50)
    run_portfolio.run(args);compare_strategies.compare(args)
    assert len(captured)==2 and all(r.run_settings.universe_id==BIST50 for r in captured)
    assert all(r.strategy==BIST50_STRATEGY for r in captured if hasattr(r,'strategy'))


def test_selected_import_rejects_foreign_catalog_members_before_sql(tmp_path,monkeypatch):
    from src.services import import_financial_reports as service
    monkeypatch.setattr(service,'load_company_rows',lambda path:[{'ticker':'ARCLK'}])
    monkeypatch.setattr(service,'load_financial_reports',lambda path:())
    factory=MagicMock()
    with pytest.raises(ValueError,match='differs'):
        service.import_kap_dataset(tmp_path,session_factory=factory,sector_catalog=load_sector_catalog(),
            selected_company_codes=('ARCLK',))
    factory.begin.assert_not_called()


def registry_file(tmp_path, *, status='active', code='DEMO'):
    text = DEFAULT_COMPANY_REGISTRY_PATH.read_text(encoding='utf-8')
    text += ('\n[[companies]]\ncompany_code = '+json.dumps(code)+'\ncompany_name = "Synthetic test company"\n'
             'status = '+json.dumps(status)+'\nsource_name = "TEST FIXTURE"\nsource_url = "https://example.test/source"\n')
    path = tmp_path/'registry.toml'
    path.write_text(text, encoding='utf-8')
    return path


def history_file(tmp_path, *, sector='bank', code='DEMO', changes=()):
    rows = read_csv(DEFAULT_COMPANY_SECTORS_PATH)
    row = dict(rows[0], company_code=code, company_name='Synthetic test company', sector_group=sector,
               subsector='test', valid_from='2025-10-23', valid_to='', classification_method='test',
               source_name='TEST', source_url='https://example.test/source')
    rows.extend(changes or (row,))
    path = tmp_path/'history.csv'
    write_csv(path, rows)
    return path


def test_default_membership_and_sources_are_explicit_and_immutable_in_memory():
    registry = load_company_registry()
    sectors = load_sector_catalog()
    assert len(sectors.company_codes) == 30
    assert set(sectors.company_codes) <= set(registry.companies)
    assert sectors.company_codes == registry.universe().company_codes
    assert registry.universe().snapshot_date == date(2025, 10, 23)
    assert sectors.universe_id == 'bist30_2025_10_23'
    with pytest.raises(TypeError):
        registry.companies['EXTRA'] = registry.company('AEFES')


@pytest.mark.parametrize('status', ['active', 'pending_review'])
def test_registration_alone_never_expands_selection_or_changes_projection(tmp_path, status):
    path = registry_file(tmp_path, status=status)
    before = load_sector_catalog()
    after = load_sector_catalog(company_registry_path=path)
    assert len(after.company_registry.companies) == len(before.company_registry.companies) + 1
    assert after.company_codes == before.company_codes
    assert after.selection_registry_sha256 == before.selection_registry_sha256
    assert after.company_registry.source_sha256 != before.company_registry.source_sha256
    for code in after.company_codes:
        assert after.profile_for_company(code, DAY) == before.profile_for_company(code, DAY)


def test_reviewed_extra_history_is_opt_in_and_financial_rules_remain_sector_specific(tmp_path):
    registry = registry_file(tmp_path)
    history = history_file(tmp_path)
    default = load_sector_catalog(company_registry_path=registry, company_sectors_path=history)
    assert len(default.company_codes) == 30 and 'DEMO' not in default.company_codes
    explicit = load_sector_catalog(company_registry_path=registry, company_sectors_path=history,
                                   company_codes=('demo',))
    assert explicit.company_codes == ('DEMO',)
    assert explicit.profile_for_company('DEMO', DAY).code == 'bank'
    assert explicit.ratio_applicability('DEMO', 'CURRENT_RATIO', DAY).status == RatioStatus.NOT_APPLICABLE
    assert explicit.ratio_applicability('DEMO', 'PRICE_TO_BOOK', DAY).applicable


def test_pending_unknown_or_unclassified_company_is_never_guessed(tmp_path):
    for status, expected in [('pending_review', 'pending review'), ('active', 'needs reviewed sector history')]:
        registry = registry_file(tmp_path, status=status)
        with pytest.raises(ValueError, match=expected):
            load_sector_catalog(company_registry_path=registry, company_codes=('DEMO',))
    with pytest.raises(CompanyRegistryValidationError, match='not registered'):
        load_sector_catalog(company_codes=('UNKNOWN',))
    with pytest.raises(ValueError, match='unique'):
        load_sector_catalog(company_codes=('AEFES', 'aefes'))


def test_shared_extension_preserves_legacy_snapshot_and_selection_fingerprints(tmp_path):
    from src.services.strategy_experiments import load_saved_batches
    from tests.test_strategy_experiments import snapshot_fixture
    snapshot, _, _ = snapshot_fixture(tmp_path)
    registry = registry_file(tmp_path)
    full = read_csv(history_file(tmp_path))
    extension = tmp_path/'extensions.csv'
    write_csv(extension, [full[-1]])
    before = load_sector_catalog()
    after = load_sector_catalog(company_registry_path=registry, additional_company_sectors_path=extension)
    assert after.company_codes == before.company_codes
    assert after.selection_registry_sha256 == before.selection_registry_sha256
    assert after.selection_sector_history_sha256 == before.selection_sector_history_sha256
    assert load_saved_batches(snapshot, sector_catalog=after)
    # New snapshots use selected-company fingerprints too, so unrelated rows stay harmless.
    manifest_path = snapshot/'input_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    manifest.update(selection_registry_sha256=before.selection_registry_sha256,
                    selection_sector_history_sha256=before.selection_sector_history_sha256)
    manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    assert load_saved_batches(snapshot, sector_catalog=after)
    selected = load_sector_catalog(company_registry_path=registry, additional_company_sectors_path=extension,
                                    company_codes=('DEMO',))
    assert selected.profile_for_company('DEMO', DAY).code == 'bank'


def test_extension_cannot_override_fixed_company_even_with_nonoverlapping_dates(tmp_path):
    extra = tmp_path/'extra.csv'
    write_csv(extra, [dict(read_csv(DEFAULT_COMPANY_SECTORS_PATH)[0], valid_from='2030-01-01')])
    with pytest.raises(SectorCatalogValidationError, match='must not override'):
        load_sector_catalog(additional_company_sectors_path=extra)


def test_profile_selection_keeps_date_boundaries_and_no_earlier_fallback(tmp_path):
    registry = registry_file(tmp_path)
    sample = dict(read_csv(DEFAULT_COMPANY_SECTORS_PATH)[0], company_code='DEMO', company_name='Test',
                  sector_group='bank', valid_from='2025-10-23', valid_to='2026-01-01')
    history = history_file(tmp_path, changes=(sample, dict(sample, sector_group='holding', valid_from='2026-01-01', valid_to='')))
    sectors = load_sector_catalog(company_registry_path=registry, company_sectors_path=history, company_codes=('DEMO',))
    assert sectors.profile_for_company('DEMO', date(2025, 12, 31)).code == 'bank'
    assert sectors.profile_for_company('DEMO', date(2026, 1, 1)).code == 'holding'
    with pytest.raises(KeyError, match='geçerli sektör'):
        sectors.profile_for_company('DEMO', date(2025, 10, 22))


def test_extra_universe_is_explicit_and_does_not_replace_default(tmp_path):
    registry = registry_file(tmp_path)
    registry.write_text(registry.read_text(encoding='utf-8')+'''
[universes.demo_pool]
name = "Explicit test pool"
kind = "fixed_snapshot"
snapshot_date = "2025-10-23"
expected_company_count = 2
company_codes = ["DEMO", "AEFES"]
source_name = "TEST"
source_url = "https://example.test/universe"
''', encoding='utf-8')
    history = history_file(tmp_path)
    kwargs = dict(company_registry_path=registry, company_sectors_path=history)
    assert len(load_sector_catalog(**kwargs).company_codes) == 30
    assert load_sector_catalog(**kwargs, universe_id='demo_pool').company_codes == ('AEFES', 'DEMO')
    with pytest.raises(ValueError, match='not both'):
        load_sector_catalog(**kwargs, universe_id='demo_pool', company_codes=('DEMO',))


@pytest.mark.parametrize('old,new', [
    ('status = "active"', 'status = "unknown"'),
    ('expected_company_count = 30', 'expected_company_count = 29'),
    ('schema_version = 1', 'schema_version = true'),
    ('default_universe = "bist30_2025_10_23"', 'default_universe = "missing"'),
    ('company_code = "DEMO"', 'company_code = "aefes"'),
    ('source_url = "https://example.test/source"', 'source_url = "javascript:bad"'),
    ('kind = "fixed_snapshot"', 'kind = "all_registered"'),
])
def test_malformed_registry_cannot_enter_profile_selection(tmp_path, old, new):
    path = registry_file(tmp_path)
    path.write_text(path.read_text(encoding='utf-8').replace(old, new, 1), encoding='utf-8')
    with pytest.raises(ValueError):
        load_company_registry(path)


@pytest.mark.parametrize('changes', ['unregistered', 'unknown_sector', 'overlap'])
def test_invalid_history_is_not_silently_accepted(tmp_path, changes):
    registry = registry_file(tmp_path)
    history = history_file(tmp_path, sector='bank' if changes != 'unknown_sector' else 'invented')
    rows = read_csv(history)
    if changes == 'unregistered':
        rows[-1]['company_code'] = 'OTHER'
    elif changes == 'overlap':
        rows.append(dict(rows[-1], valid_from='2026-01-01'))
    write_csv(history, rows)
    with pytest.raises(SectorCatalogValidationError):
        load_sector_catalog(company_registry_path=registry, company_sectors_path=history)


@pytest.mark.parametrize('include_consolidated', [False, True])
def test_onboarded_company_uses_actual_report_scope_and_existing_ratio_engine(tmp_path, include_consolidated):
    sectors = load_sector_catalog(company_registry_path=registry_file(tmp_path),
        company_sectors_path=history_file(tmp_path, sector='non_financial'), company_codes=('DEMO',))
    solo = make_report(company_code='DEMO', period='H1', period_end=date(2026,6,30),
                       available_at=datetime(2026,8,1,tzinfo=timezone.utc), is_consolidated=False,
                       values={'TOTAL_CURRENT_ASSETS': 200, 'TOTAL_CURRENT_LIABILITIES': 100})
    reports = (solo, replace(solo, is_consolidated=True, source_report_id='CONSOLIDATED')) if include_consolidated else (solo,)
    result = calculate_raw_ratio_universe(reports, as_of=STAMP, sector_catalog=sectors)
    assert result.company_codes == ('DEMO',) and len(result.results) == 13
    current = next(r for r in result.results if r.ratio_code == 'CURRENT_RATIO')
    assert current.is_calculated and current.value == 2
    assert current.is_consolidated is include_consolidated
    assert len(load_sector_catalog().company_codes) == 30


def test_read_only_validation_and_help_never_import_database_or_overwrite(tmp_path):
    output = tmp_path/'profiles.csv'
    program = ("import runpy,sys;sys.argv=['import_company_sectors','--validate-only','--output',sys.argv[1]];"
               "runpy.run_module('scripts.import_company_sectors',run_name='__main__');"
               "assert 'src.database' not in sys.modules")
    result = subprocess.run([sys.executable, '-c', program, str(output)], cwd=ROOT, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert len(read_csv(output)) == 30
    before = digest(output)
    second = subprocess.run([sys.executable, '-c', program, str(output)], cwd=ROOT, capture_output=True, timeout=30)
    assert second.returncode != 0 and digest(output) == before
    help_result = subprocess.run([sys.executable, '-m', 'scripts.import_company_sectors', '--registry', 'missing', '--help'],
                                 cwd=ROOT, capture_output=True, timeout=30)
    assert help_result.returncode == 0


def test_research_source_manifest_hashes_are_callable_and_include_selection_fingerprint(tmp_path, monkeypatch):
    # Regression: the strategy hash string used to shadow the file digest helper.
    from scripts import build_research_scores as command
    from tests.test_strategy_experiments import batch, STAMP as cutoff
    from src.services.research_scoring import DEFAULT_STRATEGY
    source = batch(load_sector_catalog().company_codes)
    result = SimpleNamespace(batch=source.batch, context=source.context, mode='research', comparisons=(), metric_inputs=(),
                             write=lambda p:p.mkdir(parents=True))
    data = SimpleNamespace(reports=(), valuations=(), prices=(), mapping_sha256='fixture')
    session = MagicMock()
    monkeypatch.setattr(command, 'get_session_factory', lambda: session)
    monkeypatch.setattr(command, 'load_database_ratio_inputs', lambda *a,**k:data)
    monkeypatch.setattr(command, 'calculate_database_ratios', lambda **k:result)
    from src.run_settings import load_run_settings
    settings=load_run_settings()
    monkeypatch.setattr(type(settings), 'cutoffs', lambda self:(cutoff,))
    output = tmp_path/'scores'
    monkeypatch.setattr(sys, 'argv', ['build_research_scores', '--output', str(output), '--input-source', 'database'])
    command.main()
    manifest = json.loads((output/'input_manifest.json').read_text(encoding='utf-8'))
    assert manifest['selection_registry_sha256'] == load_sector_catalog().selection_registry_sha256
    assert manifest['selection_sector_history_sha256'] == load_sector_catalog().selection_sector_history_sha256
    assert manifest['scoring_strategy_sha256'] == digest(DEFAULT_STRATEGY)
    assert manifest['sector_history_sha256'] == digest(DEFAULT_COMPANY_SECTORS_PATH)

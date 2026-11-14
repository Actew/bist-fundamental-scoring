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
    result = SimpleNamespace(batch=source.batch, context=source.context, mode='research', comparisons=(),
                             write=lambda p:p.mkdir(parents=True))
    data = SimpleNamespace(reports=(), valuations=(), prices=(), mapping_sha256='fixture')
    session = MagicMock()
    monkeypatch.setattr(command, 'SessionLocal', session)
    monkeypatch.setattr(command, 'load_database_ratio_inputs', lambda *a,**k:data)
    monkeypatch.setattr(command, 'calculate_database_ratios', lambda **k:result)
    monkeypatch.setattr(command, 'monthly_cutoffs', lambda:(cutoff,))
    output = tmp_path/'scores'
    monkeypatch.setattr(sys, 'argv', ['build_research_scores', '--output', str(output)])
    command.main()
    manifest = json.loads((output/'input_manifest.json').read_text(encoding='utf-8'))
    assert manifest['selection_registry_sha256'] == load_sector_catalog().selection_registry_sha256
    assert manifest['selection_sector_history_sha256'] == load_sector_catalog().selection_sector_history_sha256
    assert manifest['scoring_strategy_sha256'] == digest(DEFAULT_STRATEGY)
    assert manifest['sector_history_sha256'] == digest(DEFAULT_COMPANY_SECTORS_PATH)

"""Run-profile precedence, legacy entry points and shared export behavior."""
import argparse
import ast
import csv
from datetime import date
from decimal import Decimal
import io
from pathlib import Path
import subprocess
import sys

import pytest

from src.file_io import read_csv,write_csv,digest
from src.market_sessions import expected_sessions,monthly_cutoffs
from src.run_settings import DEFAULT_RUN_SETTINGS,ROOT,load_run_settings,portfolio_settings_from_args


def profile(tmp_path,old=None,new=None):
    text=DEFAULT_RUN_SETTINGS.read_text(encoding='utf-8')
    if old is not None:
        assert old in text
        text=text.replace(old,new)
    path=tmp_path/'run.toml';path.write_text(text,encoding='utf-8')
    return path


def test_csv_bytes_preserve_decimal_precision_column_order_and_turkish_multiline(tmp_path):
    rows=[dict(company='ŞİRKET',amount=Decimal('0.199451700'),note='ilk satır\r\nikinci, satır')]
    path=tmp_path/'data.csv';write_csv(path,rows)
    expected=io.StringIO(newline='');writer=csv.DictWriter(expected,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows)
    assert path.read_bytes()==b'\xef\xbb\xbf'+expected.getvalue().encode('utf-8')
    assert read_csv(path)==[dict(company='ŞİRKET',amount='0.199451700',note='ilk satır\r\nikinci, satır')]


def test_csv_empty_schema_and_explicit_field_order_remain_supported(tmp_path):
    empty=tmp_path/'empty.csv';write_csv(empty,[],fallback_fields=['company','amount'])
    assert empty.read_text(encoding='utf-8-sig')=='company,amount\n'
    path=tmp_path/'ordered.csv';write_csv(path,[dict(a=1,b=2)],['b','a'])
    assert path.read_text(encoding='utf-8-sig')=='b,a\n2,1\n'


def test_legacy_io_and_calendar_names_share_the_application_implementations():
    from scripts import run_portfolio,audit_market_data,build_research_scores,build_financial_scores
    from src.services import strategy_experiments
    assert run_portfolio.read_csv is strategy_experiments.read_csv is read_csv
    assert run_portfolio.digest is strategy_experiments.digest is digest
    assert build_research_scores.write is build_financial_scores.write is write_csv
    assert audit_market_data.expected_sessions is expected_sessions
    assert build_research_scores.monthly_cutoffs is build_financial_scores.monthly_cutoffs is monthly_cutoffs


def test_default_run_profile_preserves_existing_paths_dates_and_costs():
    settings=load_run_settings()
    assert settings.path('dataset')==ROOT/'data/datastore_identity_complete_20261108'
    assert settings.path('scores')==ROOT/'outputs/research_month_end_scores_20261121'
    assert settings.selection_rule=='month_end' and len(settings.cutoffs())==12
    assert (settings.start,settings.end)==(date(2025,10,23),date(2026,10,23))
    assert settings.portfolio.initial_cash==Decimal(1000000)
    assert settings.portfolio.commission_bps==settings.portfolio.slippage_bps==0
    assert len(expected_sessions(settings.start,settings.end))==252
    assert settings.additional_kap_datasets==()


def test_additional_financial_paths_are_explicit_and_project_anchored(tmp_path):
    path=profile(tmp_path)
    path.write_text(path.read_text()+ '\n[financial_sources]\nkap_datasets = ["outputs/extra_kap"]\n',encoding='utf-8')
    settings=load_run_settings(path)
    assert settings.additional_kap_datasets==(ROOT/'outputs/extra_kap',)
    path.write_text(path.read_text().replace('["outputs/extra_kap"]','["outputs/extra_kap","outputs/extra_kap"]'),encoding='utf-8')
    with pytest.raises(ValueError,match='Duplicate'):load_run_settings(path)


def test_relative_paths_are_project_anchored_even_when_profile_and_cwd_are_elsewhere(tmp_path,monkeypatch):
    path=profile(tmp_path)
    monkeypatch.chdir(tmp_path)
    settings=load_run_settings(path)
    assert settings.path('dataset')==ROOT/'data/datastore_identity_complete_20261108'
    overridden=load_run_settings(path,root=tmp_path)
    assert overridden.path('dataset')==tmp_path/'data/datastore_identity_complete_20261108'


@pytest.mark.parametrize('old,new',[
    ('schema_version = 1','schema_version = 2'),
    ('start = "2025-10-23"','start = "2026-10-24"'),
    ('end = "2026-10-23"','end = "2027-10-23"'),
    ('lot_size = "1"','lot_size = "0"'),
    ('commission_bps = "0"','commission_bps = "-1"'),
    ('commission_bps = "0"','commission_bps = "NaN"'),
    ('commission_bps = "0"','commission_bps = true'),
    ('initial_cash = "1000000"','initial_cash = "wrong"'),
    ('scores = "outputs/research_month_end_scores_20261121"','scores = ""'),
    ('scores = "outputs/research_month_end_scores_20261121"','typo_scores = "outputs/research_month_end_scores_20261121"'),
])
def test_invalid_profile_cannot_change_source_gates_or_cost_rules(tmp_path,old,new):
    with pytest.raises(ValueError):load_run_settings(profile(tmp_path,old,new))


def test_profile_period_must_match_the_reviewed_dataset():
    settings=load_run_settings()
    settings.require_dataset_period(dict(price_start='2025-10-23',price_end='2026-10-23'))
    with pytest.raises(ValueError,match='period'):
        settings.require_dataset_period(dict(price_start='2025-10-24',price_end='2026-10-23'))


def test_explicit_zero_cli_cost_overrides_a_nonzero_configured_default(tmp_path):
    settings=load_run_settings(profile(tmp_path,'commission_bps = "0"','commission_bps = "10"'))
    assert portfolio_settings_from_args(argparse.Namespace(),settings.portfolio).commission_bps==10
    changed=portfolio_settings_from_args(argparse.Namespace(commission_bps=Decimal(0)),settings.portfolio)
    assert changed.commission_bps==0 and changed.initial_cash==1000000


def test_command_override_precedence_and_configured_variants(tmp_path,monkeypatch):
    from scripts import run_portfolio,compare_strategies
    configured=load_run_settings(profile(tmp_path,'commission_bps = "0"','commission_bps = "10"'))
    seen=[]
    def capture(request,quiet=False):
        seen.append(request);return {'status':'COMPLETE'}
    monkeypatch.setattr(run_portfolio,'run_portfolio_analysis',capture)
    run_portfolio.run(argparse.Namespace(output=tmp_path/'result',run_settings=configured,
        dataset=tmp_path/'override',commission_bps=Decimal(0)),quiet=True)
    assert seen[0].dataset==tmp_path/'override' and seen[0].scores==configured.path('scores')
    assert seen[0].commission_bps==0
    monkeypatch.setattr(compare_strategies,'compare_strategy_runs',lambda request,**kw:seen.append(request))
    args=argparse.Namespace(output=tmp_path/'comparison',run_settings=configured)
    compare_strategies.compare(args)
    assert seen[-1].strategies==configured.variants and seen[-1].commission_bps==10
    args.strategies=[];compare_strategies.compare(args)
    assert seen[-1].strategies==()  # Explicit baseline-only remains different from omitted flag.


@pytest.mark.parametrize('module',['scripts.run_portfolio','scripts.compare_strategies','scripts.audit_market_data',
    'scripts.build_research_scores','scripts.build_financial_scores','scripts.calculate_raw_ratios',
    'scripts.calculate_database_ratios'])
def test_active_help_needs_neither_database_nor_a_valid_source_profile(module):
    code=("import os,dotenv,runpy,sys; dotenv.load_dotenv=lambda *a,**k:False; "
          "os.environ.pop('DATABASE_URL',None); "
          f"sys.argv=['{module}','--run-settings','missing.toml','--help']; "
          f"runpy.run_module('{module}',run_name='__main__')")
    result=subprocess.run([sys.executable,'-c',code],cwd=ROOT,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr.decode(errors='replace')
    assert b'usage:' in result.stdout.lower()


def test_application_services_do_not_load_command_packages_or_database_configuration():
    code=("import os,dotenv,sys; dotenv.load_dotenv=lambda *a,**k:False; "
          "os.environ.pop('DATABASE_URL',None); "
          "import src.services.portfolio_runs,src.services.strategy_experiments,src.services.market_audit; "
          "assert not any(m=='scripts' or m.startswith('scripts.') for m in sys.modules); "
          "assert 'src.database' not in sys.modules")
    result=subprocess.run([sys.executable,'-c',code],cwd=ROOT,capture_output=True,timeout=30)
    assert result.returncode==0,result.stderr.decode(errors='replace')


def test_extracted_services_and_active_commands_have_no_command_to_command_imports():
    paths=['src/services/portfolio_runs.py','src/services/market_audit.py','src/services/strategy_experiments.py',
           'scripts/run_portfolio.py','scripts/compare_strategies.py','scripts/audit_market_data.py']
    for name in paths:
        tree=ast.parse((ROOT/name).read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):assert not (node.module or '').startswith('scripts'),name
            if isinstance(node,ast.Import):assert all(not alias.name.startswith('scripts') for alias in node.names),name



def test_source_paths_are_separate_from_run_outputs(tmp_path, monkeypatch):
    from src import file_io
    config = tmp_path / 'paths.toml'
    config.write_text('[storage.paths]\n"outputs/archive" = "data/archive"\n', encoding='utf-8')
    monkeypatch.setattr(file_io, 'DATA_CONFIG', config)
    target = tmp_path / 'data/archive/manifest.csv'
    target.parent.mkdir(parents=True)
    target.write_bytes(b'company,value\r\nASTOR,1\r\n')
    old = tmp_path / 'outputs/archive/manifest.csv'
    old.parent.mkdir(parents=True)
    old.write_bytes(b'company,value\r\nASTOR,999\r\n')
    assert file_io.data_path(old) == old  # An unrelated absolute project is not redirected.
    assert file_io.data_path(old, root=tmp_path) == target
    assert file_io.data_path('outputs/archive/manifest.csv', root=tmp_path) == target
    assert file_io.data_path(target, root=tmp_path) == target
    assert file_io.data_path('outputs/scores/result.csv', root=tmp_path) == tmp_path / 'outputs/scores/result.csv'
    monkeypatch.setattr(file_io, 'PROJECT_ROOT', tmp_path)
    assert file_io.read_csv(old) == [{'company': 'ASTOR', 'value': '1'}]
    assert file_io.digest(old) == file_io.digest(target)
    target.unlink()
    with pytest.raises(FileNotFoundError):
        file_io.read_csv(old)  # Never silently reuse an old copy after a missing archive.


@pytest.mark.parametrize('source,target', [
    ('outputs/archive', '../data/archive'),
    ('outputs/archive', 'outputs/archive'),
    ('outputs/../archive', 'data/archive'),
    ('src/app.py', 'data/archive'),
    ('outputs/archive', ''),
])
def test_source_path_mappings_reject_invalid_locations(tmp_path, monkeypatch, source, target):
    from src import file_io
    import json
    config = tmp_path / 'paths.toml'
    config.write_text('[storage.paths]\n' + json.dumps(source) + ' = ' + json.dumps(target), encoding='utf-8')
    monkeypatch.setattr(file_io, 'DATA_CONFIG', config)
    with pytest.raises(ValueError):
        file_io.data_path('outputs/archive', root=tmp_path)


def test_legacy_archive_paths_are_explicit_and_complete():
    from src.file_io import data_path, DATA_CONFIG
    import tomllib
    paths = tomllib.loads(DATA_CONFIG.read_text(encoding='utf-8'))['storage']['paths']
    for old, new in paths.items():
        assert data_path(old, root=ROOT) == ROOT / new
        assert data_path(ROOT / old) == ROOT / new
    assert data_path(ROOT / 'outputs/new_run') == ROOT / 'outputs/new_run'

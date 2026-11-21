"""Preserve supported commands and verify approved command retirement."""
import importlib
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
RETIRED = (
    'inspect_fx_ttm_sources', 'inspect_cash_flow_fx', 'audit_fx_ttm_review',
    'audit_cash_fx_review', 'plan_ttm_sources', 'plan_average_balance_sources',
    'plan_october_2025_sources', 'audit_borrowing_notes', 'audit_klgyo_borrowings',
    'audit_score_sensitivity', 'audit_materiality_impact', 'compare_balance_review',
    'collect_peer_financials', 'collect_ttm_sources', 'collect_fx_cash_support',
    'review_peer_sources', 'collect_capital_scope', 'archive_capital_support',
    'reconcile_kap_capital_evidence', 'review_capital_discrepancies', 'audit_capital_scope',
    'audit_financial_inputs',
)


@pytest.mark.parametrize('name', RETIRED)
def test_approved_wrappers_are_removed_and_not_loadable(name):
    assert not (ROOT/'scripts/research'/f'{name}.py').exists()
    assert importlib.util.find_spec(f'scripts.{name}') is None
    assert importlib.util.find_spec(f'scripts.research.{name}') is None


@pytest.mark.parametrize('command', [
    ['scripts.research.fx_tools', '--help'],
    ['scripts.research.source_plans', '--help'],
    ['scripts.research.borrowing_audits', '--help'],
    ['scripts.research.borrowing_audits', 'audit-all', '--help'],
])
def test_shared_commands_start_in_a_fresh_process(command):
    result = subprocess.run([sys.executable, '-m', *command], cwd=ROOT,
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert b'usage:' in result.stdout.lower()


def test_every_research_command_remains_discoverable_under_legacy_name():
    for path in (ROOT/'scripts/research').glob('*.py'):
        if path.stem == '__init__':
            continue
        legacy = importlib.util.find_spec(f'scripts.{path.stem}')
        current = importlib.util.find_spec(f'scripts.research.{path.stem}')
        assert legacy is not None and current is not None
        assert Path(legacy.origin).resolve() == Path(current.origin).resolve() == path.resolve()


@pytest.mark.parametrize('name', ['audit_ttm_measurement',
                                 'review_equity_tables', 'analyze_score_sensitivity'])
def test_moved_command_keeps_the_project_root(name):
    assert importlib.import_module(f'scripts.{name}').ROOT == ROOT


def test_old_sensitivity_manifest_can_locate_moved_code_without_rewriting_evidence():
    from scripts.research.analyze_score_sensitivity import recorded_input_path
    assert recorded_input_path(ROOT, 'scripts/analyze_score_sensitivity.py') == (
        ROOT/'scripts/research/analyze_score_sensitivity.py')
    assert recorded_input_path(ROOT, 'config/scoring_strategy.toml') == (
        ROOT/'config/scoring_strategy.toml')


@pytest.mark.parametrize('name', ['scripts.import_datastore', 'scripts.build_financial_scores',
    'scripts.calculate_database_ratios', 'scripts.collect_financial_notes',
    'scripts.research.collect_financial_notes', 'scripts.research.analyze_score_sensitivity'])
def test_cli_help_still_runs_from_project_root(name):
    result = subprocess.run([sys.executable, '-m', name, '--help'], cwd=ROOT,
                            capture_output=True, timeout=30)
    assert result.returncode == 0, result.stderr.decode(errors='replace')
    assert b'usage:' in result.stdout.lower()

import pytest

from src.cli import run_main


def fail_with(error):
    def main():
        raise error
    return main


@pytest.mark.parametrize('error', [ValueError('bad cost'), FileExistsError('output exists')])
def test_user_error_prints_short_message_and_exits_2(error, capsys, monkeypatch):
    monkeypatch.delenv('BIST_DEBUG', raising=False)
    with pytest.raises(SystemExit) as exit_info:
        run_main(fail_with(error))
    assert exit_info.value.code == 2
    stderr = capsys.readouterr().err
    assert f'error: {error}' in stderr and 'Traceback' not in stderr


def test_debug_env_shows_original_exception(monkeypatch):
    monkeypatch.setenv('BIST_DEBUG', '1')
    with pytest.raises(ValueError, match='bad cost'):
        run_main(fail_with(ValueError('bad cost')))


def test_unexpected_errors_keep_traceback(monkeypatch):
    monkeypatch.delenv('BIST_DEBUG', raising=False)
    with pytest.raises(KeyError):
        run_main(fail_with(KeyError('bug')))


def test_success_returns_normally():
    calls = []
    run_main(lambda: calls.append(True))
    assert calls == [True]


def test_parse_no_arguments_supports_help(capsys):
    from src.cli import parse_no_arguments
    with pytest.raises(SystemExit) as exit_info:
        parse_no_arguments('Audit something.', ['--help'])
    assert exit_info.value.code == 0
    assert 'Audit something.' in capsys.readouterr().out


def test_parse_no_arguments_rejects_unknown_options():
    from src.cli import parse_no_arguments
    with pytest.raises(SystemExit) as exit_info:
        parse_no_arguments('Audit something.', ['--output', 'x'])
    assert exit_info.value.code == 2


def test_parse_no_arguments_accepts_no_options():
    from src.cli import parse_no_arguments
    parse_no_arguments('Audit something.', [])


def test_display_path_hides_home_directory(tmp_path):
    from src.file_io import PROJECT_ROOT, display_path
    assert display_path(PROJECT_ROOT / 'outputs' / 'scores') == 'outputs/scores'
    assert display_path(tmp_path / 'outside' / 'scores') == 'scores'

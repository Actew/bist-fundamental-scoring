import asyncio
from datetime import date
from urllib.request import urlopen
from urllib.error import HTTPError

import pytest

from scripts.fetch_benchmark import planned_files
from src.providers.forinvest_mcp import (LocalCallback, MemoryTokenStorage, forinvest_client,
                                         month_windows, parse_callback_target)


def test_month_windows_split_on_calendar_months():
    assert month_windows(date(2025, 10, 23), date(2025, 12, 5)) == [
        (date(2025, 10, 23), date(2025, 10, 31)),
        (date(2025, 11, 1), date(2025, 11, 30)),
        (date(2025, 12, 1), date(2025, 12, 5))]
    assert len(month_windows(date(2025, 10, 23), date(2026, 10, 23))) == 13
    with pytest.raises(ValueError):
        month_windows(date(2025, 11, 1), date(2025, 10, 1))


def test_planned_files_are_one_per_month(tmp_path):
    plan = planned_files('XU100', date(2025, 10, 23), date(2025, 11, 10), tmp_path)
    assert [p.name for _, _, p in plan] == ['xu100_2025-10.json', 'xu100_2025-11.json']


def test_memory_storage_keeps_tokens_in_memory_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    storage = MemoryTokenStorage()

    async def scenario():
        assert await storage.get_tokens() is None
        await storage.set_tokens('token-object')
        await storage.set_client_info('client-object')
        return await storage.get_tokens(), await storage.get_client_info()

    assert asyncio.run(scenario()) == ('token-object', 'client-object')
    assert list(tmp_path.iterdir()) == []


def test_parse_callback_target():
    assert parse_callback_target('/callback?code=abc&state=xyz') == dict(code='abc', state='xyz', iss=None)
    with pytest.raises(ValueError, match='refused: access_denied'):
        parse_callback_target('/callback?error=access_denied')
    with pytest.raises(ValueError, match='no authorization code'):
        parse_callback_target('/callback?state=xyz')
    with pytest.raises(ValueError, match='path'):
        parse_callback_target('/other?code=abc')


def test_local_callback_receives_code_on_loopback():
    async def scenario():
        callback = await LocalCallback(timeout=5).start()
        try:
            assert callback.redirect_uri.startswith('http://127.0.0.1:')
            url = callback.redirect_uri + '?code=abc&state=xyz'
            body = await asyncio.to_thread(lambda: urlopen(url, timeout=5).read().decode())
            return body, await callback.wait()
        finally:
            await callback.close()

    body, result = asyncio.run(scenario())
    assert 'Sign-in complete' in body
    assert result == dict(code='abc', state='xyz', iss=None)


def test_local_callback_rejects_bad_requests_and_keeps_waiting():
    async def scenario():
        callback = await LocalCallback(timeout=0.5).start()
        try:
            def bad():
                with pytest.raises(HTTPError) as error:
                    urlopen(f'http://127.0.0.1:{callback.port}/elsewhere', timeout=5)
                return error.value.code
            status = await asyncio.to_thread(bad)
            with pytest.raises(asyncio.TimeoutError):
                await callback.wait()
            return status
        finally:
            await callback.close()

    assert asyncio.run(scenario()) == 400


def test_client_refuses_plain_http():
    async def scenario():
        async with forinvest_client(server_url='http://mcp.example.test/mcp'):
            pass

    with pytest.raises(ValueError, match='HTTPS'):
        asyncio.run(scenario())

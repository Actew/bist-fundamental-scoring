"""Connect to the ForInvest MCP server from this application (no Codex needed).

Flow: OAuth 2.0 authorization code + PKCE (S256) with dynamic client registration,
handled by the official `mcp` SDK. Your browser opens the ForInvest sign-in page;
you sign in there yourself. ForInvest redirects to a one-shot local listener on
127.0.0.1, which reads the code and closes.

Tokens and the registered client stay in memory only: nothing is written to disk,
so every run asks you to sign in again. The `mcp` package is optional
(requirements-forinvest.txt) and is imported only when you connect.
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse
import webbrowser

FORINVEST_MCP_URL = 'https://mcp.forinvest.com/mcp'
CALLBACK_HOST = '127.0.0.1'
CALLBACK_PATH = '/callback'
CALLBACK_TIMEOUT_SECONDS = 300
_PAGE = ('<!doctype html><meta charset="utf-8"><title>BIST Scoring</title>'
         '<p>{}</p><p>You can close this tab.</p>')


class MemoryTokenStorage:
    """TokenStorage for the mcp SDK that never touches the disk."""

    def __init__(self):
        self._tokens = None
        self._client_info = None

    async def get_tokens(self):
        return self._tokens

    async def set_tokens(self, tokens):
        self._tokens = tokens

    async def get_client_info(self):
        return self._client_info

    async def set_client_info(self, client_info):
        self._client_info = client_info


def parse_callback_target(target):
    """Return {'code', 'state', 'iss'} from the redirect path, or raise ValueError."""
    parsed = urlparse(target)
    if parsed.path != CALLBACK_PATH:
        raise ValueError('Unexpected callback path')
    query = {key: values[0] for key, values in parse_qs(parsed.query).items()}
    if 'error' in query:
        raise ValueError(f"Authorization refused: {query['error']}")
    if not query.get('code'):
        raise ValueError('Callback has no authorization code')
    return dict(code=query['code'], state=query.get('state'), iss=query.get('iss'))


class LocalCallback:
    """One-shot HTTP listener on 127.0.0.1 that receives the OAuth redirect.

    Port 0 lets the OS pick a free port; read `redirect_uri` after `start()`.
    """

    def __init__(self, port=0, timeout=CALLBACK_TIMEOUT_SECONDS):
        self.port, self.timeout = port, timeout
        self._server = None
        self._result = None

    @property
    def redirect_uri(self):
        return f'http://{CALLBACK_HOST}:{self.port}{CALLBACK_PATH}'

    async def start(self):
        self._result = asyncio.get_running_loop().create_future()
        self._server = await asyncio.start_server(self._handle, CALLBACK_HOST, self.port)
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def close(self):
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _handle(self, reader, writer):
        try:
            line = (await asyncio.wait_for(reader.readline(), 10)).decode('latin-1')
            while (await asyncio.wait_for(reader.readline(), 10)).strip():
                pass  # ignore headers
            parts = line.split()
            if len(parts) < 2 or parts[0] != 'GET':
                raise ValueError('Expected GET')
            result = parse_callback_target(parts[1])
            status, message = '200 OK', 'Sign-in complete.'
            if not self._result.done():
                self._result.set_result(result)
        except (ValueError, asyncio.TimeoutError, UnicodeDecodeError) as error:
            status, message = '400 Bad Request', 'Sign-in failed.'
            if not self._result.done() and isinstance(error, ValueError) and 'refused' in str(error):
                self._result.set_exception(error)
        body = _PAGE.format(message).encode('utf-8')
        writer.write(f'HTTP/1.1 {status}\r\nContent-Type: text/html; charset=utf-8\r\n'
                     f'Content-Length: {len(body)}\r\nConnection: close\r\n\r\n'.encode('ascii') + body)
        await writer.drain()
        writer.close()

    async def wait(self):
        """Return the callback parameters as a dict, or raise TimeoutError."""
        return await asyncio.wait_for(self._result, self.timeout)


def month_windows(start, end):
    """Split [start, end] into calendar-month windows: one MCP call per window."""
    if not isinstance(start, date) or not isinstance(end, date) or end < start:
        raise ValueError('Explicit date range required')
    windows, current = [], start
    while current <= end:
        next_month = (current.replace(day=1) + timedelta(days=32)).replace(day=1)
        windows.append((current, min(end, next_month - timedelta(days=1))))
        current = next_month
    return windows


async def _open_browser(url):
    print('Opening the ForInvest sign-in page in your browser. Sign in there yourself.')
    if not webbrowser.open(url):
        print('Could not open a browser. Open this address manually:\n' + url)


@asynccontextmanager
async def forinvest_client(server_url=FORINVEST_MCP_URL, port=0, open_browser=_open_browser):
    """Yield an authenticated `mcp.Client` for ForInvest. Requires the `mcp` package."""
    if not server_url.startswith('https://'):
        raise ValueError('ForInvest MCP must be reached over HTTPS')
    try:
        import httpx2
        from mcp import Client
        from mcp.client.auth import OAuthClientProvider
        from mcp.client.streamable_http import streamable_http_client
        from mcp.shared.auth import AuthorizationCodeResult, OAuthClientMetadata
    except ImportError as error:
        raise ImportError('Install the optional client: pip install -r requirements-forinvest.txt') from error

    callback = await LocalCallback(port=port).start()
    try:
        async def wait_for_code():
            return AuthorizationCodeResult(**await callback.wait())

        metadata = OAuthClientMetadata(client_name='BIST Scoring (local research)',
                                       redirect_uris=[callback.redirect_uri],
                                       grant_types=['authorization_code', 'refresh_token'],
                                       response_types=['code'],
                                       token_endpoint_auth_method='none')
        auth = OAuthClientProvider(server_url=server_url, client_metadata=metadata,
                                   storage=MemoryTokenStorage(), redirect_handler=open_browser,
                                   callback_handler=wait_for_code)
        async with httpx2.AsyncClient(auth=auth, timeout=60) as http:
            async with Client(streamable_http_client(server_url, http_client=http)) as client:
                yield client
    finally:
        await callback.close()

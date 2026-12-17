import asyncio
import math
import socket
from collections.abc import AsyncIterator, Mapping
from contextlib import AsyncExitStack

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from freezegun.api import FrozenDateTimeFactory

import custom_components.vigicrues_component as component

from .support import Request, Response, Serve

# Captured before any test restricts sockets, as Home Assistant's test plugin does.
_real_connect = socket.socket.connect


@pytest.fixture(autouse=True)
def no_request_spacing(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Send the requests to the local server without spacing them out.

    Each setup sends requests in the background (stations, vigilance): spaced out,
    they would take seconds of each test, and never end at a frozen time (freezegun
    freezes the clock of the event loop too). Tests of the spacing set it again;
    tests marked `live` keep it, for the real service.
    """
    if request.node.get_closest_marker("live") is None:
        monkeypatch.setattr(component, "REQUEST_SPACING", 0.0)


@pytest.fixture
async def serve(
    monkeypatch: pytest.MonkeyPatch,
    # Home Assistant's test plugin blocks sockets; enabled, only to 127.0.0.1.
    socket_enabled: None,
) -> AsyncIterator[Serve]:
    async with AsyncExitStack() as stack:

        async def start(routes: Mapping[str, Response]) -> list[Request]:
            requests: list[Request] = []

            async def handler(request: web.Request) -> web.Response:
                requests.append(
                    Request(request.path_qs, request.headers.get("User-Agent", ""))
                )
                response = routes.get(request.path_qs, routes.get(request.path))
                if response is None:
                    return web.Response(status=404)
                headers = {"Content-Type": response.content_type}
                if response.location is not None:
                    headers["Location"] = response.location
                return web.Response(
                    status=response.status, body=response.body, headers=headers
                )

            app = web.Application()
            app.router.add_get("/{path:.*}", handler)
            server = TestServer(app)
            # No access log: it fails on the local time of freezegun (no UTC offset).
            await server.start_server(access_log=None)
            await stack.enter_async_context(server)
            monkeypatch.setattr(component, "VIGICRUES_URL", str(server.make_url("/")))
            return requests

        yield start


@pytest.fixture
async def freezer(freezer: FrozenDateTimeFactory) -> FrozenDateTimeFactory:
    """Freeze the time, as the fixture of pytest-freezer.

    The event loop of the tests runs in debug mode: it would log the steps during
    which a test moves the time as slow ones.
    """
    asyncio.get_running_loop().slow_callback_duration = math.inf
    return freezer


@pytest.fixture
def vigicrues_network(
    monkeypatch: pytest.MonkeyPatch,
    socket_enabled: None,
    disable_mock_zeroconf_resolver: None,
) -> None:
    """Let a test marked `live` reach the real Vigicrues service.

    Home Assistant's test plugin only allows connections to 127.0.0.1, and gives
    the HTTP sessions a DNS resolver created on another event loop.
    """
    monkeypatch.setattr(socket.socket, "connect", _real_connect)

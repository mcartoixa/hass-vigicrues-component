from collections.abc import AsyncIterator, Mapping
from contextlib import AsyncExitStack

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import custom_components.vigicrues_component as component

from .support import Request, Response, Serve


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
                return web.Response(
                    status=response.status,
                    body=response.body,
                    headers={"Content-Type": response.content_type},
                )

            app = web.Application()
            app.router.add_get("/{path:.*}", handler)
            server = await stack.enter_async_context(TestServer(app))
            monkeypatch.setattr(component, "VIGICRUES_URL", str(server.make_url("/")))
            return requests

        yield start

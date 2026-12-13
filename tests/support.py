"""Helpers for the tests: recorded Vigicrues responses, served by a local server."""

from collections.abc import Awaitable, Mapping
from pathlib import Path
from typing import NamedTuple, Protocol

RESPONSES_PATH = Path(__file__).parent / "responses"


def recorded(file: str) -> bytes:
    """Return the body of a recorded response."""
    return (RESPONSES_PATH / file).read_bytes()


class Response(NamedTuple):
    """Response of the local server."""

    status: int
    content_type: str
    body: bytes


class Request(NamedTuple):
    """Request received by the local server."""

    path_qs: str
    """Path and query string."""
    user_agent: str


class Serve(Protocol):
    """Start a local server in place of Vigicrues, answering with the given responses.

    `routes` maps request paths (e.g. `"/services/station.json"`), or paths with
    their query string (preferred when both match), to responses; the server answers
    other requests with HTTP 404.

    Returns the requests received by the server, as they come.
    """

    def __call__(self, routes: Mapping[str, Response]) -> Awaitable[list[Request]]: ...

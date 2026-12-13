"""Spacing of the requests to Vigicrues."""

import asyncio
from types import TracebackType
from typing import Self


class RequestThrottle:
    """Runs the requests to Vigicrues one at a time, spaced out.

    Each request waits for the previous one to end, then for the spacing to pass
    since that end:

        async with throttle:
            station = await client.get_station("O262002001")

    A method of the client may send several HTTP requests: they are not spaced out
    from each other.

    Args:
        spacing: Minimum time between the end of a request and the start of the
            next one, in seconds.
    """

    def __init__(self, spacing: float) -> None:
        self._spacing = spacing
        self._lock = asyncio.Lock()
        self._next_start: float | None = None

    async def __aenter__(self) -> Self:
        await self._lock.acquire()
        try:
            if self._next_start is not None:
                await asyncio.sleep(
                    self._next_start - asyncio.get_running_loop().time()
                )
        except BaseException:
            # Cancelled while waiting for its turn: lets the next request go.
            self._lock.release()
            raise
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._next_start = asyncio.get_running_loop().time() + self._spacing
        self._lock.release()

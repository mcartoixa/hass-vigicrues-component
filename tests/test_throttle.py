import asyncio
import time

import pytest

from custom_components.vigicrues_component.throttle import RequestThrottle

SPACING = 0.1
# asyncio runs a timer when it is due within the resolution of its clock.
CLOCK_RESOLUTION = time.get_clock_info("monotonic").resolution


def _now() -> float:
    return asyncio.get_running_loop().time()


async def _request(
    throttle: RequestThrottle, duration: float = 0.0
) -> tuple[float, float]:
    """Run a request through the throttle; return when it started and ended."""
    async with throttle:
        start = _now()
        await asyncio.sleep(duration)
        return start, _now()


async def test_throttle_starts_first_request_at_once() -> None:
    throttle = RequestThrottle(10.0)
    before = _now()

    start, _ = await _request(throttle)

    assert start - before < 1.0


async def test_throttle_spaces_out_next_request_from_end_of_previous() -> None:
    throttle = RequestThrottle(SPACING)
    _, end = await _request(throttle, 0.05)

    start, _ = await _request(throttle)

    assert start - end >= SPACING - CLOCK_RESOLUTION


async def test_throttle_runs_concurrent_requests_one_at_a_time() -> None:
    throttle = RequestThrottle(SPACING)

    first, second = await asyncio.gather(
        _request(throttle, 0.05), _request(throttle, 0.05)
    )

    assert second[0] - first[1] >= SPACING - CLOCK_RESOLUTION


async def test_throttle_spaces_out_request_after_failed_one() -> None:
    throttle = RequestThrottle(SPACING)
    with pytest.raises(RuntimeError):
        async with throttle:
            raise RuntimeError("Vigicrues is down")
    end = _now()

    start, _ = await _request(throttle)

    assert start - end >= SPACING - CLOCK_RESOLUTION


async def test_throttle_lets_next_request_go_when_spaced_out_one_is_cancelled() -> None:
    throttle = RequestThrottle(SPACING)
    _, end = await _request(throttle)
    cancelled = asyncio.create_task(_request(throttle))
    # Lets the request start waiting for the spacing to pass.
    await asyncio.sleep(0)
    cancelled.cancel()

    async with asyncio.timeout(1.0):
        start, _ = await _request(throttle)

    assert cancelled.cancelled()
    assert start - end >= SPACING - CLOCK_RESOLUTION

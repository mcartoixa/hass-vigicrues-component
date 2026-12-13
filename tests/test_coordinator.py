import logging
from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.vigicrues_component.const import (
    CONF_OBSERVATION_INTERVAL,
    DOMAIN,
)

from .support import (
    BRIMEUX,
    OBSERVATIONS_PATH,
    Request,
    Response,
    Serve,
    recorded,
    recorded_json,
    set_up_entry,
    station_subentry,
)

BRIMEUX_HEIGHT = "sensor.brimeux_canche_height"
BRIMEUX_OBSERVATIONS = OBSERVATIONS_PATH.format(code="E540031001")
UNKNOWN = station_subentry("X000000000", "Ancienne station (Rivière)")
UNKNOWN_ISSUE = "unknown_station_X000000000"


async def _move_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    # Coordinators refresh in background tasks.
    await hass.async_block_till_done(wait_background_tasks=True)


def _observation_requests(requests: list[Request]) -> int:
    return sum(request.path_qs == BRIMEUX_OBSERVATIONS for request in requests)


def _height_state(hass: HomeAssistant) -> str:
    state = hass.states.get(BRIMEUX_HEIGHT)
    assert state is not None
    return state.state


@pytest.mark.parametrize(
    ("options", "interval"),
    [
        pytest.param({}, timedelta(minutes=15), id="default"),
        pytest.param(
            {CONF_OBSERVATION_INTERVAL: 5.0}, timedelta(minutes=5), id="option"
        ),
    ],
)
async def test_observations_are_updated_at_interval(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    options: dict[str, float],
    interval: timedelta,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    requests = await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry], options)

    await _move_time(hass, freezer, interval - timedelta(minutes=1))
    assert _observation_requests(requests) == 1

    await _move_time(hass, freezer, timedelta(minutes=1))
    assert _observation_requests(requests) == 2


async def test_changed_interval_applies_to_observations(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    requests = await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry])
    result = await hass.config_entries.options.async_init(entry.entry_id)

    await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_OBSERVATION_INTERVAL: 30.0}
    )
    await hass.async_block_till_done()
    # The entry was reloaded: observations requested again.
    assert _observation_requests(requests) == 2

    await _move_time(hass, freezer, timedelta(minutes=29))
    assert _observation_requests(requests) == 2

    await _move_time(hass, freezer, timedelta(minutes=1))
    assert _observation_requests(requests) == 3


@pytest.mark.parametrize(
    ("response", "error"),
    [
        pytest.param(
            Response(429, "text/html", b""),
            "Too many requests for services/observations.json",
            id="rate_limit",
        ),
        pytest.param(
            Response(500, "text/html", recorded("station_unknown.html")),
            "HTTP status 500 for services/observations.json",
            id="outage",
        ),
    ],
)
async def test_sensor_is_unavailable_while_vigicrues_fails(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    response: Response,
    error: str,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    routes = dict(BRIMEUX.routes)
    await serve(routes)
    await set_up_entry(hass, [BRIMEUX.subentry])

    routes[BRIMEUX_OBSERVATIONS] = response
    await _move_time(hass, freezer, timedelta(minutes=15))
    assert _height_state(hass) == STATE_UNAVAILABLE
    assert [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and record.name.startswith("custom_components")
    ] == [
        (
            logging.ERROR,
            "Error fetching Vigicrues station E540031001 data: Could not get the"
            f" observations of station E540031001: {error}",
        )
    ]

    routes[BRIMEUX_OBSERVATIONS] = BRIMEUX.routes[BRIMEUX_OBSERVATIONS]
    await _move_time(hass, freezer, timedelta(minutes=15))
    assert _height_state(hass) == str(BRIMEUX.latest_height)


# Time goes on: the request of the second station waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_unknown_station_raises_issue_without_affecting_other_stations(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    await serve(
        BRIMEUX.routes
        | {
            OBSERVATIONS_PATH.format(code="X000000000"): recorded_json(
                "observations_unknown.json"
            )
        }
    )

    entry = await set_up_entry(hass, [UNKNOWN, BRIMEUX.subentry])

    assert entry.state is ConfigEntryState.LOADED
    assert _height_state(hass) == str(BRIMEUX.latest_height)
    state = hass.states.get("sensor.ancienne_station_riviere_height")
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
    issue = issue_registry.async_get_issue(DOMAIN, UNKNOWN_ISSUE)
    assert issue is not None
    assert issue.severity is ir.IssueSeverity.ERROR
    assert not issue.is_fixable
    assert issue.translation_key == "unknown_station"
    assert issue.translation_placeholders == {
        "station": "Ancienne station (Rivière)",
        "code": "X000000000",
    }


async def test_issue_is_removed_when_station_is_known_again(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    routes = BRIMEUX.routes | {
        BRIMEUX_OBSERVATIONS: recorded_json("observations_unknown.json")
    }
    await serve(routes)
    await set_up_entry(hass, [BRIMEUX.subentry])
    assert issue_registry.async_get_issue(DOMAIN, "unknown_station_E540031001")

    routes[BRIMEUX_OBSERVATIONS] = BRIMEUX.routes[BRIMEUX_OBSERVATIONS]
    await _move_time(hass, freezer, timedelta(minutes=15))

    assert issue_registry.async_get_issue(DOMAIN, "unknown_station_E540031001") is None
    assert _height_state(hass) == str(BRIMEUX.latest_height)


async def test_issue_is_removed_with_its_station(
    hass: HomeAssistant, serve: Serve, issue_registry: ir.IssueRegistry
) -> None:
    await serve(
        {
            OBSERVATIONS_PATH.format(code="X000000000"): recorded_json(
                "observations_unknown.json"
            )
        }
    )
    entry = await set_up_entry(hass, [UNKNOWN])

    hass.config_entries.async_remove_subentry(entry, next(iter(entry.subentries)))
    await hass.async_block_till_done()

    assert issue_registry.async_get_issue(DOMAIN, UNKNOWN_ISSUE) is None

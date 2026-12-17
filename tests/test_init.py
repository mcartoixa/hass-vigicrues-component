import importlib.metadata
import json
import logging
import time
from datetime import timedelta
from pathlib import Path

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import SERVER_SOFTWARE
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import async_fire_time_changed

import custom_components.vigicrues_component as component
from custom_components.vigicrues_component.const import DOMAIN

from .support import (
    BRIMEUX,
    OBSERVATIONS_PATH,
    VERDUN,
    Response,
    Serve,
    add_entry,
    maintenance_routes,
    observation_requests,
    recorded,
    set_up_entry,
)

# asyncio runs a timer when it is due within the resolution of its clock.
CLOCK_RESOLUTION = time.get_clock_info("monotonic").resolution

MANIFEST_PATH = Path(component.__file__).parent / "manifest.json"

OUTAGE = Response(500, "text/html", recorded("station_unknown.html"))
"""Page sent by Vigicrues with HTTP 500 during an outage (and for unknown stations)."""

SPACING = 0.5
"""Spacing of the requests for the tests that need one: shorter than the real one."""


def _space_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(component, "REQUEST_SPACING", SPACING)


async def test_integration_is_loaded_as_custom_integration(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)

    assert not integration.is_built_in
    assert integration.name == "Vigicrues Integration"
    assert integration.pkg_path == component.__name__


async def test_integration_version_is_the_manifest_version(hass: HomeAssistant) -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    integration = await async_get_integration(hass, DOMAIN)

    assert str(integration.version) == manifest["version"]


def test_tests_run_with_the_client_version_of_the_manifest() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    version = importlib.metadata.version("vigicrues-client")

    assert manifest["requirements"] == [f"vigicrues-client=={version}"]


async def test_setup_entry_loads_entry(hass: HomeAssistant) -> None:
    entry = await set_up_entry(hass)

    assert entry.state is ConfigEntryState.LOADED


async def test_setup_entry_sends_requests_to_vigicrues_with_home_assistant_session(
    hass: HomeAssistant, serve: Serve
) -> None:
    requests = await serve(
        {
            "/services/station.json": Response(
                200, "application/json", recorded("station_E540031001.json")
            )
        }
    )
    entry = await set_up_entry(hass)
    data = entry.runtime_data

    async with data.throttle:
        station = await data.client.get_station("E540031001")

    assert station.name == "Brimeux"
    assert requests == [
        ("/services/station.json?CdStationHydro=E540031001", SERVER_SOFTWARE)
    ]


async def test_setup_entry_creates_a_device_per_station(
    hass: HomeAssistant, serve: Serve, device_registry: dr.DeviceRegistry
) -> None:
    await serve(BRIMEUX.routes | VERDUN.routes)

    entry = await set_up_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    devices = {
        device.config_subentry_id: device
        for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    }
    assert devices.keys() == entry.subentries.keys()
    for subentry_id, subentry in entry.subentries.items():
        code = subentry.data["station"]
        device = devices[subentry_id]
        assert device.identifiers == {(DOMAIN, code)}
        assert device.name == subentry.title
        assert device.manufacturer == "Vigicrues"
        assert device.entry_type is dr.DeviceEntryType.SERVICE
        assert (
            device.configuration_url == f"https://www.vigicrues.gouv.fr/station/{code}"
        )


async def test_setup_entry_spaces_out_requests_of_stations(
    hass: HomeAssistant, serve: Serve, monkeypatch: pytest.MonkeyPatch
) -> None:
    _space_requests(monkeypatch)
    await serve(BRIMEUX.routes | VERDUN.routes)
    start = hass.loop.time()

    await set_up_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    # 6 calls of the client: observations and river section of each station,
    # vigilance of each river section.
    assert hass.loop.time() - start >= 5 * SPACING - CLOCK_RESOLUTION


async def test_setup_entry_does_not_wait_for_other_stations(
    hass: HomeAssistant, serve: Serve, monkeypatch: pytest.MonkeyPatch
) -> None:
    _space_requests(monkeypatch)
    requests = await serve(BRIMEUX.routes | VERDUN.routes)
    entry = add_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # The second station waits for the spacing to pass, in the background.
    assert [request.path_qs for request in requests] == [
        OBSERVATIONS_PATH.format(code="E540031001")
    ]

    await hass.async_block_till_done(wait_background_tasks=True)
    assert observation_requests(requests) == [
        OBSERVATIONS_PATH.format(code="E540031001"),
        OBSERVATIONS_PATH.format(code="O262002001"),
    ]
    assert all(
        coordinator.data is not None
        for coordinator in entry.runtime_data.observation_coordinators.values()
    )


@pytest.mark.parametrize(
    ("failure", "expected_requests"),
    [
        pytest.param(
            {
                OBSERVATIONS_PATH.format(code="E540031001"): Response(
                    429, "text/html", b""
                )
            },
            [OBSERVATIONS_PATH.format(code="E540031001")],
            id="rate_limit",
        ),
        pytest.param(
            maintenance_routes(OBSERVATIONS_PATH.format(code="E540031001")),
            # Redirected to the home page.
            [OBSERVATIONS_PATH.format(code="E540031001"), "/"],
            id="maintenance",
        ),
    ],
)
async def test_setup_entry_is_retried_when_vigicrues_refuses_requests(
    hass: HomeAssistant,
    serve: Serve,
    failure: dict[str, Response],
    expected_requests: list[str],
) -> None:
    requests = await serve(BRIMEUX.routes | VERDUN.routes | failure)
    entry = add_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    # The same for every station: the other ones are not tried.
    assert [request.path_qs for request in requests] == expected_requests


def _warnings(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    return [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and record.name.startswith("custom_components")
    ]


OUTAGE_WARNING = (
    logging.WARNING,
    "Station Brimeux (Canche) unavailable until its next update: Could not get the"
    " observations of station E540031001: HTTP status 500 for"
    " services/observations.json",
)


async def test_station_failing_at_setup_is_retried_at_its_interval(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    brimeux_observations = OBSERVATIONS_PATH.format(code="E540031001")
    routes = BRIMEUX.routes | {brimeux_observations: OUTAGE}
    await serve(routes)

    # Not retried: the entry stays loaded, so that stations can be added.
    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    assert entry.state is ConfigEntryState.LOADED
    assert _state(hass, "sensor.brimeux_canche_height") == STATE_UNAVAILABLE
    assert _warnings(caplog) == [OUTAGE_WARNING]

    routes[brimeux_observations] = BRIMEUX.routes[brimeux_observations]
    freezer.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert _state(hass, "sensor.brimeux_canche_height") == str(BRIMEUX.latest_height)


# Time goes on: the request of the second station waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_station_failing_at_setup_does_not_affect_other_ones(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _space_requests(monkeypatch)
    freezer.move_to(BRIMEUX.latest_time)
    requests = await serve(
        BRIMEUX.routes
        | VERDUN.routes
        | {OBSERVATIONS_PATH.format(code="E540031001"): OUTAGE}
    )
    entry = add_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert _warnings(caplog) == [OUTAGE_WARNING]
    # The other stations are refreshed in the background.
    assert [request.path_qs for request in requests] == [
        OBSERVATIONS_PATH.format(code="E540031001")
    ]

    await hass.async_block_till_done(wait_background_tasks=True)
    verdun = next(
        coordinator
        for coordinator in entry.runtime_data.observation_coordinators.values()
        if coordinator.station == "O262002001"
    )
    assert verdun.last_update_success
    assert verdun.data is not None


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


async def test_setup_entry_is_retried_when_vigicrues_cannot_be_reached(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, socket_enabled: None
) -> None:
    # Nothing listens on port 1.
    monkeypatch.setattr(component, "VIGICRUES_URL", "http://127.0.0.1:1")
    entry = add_entry(hass, [BRIMEUX.subentry])

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_removed_station_loses_its_device(
    hass: HomeAssistant, serve: Serve, device_registry: dr.DeviceRegistry
) -> None:
    await serve(BRIMEUX.routes | VERDUN.routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])
    removed = next(
        subentry_id
        for subentry_id, subentry in entry.subentries.items()
        if subentry.unique_id == "E540031001"
    )

    assert hass.config_entries.async_remove_subentry(entry, removed)
    await hass.async_block_till_done(wait_background_tasks=True)

    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert [device.identifiers for device in devices] == [{(DOMAIN, "O262002001")}]
    assert entry.state is ConfigEntryState.LOADED


async def test_unload_entry_unloads_entry(hass: HomeAssistant, serve: Serve) -> None:
    await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED

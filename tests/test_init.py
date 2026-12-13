import importlib.metadata
import json
from pathlib import Path

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import SERVER_SOFTWARE
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import MockConfigEntry

import custom_components.vigicrues_component as component
from custom_components.vigicrues_component.const import DOMAIN

from .support import Response, Serve, recorded

MANIFEST_PATH = Path(component.__file__).parent / "manifest.json"


async def _set_up_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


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
    entry = await _set_up_entry(hass)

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
    entry = await _set_up_entry(hass)
    data = entry.runtime_data

    async with data.throttle:
        station = await data.client.get_station("E540031001")

    assert station.name == "Brimeux"
    assert requests == [
        ("/services/station.json?CdStationHydro=E540031001", SERVER_SOFTWARE)
    ]


async def test_unload_entry_unloads_entry(hass: HomeAssistant) -> None:
    entry = await _set_up_entry(hass)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED

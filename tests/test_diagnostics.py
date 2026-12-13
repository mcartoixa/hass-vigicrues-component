import json
import logging
from datetime import timedelta
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import ExtendedJSONEncoder

from custom_components.vigicrues_component.const import CONF_OBSERVATION_INTERVAL
from custom_components.vigicrues_component.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .support import (
    BRIMEUX,
    DOMPIERRE,
    OBSERVATIONS_PATH,
    UNKNOWN_STATION_ROUTES,
    Response,
    Serve,
    add_entry,
    recorded,
    recorded_json,
    set_up_entry,
    station_subentry,
)


async def _diagnostics(hass: HomeAssistant, entry: Any) -> Any:
    """Return the diagnostics of the entry, as the diagnostics integration does."""
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)
    return json.loads(json.dumps(diagnostics, cls=ExtendedJSONEncoder))


async def test_diagnostics_show_options_and_latest_observations(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    now = BRIMEUX.latest_time + timedelta(minutes=10)
    freezer.move_to(now)
    await serve(BRIMEUX.routes)
    entry = await set_up_entry(
        hass, [BRIMEUX.subentry], {CONF_OBSERVATION_INTERVAL: 30.0}
    )

    diagnostics = await _diagnostics(hass, entry)

    assert diagnostics == {
        "state": "loaded",
        "reason": None,
        "options": {CONF_OBSERVATION_INTERVAL: 30.0},
        "stations": [
            {
                "code": "E540031001",
                "title": "Brimeux (Canche)",
                "last_update_success": True,
                "last_update_success_time": now.isoformat(),
                "last_exception": None,
                "observations": {
                    "height": {
                        "count": 4955,
                        "latest": {
                            "time": BRIMEUX.latest_time.isoformat(),
                            "value": BRIMEUX.latest_height,
                        },
                    }
                },
            }
        ],
        "vigilance": {
            "last_update_success": True,
            "last_update_success_time": now.isoformat(),
            "last_exception": None,
            "river_sections": {"E540031001": "AP16"},
            "levels": {
                "AP16": {
                    "level": "orange",
                    "publication_time": "2026-11-22T05:59:00+01:00",
                    "next_update_time": "2026-11-22T10:00:00+01:00",
                }
            },
        },
    }


async def test_diagnostics_show_stations_in_no_river_section(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes | DOMPIERRE.routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry, DOMPIERRE.subentry])

    diagnostics = await _diagnostics(hass, entry)

    assert diagnostics["vigilance"]["river_sections"] == {
        "E540031001": "AP16",
        "E550572001": None,
    }
    assert diagnostics["vigilance"]["levels"].keys() == {"AP16"}


async def test_diagnostics_show_station_errors(
    hass: HomeAssistant, serve: Serve, caplog: pytest.LogCaptureFixture
) -> None:
    await serve(
        BRIMEUX.routes
        | {
            OBSERVATIONS_PATH.format(code="E540031001"): Response(
                500, "text/html", recorded("station_unknown.html")
            ),
            OBSERVATIONS_PATH.format(code="X000000000"): recorded_json(
                "observations_unknown.json"
            ),
        }
        | UNKNOWN_STATION_ROUTES
    )
    entry = await set_up_entry(
        hass, [station_subentry("X000000000", "Ancienne station"), BRIMEUX.subentry]
    )

    diagnostics = await _diagnostics(hass, entry)

    stations = {station["code"]: station for station in diagnostics["stations"]}
    # Unknown to Vigicrues: a repair issue, not a failure.
    assert stations["X000000000"]["last_update_success"] is True
    assert stations["X000000000"]["observations"] is None
    error = (
        "Could not get the observations of station E540031001: HTTP status 500 for"
        " services/observations.json"
    )
    assert stations["E540031001"]["last_update_success"] is False
    assert stations["E540031001"]["last_update_success_time"] is None
    assert stations["E540031001"]["last_exception"] == error
    assert stations["E540031001"]["observations"] is None
    # Refreshed in the background, after setup.
    assert [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and record.name.startswith("custom_components")
    ] == [(logging.ERROR, f"Error fetching Vigicrues station E540031001 data: {error}")]


async def test_diagnostics_show_stations_while_setup_is_retried(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(
        {OBSERVATIONS_PATH.format(code="E540031001"): Response(429, "text/html", b"")}
    )
    entry = add_entry(hass, [BRIMEUX.subentry])
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY

    diagnostics = await _diagnostics(hass, entry)

    assert diagnostics == {
        "state": "setup_retry",
        "reason": (
            "Could not get the observations of station E540031001: Too many requests"
            " for services/observations.json"
        ),
        "options": {},
        "stations": [{"code": "E540031001", "title": "Brimeux (Canche)"}],
    }

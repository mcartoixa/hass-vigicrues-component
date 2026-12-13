"""Helpers for the tests: config entries, recorded Vigicrues responses, local server."""

from collections.abc import Awaitable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vigicrues_component.const import (
    CONF_STATION,
    DOMAIN,
    SUBENTRY_TYPE_STATION,
)

RESPONSES_PATH = Path(__file__).parent / "responses"

STATION_PATH = "/services/station.json?CdStationHydro={code}"
"""Request of the details of a station."""
OBSERVATIONS_PATH = (
    "/services/observations.json?CdStationHydro={code}&GrdSerie=H&FormatDate=iso"
)
"""Request of the heights observed at a station."""
FLOWS_PATH = (
    "/services/observations.json?CdStationHydro={code}&GrdSerie=Q&FormatDate=iso"
)
"""Request of the flow rates observed at a station."""


def station_subentry(code: str, title: str) -> ConfigSubentryData:
    """Return the data of a station subentry, as the subentry flow creates it."""
    return ConfigSubentryData(
        data={CONF_STATION: code},
        subentry_type=SUBENTRY_TYPE_STATION,
        title=title,
        unique_id=code,
    )


def add_entry(
    hass: HomeAssistant,
    subentries: list[ConfigSubentryData] | None = None,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """Add the config entry of the integration, with subentries and options."""
    entry = MockConfigEntry(
        domain=DOMAIN, subentries_data=subentries, options=options or {}
    )
    entry.add_to_hass(hass)
    return entry


async def set_up_entry(
    hass: HomeAssistant,
    subentries: list[ConfigSubentryData] | None = None,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """Add the config entry of the integration, then set it up successfully.

    Returns once every station has been refreshed.
    """
    entry = add_entry(hass, subentries, options)
    assert await hass.config_entries.async_setup(entry.entry_id)
    # Stations after the first one are refreshed in the background.
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


def recorded(file: str) -> bytes:
    """Return the body of a recorded response."""
    return (RESPONSES_PATH / file).read_bytes()


def recorded_json(file: str) -> Response:
    """Return a recorded JSON response, served with HTTP 200."""
    return Response(200, "application/json", recorded(file))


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


class RecordedStation(NamedTuple):
    """Station whose details or observations were recorded."""

    subentry: ConfigSubentryData
    routes: dict[str, Response]
    """Recorded responses of the requests sent for the station (copy to change it)."""
    latest_time: datetime
    """Time of the latest recorded height."""
    latest_height: float


BRIMEUX = RecordedStation(
    station_subentry("E540031001", "Brimeux (Canche)"),
    {
        STATION_PATH.format(code="E540031001"): recorded_json(
            "station_E540031001.json"
        ),
        OBSERVATIONS_PATH.format(code="E540031001"): recorded_json(
            "observations_E540031001.json"
        ),
        # Latest: 45.5 at 2026-11-21 18:40 UTC.
        FLOWS_PATH.format(code="E540031001"): recorded_json(
            "observations_E540031001_Q_trimmed.json"
        ),
    },
    datetime(2026, 12, 13, 13, 20, tzinfo=UTC),
    0.74,
)

VERDUN = RecordedStation(
    station_subentry("O262002001", "Verdun [HE] (Meuse)"),
    {
        OBSERVATIONS_PATH.format(code="O262002001"): recorded_json(
            "observations_O262002001.json"
        ),
        # No flow rates.
        FLOWS_PATH.format(code="O262002001"): recorded_json(
            "observations_O262002001_Q.json"
        ),
    },
    datetime(2026, 11, 21, 18, 45, tzinfo=UTC),
    -0.87,
)

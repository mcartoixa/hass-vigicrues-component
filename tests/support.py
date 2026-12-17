"""Helpers for the tests: config entries, recorded Vigicrues responses, local server."""

from collections.abc import Awaitable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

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
TERRITORY_RIVER_SECTIONS_PATH = (
    "/services/v1.1/TronEntVigiCru.json?CdEntVigiCru={territory}&TypEntVigiCru=5"
)
"""Request of the river sections of a territory, with their stations."""
RIVER_SECTION_PATH = (
    "/services/v1.1/TronEntVigiCru.json?CdEntVigiCru={section}&TypEntVigiCru=8"
)
"""Request of a river section, with its territory."""
BULLETIN_PATH = "/bulletin_local/{territory}"
"""Request of the vigilance bulletin of a territory."""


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


async def move_time(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta
) -> None:
    """Move the frozen time, then wait for the updates that were due."""
    freezer.tick(delta)
    async_fire_time_changed(hass)
    # Coordinators refresh in background tasks.
    await hass.async_block_till_done(wait_background_tasks=True)


def recorded(file: str) -> bytes:
    """Return the body of a recorded response."""
    return (RESPONSES_PATH / file).read_bytes()


def recorded_json(file: str) -> Response:
    """Return a recorded JSON response, served with HTTP 200."""
    return Response(200, "application/json", recorded(file))


def recorded_html(file: str) -> Response:
    """Return a recorded HTML page, served with HTTP 200 as UTF-8."""
    return Response(200, "text/html; charset=UTF-8", recorded(file))


def station_routes(code: str, observations: str) -> dict[str, Response]:
    """Return the recorded responses of the details and heights of a station."""
    return {
        STATION_PATH.format(code=code): recorded_json(f"station_{code}.json"),
        OBSERVATIONS_PATH.format(code=code): recorded_json(observations),
    }


def vigilance_routes(territory: str, section: str) -> dict[str, Response]:
    """Return the recorded responses of the vigilance of a river section.

    With the river sections of its territory, to look up the sections of stations.
    """
    return {
        TERRITORY_RIVER_SECTIONS_PATH.format(territory=territory): recorded_json(
            f"TronEntVigiCru_territory_{territory}.json"
        ),
        RIVER_SECTION_PATH.format(section=section): recorded_json(
            f"TronEntVigiCru_{section}.json"
        ),
        BULLETIN_PATH.format(territory=territory): recorded_html(
            f"bulletin_local_{territory}.html"
        ),
    }


def maintenance_routes(*paths: str) -> dict[str, Response]:
    """Return the recorded responses of Vigicrues under maintenance to requests.

    The service redirects them to its home page, which tells that it is degraded.
    """
    return {
        # To the home page of the local server: Vigicrues redirects to its own URL.
        path: Response(302, "text/html; charset=iso-8859-1", b"", location="/")
        for path in paths
    } | {"/": Response(200, "text/html", recorded("maintenance.html"))}


def observation_requests(requests: list[Request]) -> list[str]:
    """Return the path and query string of the requests of observations."""
    return [
        request.path_qs
        for request in requests
        if request.path_qs.startswith("/services/observations.json?")
    ]


class Response(NamedTuple):
    """Response of the local server."""

    status: int
    content_type: str
    body: bytes
    location: str | None = None
    """Target of a redirection."""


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
    """Station whose details, observations and vigilance were recorded."""

    subentry: ConfigSubentryData
    routes: dict[str, Response]
    """Recorded responses of the requests sent for the station (copy to change it)."""
    latest_time: datetime
    """Time of the latest recorded height."""
    latest_height: float


UNKNOWN_STATION_ROUTES = {
    STATION_PATH.format(code="X000000000"): Response(
        500, "text/html", recorded("station_unknown.html")
    ),
    "/services/v1.1/StaEntVigiCru.json?CdEntVigiCru=X000000000&TypEntVigiCru=7": (
        Response(
            200,
            "application/json;charset=UTF-8",
            recorded("StaEntVigiCru_unknown.json"),
        )
    ),
}
"""Recorded responses of the details of a station unknown to Vigicrues (X000000000)."""

# River section AP16 (Canche), territory 29: orange in the recorded bulletin.
BRIMEUX = RecordedStation(
    station_subentry("E540031001", "Brimeux (Canche)"),
    station_routes("E540031001", "observations_E540031001.json")
    | {
        # Latest: 45.5 at 2026-11-21 18:40 UTC.
        FLOWS_PATH.format(code="E540031001"): recorded_json(
            "observations_E540031001_Q_trimmed.json"
        ),
    }
    | vigilance_routes("29", "AP16"),
    datetime(2026, 12, 13, 13, 20, tzinfo=UTC),
    0.74,
)

# River section MP18 (Garonne toulousaine), territory 25: no river section of the
# territory in vigilance in the recorded bulletin.
VERDUN = RecordedStation(
    station_subentry("O262002001", "Verdun [HE] (Garonne)"),
    station_routes("O262002001", "observations_O262002001.json")
    | {
        # No flow rates.
        FLOWS_PATH.format(code="O262002001"): recorded_json(
            "observations_O262002001_Q.json"
        ),
    }
    | vigilance_routes("25", "MP18"),
    datetime(2026, 11, 21, 18, 45, tzinfo=UTC),
    -0.87,
)

# River section AP16 (Canche), as Brimeux.
BEUTIN = RecordedStation(
    station_subentry("E541000401", "Beutin (Canche)"),
    station_routes("E541000401", "observations_E541000401_trimmed.json")
    | vigilance_routes("29", "AP16"),
    datetime(2026, 12, 13, 4, 0, tzinfo=UTC),
    0.94,
)

# River section RS18 (Savoureuse), territory 18: yellow in the recorded bulletin.
BELFORT = RecordedStation(
    station_subentry("U234503001", "Belfort (Savoureuse)"),
    station_routes("U234503001", "observations_U234503001_trimmed.json")
    | vigilance_routes("18", "RS18"),
    datetime(2026, 12, 13, 19, 0, tzinfo=UTC),
    0.44,
)

# In no river section of territory 29.
DOMPIERRE = RecordedStation(
    station_subentry("E550572001", "Dompierre-sur-Authie (Authie)"),
    station_routes("E550572001", "observations_E550572001_trimmed.json")
    | {
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"): recorded_json(
            "TronEntVigiCru_territory_29.json"
        )
    },
    datetime(2026, 12, 13, 18, 0, tzinfo=UTC),
    0.24,
)

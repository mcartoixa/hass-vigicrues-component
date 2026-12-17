import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder import Recorder
from homeassistant.components.recorder.history import get_significant_states
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.icon import async_get_icons
from homeassistant.util import dt as dt_util
from pytest_homeassistant.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.vigicrues_component.const import DOMAIN
from custom_components.vigicrues_component.sensor import VIGILANCE

from .support import (
    BELFORT,
    BEUTIN,
    BRIMEUX,
    BULLETIN_PATH,
    DOMPIERRE,
    RIVER_SECTION_PATH,
    STATION_PATH,
    TERRITORY_RIVER_SECTIONS_PATH,
    UNKNOWN_STATION_ROUTES,
    VERDUN,
    RecordedStation,
    Request,
    Response,
    Serve,
    maintenance_routes,
    move_time,
    observation_requests,
    recorded,
    recorded_json,
    set_up_entry,
    station_subentry,
)

BRIMEUX_VIGILANCE = "sensor.brimeux_canche_vigilance"
VERDUN_VIGILANCE = "sensor.verdun_he_garonne_vigilance"

OUTAGE = Response(500, "text/html", recorded("station_unknown.html"))
"""Page sent by Vigicrues with HTTP 500 during an outage (and for unknown stations)."""

PARIS_WINTER = timezone(timedelta(hours=1))

# Comments of river section AP16 (Canche) in the recorded bulletin of territory 29.
AP16_COMMENTS = (
    "La Canche et ses affluents, la Course et la Ternoise ont réagi aux fortes"
    " précipitations qui ont touché le bassin cette semaine. Ce samedi, l'arrêt des"
    " pluies permet une baisse des niveaux sur les affluents de la Canche. Un temps"
    " sec est attendu aujourd'hui et demain. Les niveaux de la Canche se stabilisent"
    " à Brimeux et vont rester hauts ce week-end. Des débordements importants sont"
    " observés sur la Canche.",
    "Crue importante pour la saison sur la Canche.",
    "Décrue sur la Course et la Ternoise. Les niveaux de la Canche à Brimeux sont à"
    " l'étale. Ils plafonnent autour de 2,06 m. Prévisions graphiques disponibles"
    " sur les stations de Brimeux sur Vigicrues.",
)


def _state(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    assert state is not None
    return state.state


def _logs(caplog: pytest.LogCaptureFixture) -> list[tuple[int, str]]:
    return [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.levelno >= logging.INFO
        and record.name.startswith("custom_components")
    ]


def _vigilance_requests(requests: list[Request]) -> list[str]:
    observations = observation_requests(requests)
    return [
        request.path_qs for request in requests if request.path_qs not in observations
    ]


async def test_vigilance_sensor_shows_level_of_station_river_section(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes)

    await set_up_entry(hass, [BRIMEUX.subentry])

    state = hass.states.get(BRIMEUX_VIGILANCE)
    assert state is not None
    assert state.state == "orange"
    assert state.attributes["friendly_name"] == "Brimeux (Canche) Vigilance"
    assert state.attributes["device_class"] == "enum"
    assert state.attributes["options"] == ["green", "yellow", "orange", "red"]
    assert state.attributes["river_section"] == "AP16"
    assert state.attributes["river_section_name"] == "Canche"


@pytest.mark.parametrize(
    ("station", "entity_id", "level"),
    [
        pytest.param(BRIMEUX, BRIMEUX_VIGILANCE, "orange", id="orange"),
        pytest.param(
            BELFORT, "sensor.belfort_savoureuse_vigilance", "yellow", id="yellow"
        ),
        # No river section of the territory in vigilance.
        pytest.param(VERDUN, VERDUN_VIGILANCE, "green", id="green"),
    ],
)
async def test_vigilance_sensor_shows_level_of_bulletin(
    hass: HomeAssistant,
    serve: Serve,
    station: RecordedStation,
    entity_id: str,
    level: str,
) -> None:
    await serve(station.routes)

    await set_up_entry(hass, [station.subentry])

    assert _state(hass, entity_id) == level


async def test_vigilance_sensor_belongs_to_station_device(
    hass: HomeAssistant,
    serve: Serve,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    await serve(BRIMEUX.routes)

    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    entity = entity_registry.async_get(BRIMEUX_VIGILANCE)
    assert entity is not None
    assert entity.unique_id == "E540031001_vigilance"
    assert entity.config_subentry_id == next(iter(entry.subentries))
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, "E540031001"), entry.entry_id
    )
    assert device is not None
    assert entity.device_id == device.id


async def test_vigilance_sensor_has_an_icon_per_level(
    hass: HomeAssistant, serve: Serve, entity_registry: er.EntityRegistry
) -> None:
    await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry])

    entity = entity_registry.async_get(BRIMEUX_VIGILANCE)
    assert entity is not None
    icons = await async_get_icons(hass, "entity", [DOMAIN])
    vigilance_icons = icons[DOMAIN]["sensor"][entity.translation_key]
    assert vigilance_icons["default"] == "mdi:water-alert"
    assert vigilance_icons["state"] == {
        "green": "mdi:check-circle-outline",
        "yellow": "mdi:alert-outline",
        "orange": "mdi:alert",
        "red": "mdi:home-flood",
    }
    assert list(vigilance_icons["state"]) == VIGILANCE.options


async def test_stations_of_a_river_section_share_its_vigilance(
    hass: HomeAssistant, serve: Serve
) -> None:
    requests = await serve(BRIMEUX.routes | BEUTIN.routes)

    await set_up_entry(hass, [BRIMEUX.subentry, BEUTIN.subentry])

    assert _state(hass, BRIMEUX_VIGILANCE) == "orange"
    assert _state(hass, "sensor.beutin_canche_vigilance") == "orange"
    # The river section of each station, then the vigilance of the river section once.
    assert _vigilance_requests(requests) == [
        STATION_PATH.format(code="E540031001"),
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"),
        STATION_PATH.format(code="E541000401"),
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"),
        RIVER_SECTION_PATH.format(section="AP16"),
        BULLETIN_PATH.format(territory="29"),
    ]


async def test_station_in_no_river_section_has_no_vigilance_sensor(
    hass: HomeAssistant,
    serve: Serve,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="custom_components.vigicrues_component")
    requests = await serve(DOMPIERRE.routes)

    await set_up_entry(hass, [DOMPIERRE.subentry])

    assert (
        entity_registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, "E550572001_vigilance"
        )
        is None
    )
    assert "Station E550572001 is in no river section: no vigilance" in caplog.messages
    assert _vigilance_requests(requests) == [
        STATION_PATH.format(code="E550572001"),
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"),
    ]
    assert _logs(caplog) == []


async def test_unknown_station_has_no_vigilance_sensor(
    hass: HomeAssistant,
    serve: Serve,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    unknown = station_subentry("X000000000", "Ancienne station (Rivière)")
    await serve(
        UNKNOWN_STATION_ROUTES
        | {
            "/services/observations.json": recorded_json("observations_unknown.json"),
        }
    )

    await set_up_entry(hass, [unknown])

    assert (
        entity_registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, "X000000000_vigilance"
        )
        is None
    )
    # The repair issue raised for its observations says it.
    assert _logs(caplog) == []


async def test_river_section_failing_to_be_looked_up_is_tried_again(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    territory = TERRITORY_RIVER_SECTIONS_PATH.format(territory="29")
    routes = BRIMEUX.routes | {territory: OUTAGE}
    await serve(routes)
    await set_up_entry(hass, [BRIMEUX.subentry])
    assert hass.states.get(BRIMEUX_VIGILANCE) is None

    await move_time(hass, freezer, timedelta(minutes=60))
    assert hass.states.get(BRIMEUX_VIGILANCE) is None

    routes[territory] = BRIMEUX.routes[territory]
    await move_time(hass, freezer, timedelta(minutes=60))
    assert _state(hass, BRIMEUX_VIGILANCE) == "orange"
    # Once, until it succeeds.
    assert _logs(caplog) == [
        (
            logging.WARNING,
            "Could not get the river section of station E540031001, tried again at"
            " the next update: HTTP status 500 for services/v1.1/TronEntVigiCru.json",
        ),
        (logging.INFO, "Got the river section of station E540031001"),
    ]


async def test_river_section_failing_does_not_affect_other_ones(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    bulletin = BULLETIN_PATH.format(territory="29")
    routes = BRIMEUX.routes | VERDUN.routes | {bulletin: OUTAGE}
    await serve(routes)
    await set_up_entry(hass, [BRIMEUX.subentry, VERDUN.subentry])

    assert _state(hass, BRIMEUX_VIGILANCE) == STATE_UNAVAILABLE
    assert _state(hass, VERDUN_VIGILANCE) == "green"

    await move_time(hass, freezer, timedelta(minutes=60))
    assert _state(hass, BRIMEUX_VIGILANCE) == STATE_UNAVAILABLE

    routes[bulletin] = BRIMEUX.routes[bulletin]
    await move_time(hass, freezer, timedelta(minutes=60))
    assert _state(hass, BRIMEUX_VIGILANCE) == "orange"
    # Once, until it succeeds.
    assert _logs(caplog) == [
        (
            logging.WARNING,
            "Could not get the vigilance of river section AP16: HTTP status 500 for"
            " bulletin_local/29",
        ),
        (logging.INFO, "Got the vigilance of river section AP16 again"),
    ]


def _rate_limit_routes(path: str) -> dict[str, Response]:
    return {path: Response(429, "text/html", b"")}


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        pytest.param(_rate_limit_routes, "Too many requests", id="rate_limit"),
        pytest.param(
            maintenance_routes,
            "Vigicrues is unavailable (redirected to its home page)",
            id="maintenance",
        ),
    ],
)
@pytest.mark.parametrize(
    ("path", "error", "failing_state"),
    [
        pytest.param(
            STATION_PATH.format(code="E540031001"),
            "Could not get the river section of station E540031001: {reason} for"
            " services/station.json",
            # No sensor until the river section is known.
            None,
            id="river_section",
        ),
        pytest.param(
            BULLETIN_PATH.format(territory="29"),
            "Could not get the vigilance of river section AP16: {reason} for"
            " bulletin_local/29",
            STATE_UNAVAILABLE,
            id="vigilance",
        ),
    ],
)
async def test_vigilance_fails_while_vigicrues_refuses_requests(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    caplog: pytest.LogCaptureFixture,
    failure: Callable[[str], dict[str, Response]],
    reason: str,
    path: str,
    error: str,
    failing_state: str | None,
) -> None:
    routes = BRIMEUX.routes | failure(path)
    await serve(routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    assert not entry.runtime_data.vigilance_coordinator.last_update_success
    state = hass.states.get(BRIMEUX_VIGILANCE)
    assert (None if state is None else state.state) == failing_state
    assert _logs(caplog) == [
        (
            logging.ERROR,
            "Error fetching Vigicrues vigilance data: " + error.format(reason=reason),
        )
    ]

    routes[path] = BRIMEUX.routes[path]
    await move_time(hass, freezer, timedelta(minutes=60))
    assert _state(hass, BRIMEUX_VIGILANCE) == "orange"


async def test_vigilance_is_updated_every_hour(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    bulletin = BULLETIN_PATH.format(territory="29")
    requests = await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry])

    await move_time(hass, freezer, timedelta(minutes=59))
    assert _vigilance_requests(requests).count(bulletin) == 1

    await move_time(hass, freezer, timedelta(minutes=1))
    # The river section is not looked up again.
    assert _vigilance_requests(requests) == [
        STATION_PATH.format(code="E540031001"),
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"),
        RIVER_SECTION_PATH.format(section="AP16"),
        bulletin,
        RIVER_SECTION_PATH.format(section="AP16"),
        bulletin,
    ]


async def test_vigilance_sensor_shows_bulletin_texts(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes)

    await set_up_entry(hass, [BRIMEUX.subentry])

    state = hass.states.get(BRIMEUX_VIGILANCE)
    assert state is not None
    # One paragraph each.
    assert state.attributes["comments"] == "\n\n".join(AP16_COMMENTS)
    assert state.attributes["situation"] == "Crue importante sur la Canche et l'Authie."
    assert state.attributes["general_comment"] == (
        "Les fortes précipitations qui ont touché le Pas-de-Calais et la Somme la"
        " semaine dernière ont entraîné des inondations très importantes sur la"
        " Canche et l'Authie.\nUn temps relativement sec est attendu pour ce week-end"
        " sur les tronçons en vigilance.\nMais les niveaux sur la Canche et sur"
        " l'Authie vont rester hauts ce week-end."
    )
    assert state.attributes["publication_time"] == datetime(
        2026, 11, 22, 5, 59, tzinfo=PARIS_WINTER
    )
    assert state.attributes["next_update_time"] == datetime(
        2026, 11, 22, 10, 0, tzinfo=PARIS_WINTER
    )


async def test_vigilance_sensor_shows_general_comment_when_no_section_in_vigilance(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(VERDUN.routes)

    await set_up_entry(hass, [VERDUN.subentry])

    state = hass.states.get(VERDUN_VIGILANCE)
    assert state is not None
    assert state.attributes["river_section"] == "MP18"
    assert state.attributes["river_section_name"] == "Garonne toulousaine"
    assert state.attributes["comments"] is None
    assert state.attributes["situation"] is None
    assert (
        state.attributes["general_comment"] == "Pas de vigilance particulière requise."
    )
    assert state.attributes["publication_time"] == datetime(
        2026, 11, 21, 15, 55, tzinfo=PARIS_WINTER
    )


async def test_bulletin_texts_are_not_recorded(
    recorder_mock: Recorder, hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes)
    start = dt_util.utcnow()
    await set_up_entry(hass, [BRIMEUX.subentry])
    await async_wait_recording_done(hass)

    states = await recorder_mock.async_add_executor_job(
        get_significant_states, hass, start, None, [BRIMEUX_VIGILANCE]
    )

    (state,) = states[BRIMEUX_VIGILANCE]
    assert isinstance(state, State)
    assert state.state == "orange"
    assert "river_section" in state.attributes
    assert "comments" not in state.attributes
    assert "situation" not in state.attributes
    assert "general_comment" not in state.attributes


@pytest.mark.live
async def test_vigilance_sensor_shows_level_from_vigicrues(
    hass: HomeAssistant, vigicrues_network: None
) -> None:
    await set_up_entry(hass, [VERDUN.subentry])

    state = hass.states.get(VERDUN_VIGILANCE)
    assert state is not None
    assert state.state in (VIGILANCE.options or ())
    assert state.attributes["river_section"] == "MP18"

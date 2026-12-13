from typing import Any

import pytest
from homeassistant.config_entries import (
    SOURCE_USER,
    ConfigEntryState,
    ConfigFlowResult,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

import custom_components.vigicrues_component as component
from custom_components.vigicrues_component.const import (
    CONF_OBSERVATION_INTERVAL,
    CONF_STATION,
    DOMAIN,
    SUBENTRY_TYPE_STATION,
)

from .support import (
    BRIMEUX,
    BULLETIN_PATH,
    OBSERVATIONS_PATH,
    RIVER_SECTION_PATH,
    STATION_PATH,
    TERRITORY_RIVER_SECTIONS_PATH,
    Response,
    Serve,
    recorded,
    set_up_entry,
)


async def test_user_step_creates_entry_without_settings(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Vigicrues Integration"
    assert result["data"] == {}
    assert result["result"].state is ConfigEntryState.LOADED


async def test_user_step_aborts_when_entry_exists(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def _start_options_flow(
    hass: HomeAssistant, options: dict[str, Any] | None = None
) -> ConfigFlowResult:
    entry = MockConfigEntry(domain=DOMAIN, options=options or {})
    entry.add_to_hass(hass)
    return await hass.config_entries.options.async_init(entry.entry_id)


def _suggested_or_default(result: ConfigFlowResult, key: str) -> Any:
    schema = result["data_schema"]
    assert schema is not None
    marker = next(marker for marker in schema.schema if marker == key)
    return (marker.description or {}).get("suggested_value", marker.default())


async def test_options_form_shows_default_interval(hass: HomeAssistant) -> None:
    result = await _start_options_flow(hass)

    assert result["type"] is FlowResultType.FORM
    assert _suggested_or_default(result, CONF_OBSERVATION_INTERVAL) == 15


async def test_options_form_shows_saved_interval(hass: HomeAssistant) -> None:
    result = await _start_options_flow(hass, {CONF_OBSERVATION_INTERVAL: 30})

    assert _suggested_or_default(result, CONF_OBSERVATION_INTERVAL) == 30


@pytest.mark.parametrize("interval", [5, 60])
async def test_options_flow_saves_interval_within_bounds(
    hass: HomeAssistant, interval: int
) -> None:
    result = await _start_options_flow(hass)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_OBSERVATION_INTERVAL: interval}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_OBSERVATION_INTERVAL: interval}


@pytest.mark.parametrize("interval", [4, 61])
async def test_options_flow_rejects_interval_out_of_bounds(
    hass: HomeAssistant, interval: int
) -> None:
    result = await _start_options_flow(hass)

    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"], {CONF_OBSERVATION_INTERVAL: interval}
        )


REFERENTIAL_PATH = (
    "/services/v1.1/StaEntVigiCru.json?CdEntVigiCru={code}&TypEntVigiCru=7"
)


async def _start_station_flow(
    hass: HomeAssistant, entry: MockConfigEntry
) -> SubentryFlowResult:
    return await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_TYPE_STATION), context={"source": SOURCE_USER}
    )


async def _add_station(
    hass: HomeAssistant, entry: MockConfigEntry, code: str
) -> SubentryFlowResult:
    result = await _start_station_flow(hass, entry)
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_STATION: code}
    )
    # A station added reloads the entry, which sends requests in the background.
    await hass.async_block_till_done(wait_background_tasks=True)
    return result


async def test_station_form_asks_for_station_code(hass: HomeAssistant) -> None:
    entry = await set_up_entry(hass)

    result = await _start_station_flow(hass, entry)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}


async def test_station_flow_adds_station_with_its_name_and_river(
    hass: HomeAssistant, serve: Serve, device_registry: dr.DeviceRegistry
) -> None:
    requests = await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass)

    result = await _add_station(hass, entry, "E540031001")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Brimeux (Canche)"
    assert result["data"] == {CONF_STATION: "E540031001"}
    assert result["unique_id"] == "E540031001"
    # Then the entry is reloaded with the new station: observations, then the
    # river section and its vigilance.
    assert [request.path_qs for request in requests] == [
        STATION_PATH.format(code="E540031001"),
        OBSERVATIONS_PATH.format(code="E540031001"),
        STATION_PATH.format(code="E540031001"),
        TERRITORY_RIVER_SECTIONS_PATH.format(territory="29"),
        RIVER_SECTION_PATH.format(section="AP16"),
        BULLETIN_PATH.format(territory="29"),
    ]
    assert entry.state is ConfigEntryState.LOADED
    assert (
        device_registry.async_get_device_by_identifier(
            (DOMAIN, "E540031001"), entry.entry_id
        )
        is not None
    )


async def test_station_flow_ignores_spaces_around_code(
    hass: HomeAssistant, serve: Serve
) -> None:
    requests = await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass)

    result = await _add_station(hass, entry, " E540031001 ")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_STATION: "E540031001"}
    # Then the entry is reloaded with the new station.
    assert [request.path_qs for request in requests[:2]] == [
        STATION_PATH.format(code="E540031001"),
        OBSERVATIONS_PATH.format(code="E540031001"),
    ]


@pytest.mark.parametrize(
    ("code", "routes"),
    [
        pytest.param(
            "X000000000",
            {
                # Same answer as an outage: the referential tells them apart.
                STATION_PATH.format(code="X000000000"): Response(
                    500, "text/html", recorded("station_unknown.html")
                ),
                REFERENTIAL_PATH.format(code="X000000000"): Response(
                    200,
                    "application/json;charset=UTF-8",
                    recorded("StaEntVigiCru_unknown.json"),
                ),
            },
            id="unknown",
        ),
        pytest.param(
            "E54003100",
            {
                STATION_PATH.format(code="E54003100"): Response(
                    200, "application/json", recorded("station_invalid.json")
                )
            },
            id="invalid",
        ),
    ],
)
async def test_station_flow_rejects_code_unknown_to_vigicrues(
    hass: HomeAssistant, serve: Serve, code: str, routes: dict[str, Response]
) -> None:
    await serve(routes)
    entry = await set_up_entry(hass)

    result = await _add_station(hass, entry, code)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_STATION: "unknown_station"}
    assert not entry.subentries


@pytest.mark.parametrize(
    "routes",
    [
        pytest.param(
            {
                STATION_PATH.format(code="E540031001"): Response(
                    500, "text/html", recorded("station_unknown.html")
                ),
                # The station exists.
                REFERENTIAL_PATH.format(code="E540031001"): Response(
                    200,
                    "application/json;charset=UTF-8",
                    recorded("StaEntVigiCru_E540031001.json"),
                ),
            },
            id="outage",
        ),
        pytest.param(
            {STATION_PATH.format(code="E540031001"): Response(429, "text/html", b"")},
            id="rate_limit",
        ),
    ],
)
async def test_station_flow_reports_service_error(
    hass: HomeAssistant, serve: Serve, routes: dict[str, Response]
) -> None:
    await serve(routes)
    entry = await set_up_entry(hass)

    result = await _add_station(hass, entry, "E540031001")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert not entry.subentries


async def test_station_flow_reports_connection_error(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch, socket_enabled: None
) -> None:
    # Nothing listens on port 1.
    monkeypatch.setattr(component, "VIGICRUES_URL", "http://127.0.0.1:1")
    entry = await set_up_entry(hass)

    result = await _add_station(hass, entry, "E540031001")

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_station_flow_adds_station_after_error(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass)
    result = await _add_station(hass, entry, "X000000000")

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_STATION: "E540031001"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Brimeux (Canche)"


async def test_station_flow_aborts_when_station_is_configured(
    hass: HomeAssistant, serve: Serve
) -> None:
    await serve(BRIMEUX.routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    result = await _add_station(hass, entry, "E540031001")

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(entry.subentries) == 1


async def test_station_flow_aborts_when_entry_is_not_loaded(
    hass: HomeAssistant,
) -> None:
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)

    result = await _start_station_flow(hass, entry)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "entry_not_loaded"

import logging
from datetime import UTC, datetime, timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.icon import async_get_icons
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed
from vigicrues_client import Quantity

from custom_components.vigicrues_component.const import DOMAIN

from .support import (
    BRIMEUX,
    FLOWS_PATH,
    OBSERVATIONS_PATH,
    VERDUN,
    Response,
    Serve,
    set_up_entry,
)

VERDUN_HEIGHT = "sensor.verdun_he_meuse_height"
VERDUN_FLOW = "sensor.verdun_he_meuse_flow_rate"


async def test_height_sensor_shows_latest_height_and_its_time(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(VERDUN.latest_time + timedelta(minutes=10))
    await serve(VERDUN.routes)

    await set_up_entry(hass, [VERDUN.subentry])

    state = hass.states.get(VERDUN_HEIGHT)
    assert state is not None
    assert state.state == str(VERDUN.latest_height)
    assert state.attributes["observation_time"] == VERDUN.latest_time
    assert state.attributes["friendly_name"] == "Verdun [HE] (Meuse) Height"
    assert state.attributes["unit_of_measurement"] == "m"
    assert state.attributes["device_class"] == "distance"
    assert state.attributes["state_class"] == "measurement"


async def test_height_sensor_belongs_to_station_device(
    hass: HomeAssistant,
    serve: Serve,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    await serve(VERDUN.routes)

    entry = await set_up_entry(hass, [VERDUN.subentry])

    entity = entity_registry.async_get(VERDUN_HEIGHT)
    assert entity is not None
    assert entity.unique_id == "O262002001_height"
    assert entity.config_subentry_id == next(iter(entry.subentries))
    device = device_registry.async_get_device_by_identifier(
        (DOMAIN, "O262002001"), entry.entry_id
    )
    assert device is not None
    assert entity.device_id == device.id


@pytest.mark.parametrize(
    ("entity_id", "icon"),
    [(VERDUN_HEIGHT, "mdi:waves-arrow-up"), (VERDUN_FLOW, "mdi:waves-arrow-right")],
)
async def test_sensors_have_water_icons(
    hass: HomeAssistant,
    serve: Serve,
    entity_registry: er.EntityRegistry,
    entity_id: str,
    icon: str,
) -> None:
    await serve(VERDUN.routes)
    await set_up_entry(hass, [VERDUN.subentry])

    entity = entity_registry.async_get(entity_id)
    assert entity is not None
    icons = await async_get_icons(hass, "entity", [DOMAIN])
    assert icons[DOMAIN]["sensor"][entity.translation_key]["default"] == icon


async def test_height_sensor_is_available_until_latest_height_is_6_hours_old(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(VERDUN.latest_time + timedelta(hours=6))
    await serve(VERDUN.routes)

    await set_up_entry(hass, [VERDUN.subentry])

    state = hass.states.get(VERDUN_HEIGHT)
    assert state is not None
    assert state.state == str(VERDUN.latest_height)


async def test_height_sensor_is_unavailable_when_latest_height_is_older(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(VERDUN.latest_time + timedelta(hours=6, seconds=1))
    await serve(VERDUN.routes)

    await set_up_entry(hass, [VERDUN.subentry])

    state = hass.states.get(VERDUN_HEIGHT)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE


async def test_height_sensor_becomes_unavailable_when_no_new_height_comes(
    hass: HomeAssistant, serve: Serve, freezer: FrozenDateTimeFactory
) -> None:
    freezer.move_to(BRIMEUX.latest_time + timedelta(hours=5, minutes=50))
    await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry])

    freezer.tick(timedelta(minutes=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    state = hass.states.get("sensor.brimeux_canche_height")
    assert state is not None
    assert state.state == STATE_UNAVAILABLE


BRIMEUX_FLOW = "sensor.brimeux_canche_flow_rate"
BRIMEUX_LATEST_FLOW_TIME = datetime(2026, 11, 21, 18, 40, tzinfo=UTC)


async def _enable(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    entity_id: str,
) -> None:
    entity_registry.async_update_entity(entity_id, disabled_by=None)
    # Home Assistant reloads the entry 30 seconds after.
    freezer.move_to(dt_util.utcnow() + timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_flow_sensor_is_disabled_and_flows_not_requested(
    hass: HomeAssistant, serve: Serve, entity_registry: er.EntityRegistry
) -> None:
    requests = await serve(BRIMEUX.routes)

    await set_up_entry(hass, [BRIMEUX.subentry])

    entity = entity_registry.async_get(BRIMEUX_FLOW)
    assert entity is not None
    assert entity.unique_id == "E540031001_flow"
    assert entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert [request.path_qs for request in requests] == [
        OBSERVATIONS_PATH.format(code="E540031001")
    ]


# Time goes on: the request of the flows waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_enabled_flow_sensor_shows_latest_flow_and_its_time(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    freezer.move_to(BRIMEUX_LATEST_FLOW_TIME)
    requests = await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry])

    await _enable(hass, freezer, entity_registry, BRIMEUX_FLOW)

    state = hass.states.get(BRIMEUX_FLOW)
    assert state is not None
    assert state.state == "45.5"
    assert state.attributes["observation_time"] == BRIMEUX_LATEST_FLOW_TIME
    assert state.attributes["friendly_name"] == "Brimeux (Canche) Flow rate"
    assert state.attributes["unit_of_measurement"] == "m³/s"
    assert state.attributes["device_class"] == "volume_flow_rate"
    assert state.attributes["state_class"] == "measurement"
    # Requested again with the flows when the entry is reloaded.
    assert [request.path_qs for request in requests] == [
        OBSERVATIONS_PATH.format(code="E540031001"),
        OBSERVATIONS_PATH.format(code="E540031001"),
        FLOWS_PATH.format(code="E540031001"),
    ]


# Time goes on: the request of the flows waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_flow_sensor_is_unavailable_for_station_without_flows(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    freezer.move_to(VERDUN.latest_time)
    await serve(VERDUN.routes)
    await set_up_entry(hass, [VERDUN.subentry])

    await _enable(hass, freezer, entity_registry, "sensor.verdun_he_meuse_flow_rate")

    state = hass.states.get("sensor.verdun_he_meuse_flow_rate")
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
    state = hass.states.get(VERDUN_HEIGHT)
    assert state is not None
    assert state.state == str(VERDUN.latest_height)


# Time goes on: the request of the flows waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_flow_failure_leaves_height_available(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    freezer.move_to(BRIMEUX.latest_time)
    flows = FLOWS_PATH.format(code="E540031001")
    routes = BRIMEUX.routes | {flows: Response(429, "text/html", b"")}
    await serve(routes)
    entry = await set_up_entry(hass, [BRIMEUX.subentry])

    await _enable(hass, freezer, entity_registry, BRIMEUX_FLOW)
    # Still failing: logged once.
    freezer.move_to(dt_util.utcnow() + timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert _state(hass, BRIMEUX_FLOW) == STATE_UNAVAILABLE
    assert _state(hass, "sensor.brimeux_canche_height") == str(BRIMEUX.latest_height)
    assert _logs(caplog) == [
        (
            logging.WARNING,
            "Could not get the flow rates of station E540031001: Too many requests"
            " for services/observations.json",
        )
    ]

    caplog.clear()
    routes[flows] = BRIMEUX.routes[flows]
    freezer.move_to(dt_util.utcnow() + timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    # The recorded flows are older than the recorded heights: stale.
    (coordinator,) = entry.runtime_data.observation_coordinators.values()
    assert coordinator.data is not None
    assert Quantity.FLOW in coordinator.data
    assert _logs(caplog) == [
        (logging.INFO, "Got the flow rates of station E540031001 again")
    ]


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


# Time goes on: the request of the flows waits for the spacing to pass.
@pytest.mark.freeze_time(tick=True)
async def test_flows_are_no_longer_requested_when_flow_sensor_is_disabled(
    hass: HomeAssistant,
    serve: Serve,
    freezer: FrozenDateTimeFactory,
    entity_registry: er.EntityRegistry,
) -> None:
    freezer.move_to(BRIMEUX_LATEST_FLOW_TIME)
    requests = await serve(BRIMEUX.routes)
    await set_up_entry(hass, [BRIMEUX.subentry])
    await _enable(hass, freezer, entity_registry, BRIMEUX_FLOW)
    requests.clear()

    entity_registry.async_update_entity(
        BRIMEUX_FLOW, disabled_by=er.RegistryEntryDisabler.USER
    )
    # Not reloaded: the next update leaves the flows out.
    freezer.move_to(dt_util.utcnow() + timedelta(minutes=16))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert [request.path_qs for request in requests] == [
        OBSERVATIONS_PATH.format(code="E540031001")
    ]


@pytest.mark.live
async def test_height_sensor_shows_height_from_vigicrues(
    hass: HomeAssistant, vigicrues_network: None
) -> None:
    await set_up_entry(hass, [BRIMEUX.subentry])

    state = hass.states.get("sensor.brimeux_canche_height")
    assert state is not None
    float(state.state)
    assert state.attributes["observation_time"] <= dt_util.utcnow()

from typing import Any

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant.common import MockConfigEntry

from custom_components.vigicrues_component.const import (
    CONF_OBSERVATION_INTERVAL,
    DOMAIN,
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

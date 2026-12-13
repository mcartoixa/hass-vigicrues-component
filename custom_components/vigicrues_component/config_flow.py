"""Config flow of the Vigicrues Integration."""

from typing import Any

import probatio
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import callback
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaFlowFormStep,
    SchemaOptionsFlowHandler,
)
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)
from homeassistant.loader import async_get_integration
from vigicrues_client import (
    VigicruesBadValueError,
    VigicruesError,
    VigicruesUnknownValueError,
)

from .const import (
    CONF_OBSERVATION_INTERVAL,
    CONF_STATION,
    DEFAULT_OBSERVATION_INTERVAL,
    DOMAIN,
    MAX_OBSERVATION_INTERVAL,
    MIN_OBSERVATION_INTERVAL,
    SUBENTRY_TYPE_STATION,
)
from .coordinator import VigicruesConfigEntry

OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Required(
            CONF_OBSERVATION_INTERVAL, default=DEFAULT_OBSERVATION_INTERVAL
        ): NumberSelector(
            NumberSelectorConfig(
                min=MIN_OBSERVATION_INTERVAL,
                max=MAX_OBSERVATION_INTERVAL,
                step=1,
                unit_of_measurement=UnitOfTime.MINUTES,
                mode=NumberSelectorMode.BOX,
            )
        ),
    }
)

# The form shows the saved options, or the defaults.
OPTIONS_FLOW = {"init": SchemaFlowFormStep(OPTIONS_SCHEMA)}

STATION_SCHEMA = probatio.Schema({probatio.Required(CONF_STATION): TextSelector()})


class VigicruesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow of the Vigicrues Integration.

    The entry has no settings: the stations are added to it afterwards. The
    manifest allows a single entry.
    """

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> SchemaOptionsFlowHandler:
        """Return the options flow: observation interval."""
        return SchemaOptionsFlowHandler(config_entry, OPTIONS_FLOW)

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return the subentry flows: stations."""
        return {SUBENTRY_TYPE_STATION: StationSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the entry, named after the integration."""
        integration = await async_get_integration(self.hass, DOMAIN)
        return self.async_create_entry(title=integration.name, data={})


class StationSubentryFlow(ConfigSubentryFlow):
    """Subentry flow adding a station, from its code."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask for the station code; check it with Vigicrues."""
        entry: VigicruesConfigEntry = self._get_entry()
        # The station is checked with the entry's client.
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="entry_not_loaded")
        errors: dict[str, str] = {}
        if user_input is not None:
            data = entry.runtime_data
            try:
                async with data.throttle:
                    station = await data.client.get_station(
                        user_input[CONF_STATION].strip()
                    )
            except VigicruesBadValueError, VigicruesUnknownValueError:
                errors[CONF_STATION] = "unknown_station"
            except VigicruesError:
                errors["base"] = "cannot_connect"
            else:
                if any(
                    subentry.unique_id == station.code
                    for subentry in entry.subentries.values()
                ):
                    return self.async_abort(reason="already_configured")
                return self.async_create_entry(
                    title=f"{station.name} ({station.river})",
                    data={CONF_STATION: station.code},
                    unique_id=station.code,
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STATION_SCHEMA, user_input),
            errors=errors,
        )

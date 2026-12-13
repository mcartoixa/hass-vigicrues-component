"""Config flow of the Vigicrues Integration."""

from typing import Any

import probatio
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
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
)
from homeassistant.loader import async_get_integration

from .const import (
    CONF_OBSERVATION_INTERVAL,
    DEFAULT_OBSERVATION_INTERVAL,
    DOMAIN,
    MAX_OBSERVATION_INTERVAL,
    MIN_OBSERVATION_INTERVAL,
)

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

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the entry, named after the integration."""
        integration = await async_get_integration(self.hass, DOMAIN)
        return self.async_create_entry(title=integration.name, data={})

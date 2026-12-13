"""Vigicrues Integration: French flood vigilance and river observations."""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from vigicrues_client import VigicruesClient

from .const import REQUEST_SPACING, VIGICRUES_URL
from .throttle import RequestThrottle


@dataclass(frozen=True)
class VigicruesData:
    """Data shared by everything that sends requests to Vigicrues.

    Attributes:
        client: Client of the Vigicrues service.
        throttle: To enter around each call of the client.
    """

    client: VigicruesClient
    throttle: RequestThrottle


type VigicruesConfigEntry = ConfigEntry[VigicruesData]


async def async_setup_entry(hass: HomeAssistant, entry: VigicruesConfigEntry) -> bool:
    """Set up the Vigicrues Integration from a config entry."""
    # Home Assistant's shared session: never closed by the client.
    client = VigicruesClient(async_get_clientsession(hass), base_url=VIGICRUES_URL)
    entry.runtime_data = VigicruesData(client, RequestThrottle(REQUEST_SPACING))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VigicruesConfigEntry) -> bool:
    """Unload a config entry."""
    return True

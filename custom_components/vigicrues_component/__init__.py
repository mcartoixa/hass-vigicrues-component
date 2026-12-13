"""Vigicrues Integration: French flood vigilance and river observations."""

import logging
from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from vigicrues_client import VigicruesClient

from .const import REQUEST_SPACING, VIGICRUES_URL
from .coordinator import (
    ObservationCoordinator,
    VigicruesConfigEntry,
    VigicruesData,
    VigicruesUnreachableError,
    VigilanceCoordinator,
)
from .throttle import RequestThrottle

PLATFORMS = [Platform.SENSOR]

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: VigicruesConfigEntry) -> None:
    """Set up the Vigicrues Integration from a config entry.

    Gets the observations of the first station; those of the others, then the
    vigilance, in the background: the throttle spaces out the requests, setup does
    not wait for all of them. Setup is retried later if Vigicrues cannot be
    reached; a station that fails otherwise is retried at its interval.
    """
    # Home Assistant's shared session: never closed by the client.
    client = VigicruesClient(async_get_clientsession(hass), base_url=VIGICRUES_URL)
    throttle = RequestThrottle(REQUEST_SPACING)
    coordinators = {
        subentry_id: ObservationCoordinator(hass, entry, subentry, client, throttle)
        for subentry_id, subentry in entry.subentries.items()
    }
    vigilance = VigilanceCoordinator(hass, entry, client, throttle)
    pending = list(coordinators.values())
    if pending:
        first = pending.pop(0)
        try:
            await first.async_config_entry_first_refresh()
        except ConfigEntryNotReady as error:
            # The same for every station: retry soon rather than at the interval.
            if isinstance(first.last_exception, VigicruesUnreachableError):
                raise
            _LOGGER.warning(
                "Station %s unavailable until its next update: %s",
                first.subentry.title,
                error,
            )
    entry.runtime_data = VigicruesData(client, throttle, coordinators, vigilance)
    # Stations added or removed, options changed.
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if entry.subentries:
        entry.async_create_background_task(
            hass, _async_refresh(*pending, vigilance), "Vigicrues first refresh"
        )


async def async_unload_entry(hass: HomeAssistant, entry: VigicruesConfigEntry) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


async def _async_refresh(*coordinators: DataUpdateCoordinator[Any]) -> None:
    for coordinator in coordinators:
        await coordinator.async_refresh()


async def _async_reload_entry(hass: HomeAssistant, entry: VigicruesConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

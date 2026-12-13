"""Diagnostics of the Vigicrues Integration: options, state of each station."""

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .const import CONF_STATION
from .coordinator import ObservationCoordinator, VigicruesConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VigicruesConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics of the config entry.

    Nothing to redact: the stations and their observations are public.
    """
    diagnostics = {
        "state": entry.state.value,
        "reason": entry.reason,
        "options": dict(entry.options),
    }
    if entry.state is not ConfigEntryState.LOADED:
        # Setup failed or is retried: no coordinators.
        return diagnostics | {
            "stations": [
                {"code": subentry.data[CONF_STATION], "title": subentry.title}
                for subentry in entry.subentries.values()
            ]
        }
    return diagnostics | {
        "stations": [
            _station_diagnostics(coordinator)
            for coordinator in entry.runtime_data.observation_coordinators.values()
        ]
    }


def _station_diagnostics(coordinator: ObservationCoordinator) -> dict[str, Any]:
    observations = coordinator.data
    return {
        "code": coordinator.station,
        "title": coordinator.subentry.title,
        "last_update_success": coordinator.last_update_success,
        "last_update_success_time": coordinator.last_update_success_time,
        "last_exception": (
            None
            if coordinator.last_exception is None
            else str(coordinator.last_exception)
        ),
        # The series hold thousands of observations: only their size and latest.
        "observations": (
            None
            if observations is None
            else {
                quantity.name.lower(): {
                    "count": len(series.observations),
                    "latest": (
                        None
                        if series.latest is None
                        else {"time": series.latest.time, "value": series.latest.value}
                    ),
                }
                for quantity, series in observations.items()
            }
        ),
    }

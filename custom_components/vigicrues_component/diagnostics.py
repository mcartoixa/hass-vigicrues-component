"""Diagnostics of the Vigicrues Integration: options, stations and vigilance."""

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import TimestampDataUpdateCoordinator

from .const import CONF_STATION
from .coordinator import (
    ObservationCoordinator,
    VigicruesConfigEntry,
    VigilanceCoordinator,
)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: VigicruesConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics of the config entry.

    Nothing to redact: the stations, their observations and vigilance are public.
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
        ],
        "vigilance": _vigilance_diagnostics(entry.runtime_data.vigilance_coordinator),
    }


def _update_diagnostics(
    coordinator: TimestampDataUpdateCoordinator[Any],
) -> dict[str, Any]:
    return {
        "last_update_success": coordinator.last_update_success,
        "last_update_success_time": coordinator.last_update_success_time,
        "last_exception": (
            None
            if coordinator.last_exception is None
            else str(coordinator.last_exception)
        ),
    }


def _station_diagnostics(coordinator: ObservationCoordinator) -> dict[str, Any]:
    observations = coordinator.data
    return {
        "code": coordinator.station,
        "title": coordinator.subentry.title,
        **_update_diagnostics(coordinator),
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


def _vigilance_diagnostics(coordinator: VigilanceCoordinator) -> dict[str, Any]:
    subentries = coordinator.config_entry.subentries
    # No data until the first successful update.
    vigilance = coordinator.data or {}
    return {
        **_update_diagnostics(coordinator),
        # Stations whose river section was looked up: None when in no river section.
        "river_sections": {
            subentries[subentry_id].data[CONF_STATION]: (
                None if river_section is None else river_section.code
            )
            for subentry_id, river_section in coordinator.river_sections.items()
        },
        # The texts are in the attributes of the sensors: only levels and times.
        "levels": {
            section: {
                "level": section_vigilance.level.name.lower(),
                "publication_time": section_vigilance.bulletin.publication_time,
                "next_update_time": section_vigilance.bulletin.next_update_time,
            }
            for section, section_vigilance in vigilance.items()
        },
    }

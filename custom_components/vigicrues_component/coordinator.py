"""Coordinators of the Vigicrues Integration: requests to Vigicrues, on a schedule."""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Final

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import (
    TimestampDataUpdateCoordinator,
    UpdateFailed,
)
from vigicrues_client import (
    ObservationSeries,
    Quantity,
    RiverSection,
    RiverSectionVigilance,
    VigicruesBadValueError,
    VigicruesClient,
    VigicruesConnectionError,
    VigicruesError,
    VigicruesRateLimitError,
)

from .const import (
    CONF_OBSERVATION_INTERVAL,
    CONF_STATION,
    DEFAULT_OBSERVATION_INTERVAL,
    DOMAIN,
    VIGILANCE_INTERVAL,
)
from .throttle import RequestThrottle

_LOGGER = logging.getLogger(__name__)

OBSERVATION_KEYS: Final = {Quantity.HEIGHT: "height", Quantity.FLOW: "flow"}
"""Key of the sensor of each quantity: translation key, end of its unique ID."""
VIGILANCE_KEY: Final = "vigilance"
"""Key of the vigilance sensor: translation key, end of its unique ID."""


class VigicruesUnreachableError(UpdateFailed):
    """Vigicrues could not be reached, or refused the request: too many requests."""


class _FailureLog:
    """Logs the failures of a part of an update once, until it succeeds again.

    Args:
        logger: Logger of the coordinator.
    """

    def __init__(self, logger: logging.Logger) -> None:
        self._logger = logger
        self._failed: set[str] = set()

    def failed(self, key: str, message: str, *args: object) -> None:
        """Log a warning, unless the part already failed at the previous updates."""
        if key not in self._failed:
            self._logger.warning(message, *args)
            self._failed.add(key)

    def succeeded(self, key: str, message: str, *args: object) -> None:
        """Log an information, if the part failed at the previous update."""
        if key in self._failed:
            self._logger.info(message, *args)
            self._failed.discard(key)


def observation_unique_id(station: str, quantity: Quantity) -> str:
    """Return the unique ID of the sensor of a quantity observed at a station."""
    return f"{station}_{OBSERVATION_KEYS[quantity]}"


def vigilance_unique_id(station: str) -> str:
    """Return the unique ID of the vigilance sensor of a station."""
    return f"{station}_{VIGILANCE_KEY}"


@dataclass(frozen=True)
class VigicruesData:
    """Data shared by everything that sends requests to Vigicrues.

    Attributes:
        client: Client of the Vigicrues service.
        throttle: To enter around each call of the client.
        observation_coordinators: Coordinator of the observations of each station,
            by subentry ID.
        vigilance_coordinator: Coordinator of the vigilance of all the stations.
    """

    client: VigicruesClient
    throttle: RequestThrottle
    observation_coordinators: Mapping[str, ObservationCoordinator]
    vigilance_coordinator: VigilanceCoordinator


type VigicruesConfigEntry = ConfigEntry[VigicruesData]


class ObservationCoordinator(
    TimestampDataUpdateCoordinator[Mapping[Quantity, ObservationSeries] | None]
):
    """Latest observations of a station, at the interval of the entry's options.

    The data has the series of each quantity requested: heights, and flow rates
    while their sensor is enabled (Vigicrues sends months of them, more than 1 MB).
    The update fails only when the heights cannot be retrieved: flow rates that
    cannot are left out. The data is `None` while Vigicrues rejects the station
    code: a repair issue asks to remove the station, and the other stations are
    not affected.

    Args:
        hass: Home Assistant.
        entry: The config entry.
        subentry: The station's subentry.
        client: Client of the Vigicrues service.
        throttle: To enter around each call of the client.
    """

    config_entry: VigicruesConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: VigicruesConfigEntry,
        subentry: ConfigSubentry,
        client: VigicruesClient,
        throttle: RequestThrottle,
    ) -> None:
        self.subentry = subentry
        self.station: str = subentry.data[CONF_STATION]
        self._client = client
        self._throttle = throttle
        self._failures = _FailureLog(_LOGGER)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"Vigicrues station {self.station}",
            update_interval=timedelta(
                minutes=entry.options.get(
                    CONF_OBSERVATION_INTERVAL, DEFAULT_OBSERVATION_INTERVAL
                )
            ),
        )

    @property
    def _unknown_station_issue_id(self) -> str:
        return f"unknown_station_{self.station}"

    def _is_flow_sensor_enabled(self) -> bool:
        # Checked at each update: Home Assistant reloads the entry when the sensor
        # is enabled, not when it is disabled.
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id(
            Platform.SENSOR, DOMAIN, observation_unique_id(self.station, Quantity.FLOW)
        )
        entity = None if entity_id is None else registry.async_get(entity_id)
        return entity is not None and not entity.disabled

    async def _async_update_data(self) -> Mapping[Quantity, ObservationSeries] | None:
        try:
            async with self._throttle:
                heights = await self._client.get_observations(self.station)
        except VigicruesBadValueError:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._unknown_station_issue_id,
                config_entry_id=self.config_entry.entry_id,
                config_subentry_id=self.subentry.subentry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="unknown_station",
                translation_placeholders={
                    "station": self.subentry.title,
                    "code": self.station,
                },
            )
            return None
        except (VigicruesConnectionError, VigicruesRateLimitError) as error:
            raise VigicruesUnreachableError(self._failure_message(error)) from error
        except VigicruesError as error:
            raise UpdateFailed(self._failure_message(error)) from error
        ir.async_delete_issue(self.hass, DOMAIN, self._unknown_station_issue_id)
        observations = {Quantity.HEIGHT: heights}
        if self._is_flow_sensor_enabled():
            try:
                async with self._throttle:
                    observations[Quantity.FLOW] = await self._client.get_observations(
                        self.station, Quantity.FLOW
                    )
            except VigicruesError as error:
                self._failures.failed(
                    "flows",
                    "Could not get the flow rates of station %s: %s",
                    self.station,
                    error,
                )
            else:
                self._failures.succeeded(
                    "flows", "Got the flow rates of station %s again", self.station
                )
        return observations

    def _failure_message(self, error: VigicruesError) -> str:
        return f"Could not get the observations of station {self.station}: {error}"


class VigilanceCoordinator(
    TimestampDataUpdateCoordinator[Mapping[str, RiverSectionVigilance]]
):
    """Flood vigilance of the river sections of the stations, every hour.

    Vigicrues does not send the river section of a station with the station: each
    update first looks up the river section of the stations that have none yet, then
    gets the vigilance of each river section once, whatever its number of stations.
    A station whose river section cannot be looked up is tried again at the next
    update. The data has the vigilance of each river section, by code; a river
    section whose vigilance cannot be retrieved is left out. The update fails only
    when Vigicrues cannot be reached.

    Args:
        hass: Home Assistant.
        entry: The config entry.
        client: Client of the Vigicrues service.
        throttle: To enter around each call of the client.
    """

    config_entry: VigicruesConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: VigicruesConfigEntry,
        client: VigicruesClient,
        throttle: RequestThrottle,
    ) -> None:
        self._client = client
        self._throttle = throttle
        self._failures = _FailureLog(_LOGGER)
        self.river_sections: dict[str, RiverSection | None] = {}
        """River section of the stations looked up, by subentry ID: `None` for a
        station in no river section."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name="Vigicrues vigilance",
            update_interval=VIGILANCE_INTERVAL,
        )

    async def _async_update_data(self) -> Mapping[str, RiverSectionVigilance]:
        for subentry_id, subentry in self.config_entry.subentries.items():
            if subentry_id not in self.river_sections:
                await self._async_look_up_river_section(subentry_id, subentry)
        vigilance = {}
        # Each river section once, in the order of the stations.
        for section in dict.fromkeys(
            river_section.code
            for river_section in self.river_sections.values()
            if river_section is not None
        ):
            section_vigilance = await self._async_get_vigilance(section)
            if section_vigilance is not None:
                vigilance[section] = section_vigilance
        return vigilance

    async def _async_look_up_river_section(
        self, subentry_id: str, subentry: ConfigSubentry
    ) -> None:
        station = subentry.data[CONF_STATION]
        try:
            async with self._throttle:
                river_section = await self._client.get_station_river_section(station)
        except (VigicruesConnectionError, VigicruesRateLimitError) as error:
            raise VigicruesUnreachableError(
                f"Could not get the river section of station {station}: {error}"
            ) from error
        except VigicruesBadValueError:
            # The repair issue raised for its observations says it.
            self.logger.debug(
                "Station %s unknown to Vigicrues: no river section", station
            )
            return
        except VigicruesError as error:
            self._failures.failed(
                subentry_id,
                "Could not get the river section of station %s, tried again at the"
                " next update: %s",
                station,
                error,
            )
            return
        self._failures.succeeded(
            subentry_id, "Got the river section of station %s", station
        )
        if river_section is None:
            self.logger.debug(
                "Station %s is in no river section: no vigilance", station
            )
        self.river_sections[subentry_id] = river_section

    async def _async_get_vigilance(self, section: str) -> RiverSectionVigilance | None:
        try:
            async with self._throttle:
                vigilance = await self._client.get_river_section_vigilance(section)
        except (VigicruesConnectionError, VigicruesRateLimitError) as error:
            raise VigicruesUnreachableError(
                f"Could not get the vigilance of river section {section}: {error}"
            ) from error
        except VigicruesError as error:
            self._failures.failed(
                section,
                "Could not get the vigilance of river section %s: %s",
                section,
                error,
            )
            return None
        self._failures.succeeded(
            section, "Got the vigilance of river section %s again", section
        )
        return vigilance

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
)
from .throttle import RequestThrottle

_LOGGER = logging.getLogger(__name__)

OBSERVATION_KEYS: Final = {Quantity.HEIGHT: "height", Quantity.FLOW: "flow"}
"""Key of the sensor of each quantity: translation key, end of its unique ID."""


class VigicruesUnreachableError(UpdateFailed):
    """Vigicrues could not be reached, or refused the request: too many requests."""


def observation_unique_id(station: str, quantity: Quantity) -> str:
    """Return the unique ID of the sensor of a quantity observed at a station."""
    return f"{station}_{OBSERVATION_KEYS[quantity]}"


@dataclass(frozen=True)
class VigicruesData:
    """Data shared by everything that sends requests to Vigicrues.

    Attributes:
        client: Client of the Vigicrues service.
        throttle: To enter around each call of the client.
        observation_coordinators: Coordinator of the observations of each station,
            by subentry ID.
    """

    client: VigicruesClient
    throttle: RequestThrottle
    observation_coordinators: Mapping[str, ObservationCoordinator]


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
        self._flows_failed = False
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
                # Logged once, until they are available again.
                if not self._flows_failed:
                    self.logger.warning(
                        "Could not get the flow rates of station %s: %s",
                        self.station,
                        error,
                    )
                self._flows_failed = True
            else:
                if self._flows_failed:
                    self.logger.info(
                        "Got the flow rates of station %s again", self.station
                    )
                self._flows_failed = False
        return observations

    def _failure_message(self, error: VigicruesError) -> str:
        return f"Could not get the observations of station {self.station}: {error}"

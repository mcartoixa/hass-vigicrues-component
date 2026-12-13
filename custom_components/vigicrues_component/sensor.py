"""Sensors of the Vigicrues Integration: observations and vigilance of each station."""

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.const import UnitOfLength, UnitOfVolumeFlowRate
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from vigicrues_client import (
    Observation,
    Quantity,
    RiverSectionVigilance,
    VigilanceLevel,
)

from .const import CONF_STATION, OBSERVATION_MAX_AGE
from .coordinator import (
    OBSERVATION_KEYS,
    VIGILANCE_KEY,
    ObservationCoordinator,
    VigicruesConfigEntry,
    VigilanceCoordinator,
    observation_unique_id,
    vigilance_unique_id,
)
from .device import station_device_info

# The coordinators send the requests.
PARALLEL_UPDATES = 0

ATTR_OBSERVATION_TIME = "observation_time"
ATTR_RIVER_SECTION = "river_section"
ATTR_RIVER_SECTION_NAME = "river_section_name"
ATTR_COMMENTS = "comments"
ATTR_SITUATION = "situation"
ATTR_GENERAL_COMMENT = "general_comment"
ATTR_PUBLICATION_TIME = "publication_time"
ATTR_NEXT_UPDATE_TIME = "next_update_time"


@dataclass(frozen=True, kw_only=True)
class ObservationSensorEntityDescription(SensorEntityDescription):
    """Description of the sensor of a quantity observed at a station.

    Attributes:
        quantity: Observed quantity.
    """

    quantity: Quantity


HEIGHT = ObservationSensorEntityDescription(
    key=OBSERVATION_KEYS[Quantity.HEIGHT],
    translation_key=OBSERVATION_KEYS[Quantity.HEIGHT],
    quantity=Quantity.HEIGHT,
    # Relative to the zero of the gauge: may be negative.
    device_class=SensorDeviceClass.DISTANCE,
    native_unit_of_measurement=UnitOfLength.METERS,
    state_class=SensorStateClass.MEASUREMENT,
    # Vigicrues sends heights to the centimetre.
    suggested_display_precision=2,
)

FLOW = ObservationSensorEntityDescription(
    key=OBSERVATION_KEYS[Quantity.FLOW],
    translation_key=OBSERVATION_KEYS[Quantity.FLOW],
    quantity=Quantity.FLOW,
    device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
    native_unit_of_measurement=UnitOfVolumeFlowRate.CUBIC_METERS_PER_SECOND,
    state_class=SensorStateClass.MEASUREMENT,
    # Requested only while enabled: Vigicrues sends months of them (more than 1 MB).
    # Unavailable for the stations that do not measure them.
    entity_registry_enabled_default=False,
)

VIGILANCE = SensorEntityDescription(
    key=VIGILANCE_KEY,
    translation_key=VIGILANCE_KEY,
    device_class=SensorDeviceClass.ENUM,
    # From the lowest level to the highest.
    options=[level.name.lower() for level in VigilanceLevel],
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VigicruesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of each station.

    The vigilance sensor of a station is added once its river section is known,
    and not at all for a station in no river section.
    """
    for subentry_id, coordinator in entry.runtime_data.observation_coordinators.items():
        async_add_entities(
            [
                ObservationSensor(coordinator, description)
                for description in (HEIGHT, FLOW)
            ],
            config_subentry_id=subentry_id,
        )

    vigilance = entry.runtime_data.vigilance_coordinator
    added: set[str] = set()

    @callback
    def add_vigilance_sensors() -> None:
        for subentry_id, river_section in vigilance.river_sections.items():
            if river_section is not None and subentry_id not in added:
                added.add(subentry_id)
                async_add_entities(
                    [VigilanceSensor(vigilance, entry.subentries[subentry_id])],
                    config_subentry_id=subentry_id,
                )

    # Called after each update of the vigilance.
    entry.async_on_unload(vigilance.async_add_listener(add_vigilance_sensors))


class ObservationSensor(CoordinatorEntity[ObservationCoordinator], SensorEntity):
    """Latest value of a quantity observed at a station; its time as an attribute.

    Unavailable when the station has no recent observation of the quantity.

    Args:
        coordinator: Coordinator of the station's observations.
        description: Description of the sensor.
    """

    _attr_has_entity_name = True
    entity_description: ObservationSensorEntityDescription

    def __init__(
        self,
        coordinator: ObservationCoordinator,
        description: ObservationSensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = observation_unique_id(
            coordinator.station, description.quantity
        )
        self._attr_device_info = station_device_info(coordinator.subentry)

    @property
    def _latest(self) -> Observation | None:
        observations = self.coordinator.data
        series = (
            None
            if observations is None
            else observations.get(self.entity_description.quantity)
        )
        return None if series is None else series.latest

    @property
    def available(self) -> bool:
        """Whether the latest observation is recent enough."""
        latest = self._latest
        return (
            super().available
            and latest is not None
            and dt_util.utcnow() - latest.time <= OBSERVATION_MAX_AGE
        )

    @property
    def native_value(self) -> float | None:
        """Latest observed value."""
        latest = self._latest
        return None if latest is None else latest.value

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Time of the latest observation."""
        latest = self._latest
        return None if latest is None else {ATTR_OBSERVATION_TIME: latest.time}


class VigilanceSensor(CoordinatorEntity[VigilanceCoordinator], SensorEntity):
    """Flood vigilance level of the river section of a station; texts as attributes.

    The attributes have the river section, the texts of the bulletin of its
    territory and their times. Unavailable when the vigilance of the river section
    could not be retrieved.

    Args:
        coordinator: Coordinator of the vigilance.
        subentry: The station's subentry.
    """

    _attr_has_entity_name = True
    # Long texts, in the bulletin as long as it is current: not worth recording.
    _unrecorded_attributes = frozenset(
        {ATTR_COMMENTS, ATTR_SITUATION, ATTR_GENERAL_COMMENT}
    )
    entity_description = VIGILANCE

    def __init__(
        self, coordinator: VigilanceCoordinator, subentry: ConfigSubentry
    ) -> None:
        super().__init__(coordinator)
        self._subentry_id = subentry.subentry_id
        self._attr_unique_id = vigilance_unique_id(subentry.data[CONF_STATION])
        self._attr_device_info = station_device_info(subentry)

    @property
    def _vigilance(self) -> RiverSectionVigilance | None:
        river_section = self.coordinator.river_sections.get(self._subentry_id)
        # No data until the first successful update.
        vigilance = self.coordinator.data or {}
        return None if river_section is None else vigilance.get(river_section.code)

    @property
    def available(self) -> bool:
        """Whether the vigilance of the river section is known."""
        return super().available and self._vigilance is not None

    @property
    def native_value(self) -> str | None:
        """Vigilance level."""
        vigilance = self._vigilance
        return None if vigilance is None else vigilance.level.name.lower()

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """River section, texts of the bulletin and their times."""
        vigilance = self._vigilance
        return None if vigilance is None else _vigilance_attributes(vigilance)


def _vigilance_attributes(vigilance: RiverSectionVigilance) -> dict[str, Any]:
    bulletin = vigilance.bulletin
    return {
        ATTR_RIVER_SECTION: vigilance.section.code,
        ATTR_RIVER_SECTION_NAME: vigilance.section.name,
        # One paragraph each; none when no river section of the territory is in
        # vigilance: the general comment then says so.
        ATTR_COMMENTS: "\n\n".join(vigilance.comments) or None,
        ATTR_SITUATION: bulletin.situation,
        ATTR_GENERAL_COMMENT: bulletin.general_comment,
        ATTR_PUBLICATION_TIME: bulletin.publication_time,
        ATTR_NEXT_UPDATE_TIME: bulletin.next_update_time,
    }

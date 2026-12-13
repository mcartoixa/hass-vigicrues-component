"""Sensors of the Vigicrues Integration: latest observations of each station."""

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfLength, UnitOfVolumeFlowRate
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from vigicrues_client import Observation, Quantity

from .const import OBSERVATION_MAX_AGE
from .coordinator import (
    OBSERVATION_KEYS,
    ObservationCoordinator,
    VigicruesConfigEntry,
    observation_unique_id,
)
from .device import station_device_info

# The coordinators send the requests.
PARALLEL_UPDATES = 0

ATTR_OBSERVATION_TIME = "observation_time"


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


async def async_setup_entry(
    hass: HomeAssistant,
    entry: VigicruesConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of each station."""
    for subentry_id, coordinator in entry.runtime_data.observation_coordinators.items():
        async_add_entities(
            [
                ObservationSensor(coordinator, description)
                for description in (HEIGHT, FLOW)
            ],
            config_subentry_id=subentry_id,
        )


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

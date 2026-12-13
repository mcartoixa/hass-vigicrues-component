"""Devices of the Vigicrues Integration: one per station."""

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import CONF_STATION, DOMAIN, VIGICRUES_URL


def station_device_info(subentry: ConfigSubentry) -> DeviceInfo:
    """Return the device of a station subentry, linked to the station's page."""
    code = subentry.data[CONF_STATION]
    return DeviceInfo(
        identifiers={(DOMAIN, code)},
        name=subentry.title,
        manufacturer="Vigicrues",
        entry_type=DeviceEntryType.SERVICE,
        configuration_url=f"{VIGICRUES_URL}/station/{code}",
    )

import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

import custom_components.vigicrues_component as component

DOMAIN = "vigicrues_component"
MANIFEST_PATH = Path(component.__file__).parent / "manifest.json"


async def test_integration_is_loaded_as_custom_integration(hass: HomeAssistant) -> None:
    integration = await async_get_integration(hass, DOMAIN)

    assert not integration.is_built_in
    assert integration.name == "Vigicrues Integration"
    assert integration.pkg_path == component.__name__


async def test_integration_version_is_the_manifest_version(hass: HomeAssistant) -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    integration = await async_get_integration(hass, DOMAIN)

    assert str(integration.version) == manifest["version"]

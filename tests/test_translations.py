import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

import custom_components.vigicrues_component as component
from custom_components.vigicrues_component.config_flow import OPTIONS_SCHEMA
from custom_components.vigicrues_component.const import DOMAIN

TRANSLATIONS_PATH = Path(component.__file__).parent / "translations"
LANGUAGES = ["en", "fr"]


def _keys(translations: object, prefix: str = "") -> set[str]:
    if not isinstance(translations, dict):
        return {prefix}
    return {
        key
        for name, value in translations.items()
        for key in _keys(value, f"{prefix}.{name}" if prefix else name)
    }


def test_translations_have_the_same_keys_in_every_language() -> None:
    keys = {
        language: _keys(
            json.loads((TRANSLATIONS_PATH / f"{language}.json").read_text("utf-8"))
        )
        for language in LANGUAGES
    }

    assert keys["fr"] == keys["en"]


# Home Assistant falls back to English for missing texts: the other languages are
# checked against English by the test above.
async def test_options_fields_have_a_label_and_a_description(
    hass: HomeAssistant,
) -> None:
    translations = await async_get_translations(hass, "en", "options", [DOMAIN])

    for field in OPTIONS_SCHEMA.schema:
        for kind in ("data", "data_description"):
            key = f"component.{DOMAIN}.options.step.init.{kind}.{field}"
            assert translations.get(key), key

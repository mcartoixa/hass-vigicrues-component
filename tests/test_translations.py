import json
from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

import custom_components.vigicrues_component as component
from custom_components.vigicrues_component.config_flow import (
    OPTIONS_SCHEMA,
    STATION_SCHEMA,
)
from custom_components.vigicrues_component.const import DOMAIN, SUBENTRY_TYPE_STATION
from custom_components.vigicrues_component.sensor import (
    ATTR_COMMENTS,
    ATTR_GENERAL_COMMENT,
    ATTR_NEXT_UPDATE_TIME,
    ATTR_PUBLICATION_TIME,
    ATTR_RIVER_SECTION,
    ATTR_RIVER_SECTION_NAME,
    ATTR_SITUATION,
    VIGILANCE,
)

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


async def test_station_fields_have_a_label_and_a_description(
    hass: HomeAssistant,
) -> None:
    translations = await async_get_translations(
        hass, "en", "config_subentries", [DOMAIN]
    )

    for field in STATION_SCHEMA.schema:
        for kind in ("data", "data_description"):
            key = (
                f"component.{DOMAIN}.config_subentries.{SUBENTRY_TYPE_STATION}"
                f".step.user.{kind}.{field}"
            )
            assert translations.get(key), key


@pytest.mark.parametrize(
    "key",
    [
        "entry_type",
        "initiate_flow.user",
        "step.user.title",
        "error.cannot_connect",
        "error.unknown_station",
        "abort.already_configured",
        "abort.entry_not_loaded",
    ],
)
async def test_station_flow_texts_are_translated(hass: HomeAssistant, key: str) -> None:
    translations = await async_get_translations(
        hass, "en", "config_subentries", [DOMAIN]
    )

    assert translations.get(
        f"component.{DOMAIN}.config_subentries.{SUBENTRY_TYPE_STATION}.{key}"
    )


async def test_single_instance_abort_is_translated(hass: HomeAssistant) -> None:
    translations = await async_get_translations(hass, "en", "config", [DOMAIN])

    assert translations.get(f"component.{DOMAIN}.config.abort.single_instance_allowed")


@pytest.mark.parametrize(
    "key",
    [
        f"{sensor}.{text}"
        for sensor in ("height", "flow")
        for text in ("name", "state_attributes.observation_time.name")
    ],
)
async def test_sensor_texts_are_translated(hass: HomeAssistant, key: str) -> None:
    translations = await async_get_translations(hass, "en", "entity", [DOMAIN])

    assert translations.get(f"component.{DOMAIN}.entity.sensor.{key}")


@pytest.mark.parametrize(
    "key",
    [
        "name",
        *(f"state.{level}" for level in VIGILANCE.options or ()),
        *(
            f"state_attributes.{attribute}.name"
            for attribute in (
                ATTR_RIVER_SECTION,
                ATTR_RIVER_SECTION_NAME,
                ATTR_COMMENTS,
                ATTR_SITUATION,
                ATTR_GENERAL_COMMENT,
                ATTR_PUBLICATION_TIME,
                ATTR_NEXT_UPDATE_TIME,
            )
        ),
    ],
)
async def test_vigilance_texts_are_translated(hass: HomeAssistant, key: str) -> None:
    translations = await async_get_translations(hass, "en", "entity", [DOMAIN])

    assert translations.get(f"component.{DOMAIN}.entity.sensor.vigilance.{key}")


@pytest.mark.parametrize("language", LANGUAGES)
async def test_unknown_station_issue_shows_station_and_code(
    hass: HomeAssistant, language: str
) -> None:
    translations = await async_get_translations(hass, language, "issues", [DOMAIN])

    title = translations[f"component.{DOMAIN}.issues.unknown_station.title"]
    description = translations[f"component.{DOMAIN}.issues.unknown_station.description"]
    assert "{code}" in title
    assert "{station}" in description
    assert "{code}" in description

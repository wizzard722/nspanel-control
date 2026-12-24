"""The icon Home Assistant shows for an entity."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.nspanel_easy.ha_icons import Icons, async_load, ha_icon

ICONS = Icons(
    platforms={
        "airco": {
            "switch": {"power": {"default": "mdi:power"}},
            "sensor": {"level": {"default": "mdi:gauge", "range": {"0": "mdi:gauge-empty", "50": "mdi:gauge-full"}}},
        }
    },
    domains={
        "switch": {"_": {"default": "mdi:toggle-switch-variant", "state": {"off": "mdi:toggle-switch-variant-off"}}},
        "cover": {"_": {"default": "mdi:window-open"}, "shutter": {"default": "mdi:window-shutter-open"}},
    },
    rules={"fan": "mdi:fan", "unknown": "mdi:alert-circle"},
)


async def test_order(hass: HomeAssistant) -> None:
    registry = er.async_get(hass)
    power = registry.async_get_or_create("switch", "airco", "1", translation_key="power").entity_id
    level = registry.async_get_or_create("sensor", "airco", "2", translation_key="level").entity_id

    def icon(entity: str, state: str, own: str = "", **attributes: str) -> str:
        hass.states.async_set(entity, state, attributes)
        return ha_icon(hass, entity, own, ICONS)

    # The item's own icon, then the entity's, then the integration's, then the domain's, then NSPanel Easy's
    assert icon(power, "on", "mdi:lamp", icon="mdi:fan") == "mdi:lamp"
    assert icon(power, "on", icon="mdi:fan") == "mdi:fan"
    assert icon(power, "on") == "mdi:power"
    assert icon("switch.plain", "on") == "mdi:toggle-switch-variant"
    assert icon("switch.plain", "off") == "mdi:toggle-switch-variant-off"
    assert icon("cover.a", "open", device_class="shutter") == "mdi:window-shutter-open"
    assert icon("cover.a", "open", device_class="gate") == "mdi:window-open"
    assert icon("fan.a", "on") == "mdi:fan"
    assert ha_icon(hass, "fan.missing", "", ICONS) == "mdi:alert-circle"
    # An icon the panel's font lacks is passed over
    assert icon("switch.plain", "on", icon="custom:thing") == "mdi:toggle-switch-variant"
    # Ranges
    assert [icon(level, value) for value in ("10", "50", "-1", "unknown")] == [
        "mdi:gauge-empty",
        "mdi:gauge-full",
        "mdi:gauge",
        "mdi:gauge",
    ]


async def test_load_from_home_assistant(hass: HomeAssistant) -> None:
    hass.config.components.add("light")
    hass.states.async_set("light.a", "off")
    assert ha_icon(hass, "light.a", "", await async_load(hass)) == "mdi:lightbulb-off"

"""The icon Home Assistant shows for an entity, for panels with the custom firmware.

Only an icon set on the entity is in its attributes; the rest the frontend picks from the integrations' icons.json.
This picks the same one (frontend src/data/icons.ts).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.icon import async_get_icons

from .panel_hardware import icon_char
from .preview import async_get_preview_data, entity_icon


@dataclass(frozen=True)
class Icons:
    """What ha_icon() needs, loaded once per configuration sent or preview drawn."""

    platforms: Mapping[str, Any]  # platform -> domain -> translation key -> icons
    domains: Mapping[str, Any]  # domain -> device class or "_" -> icons
    rules: Mapping[str, str]  # NSPanel Easy's own icons, when Home Assistant has none


async def async_load(hass: HomeAssistant) -> Icons:
    return Icons(
        await async_get_icons(hass, "entity"),
        await async_get_icons(hass, "entity_component"),
        (await async_get_preview_data(hass))["icon_rules"],
    )


def _pick(icons: Mapping[str, Any], state: str) -> str:
    """The icon for a state, else for the range its number is in, else the default."""
    if icon := icons.get("state", {}).get(state):
        return str(icon)
    if ranges := icons.get("range"):
        try:
            below = [key for key in ranges if float(key) <= float(state)]
        except ValueError:
            below = []
        if below:
            return str(ranges[max(below, key=float)])
    return str(icons.get("default") or "")


def _candidates(hass: HomeAssistant, state: State, own: str, icons: Icons) -> Iterator[Any]:
    yield own
    yield state.attributes.get("icon")
    entry = er.async_get(hass).async_get(state.entity_id)
    if entry and entry.translation_key:
        keys = icons.platforms.get(entry.platform, {}).get(state.domain, {})
        yield _pick(keys.get(entry.translation_key, {}), state.state)
    classes = icons.domains.get(state.domain, {})
    yield _pick(classes.get(state.attributes.get("device_class")) or classes.get("_", {}), state.state)


def ha_icon(hass: HomeAssistant, entity: str, own: str, icons: Icons) -> str:
    """The item's own icon, else the one Home Assistant shows; the first that the panel's font has."""
    if (state := hass.states.get(entity)) is not None:
        for icon in _candidates(hass, state, own, icons):
            if icon_char(icon):
                return str(icon)
    return entity_icon(state, icons.rules, own)

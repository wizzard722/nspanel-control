"""The HMI editor for the custom firmware: its layout and the changes made in the editor (firmware ADR 0038).

The firmware publishes ``layout/layout.json`` (every page and component). The editor may change only the position,
size, font, theme roles and icon of a component (firmware ADR 0038 and its amendment); those changes are kept here
and exported as the firmware's ``layout/overrides.json``, from which CI builds the display file. The same checks as
the firmware's generator run here, so a saved layout always builds.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .panel_hardware import icon_char

_LOGGER = logging.getLogger(__name__)

LAYOUT_URL = "https://raw.githubusercontent.com/wizzard722/nspanel-custom-firmware/{ref}/layout/layout.json"
# shortcut: the commit of firmware 0.13.21, which has no tag yet; back to CUSTOM_REF once v0.13.21 is released.
LAYOUT_REF = "1ae41dc92efafd9da73d6295092d7b4482510812"
STORE_KEY = "nspanel_easy.custom_layout"
LAYOUT_CACHE: HassKey[dict[str, Any]] = HassKey("nspanel_easy_custom_layout")
EDITABLE = ("x", "y", "w", "h", "font", "bg", "fg", "icon")
BG_ROLES = ("bg", "tile", "nav", "accent")
FG_ROLES = ("text", "muted")
MIN_SIZE = 4


class LayoutError(Exception):
    """The layout cannot be loaded."""


async def async_layout(hass: HomeAssistant) -> dict[str, Any]:
    """The firmware's layout of the pinned release, fetched once."""
    if (cached := hass.data.get(LAYOUT_CACHE)) is not None:
        return cached
    try:
        async with async_get_clientsession(hass).get(
            LAYOUT_URL.format(ref=LAYOUT_REF), timeout=ClientTimeout(total=30)
        ) as response:
            response.raise_for_status()
            layout: dict[str, Any] = await response.json(content_type=None)
    except (ClientError, TimeoutError, ValueError) as err:
        raise LayoutError(str(err)) from err
    hass.data[LAYOUT_CACHE] = layout
    return layout


def _store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, 1, STORE_KEY)


async def async_overrides(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    data = await _store(hass).async_load() or {}
    components: dict[str, dict[str, Any]] = data.get("components") or {}
    return components


async def async_save(hass: HomeAssistant, components: dict[str, dict[str, Any]]) -> None:
    await _store(hass).async_save({"components": components})


def _components(layout: Mapping[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    return {
        f"{page['name']}.{comp['name']}": (page["name"], comp)
        for page in layout.get("pages", [])
        for comp in page.get("components", [])
    }


def check(layout: Mapping[str, Any], overrides: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """What is wrong with the changes, as the firmware's generator would refuse them; [] when they build."""
    screen = layout.get("screen", {})
    width, height = int(screen.get("usable_w", 450)), int(screen.get("h", 320))
    fonts = set(layout.get("fonts", []))
    components = _components(layout)
    problems: list[str] = []
    boxes: dict[str, dict[str, Any]] = {}
    for key, (_page, comp) in components.items():
        change = overrides.get(key) or {}
        boxes[key] = {**comp, **{k: v for k, v in change.items() if k in EDITABLE}}
    for key, change in overrides.items():
        if key not in components:
            problems.append(f"{key}: no such component")
            continue
        if bad := sorted(set(change) - set(EDITABLE)):
            problems.append(f"{key}: only {', '.join(EDITABLE)} can change, not {', '.join(bad)}")
        if "font" in change and change["font"] not in fonts:
            problems.append(f"{key}: unknown font {change['font']}")
        comp = components[key][1]
        for field, roles in (("bg", BG_ROLES), ("fg", FG_ROLES)):
            if field not in change:
                continue
            if comp.get(field) is None:
                problems.append(f"{key}: its {field} colour is fixed, it has no theme role")
            elif change[field] not in roles:
                problems.append(f"{key}: unknown {field} role {change[field]}")
        if "icon" in change:
            if not str(comp.get("font") or "").startswith("Icons"):
                problems.append(f"{key}: not an icon")
            elif not icon_char(change["icon"]):
                problems.append(f"{key}: unknown icon {change['icon']}")
        box = boxes[key]
        try:
            x, y, w, h = (int(box[k]) for k in ("x", "y", "w", "h"))
        except (TypeError, ValueError):
            problems.append(f"{key}: position and size must be whole numbers")
            continue
        if x < 0 or x + w > width:
            problems.append(f"{key}: must stay between x 0 and {width}")
        if y < 0 or y + h > height:
            problems.append(f"{key}: must stay between y 0 and {height}")
        if w < MIN_SIZE or h < MIN_SIZE:
            problems.append(f"{key}: smaller than {MIN_SIZE} x {MIN_SIZE}")
        if not box.get("touch"):
            continue
        page = components[key][0]
        for other_key, other in boxes.items():
            if other_key == key or not other.get("touch") or components[other_key][0] != page:
                continue
            ox, oy, ow, oh = (int(other[k]) for k in ("x", "y", "w", "h"))
            if not (x + w <= ox or ox + ow <= x or y + h <= oy or oy + oh <= y):
                problems.append(f"{key}: overlaps the touch area {other['name']}")
    return problems


def clean(layout: Mapping[str, Any], overrides: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Only real changes: values equal to the firmware's are left out, and so are components without changes."""
    components = _components(layout)
    result: dict[str, dict[str, Any]] = {}
    for key, change in overrides.items():
        base = components.get(key, ("", {}))[1]
        kept = {k: v for k, v in change.items() if base.get(k) != v}
        if kept:
            result[key] = kept
    return result


def overrides_file(components: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """The firmware's layout/overrides.json; an icon goes there as its glyph (txt)."""
    result: dict[str, dict[str, Any]] = {}
    for key in sorted(components):
        change = dict(components[key])
        if "icon" in change:
            change["txt"] = icon_char(change.pop("icon"))
        result[key] = change
    return {"version": 1, "components": result}

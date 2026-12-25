"""Pure functions that turn panel settings into firmware action payloads.

Kept free of Home Assistant imports where possible, so they are easy to test.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Mapping
from typing import Any

from .const import (
    BUTTON_PAGES,
    CHIP_COUNT,
    COLOR_OFF,
    COLOR_ON,
    CONF_BUTTON_PAGES,
    CONF_CHIPS,
    CONF_HOME_VALUES,
    CONF_INDOOR_TEMP,
    CONF_OUTDOOR_TEMP,
    CONF_SHOW_INDOOR,
    CONF_SHOW_OUTDOOR,
    CONF_WEATHER,
    DEFAULT_SETTINGS,
    HOME_VALUE_COUNT,
)
from .icons import is_known_icon

ENTITY_RE = re.compile(r"^[^.]+\.[^.]+$")

# Attribute bindings of the button pages, as in the blueprint.
VALUE_ATTRIBUTES = {
    "light": "brightness",
    "fan": "percentage",
    "cover": "current_position",
    "climate": "current_temperature",
    "humidifier": "current_humidity",
    "automation": "last_triggered",
    "script": "last_triggered",
}
COLOR_ATTRIBUTES = {"light": "rgb_color", "humidifier": "action"}
# Domains whose icon follows the state, so the entity's own icon is not sent.
STATE_ICON_DOMAINS = {"alarm_control_panel", "climate", "cover", "lock", "water_heater"}

# Attribute lookup: (entity_id, attribute) -> value or None.
AttrGetter = Callable[[str, str], Any]


# What still fills a panel without any setting, switched off: an emptied panel starts with this (ADR 0050).
BLANK: dict[str, Any] = {
    CONF_SHOW_OUTDOOR: False,
    CONF_SHOW_INDOOR: False,
    "custom_weather": False,
    "custom_roomcontrol": [],
}


def merge_settings(profile: Mapping[str, Any] | None, overrides: Mapping[str, Any] | None) -> dict[str, Any]:
    """Effective settings of a panel: defaults, then profile, then panel overrides."""
    result = copy.deepcopy(DEFAULT_SETTINGS)
    for layer in (profile or {}, overrides or {}):
        for key, value in layer.items():
            if value is not None:
                result[key] = copy.deepcopy(value)
    return result


def is_entity(value: Any) -> bool:
    return isinstance(value, str) and bool(ENTITY_RE.match(value))


def resolve_weather(settings: Mapping[str, Any], weather_entities: list[str]) -> str:
    weather = settings.get(CONF_WEATHER) or ""
    # No weather page and no outdoor temperature: then the house's weather is not picked by itself (ADR 0050)
    unwanted = settings.get("custom_weather") is False and settings.get(CONF_SHOW_OUTDOOR) is False
    if not weather and weather_entities and not unwanted:
        weather = weather_entities[0]
    return weather


def build_bindings(settings: Mapping[str, Any], weather_entity: str, get_attr: AttrGetter) -> list[dict[str, Any]]:
    """Build the API subscription bindings (entity -> panel component).

    Covers the home page (weather, temperatures, values), chips and button pages.
    """
    items: list[dict[str, Any]] = []

    # Chips
    for index, chip in enumerate(settings.get(CONF_CHIPS, [])[:CHIP_COUNT], start=1):
        if not isinstance(chip, Mapping):
            continue
        items.append(
            {
                "entity": chip.get("entity", ""),
                "page": "chips",
                "component": f"chip{index:02d}",
                "icon": chip.get("icon", ""),
                "icon_color_rgb": chip.get("icon_color"),
                "inverted": bool(chip.get("inverted", False)),
            }
        )

    # Button pages
    for page_index, page in enumerate(settings.get(CONF_BUTTON_PAGES, [])[: len(BUTTON_PAGES)]):
        page_name = BUTTON_PAGES[page_index]
        for btn_index, button in enumerate(page.get("buttons", [])[:8], start=1):
            entity = button.get("entity", "")
            if not is_entity(entity):
                continue
            component = f"button{btn_index:02d}"
            domain = entity.split(".")[0]
            target = {"entity": entity, "page": page_name}
            items.append(
                {
                    **target,
                    "component": component,
                    "icon": button.get("icon", ""),
                    "icon_color_rgb": button.get("icon_color"),
                }
            )
            if domain in VALUE_ATTRIBUTES:
                items.append({**target, "attribute": VALUE_ATTRIBUTES[domain], "component": f"{component}:v"})
            if domain in COLOR_ATTRIBUTES:
                items.append({**target, "attribute": COLOR_ATTRIBUTES[domain], "component": f"{component}:c"})
            state_entity = button.get("state_entity", "")
            if is_entity(state_entity) and state_entity != entity:
                items.append({"entity": state_entity, "page": page_name, "component": f"{component}:s"})
            own_icon = get_attr(entity, "icon")
            if not button.get("icon") and isinstance(own_icon, str) and own_icon.startswith("mdi:"):
                items.append({**target, "attribute": "icon", "component": f"{component}:i"})

    # Home page: weather picture, outdoor and indoor temperature
    outdoor = ""
    if settings.get(CONF_SHOW_OUTDOOR, True):
        outdoor = settings.get(CONF_OUTDOOR_TEMP) or weather_entity
    indoor = (settings.get(CONF_INDOOR_TEMP) or "") if settings.get(CONF_SHOW_INDOOR, True) else ""
    items.append({"entity": weather_entity, "page": "home", "component": "weather"})
    items.append(
        {
            "entity": outdoor,
            "attribute": "temperature" if outdoor and outdoor == weather_entity else "",
            "page": "home",
            "component": "outdoor_temp",
        }
    )
    items.append(
        {
            "entity": indoor,
            "attribute": "current_temperature" if indoor.startswith("climate.") else "",
            "page": "home",
            "component": "indr_temp",
        }
    )

    # Home page values and their units
    for index, value in enumerate(settings.get(CONF_HOME_VALUES, [])[:HOME_VALUE_COUNT], start=1):
        entity = value.get("entity", "")
        if not is_entity(entity):
            continue
        component = f"value{index:02d}"
        items.append(
            {
                "entity": entity,
                "page": "home",
                "component": component,
                "icon": value.get("icon", ""),
                "icon_color_rgb": value.get("icon_color"),
            }
        )
        items.append(
            {"entity": entity, "attribute": "unit_of_measurement", "page": "home", "component": f"{component}:u"}
        )

    return [item for item in items if is_entity(item.get("entity"))]


def subscribe_payload(
    binding: Mapping[str, Any],
    push_id: str,
    get_attr: AttrGetter,
    color_on: list[int] | None = None,
    color_off: list[int] | None = None,
) -> dict[str, Any]:
    """Data for the firmware action api_subscribe, as the blueprint sends it."""
    entity = binding["entity"]
    color = binding.get("icon_color_rgb")
    rgb: list[int] | None = [int(c) for c in color] if isinstance(color, (list, tuple)) and len(color) == 3 else None
    override = binding.get("icon") or ""
    icon_attr = get_attr(entity, "icon")
    attr_icon = (
        icon_attr
        if isinstance(icon_attr, str)
        and icon_attr.startswith("mdi:")
        and entity.split(".")[0] not in STATE_ICON_DOMAINS
        else ""
    )
    return {
        "push_id": push_id,
        "page": binding["page"],
        "component": binding["component"],
        "entity": entity,
        "device_class": get_attr(entity, "device_class") or "",
        "attribute": binding.get("attribute") or "",
        "icon_on": "",
        "icon_off": "",
        "color_on": rgb if rgb is not None else (color_on or COLOR_ON),
        "color_off": rgb if rgb is not None else (color_off or COLOR_OFF),
        "inverted": bool(binding.get("inverted", False)),
        "icon_name": override if is_known_icon(override) else attr_icon,
    }


def buttons_setup_payloads(settings: Mapping[str, Any], friendly_name: Callable[[str], str]) -> list[dict[str, Any]]:
    """Data for the firmware action buttons_setup, one per button page."""
    pages = settings.get(CONF_BUTTON_PAGES, [])
    result = []
    for page_index, page_name in enumerate(BUTTON_PAGES):
        page = pages[page_index] if page_index < len(pages) else {}
        labels, state_values, confirm = [], [], 0
        for btn_index, button in enumerate(page.get("buttons", [])[:8]):
            entity = button.get("entity", "")
            name = button.get("name") or (friendly_name(entity) if is_entity(entity) else "")
            labels.append(str(name or ""))
            state_values.append(button.get("state_value") or "")
            if button.get("confirm"):
                confirm += 2**btn_index
        result.append(
            {
                "page": page_name,
                "page_label": str(page.get("label") or ""),
                "labels": labels,
                "state_values": state_values,
                "confirm": confirm,
                "icon_font": int(settings.get("button_icon_size", 8)),
                "temperature_unit": settings.get("temperature_unit", "°C"),
            }
        )
    return result


def button_pages_mask_command(settings: Mapping[str, Any]) -> list[str]:
    """Which buttons of each button page have an entity (blueprint "Disable empty buttons pages").

    The panel only swipes to, and only shows, button pages whose mask is not 0 (is_buttonpageNN in the TFT).
    """
    pages = settings.get(CONF_BUTTON_PAGES, [])
    items = []
    for page_index, page_name in enumerate(BUTTON_PAGES):
        page = pages[page_index] if page_index < len(pages) else {}
        mask = 0
        for btn_index, button in enumerate(page.get("buttons", [])[:8]):
            if isinstance(button, Mapping) and is_entity(button.get("entity")):
                mask += 2**btn_index
        items.append(f"is_{page_name}={mask}")
    return items


def settings_end_value(own_device_id: str, panel_device_ids: list[str]) -> int:
    """Value of mem.settings_end: the panel count and this panel's position."""
    ids = sorted(panel_device_ids)
    index = ids.index(own_device_id) if own_device_id in ids else len(ids)
    count = max(len(ids), index + 1)
    return min(count, 255) * 256 + min(index, 254)


def short_click_action(
    entity_id: str, state: str | None, supported_features: int = 0, automation_action: str = "toggle"
) -> str:
    """Action for a short click on a button, as the blueprint chooses it."""
    domain = entity_id.split(".")[0]
    if domain == "automation" and automation_action == "trigger":
        return "automation.trigger"
    if domain == "cover" and state in ("opening", "closing") and not supported_features & 4:
        return "cover.stop_cover"
    if domain in ("cover", "fan", "humidifier", "input_boolean", "light", "remote", "switch", "automation"):
        return f"{domain}.toggle"
    if domain == "group":
        if state == "on":
            return "homeassistant.turn_off"
        if state == "off":
            return "homeassistant.turn_on"
        return "homeassistant.update_entity"
    if domain in ("button", "input_button"):
        return f"{domain}.press"
    if domain == "lawn_mower":
        return "lawn_mower.pause" if state in ("mowing", "returning") else "lawn_mower.start_mowing"
    if domain == "lock":
        return "lock.unlock" if state == "locked" else "lock.lock"
    if domain in ("scene", "script"):
        return f"{domain}.turn_on"
    if domain == "media_player":
        return "media_player.media_play_pause"
    if domain == "timer":
        return "timer.pause" if state == "active" else "timer.start"
    if domain == "vacuum":
        return "vacuum.pause" if state in ("cleaning", "returning") else "vacuum.start"
    return "homeassistant.update_entity"


def find_home_button(settings: Mapping[str, Any], page: str, component: str) -> dict[str, Any] | None:
    """The home page's own button behind a click (button01-07 on page home)."""
    if page != "home" or not component.startswith("button"):
        return None
    try:
        index = int(component[len("button") :]) - 1
    except ValueError:
        return None
    buttons = settings.get("home_buttons", [])
    return dict(buttons[index]) if 0 <= index < len(buttons) and isinstance(buttons[index], Mapping) else None


def find_button(settings: Mapping[str, Any], page: str, component: str) -> dict[str, Any] | None:
    """The configured button behind a click on a button page."""
    if page not in BUTTON_PAGES or not component.startswith("button"):
        return None
    try:
        btn_index = int(component[len("button") :]) - 1
    except ValueError:
        return None
    pages = settings.get(CONF_BUTTON_PAGES, [])
    page_index = BUTTON_PAGES.index(page)
    if page_index >= len(pages):
        return None
    buttons = pages[page_index].get("buttons", [])
    if not 0 <= btn_index < len(buttons):
        return None
    button = buttons[btn_index]
    return button if is_entity(button.get("entity")) else None

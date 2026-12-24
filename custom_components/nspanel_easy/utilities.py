"""The utilities page (energy dashboard): groups with two values, an icon, a label and a flow line.

As the blueprint: the home page shows the utilities icon when the page is on; when the panel opens the page, the
integration sends the title and every group (constructor); while it is open, a change of a group's value or line
reference sends that group again. The firmware action ``utilities_group_refresh`` draws the values and moves the
line (direction -3, 0 or 3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant

from .entity_pages import UNAVAILABLE, _escape, format_value
from .panel_hardware import CONF_HOME_ICONS, Call, icon_char
from .settings import is_entity

CONF_UTILITIES = "utilities"
PAGE = "utilities"
GROUPS = ("grid", "group01", "group02", "group03", "group04", "group05", "group06", "home")
DEFAULT_COLOR = [192, 192, 192]
DEFAULT_GROUPS: dict[str, dict[str, Any]] = {
    "grid": {"label": "Grid", "icon": "mdi:transmission-tower"},
    "home": {"label": "Home", "icon": "mdi:home-lightning-bolt-outline"},
}
DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "title": "Utilities Dashboard",
    "icon": "mdi:gauge",
    "home_icon": "mdi:gauge",
    "home_icon_color": [200, 204, 200],
    "cursor_width": 255,
}
GAUGE = ""  # mdi:gauge


def utilities(settings: Mapping[str, Any]) -> dict[str, Any]:
    """The utilities settings with the blueprint's defaults filled in."""
    own = settings.get(CONF_UTILITIES) or {}
    config = {**DEFAULTS, **{k: v for k, v in own.items() if k != "groups" and v is not None}}
    # Older imports kept only the home icon flag.
    if not own.get("enabled") and (settings.get(CONF_HOME_ICONS) or {}).get("utilities"):
        config["enabled"] = True
    own_groups = own.get("groups") or {}
    config["groups"] = {
        name: {"color": DEFAULT_COLOR, **DEFAULT_GROUPS.get(name, {}), **(own_groups.get(name) or {})}
        for name in GROUPS
    }
    return config


def enabled(settings: Mapping[str, Any]) -> bool:
    return bool(utilities(settings)["enabled"])


def rgb565(color: Any) -> int:
    red, green, blue = _color(color)
    return ((red >> 3) << 11) + ((green >> 2) << 5) + (blue >> 3)


def _color(color: Any) -> list[int]:
    if isinstance(color, (list, tuple)) and len(color) == 3:
        return [max(0, min(255, int(c))) for c in color]
    return list(DEFAULT_COLOR)


def entities(settings: Mapping[str, Any]) -> list[str]:
    """Entities whose change refreshes the open page: the values and the line references."""
    found: list[str] = []
    for group in utilities(settings)["groups"].values():
        for key in ("value1", "value2", "line_ref"):
            if is_entity(group.get(key)) and group[key] not in found:
                found.append(group[key])
    return found


def boot_call(settings: Mapping[str, Any]) -> Call:
    """The utilities icon on the home page."""
    config = utilities(settings)
    return (
        "icon",
        {
            "page": "home",
            "id": "bt_utilities",
            "icon": icon_char(config["home_icon"]) or GAUGE,
            "icon_color": _color(config["home_icon_color"]),
            "visible": bool(config["enabled"]),
        },
    )


def _value(hass: HomeAssistant, entity: Any, compact: bool) -> str:
    if not is_entity(entity):
        return ""
    state = hass.states.get(entity)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return ""
    text = format_value(hass, state, compact)
    return "" if text == UNAVAILABLE else text


def _direction(hass: HomeAssistant, group: Mapping[str, Any]) -> int:
    reference = group.get("line_ref")
    state = hass.states.get(str(reference)) if is_entity(reference) else None
    try:
        value = float(state.state) if state is not None else 0.0
    except ValueError:
        value = 0.0
    sign = (value > 0) - (value < 0)
    return sign * (-3 if group.get("line_inverted") else 3)


def page_calls(
    hass: HomeAssistant, settings: Mapping[str, Any], *, constructor: bool = True, changed: str | None = None
) -> list[Call]:
    """What the blueprint sends when the utilities page opens, or when one of its entities changes."""
    config = utilities(settings)
    compact = bool(settings.get("compact_unit_display"))
    calls: list[Call] = []
    if constructor:
        title_icon = icon_char(config["icon"]) or GAUGE
        calls.append(
            (
                "component_text_list",
                {
                    "page": "mem",
                    "id": "command",
                    "txt_list": [f'title_icon.txt="{title_icon}"', f'title.txt="{_escape(str(config["title"]))}"'],
                },
            )
        )
    for name, group in config["groups"].items():
        refs = [group.get(k) for k in ("value1", "value2", "line_ref")]
        if not constructor and changed not in refs:
            continue
        color = rgb565(group.get("color"))
        char = icon_char(group.get("icon")) if constructor else ""
        label = str(group.get("label") or "") if constructor else ""
        value1_on = is_entity(group.get("value1")) and (constructor or changed == group.get("value1"))
        value2_on = is_entity(group.get("value2")) and (constructor or changed == group.get("value2"))
        if char:
            icon_data = {"page": PAGE, "id": f"{name}_icon", "icon": char, "icon_color": _color(group.get("color"))}
            calls.append(("icon", {**icon_data, "visible": True}))
        if label:
            commands = [f'{name}_label.txt="{_escape(label)}"', f"{name}_label.pco={color}", f"vis {name}_label,1"]
            calls.append(("component_text_list", {"page": "mem", "id": "command", "txt_list": commands}))
        if value1_on or value2_on:
            calls.append(
                (
                    "utilities_group_refresh",
                    {
                        "group_id": name,
                        "value1": _value(hass, group.get("value1"), compact) if value1_on else "",
                        "value2": _value(hass, group.get("value2"), compact) if value2_on else "",
                        "direction": _direction(hass, group),
                        "constructor": constructor,
                    },
                )
            )
            if constructor:
                for on, component in ((value1_on, name), (value2_on, f"{name}b")):
                    if on:
                        commands = [f"{component}.pco={color}", f"vis {component},1"]
                        calls.append(("component_text_list", {"page": "mem", "id": "command", "txt_list": commands}))
        if constructor and name != "grid" and (char or label or value1_on or value2_on):
            commands = [f"{name}_line.bco={color}", f"{name}_line.bco1={color}"]
            width = config.get("cursor_width")
            if isinstance(width, int) and width != 255:
                commands.append(f"{name}_line.wid={width}")
            commands.append(f"vis {name}_line,1")
            calls.append(("component_text_list", {"page": "mem", "id": "command", "txt_list": commands}))
    return calls

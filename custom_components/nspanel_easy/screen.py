"""Screensaver, wake-up sensors, the notification icon and the home page display options, as the blueprint sends them.

All of these are values the panel keeps in its memory page (``mem``); the panel uses them by itself.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .panel_hardware import CONF_HOME_BUTTONS, Call, icon_char
from .settings import is_entity

CONF_SCREENSAVER = "screensaver"
CONF_WAKE_UP = "wake_up_sensors"
CONF_NOTIFICATION = "notification"
CONF_CHIP_FONT = "chip_font"
CONF_CALENDAR_LEAD = "chip_calendar_lead"
CONF_UNAVAILABLE = "unavailable_behavior"
CONF_OUTDOOR_FONT = "outdoor_temp_font"
CONF_HIDE_ZERO = "values_hide_zero"

TIME_FONTS = (6, 11, 12)  # 72, 112 and 188 px
CHIP_FONTS = (7, 8)  # 24 and 32 px
OUTDOOR_FONTS = tuple(range(7))  # 16 to 72 px
UNAVAILABLE_OFF, UNAVAILABLE_GREY, UNAVAILABLE_HIDE = 0, 1, 2
WAKE_UP_MAX = 16

DEFAULT_SCREENSAVER: dict[str, Any] = {
    "show_time": False,
    "time_font": 6,
    "time_color": [64, 64, 64],
    "background": [0, 0, 0],
}
DEFAULT_NOTIFICATION: dict[str, Any] = {
    "icon": "mdi:email",
    "color_read": [200, 204, 200],
    "color_unread": [248, 0, 0],
}


def _color(value: Any, default: list[int]) -> list[int]:
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return [int(c) for c in value]
    return list(default)


def _choice(value: Any, options: tuple[int, ...] | None, default: int) -> int:
    """``value`` as a whole number when it is one of ``options`` (any number when None), else ``default``."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if options is None or number in options else default


def wake_up_sensors(settings: Mapping[str, Any]) -> list[str]:
    sensors = settings.get(CONF_WAKE_UP) or []
    if isinstance(sensors, str):
        sensors = [sensors]
    return [str(s) for s in sensors if is_entity(s)][:WAKE_UP_MAX]


def wake_up_bindings(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """API subscriptions of the wake-up sensors: the panel wakes up while any of them is on."""
    return [
        {"entity": sensor, "page": "wakeup", "component": f"sensor{index:02d}"}
        for index, sensor in enumerate(wake_up_sensors(settings), start=1)
    ]


def simple_names(settings: Mapping[str, Any], friendly_name: Callable[[str], str]) -> list[str]:
    """Names of the tiles of the simple home page: the button's name, else the entity's name."""
    names = []
    for button in (settings.get(CONF_HOME_BUTTONS) or [])[:6]:
        entity = str(button.get("entity") or "")
        name = button.get("name")
        names.append(str(name) if name else (friendly_name(entity) if is_entity(entity) else ""))
    return names


def boot_calls(settings: Mapping[str, Any], embedded_indoor: bool, friendly_name: Callable[[str], str]) -> list[Call]:
    """The values the blueprint sends at boot for the screensaver, the notification icon and the home page."""
    saver = {**DEFAULT_SCREENSAVER, **(settings.get(CONF_SCREENSAVER) or {})}
    note = {**DEFAULT_NOTIFICATION, **(settings.get(CONF_NOTIFICATION) or {})}
    read = _color(note["color_read"], DEFAULT_NOTIFICATION["color_read"])
    notification_icon = {
        "page": "home",
        "id": "bt_notific",
        "icon": icon_char(note["icon"]) or icon_char(DEFAULT_NOTIFICATION["icon"]),
        "icon_color": read,
        "visible": False,  # the panel shows it when there is a notification
    }
    return [
        _val("screensaver_display_time", int(bool(saver["show_time"]))),
        _val("screensaver_time_font", _choice(saver["time_font"], TIME_FONTS, 6)),
        _mem_color("screensaver_bco", _color(saver["background"], DEFAULT_SCREENSAVER["background"])),
        _mem_color("screensaver_pco", _color(saver["time_color"], DEFAULT_SCREENSAVER["time_color"])),
        _mem_color("notification_icon_color_normal", read),
        _mem_color(
            "notification_icon_color_unread", _color(note["color_unread"], DEFAULT_NOTIFICATION["color_unread"])
        ),
        ("icon", notification_icon),
        _val("chip_font", _choice(settings.get(CONF_CHIP_FONT), CHIP_FONTS, 7)),
        _val("chip_calendar_lead", max(0, _choice(settings.get(CONF_CALENDAR_LEAD), None, 0))),
        _val("unavailable_behavior", _choice(settings.get(CONF_UNAVAILABLE), (0, 1, 2), UNAVAILABLE_GREY)),
        _val("outdoor_temp_font", _choice(settings.get(CONF_OUTDOOR_FONT), OUTDOOR_FONTS, 4)),
        _val("home_values_hide_zero", int(bool(settings.get(CONF_HIDE_ZERO)))),
        _val("embedded_indoor_temperature", int(embedded_indoor)),
        (
            "component_text_list",
            {"page": "mem", "id": "home_simple_names", "txt_list": simple_names(settings, friendly_name)},
        ),
    ]


def _val(component: str, value: int) -> Call:
    return "component_val", {"page": "mem", "id": component, "val": value}


def _mem_color(component: str, color: list[int]) -> Call:
    return "component_color", {"page": "mem", "id": component, "color": color}

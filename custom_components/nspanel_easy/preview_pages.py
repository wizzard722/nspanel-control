"""The live preview of the pages that the integration fills with firmware actions (weather, utilities, ...).

For the home, button and entity pages the preview knows what each part shows (preview.py). The other pages are
filled with the same actions the integration sends to the panel; here those actions are played on the TFT
layout instead of on the panel, so the preview and the panel cannot drift apart.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from .icons import icon_names
from .panel_hardware import Call

GLYPH_BASE = 0xE000
WEATHER_PAGES = ("weather01", "weather02", "weather03", "weather04", "weather05")
RELATIVE_DAYS = ("today", "tomorrow", "in_2_days", "in_3_days", "in_4_days")
# Pixel heights of the screensaver time fonts (screen.TIME_FONTS).
TIME_FONT_SIZES = {6: 72, 11: 112, 12: 188}

Put = Callable[..., None]
_TXT = re.compile(r'^(?P<id>\w+)\.txt="(?P<text>(?:[^"\\]|\\.)*)"$')
_NUM = re.compile(r"^(?P<id>\w+)\.(?P<attr>pco|bco|bco1)=(?P<value>\d+)$")
_VIS = re.compile(r"^vis (?P<id>\w+),(?P<on>[01])$")


def glyph_icon(text: str) -> str | None:
    """mdi:<name> for one character of the panel's icon font, else None."""
    if len(text) != 1:
        return None
    index = ord(text) - GLYPH_BASE
    names = icon_names()
    return f"mdi:{names[index]}" if 0 <= index < len(names) else None


def rgb565_hex(value: int) -> str:
    """#rrggbb for a Nextion RGB565 colour."""
    red, green, blue = (value >> 11) & 0x1F, (value >> 5) & 0x3F, value & 0x1F
    return f"#{red * 255 // 31:02x}{green * 255 // 63:02x}{blue * 255 // 31:02x}"


def rgb_hex(color: Any) -> str | None:
    if isinstance(color, (list, tuple)) and len(color) == 3:
        return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(c))) for c in color))
    return None


def _text_or_icon(put: Put, component: str, text: str) -> None:
    if icon := glyph_icon(text):
        put(component, icon=icon)
    else:
        put(component, text=text)


def _command(put: Put, hide: Callable[[str], None], command: str) -> None:
    """One Nextion command of the blueprint's "mem.command" (text, colour, visibility)."""
    if match := _TXT.match(command):
        _text_or_icon(put, match["id"], match["text"].replace('\\"', '"'))
    elif match := _NUM.match(command):
        color = rgb565_hex(int(match["value"]))
        put(match["id"], **({"color": color} if match["attr"] == "pco" else {"fill": color}))
    elif match := _VIS.match(command):
        if match["on"] == "1":
            put(match["id"])
        else:
            hide(match["id"])


def play(
    page: str, calls: Iterable[Call], put: Put, hide: Callable[[str], None], picture_url: Callable[[int], str]
) -> None:
    """Draw the firmware actions of one page."""
    for action, data in calls:
        target, component = data.get("page"), str(data.get("id", ""))
        if action == "component_text_list" and target == page:
            _text_or_icon(put, component, str((data.get("txt_list") or [""])[0]))
        elif action == "component_text_list" and target == "mem" and component == "command":
            for command in data.get("txt_list") or []:
                _command(put, hide, str(command))
        elif action == "icon" and target == page:
            if data.get("visible", True):
                put(component, icon=glyph_icon(str(data.get("icon", ""))) or "", color=rgb_hex(data.get("icon_color")))
            else:
                hide(component)
        elif action == "component_color" and target == page:
            put(component, color=rgb_hex(data.get("color")))
        elif action == "component_val" and target == "mem" and component == "weather_icon":
            put("weather_icon", picture=picture_url(int(data["val"])))
        elif action == "components_visibility" and target == page:
            for name in data.get("ids") or []:
                if data.get("visible"):
                    put(str(name))
                else:
                    hide(str(name))
        elif action == "utilities_group_refresh":
            group = str(data.get("group_id", ""))
            if data.get("value1"):
                put(group, text=str(data["value1"]))
            if data.get("value2"):
                put(f"{group}b", text=str(data["value2"]))


def weather_extras(
    put: Put, page: str, now: datetime, words: Mapping[str, str], date: Callable[[datetime], str]
) -> None:
    """What the firmware writes itself on a weather page: the relative day, the date and the page dots."""
    index = WEATHER_PAGES.index(page)
    put("day", text=words.get(f"relative_day.{RELATIVE_DAYS[index]}", ""))
    put("date", text=date(now + timedelta(days=index)))
    put("page_index", text="".join("●" if i == index else "○" for i in range(len(WEATHER_PAGES))))


def screensaver(
    put: Put, settings: Mapping[str, Any], now: datetime, defaults: Mapping[str, Any], time_format: str
) -> str:
    """The screensaver: the time when it shows the time; returns the background colour.

    The 72 px font fits the time on one line; the bigger fonts put the hours above the minutes.
    """
    saver = {**defaults, **(settings.get("screensaver") or {})}
    background = rgb_hex(saver.get("background")) or "#000000"
    if saver.get("show_time"):
        color = rgb_hex(saver.get("time_color")) or "#404040"
        size = TIME_FONT_SIZES.get(int(saver.get("time_font") or 6), 72)
        if size == TIME_FONT_SIZES[6]:
            put("text", text=now.strftime(time_format.replace(" %p", "")).strip(), color=color, size=size)
        else:
            hour = "%I" if "%p" in time_format else "%H"
            put("time_hour", text=now.strftime(hour), color=color, size=size)
            put("time_minute", text=now.strftime("%M"), color=color, size=size)
        if "%p" in time_format:
            put("time_meridiem", text=now.strftime("%p"), color=color)
    return background

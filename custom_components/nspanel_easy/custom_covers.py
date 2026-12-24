"""Curtains, screens and awnings on the custom firmware: in their button and on a page of their own (firmware ADR 0052).

Positions are those of Home Assistant: 100 is open. Pure functions.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from . import custom_firmware as cf
from .custom_details import Button

SLOT_ACTION, PAGE_ACTION = "slot_cover", "cover"
COVER_PAGE = "46"  # its number in the page event
NO_POSITION = -1

# cover supported features
FEATURE_OPEN = 1
FEATURE_CLOSE = 2
FEATURE_POSITION = 4
FEATURE_STOP = 8

STYLES = {"curtain": "curtain", "drape": "curtain", "awning": "awning"}  # device class -> how it is drawn
BUTTONS = {  # number in the detail event -> feature, service
    1: (FEATURE_OPEN, "cover.open_cover"),
    2: (FEATURE_STOP, "cover.stop_cover"),
    3: (FEATURE_CLOSE, "cover.close_cover"),
}
MOVING = {"opening": 1, "closing": 3}


def _features(value: Any) -> int:
    return int(value or 0)


def position(value: Any) -> int:
    number = cf.as_number(value)
    return NO_POSITION if number is None else max(0, min(100, round(number)))


def style(device_class: Any) -> str:
    return STYLES.get(str(device_class), "screen")


def covered(level: int, shape: str) -> int:
    """How much is covered at a position: an awning covers when it is out (100)."""
    return level if shape == "awning" else 100 - level


def slides(button: Mapping[str, Any], get_attr: cf.AttrGetter) -> bool:
    """Whether a slide over the button moves its cover. Not when it asks first: sliding would skip the question."""
    entity = str(button.get("entity") or "")
    return (
        entity.startswith("cover.")
        and not button.get("confirm")
        and position(get_attr(entity, "current_position")) != NO_POSITION
        and bool(_features(get_attr(entity, "supported_features")) & FEATURE_POSITION)
    )


def slot_calls(settings: Mapping[str, Any], get_attr: cf.AttrGetter) -> list[cf.Call]:
    """The cover of every slot; position -1 when it has none."""
    buttons = {(page, slot): button for page, slot, button in cf.used_slots(settings)}
    calls: list[cf.Call] = []
    for page, slot in cf.all_slots(settings):
        button = buttons.get((page, slot), {})
        entity = str(button.get("entity") or "")
        cover = entity.startswith("cover.")
        data = {
            "page": page,
            "slot": slot,
            "position": position(get_attr(entity, "current_position")) if cover else NO_POSITION,
            "style": style(get_attr(entity, "device_class") if cover else None),
            "slide": slides(button, get_attr),
        }
        calls.append((SLOT_ACTION, data))
    return calls


def page_call(entity: str, title: str, state: str, text: str, attributes: Mapping[str, Any], show: bool) -> cf.Call:
    """The page of a cover; with ``show`` the panel opens it."""
    features = _features(attributes.get("supported_features"))
    level = position(attributes.get("current_position"))
    data = {
        "key": entity,
        "title": title,
        "state": text,
        "position": level,
        "style": style(attributes.get("device_class")),
        "slide": bool(features & FEATURE_POSITION) and level != NO_POSITION,
        "buttons": sum(1 << (number - 1) for number, (feature, _service) in BUTTONS.items() if features & feature),
        "active": MOVING.get(state, 0),
        "show": show,
    }
    return (PAGE_ACTION, data)


def button_number(place: int, shape: str) -> int:
    """What the upper (0), middle and lower button does: the upper one always takes the fabric away."""
    return 3 - place if shape == "awning" else place + 1


def drawn_tap(name: str, attributes: Mapping[str, Any]) -> dict[str, Any] | None:
    """The panel's ``detail`` event for a part of the drawn page; None: it does nothing."""
    if not (match := re.fullmatch(r"(?:[it]_)?c([012])", name)):
        return None
    return {"action": "short", "index": button_number(int(match[1]), style(attributes.get("device_class")))}


def set_position(value: Any) -> Button | None:
    """The position the finger chose."""
    level = position(value)
    return None if level == NO_POSITION else Button("", "position", "cover.set_cover_position", {"position": level})


def tap(data: Mapping[str, Any], attributes: Mapping[str, Any]) -> Button | None:
    """What a touch on the page of a cover does (the ``detail`` event); None: nothing, or the cover cannot do it."""
    features = _features(attributes.get("supported_features"))
    if data.get("action") == "set":
        return set_position(data.get("value")) if features & FEATURE_POSITION else None
    try:
        feature, service = BUTTONS[int(data.get("index", 0))]
    except (KeyError, TypeError, ValueError):
        return None
    return Button("", "", service, {}) if features & feature else None

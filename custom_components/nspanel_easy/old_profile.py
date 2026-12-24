"""A panel that moved from NSPanel Easy to the custom firmware still has its old profile (ADR 0049).

Pure functions: is a profile made for NSPanel Easy, and what of it still works on the custom firmware.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

from . import utilities as ut
from .climate_page import CONF_CALIBRATION, CONF_CLIMATE_BUTTON_FONT, CONF_CLIMATE_BUTTONS, CONF_USE_REFERENCE
from .const import (
    CONF_BACK_FONT,
    CONF_DATE_COLOR,
    CONF_DETAILS_DEBOUNCE,
    CONF_DETAILS_INTERVAL,
    CONF_ICON_COLOR_OFF,
    CONF_ICON_COLOR_ON,
    CONF_ICON_SIZE,
    CONF_INDOOR_ICON,
    CONF_INDOOR_ICON_COLOR,
    CONF_MEDIA_DELAY,
    CONF_MEDIA_INTERVAL,
    CONF_SUN_ZONE,
    CONF_TIME_COLOR,
)
from .entity_pages import CONF_ENTITIES_ICON, CONF_ENTITY_PAGES_ALIGNMENT
from .home_values import CONF_INDOOR_COLOR, CONF_OUTDOOR_COLOR
from .page_values import CONF_HUMIDIFIER_VALUES, CONF_WATER_HEATER_VALUES
from .panel_hardware import CONF_HOME_BUTTONS_FONT, CONF_HOME_ICONS
from .screen import (
    CONF_CALENDAR_LEAD,
    CONF_CHIP_FONT,
    CONF_HIDE_ZERO,
    CONF_NOTIFICATION,
    CONF_OUTDOOR_FONT,
    CONF_UNAVAILABLE,
)

# The settings the custom firmware does nothing with, by what the page says is lost. Not the screensaver: a room
# template fills that in for any firmware, so it does not tell an old profile.
UNUSED: dict[str, tuple[str, ...]] = {
    "looks": (
        CONF_HOME_ICONS,
        CONF_DATE_COLOR,
        CONF_TIME_COLOR,
        CONF_OUTDOOR_COLOR,
        CONF_INDOOR_COLOR,
        CONF_INDOOR_ICON,
        CONF_INDOOR_ICON_COLOR,
        CONF_ICON_COLOR_ON,
        CONF_ICON_COLOR_OFF,
        CONF_ICON_SIZE,
        CONF_BACK_FONT,
        CONF_CLIMATE_BUTTON_FONT,
        CONF_HOME_BUTTONS_FONT,
        CONF_CHIP_FONT,
        CONF_OUTDOOR_FONT,
        CONF_ENTITIES_ICON,
        CONF_ENTITY_PAGES_ALIGNMENT,
        CONF_NOTIFICATION,
    ),
    "climate": (
        CONF_CLIMATE_BUTTONS,
        CONF_CALIBRATION,
        CONF_USE_REFERENCE,
        CONF_WATER_HEATER_VALUES,
        CONF_HUMIDIFIER_VALUES,
    ),
    "behavior": (
        CONF_SUN_ZONE,
        CONF_DETAILS_DEBOUNCE,
        CONF_DETAILS_INTERVAL,
        CONF_MEDIA_INTERVAL,
        CONF_MEDIA_DELAY,
        CONF_CALENDAR_LEAD,
        CONF_UNAVAILABLE,
        CONF_HIDE_ZERO,
    ),
}


def is_old(profile: Mapping[str, Any]) -> bool:
    """Taken over from the blueprint, or with settings that only NSPanel Easy uses."""
    return "blueprint" in profile or bool(lost(profile["settings"]))


def clean(settings: Mapping[str, Any]) -> dict[str, Any]:
    """Only what works on the custom firmware; a utilities page without any value goes too."""
    drop = {key for keys in UNUSED.values() for key in keys} | {ut.CONF_UTILITIES}
    result = {key: copy.deepcopy(value) for key, value in settings.items() if key not in drop}
    if ut.enabled(settings) and ut.entities(settings):
        # "enabled" can come from the home icons, which are dropped
        result[ut.CONF_UTILITIES] = {**copy.deepcopy(settings.get(ut.CONF_UTILITIES) or {}), "enabled": True}
    return result


def lost(settings: Mapping[str, Any]) -> list[str]:
    """What goes with the old profile, as the page names it."""
    found = [name for name, keys in UNUSED.items() if any(settings.get(k) not in (None, "", [], {}) for k in keys)]
    if ut.enabled(settings) and not ut.entities(settings):
        found.insert(0, "utilities")
    return found

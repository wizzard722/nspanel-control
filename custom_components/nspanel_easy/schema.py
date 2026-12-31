"""Validation of settings that the NSPanels page sends, and the parts of the settings it edits."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.helpers import config_validation as cv

from . import actions as act
from .climate_page import (
    CHIP_ACTIVE_ONLY,
    CHIP_ALWAYS,
    CHIP_NEVER,
    CLIMATE_BUTTONS,
    CONF_CALIBRATION,
    CONF_CLIMATE,
    CONF_CLIMATE_BUTTON_FONT,
    CONF_CLIMATE_BUTTONS,
    CONF_CLIMATE_CHIP,
    CONF_USE_REFERENCE,
)
from .const import (
    BUTTON_PAGES,
    BUTTONS_PER_PAGE,
    CHIP_COUNT,
    CONF_AUTOMATION_ACTION,
    CONF_BACK_FONT,
    CONF_BUTTON_PAGES,
    CONF_CHIPS,
    CONF_COMPACT_UNITS,
    CONF_DATE_COLOR,
    CONF_DATE_FORMAT,
    CONF_DECIMAL_SEPARATOR,
    CONF_DETAILS_DEBOUNCE,
    CONF_DETAILS_INTERVAL,
    CONF_HOME_PLACES,
    CONF_HOME_VALUES,
    CONF_HOUSING_COLOR,
    CONF_ICON_COLOR_OFF,
    CONF_ICON_COLOR_ON,
    CONF_ICON_SIZE,
    CONF_INDOOR_ICON,
    CONF_INDOOR_ICON_COLOR,
    CONF_INDOOR_TEMP,
    CONF_MEDIA_DELAY,
    CONF_MEDIA_INTERVAL,
    CONF_OUTDOOR_TEMP,
    CONF_RELAY1_ENTITY,
    CONF_RELAY2_ENTITY,
    CONF_SHOW_INDOOR,
    CONF_SHOW_OUTDOOR,
    CONF_SUN_ZONE,
    CONF_TEMPERATURE_UNIT,
    CONF_THERMOSTAT_ENTITY,
    CONF_TIME_COLOR,
    CONF_TIME_FORMAT,
    CONF_WEATHER,
    CUSTOM_HOME_PLACES,
    HOUSING_COLORS,
)
from .custom_firmware import THEME_COLORS, THEMES
from .custom_roompages import ARRANGED
from .custom_roompages import PARTS as ROOMCONTROL_PARTS
from .details import CONF_TAP_BEHAVIOR, TAP_DETAILS, TAP_TOGGLE
from .entity_pages import (
    CONF_ENTITIES_ICON,
    CONF_ENTITIES_ICON_COLOR,
    CONF_ENTITY_PAGES,
    CONF_ENTITY_PAGES_ALIGNMENT,
    CONF_ENTITY_PAGES_ICONS,
    CONF_QRCODE,
    ENTITIES_PER_PAGE,
    ENTITY_PAGES,
)
from .home_values import CONF_INDOOR_COLOR, CONF_OUTDOOR_COLOR
from .page_values import CONF_CLIMATE_VALUES, CONF_HUMIDIFIER_VALUES, CONF_WATER_HEATER_VALUES, VALUE_COUNT
from .panel_hardware import CONF_HARDWARE, CONF_HOME_BUTTONS, CONF_HOME_BUTTONS_FONT, HOME_BUTTON_COUNT
from .screen import (
    CHIP_FONTS,
    CONF_CALENDAR_LEAD,
    CONF_CHIP_FONT,
    CONF_HIDE_ZERO,
    CONF_NOTIFICATION,
    CONF_OUTDOOR_FONT,
    CONF_SCREENSAVER,
    CONF_UNAVAILABLE,
    CONF_WAKE_UP,
    OUTDOOR_FONTS,
    TIME_FONTS,
    WAKE_UP_MAX,
)
from .utilities import CONF_UTILITIES
from .utilities import GROUPS as UTILITY_GROUPS
from .weather_pages import CONF_WEATHER_MAX_FIRST

# The setting keys per group card on the page, in the order the page shows them.
GROUPS: dict[str, list[str]] = {
    "custom": [
        "custom_theme",
        "custom_language",
        "custom_sleep_s",
        "custom_brightness",
        "custom_home_after_s",
        "custom_idle_s",
        "custom_night_brightness",
        "custom_night_from",
        "custom_night_to",
        "custom_night_alarm",
        "custom_no_wake_alarm",
        "custom_weather",
        "custom_timer",
        "custom_timer_phones",
        "custom_stopwatch",
        "custom_wakeups",
        "custom_roomcontrol",
        "custom_roomcontrol_layout",
        "custom_thermostat_relay",
        "custom_temp_offset",
        "custom_alarm_entity",
        "custom_alarm_button",
        "custom_alarm_button_name",
        "custom_media_entity",
        "custom_alarm_exit_s",
        "custom_alarm_entry_s",
    ],
    "datetime": [CONF_DATE_FORMAT, CONF_TIME_FORMAT, CONF_COMPACT_UNITS],
    "home": [
        CONF_WEATHER,
        CONF_OUTDOOR_TEMP,
        CONF_INDOOR_TEMP,
        CONF_SHOW_OUTDOOR,
        CONF_SHOW_INDOOR,
        CONF_HOME_VALUES,
        CONF_HOME_PLACES,
        CONF_WEATHER_MAX_FIRST,
        CONF_OUTDOOR_COLOR,
        CONF_INDOOR_COLOR,
    ],
    "chips": [CONF_CHIPS],
    "buttons": [CONF_BUTTON_PAGES],
    "entities": [CONF_ENTITY_PAGES],
    "entity_options": [CONF_ENTITY_PAGES_ALIGNMENT, CONF_ENTITY_PAGES_ICONS],
    "qrcode": [CONF_QRCODE],
    "tap": [CONF_TAP_BEHAVIOR],
    "climate": [CONF_CLIMATE, CONF_CLIMATE_CHIP, CONF_CLIMATE_BUTTONS],
    "panel_parts": [
        CONF_CALIBRATION,
        CONF_USE_REFERENCE,
        CONF_RELAY1_ENTITY,
        CONF_RELAY2_ENTITY,
        CONF_THERMOSTAT_ENTITY,
    ],
    "home_buttons": [CONF_HOME_BUTTONS, CONF_HOME_BUTTONS_FONT],
    "hardware": [CONF_HARDWARE],
    "display": [
        CONF_DATE_COLOR,
        CONF_TIME_COLOR,
        CONF_TEMPERATURE_UNIT,
        CONF_DECIMAL_SEPARATOR,
        CONF_HOUSING_COLOR,
        CONF_ICON_SIZE,
        CONF_BACK_FONT,
        CONF_CLIMATE_BUTTON_FONT,
        CONF_ENTITIES_ICON,
        CONF_ENTITIES_ICON_COLOR,
        CONF_INDOOR_ICON,
        CONF_INDOOR_ICON_COLOR,
    ],
    "page_values": [CONF_CLIMATE_VALUES, CONF_WATER_HEATER_VALUES, CONF_HUMIDIFIER_VALUES],
    "system": [
        CONF_SUN_ZONE,
        CONF_AUTOMATION_ACTION,
        CONF_ICON_COLOR_ON,
        CONF_ICON_COLOR_OFF,
        CONF_DETAILS_DEBOUNCE,
        CONF_DETAILS_INTERVAL,
        CONF_MEDIA_INTERVAL,
        CONF_MEDIA_DELAY,
    ],
    "utilities": [CONF_UTILITIES],
    "screensaver": [CONF_SCREENSAVER, CONF_WAKE_UP],
    "notification": [CONF_NOTIFICATION],
    "home_display": [CONF_CHIP_FONT, CONF_CALENDAR_LEAD, CONF_UNAVAILABLE, CONF_OUTDOOR_FONT, CONF_HIDE_ZERO],
}
EDITABLE_KEYS = [key for keys in GROUPS.values() for key in keys]

_OPTIONAL_ENTITY = vol.Any("", cv.entity_id)
_ENTITY_ITEM = vol.Schema({vol.Required("entity"): cv.entity_id}, extra=vol.ALLOW_EXTRA)
_FORMAT = vol.All(str, vol.Length(min=1, max=64))
# An entity page keeps the place of each entity: an empty slot is {}.
_COLOR = vol.All([vol.All(vol.Coerce(int), vol.Range(min=0, max=255))], vol.Length(min=3, max=3))
_TEXT = vol.All(str, vol.Length(max=64))
_KEYS = vol.All([vol.All(str, vol.Length(max=255))], vol.Length(max=200))
_FONT = vol.All(vol.Coerce(int), vol.Range(min=0, max=20))
_BUTTON = vol.Schema(
    {
        vol.Required("entity"): cv.entity_id,
        vol.Optional("name"): _TEXT,
        vol.Optional("icon"): _TEXT,
        vol.Optional("icon_color"): _COLOR,
        vol.Optional("confirm"): bool,
        vol.Optional("state_entity"): _OPTIONAL_ENTITY,
        vol.Optional("action"): act.ACTIONS,
        vol.Optional("hold_action"): act.ACTIONS,
    },
    extra=vol.ALLOW_EXTRA,
)
_HOME_BUTTON = vol.Schema(
    {
        vol.Optional("entity"): _OPTIONAL_ENTITY,
        vol.Optional("name"): _TEXT,
        vol.Optional("icon"): _TEXT,
        vol.Optional("confirm"): bool,
    },
    extra=vol.ALLOW_EXTRA,
)
_HARDWARE_BUTTON = vol.Schema(
    {
        vol.Optional("entity"): _OPTIONAL_ENTITY,
        vol.Optional("state_entity"): _OPTIONAL_ENTITY,
        vol.Optional("name"): vol.All(str, vol.Length(max=32)),
        vol.Optional("label_type"): vol.In(["Text", "Icon"]),
        vol.Optional("icon"): _TEXT,
        vol.Optional("color"): _COLOR,
        vol.Optional("bar_always_visible"): bool,
        vol.Optional("hold_select"): vol.In([act.HOLD_DEFAULT, act.HOLD_CUSTOM]),
        vol.Optional("click_action"): act.ACTIONS,
        vol.Optional("double_click_action"): act.ACTIONS,
        vol.Optional("hold_action"): act.ACTIONS,
    },
    extra=vol.ALLOW_EXTRA,
)
_HARDWARE = vol.Schema(
    {
        vol.Optional("left"): _HARDWARE_BUTTON,
        vol.Optional("right"): _HARDWARE_BUTTON,
        vol.Optional("bars_pages"): [str],
        vol.Optional("labels_pages"): [str],
        vol.Optional("bar_color_on"): _COLOR,
        vol.Optional("bar_color_off"): _COLOR,
        vol.Optional("relay1_fallback"): bool,
        vol.Optional("relay2_fallback"): bool,
        vol.Optional("relay1_icon"): _TEXT,
        vol.Optional("relay2_icon"): _TEXT,
        vol.Optional("relay1_icon_color"): vol.Any(None, _COLOR),
        vol.Optional("relay2_icon_color"): vol.Any(None, _COLOR),
    },
    extra=vol.ALLOW_EXTRA,
)
_PAGE_VALUE = vol.Schema(
    {
        vol.Optional("entity"): _OPTIONAL_ENTITY,
        vol.Optional("icon"): _TEXT,
        vol.Optional("icon_color"): _COLOR,
        vol.Optional("label_color"): _COLOR,
    },
    extra=vol.ALLOW_EXTRA,
)
_HOME_VALUE = vol.Schema(
    {
        vol.Required("entity"): cv.entity_id,
        vol.Optional("icon_color"): _COLOR,
        vol.Optional("label_color"): _COLOR,
        vol.Optional("graph"): bool,
        vol.Optional("graph_min"): vol.Any(None, vol.Coerce(str)),
        vol.Optional("graph_max"): vol.Any(None, vol.Coerce(str)),
    },
    extra=vol.ALLOW_EXTRA,
)
_SLOT = vol.Schema({vol.Optional("entity"): cv.entity_id}, extra=vol.ALLOW_EXTRA)

SETTINGS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_DATE_FORMAT): _FORMAT,
        vol.Optional(CONF_TIME_FORMAT): _FORMAT,
        vol.Optional(CONF_COMPACT_UNITS): bool,
        vol.Optional(CONF_WEATHER): _OPTIONAL_ENTITY,
        vol.Optional(CONF_OUTDOOR_TEMP): _OPTIONAL_ENTITY,
        vol.Optional(CONF_INDOOR_TEMP): _OPTIONAL_ENTITY,
        vol.Optional(CONF_SHOW_OUTDOOR): bool,
        vol.Optional(CONF_SHOW_INDOOR): bool,
        vol.Optional(CONF_WEATHER_MAX_FIRST): bool,
        vol.Optional(CONF_OUTDOOR_COLOR): _COLOR,
        vol.Optional(CONF_INDOOR_COLOR): _COLOR,
        vol.Optional(CONF_HOME_VALUES): vol.All([_HOME_VALUE], vol.Length(max=CUSTOM_HOME_PLACES)),
        vol.Optional(CONF_HOME_PLACES): vol.All(
            [vol.All(int, vol.Range(min=-1, max=CUSTOM_HOME_PLACES))], vol.Length(max=CUSTOM_HOME_PLACES)
        ),
        vol.Optional(CONF_CHIPS): vol.All([_ENTITY_ITEM], vol.Length(max=CHIP_COUNT)),
        vol.Optional(CONF_BUTTON_PAGES): vol.All(
            [
                vol.Schema(
                    {
                        vol.Optional("label", default=""): vol.All(str, vol.Length(max=32)),
                        vol.Optional("buttons", default=list): vol.All(
                            [vol.Any(_BUTTON, {})],  # {}: a place left empty (ADR 0045)
                            vol.Length(max=BUTTONS_PER_PAGE),
                        ),
                    }
                )
            ],
            vol.Length(max=len(BUTTON_PAGES)),
        ),
        vol.Optional(CONF_ENTITY_PAGES): vol.All(
            [
                vol.Schema(
                    {
                        vol.Optional("label", default=""): vol.All(str, vol.Length(max=32)),
                        vol.Optional("entities", default=list): vol.All([_SLOT], vol.Length(max=ENTITIES_PER_PAGE)),
                    }
                )
            ],
            vol.Length(max=len(ENTITY_PAGES)),
        ),
        vol.Optional(CONF_ENTITY_PAGES_ALIGNMENT): vol.All(vol.Coerce(int), vol.Range(min=0, max=2)),
        vol.Optional(CONF_ENTITY_PAGES_ICONS): bool,
        vol.Optional(CONF_CLIMATE): _OPTIONAL_ENTITY,
        vol.Optional(CONF_CLIMATE_BUTTONS): vol.All([vol.Any(_BUTTON, {})], vol.Length(max=len(CLIMATE_BUTTONS))),
        vol.Optional(CONF_HOME_BUTTONS): vol.All([_HOME_BUTTON], vol.Length(max=HOME_BUTTON_COUNT)),
        vol.Optional(CONF_HOME_BUTTONS_FONT): _FONT,
        vol.Optional(CONF_CLIMATE_VALUES): vol.All([_PAGE_VALUE], vol.Length(max=VALUE_COUNT)),
        vol.Optional(CONF_WATER_HEATER_VALUES): vol.All([_PAGE_VALUE], vol.Length(max=VALUE_COUNT)),
        vol.Optional(CONF_HUMIDIFIER_VALUES): vol.All([_PAGE_VALUE], vol.Length(max=VALUE_COUNT)),
        vol.Optional(CONF_INDOOR_ICON): _TEXT,
        vol.Optional(CONF_INDOOR_ICON_COLOR): _COLOR,
        vol.Optional(CONF_SUN_ZONE): _OPTIONAL_ENTITY,
        vol.Optional(CONF_AUTOMATION_ACTION): vol.In(["toggle", "trigger"]),
        vol.Optional(CONF_ICON_COLOR_ON): _COLOR,
        vol.Optional(CONF_ICON_COLOR_OFF): _COLOR,
        vol.Optional(CONF_DETAILS_DEBOUNCE): vol.All(vol.Coerce(int), vol.Range(min=250, max=10000)),
        vol.Optional(CONF_DETAILS_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=5, max=900)),
        vol.Optional(CONF_MEDIA_INTERVAL): vol.All(vol.Coerce(int), vol.Range(min=500, max=60000)),
        vol.Optional(CONF_MEDIA_DELAY): vol.All(vol.Coerce(int), vol.Range(min=0, max=5000)),
        vol.Optional(CONF_HARDWARE): _HARDWARE,
        vol.Optional(CONF_DATE_COLOR): _COLOR,
        vol.Optional(CONF_TIME_COLOR): _COLOR,
        vol.Optional(CONF_TEMPERATURE_UNIT): vol.In(["°C", "°F"]),
        vol.Optional(CONF_DECIMAL_SEPARATOR): vol.All(str, vol.Length(min=1, max=1)),
        vol.Optional(CONF_HOUSING_COLOR): vol.In(HOUSING_COLORS),
        vol.Optional(CONF_ICON_SIZE): _FONT,
        vol.Optional(CONF_BACK_FONT): _FONT,
        vol.Optional(CONF_CLIMATE_BUTTON_FONT): _FONT,
        vol.Optional(CONF_ENTITIES_ICON): _TEXT,
        vol.Optional(CONF_ENTITIES_ICON_COLOR): _COLOR,
        vol.Optional(CONF_CALIBRATION): _OPTIONAL_ENTITY,
        vol.Optional(CONF_USE_REFERENCE): bool,
        vol.Optional(CONF_RELAY1_ENTITY): _OPTIONAL_ENTITY,
        vol.Optional(CONF_RELAY2_ENTITY): _OPTIONAL_ENTITY,
        vol.Optional(CONF_THERMOSTAT_ENTITY): _OPTIONAL_ENTITY,
        vol.Optional(CONF_CLIMATE_CHIP): vol.In([CHIP_ACTIVE_ONLY, CHIP_ALWAYS, CHIP_NEVER]),
        vol.Optional(CONF_TAP_BEHAVIOR): vol.In([TAP_TOGGLE, TAP_DETAILS]),
        vol.Optional(CONF_UTILITIES): vol.Schema(
            {
                vol.Optional("enabled"): bool,
                vol.Optional("title"): vol.All(str, vol.Length(max=64)),
                vol.Optional("icon"): vol.All(str, vol.Length(max=64)),
                vol.Optional("home_icon"): vol.All(str, vol.Length(max=64)),
                vol.Optional("home_icon_color"): _COLOR,
                vol.Optional("cursor_width"): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
                vol.Optional("groups"): {
                    vol.In(UTILITY_GROUPS): vol.Schema(
                        {
                            vol.Optional("label"): vol.All(str, vol.Length(max=32)),
                            vol.Optional("icon"): vol.All(str, vol.Length(max=64)),
                            vol.Optional("value1"): _OPTIONAL_ENTITY,
                            vol.Optional("value2"): _OPTIONAL_ENTITY,
                            vol.Optional("color"): _COLOR,
                            vol.Optional("line_ref"): _OPTIONAL_ENTITY,
                            vol.Optional("line_inverted"): bool,
                        }
                    )
                },
            }
        ),
        vol.Optional(CONF_SCREENSAVER): vol.Schema(
            {
                vol.Optional("show_time"): bool,
                vol.Optional("time_font"): vol.All(vol.Coerce(int), vol.In(TIME_FONTS)),
                vol.Optional("time_color"): _COLOR,
                vol.Optional("background"): _COLOR,
            }
        ),
        vol.Optional(CONF_WAKE_UP): vol.All([cv.entity_id], vol.Length(max=WAKE_UP_MAX)),
        vol.Optional(CONF_NOTIFICATION): vol.Schema(
            {
                vol.Optional("icon"): vol.All(str, vol.Length(max=64)),
                vol.Optional("color_read"): _COLOR,
                vol.Optional("color_unread"): _COLOR,
            }
        ),
        vol.Optional(CONF_CHIP_FONT): vol.All(vol.Coerce(int), vol.In(CHIP_FONTS)),
        vol.Optional(CONF_CALENDAR_LEAD): vol.All(vol.Coerce(int), vol.Range(min=0, max=525600)),
        vol.Optional(CONF_UNAVAILABLE): vol.All(vol.Coerce(int), vol.Range(min=0, max=2)),
        vol.Optional(CONF_OUTDOOR_FONT): vol.All(vol.Coerce(int), vol.In(OUTDOOR_FONTS)),
        vol.Optional(CONF_HIDE_ZERO): bool,
        vol.Optional(CONF_QRCODE): vol.Schema(
            {
                vol.Optional("title"): vol.All(str, vol.Length(max=64)),
                vol.Optional("value"): vol.All(str, vol.Length(max=300)),
                vol.Optional("entity"): _OPTIONAL_ENTITY,
                vol.Optional("home_button"): bool,
            },
            extra=vol.ALLOW_EXTRA,
        ),
        # NSPanel custom firmware (ADR 0023)
        vol.Optional("custom_theme"): vol.Any(
            vol.In(list(THEMES)),
            vol.Schema(
                {
                    vol.Optional("base"): vol.In(list(THEMES)),
                    vol.Optional("name"): vol.All(str, vol.Length(max=30)),
                    **{vol.Optional(role): _COLOR for role in THEME_COLORS},
                }
            ),
        ),
        vol.Optional("custom_language"): vol.In(["en", "nl"]),
        vol.Optional("custom_sleep_s"): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
        vol.Optional("custom_brightness"): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
        vol.Optional("custom_home_after_s"): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
        vol.Optional("custom_idle_s"): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
        vol.Optional("custom_night_brightness"): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
        vol.Optional("custom_night_from"): vol.Match(r"^\d{1,2}:\d{2}(:\d{2})?$"),
        vol.Optional("custom_night_to"): vol.Match(r"^\d{1,2}:\d{2}(:\d{2})?$"),
        vol.Optional("custom_night_alarm"): bool,
        vol.Optional("custom_no_wake_alarm"): bool,
        vol.Optional("custom_weather"): bool,
        vol.Optional("custom_timer"): bool,
        vol.Optional("custom_timer_phones"): _KEYS,  # device IDs
        vol.Optional("custom_stopwatch"): bool,
        vol.Optional("custom_wakeups"): bool,
        vol.Optional("custom_roomcontrol"): vol.Any(None, [vol.In(ROOMCONTROL_PARTS)]),  # None: as in general
        vol.Optional("custom_roomcontrol_layout"): {
            vol.Optional("hidden"): _KEYS,
            vol.Optional("order"): {vol.In(ARRANGED): _KEYS},
        },
        vol.Optional("custom_thermostat_relay"): vol.In([0, 1, 2]),
        vol.Optional("custom_temp_offset"): vol.All(vol.Coerce(float), vol.Range(min=-10, max=10)),
        vol.Optional("custom_alarm_entity"): vol.Any("", vol.Match(r"^alarm_control_panel\.\w+$")),
        vol.Optional("custom_alarm_button"): bool,
        vol.Optional("custom_alarm_button_name"): str,
        vol.Optional("custom_media_entity"): vol.Any("", vol.Match(r"^media_player\.\w+$")),
        vol.Optional("custom_alarm_exit_s"): vol.All(vol.Coerce(int), vol.Range(min=1, max=3600)),
        vol.Optional("custom_alarm_entry_s"): vol.All(vol.Coerce(int), vol.Range(min=1, max=3600)),
    }
)


def editable(settings: dict[str, Any]) -> dict[str, Any]:
    """Only the settings the page edits."""
    return {key: settings[key] for key in EDITABLE_KEYS if key in settings}

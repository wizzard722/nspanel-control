"""Take over the settings of existing NSPanel Easy blueprint automations (ADR 0013).

The blueprint inputs are read from automations.yaml, where Home Assistant keeps the automations made in
the UI. Only the parts the integration supports are converted; the rest stays in the automation.
"""

from __future__ import annotations

import contextlib
import logging
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util.yaml import Secrets, load_yaml

from .actions import HOLD_CUSTOM
from .climate_page import (
    CHIP_ACTIVE_ONLY,
    CHIP_ALWAYS,
    CHIP_NEVER,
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
    CONF_DEVICE_ID,
    CONF_HOME_VALUES,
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
    DOMAIN,
    HOME_VALUE_COUNT,
)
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
from .page_values import CONF_CLIMATE_VALUES, CONF_HUMIDIFIER_VALUES, CONF_WATER_HEATER_VALUES
from .panel_hardware import CONF_HARDWARE, CONF_HOME_BUTTONS, CONF_HOME_BUTTONS_FONT, CONF_HOME_ICONS, HOME_BUTTON_COUNT
from .preview import panel_entities
from .screen import (
    CONF_CALENDAR_LEAD,
    CONF_CHIP_FONT,
    CONF_HIDE_ZERO,
    CONF_NOTIFICATION,
    CONF_OUTDOOR_FONT,
    CONF_SCREENSAVER,
    CONF_UNAVAILABLE,
    CONF_WAKE_UP,
)
from .settings import is_entity
from .utilities import CONF_UTILITIES
from .utilities import GROUPS as UTILITY_GROUPS
from .weather_pages import CONF_WEATHER_MAX_FIRST

_LOGGER = logging.getLogger(__name__)

AUTOMATIONS_FILE = "automations.yaml"
BLUEPRINT_MARK = "nspanel_easy"

# Blueprint input -> setting, for the plain values.
_PLAIN = {
    "date_format": CONF_DATE_FORMAT,
    "time_format": CONF_TIME_FORMAT,
    "compact_unit_display": CONF_COMPACT_UNITS,
    "home_outdoor_temp_visible": CONF_SHOW_OUTDOOR,
    "home_indoor_temp_visible": CONF_SHOW_INDOOR,
    "temperature_unit": CONF_TEMPERATURE_UNIT,
}
_ENTITIES = {"weather_entity": CONF_WEATHER, "outdoortemp": CONF_OUTDOOR_TEMP, "indoortemp": CONF_INDOOR_TEMP}
_COLORS = {"date_label_color": CONF_DATE_COLOR, "time_label_color": CONF_TIME_COLOR}
# Every input that convert() takes over; the rest stays in the automation (and is kept with the profile).
TAKEN = re.compile(
    "^(nspanel_name|button_pages_icon_size|"
    + "|".join([*_PLAIN, *_ENTITIES, *_COLORS])
    + r"|home_value0[1-4](_icon|_icon_color|_label_color|_graph|_graph_min|_graph_max)?"
    + r"|home_(outdoor|indoor)_temp_label_color|chip0[1-7](_icon|_icon_color|_inverted)?"
    + r"|button_page0[1-4]_label|entity(0[1-9]|[12][0-9]|3[0-2])"
    + r"(_name|_icon|_icon_color|_confirm|_state_entity|_state_value|_custom_action)?"
    + r"|custom_buttons_font_size|home_custom_button0[1-7](_icon|_name|_confirm)?"
    + r"|(left|right)_button_(entity|state_entity|name|label_type|icon|color|hold_select)"
    + r"|(left|right)_button_(click|double_click|hold)_custom_action|climate_button0[89]_hold_custom_action"
    + r"|hw_button_bar_(left|right)_always_show|hw_buttons_(bars_visible|labels)_pages|hw_buttons_bar_color_(on|off)"
    + r"|relay_[12]_local_fallback|relay0[12]_icon(_color)?"
    + r"|entity_page0[1-4]_label|entities_entity(0[1-9]|[12][0-9]|3[0-2])(_name|_icon)?"
    + r"|entitypages_value_alignment|entitypages_show_entities_icons|home_button0[56]_icon(_color)?"
    + r"|qrcode_label|qrcode_value|qrcode_entity|button_tap_behavior"
    + r"|climate|climate_chip_visibility|climate_page_button_font_size|button_back_font_size|decimal_separator"
    + r"|alarm|weather_forecast_max_first"
    + r"|screensaver_(display_time(_font_size|_font_color)?|background_color)|wake_up_sensors"
    + r"|home_button04_icon(_color0[12])?|chip_font_size|chip_calendar_lead|unavailable_behavior"
    + r"|home_outdoor_temp_font|value_hide_when_zero"
    + r"|climate_button0[89](_icon|_icon_color)?|temp_calibration_reference|thermostat_use_temp_reference"
    + r"|relay_[12]_entity|thermostat_embedded_entity"
    + r"|utilities_enabled|home_button08_icon(_color)?|utilities_page_cursor_width|utilities_page01_(label|icon)"
    + r"|utilities_page01_(grid|home|group0[1-6])_(label|icon|value1|value2|color)"
    + r"|utilities_page01_(main|group0[1-6])_line_(reference|inverted)"
    + r"|(climate|water_heater|humidifier)_value0[1-4](_icon|_icon_color|_label_color)?"
    + r"|home_indoor_temp_icon(_color)?|icon_color_fallback_(on|off)|sun_zone|domain_automation_button_action"
    + r"|entity_details_pages_(debounce|update_interval)|media_player_update_(interval|delay)"
    # Not needed by the integration: it finds the panel, paces its calls and checks versions itself.
    + r"|delay|delay_boot|device|device_name_override|esphome_version_check_bypass|versioning_[a-z_]+"
    + r"|entity_details_pages_(max_refreshes|sync_timeout)|home_page_background_update)$"
)


def _entity(value: Any) -> str:
    """An entity id from an entity selector (a string, or a list with one)."""
    if isinstance(value, list):
        value = value[0] if value else ""
    return value if is_entity(value) else ""


def _color(value: Any) -> list[int] | None:
    if isinstance(value, list) and len(value) == 3 and all(isinstance(c, int) for c in value):
        return list(value)
    return None


def _actions(value: Any) -> bool:
    """Own actions of an action selector (a list of actions, or one)."""
    return bool(value) and isinstance(value, (list, dict))


def _item(inputs: Mapping[str, Any], key: str, extras: Mapping[str, str]) -> dict[str, Any] | None:
    """One {entity, ...} item from an input and its companion inputs (icon, colour, name...)."""
    if not (entity := _entity(inputs.get(key))):
        return None
    item: dict[str, Any] = {"entity": entity}
    for suffix, field in extras.items():
        value = inputs.get(f"{key}_{suffix}")
        if field in ("icon_color", "label_color"):
            value = _color(value)
        if field == "state_entity":
            value = _entity(value)
        if field in ("action", "hold_action") and not _actions(value):
            continue
        if value not in (None, "", [], False):
            item[field] = value
    return item


def convert(inputs: Mapping[str, Any], own_temperature: str = "") -> dict[str, Any]:
    """Settings of the integration from the inputs of one blueprint automation."""
    settings: dict[str, Any] = {}
    for key, setting in _PLAIN.items():
        if key in inputs and inputs[key] is not None:
            settings[setting] = inputs[key]
    for key, setting in _ENTITIES.items():
        settings[setting] = _entity(inputs.get(key))
    if own_temperature and settings.get(CONF_INDOOR_TEMP) == own_temperature:
        settings[CONF_INDOOR_TEMP] = ""  # the panel shows its own sensor without an indoor entity
    for key, setting in _COLORS.items():
        if (color := _color(inputs.get(key))) is not None:
            settings[setting] = color
    with contextlib.suppress(KeyError, TypeError, ValueError):
        settings[CONF_ICON_SIZE] = int(inputs["button_pages_icon_size"])

    extras = {
        "icon": "icon",
        "icon_color": "icon_color",
        "label_color": "label_color",
        "graph": "graph",
        "graph_min": "graph_min",
        "graph_max": "graph_max",
    }
    values = [_item(inputs, f"home_value{n:02d}", extras) for n in range(1, 5)]
    settings[CONF_HOME_VALUES] = [v for v in values if v][:HOME_VALUE_COUNT]
    chips = [
        _item(inputs, f"chip{n:02d}", {"icon": "icon", "icon_color": "icon_color", "inverted": "inverted"})
        for n in range(1, CHIP_COUNT + 1)
    ]
    settings[CONF_CHIPS] = [c for c in chips if c]

    extras = {
        "name": "name",
        "icon": "icon",
        "icon_color": "icon_color",
        "confirm": "confirm",
        "state_entity": "state_entity",
        "state_value": "state_value",
        "custom_action": "action",
    }
    pages = []
    for page in range(len(BUTTON_PAGES)):
        buttons = [
            _item(inputs, f"entity{page * BUTTONS_PER_PAGE + n:02d}", extras) for n in range(1, BUTTONS_PER_PAGE + 1)
        ]
        pages.append(
            {
                "label": str(inputs.get(f"button_page{page + 1:02d}_label") or "")[:32],
                "buttons": [b for b in buttons if b],
            }
        )
    while pages and not pages[-1]["label"] and not pages[-1]["buttons"]:
        pages.pop()
    settings[CONF_BUTTON_PAGES] = pages

    # The entity of home button 7 is the input "alarm" (kept from versions where it was only for the alarm).
    home_inputs = {**inputs, "home_custom_button07": inputs.get("alarm")}
    home_buttons = [
        _item(home_inputs, f"home_custom_button{n:02d}", {"icon": "icon", "name": "name", "confirm": "confirm"})
        for n in range(1, HOME_BUTTON_COUNT + 1)
    ]
    settings[CONF_HOME_BUTTONS] = [b or {} for b in home_buttons]
    while settings[CONF_HOME_BUTTONS] and not settings[CONF_HOME_BUTTONS][-1]:
        settings[CONF_HOME_BUTTONS].pop()
    with contextlib.suppress(KeyError, TypeError, ValueError):
        settings[CONF_HOME_BUTTONS_FONT] = int(inputs["custom_buttons_font_size"])
    settings[CONF_HARDWARE] = _hardware(inputs)
    settings.update(_entity_pages(inputs))
    if climate := _entity(inputs.get("climate")):
        settings[CONF_CLIMATE] = climate
    if inputs.get("climate_chip_visibility") in (CHIP_ACTIVE_ONLY, CHIP_ALWAYS, CHIP_NEVER):
        settings[CONF_CLIMATE_CHIP] = inputs["climate_chip_visibility"]
    for key, name in (
        (CONF_CLIMATE_BUTTON_FONT, "climate_page_button_font_size"),
        (CONF_BACK_FONT, "button_back_font_size"),
    ):
        with contextlib.suppress(KeyError, TypeError, ValueError):
            settings[key] = int(inputs[name])
    if isinstance(separator := inputs.get("decimal_separator"), str) and separator:
        settings[CONF_DECIMAL_SEPARATOR] = separator
    if "weather_forecast_max_first" in inputs:
        settings[CONF_WEATHER_MAX_FIRST] = bool(inputs["weather_forecast_max_first"])
    if inputs.get("button_tap_behavior") in (TAP_TOGGLE, TAP_DETAILS):
        settings[CONF_TAP_BEHAVIOR] = inputs["button_tap_behavior"]
    settings.update(_screen(inputs))
    settings.update(_panel_parts(inputs))
    settings.update(_system(inputs))
    for key, name in (
        (CONF_OUTDOOR_COLOR, "home_outdoor_temp_label_color"),
        (CONF_INDOOR_COLOR, "home_indoor_temp_label_color"),
    ):
        if (color := _color(inputs.get(name))) is not None:
            settings[key] = color
    if utilities := _utilities(inputs):
        settings[CONF_UTILITIES] = utilities
    # Which fixed icons the home page shows (the pages behind them are not taken over yet).
    settings[CONF_HOME_ICONS] = {
        "utilities": bool(inputs.get("utilities_enabled")),
        "qrcode": bool(_entity(inputs.get("qrcode_entity")) or inputs.get("qrcode_value")),
        "entities": any(_entity(v) for k, v in inputs.items() if re.fullmatch(r"entities_entity\d+", k)),
    }
    return settings


def _system(inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Values of the climate and water heater pages, and the system options."""
    result: dict[str, Any] = {}
    extras = {"icon": "icon", "icon_color": "icon_color", "label_color": "label_color"}
    for key, prefix in (
        (CONF_CLIMATE_VALUES, "climate_value"),
        (CONF_WATER_HEATER_VALUES, "water_heater_value"),
        (CONF_HUMIDIFIER_VALUES, "humidifier_value"),
    ):
        values = [_item(inputs, f"{prefix}{n:02d}", extras) or {} for n in range(1, 5)]
        while values and not values[-1]:
            values.pop()
        if values:
            result[key] = values
    if isinstance(icon := inputs.get("home_indoor_temp_icon"), str) and icon:
        result[CONF_INDOOR_ICON] = icon
    for key, name in (
        (CONF_INDOOR_ICON_COLOR, "home_indoor_temp_icon_color"),
        (CONF_ICON_COLOR_ON, "icon_color_fallback_on"),
        (CONF_ICON_COLOR_OFF, "icon_color_fallback_off"),
    ):
        if (color := _color(inputs.get(name))) is not None:
            result[key] = color
    if zone := _entity(inputs.get("sun_zone")):
        result[CONF_SUN_ZONE] = zone
    if inputs.get("domain_automation_button_action") in ("toggle", "trigger"):
        result[CONF_AUTOMATION_ACTION] = inputs["domain_automation_button_action"]
    for key, name in (
        (CONF_DETAILS_DEBOUNCE, "entity_details_pages_debounce"),
        (CONF_DETAILS_INTERVAL, "entity_details_pages_update_interval"),
        (CONF_MEDIA_INTERVAL, "media_player_update_interval"),
        (CONF_MEDIA_DELAY, "media_player_update_delay"),
    ):
        with contextlib.suppress(KeyError, TypeError, ValueError):
            result[key] = int(inputs[name])
    return result


def _utilities(inputs: Mapping[str, Any]) -> dict[str, Any]:
    """The utilities page and its icon on the home page."""
    result: dict[str, Any] = {}
    if "utilities_enabled" in inputs:
        result["enabled"] = bool(inputs["utilities_enabled"])
    for key, name in (
        ("title", "utilities_page01_label"),
        ("icon", "utilities_page01_icon"),
        ("home_icon", "home_button08_icon"),
    ):
        if isinstance(value := inputs.get(name), str) and value:
            result[key] = value
    if (color := _color(inputs.get("home_button08_icon_color"))) is not None:
        result["home_icon_color"] = color
    with contextlib.suppress(KeyError, TypeError, ValueError):
        result["cursor_width"] = int(inputs["utilities_page_cursor_width"])
    groups: dict[str, dict[str, Any]] = {}
    for name in UTILITY_GROUPS:
        prefix = f"utilities_page01_{name}"
        line = "utilities_page01_main" if name == "home" else prefix
        group: dict[str, Any] = {}
        for key in ("label", "icon"):
            # An empty label is kept: it hides the default label (Grid, Home).
            if isinstance(value := inputs.get(f"{prefix}_{key}"), str) and (value or key == "label"):
                group[key] = value
        for key, input_name in (
            ("value1", f"{prefix}_value1"),
            ("value2", f"{prefix}_value2"),
            ("line_ref", f"{line}_line_reference"),
        ):
            if entity := _entity(inputs.get(input_name)):
                group[key] = entity
        if (color := _color(inputs.get(f"{prefix}_color"))) is not None:
            group["color"] = color
        if inputs.get(f"{line}_line_inverted"):
            group["line_inverted"] = True
        if group:
            groups[name] = group
    if groups:
        result["groups"] = groups
    return result


def _panel_parts(inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Climate page buttons, the temperature calibration reference and the panel entity overrides."""
    result: dict[str, Any] = {}
    buttons = [
        _item(
            inputs,
            f"climate_button{n:02d}",
            {"icon": "icon", "icon_color": "icon_color", "hold_custom_action": "hold_action"},
        )
        or {}
        for n in (8, 9)
    ]
    while buttons and not buttons[-1]:
        buttons.pop()
    if buttons:
        result[CONF_CLIMATE_BUTTONS] = buttons
    for key, name in (
        (CONF_CALIBRATION, "temp_calibration_reference"),
        (CONF_RELAY1_ENTITY, "relay_1_entity"),
        (CONF_RELAY2_ENTITY, "relay_2_entity"),
        (CONF_THERMOSTAT_ENTITY, "thermostat_embedded_entity"),
    ):
        if entity := _entity(inputs.get(name)):
            result[key] = entity
    if "thermostat_use_temp_reference" in inputs:
        result[CONF_USE_REFERENCE] = bool(inputs["thermostat_use_temp_reference"])
    return result


def _screen(inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Screensaver, wake-up sensors, notification icon and the home page display options."""
    result: dict[str, Any] = {}
    saver: dict[str, Any] = {}
    if "screensaver_display_time" in inputs:
        saver["show_time"] = bool(inputs["screensaver_display_time"])
    with contextlib.suppress(KeyError, TypeError, ValueError):
        saver["time_font"] = int(inputs["screensaver_display_time_font_size"])
    for key, name in (
        ("time_color", "screensaver_display_time_font_color"),
        ("background", "screensaver_background_color"),
    ):
        if (color := _color(inputs.get(name))) is not None:
            saver[key] = color
    if saver:
        result[CONF_SCREENSAVER] = saver
    sensors = inputs.get("wake_up_sensors")
    sensors = [sensors] if isinstance(sensors, str) else sensors if isinstance(sensors, list) else []
    if sensors := [x for x in sensors if is_entity(x)]:
        result[CONF_WAKE_UP] = sensors
    note: dict[str, Any] = {}
    if isinstance(icon := inputs.get("home_button04_icon"), str) and icon:
        note["icon"] = icon
    for key, name in (("color_read", "home_button04_icon_color01"), ("color_unread", "home_button04_icon_color02")):
        if (color := _color(inputs.get(name))) is not None:
            note[key] = color
    if note:
        result[CONF_NOTIFICATION] = note
    for key, name in (
        (CONF_CHIP_FONT, "chip_font_size"),
        (CONF_UNAVAILABLE, "unavailable_behavior"),
        (CONF_OUTDOOR_FONT, "home_outdoor_temp_font"),
    ):
        with contextlib.suppress(KeyError, TypeError, ValueError):
            result[key] = int(inputs[name])
    if isinstance(lead := inputs.get("chip_calendar_lead"), Mapping):
        with contextlib.suppress(TypeError, ValueError):
            minutes = (
                int(lead.get("days") or 0) * 1440 + int(lead.get("hours") or 0) * 60 + int(lead.get("minutes") or 0)
            )
            result[CONF_CALENDAR_LEAD] = max(0, minutes)
    if "value_hide_when_zero" in inputs:
        result[CONF_HIDE_ZERO] = bool(inputs["value_hide_when_zero"])
    return result


def _entity_pages(inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Entity pages (slots keep their place on the page), their options, and the QR code."""
    pages = []
    for page in range(len(ENTITY_PAGES)):
        entities = [
            _item(inputs, f"entities_entity{page * ENTITIES_PER_PAGE + n:02d}", {"name": "name", "icon": "icon"}) or {}
            for n in range(1, ENTITIES_PER_PAGE + 1)
        ]
        while entities and not entities[-1]:
            entities.pop()
        pages.append({"label": str(inputs.get(f"entity_page{page + 1:02d}_label") or ""), "entities": entities})
    while pages and not pages[-1]["label"] and not pages[-1]["entities"]:
        pages.pop()
    result: dict[str, Any] = {CONF_ENTITY_PAGES: pages}
    with contextlib.suppress(KeyError, TypeError, ValueError):
        result[CONF_ENTITY_PAGES_ALIGNMENT] = int(inputs["entitypages_value_alignment"])
    if "entitypages_show_entities_icons" in inputs:
        result[CONF_ENTITY_PAGES_ICONS] = bool(inputs["entitypages_show_entities_icons"])
    if isinstance(icon := inputs.get("home_button06_icon"), str) and icon:
        result[CONF_ENTITIES_ICON] = icon
    if (color := _color(inputs.get("home_button06_icon_color"))) is not None:
        result[CONF_ENTITIES_ICON_COLOR] = color
    qrcode: dict[str, Any] = {}
    for key, name in (("title", "qrcode_label"), ("value", "qrcode_value"), ("icon", "home_button05_icon")):
        if isinstance(value := inputs.get(name), str) and value:
            qrcode[key] = value
    if entity := _entity(inputs.get("qrcode_entity")):
        qrcode["entity"] = entity
    if (color := _color(inputs.get("home_button05_icon_color"))) is not None:
        qrcode["icon_color"] = color
    result[CONF_QRCODE] = qrcode
    return result


def _hardware(inputs: Mapping[str, Any]) -> dict[str, Any]:
    hardware: dict[str, Any] = {}
    for side in ("left", "right"):
        button: dict[str, Any] = {}
        for key in ("entity", "state_entity"):
            if entity := _entity(inputs.get(f"{side}_button_{key}")):
                button[key] = entity
        for key in ("name", "label_type", "icon"):
            if isinstance(value := inputs.get(f"{side}_button_{key}"), str) and value:
                button[key] = value
        if (color := _color(inputs.get(f"{side}_button_color"))) is not None:
            button["color"] = color
        if inputs.get(f"hw_button_bar_{side}_always_show"):
            button["bar_always_visible"] = True
        if inputs.get(f"{side}_button_hold_select") == "Custom Action":
            button["hold_select"] = HOLD_CUSTOM
        for kind in ("click", "double_click", "hold"):
            if _actions(value := inputs.get(f"{side}_button_{kind}_custom_action")):
                button[f"{kind}_action"] = value
        hardware[side] = button
    for key, name in (("bars_pages", "hw_buttons_bars_visible_pages"), ("labels_pages", "hw_buttons_labels_pages")):
        if isinstance(value := inputs.get(name), list):
            hardware[key] = [str(v) for v in value]
    for key in ("on", "off"):
        if (color := _color(inputs.get(f"hw_buttons_bar_color_{key}"))) is not None:
            hardware[f"bar_color_{key}"] = color
    for n in (1, 2):
        if f"relay_{n}_local_fallback" in inputs:
            hardware[f"relay{n}_fallback"] = bool(inputs[f"relay_{n}_local_fallback"])
        if isinstance(icon := inputs.get(f"relay0{n}_icon"), str) and icon:
            hardware[f"relay{n}_icon"] = icon
        if (color := _color(inputs.get(f"relay0{n}_icon_color"))) is not None:
            hardware[f"relay{n}_icon_color"] = color
    return hardware


def not_taken(inputs: Mapping[str, Any]) -> list[str]:
    """The inputs that are set but not taken over (pages the integration does not handle yet)."""
    return sorted(k for k, v in inputs.items() if v not in (None, "", [], {}) and not TAKEN.match(k))


def summary(settings: Mapping[str, Any]) -> dict[str, int]:
    return {
        "values": len(settings.get(CONF_HOME_VALUES, [])),
        "chips": len(settings.get(CONF_CHIPS, [])),
        "buttons": sum(len(p["buttons"]) for p in settings.get(CONF_BUTTON_PAGES, [])),
    }


def _read_automations(config_dir: str) -> list[dict[str, Any]]:
    path = Path(config_dir) / AUTOMATIONS_FILE
    if not path.exists():
        return []
    try:
        data = load_yaml(path, Secrets(Path(config_dir)))
    except HomeAssistantError as err:
        _LOGGER.warning("Could not read %s: %s", AUTOMATIONS_FILE, err)
        return []
    return [a for a in data if isinstance(a, dict)] if isinstance(data, list) else []


async def async_find(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The NSPanel Easy blueprint automations, with their settings converted."""
    automations = await hass.async_add_executor_job(_read_automations, hass.config.config_dir)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    entries = {e.data.get(CONF_DEVICE_ID): e for e in hass.config_entries.async_entries(DOMAIN)}
    found: list[dict[str, Any]] = []
    for automation in automations:
        blueprint = automation.get("use_blueprint")
        if not isinstance(blueprint, dict) or BLUEPRINT_MARK not in str(blueprint.get("path", "")).lower():
            continue
        inputs = blueprint.get("input") or {}
        if not isinstance(inputs, dict):
            continue
        automation_id = str(automation.get("id", ""))
        device_id = inputs.get("nspanel_name") if isinstance(inputs.get("nspanel_name"), str) else None
        device = devices.async_get(device_id) if device_id else None
        entity_id = entities.async_get_entity_id("automation", "automation", automation_id) if automation_id else None
        state = hass.states.get(entity_id) if entity_id else None
        own = panel_entities(hass, device_id).get("temperature", "")
        settings = convert(inputs, own)
        entry = entries.get(device_id)
        found.append(
            {
                "automation_id": automation_id,
                "entity_id": entity_id,
                "name": str(automation.get("alias") or automation_id),
                "enabled": state is not None and state.state == "on",
                "device_id": device_id,
                "panel": (device.name_by_user or device.name) if device else None,
                "entry_id": entry.entry_id if entry else None,
                "summary": summary(settings),
                "not_taken": not_taken(inputs),
                "settings": settings,
                "inputs": inputs,
            }
        )
    found.sort(key=lambda a: str(a["name"]).casefold())
    return found

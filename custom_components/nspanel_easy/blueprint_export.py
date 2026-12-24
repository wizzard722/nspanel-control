"""Back to the blueprint: blueprint automation inputs from the integration's settings (the reverse of the import).

`inputs()` is the exact reverse of `blueprint_import.convert()` for everything the import takes over, so a
panel can always go back to the NSPanel Easy blueprint. Inputs the integration doesn't handle are taken from the
automation the profile was imported from, when there is one.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.util.yaml import dump as yaml_dump

from .actions import HOLD_CUSTOM
from .blueprint_import import TAKEN
from .climate_page import (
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
    HOME_VALUE_COUNT,
)
from .details import CONF_TAP_BEHAVIOR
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
from .panel_hardware import CONF_HARDWARE, CONF_HOME_BUTTONS, CONF_HOME_BUTTONS_FONT, HOME_BUTTON_COUNT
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
from .utilities import CONF_UTILITIES
from .weather_pages import CONF_WEATHER_MAX_FIRST

DEFAULT_BLUEPRINT_PATH = "edwardtfn/nspanel_easy_blueprint.yaml"
# Blueprint input -> setting, as in the import.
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


def _put(result: dict[str, Any], key: str, value: Any) -> None:
    """Set an input when it has a value (the blueprint's default applies otherwise)."""
    if value not in (None, "", [], {}):
        result[key] = value


def _item(result: dict[str, Any], key: str, item: Mapping[str, Any] | None, fields: Mapping[str, str]) -> None:
    """The reverse of the import's _item: {entity, field...} -> input key and its companion inputs."""
    if not item or not item.get("entity"):
        return
    result[key] = item["entity"]
    for suffix, field in fields.items():
        value = item.get(field)
        if value not in (None, "", [], False):
            result[f"{key}_{suffix}"] = value


def _int(result: dict[str, Any], key: str, value: Any) -> None:
    if isinstance(value, int) and not isinstance(value, bool):
        result[key] = value


def inputs(settings: Mapping[str, Any]) -> dict[str, Any]:
    """Blueprint inputs for the settings that the import takes over (without nspanel_name)."""
    result: dict[str, Any] = {}
    for key, setting in _PLAIN.items():
        if setting in settings and settings[setting] is not None:
            result[key] = settings[setting]
    for key, setting in _ENTITIES.items():
        _put(result, key, settings.get(setting))
    for key, setting in _COLORS.items():
        _put(result, key, settings.get(setting))
    _int(result, "button_pages_icon_size", settings.get(CONF_ICON_SIZE))

    fields = {"icon": "icon", "icon_color": "icon_color", "label_color": "label_color"}
    graph = {**fields, "graph": "graph", "graph_min": "graph_min", "graph_max": "graph_max"}
    for n, value in enumerate((settings.get(CONF_HOME_VALUES) or [])[:HOME_VALUE_COUNT], start=1):
        _item(result, f"home_value{n:02d}", value, graph)
    for n, chip in enumerate(settings.get(CONF_CHIPS) or [], start=1):
        _item(result, f"chip{n:02d}", chip, {"icon": "icon", "icon_color": "icon_color", "inverted": "inverted"})

    button_fields = {
        "name": "name",
        "icon": "icon",
        "icon_color": "icon_color",
        "confirm": "confirm",
        "state_entity": "state_entity",
        "state_value": "state_value",
        "custom_action": "action",
    }
    for page, data in enumerate((settings.get(CONF_BUTTON_PAGES) or [])[: len(BUTTON_PAGES)]):
        _put(result, f"button_page{page + 1:02d}_label", data.get("label"))
        for n, button in enumerate((data.get("buttons") or [])[:BUTTONS_PER_PAGE], start=1):
            _item(result, f"entity{page * BUTTONS_PER_PAGE + n:02d}", button, button_fields)

    for n, button in enumerate((settings.get(CONF_HOME_BUTTONS) or [])[:HOME_BUTTON_COUNT], start=1):
        _item(result, f"home_custom_button{n:02d}", button, {"icon": "icon", "name": "name", "confirm": "confirm"})
    if "home_custom_button07" in result:  # home button 7's entity is the input "alarm"
        result["alarm"] = result.pop("home_custom_button07")
    _int(result, "custom_buttons_font_size", settings.get(CONF_HOME_BUTTONS_FONT))

    result.update(_hardware(settings.get(CONF_HARDWARE) or {}))
    result.update(_entity_pages(settings))
    _put(result, "climate", settings.get(CONF_CLIMATE))
    _put(result, "climate_chip_visibility", settings.get(CONF_CLIMATE_CHIP))
    _int(result, "climate_page_button_font_size", settings.get(CONF_CLIMATE_BUTTON_FONT))
    _int(result, "button_back_font_size", settings.get(CONF_BACK_FONT))
    _put(result, "decimal_separator", settings.get(CONF_DECIMAL_SEPARATOR))
    if CONF_WEATHER_MAX_FIRST in settings:
        result["weather_forecast_max_first"] = bool(settings[CONF_WEATHER_MAX_FIRST])
    _put(result, "button_tap_behavior", settings.get(CONF_TAP_BEHAVIOR))
    result.update(_screen(settings))
    result.update(_panel_parts(settings))
    result.update(_system(settings))
    _put(result, "home_outdoor_temp_label_color", settings.get(CONF_OUTDOOR_COLOR))
    _put(result, "home_indoor_temp_label_color", settings.get(CONF_INDOOR_COLOR))
    result.update(_utilities(settings.get(CONF_UTILITIES) or {}))
    return result


def _system(settings: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    fields = {"icon": "icon", "icon_color": "icon_color", "label_color": "label_color"}
    for key, prefix in (
        (CONF_CLIMATE_VALUES, "climate_value"),
        (CONF_WATER_HEATER_VALUES, "water_heater_value"),
        (CONF_HUMIDIFIER_VALUES, "humidifier_value"),
    ):
        for n, value in enumerate((settings.get(key) or [])[:4], start=1):
            _item(result, f"{prefix}{n:02d}", value, fields)
    _put(result, "home_indoor_temp_icon", settings.get(CONF_INDOOR_ICON))
    _put(result, "home_indoor_temp_icon_color", settings.get(CONF_INDOOR_ICON_COLOR))
    _put(result, "icon_color_fallback_on", settings.get(CONF_ICON_COLOR_ON))
    _put(result, "icon_color_fallback_off", settings.get(CONF_ICON_COLOR_OFF))
    _put(result, "sun_zone", settings.get(CONF_SUN_ZONE))
    _put(result, "domain_automation_button_action", settings.get(CONF_AUTOMATION_ACTION))
    _int(result, "entity_details_pages_debounce", settings.get(CONF_DETAILS_DEBOUNCE))
    _int(result, "entity_details_pages_update_interval", settings.get(CONF_DETAILS_INTERVAL))
    _int(result, "media_player_update_interval", settings.get(CONF_MEDIA_INTERVAL))
    _int(result, "media_player_update_delay", settings.get(CONF_MEDIA_DELAY))
    return result


def _utilities(utilities: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if "enabled" in utilities:
        result["utilities_enabled"] = bool(utilities["enabled"])
    _put(result, "utilities_page01_label", utilities.get("title"))
    _put(result, "utilities_page01_icon", utilities.get("icon"))
    _put(result, "home_button08_icon", utilities.get("home_icon"))
    _put(result, "home_button08_icon_color", utilities.get("home_icon_color"))
    _int(result, "utilities_page_cursor_width", utilities.get("cursor_width"))
    for name, group in (utilities.get("groups") or {}).items():
        prefix = f"utilities_page01_{name}"
        line = "utilities_page01_main" if name == "home" else prefix
        if "label" in group:  # an empty label hides the default one
            result[f"{prefix}_label"] = group["label"]
        _put(result, f"{prefix}_icon", group.get("icon"))
        _put(result, f"{prefix}_value1", group.get("value1"))
        _put(result, f"{prefix}_value2", group.get("value2"))
        _put(result, f"{line}_line_reference", group.get("line_ref"))
        _put(result, f"{prefix}_color", group.get("color"))
        if group.get("line_inverted"):
            result[f"{line}_line_inverted"] = True
    return result


def _panel_parts(settings: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    fields = {"icon": "icon", "icon_color": "icon_color", "hold_custom_action": "hold_action"}
    for n, button in zip((8, 9), settings.get(CONF_CLIMATE_BUTTONS) or [], strict=False):
        _item(result, f"climate_button{n:02d}", button, fields)
    for key, name in (
        (CONF_CALIBRATION, "temp_calibration_reference"),
        (CONF_RELAY1_ENTITY, "relay_1_entity"),
        (CONF_RELAY2_ENTITY, "relay_2_entity"),
        (CONF_THERMOSTAT_ENTITY, "thermostat_embedded_entity"),
    ):
        _put(result, name, settings.get(key))
    if CONF_USE_REFERENCE in settings:
        result["thermostat_use_temp_reference"] = bool(settings[CONF_USE_REFERENCE])
    return result


def _screen(settings: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    saver = settings.get(CONF_SCREENSAVER) or {}
    if "show_time" in saver:
        result["screensaver_display_time"] = bool(saver["show_time"])
    _int(result, "screensaver_display_time_font_size", saver.get("time_font"))
    _put(result, "screensaver_display_time_font_color", saver.get("time_color"))
    _put(result, "screensaver_background_color", saver.get("background"))
    _put(result, "wake_up_sensors", list(settings.get(CONF_WAKE_UP) or []))
    note = settings.get(CONF_NOTIFICATION) or {}
    _put(result, "home_button04_icon", note.get("icon"))
    _put(result, "home_button04_icon_color01", note.get("color_read"))
    _put(result, "home_button04_icon_color02", note.get("color_unread"))
    _int(result, "chip_font_size", settings.get(CONF_CHIP_FONT))
    _int(result, "unavailable_behavior", settings.get(CONF_UNAVAILABLE))
    _int(result, "home_outdoor_temp_font", settings.get(CONF_OUTDOOR_FONT))
    lead = settings.get(CONF_CALENDAR_LEAD)
    if isinstance(lead, int) and not isinstance(lead, bool):
        result["chip_calendar_lead"] = {"days": lead // 1440, "hours": lead % 1440 // 60, "minutes": lead % 60}
    if CONF_HIDE_ZERO in settings:
        result["value_hide_when_zero"] = bool(settings[CONF_HIDE_ZERO])
    return result


def _entity_pages(settings: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for page, data in enumerate((settings.get(CONF_ENTITY_PAGES) or [])[: len(ENTITY_PAGES)]):
        _put(result, f"entity_page{page + 1:02d}_label", data.get("label"))
        for n, slot in enumerate((data.get("entities") or [])[:ENTITIES_PER_PAGE], start=1):
            _item(result, f"entities_entity{page * ENTITIES_PER_PAGE + n:02d}", slot, {"name": "name", "icon": "icon"})
    _int(result, "entitypages_value_alignment", settings.get(CONF_ENTITY_PAGES_ALIGNMENT))
    if CONF_ENTITY_PAGES_ICONS in settings:
        result["entitypages_show_entities_icons"] = bool(settings[CONF_ENTITY_PAGES_ICONS])
    _put(result, "home_button06_icon", settings.get(CONF_ENTITIES_ICON))
    _put(result, "home_button06_icon_color", settings.get(CONF_ENTITIES_ICON_COLOR))
    qrcode = settings.get(CONF_QRCODE) or {}
    _put(result, "qrcode_label", qrcode.get("title"))
    _put(result, "qrcode_value", qrcode.get("value"))
    _put(result, "home_button05_icon", qrcode.get("icon"))
    _put(result, "qrcode_entity", qrcode.get("entity"))
    _put(result, "home_button05_icon_color", qrcode.get("icon_color"))
    return result


def _hardware(hardware: Mapping[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for side in ("left", "right"):
        button = hardware.get(side) or {}
        for key in ("entity", "state_entity", "name", "label_type", "icon", "color"):
            _put(result, f"{side}_button_{key}", button.get(key))
        if button.get("bar_always_visible"):
            result[f"hw_button_bar_{side}_always_show"] = True
        if button.get("hold_select") == HOLD_CUSTOM:
            result[f"{side}_button_hold_select"] = "Custom Action"
        for kind in ("click", "double_click", "hold"):
            _put(result, f"{side}_button_{kind}_custom_action", button.get(f"{kind}_action"))
    for key, name in (("bars_pages", "hw_buttons_bars_visible_pages"), ("labels_pages", "hw_buttons_labels_pages")):
        if isinstance(hardware.get(key), list):  # an empty list means "on no page", not the default
            result[name] = list(hardware[key])
    for key in ("on", "off"):
        _put(result, f"hw_buttons_bar_color_{key}", hardware.get(f"bar_color_{key}"))
    for n in (1, 2):
        if f"relay{n}_fallback" in hardware:
            result[f"relay_{n}_local_fallback"] = bool(hardware[f"relay{n}_fallback"])
        _put(result, f"relay0{n}_icon", hardware.get(f"relay{n}_icon"))
        _put(result, f"relay0{n}_icon_color", hardware.get(f"relay{n}_icon_color"))
    return result


def automation(
    *,
    automation_id: str,
    alias: str,
    device_id: str,
    settings: Mapping[str, Any],
    kept: Mapping[str, Any] | None = None,
    path: str = DEFAULT_BLUEPRINT_PATH,
) -> dict[str, Any]:
    """One blueprint automation: kept inputs the integration doesn't handle, then the converted settings."""
    values: dict[str, Any] = {k: v for k, v in (kept or {}).items() if not TAKEN.match(k)}
    values.update(inputs(settings))
    return {
        "id": automation_id,
        "alias": alias,
        "description": "Exported by the NSPanel Control integration. Turn it on only after removing the panel from "
        "the integration, or the panel gets its settings twice.",
        "use_blueprint": {"path": path, "input": {"nspanel_name": device_id, **dict(sorted(values.items()))}},
    }


def dump(automations: list[dict[str, Any]]) -> str:
    """YAML for automations.yaml (a list of automations)."""
    text: str = yaml_dump(automations)
    return text

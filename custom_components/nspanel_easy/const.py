"""Constants for the NSPanel Control integration."""

from __future__ import annotations

from typing import Any

DOMAIN = "nspanel_easy"

# Contract with the NSPanel Easy ESPHome firmware, as in blueprint v2026.12.0.
# The firmware checks the blueprint version we report against its own minimum.
COMPAT_BLUEPRINT_VERSION = "2026.12.0"
MIN_ESPHOME_VERSION = (2026, 11, 18)
API_VERSION = (4, 0)

ESPHOME_EVENT = "esphome.nspanel_easy"
# NSPanel Easy, and the NSPanel custom firmware (github.com/wizzard722/nspanel-custom-firmware, ADR 0023).
CUSTOM_MODEL = "nspanel-custom-firmware"
DEVICE_MODELS = ("NSPanel-Easy", CUSTOM_MODEL)

# Delays between action calls, as the blueprint defaults (ms).
DELAY_DEFAULT_MS = 10
DELAY_BOOT_MS = 50

# Default colours (RGB) of the blueprint.
COLOR_ON = [200, 204, 200]
COLOR_OFF = [92, 92, 92]

BOOT_SETTINGS_STEPS = ("display_ack", "setup", "timeout", "reload")

PAGE_HOME = "home"
BUTTON_PAGES = ("buttonpage01", "buttonpage02", "buttonpage03", "buttonpage04")
BUTTONS_PER_PAGE = 8
CHIP_COUNT = 7
HOME_VALUE_COUNT = 4
CUSTOM_HOME_PLACES = 5  # on the custom firmware: as many values, or the indoor temperature and four

# Storage
STORAGE_KEY_PROFILES = f"{DOMAIN}.profiles"
STORAGE_KEY_PAGE = f"{DOMAIN}.page"
STORAGE_VERSION = 1

# Config entry keys
CONF_DEVICE_ID = "device_id"
CONF_PROFILE_ID = "profile_id"
CONF_OVERRIDES = "overrides"
CONF_KEPT_PROFILE = "kept_profile"  # the NSPanel Easy profile a person chose to keep on the custom firmware

# Settings keys (profile and overrides share them)
CONF_DATE_FORMAT = "date_format"
CONF_TIME_FORMAT = "time_format"
CONF_DATE_COLOR = "date_color"
CONF_TIME_COLOR = "time_color"
CONF_COMPACT_UNITS = "compact_unit_display"
CONF_WEATHER = "weather_entity"
CONF_OUTDOOR_TEMP = "outdoor_temp_entity"
CONF_INDOOR_TEMP = "indoor_temp_entity"
CONF_SHOW_OUTDOOR = "show_outdoor_temp"
CONF_SHOW_INDOOR = "show_indoor_temp"
CONF_CHIPS = "chips"
CONF_HOME_VALUES = "home_values"
CONF_HOME_PLACES = "custom_home_places"  # per place: -1 empty, 0 the indoor temperature, 1-5 a home value
CONF_BUTTON_PAGES = "button_pages"
CONF_ICON_SIZE = "button_icon_size"
CONF_TEMPERATURE_UNIT = "temperature_unit"
CONF_DECIMAL_SEPARATOR = "decimal_separator"
# Colour of the panel's housing (the NSPanel comes in black and in white), for the drawings of the panel.
CONF_HOUSING_COLOR = "housing_color"
HOUSING_COLORS = ("black", "white")
CONF_BACK_FONT = "button_back_font"

DEFAULT_SETTINGS: dict[str, Any] = {
    CONF_DATE_FORMAT: "%A, %d.%m",
    CONF_TIME_FORMAT: "%H:%M",
    CONF_DATE_COLOR: [255, 255, 255],
    CONF_TIME_COLOR: [255, 255, 255],
    CONF_COMPACT_UNITS: False,
    CONF_WEATHER: "",
    CONF_OUTDOOR_TEMP: "",
    CONF_INDOOR_TEMP: "",
    CONF_SHOW_OUTDOOR: True,
    CONF_SHOW_INDOOR: True,
    CONF_CHIPS: [],
    CONF_HOME_VALUES: [],
    CONF_BUTTON_PAGES: [],
    CONF_ICON_SIZE: 8,
    CONF_TEMPERATURE_UNIT: "°C",
    CONF_DECIMAL_SEPARATOR: ".",
    CONF_BACK_FONT: 8,
}

# Sidebar page ("NSPanels").
SIGNAL_PANELS_UPDATED = f"{DOMAIN}_panels_updated"
PANEL_URL_PATH = DOMAIN
PANEL_TITLE = "NSPanels"
PANEL_ICON = "mdi:tablet-dashboard"
PANEL_COMPONENT = "nspanel-easy-panel"
FRONTEND_URL = f"/{DOMAIN}/frontend"

# Overrides of the panel's own entities, for when their entity ids were renamed (blueprint "Entity override").
CONF_RELAY1_ENTITY = "relay1_entity"
CONF_RELAY2_ENTITY = "relay2_entity"
CONF_THERMOSTAT_ENTITY = "thermostat_entity"

# System options of the blueprint.
CONF_AUTOMATION_ACTION = "automation_button_action"  # toggle (default) or trigger
CONF_ICON_COLOR_ON = "icon_color_on"
CONF_ICON_COLOR_OFF = "icon_color_off"
CONF_SUN_ZONE = "sun_zone"
CONF_INDOOR_ICON = "indoor_temp_icon"
CONF_INDOOR_ICON_COLOR = "indoor_temp_icon_color"
CONF_DETAILS_DEBOUNCE = "details_debounce_ms"
CONF_DETAILS_INTERVAL = "details_interval_s"
CONF_MEDIA_INTERVAL = "media_interval_ms"
CONF_MEDIA_DELAY = "media_delay_ms"

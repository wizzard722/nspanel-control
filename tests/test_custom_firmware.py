"""Tests of the driver for the NSPanel custom firmware (ADR 0023)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy.config_flow import _check_device
from custom_components.nspanel_easy.const import CUSTOM_MODEL, DOMAIN, SIGNAL_PANELS_UPDATED
from custom_components.nspanel_easy.custom_coordinator import CustomPanelCoordinator
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.profiles import async_get_profile_store
from custom_components.nspanel_easy.utilities import rgb565
from custom_components.nspanel_easy.websocket import async_panels

from .conftest import PREFIX

CUSTOM_ACTIONS = (
    "settings",
    "theme",
    "grid_pages",
    "grid_page",
    "slot",
    "slot_state",
    "home_text",
    "home_value",
    "chip",
    "hw_bar",
    "entity_pages",
    "entity_page",
    "entity_row",
    "weather_day",
    "screensaver",
    "qrcode",
    "utilities",
    "utility",
    "graph",
    "graph_now",
    "details_show",
    "details_button",
    "night",
    "wake",
    "config_done",
)


def _states(values: dict[str, str]) -> Any:
    return values.get


def _attrs(values: dict[tuple[str, str], Any]) -> Any:
    return lambda entity, attribute: values.get((entity, attribute))


# ----- pure functions ------------------------------------------------------


def test_is_custom_model() -> None:
    assert cf.is_custom_model(CUSTOM_MODEL)
    assert not cf.is_custom_model("NSPanel-Easy")
    assert not cf.is_custom_model(None)


def test_slot_state() -> None:
    get = _states({"light.a": "on", "light.b": "off", "light.c": "unavailable"})
    assert cf.slot_state("light.a", get) == 1
    assert cf.slot_state("light.b", get) == 0
    modes = ("heat", "cool", "heat_cool", "auto", "dry", "fan_only", "off")
    assert [cf.slot_state(m, _states({m: m})) for m in modes] == [1, 1, 1, 1, 1, 1, 0]
    assert cf.slot_state("light.c", get) == -1
    assert cf.slot_state("light.missing", get) == -1
    assert cf.slot_state("", get) == 0


def test_theme_and_theme_call() -> None:
    assert cf.theme({}) == {"name": "graphite", **cf.THEMES["graphite"]}
    own = cf.theme({cf.CONF_THEME: {"name": "red", "accent": [255, 0, 0], "tile": None}})
    assert own["name"] == "red"
    assert own["accent"] == [255, 0, 0]
    assert own["tile"] == cf.THEMES[cf.DEFAULT_THEME]["tile"]
    action, data = cf.theme_call({cf.CONF_THEME: {"name": "", "accent": [255, 0, 0]}})
    assert action == "theme"
    assert data["name"] == "custom"
    assert data["accent"] == rgb565([255, 0, 0])
    assert set(data) == {"name", *cf.THEME_COLORS}


def test_named_and_light_themes() -> None:
    light = cf.theme({cf.CONF_THEME: "light"})
    assert light["name"] == "light"
    assert light["background"] == cf.THEMES["light"]["background"]
    on_light = cf.theme({cf.CONF_THEME: {"base": "sand", "accent": [1, 2, 3]}})
    assert on_light["name"] == "custom"
    assert on_light["tile"] == cf.THEMES["sand"]["tile"]
    assert on_light["accent"] == [1, 2, 3]
    assert cf.theme({cf.CONF_THEME: "unknown"})["name"] == "graphite"
    assert all(name in cf.THEMES for name in cf.LIGHT_THEMES)
    for colours in cf.THEMES.values():
        assert set(colours) == set(cf.THEME_COLORS)


def test_background_themes() -> None:
    """The firmware picks the picture by the theme's name: own colours keep it, and every picture is there."""
    pictures = Path(cf.__file__).parent / "frontend/pictures"
    for name in cf.BACKGROUND_THEMES:
        assert cf.theme({cf.CONF_THEME: name}) == {"name": name, **cf.THEMES[name]}
        assert cf.theme_call({cf.CONF_THEME: {"base": name, "accent": [1, 2, 3]}})[1]["name"] == name
        assert (pictures / f"background-{name}.png").is_file()
    assert cf.theme({cf.CONF_THEME: {"base": "sand", "name": "horizon"}})["name"] == "sand"


def test_custom_settings_schema() -> None:
    import voluptuous as vol

    from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

    ok = SETTINGS_SCHEMA(
        {
            "custom_theme": {"base": "light-blue", "accent": [10, 20, 30]},
            "custom_language": "nl",
            "custom_sleep_s": 0,
            "custom_brightness": 80,
            "custom_home_after_s": 30,
        }
    )
    assert ok["custom_theme"]["base"] == "light-blue"
    assert SETTINGS_SCHEMA({"custom_theme": "sand"})["custom_theme"] == "sand"
    for bad in ({"custom_theme": "pink"}, {"custom_brightness": 0}, {"custom_language": "de"}):
        with pytest.raises(vol.Invalid):
            SETTINGS_SCHEMA(bad)


def test_settings_call() -> None:
    action, data = cf.settings_call({})
    assert action == "settings"
    assert data["relay1_local"] is True
    assert data["relay2_local"] is True
    assert data["language"] == "en"
    assert data["sleep_s"] == data["home_after_s"] == 60
    assert data["unit_space"] is True
    settings = {
        "hardware": {"left": {"entity": "switch.nspanel_relay_1"}, "right": {"entity": "light.hal"}},
        cf.CONF_LANGUAGE: "nl",
        cf.CONF_SLEEP_S: 0,
        cf.CONF_HOME_AFTER_S: 0,
        "decimal_separator": ",",
        "compact_unit_display": True,
    }
    _, data = cf.settings_call(settings, {"relay1": "switch.nspanel_relay_1", "relay2": "switch.nspanel_relay_2"})
    assert data["relay1_local"] is True
    assert data["relay2_local"] is False
    assert data["language"] == "nl"
    assert data["sleep_s"] == data["home_after_s"] == 0  # 0 (never) is kept
    assert data["decimal_separator"] == ","
    assert data["unit_space"] is False


def test_grid_and_slot_calls() -> None:
    settings = {
        "home_buttons": [{"entity": "light.hal", "name": "Hal", "icon": "mdi:lightbulb"}, "bad"],
        "button_pages": [
            {"label": "Living", "buttons": [{"entity": "light.a", "state_entity": "binary_sensor.a"}, None]},
            {"label": "Empty", "buttons": [{"entity": ""}]},
            {"label": "Third", "buttons": [{"entity": "switch.c", "icon_color": [1, 2, 3]}]},
        ],
    }
    assert cf.grid_page_count(settings) == 3
    get = _states({"light.hal": "on", "binary_sensor.a": "off"})
    calls = cf.slot_calls(settings, get, lambda e, own: own or "mdi:lamp", lambda e: f"Name {e}")
    home = [data for action, data in calls if action == "slot" and data["page"] == 0]
    assert len(home) == cf.CUSTOM_HOME_SLOTS
    assert home[0]["label"] == "Hal"
    assert home[0]["icon"] == icon_char("mdi:lightbulb")
    assert home[0]["state"] == 1
    assert home[1]["icon"] == ""
    grid = [data for action, data in calls if action == "slot" and data["page"] == 1]
    assert len(grid) == cf.CUSTOM_GRID_SLOTS
    assert grid[0]["label"] == "Name light.a"
    assert grid[0]["state"] == 0
    third = next(data for action, data in calls if action == "slot" and data["page"] == 3 and data["slot"] == 1)
    assert third["color_on"] == rgb565([1, 2, 3])
    assert third["state"] == -1
    assert ("grid_page", {"page": 1, "title": "Living"}) in calls
    assert cf.slot_entities(settings) == {
        "light.hal": [(0, 1)],
        "light.a": [(1, 1)],
        "binary_sensor.a": [(1, 1)],
        "switch.c": [(3, 1)],
    }


def test_home_text_calls() -> None:
    settings = {"decimal_separator": ",", "outdoor_temp_entity": "sensor.out", "indoor_temp_entity": "climate.living"}
    get = _states({"sensor.out": "7.46", "weather.home": "rainy"})
    attrs = _attrs({("climate.living", "current_temperature"): 21})
    calls = dict((data["field"], data["value"]) for _, data in cf.home_text_calls(settings, "weather.home", get, attrs))
    assert calls == {"temp_out": "7,5 °C", "temp_in": "21,0 °C", "weather_icon": icon_char("mdi:weather-rainy")}
    assert cf.home_text_entities(settings, "weather.home") == ["sensor.out", "climate.living", "weather.home"]

    # From the weather entity, the indoor sensor of the panel, compact units
    settings = {"compact_unit_display": True, "indoor_temp_entity": "sensor.in"}
    get = _states({"sensor.in": "x"})
    attrs = _attrs({("weather.home", "temperature"): 3})
    calls = dict((data["field"], data["value"]) for _, data in cf.home_text_calls(settings, "weather.home", get, attrs))
    assert calls == {"temp_out": "3.0°C", "temp_in": "", "weather_icon": ""}

    # Hidden, and no weather
    settings = {"show_outdoor_temp": False, "show_indoor_temp": False}
    calls = dict((data["field"], data["value"]) for _, data in cf.home_text_calls(settings, "", get, attrs))
    assert calls == {"temp_out": "", "temp_in": " ", "weather_icon": ""}
    settings = {}
    calls = dict((data["field"], data["value"]) for _, data in cf.home_text_calls(settings, "", get, attrs))
    assert calls["temp_out"] == ""
    assert calls["temp_in"] == ""


def test_value_text() -> None:
    assert cf.value_text("21.456", "°C", 1, {"decimal_separator": ","}) == "21,5 °C"
    assert cf.value_text("21.456", "%", None, {"compact_unit_display": True}) == "21.456%"
    assert cf.value_text("open", None, 1, {}) == "open"
    assert cf.value_text("unavailable", "W", 0, {}) == "-"
    assert cf.value_text(None, "W", 0, {}) == "-"


def test_home_values_chips_and_bars() -> None:
    settings = {
        "home_values": [
            {"entity": "sensor.power", "icon": "mdi:flash", "icon_color": [255, 0, 0]},
            {"entity": "sensor.hum"},
            {"entity": ""},
        ],
        "chips": [
            {"entity": "binary_sensor.door", "icon": "mdi:door-open"},
            {"entity": "binary_sensor.window", "inverted": True},
            {"entity": "light.off"},
            "bad",
        ],
        "hardware": {"left": {"entity": "switch.nspanel_relay_1"}, "right": {"entity": "light.hal"}},
    }
    get = _states(
        {
            "sensor.power": "1234.5",
            "sensor.hum": "54",
            "binary_sensor.door": "on",
            "binary_sensor.window": "off",
            "light.off": "off",
            "light.hal": "on",
        }
    )
    attrs = _attrs({("sensor.power", "unit_of_measurement"): "W"})

    def icon(entity: str, own: str) -> str:
        return own or {"sensor.hum": "mdi:water-percent"}.get(entity, "mdi:window-closed")

    values = [
        data
        for _, data in cf.home_value_calls(settings, get, attrs, icon, lambda e: 0 if e == "sensor.power" else None)
    ]
    assert len(values) == 5
    assert values[0] == {"index": 1, "icon": icon_char("mdi:flash"), "value": "1234 W", "color": rgb565([255, 0, 0])}
    assert values[1]["icon"] == icon_char("mdi:water-percent")
    assert values[1]["value"] == "54"
    assert values[2]["icon"] == values[3]["icon"] == ""
    chips = [data for _, data in cf.chip_calls(settings, get, attrs, icon)]
    assert len(chips) == 7
    assert chips[0]["icon"] == icon_char("mdi:door-open")
    assert chips[1]["icon"] == icon_char("mdi:window-closed")  # inverted: in colour while off
    on, off = (rgb565(cf.theme({})[key]) for key in ("accent", "muted"))
    assert [chip["color"] for chip in chips] == [on, on, off, 0, 0, 0, 0]
    assert chips[2]["icon"] == icon_char("mdi:window-closed") and chips[3]["icon"] == ""
    # The panel's own relay is sent too, because the panel keeps a bar hidden until it gets a new state
    left, right = cf.hw_bar_calls(settings, get)
    assert (left, right) == (("hw_bar", {"side": "left", "state": 0}), ("hw_bar", {"side": "right", "state": 1}))
    # No bar for a button without an entity
    empty = {**settings, "hardware": {"right": {"entity": "light.hal"}}}
    assert cf.hw_bar_calls(empty, get) == [("hw_bar", {"side": "left", "state": -1}), right]
    hidden = {**settings, "hardware": {**settings["hardware"], "bars_pages": []}}
    assert cf.hw_bar_calls(hidden, get) == [
        ("hw_bar", {"side": "left", "state": -1}),
        ("hw_bar", {"side": "right", "state": -1}),
    ]
    assert cf.home_entities(settings) == sorted(
        {
            "sensor.power",
            "sensor.hum",
            "binary_sensor.door",
            "binary_sensor.window",
            "light.off",
            "switch.nspanel_relay_1",
            "light.hal",
        }
    )


@pytest.mark.parametrize(
    ("state", "action", "visibility", "icon"),
    [
        ("heat", "heating", None, "mdi:thermometer-lines"),
        ("heat", "idle", None, ""),
        ("heat", "idle", "always", "mdi:thermometer"),
        ("cool", None, None, "mdi:snowflake"),
        ("fan_only", None, None, "mdi:fan"),
        ("cool", "cooling", "never", ""),
        ("off", None, None, ""),
        ("unavailable", None, "always", ""),
    ],
)
def test_climate_chip(state: str, action: str | None, visibility: str | None, icon: str) -> None:
    settings = {"climate_entity": "climate.a", "climate_chip_visibility": visibility, "chips": [{"entity": "light.a"}]}
    get = _states({"climate.a": state, "light.a": "off"})
    chips = cf.chip_calls(settings, get, _attrs({("climate.a", "hvac_action"): action}), lambda e, o: "mdi:lamp")
    # The first place without a chip of the profile
    assert [data["icon"] for _, data in chips] == [icon_char("mdi:lamp"), icon_char(icon), "", "", "", "", ""]
    assert "climate.a" in cf.home_entities(settings)


def test_climate_chip_leaves_the_profiles_chips() -> None:
    lamps = {f"light.l{n}": "on" for n in range(7)}
    settings = {"climate_entity": "climate.a", "chips": [{"entity": entity} for entity in lamps]}

    def shown(states: dict[str, str]) -> list[str]:
        get = _states({"climate.a": "heat", **states})
        return [entity for entity, icon, _ in cf.chips(settings, get, _attrs({}), lambda e, o: "mdi:lamp") if icon]

    assert shown(lamps) == shown({**lamps, "light.l3": "off"}) == list(lamps)  # all 7 are in use: no room


def test_entity_pages() -> None:
    settings = {
        "entity_pages": [
            {"label": "Energy", "entities": [{"entity": "sensor.power", "name": "Power"}, {"entity": ""}]},
            {"label": "Empty", "entities": []},
            "bad",
        ],
        "entities_icon_color": [1, 2, 3],
    }
    assert cf.entity_page_count(settings) == 1
    calls = cf.entity_page_calls(settings, lambda e, own: "mdi:flash", lambda e: "12 W", lambda e: "Name")
    assert calls[0] == ("entity_pages", {"count": 1})
    assert calls[1] == ("entity_page", {"page": 1, "title": "Energy"})
    rows = [data for action, data in calls if action == "entity_row"]
    assert len(rows) == cf.CUSTOM_ENTITY_ROWS
    assert rows[0] == {
        "page": 1,
        "row": 1,
        "icon": icon_char("mdi:flash"),
        "name": "Power",
        "value": "12 W",
        "color": rgb565([1, 2, 3]),
    }
    assert rows[1]["name"] == ""
    no_icons = {**settings, "entity_pages_show_icons": False}
    _action, data = cf.entity_row_call(
        1, 1, {"entity": "sensor.x"}, no_icons, lambda e, o: "mdi:flash", str, lambda e: ""
    )
    assert data["icon"] == ""
    assert data["name"] == "sensor.x"
    assert list(cf.entity_rows(settings)) == ["sensor.power"]


def test_weather_days() -> None:
    days = [
        [{"condition": "rainy", "temperature": 8.6, "templow": 3.2, "precipitation": 2.5}],
        [{"condition": "sunny", "temperature": 10}, {"temperature": 12, "precipitation": "x", "templow": True}],
        [],
    ]
    calls = [
        data for _, data in cf.weather_day_calls({"custom_language": "nl", "decimal_separator": ","}, days, 0, "°C")
    ]
    assert len(calls) == cf.CUSTOM_WEATHER_DAYS
    assert calls[0] == {
        "day": 1,
        "name": "Vandaag",
        "icon": icon_char("mdi:weather-rainy"),
        "high": "9 °C",
        "low": "3 °C",
        "extra": "2,5 mm",
    }
    assert calls[1]["name"] == "di"
    assert calls[1]["low"] == "10 °C"
    assert calls[2] == {"day": 3, "name": "", "icon": "", "high": "", "low": "", "extra": ""}
    swapped = cf.weather_day_calls({"weather_forecast_max_first": False}, days, 6, "°F")[0][1]
    assert (swapped["high"], swapped["low"], swapped["name"]) == ("3 °F", "9 °F", "Today")
    hidden = [data for _, data in cf.weather_day_calls({"custom_weather": False}, days, 0, "°C")]
    assert len(hidden) == cf.CUSTOM_WEATHER_DAYS and not any(d["name"] or d["icon"] or d["high"] for d in hidden)
    assert cf.screensaver_call({"custom_idle_s": 30}) == ("screensaver", {"idle_s": 30})


def test_weather_now() -> None:
    settings = {"decimal_separator": ","}
    days = [[{"condition": "cloudy", "temperature": 11.4, "templow": 9.6}]]
    today = cf.weather_day_calls(settings, days, 4, "°C", True)[0]
    assert (today[1]["high"], today[1]["low"]) == ("11°", "10°")
    assert cf.weather_now_call(settings, "cloudy", "Bewolkt", "KNMI", 12.2, "°C", today) == (
        "weather_now",
        {
            "icon": icon_char("mdi:weather-cloudy"),
            "state": "Bewolkt",
            "source": "KNMI",
            "temp": "12,2 °C",
            "range": "11° / 10°",
        },
    )
    only_now = cf.weather_day_calls(settings, [[{"condition": "cloudy", "temperature": 12.2}]], 4, "°C", True)[0]
    assert cf.weather_now_call(settings, "cloudy", "Bewolkt", "KNMI", 12.2, "°C", only_now)[1]["range"] == ""
    # Without the page, or a weather entity, everything is empty
    hidden = cf.weather_now_call({"custom_weather": False}, "cloudy", "Bewolkt", "KNMI", 12.2, "°C", today)
    assert not any(hidden[1].values())
    assert not any(cf.weather_now_call(settings, None, "", "", None, "°C", today)[1].values())


def test_qrcode() -> None:
    settings = {
        "qrcode": {"title": "Guests", "value": "WIFI:S:guest;;", "text": "Guest Wi-Fi", "entity": "input_text.qr"}
    }
    assert cf.qrcode_call(settings, "") == (
        "qrcode",
        {"title": "Guests", "value": "WIFI:S:guest;;", "message": "Guest Wi-Fi"},
    )
    assert cf.qrcode_call(settings, "from entity")[1]["value"] == "from entity"
    assert cf.qrcode_call(settings, "x" * 201)[1] == {"title": "Guests", "value": "", "message": ""}
    assert cf.qrcode_call({}, "")[1]["value"] == ""
    assert cf.qrcode_entity(settings) == "input_text.qr"
    assert cf.qrcode_button_call(settings)[1] == {"enabled": False, "icon": "", "color": -1, "label": "Guests"}
    own = {"qrcode": {"home_button": True, "icon": "mdi:wifi"}, "custom_language": "nl"}
    button = {"enabled": True, "icon": icon_char("mdi:wifi"), "color": -1, "label": "QR-code"}
    assert cf.qrcode_button_call(own) == ("qrcode_button", button)
    assert cf.qrcode_entity({}) == ""


UTILITIES = {
    "utilities": {
        "enabled": True,
        "title": "Energy",
        "groups": {
            "grid": {"value1": "sensor.grid", "line_ref": "sensor.grid"},
            "group01": {
                "label": "Solar",
                "icon": "mdi:solar-power",
                "color": [255, 200, 0],
                "value1": "sensor.solar",
                "value2": "sensor.solar_today",
                "line_ref": "sensor.solar",
                "line_inverted": True,
            },
            "group02": {"label": "Unused"},
        },
    }
}


def test_utilities_calls() -> None:
    get_state = _states({"sensor.grid": "-250", "sensor.solar": "300", "sensor.solar_today": "4.25"})
    get_attr = _attrs(
        {("sensor.grid", "unit_of_measurement"): "W", ("sensor.solar_today", "unit_of_measurement"): "kWh"}
    )
    calls = cf.utilities_calls(UTILITIES, get_state, get_attr, lambda e: 1 if e == "sensor.solar_today" else None)
    assert calls[0] == ("utilities", {"enabled": True, "title": "Energy"})
    assert len(calls) == 1 + cf.UTILITY_GROUPS
    grid = calls[1][1]
    assert grid["label"] == "Grid"
    assert grid["icon"] == icon_char("mdi:transmission-tower")
    assert grid["value1"] == "-250 W"
    assert grid["flow"] == -1
    solar = calls[2][1]
    assert solar["color"] == rgb565([255, 200, 0])
    assert solar["value2"] == "4.2 kWh"  # one decimal, rounded half to even by format
    assert solar["flow"] == -1  # inverted
    assert calls[3][1] == {"index": 3, "icon": "", "color": 0, "label": "", "value1": "", "value2": "", "flow": 0}
    assert calls[8][1]["label"] == ""  # home without entities is hidden
    off = cf.utilities_calls({}, get_state, get_attr, lambda e: None)
    assert off[0] == ("utilities", {"enabled": False, "title": "Utilities Dashboard"})
    no_flow = cf.utility_call(1, {"value1": "sensor.grid"}, {}, get_state, get_attr, lambda e: None)
    assert no_flow[1]["flow"] == 0
    assert no_flow[1]["icon"] == icon_char("mdi:flash")


def test_utility_entities() -> None:
    assert cf.utility_entities(UTILITIES) == {
        "sensor.grid": [1],
        "sensor.solar": [2],
        "sensor.solar_today": [2],
    }
    assert cf.utility_entities({}) == {}


def test_home_value() -> None:
    settings = {"home_values": [{"entity": "sensor.a", "graph": True}, {"entity": ""}]}
    assert cf.home_value(settings, 1)["entity"] == "sensor.a"
    assert cf.home_value(settings, 2) == {}
    assert cf.home_value(settings, 5) == {}
    assert cf.home_value({}, 1) == {}


def test_graph_points() -> None:
    assert cf.graph_points(["0", "", "10", "", "20"]) == ("0,0,0,255", [10.0, 20.0])
    points, found = cf.graph_points(["0", "5", "x", "15"], 0, 20)
    assert points == "64,64,191"
    assert found == [5.0, 15.0]
    assert cf.graph_points(["0", "7", "7"])[0] == "128,128"  # a flat line in the middle
    assert cf.graph_points(["0", "50"], 0, 20)[0] == "255"  # clipped
    assert cf.graph_points(["0", "", ""]) == ("", [])
    assert cf.graph_points([]) == ("", [])
    assert len(cf.graph_points(["0", *["1"] * 400])[0].split(",")) == cf.GRAPH_POINTS


def test_graph_call() -> None:
    call = cf.graph_call("Power", "i", 5, "12 W", ["0", "10", "20"], {"graph_max": "40"}, lambda n: f"{n:g} W")
    assert call == (
        "graph",
        {
            "title": "Power",
            "icon": "i",
            "color": 5,
            "now": "12 W",
            "high": "20 W",
            "low": "10 W",
            "mean": "15 W",
            "points": "0,85",
        },
    )
    empty = cf.graph_call("Power", "i", 5, "-", [], {}, str)[1]
    assert (empty["high"], empty["points"]) == ("", "")


def test_night_call() -> None:
    settings = {"custom_night_brightness": 5, "custom_night_from": "22:30", "custom_night_to": "07:00:00"}
    assert cf.night_call(settings) == ("night", {"brightness": 5, "from_min": 1350, "to_min": 420})
    assert cf.night_call({}) == ("night", {"brightness": 20, "from_min": 0, "to_min": 0})
    assert cf.night_call({"custom_night_from": "late", "custom_night_to": "99:00"})[1]["from_min"] == 0
    assert cf.night_call({"custom_night_to": "99:00"})[1]["to_min"] == 1439


def test_config_calls_end_with_config_done() -> None:
    calls = cf.config_calls({}, "", _states({}), _attrs({}), lambda _e, own: own, str, "7")
    assert calls[0][0] == "settings"
    assert calls[1][0] == "theme"
    assert calls[2] == ("grid_pages", {"count": 0})
    assert calls[-1] == ("config_done", {"version": "7"})


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"type": "tap", "page": "0", "slot": "2", "action": "short"}, ("home", "button02", "short_click")),
        ({"type": "tap", "page": "3", "slot": "8", "action": "long"}, ("buttonpage03", "button08", "long_click")),
        ({"type": "hw_button", "button": "left", "action": "short"}, ("home", "hw_bt_left", "short_click")),
        ({"type": "hw_button", "button": "middle", "action": "short"}, None),
        ({"type": "tap", "page": "0", "slot": "9", "action": "short"}, None),
        ({"type": "tap", "page": "x", "slot": "1", "action": "short"}, None),
        ({"type": "tap", "page": "1", "slot": "1", "action": "triple"}, None),
    ],
)
def test_click_data(data: dict[str, Any], expected: tuple[str, str, str] | None) -> None:
    result = cf.click_data(data)
    if expected is None:
        assert result is None
    else:
        assert result == {"page": expected[0], "component": expected[1], "command": expected[2]}


# ----- the coordinator -----------------------------------------------------


@pytest.fixture
def custom_device(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="0.1.0")
    assert device is not None
    return device


@pytest.fixture
def custom_calls(hass: HomeAssistant) -> dict[str, list[ServiceCall]]:
    return {action: async_mock_service(hass, "esphome", f"{PREFIX}_{action}") for action in CUSTOM_ACTIONS}


def _event(hass: HomeAssistant, device_id: str, api: str = "1", **data: Any) -> None:
    hass.bus.async_fire(cf.CUSTOM_EVENT, {"device_id": device_id, "device_name": PREFIX, "api_version": api, **data})


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_hyphen_in_device_name(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    """ESPHome registers the actions of "nspanel-dev" as esphome.nspanel_dev_..."""
    done = async_mock_service(hass, "esphome", "nspanel_dev_config_done")
    await _setup(hass, config_entry)
    hass.bus.async_fire(
        cf.CUSTOM_EVENT,
        {"device_id": custom_device.id, "device_name": "nspanel-dev", "api_version": "1", "type": "boot"},
    )
    await hass.async_block_till_done()
    assert len(done) == 1


async def test_versions_on_the_page(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """The version of the display file comes from the panel's sensor and stays known while the panel is offline."""
    sensor = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor", "esphome", "tft", device_id=custom_device.id, suggested_object_id="p_tft_version"
        )
        .entity_id
    )
    hass.states.async_set(sensor, "1.0.2")
    await _setup(hass, config_entry)
    assert async_panels(hass)[0]["tft_version"] == "1.0.2"
    sent = []
    async_dispatcher_connect(hass, SIGNAL_PANELS_UPDATED, lambda: sent.append(async_panels(hass)[0]))
    hass.states.async_set(sensor, "1.0.3")
    await hass.async_block_till_done()
    assert sent[-1]["tft_version"] == "1.0.3"
    dr.async_get(hass).async_update_device(custom_device.id, sw_version="1.0.3")
    await hass.async_block_till_done()
    assert sent[-1]["firmware"] == "1.0.3"
    for state in hass.states.async_all():
        if state.entity_id == sensor or state.entity_id.endswith("_device_name"):
            hass.states.async_set(state.entity_id, "unavailable")
    await hass.async_block_till_done()
    assert (sent[-1]["available"], sent[-1]["tft_version"]) == (False, "1.0.3")


async def test_config_flow_accepts_custom_firmware(hass: HomeAssistant, custom_device: dr.DeviceEntry) -> None:
    assert _check_device(custom_device) is None


async def test_setup_sends_configuration(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("light.plafond", "on", {"friendly_name": "Plafond"})
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    coordinator = config_entry.runtime_data
    assert isinstance(coordinator, CustomPanelCoordinator)
    assert len(custom_calls["settings"]) == 1
    assert len(custom_calls["theme"]) == 1
    assert custom_calls["grid_pages"][0].data == {"count": 1}
    assert custom_calls["grid_page"][0].data == {"page": 1, "title": "Woonkamer"}
    slots = [c.data for c in custom_calls["slot"] if c.data["page"] == 1]
    assert slots[0]["label"] == "Plafond"
    assert slots[0]["state"] == 1
    assert slots[1]["state"] == -1  # cover.rolluik has no state
    assert custom_calls["config_done"][0].data == {"version": "1"}
    assert coordinator.last_settings_sent is not None

    # A boot of the panel: everything again, with a new version
    _event(hass, custom_device.id, type="boot")
    await hass.async_block_till_done()
    assert custom_calls["config_done"][-1].data == {"version": "2"}
    assert coordinator.compatibility == "compatible"
    assert coordinator.api_version == "1"

    # A state change sends only the state of its slot
    hass.states.async_set("light.plafond", "off")
    await hass.async_block_till_done()
    assert custom_calls["slot_state"][-1].data == {"page": 1, "slot": 1, "state": 0}

    # An icon that follows the state goes along when it changes
    hass.states.async_set("cover.rolluik", "open", {"device_class": "shutter"})
    await hass.async_block_till_done()
    assert custom_calls["slot"][-1].data["icon"] == icon_char("mdi:window-shutter-open")
    sent = len(custom_calls["slot"])
    hass.states.async_set("cover.rolluik", "closed", {"device_class": "shutter"})
    await hass.async_block_till_done()
    assert len(custom_calls["slot"]) == sent + 1
    assert custom_calls["slot"][-1].data["icon"] == icon_char("mdi:window-shutter")

    # A profile change is applied live
    store = coordinator.profiles
    await store.async_update_settings("p1", {"button_pages": []})
    await hass.async_block_till_done()
    assert custom_calls["grid_pages"][-1].data == {"count": 0}
    assert custom_calls["config_done"][-1].data == {"version": "3"}


async def test_home_texts_follow_their_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("weather.home", "sunny", {"temperature": 7.5})
    hass.states.async_set("sensor.power", "100.25", {"unit_of_measurement": "W"})
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"home_values": [{"entity": "sensor.power"}]})
    area = ar.async_get(hass).async_create("Living room")
    dr.async_get(hass).async_update_device(custom_device.id, area_id=area.id)
    await _setup(hass, config_entry)
    assert {"field": "room", "value": "Living room"} in [c.data for c in custom_calls["home_text"]]
    first = [c.data for c in custom_calls["home_value"] if c.data["index"] == 1][-1]
    assert first["value"] == "100.25 W"
    hass.states.async_set("sensor.power", "7", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    assert custom_calls["home_value"][-4].data["value"] == "7 W"
    count = len(custom_calls["home_text"])
    hass.states.async_set("weather.home", "rainy", {"temperature": 6})
    await hass.async_block_till_done()
    sent = {c.data["field"]: c.data["value"] for c in custom_calls["home_text"][count:]}
    assert sent["temp_out"] == "6.0 °C"
    assert sent["weather_icon"] == icon_char("mdi:weather-rainy")


async def test_entity_pages_and_weather_follow_their_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("sensor.power", "10", {"unit_of_measurement": "W", "friendly_name": "Power"})
    hass.states.async_set("weather.home", "sunny", {"temperature": 7, "supported_features": 1})

    async def forecasts(call: ServiceCall) -> dict[str, Any]:
        now = dt_util.now().isoformat()
        return {"weather.home": {"forecast": [{"datetime": now, "condition": "cloudy", "temperature": 9}]}}

    hass.services.async_register("weather", "get_forecasts", forecasts, supports_response=SupportsResponse.ONLY)
    store = await async_get_profile_store(hass)
    hass.states.async_set("input_text.qr", "unknown")
    await store.async_update_settings(
        "p1",
        {
            "entity_pages": [{"label": "Energy", "entities": [{"entity": "sensor.power"}]}],
            "custom_idle_s": 20,
            "qrcode": {"entity": "input_text.qr", "value": "fixed"},
        },
    )
    await _setup(hass, config_entry)
    assert custom_calls["entity_pages"][-1].data == {"count": 1}
    assert custom_calls["entity_row"][0].data["value"] == "10 W"
    assert custom_calls["weather_day"][0].data["icon"] == icon_char("mdi:weather-cloudy")
    assert custom_calls["screensaver"][-1].data == {"idle_s": 20}
    assert custom_calls["qrcode"][-1].data["value"] == "fixed"
    hass.states.async_set("input_text.qr", "WIFI:S:home;;")
    await hass.async_block_till_done()
    assert custom_calls["qrcode"][-1].data["value"] == "WIFI:S:home;;"
    hass.states.async_set("sensor.power", "unavailable")
    await hass.async_block_till_done()
    assert custom_calls["entity_row"][-1].data["value"] == "-"
    sent = len(custom_calls["weather_day"])
    hass.states.async_set("weather.home", "rainy", {"temperature": 6, "supported_features": 1})
    await hass.async_block_till_done()
    assert len(custom_calls["weather_day"]) == sent + cf.CUSTOM_WEATHER_DAYS


async def test_weather_now_is_of_the_chosen_weather(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    now_calls = async_mock_service(hass, "esphome", f"{PREFIX}_weather_now")
    hass.states.async_set("weather.aaa", "sunny", {"temperature": 30, "friendly_name": "Other"})
    hass.states.async_set("weather.knmi", "cloudy", {"temperature": 12.2, "friendly_name": "KNMI"})
    hass.states.async_set("sensor.garden", "3.0")
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"weather_entity": "weather.knmi", "outdoor_temp_entity": "sensor.garden"})
    await _setup(hass, config_entry)
    assert now_calls[-1].data["source"] == "KNMI"
    assert now_calls[-1].data["temp"] == "12.2 °C"
    assert now_calls[-1].data["icon"] == icon_char("mdi:weather-cloudy")
    assert custom_calls["weather_day"][0].data["high"] == "12°"
    hass.states.async_set("weather.knmi", "rainy", {"temperature": 9, "friendly_name": "KNMI"})
    await hass.async_block_till_done()
    assert now_calls[-1].data["temp"] == "9.0 °C"


async def test_weather_without_forecast(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("weather.home", "sunny", {"temperature": 7})
    await _setup(hass, config_entry)
    assert custom_calls["weather_day"][0].data["icon"] == icon_char("mdi:weather-sunny")
    assert custom_calls["weather_day"][1].data["icon"] == ""
    # Without the weather page the weather stays on home
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_weather": False})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert custom_calls["weather_day"][-cf.CUSTOM_WEATHER_DAYS].data["name"] == ""
    assert {c.data["field"]: c.data["value"] for c in custom_calls["home_text"]}["weather_icon"] == (
        icon_char("mdi:weather-sunny")
    )


async def test_taps_and_buttons(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    toggles = async_mock_service(hass, "light", "toggle")
    hass.states.async_set("light.plafond", "on")
    await _setup(hass, config_entry)
    _event(hass, custom_device.id, type="tap", page="1", slot="1", action="short")
    _event(hass, custom_device.id, type="tap", page="1", slot="9", action="short")
    _event(hass, custom_device.id, type="hw_button", button="left", action="short")
    _event(hass, custom_device.id, type="page", page="1")
    _event(hass, custom_device.id, type="notify_closed", reason="ok", notify_id="door")
    await hass.async_block_till_done()
    assert len(toggles) == 1
    assert toggles[0].data["entity_id"] == "light.plafond"
    coordinator = config_entry.runtime_data
    assert coordinator.current_page == "1"
    assert any(item["kind"] == "notification" and "door ok" in item["detail"] for item in coordinator.log)


def test_slot_dim_calls() -> None:
    names = ("dim", "color", "off", "onoff", "ask", "gone", "low")
    buttons = [{"entity": f"light.{name}", "confirm": name == "ask"} for name in names]
    settings = {"home_buttons": [{"entity": "switch.a"}, {}], "button_pages": [{"buttons": buttons}]}
    states = _states({f"light.{n}": {"off": "off", "gone": "unavailable"}.get(n, "on") for n in names})
    modes = {("light." + n, "supported_color_modes"): ["brightness"] for n in names}
    modes |= {("light.color", "supported_color_modes"): ["color_temp", "xy"]}
    modes |= {("light.onoff", "supported_color_modes"): ["onoff"]}
    levels = {("light.dim", "brightness"): 128, ("light.color", "brightness"): 255, ("light.low", "brightness"): 1}
    calls = cf.slot_dim_calls(settings, states, _attrs(modes | levels))
    assert {action for action, _data in calls} == {"slot_dim"}
    sent = {(d["page"], d["slot"]): d["brightness"] for _action, d in calls}
    assert [sent[1, slot] for slot in range(1, 9)] == [50, 100, 0, -1, -1, -1, 1, -1]
    assert [sent[0, slot] for slot in range(1, 8)] == [-1] * 7
    assert len(calls) == 15


async def test_slide_dims_the_lamp(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    dims = async_mock_service(hass, "esphome", f"{PREFIX}_slot_dim")
    values: list[int] = []
    lamp = asyncio.Event()

    async def turn_on(call: ServiceCall) -> None:
        values.append(call.data["brightness_pct"])
        await lamp.wait()
        if call.data["brightness_pct"] == 13:
            raise HomeAssistantError("no answer")

    hass.services.async_register("light", "turn_on", turn_on)
    modes = {"supported_color_modes": ["brightness"]}
    hass.states.async_set("light.plafond", "on", {**modes, "brightness": 128})
    await _setup(hass, config_entry)
    assert dims[7].data == {"page": 1, "slot": 1, "brightness": 50}
    assert {call.data["brightness"] for call in dims if call is not dims[7]} == {-1}

    # Only the slot that changed
    count = len(dims)
    hass.states.async_set("light.plafond", "off", modes)
    await hass.async_block_till_done()
    assert [call.data for call in dims[count:]] == [{"page": 1, "slot": 1, "brightness": 0}]

    # The lamp is slow: it gets the first and the last value
    for value in ("20", "30", "40", "250"):
        _event(hass, custom_device.id, type="dim", page="1", slot="1", value=value)
    for _ in range(5):
        await asyncio.sleep(0)
    assert values == [20]
    lamp.set()
    await hass.async_block_till_done()
    assert values == [20, 100]

    # An error does not block the next slide; the rest is not for a lamp that dims
    for data in (("1", "1", "13"), ("1", "1", "0"), ("1", "1", "x"), ("1", "2", "50"), ("0", "1", "50")):
        _event(hass, custom_device.id, type="dim", page=data[0], slot=data[1], value=data[2])
        await hass.async_block_till_done()
    assert values == [20, 100, 13]
    coordinator = config_entry.runtime_data
    assert any(item["kind"] == "action_failed" for item in coordinator.log)
    _event(hass, custom_device.id, type="dim", page="1", slot="1", value="60")
    await hass.async_block_till_done()
    assert values[-1] == 60


async def test_confirm_asks_first(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass_storage_profiles["nspanel_easy.profiles"]["data"]["profiles"]["p1"]["settings"]["button_pages"][0]["buttons"][
        0
    ]["confirm"] = True
    toggles = async_mock_service(hass, "light", "toggle")
    notify = async_mock_service(hass, "esphome", f"{PREFIX}_notify")
    hass.states.async_set("light.plafond", "on", {"friendly_name": "Plafond"})
    await _setup(hass, config_entry)
    _event(hass, custom_device.id, type="tap", page="1", slot="1", action="short")
    await hass.async_block_till_done()
    assert toggles == []
    message = notify[-1].data
    assert message["title"] == "Plafond"
    assert message["action"] == "Yes"
    # No: nothing; Yes: the button runs
    _event(hass, custom_device.id, type="notify_closed", reason="timeout", notify_id=message["notify_id"])
    await hass.async_block_till_done()
    assert toggles == []
    _event(hass, custom_device.id, type="notify_closed", reason="action", notify_id=message["notify_id"])
    await hass.async_block_till_done()
    assert len(toggles) == 1


def test_confirmed_click() -> None:
    message = cf.confirm_message("Poort", "buttonpage01", "button03", "nl")
    assert message["message"] == "Weet je het zeker?"
    assert cf.confirmed_click(message["notify_id"]) == {
        "command": "short_click",
        "page": "buttonpage01",
        "component": "button03",
    }
    assert cf.confirmed_click("door") is None
    assert cf.confirmed_click("confirm:") is None


async def test_unsupported_api_raises_issue(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    sent = len(custom_calls["config_done"])
    _event(hass, custom_device.id, api="9", type="boot")
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data
    assert coordinator.compatibility == "api_unsupported"
    assert len(custom_calls["config_done"]) == sent
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"version_{custom_device.id}") is not None
    _event(hass, custom_device.id, type="config_request")
    await hass.async_block_till_done()
    assert coordinator.compatibility == "compatible"
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"version_{custom_device.id}") is None
    assert len(custom_calls["config_done"]) == sent + 1


async def test_event_before_name_is_known_and_unload(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    # Without the device-name sensor the panel's name comes with its first event.
    registry = er.async_get(hass)
    for entry in er.async_entries_for_device(registry, custom_device.id):
        registry.async_remove(entry.entity_id)
    await _setup(hass, config_entry)
    assert custom_calls["config_done"] == []
    hass.bus.async_fire(cf.CUSTOM_EVENT, {"device_id": custom_device.id, "type": "boot"})
    await hass.async_block_till_done()
    assert custom_calls["config_done"] == []
    _event(hass, custom_device.id, type="boot")
    await hass.async_block_till_done()
    assert len(custom_calls["config_done"]) == 1
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    hass.states.async_set("light.plafond", "on")
    await hass.async_block_till_done()
    assert custom_calls["slot_state"] == []


async def test_no_entities_to_follow(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
) -> None:
    await _setup(hass, config_entry)
    assert config_entry.runtime_data._state_unsub is None
    assert custom_calls["grid_pages"][0].data == {"count": 0}


async def test_utilities_follow_their_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("sensor.grid", "100", {"unit_of_measurement": "W"})
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", UTILITIES)
    await _setup(hass, config_entry)
    assert custom_calls["utilities"][-1].data == {"enabled": True, "title": "Energy"}
    assert custom_calls["utility"][0].data["flow"] == 1
    sent = len(custom_calls["utility"])
    hass.states.async_set("sensor.grid", "-5", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    assert len(custom_calls["utility"]) == sent + 1
    assert custom_calls["utility"][-1].data["value1"] == "-5 W"
    assert custom_calls["utility"][-1].data["flow"] == -1


async def test_value_taps_open_graph_or_details(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def history(_hass: HomeAssistant, entity: str, start: int, end: int) -> list[str]:
        return [str(start), "10", "", "20.5"]

    monkeypatch.setattr("custom_components.nspanel_easy.home_values.async_history", history)
    hass.states.async_set("sensor.power", "12", {"unit_of_measurement": "W", "friendly_name": "Power"})
    hass.states.async_set("sensor.count", "3", {"friendly_name": "Count"})
    store = await async_get_profile_store(hass)
    await store.async_update_settings(
        "p1", {"home_values": [{"entity": "sensor.power", "graph": True}, {"entity": "sensor.count"}]}
    )
    await _setup(hass, config_entry)
    tap = {"type": "tap", "page": str(cf.TAP_PAGE_VALUES)}
    _event(hass, custom_device.id, **tap, slot="1", action="short")
    await hass.async_block_till_done()
    graph = custom_calls["graph"][-1].data
    assert graph["title"] == "Power"
    assert graph["now"] == "12 W"
    assert graph["points"] == "0,0,255"
    assert (graph["high"], graph["low"], graph["mean"]) == ("20 W", "10 W", "15 W")  # decimals of the state now
    _event(hass, custom_device.id, type="page", page=cf.GRAPH_PAGE)
    await hass.async_block_till_done()
    hass.states.async_set("sensor.power", "13", {"unit_of_measurement": "W", "friendly_name": "Power"})
    await hass.async_block_till_done()
    assert custom_calls["graph_now"][-1].data == {"now": "13 W"}
    # Leaving the graph page stops following the value
    _event(hass, custom_device.id, type="page", page="0")
    await hass.async_block_till_done()
    hass.states.async_set("sensor.power", "14", {"unit_of_measurement": "W", "friendly_name": "Power"})
    await hass.async_block_till_done()
    assert custom_calls["graph_now"][-1].data == {"now": "13 W"}
    # A long press, or a value without a graph, opens the details page
    _event(hass, custom_device.id, **tap, slot="1", action="long")
    _event(hass, custom_device.id, **tap, slot="2", action="short")
    _event(hass, custom_device.id, **tap, slot="3", action="short")
    _event(hass, custom_device.id, **tap, slot="x", action="short")
    await hass.async_block_till_done()
    assert [c.data["key"] for c in custom_calls["details_show"]] == ["sensor.power", "sensor.count"]
    assert len(custom_calls["graph"]) == 1
    await hass.config_entries.async_unload(config_entry.entry_id)


async def test_wake_on_motion_and_night(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("binary_sensor.motion", "off")
    store = await async_get_profile_store(hass)
    await store.async_update_settings(
        "p1", {"wake_up_sensors": ["binary_sensor.motion"], "custom_night_from": "23:00", "custom_night_to": "6:00"}
    )
    await _setup(hass, config_entry)
    assert custom_calls["night"][-1].data == {"brightness": 20, "from_min": 1380, "to_min": 360}
    hass.states.async_set("binary_sensor.motion", "on")
    await hass.async_block_till_done()
    hass.states.async_set("binary_sensor.motion", "off")
    await hass.async_block_till_done()
    assert len(custom_calls["wake"]) == 1


async def test_no_wake_on_motion_while_the_alarm_is_armed_inside(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    for action in ("alarm", "alarm_open", "countdown", "countdown_cancel"):
        async_mock_service(hass, "esphome", f"{PREFIX}_{action}")
    motion, alarm = "binary_sensor.motion", "alarm_control_panel.house"
    settings = {"wake_up_sensors": [motion], "custom_alarm_entity": alarm, "custom_no_wake_alarm": True}
    hass.states.async_set(alarm, "armed_night")
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", settings)
    await _setup(hass, config_entry)

    async def wakes(state: str) -> bool:
        before = len(custom_calls["wake"])
        hass.states.async_set(alarm, state)
        hass.states.async_set(motion, "off")
        await hass.async_block_till_done(wait_background_tasks=True)
        hass.states.async_set(motion, "on")
        await hass.async_block_till_done(wait_background_tasks=True)
        return len(custom_calls["wake"]) > before

    assert not await wakes("unavailable")  # armed until the alarm says something else
    assert not await wakes("armed_home")
    assert await wakes("armed_away")
    assert await wakes("triggered")
    assert await wakes("disarmed")
    assert await wakes("unavailable")
    assert not await wakes("armed_night")
    await store.async_update_settings("p1", {"custom_no_wake_alarm": False})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert await wakes("armed_night")


async def test_notify_service(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    notify = async_mock_service(hass, "esphome", f"{PREFIX}_notify")
    await _setup(hass, config_entry)
    await hass.services.async_call(
        "nspanel_easy", "notify", {"title": "Doorbell", "level": "doorbell", "action": "Open door", "id": "door"}, True
    )
    assert notify[-1].data == {
        "title": "Doorbell",
        "message": "",
        "level": "doorbell",
        "priority": 70,
        "timeout_s": 0,
        "beep": True,
        "action": "Open door",
        "notify_id": "door",
    }
    await hass.services.async_call(
        "nspanel_easy",
        "notify",
        {"config_entry_id": [config_entry.entry_id], "title": "Hi", "priority": 3, "beep": False},
        True,
    )
    assert (notify[-1].data["priority"], notify[-1].data["beep"], notify[-1].data["level"]) == (3, False, "info")

    closed: list[Any] = []
    hass.bus.async_listen("nspanel_easy_message_closed", closed.append)
    _event(hass, custom_device.id, type="notify_closed", reason="action", notify_id="door")
    await hass.async_block_till_done()
    assert closed[0].data["id"] == "door"
    assert closed[0].data["reason"] == "action"
    assert closed[0].data["device_id"] == custom_device.id


def test_home_places() -> None:
    """What is where on home; what has no place goes to the first free one (the same rules as in the page)."""
    values = [{"entity": "sensor.a"}, {"entity": "sensor.b"}]
    assert cf.home_places({}) == [0, -1, -1, -1, -1]
    assert cf.home_places({"home_values": values}) == [0, 1, 2, -1, -1]
    hidden = {"home_values": values, "show_indoor_temp": False}
    assert cf.home_places(hidden) == [1, 2, -1, -1, -1]
    assert cf.home_places({"home_values": values, "custom_home_places": [-1, 2, -1, 0, 1]}) == [-1, 2, -1, 0, 1]
    # A place of a value that is gone is empty, one of a value that is there twice counts once
    assert cf.home_places({**hidden, "custom_home_places": [3, 2, 2, 0]}) == [1, 2, -1, -1, -1]
    # Five values leave no room for the indoor temperature that was switched on later
    five = {"home_values": [{"entity": f"sensor.{n}"} for n in "abcde"], "custom_home_places": [5, 4, 3, 2, 1]}
    assert cf.home_places(five) == [5, 4, 3, 2, 1]
    assert cf.home_places_call(five) == ("home_places", {"v1": 5, "v2": 4, "v3": 3, "v4": 2, "v5": 1})


async def test_firmware_1_0_1(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_entry: MockConfigEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """The places of home, a fifth value and the relays that work without Home Assistant, only for firmware with it."""
    dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="1.0.1")
    store = await async_get_profile_store(hass)
    values = [{"entity": f"sensor.{n}"} for n in "abcde"]
    await store.async_update_settings("p1", {"home_values": values, "show_indoor_temp": False})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert {c.data["index"] for c in custom_calls["home_value"]} == {1, 2, 3, 4}

    places = async_mock_service(hass, "esphome", f"{PREFIX}_home_places")
    relays = async_mock_service(hass, "esphome", f"{PREFIX}_relay_fallback")
    custom_calls["home_value"].clear()
    change = {"custom_home_places": [-1, 5, 1, 2, 3], "hardware": {"relay2_fallback": True}}
    await store.async_update_settings("p1", change)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert places[-1].data == {"v1": 4, "v2": 5, "v3": 1, "v4": 2, "v5": 3}
    assert relays[-1].data == {"relay1": False, "relay2": True}
    assert {c.data["index"] for c in custom_calls["home_value"]} == {1, 2, 3, 4, 5}

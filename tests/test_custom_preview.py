"""Tests of the drawn screen of the custom firmware (ADR 0032)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy import custom_preview as cp
from custom_components.nspanel_easy import custom_screens as cs
from custom_components.nspanel_easy.const import BUTTON_PAGES, CONF_DEVICE_ID, CONF_PROFILE_ID, CUSTOM_MODEL, DOMAIN
from custom_components.nspanel_easy.custom_layout import LAYOUT_REF, LAYOUT_URL
from custom_components.nspanel_easy.custom_release import CUSTOM_REF
from custom_components.nspanel_easy.profiles import async_get_profile_store
from custom_components.nspanel_easy.utilities import rgb565

from .conftest import PREFIX

URL = LAYOUT_URL.format(ref=LAYOUT_REF)
# The firmware's layout.json (1.0.2), the pages that are drawn.
LAYOUT: dict[str, Any] = json.loads((Path(__file__).parent / "fixtures" / "custom_layout.json").read_text())
NOW = datetime(2026, 12, 23, 23, 26)
DARK = cf.THEMES[cf.DEFAULT_THEME]
ACCENT, BG, NAV, TILE, MUTED, TEXT, PRESSED = (
    cp.rgb565_hex(rgb565(DARK[key]))
    for key in ("accent", "background", "nav", "tile", "muted", "text_color", "tile_pressed")
)

DIMMED = cp.rgb565_hex(cp._mix(rgb565(DARK["muted"]), rgb565(DARK["tile"]), 40))


@pytest.fixture
def layout(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(URL, json=LAYOUT)


@pytest.fixture
def custom_device(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL)
    assert device is not None
    return device


async def _items(hass: HomeAssistant, settings: dict[str, Any], page: str = "home", **panel: Any) -> dict[str, Any]:
    result = await cp.async_render(hass, settings, page, NOW, panel)
    # A part and its background can have one name: together here
    items: dict[str, Any] = {}
    for item in result["items"]:
        items[item["name"]] = {**items.get(item["name"], {}), **item}
    return items


async def test_home(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("weather.home", "cloudy", {"temperature": 11.1})
    hass.states.async_set("sensor.own", "18.34")
    hass.states.async_set("switch.r2", "on")
    hass.states.async_set("light.a", "on", {"friendly_name": "Lamp", "icon": "mdi:lamp"})
    hass.states.async_set("sensor.power", "12.3", {"unit_of_measurement": "W", "friendly_name": "Power"})
    hass.states.async_set("binary_sensor.door", "off", {"device_class": "door", "friendly_name": "Front door"})
    settings = {
        "custom_language": "nl",
        "date_format": "%A, %d.%m",
        "home_values": [{"entity": "sensor.power"}, {}, {"entity": "binary_sensor.door", "name": "Deur"}],
        "chips": [{"entity": "light.b"}, {"entity": "light.a"}],
    }
    items = await _items(hass, settings, room="Hal", temperature="sensor.own", relay2="switch.r2")
    assert items["t_top"]["text"] == "Hal"
    assert items["t_time"]["text"] == "23:26"
    assert (items["t_time"]["x"], items["t_time"]["size"], items["t_time"]["align"]) == (18, 110, "left")
    assert items["t_date"]["text"] == "woensdag, 23.12"
    assert (items["i_weather"]["icon"], items["i_weather"]["color"]) == ("mdi:weather-cloudy", ACCENT)
    assert (items["t_temp_out"]["text"], items["t_temp_out"]["align"]) == ("11°", "right")
    # No bar for a button without an entity, also when its relay is on; with the relay as its entity there is one
    assert (items["t_hwl"]["box"], items["t_hwr"]["box"]) == (BG, BG)
    own = await _items(hass, {**settings, "hardware": {"right": {"entity": "switch.r2"}}}, relay2="switch.r2")
    assert (own["t_hwl"]["box"], own["t_hwr"]["box"]) == (BG, ACCENT)
    # Tiles without gaps: the indoor temperature, then the values in use
    assert (items["v1l"]["text"], items["v1t"]["text"]) == ("Binnen", "18.3°")
    assert (items["v1"]["box"], items["v1"]["radius"], items["v1"]["entity"]) == (TILE, 8, "sensor.own")
    assert (items["v2l"]["text"], items["v2t"]["text"], items["v2t"]["card"]) == ("Power", "12.3 W", "home_value_1")
    assert (items["v3l"]["text"], items["v3"]["entity"]) == ("Deur", "binary_sensor.door")
    assert items["v3t"]["color"] == cp.rgb565_hex(rgb565(cs.SECURE_COLOR))  # closed
    assert "v4" not in items and "v4t" not in items
    # Chips from the right, grey while their entity is not on
    assert (items["c1"]["color"], items["c1"]["card"]) == (MUTED, "chips")
    assert (items["c2"]["icon"], items["c2"]["color"], items["c2"]["card"]) == ("mdi:lamp", ACCENT, "chips")
    assert "c3" not in items
    hass.states.async_set("climate.a", "cool", {"hvac_action": "cooling"})
    chip = (await _items(hass, {**settings, "climate_entity": "climate.a"}))["c3"]
    assert (chip["icon"], chip["card"], chip["entity"]) == ("mdi:snowflake", "climate", "climate.a")
    assert "i_close" not in items and items["i_wifi"]["x"] == 420
    # The weather page only opens with a tap: no dots for one page
    assert "dots" not in items
    assert "dots" not in await _items(hass, {**settings, "custom_weather": False})


async def test_home_theme_bars_and_dots(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("light.hal", "on")
    hass.states.async_set("sensor.wifi", "WIFI:x")
    settings: dict[str, Any] = {
        "custom_theme": "linen",
        "hardware": {"left": {"entity": "light.hal"}, "bars_pages": ["home"]},
        "qrcode": {"entity": "sensor.wifi"},
        "show_indoor_temp": False,
    }
    result = await cp.async_render(hass, settings, "home", NOW)
    items = {item["name"]: item for item in result["items"]}
    assert result["background"] == cp.rgb565_hex(rgb565(cf.THEMES["linen"]["background"]))
    assert items["t_hwl"]["box"] == cp.rgb565_hex(rgb565(cf.THEMES["linen"]["accent"]))
    assert "v1" not in items  # switched off, and not the panel's own sensor
    assert "light.hal" in result["entities"] and result["release"] == CUSTOM_REF
    assert [i["name"] for i in result["items"]].count("dots") == 2  # home and the QR code
    settings["hardware"] = {"left": {"entity": "light.hal"}, "bars_pages": []}
    assert (await _items(hass, settings))["t_hwl"]["box"] == result["background"]
    # More pages than fit as dots, and chips that take their room
    button = {"entity": "light.hal", "icon": "mdi:lamp"}
    many = {**settings, "button_pages": [{"buttons": [button] * 8}] * 4, "home_buttons": [button] * 7}
    assert (await _items(hass, many))["dots"]["text"] == "1/12"
    assert "dots" not in await _items(hass, {**many, "chips": [button] * 7})


async def test_grid(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("light.a", "on", {"friendly_name": "Lamp", "brightness": 204})
    hass.states.async_set("light.b", "unavailable")
    hass.states.async_set("scene.a", "2026-12-23", {"friendly_name": "Movie"})
    lamp = {"entity": "light.a", "icon": "mdi:lamp"}
    buttons = [{}, lamp, {"entity": "light.b", "name": "B"}, {"entity": "scene.a"}, {}, {}, {}, lamp]
    settings = {"button_pages": [{"label": "Boven", "buttons": buttons}], "home_buttons": [lamp]}
    items = await _items(hass, settings, "buttonpage01")
    assert (items["t_top"]["text"], items["t_top"]["card"]) == ("Boven · 2 on", "buttons_1")
    assert (items["g2"]["box"], items["g2"]["border"]) == (PRESSED, ACCENT)
    assert (items["g2i"]["color"], items["g2i"]["card"], items["g2i"]["entity"]) == (ACCENT, "buttons_1", "light.a")
    assert (items["g2n"]["text"], items["g2s"]["text"]) == ("Lamp", "On · 80%")
    assert (items["g3"]["box"], items["g3n"]["color"]) == (TILE, DIMMED)
    assert (items["i_close"]["icon"], items["i_close"]["x"], items["i_wifi"]["x"]) == ("mdi:close", 412, 384)
    assert (items["g4m"]["text"], items["g4m"]["align"], items["g4j"]["color"]) == ("Movie", "center", ACCENT)
    assert not {"g1", "g1i", "g4n", "g5"} & set(items)
    # Slot 8 is on the second part, the home buttons have a page of their own
    second = await _items(hass, settings, "buttonpage01-2")
    assert second["g2n"]["text"] == "Lamp" and "g1" not in second
    home = await _items(hass, settings, "homebuttons")
    assert (home["t_top"]["text"], home["g1"]["card"]) == ("Buttons · 1 on", "home_buttons")
    assert cp.live_pages(settings) == ["home", "homebuttons", "buttonpage01", "buttonpage01-2"]
    # The editor also offers button pages that are still empty
    assert cp.editor_pages(settings)[-2:] == ["buttonpage04", "details"]  # a lamp has something to show there
    empty = await _items(hass, settings, "buttonpage04")
    assert not [name for name in empty if name.startswith("g")]


async def test_dim_bar(hass: HomeAssistant, layout: None) -> None:
    modes = {"supported_color_modes": ["brightness"]}
    for name, brightness in (("low", 3), ("half", 128), ("full", 255), ("plain", None)):
        attributes = {"brightness": brightness, **modes} if brightness else {}
        hass.states.async_set(f"light.{name}", "on", attributes)
    hass.states.async_set("light.off", "off", modes)
    buttons = [{"entity": f"light.{name}"} for name in ("low", "half", "full", "plain", "off")]
    settings: dict[str, Any] = {"button_pages": [{"buttons": [*buttons, {"entity": "light.half", "confirm": True}]}]}
    items = await _items(hass, settings, "buttonpage01")
    # The tile is 131 high; 1% is a strip of 4. A button that asks first does not dim, so it has no bar
    assert [items[f"g{n}"].get("bar") for n in range(1, 7)] == [4, 66, 131, None, None, None]
    assert items["g1"]["bar_color"] == cp.rgb565_hex(rgb565(cp.DIM_BAR_DARK))
    assert (items["g1"]["box"], items["g1"]["border"]) == (PRESSED, ACCENT)
    assert items["g1s"]["color"] != items["g4s"]["color"]  # lighter, to read it on the bar
    # The bar reaches the icon from 67%
    assert [items[f"g{n}i"]["color"] for n in (1, 2, 3)] == [ACCENT, ACCENT, TEXT]
    for percent, color in ((66, ACCENT), (67, TEXT)):
        hass.states.async_set("light.half", "on", {**modes, "brightness": percent * 2.55})
        assert (await _items(hass, settings, "buttonpage01"))["g2i"]["color"] == color
    light = await _items(hass, {**settings, "custom_theme": "dunes"}, "buttonpage01")
    assert light["g1"]["bar_color"] == cp.rgb565_hex(rgb565(cp.DIM_BAR_LIGHT))
    old = await _items(hass, settings, "buttonpage01", firmware=(0, 13, 13))
    assert "bar" not in old["g1"] and old["g1s"]["color"] == items["g4s"]["color"]


async def test_cover_bar(hass: HomeAssistant, layout: None) -> None:
    covers = (("half", "open", 40, "shutter"), ("shut", "closed", 0, "curtain"), ("wide", "open", 100, "blind"))
    for name, state, position, kind in (*covers, ("out", "open", 100, "awning")):
        hass.states.async_set(f"cover.{name}", state, {"current_position": position, "device_class": kind})
    hass.states.async_set("cover.plain", "closed")
    names = ("half", "shut", "wide", "out", "plain")
    settings: dict[str, Any] = {"button_pages": [{"buttons": [{"entity": f"cover.{name}"} for name in names]}]}
    items = await _items(hass, settings, "buttonpage01")
    # What is covered hangs from the top: nothing when open, but an awning covers when it is out
    assert [items[f"g{n}"].get("bar") for n in range(1, 6)] == [79, items["g2"]["w"] // 2, None, 131, None]
    # Curtains close from both sides
    assert [items[f"g{n}"].get("bar_from") for n in range(1, 6)] == ["top", "sides", None, "top", None]
    hass.states.async_set("cover.shut", "open", {"current_position": 99, "device_class": "curtain"})
    assert (await _items(hass, settings, "buttonpage01"))["g2"]["bar"] == 4
    assert items["g2i"]["color"] == TEXT  # the colour of "off" is hard to read on it
    assert items["g1i"]["color"] == ACCENT
    old = await _items(hass, settings, "buttonpage01", firmware=(0, 13, 14))
    assert "bar" not in old["g1"]


async def test_qr_button(hass: HomeAssistant, layout: None) -> None:
    qrcode = {"title": "Guests", "value": "WIFI:S:guest;;", "home_button": True}
    result = await cp.async_render(hass, {"qrcode": qrcode}, "home", NOW)
    box, icon, label = (item for item in result["items"] if item["name"].startswith("qr"))
    assert (box["x"], box["y"], box["box"], box["border"], box["card"]) == (298, 179, TILE, NAV, "qrcode")
    assert (icon["icon"], label["text"]) == ("mdi:qrcode", "Guests")
    assert "qr" not in await _items(hass, {"qrcode": qrcode}, firmware=(0, 13, 5))
    assert cp.remote_component("home", "qr") == "page:qrcode"
    # With the button the page is not one of the sideways pages (firmware 0.13.9): no dots, home is the only one
    assert "dots" not in await _items(hass, {"qrcode": qrcode})
    assert "dots" in await _items(hass, {"qrcode": qrcode}, firmware=(0, 13, 8))
    assert "dots" in await _items(hass, {"qrcode": {**qrcode, "home_button": False}})
    # Without a code, or switched off: no button
    assert "qr" not in await _items(hass, {"qrcode": {**qrcode, "value": ""}})
    assert "qr" not in await _items(hass, {"qrcode": {**qrcode, "home_button": False}})


async def test_bluetooth(hass: HomeAssistant, layout: None, custom_device: dr.DeviceEntry) -> None:
    """The panel's own icon is the first one, the chips move up; only from firmware 0.13.7 and with a proxy."""
    hass.states.async_set("climate.a", "heat")
    hass.states.async_set("light.a", "on")
    settings = {
        "climate_entity": "climate.a",
        "climate_chip_visibility": 2,
        "chips": [{"entity": "light.a", "icon": "mdi:lamp"}] * 7,
    }
    items = await _items(hass, settings, bluetooth=True)
    assert (items["i_bt"]["icon"], items["i_bt"]["color"], "card" in items["i_bt"]) == ("mdi:bluetooth", MUTED, False)
    assert (items["i_bt"]["size"], items["i_bt"]["x"], "c1" in items) == (items["i_wifi"]["size"], 384, False)
    # The place for the chips in the editor starts left of it
    assert (await cp.async_render(hass, settings, "home", NOW, {"bluetooth": True}))["places"]["chips"][2] == 96
    assert (await cp.async_render(hass, settings, "home", NOW))["places"]["chips"][2] == 128
    large = (await _items(hass, settings, bluetooth=True, firmware=(0, 13, 13)))["c1"]
    assert (large["icon"], large["size"]) == ("mdi:bluetooth", 32)
    assert [(items[f"c{n}"]["icon"], items[f"c{n}"]["card"]) for n in (2, 8)] == [("mdi:lamp", "chips")] * 2
    assert "c8" not in await _items(hass, settings)

    assert "c8" not in await _items(hass, settings, bluetooth=True, firmware=(0, 13, 6))
    dr.async_get(hass).async_update_device(custom_device.id, sw_version="0.13.7 (ESPHome 2026.12.0)")
    MockConfigEntry(domain="bluetooth", data={"source_device_id": "other"}).add_to_hass(hass)
    assert cp.panel_firmware(hass, custom_device.id) == {"firmware": (0, 13, 7), "bluetooth": False}
    MockConfigEntry(domain="bluetooth", data={"source_device_id": custom_device.id}).add_to_hass(hass)
    assert cp.panel_firmware(hass, custom_device.id)["bluetooth"]
    assert cp.panel_firmware(hass, "gone") == {"firmware": None, "bluetooth": False}


async def test_climate_and_media(hass: HomeAssistant, layout: None) -> None:
    climate = {"friendly_name": "Living", "temperature": 20.5, "min_temp": 10, "max_temp": 31, "hvac_modes": ["heat"]}
    hass.states.async_set("climate.a", "heat", climate)
    hass.states.async_set("climate.b", "off", {"friendly_name": "Bath"})
    media = {"media_title": "Song", "media_duration": 3900, "media_position": 65, "volume_level": 0.5}
    hass.states.async_set("media_player.a", "playing", media)
    settings = {"climate_entity": "climate.a", "custom_media_entity": "media_player.a", "custom_timer": True}
    # Firmware 0.13.6: a swipe down opens the climate page; before, it was one of the sideways pages
    old = {"firmware": (0, 13, 5)}
    assert (cp.live_pages(settings), cp.pull_page(settings, {})) == (["home", "timer", "media"], "climate")
    assert (cp.live_pages(settings, old), cp.pull_page(settings, old)) == (["home", "timer", "climate", "media"], None)
    assert cp.live_pages(settings, {**old, "thermostat": "climate.a"}) == ["home", "timer", "media"]
    assert cp.pull_page(settings, {"thermostat": "climate.a"}) is None
    assert "climate" in cp.editor_pages(settings)
    assert "dots" not in await _items(hass, settings, "climate")
    items = await _items(hass, settings, "climate", **old)
    assert items["arc"]["arc"] == 0.5
    assert (items["t_hset"]["text"], items["t_hset"]["align"]) == ("20.5°", "center")
    assert (items["mode1"]["text"], items["mode1"]["box"], items["mode1"]["bold"]) == ("Heat", ACCENT, True)
    assert items["t_hplus"]["entity"] == "climate.a"
    assert "dots" in items
    # Opened from a tile: that entity, without dots
    other = await _items(hass, settings, "climate", entity="climate.b")
    assert (other["t_top"]["text"], other["arc"]["arc"], other["t_hset"]["text"]) == ("Climate · Bath", -1, "-")
    assert "dots" not in other and "modes" not in other
    items = await _items(hass, settings, "media")
    assert (items["t_mtitle"]["text"], items["t_mpos"]["text"], items["t_mlen"]["text"]) == ("Song", "1:05", "1:05:00")
    assert (items["i_mplay"]["icon"], items["t_mvol"]["text"]) == ("mdi:pause", "50")
    # Not set up: an empty page
    assert set(await _items(hass, {}, "media")) == {"i_wifi", "i_close"}


def test_localize() -> None:
    assert cp.localize("%A %e %B", NOW, "nl") == "woensdag 23 december"
    assert cp.localize("%a %d %b %%", NOW, "xx") == "We 23 Dec %"


@pytest.mark.parametrize(
    ("page", "name", "expected"),
    [
        ("homebuttons", "g3i", "button03"),
        ("homebuttons-2", "g1", "button07"),
        ("home", "g3i", None),
        ("home", "t_hwl", "hw_bt_left"),
        ("home", "t_hwr", "hw_bt_right"),
        ("home", "t_top", None),
        ("home", "t_time", None),
        ("home", "i_weather", "page:weather"),
        ("buttonpage02", "g6s", "button06"),
        ("buttonpage02-2", "g2n", "button08"),
        ("buttonpage02", "t_top", "page:home"),
        ("buttonpage01", "dots", None),
        ("climate", "i_close", "page:home"),
        ("timer", "i_close", "page:home"),
        ("timer", "b_tstart", None),
    ],
)
def test_remote_component(page: str, name: str, expected: str | None) -> None:
    assert cp.remote_component(page, name) == expected


async def test_icons_without_an_own_icon(hass: HomeAssistant, layout: None) -> None:
    """Entities without an icon attribute get the one Home Assistant shows, not "!" or "?"."""
    for domain in ("light", "switch"):
        hass.config.components.add(domain)
    hass.states.async_set("switch.airco", "on")
    hass.states.async_set("light.bureau", "on")
    hass.states.async_set("light.odd", "on", {"icon": "mdi:not-in-the-font"})
    settings = {
        "chips": [{"entity": "switch.airco"}],
        "button_pages": [{"buttons": [{"entity": "light.bureau"}, {"entity": "light.odd"}]}],
    }
    home = await _items(hass, settings)
    assert home["c1"]["icon"] == "mdi:toggle-switch-variant"
    grid = await _items(hass, settings, "buttonpage01")
    assert (grid["g1i"]["icon"], grid["g2i"]["icon"]) == ("mdi:lightbulb", "mdi:lightbulb")


def _digits(items: dict[str, Any]) -> str:
    return ":".join(items[name]["text"] for name in ("t_th", "t_tm", "t_ts"))


async def test_timer(hass: HomeAssistant, layout: None) -> None:
    settings = {"custom_timer": True, "custom_language": "nl"}
    assert cp.live_pages(settings) == ["home", "timer"]
    idle = await _items(hass, settings, "timer")
    assert (idle["t_top"]["text"], _digits(idle), idle["t_tc1"]["text"]) == ("Kookwekker", "00:00:00", ":")
    assert (idle["t_th"]["card"], idle["t_th"]["align"], idle["t_th"]["color"]) == ("custom", "center", TEXT)
    # Standing still: the numbers above and below, each wheel goes round on its own
    assert [idle[f"t_t{n}"]["text"] for n in ("h0", "m0", "s2")] == ["23", "59", "01"]
    assert (idle["t_th0"]["color"], idle["t_th0"]["align"]) == (MUTED, "center")
    assert idle["b_tstart"]["icon"] == "mdi:play"
    assert "dots" in idle and "m_bg" not in idle
    running = await _items(hass, settings, "timer", timer=("started", 3725))
    assert (_digits(running), running["t_top"]["text"]) == ("01:02:05", "Kookwekker loopt")
    assert running["b_tstart"]["icon"] == "mdi:pause" and not {"t_th0", "t_ts2"} & set(running)
    paused = await _items(hass, {}, "timer", timer=("paused", 65))
    assert (_digits(paused), paused["t_top"]["text"], paused["t_tm2"]["text"]) == ("00:01:05", "Timer", "02")
    done = await _items(hass, {}, "timer", timer=("finished", 0))
    assert (done["t_th"]["color"], done["t_tc1"]["color"], done["t_top"]["text"]) == (ACCENT, TEXT, "Time is up")
    assert "t_th0" not in done


async def test_stopwatch(hass: HomeAssistant, layout: None) -> None:
    settings = {"custom_timer": True, "custom_stopwatch": True, "custom_language": "nl"}
    assert cp.live_pages(settings) == ["home", "timer", "stopwatch"]
    result = await cp.async_render(hass, settings, "stopwatch", NOW)
    assert [i["name"] for i in result["items"]].count("dots") == 3
    assert [i["name"] for i in result["items"]].count("i_close") == 1
    idle = {item["name"]: item for item in result["items"]}
    assert (idle["t_top"]["text"], idle["t_stime"]["text"], idle["t_stime"]["align"]) == (
        "Stopwatch",
        "00:00",
        "right",
    )
    assert (idle["t_shund"]["text"], idle["t_shund"]["align"], idle["t_shund"]["color"]) == (".00", "left", MUTED)
    assert (idle["b_sstart"]["icon"], "t_sstate" in idle) == ("mdi:play", False)
    running = await _items(hass, settings, "stopwatch", stopwatch=("started", 3725))
    assert (running["t_stime"]["text"], running["t_sstate"]["text"]) == ("1:02:05", "Loopt")
    assert running["b_sstart"]["icon"] == "mdi:pause" and "t_shund" not in running  # not in the panel's event
    comma = await _items(hass, {"decimal_separator": ","}, "stopwatch", stopwatch=("reset", 0))
    assert comma["t_shund"]["text"] == ",00"
    old = await _items(hass, {}, "stopwatch", firmware=(0, 13, 11))
    assert (old["t_stime"]["w"], old["t_stime"]["align"], "t_shund" in old) == (425, "center", False)
    stopped = await _items(hass, {}, "stopwatch", stopwatch=("stopped", 12))
    assert (stopped["t_stime"]["text"], stopped["t_sstate"]["text"]) == ("00:12", "Stopped")


async def test_wakeups(hass: HomeAssistant, layout: None) -> None:
    clocks = [
        {"clock_time": f"0{n}:15", "name": f"Clock {n}", "info": "Werkdagen", "enabled": n != 2} for n in range(1, 5)
    ]
    settings = {"custom_stopwatch": True, "custom_wakeups": True, "custom_language": "nl"}
    assert cp.live_pages(settings) == ["home", "stopwatch", "wakeups"]
    assert cp.live_pages(settings, {"wakeups": None}) == ["home", "stopwatch"]  # no RoomControl in this room
    assert cp.live_pages(settings, {"wakeups": clocks}) == ["home", "stopwatch", "wakeups", "wakeups2"]
    first = await _items(hass, settings, "wakeups", wakeups=clocks)
    assert (first["t_top"]["text"], first["w1t"]["text"], first["w1n"]["text"]) == ("Wekkers", "01:15", "Clock 1")
    assert (first["w1t"]["color"], first["w2t"]["color"], first["w1d"]["text"]) == (TEXT, MUTED, "Werkdagen")
    on, off = first["b_w1"], first["b_w2"]
    assert (on["text"], on["box"], on["color"], on["align"]) == ("Aan", PRESSED, ACCENT, "center")
    assert (off["text"], off["box"], off["color"]) == ("Uit", TILE, TEXT)
    second = await _items(hass, {**settings, "custom_language": "en"}, "wakeups2", wakeups=clocks)
    assert (second["w1n"]["text"], second["b_wnew"]["text"], "w2t" in second) == ("Clock 4", "New alarm clock", False)
    assert "b_wnew" not in await _items(hass, settings, "wakeups3", wakeups=clocks * 3)


async def test_dots_follow_the_ring(hass: HomeAssistant, layout: None) -> None:
    """The timer comes after the weather, and before the climate page and the alarm, as on the panel."""
    hass.states.async_set("weather.home", "cloudy")
    hass.states.async_set("climate.a", "heat")
    settings = {"custom_timer": True, "climate_entity": "climate.a", "custom_alarm_entity": "alarm_control_panel.a"}

    async def shown(page: str, old: bool = True) -> tuple[int, int]:
        result = await cp.async_render(hass, settings, page, NOW, {"firmware": (0, 13, 5) if old else None})
        dots = [i["box"] for i in result["items"] if i["name"] == "dots"]
        return dots.index(ACCENT), len(dots)

    assert [await shown(page) for page in ("home", "timer", "climate")] == [(0, 5), (2, 5), (3, 5)]
    assert await shown("timer", old=False) == (1, 3)  # not the weather and climate page


async def test_live_and_tap(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    layout: None,
    freezer: FrozenDateTimeFactory,
) -> None:
    area = ar.async_get(hass).async_create("Zolder")
    dr.async_get(hass).async_update_device(custom_device.id, area_id=area.id)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def ask(kind: str, **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"{DOMAIN}/panel/{kind}", "entry_id": config_entry.entry_id, **data})
        return (await client.receive_json())["result"]

    async def event(**data: str) -> None:
        base = {"device_id": custom_device.id, "device_name": PREFIX, "api_version": "1"}
        hass.bus.async_fire(cf.CUSTOM_EVENT, {**base, **data})
        await hass.async_block_till_done()

    async def page(number: str) -> None:
        await event(type="page", page=number)

    async def timer() -> tuple[str, str]:
        items = {i["name"]: i for i in (await ask("live"))["render"]["items"]}
        return _digits(items), items["t_top"]["text"]

    # The panel reports numbers; the page gets names, and a picture also after a page change.
    for number, name in (("0", "home"), ("1", "buttonpage01")):
        await page(number)
        result = await ask("live")
        assert (result["page"], result["render"]["page"]) == (name, name)
    assert result["pages"] == ["home", "buttonpage01"]
    home = (await ask("live", page="home"))["render"]
    assert {i["name"]: i for i in home["items"]}["t_top"]["text"] == "Zolder"
    await page("34")
    assert (await ask("live"))["page"] == "timer"
    assert await timer() == ("00:00:00", "Timer")
    # The panel counts by itself: the drawing counts along from the last event
    await event(type="timer", state="started", seconds="300")
    freezer.tick(10)
    assert await timer() == ("00:04:50", "Timer running")
    freezer.tick(400)
    assert await timer() == ("00:00:00", "Timer running")
    await event(type="timer", state="paused", seconds="120")
    await event(type="timer", state="paused", seconds="?")
    freezer.tick(10)
    assert await timer() == ("00:02:00", "Timer")
    # Set on the panel, standing still and running (firmware 0.13.0)
    await event(type="timer", state="changed", seconds="3720")
    freezer.tick(10)
    assert await timer() == ("01:02:00", "Timer")
    await event(type="timer", state="started", seconds="3720")
    await event(type="timer", state="changed", seconds="7320")
    freezer.tick(10)
    assert await timer() == ("02:01:50", "Timer running")
    await event(type="timer", state="changed", seconds="0")
    assert await timer() == ("00:00:00", "Timer")
    # Leaving the page silences a finished timer, a restart forgets a running one
    await event(type="timer", state="finished", seconds="0")
    assert await timer() == ("00:00:00", "Time is up")
    await page("0")
    await page("34")
    assert await timer() == ("00:00:00", "Timer")
    await event(type="timer", state="started", seconds="300")
    await event(type="boot")
    assert await timer() == ("00:00:00", "Timer")
    await page("41")

    async def stopwatch() -> str:
        items = {i["name"]: i for i in (await ask("live"))["render"]["items"]}
        return str(items["t_stime"]["text"])

    assert await stopwatch() == "00:00"
    await event(type="stopwatch", state="started", seconds="5")
    freezer.tick(60)
    assert await stopwatch() == "01:05"
    await event(type="stopwatch", state="stopped", seconds="65")
    freezer.tick(60)
    assert await stopwatch() == "01:05"
    # Other pages are named, not drawn
    await page("30")
    result = await ask("live")
    assert (result["page"], result["render"]) == ("details", None)
    # ... and so are details that are not known to be open, and pages that older firmware draws otherwise
    await page("21")
    assert (await ask("live"))["render"]["page"] == "screensaver"
    registry = dr.async_get(hass)
    registry.async_update_device(custom_device.id, sw_version="0.13.17")
    assert (await ask("live"))["render"] is None
    assert await ask("tap", page="buttonpage01", name="t_top") == {"kind": "page", "page": "home"}
    assert await ask("tap", page="climate", name="i_close") == {"kind": "page", "page": "home"}
    # The climate page: sideways on older firmware, a swipe down from firmware 0.13.6
    hass.states.async_set("climate.a", "heat")
    store = await async_get_profile_store(hass)
    registry.async_update_device(custom_device.id, sw_version="0.13.5")
    await store.async_update_settings("p1", {"climate_entity": "climate.a"})
    await hass.async_block_till_done()
    result = await ask("live")
    assert (result["pages"], result["pull"]) == (["home", "buttonpage01", "climate"], None)
    registry.async_update_device(custom_device.id, sw_version="0.13.6")
    await page("37")
    result = await ask("live")
    assert (result["page"], result["pages"], result["pull"]) == ("climate", ["home", "buttonpage01"], "climate")


async def test_live_offline_and_no_layout(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    aioclient_mock.get(URL, status=500)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def ask(kind: str = "panel/live", **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{kind}", "entry_id": config_entry.entry_id, **data})
        return await client.receive_json()

    assert (await ask())["result"]["error"] == "layout"
    # The page asks every 2 seconds: GitHub is not asked again within a minute.
    assert (await ask())["result"]["error"] == "layout"
    assert aioclient_mock.call_count == 1
    assert (await ask("preview/render", page="home"))["error"]["code"] == "unavailable"
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json=LAYOUT)
    freezer.tick(cp.RETRY_S + 1)
    assert (await ask())["result"]["render"]["page"] == "home"

    await hass.config_entries.async_unload(config_entry.entry_id)
    result = (await ask())["result"]
    assert result == {"online": False, "page": None, "render": None}


async def test_preview_of_a_shared_profile(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    esphome_entry: MockConfigEntry,
    hass_storage_profiles: Any,
    layout: None,
) -> None:
    """One profile, a panel with each firmware: the preview says so and draws the one asked for."""
    hass_storage_profiles["nspanel_easy.profiles"]["data"]["profiles"]["p2"] = {"name": "Leeg", "settings": {}}
    custom = dr.async_get(hass).async_get_or_create(
        config_entry_id=esphome_entry.entry_id,
        identifiers={("esphome", "11")},
        name="Dev",
        model=CUSTOM_MODEL,
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def render(page: str = "home", profile: str = "p1", **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(
            {"type": f"{DOMAIN}/preview/render", "page": page, "profile_id": profile, **data}
        )
        return (await client.receive_json())["result"]

    only_easy = await render(firmware="custom")
    assert (only_easy["firmware"], only_easy["firmwares"]) == ("easy", ["easy"])

    entry = MockConfigEntry(domain=DOMAIN, unique_id=custom.id, data={CONF_DEVICE_ID: custom.id, CONF_PROFILE_ID: "p1"})
    entry.add_to_hass(hass)
    both = await render("entitypage01")
    assert (both["firmware"], both["firmwares"], both["page"]) == ("easy", ["easy", "custom"], "entitypage01")
    drawn = await render("entitypage01", firmware="custom")
    assert (drawn["firmware"], drawn["page"], drawn["pages"]) == (
        "custom",
        "home",
        ["home", *BUTTON_PAGES, "details", "cover"],
    )
    assert {i["name"]: i for i in drawn["items"]}["t_top"]["text"] == "Dev"
    # A profile without panels can be for either firmware.
    empty = await render(profile="p2", firmware="custom")
    assert (empty["firmware"], empty["firmwares"]) == ("custom", ["easy", "custom"])
    assert "t_top" not in {i["name"] for i in empty["items"]}


async def test_background_picture(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """A theme with a picture: only when the display file has it, and only on the pages that show it."""
    backgrounds = [name for name in LAYOUT["backgrounds"] if name != "polder"]
    aioclient_mock.get(URL, json={**LAYOUT, "backgrounds": backgrounds})

    async def picture(theme: str, page: str = "home") -> str | None:
        result = await cp.async_render(hass, {"custom_theme": theme}, page, NOW)
        # A bar that is off is the background: no box over the picture
        assert result["background_picture"] is None or "t_hwl" not in [i["name"] for i in result["items"]]
        return result["background_picture"]  # type: ignore[no-any-return]

    assert await picture("dunes") == "/nspanel_easy/frontend/pictures/background-dunes.png"
    assert await picture("polder") is None
    assert await picture("linen") is None
    assert await picture("dunes", "buttonpage01") == await picture("dunes")
    assert await picture("dunes", "climate") is None


async def test_places(hass: HomeAssistant, layout: None) -> None:
    """Where the settings page lets a person put something, empty places included (ADR 0045)."""

    async def names(page: str, **panel: Any) -> list[str]:
        return list((await cp.async_render(hass, {}, page, NOW, panel))["places"])

    assert await names("home") == ["v1", "v2", "v3", "v4", "v5", "chips", "alarm", "qr"]
    assert await names("home", firmware=(0, 13, 21)) == [
        "v1",
        "v2",
        "v3",
        "v4",
        "v5",
        "chips",
        "qr",
    ]  # no alarm button yet
    assert await names("buttonpage01") == ["g1", "g2", "g3", "g4", "g5", "g6"]
    assert await names("buttonpage01-2") == ["g1", "g2"]
    assert await names("homebuttons-2") == ["g1"]
    assert await names("timer") == []
    assert cp.drawable({}, "buttonpage01-2") and not cp.drawable({}, "timer")


async def test_firmware_1_0(hass: HomeAssistant, layout: None, custom_device: dr.DeviceEntry) -> None:
    """Everything that came with a firmware 0.13.x is there from 1.0.0 on."""
    dr.async_get(hass).async_update_device(custom_device.id, sw_version="1.0.0 (ESPHome 2026.12.0)")
    panel = cp.panel_firmware(hass, custom_device.id)
    assert panel["firmware"] == (1, 0, 0)
    needed = [value for name, value in vars(cp).items() if name.endswith("_VERSION") and value < (1, 0, 0)]
    assert len(needed) >= 9 and not any(cp._before(panel, version) for version in needed)
    assert all(cp.draws(page, panel) for page in cp.PAGES if page != "weather")  # new in 1.0.2
    settings = {"custom_alarm_entity": "alarm_control_panel.a", "custom_alarm_button": True, "custom_idle_s": 30}
    for page in ("home", "alarm", cp.SCREENSAVER):
        newest = await cp.async_render(hass, settings, page, NOW)
        assert await cp.async_render(hass, settings, page, NOW, panel) == newest


async def test_alarm_page(hass: HomeAssistant, layout: None) -> None:
    settings = {"custom_alarm_entity": "alarm_control_panel.a", "custom_language": "nl"}
    attributes = {"friendly_name": "Huis", "code_format": "number", "supported_features": 3}
    red = cp.rgb565_hex(0xF8A2)

    async def bar() -> list[tuple[int, int, str, str]]:
        """Per mode: place, width, colour behind it and label."""
        items = (await cp.async_render(hass, settings, "alarm", NOW))["items"]
        texts = {item["name"]: item["text"] for item in items if "text" in item}
        boxes = {item["name"]: item["box"] for item in items if "box" in item}
        return [
            (item["x"], item["w"], boxes.get(item["name"], ""), texts[item["name"]])
            for item in items
            if item["name"].startswith("mode") and "text" in item
        ]

    hass.states.async_set("alarm_control_panel.a", "armed_away", attributes)
    result = await cp.async_render(hass, settings, "alarm", NOW)
    assert all(item["entity"] == "alarm_control_panel.a" for item in result["items"])
    items = await _items(hass, settings, "alarm")
    assert (items["t_top"]["text"], items["t_astate"]["text"], "t_ainfo" in items) == ("Huis", "Afwezig", False)
    assert (items["i_astate"]["icon"], items["i_astate"]["color"]) == ("mdi:shield", red)
    assert [items[f"mode{n}"]["icon"] for n in (1, 2, 3)] == ["mdi:shield-off", "mdi:lock", "mdi:home"]
    # The mode that is on has the colour of the state
    assert await bar() == [(18, 137, "", "Uit"), (159, 137, red, "Afwezig"), (300, 137, "", "Thuis")]
    hass.states.async_set("alarm_control_panel.a", "triggered", attributes)
    assert {box for _x, _w, box, _label in await bar()} == {""}
    assert (await _items(hass, settings, "alarm"))["t_ainfo"]["text"] == "Code om uit te schakelen"
    hass.states.async_set("alarm_control_panel.a", "unavailable")
    assert "modes" not in await _items(hass, settings, "alarm")
    assert cp.remote_component("alarm", "mode1") is None  # nothing is armed from here
    assert cp.live_pages(settings)[-1] == cp.editor_pages(settings)[-1] == "alarm"
    assert cp.live_pages(settings, {"firmware": (0, 13, 21)}) == ["home"]  # it looked different


async def test_alarm_button(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("alarm_control_panel.a", "disarmed", {"icon": "mdi:home"})
    settings: dict[str, Any] = {"custom_alarm_entity": "alarm_control_panel.a", "custom_alarm_button": True}
    items = await _items(hass, settings)
    assert (items["alarm"]["x"], items["alarm"]["w"], items["alarm_label"]["text"]) == (298, 134, "Alarm")
    # The icon and the colour of the alarm; a tap opens its page, which is not one of the sideways pages then
    assert (items["alarm_icon"]["icon"], items["alarm_icon"]["color"]) == ("mdi:home", cp.rgb565_hex(0x07E8))
    assert items["alarm"]["entity"] == "alarm_control_panel.a" and "dots" not in items
    assert cp.remote_component("home", "alarm_icon") == "page:alarm"
    assert cp.live_pages(settings) == ["home"] and "alarm" in cp.editor_pages(settings)
    old = await _items(hass, settings, firmware=(0, 13, 21))
    assert "alarm" not in old and "dots" in old
    assert (await cp.async_render(hass, settings, "home", NOW))["places"]["alarm"] == [298, 179, 134, 59]
    # With the button for the QR code: both are an icon in half the place
    settings["qrcode"] = {"title": "Guests", "value": "WIFI:S:guest;;", "home_button": True}
    items = await _items(hass, settings)
    assert [(items[n]["x"], items[n]["w"], items[f"{n}_icon"]["x"]) for n in ("alarm", "qr")] == [
        *((298, 63, 312), (369, 63, 383)),
    ]
    places = (await cp.async_render(hass, settings, "home", NOW))["places"]
    assert (places["alarm"], places["qr"]) == ([298, 179, 63, 59], [369, 179, 63, 59])
    assert not {"alarm_label", "qr_label"} & set(items)


async def test_details_page(hass: HomeAssistant, layout: None) -> None:
    buttons = [{"entity": "light.a"}, {"entity": "fan.a", "name": "Slaapkamer"}]
    settings = {"button_pages": [{"buttons": buttons}], "custom_language": "nl"}
    assert "details" in cp.editor_pages(settings) and "details" not in cp.live_pages(settings)
    hass.states.async_set("fan.a", "on", {"percentage": 45, "supported_features": 3, "oscillating": True})
    items = await _items(hass, settings, "details")
    assert (items["t_dtitle"]["text"], items["t_dtitle"]["card"]) == ("Slaapkamer", "buttons_1")
    assert (items["d1i"]["icon"], items["d1i"]["color"], items["d1i"]["h"]) == ("mdi:power", ACCENT, 64)
    assert (items["d2l"]["text"], items["t_dsl"]["text"], items["t_dsv"]["text"]) == ("Zwenk", "Snelheid", "45%")
    assert items["slider"]["w"] == 108 + 6 and "d3i" not in items and "t_top" not in items
    old = await _items(hass, settings, "details", firmware=(0, 13, 14))
    assert (old["d2l"]["text"], "slider" in old) == ("Lager", False)
    # The entity that the panel has open goes first; without one it is what a lamp shows
    hass.states.async_set("light.a", "off", {"friendly_name": "Lamp"})
    items = await _items(hass, settings, "details", entity="light.a")
    assert (items["t_dtitle"]["text"], items["i_dicon"]["color"]) == ("Lamp", TEXT)
    assert "slider" not in items and "t_dplus" not in items  # it cannot dim
    assert cp.remote_component("details", "b_dback") == "page:home"
    # A lamp that dims: a minus and a plus above the hardware buttons, from firmware 1.0.1
    hass.states.async_set("light.a", "on", {"supported_color_modes": ["brightness"], "brightness": 128})
    items = await _items(hass, settings, "details", entity="light.a")
    assert (items["t_dsv"]["text"], items["t_dminus"]["icon"]) == ("50%", "mdi:minus")
    assert items["t_dplus"]["icon"] == "mdi:plus"
    assert "t_dplus" not in await _items(hass, settings, "details", entity="light.a", firmware=(1, 0, 0))


async def test_cover_page(hass: HomeAssistant, layout: None) -> None:
    async def page(position: int | None, state: str = "open", kind: str = "blind", lang: str = "nl") -> dict[str, Any]:
        attributes = {"current_position": position, "device_class": kind, "supported_features": 15}
        hass.states.async_set("cover.a", state, attributes)
        settings = {"home_buttons": [{"entity": "cover.a", "name": "Raam"}], "custom_language": lang}
        assert "cover" in cp.editor_pages(settings)
        result = await cp.async_render(hass, settings, "cover", NOW)
        items = {item["name"]: item for item in result["items"]}
        window = [(i["x"], i["y"], i["w"], i["h"]) for i in result["items"] if i["name"] == "window"]
        assert items["t_top"]["text"] == "Raam" and items["t_c0"]["card"] == "home_buttons"
        return {**items, "fabric": window[4:]}

    half = await page(50)
    # The fabric and its hem: 4 pixels, and half of the 236 that are left
    assert (half["fabric"], half["t_cpos"]["text"]) == ([(22, 48, 200, 118), (22, 166, 200, 4)], "50%")
    assert [half[f"t_c{n}"]["text"] for n in range(3)] == ["Open", "Stop", "Dicht"]
    # A curtain comes from both sides, with folds; open it hangs beside the glass
    curtain = await page(100, kind="curtain")
    assert curtain["fabric"] == [
        *((22, 48, 10, 240), (212, 48, 10, 240)),
        *((22, 48, 5, 240), (217, 48, 5, 240)),
        *((32, 48, 4, 240), (208, 48, 4, 240)),
    ]
    assert curtain["i_c0"]["icon"] == "mdi:arrow-expand-horizontal"
    # An awning covers when it is out, and its upper button takes it in
    awning = await page(0, "closing", "awning", "en")
    assert awning["fabric"] == [(22, 48, 200, 4)]
    assert [awning[f"t_c{n}"]["text"] for n in range(3)] == ["Retract", "Stop", "Extend"]
    assert (awning["i_c0"]["color"], awning["i_c2"]["color"]) == (ACCENT, TEXT)
    # Without a position: an empty window
    unknown = await page(None)
    assert unknown["fabric"] == [] and "t_cpos" not in unknown


async def test_screensaver(hass: HomeAssistant, layout: None, custom_device: dr.DeviceEntry) -> None:
    hass.states.async_set("weather.home", "cloudy", {"temperature": 11.1})
    settings = {"custom_idle_s": 30, "custom_language": "nl", "weather_entity": "weather.home"}
    assert cp.editor_pages(settings)[-1] == "screensaver" and cp.live_pages(settings) == ["home"]

    async def page(**panel: Any) -> dict[str, Any]:
        result = await cp.async_render(hass, settings, "screensaver", NOW, panel)
        texts = [item["text"] for item in result["items"] if "text" in item]
        return {**result, "texts": texts, "clock": result["items"][0]}

    weather = await page()
    assert weather["texts"][0] == "23:26" and "11" in weather["texts"][2]
    # 23:26 is minute 1406: 14 of the 42 pixels across, 22 of the 78 down
    assert (weather["clock"]["x"], weather["clock"]["y"], weather["clock"]["size"]) == (18, 32, 110)
    assert weather["background_picture"] is None

    registry = er.async_get(hass)
    for domain, name in (("select", "screensaver"), ("number", "screensaver_picture_time")):
        registry.async_get_or_create(
            domain, "esphome", name, device_id=custom_device.id, suggested_object_id=f"test_{name}"
        )
    panel = cp.panel_firmware(hass, custom_device.id)
    hass.states.async_set("select.test_screensaver", "Clock")
    clock = await page(**panel)
    assert len(clock["texts"]) == 2 and "select.test_screensaver" in clock["entities"]
    # One picture, or the next one after so many minutes; the temperature is beside the date
    hass.states.async_set("select.test_screensaver", "Canal houses")
    picture = await page(**panel)
    assert picture["background_picture"].endswith("background-canal-houses.png")
    assert picture["texts"][1].endswith(" · 11°") and picture["clock"]["y"] <= 164
    hass.states.async_set("select.test_screensaver", "Pictures")
    hass.states.async_set("number.test_screensaver_picture_time", "1")
    assert (await page(**panel))["background_picture"].endswith("background-polder.png")
    assert cp.remote_component("screensaver", "saver") == "page:home"


@pytest.mark.parametrize("theme", ["dark", "light"])
async def test_weather_page(hass: HomeAssistant, layout: None, theme: str) -> None:
    async def forecasts(call: ServiceCall) -> dict[str, Any]:
        day = {"datetime": "2026-12-23T12:00:00+00:00", "condition": "exceptional", "temperature": 11, "templow": 10}
        return {"weather.knmi": {"forecast": [{**day, "precipitation": 0.2}]}}

    hass.services.async_register("weather", "get_forecasts", forecasts, supports_response=SupportsResponse.ONLY)
    attributes = {"temperature": 12.2, "friendly_name": "KNMI", "supported_features": 1}
    hass.states.async_set("weather.knmi", "cloudy", attributes)
    light = theme == "light"
    name = next(n for n, own in cf.THEMES.items() if (cp._luma(rgb565(own["background"])) > 313) == light)
    settings = {"custom_language": "nl", "decimal_separator": ",", "custom_theme": name}
    # Only a tap on home opens it; before firmware 1.0.3 it was in the page ring too
    assert cp.live_pages(settings, weather="weather.knmi") == ["home"]
    assert cp.live_pages(settings, {"firmware": (1, 0, 2)}, "weather.knmi") == ["home", "weather"]
    assert "dots" in await _items(hass, settings, "weather", firmware=(1, 0, 2))
    assert cp.drawable(settings, "weather", "weather.knmi") and not cp.drawable(settings, "weather")
    assert cp.live_pages(settings, {"firmware": (1, 0, 1)}, "weather.knmi") == ["home"]  # it looked different
    off = {**settings, "custom_weather": False}
    assert cp.live_pages(off, {"firmware": (1, 0, 2)}, "weather.knmi") == ["home"]
    assert not cp.drawable(off, "weather", "weather.knmi")
    items = await _items(hass, settings, "weather")
    texts = {n: items[n]["text"] for n in ("t_top", "t_source", "t_now", "t_range", "w1d", "w1h", "w1l", "w1p")}
    assert texts == {
        "t_top": "Weer",
        "t_source": "KNMI",
        "t_now": "12,2 °C",
        "t_range": "11° / 10°",
        "w1d": "Vandaag",
        "w1h": "11°",
        "w1l": "10°",
        "w1p": "0,2 mm",
    }
    assert items["t_now"]["align"] == "right" and items["w1d"]["align"] == "center"
    colors = LAYOUT["weather"]["colors"]
    assert [layer["color"] for layer in items["i_now"]["layers"]] == [
        colors[color][light] for color in ("cloud_back", "cloud")
    ]
    assert items["w1i"]["icon"] == "mdi:alert-circle-outline"  # without layers: in one colour
    assert "w2d" not in items and "dots" not in items
    assert items["t_now"]["entity"] == "weather.knmi"


async def test_home_places(hass: HomeAssistant, layout: None) -> None:
    """From firmware 1.0.1 on a value stays on its place; before it the places fill up, also when that is set."""
    for name in "abcde":
        hass.states.async_set(f"sensor.{name}", "1")
    hass.states.async_set("sensor.own", "19.5")
    hass.states.async_set("light.a", "on", {"icon": "mdi:lamp"})
    settings = {
        "home_values": [{"entity": "sensor.a"}, {"entity": "sensor.b"}],
        "custom_home_places": [-1, 2, -1, 0, 1],
        "chips": [{"entity": "light.a"}],
    }

    def shown(items: dict[str, Any]) -> dict[str, str]:
        return {name: item["entity"] for name, item in items.items() if name in ("v1", "v2", "v3", "v4", "v5")}

    new = {"v2": "sensor.b", "v4": "sensor.own", "v5": "sensor.a"}
    items = await _items(hass, settings, temperature="sensor.own", firmware=(1, 0, 1))
    assert shown(items) == new and items["v5"]["card"] == "home_value_1"
    old = await _items(hass, settings, temperature="sensor.own", firmware=(1, 0, 0))
    assert shown(old) == {"v1": "sensor.own", "v2": "sensor.a", "v3": "sensor.b"}
    assert old["c1"]["size"] == 32
    editor = await _items(hass, settings, temperature="sensor.own", firmware=(1, 0, 0), editor=True)
    assert shown(editor) == new and cp.packs({"firmware": (1, 0, 0)}) and not cp.packs({})

    five = {"home_values": [{"entity": f"sensor.{n}"} for n in "abcde"], "show_indoor_temp": False}
    assert len(shown(await _items(hass, five, firmware=(1, 0, 0)))) == 4
    assert len(shown(await _items(hass, five))) == 5

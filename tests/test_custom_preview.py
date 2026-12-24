"""Tests of the drawn screen of the custom firmware (ADR 0032)."""

from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy import custom_preview as cp
from custom_components.nspanel_easy.const import CONF_DEVICE_ID, CONF_PROFILE_ID, CUSTOM_MODEL, DOMAIN
from custom_components.nspanel_easy.custom_layout import LAYOUT_URL
from custom_components.nspanel_easy.custom_release import CUSTOM_REF
from custom_components.nspanel_easy.utilities import rgb565

from .conftest import PREFIX

URL = LAYOUT_URL.format(ref=CUSTOM_REF)
# The firmware's layout.json (0.10.0; the same in 0.11.0), its home and grid page.
LAYOUT: dict[str, Any] = json.loads((Path(__file__).parent / "fixtures" / "custom_layout.json").read_text())
NOW = datetime(2026, 12, 23, 23, 26)
DARK = cf.THEMES["default-dark"]
ACCENT, NAV, TILE, MUTED = (cp.rgb565_hex(rgb565(DARK[key])) for key in ("accent", "nav", "tile", "muted"))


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
    return {item["name"]: item for item in result["items"]}


async def test_home(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("weather.home", "cloudy", {"temperature": 11.1})
    hass.states.async_set("sensor.own", "18.34")
    hass.states.async_set("switch.r2", "on")
    hass.states.async_set("light.a", "on", {"friendly_name": "Lamp", "icon": "mdi:lamp"})
    hass.states.async_set("light.b", "unavailable")
    hass.states.async_set("sensor.power", "12.3", {"unit_of_measurement": "W"})
    settings = {
        "custom_language": "nl",
        "date_format": "%A, %d.%m",
        "home_buttons": [{"entity": "light.a"}, {}, {"entity": "light.b", "name": "B"}],
        "home_values": [{"entity": "sensor.power", "icon": "mdi:flash"}],
        "chips": [{"entity": "light.a"}, {"entity": "light.b"}],
    }
    items = await _items(hass, settings, room="Hal", temperature="sensor.own", relay2="switch.r2")
    assert items["t_room"]["text"] == "Hal"
    assert items["t_time"]["text"] == "23:26"
    assert (items["t_time"]["x"], items["t_time"]["size"], items["t_time"]["align"]) == (10, 72, "left")
    assert items["t_date"]["text"] == "woensdag, 23.12"
    assert items["i_weather"]["icon"] == "mdi:weather-cloudy"
    assert (items["t_temp_out"]["text"], items["t_temp_out"]["align"]) == ("11.1 °C", "right")
    assert (items["t_temp_in"]["text"], items["t_temp_in"]["entity"]) == ("18.3 °C", "sensor.own")
    # The bars follow the panel's relays
    assert (items["t_hwl"]["box"], items["t_hwr"]["box"]) == (NAV, ACCENT)
    # Slots: on in the accent colour, unavailable dimmed, empty hidden
    assert (items["hs1i"]["icon"], items["hs1i"]["color"], items["hs1i"]["box"]) == ("mdi:lamp", ACCENT, TILE)
    assert (items["hs1l"]["text"], items["hs1l"]["color"], items["hs1l"]["align"]) == ("Lamp", MUTED, "center")
    assert (items["hs3l"]["text"], items["hs3l"]["color"]) == ("B", cp.UNAVAILABLE_COLOR)
    assert not {"hs2i", "hs2l", "hs4i", "v2i", "v2t", "c2", "c3", "t_status"} & set(items)
    assert (items["v1i"]["icon"], items["v1t"]["entity"], items["v1t"]["card"]) == ("mdi:flash", "sensor.power", "home")
    assert (items["c1"]["icon"], items["c1"]["card"]) == ("mdi:lamp", "chips")
    # No page behind home: no grid button
    assert "b_more" not in items


async def test_icons_without_an_own_icon(hass: HomeAssistant, layout: None) -> None:
    """Entities without an icon attribute get the one Home Assistant shows, not "!" or "?"."""
    for domain in ("light", "switch"):
        hass.config.components.add(domain)
    hass.states.async_set("switch.airco", "on")
    hass.states.async_set("light.bureau", "on")
    hass.states.async_set("light.odd", "on", {"icon": "mdi:not-in-the-font"})
    settings = {
        "chips": [{"entity": "switch.airco"}],
        "home_values": [{"entity": "light.bureau"}],
        "button_pages": [{"buttons": [{"entity": "light.bureau"}, {"entity": "light.odd"}]}],
    }
    home = await _items(hass, settings)
    assert (home["c1"]["icon"], home["v1i"]["icon"]) == ("mdi:toggle-switch-variant", "mdi:lightbulb")
    grid = await _items(hass, settings, "buttonpage01")
    assert (grid["gs1i"]["icon"], grid["gs2i"]["icon"]) == ("mdi:lightbulb", "mdi:lightbulb")


async def test_home_bars_theme_and_grid_button(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("light.hal", "on")
    hass.states.async_set("sensor.wifi", "WIFI:x")
    settings = {
        "custom_theme": "linen",
        "hardware": {"left": {"entity": "light.hal"}, "bars_pages": ["home"]},
        "qrcode": {"entity": "sensor.wifi"},
        "show_indoor_temp": False,
    }
    result = await cp.async_render(hass, settings, "home", NOW)
    items = {item["name"]: item for item in result["items"]}
    assert result["background"] == cp.rgb565_hex(rgb565(cf.THEMES["linen"]["background"]))
    assert items["t_hwl"]["box"] == cp.rgb565_hex(rgb565(cf.THEMES["linen"]["accent"]))
    assert items["b_more"]["icon"].startswith("mdi:")
    assert "t_temp_in" not in items  # switched off, and not the panel's own sensor
    assert "light.hal" in result["entities"] and result["release"] == CUSTOM_REF
    settings["hardware"] = {"left": {"entity": "light.hal"}, "bars_pages": []}
    assert not {"t_hwl", "t_hwr"} & set(await _items(hass, settings))


async def test_grid(hass: HomeAssistant, layout: None) -> None:
    hass.states.async_set("light.a", "off", {"friendly_name": "Lamp"})
    page = {"label": "Boven", "buttons": [{}, {"entity": "light.a", "icon": "mdi:lamp"}]}
    settings = {"button_pages": [page]}
    items = await _items(hass, settings, "buttonpage01")
    assert (items["t_title"]["text"], items["t_title"]["card"]) == ("Boven", "buttons_1")
    assert (items["t_index"]["text"], items["t_index"]["align"]) == ("1/1", "right")
    assert (items["gs2i"]["color"], items["gs2i"]["card"], items["gs2i"]["entity"]) == (
        "#ffffff",
        "buttons_1",
        "light.a",
    )
    assert "b_home" in items and not {"gs1i", "gs3l", "b_prev", "b_next"} & set(items)
    # Two pages: previous and next; a page that is not in use yet is empty
    two = {"button_pages": [page, page]}
    assert {"b_prev", "b_next"} <= set(await _items(hass, two, "buttonpage02"))
    empty = await _items(hass, two, "buttonpage04")
    assert empty["t_index"]["text"] == "4/4" and "gs2i" not in empty and "t_title" not in empty
    assert cp.live_pages(two) == ["home", "buttonpage01", "buttonpage02"]


async def test_layout_without_roles(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """v0.9.0 has no theme roles in its layout.json: the drawing is the same."""
    old = copy.deepcopy(LAYOUT)
    for page in old["pages"]:
        for comp in page["components"]:
            del comp["bg"], comp["fg"]
    hass.states.async_set("light.a", "on")
    button = {"entity": "light.a", "icon": "mdi:lamp"}
    settings = {
        "home_buttons": [button] * 7,
        "home_values": [button] * 4,
        "chips": [button] * 7,
        "button_pages": [{"label": "x", "buttons": [button] * 8}] * 2,
    }
    drawn = []
    for data in (LAYOUT, old):
        hass.data.pop("nspanel_easy_custom_layout", None)
        aioclient_mock.clear_requests()
        aioclient_mock.get(URL, json=data)
        drawn.append([await _items(hass, settings, page, room="R") for page in ("home", "buttonpage01")])
    assert drawn[0] == drawn[1]


def test_localize() -> None:
    assert cp.localize("%A %e %B", NOW, "nl") == "woensdag 23 december"
    assert cp.localize("%a %d %b %%", NOW, "xx") == "We 23 Dec %"


@pytest.mark.parametrize(
    ("page", "name", "ring", "expected"),
    [
        ("home", "hs3i", 0, "button03"),
        ("home", "b_more", ["timer"], "page:timer"),
        ("buttonpage01", "b_next", ["buttonpage01", "timer"], "page:timer"),
        ("timer", "b_tnext", ["buttonpage01", "timer"], "page:buttonpage01"),
        ("timer", "b_tprev", ["buttonpage01", "timer"], "page:buttonpage01"),
        ("timer", "b_tprev", 1, None),
        ("timer", "b_thome", ["timer"], "page:home"),
        ("timer", "b_tstart", ["timer"], None),
        ("home", "gs3i", 0, None),
        ("home", "t_hwl", 0, "hw_bt_left"),
        ("home", "t_hwr", 0, "hw_bt_right"),
        ("home", "b_more", 1, "page:buttonpage01"),
        ("home", "b_more", 0, None),
        ("home", "t_time", 1, None),
        ("buttonpage02", "gs8l", 2, "button08"),
        ("buttonpage02", "b_home", 2, "page:home"),
        ("buttonpage02", "b_next", 2, "page:buttonpage01"),
        ("buttonpage01", "b_prev", 3, "page:buttonpage03"),
        ("buttonpage01", "t_title", 1, None),
    ],
)
def test_remote_component(page: str, name: str, ring: int | list[str], expected: str | None) -> None:
    """ "ring": the pages behind home, or how many button pages."""
    pages = [f"buttonpage0{n}" for n in range(1, ring + 1)] if isinstance(ring, int) else ring
    assert cp.remote_component(page, name, ["home", *pages]) == expected


async def test_timer(hass: HomeAssistant, layout: None) -> None:
    settings = {"custom_timer": True, "custom_language": "nl"}
    assert cp.live_pages(settings) == ["home", "timer"]
    idle = await _items(hass, settings, "timer")
    assert (idle["t_ttitle"]["text"], idle["t_tleft"]["text"], idle["t_ttitle"]["card"]) == (
        "Kookwekker",
        "00:00",
        "custom",
    )
    assert (idle["b_t1"]["text"], idle["b_t1"]["align"], idle["b_t1"]["box"]) == ("-1 min", "center", TILE)
    assert (idle["b_tstart"]["icon"], "t_tstate" in idle) == ("mdi:play", False)
    running = await _items(hass, settings, "timer", timer=("started", 3725))
    assert (running["t_tleft"]["text"], running["t_tstate"]["text"]) == ("1:02:05", "Loopt")
    assert running["b_tstart"]["icon"] == "mdi:pause"
    paused = await _items(hass, {}, "timer", timer=("paused", 65))
    assert (paused["t_tleft"]["text"], paused["t_tstate"]["text"]) == ("01:05", "Paused")
    done = await _items(hass, {}, "timer", timer=("finished", 0))
    assert (done["t_tleft"]["color"], done["t_tstate"]["text"]) == (ACCENT, "Time is up")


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

    async def timer() -> tuple[str, str | None]:
        items = {i["name"]: i for i in (await ask("live"))["render"]["items"]}
        return items["t_tleft"]["text"], items.get("t_tstate", {}).get("text")

    # The panel reports numbers; the page gets names, and a picture also after a page change.
    for number, name in (("0", "home"), ("1", "buttonpage01")):
        await page(number)
        result = await ask("live")
        assert (result["page"], result["render"]["page"]) == (name, name)
    assert result["pages"] == ["home", "buttonpage01"]
    home = (await ask("live", page="home"))["render"]
    assert {i["name"]: i for i in home["items"]}["t_room"]["text"] == "Zolder"
    await page("34")
    assert (await ask("live"))["page"] == "timer"
    assert await timer() == ("00:00", None)
    # The panel counts by itself: the drawing counts along from the last event
    await event(type="timer", state="started", seconds="300")
    freezer.tick(10)
    assert await timer() == ("04:50", "Running")
    freezer.tick(400)
    assert await timer() == ("00:00", "Running")
    await event(type="timer", state="paused", seconds="120")
    await event(type="timer", state="paused", seconds="?")
    freezer.tick(10)
    assert await timer() == ("02:00", "Paused")
    # Set on the panel, standing still and running (firmware 0.13.0)
    await event(type="timer", state="changed", seconds="3720")
    freezer.tick(10)
    assert await timer() == ("1:02:00", "Paused")
    await event(type="timer", state="started", seconds="3720")
    await event(type="timer", state="changed", seconds="7320")
    freezer.tick(10)
    assert await timer() == ("2:01:50", "Running")
    await event(type="timer", state="changed", seconds="0")
    assert await timer() == ("00:00", None)
    # Leaving the page silences a finished timer, a restart forgets a running one
    await event(type="timer", state="finished", seconds="0")
    assert await timer() == ("00:00", "Time is up")
    await page("0")
    await page("34")
    assert await timer() == ("00:00", None)
    await event(type="timer", state="started", seconds="300")
    await event(type="boot")
    assert await timer() == ("00:00", None)
    # Other pages are named, not drawn
    await page("30")
    result = await ask("live")
    assert (result["page"], result["render"]) == ("details", None)
    assert await ask("tap", page="buttonpage01", name="b_home") == {"kind": "page", "page": "home"}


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
    client = await hass_ws_client(hass)

    async def ask(kind: str = "panel/live", **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{kind}", "entry_id": config_entry.entry_id, **data})
        return await client.receive_json()

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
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
    client = await hass_ws_client(hass)

    async def render(page: str = "home", profile: str = "p1", **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(
            {"type": f"{DOMAIN}/preview/render", "page": page, "profile_id": profile, **data}
        )
        return (await client.receive_json())["result"]

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    only_easy = await render(firmware="custom")
    assert (only_easy["firmware"], only_easy["firmwares"]) == ("easy", ["easy"])

    entry = MockConfigEntry(domain=DOMAIN, unique_id=custom.id, data={CONF_DEVICE_ID: custom.id, CONF_PROFILE_ID: "p1"})
    entry.add_to_hass(hass)
    both = await render("entitypage01")
    assert (both["firmware"], both["firmwares"], both["page"]) == ("easy", ["easy", "custom"], "entitypage01")
    drawn = await render("entitypage01", firmware="custom")
    assert (drawn["firmware"], drawn["page"], drawn["pages"]) == ("custom", "home", list(cp.PAGES))
    assert {i["name"]: i for i in drawn["items"]}["t_room"]["text"] == "Dev"
    # A profile without panels can be for either firmware.
    empty = await render(profile="p2", firmware="custom")
    assert (empty["firmware"], empty["firmwares"]) == ("custom", ["easy", "custom"])
    assert "t_room" not in {i["name"] for i in empty["items"]}

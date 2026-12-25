"""Tests of the tile, climate and media screens of the custom firmware (ADR 0035)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy import custom_screens as cs
from custom_components.nspanel_easy.const import CUSTOM_MODEL
from custom_components.nspanel_easy.page_values import DEFAULT_COLOR
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.profiles import async_get_profile_store
from custom_components.nspanel_easy.utilities import rgb565

from .conftest import PREFIX

NOW = datetime(2026, 12, 23, 22, 0, tzinfo=UTC)
CLIMATE = {
    "friendly_name": "Living room",
    "temperature": 20.5,
    "current_temperature": 19.84,
    "min_temp": 7,
    "max_temp": 30,
    "target_temp_step": 0.5,
    "hvac_modes": ["off", "heat", "cool", "auto", "dry"],
    "hvac_action": "heating",
    "current_humidity": 47,
}
ACTIONS = (
    *("settings", "theme", "grid_pages", "grid_page", "slot", "slot_state", "home_text", "home_value", "chip"),
    *("entity_pages", "weather_day", "screensaver", "qrcode", "utilities", "utility", "night", "timer_page"),
    *("thermostat", "calibration", "config_done", "details_show", "details_button", "details_update"),
)
NEW_ACTIONS = ("slot_info", "home_value_label", "climate", "media")


@pytest.mark.parametrize(
    ("entity", "state", "attributes", "info", "centered"),
    [
        ("light.a", "on", {"brightness": 204}, "Aan · 80%", False),
        ("light.a", "on", {"brightness": 1}, "Aan · 1%", False),
        ("light.a", "on", {}, "Aan", False),
        ("light.a", "off", {"brightness": 204}, "Uit", False),
        ("cover.a", "open", {"current_position": 40}, "=open · 40%", False),
        ("cover.a", "open", {"current_position": 100}, "=open", False),
        ("fan.a", "on", {"percentage": 33.3}, "Aan · 33%", False),
        ("climate.a", "heat", {"current_temperature": 19.5}, "=heat · 19,5°", False),
        ("binary_sensor.a", "off", {}, "=off", False),
        ("scene.a", "2026-12-23T10:00:00", {}, "", True),
        ("script.a", "on", {}, "Actief", True),
        ("light.a", None, {}, "=None", False),
    ],
)
def test_slot_info(entity: str, state: str | None, attributes: dict[str, Any], info: str, centered: bool) -> None:
    settings = {
        "custom_language": "nl",
        "decimal_separator": ",",
        "button_pages": [{"buttons": [{}, {"entity": entity}]}],
    }
    calls = cs.slot_info_calls(
        settings, lambda _e: state, lambda _e, name: attributes.get(name), lambda _e: f"={state}"
    )
    assert calls == [("slot_info", {"page": 1, "slot": 2, "info": info, "centered": centered})]
    assert cs.slot_info_calls(settings, lambda _e: state, lambda _e, _n: None, str, "light.other") == []


def test_home_value_labels() -> None:
    values = [
        {"entity": "binary_sensor.door", "label_color": DEFAULT_COLOR},
        {"entity": "sensor.power", "name": "Power"},
        {"entity": ""},
        {"entity": "lock.door", "label_color": [1, 2, 3]},
    ]
    states = {"binary_sensor.door": "off", "sensor.power": "5", "lock.door": "locked"}
    calls = cs.home_value_label_calls(
        {"home_values": values}, states.get, lambda e, _n: "door" if e.startswith("binary") else None, str
    )
    assert [data for _action, data in calls] == [
        {"index": 1, "label": "binary_sensor.door", "color": rgb565(cs.SECURE_COLOR)},
        {"index": 2, "label": "Power", "color": -1},
        {"index": 4, "label": "lock.door", "color": rgb565([1, 2, 3])},
    ]
    # A darker green on a light theme, also one with own colours
    light = {"home_values": values, "custom_theme": {"base": "dunes", "accent": [1, 2, 3]}}
    calls = cs.home_value_label_calls(light, states.get, lambda _e, _n: "door", str)
    assert calls[0][1]["color"] == rgb565(cs.SECURE_COLOR_LIGHT)


def test_status() -> None:
    def text(day: list[dict[str, Any]], weather: str = "Cloudy") -> str:
        return cs.status_call({}, weather, day)[1]["value"]

    assert text([{"temperature": 6.4, "templow": 1}]) == "Cloudy · 1° / 6°"
    assert text([{"temperature": -0.4}, {"temperature": 3}]) == "Cloudy · 0° / 3°"
    assert text([{"temperature": 6}]) == text([]) == "Cloudy"  # only the weather now
    assert text([], "") == ""


def test_texts_in_tile_form() -> None:
    def states(entity: str) -> str | None:
        return {"sensor.in": "20.46", "sensor.out": "-0.2", "binary_sensor.a": "off", "light.a": "off"}.get(entity)

    settings = {
        "indoor_temp_entity": "sensor.in",
        "outdoor_temp_entity": "sensor.out",
        "home_values": [{"entity": "binary_sensor.a"}],
        "home_buttons": [{"entity": "light.a"}, {"entity": "scene.a"}],
    }

    def config(fmt: Any) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
        calls = cf.config_calls(settings, "", states, lambda _e, _n: None, lambda _e, own: own, str, "1", fmt=fmt)
        texts = {data["field"]: data["value"] for action, data in calls if action == "home_text"}
        values = [data for action, data in calls if action == "home_value"]
        return texts, values, [data for action, data in calls if action == "slot"]

    theme = cf.THEMES[cf.DEFAULT_THEME]
    texts, values, slots = config(lambda _e: "Closed")
    assert (texts["temp_in"], texts["temp_out"], values[0]["value"]) == ("20.5°", "0°", "Closed")
    assert [slot["color_off"] for slot in slots[:2]] == [rgb565(theme["muted"]), rgb565(theme["accent"])]
    # Older firmware keeps its texts and colours
    texts, values, slots = config(None)
    assert (texts["temp_in"], texts["temp_out"], values[0]["value"]) == ("20.5 °C", "-0.2 °C", "off")
    assert slots[0]["color_off"] == rgb565(theme["text_color"])


def _page(
    entity: str, state: str, attributes: dict[str, Any], settings: dict[str, Any], **kwargs: Any
) -> dict[str, Any]:
    states = {entity: state, "sensor.out": "4.2"}
    return cs.page_call(
        *(entity, entity.split(".")[0], settings, "", states.get, attributes, lambda _e, _n: None),
        *(lambda e: f"={e}", lambda e: "Living room" if e == entity else e, NOW),
        **kwargs,
    )[1]


def test_climate_page() -> None:
    settings = {"outdoor_temp_entity": "sensor.out", "climate_entity": "climate.a"}
    data = _page("climate.a", "auto", CLIMATE, settings, show=True)
    assert (data["key"], data["title"], data["show"]) == ("climate.a", "Climate · Living room", True)
    assert (data["target"], data["low"], data["high"], data["step"], data["current"]) == (20.5, 7, 30, 0.5, "19.8°")
    # At most 4 modes, "off" last
    assert [data[f"mode{n}"] for n in range(1, 5)] == ["Heat", "Cool", "Auto", "Off"]
    assert data["active"] == 3
    rows = [(data[f"label{n}"], data[f"value{n}"]) for n in range(1, 4)]
    assert rows == [("Status", "Heating"), ("Humidity", "47%"), ("Outdoor", "4°")]
    # Own values for the main climate entity only
    settings["climate_values"] = [{"entity": "sensor.x", "name": "Boiler"}, {"entity": ""}]  # type: ignore[assignment]
    data = _page("climate.a", "auto", CLIMATE, settings)
    assert (data["label1"], data["value1"], data["label2"]) == ("Boiler", "=sensor.x", "")
    assert _page("climate.b", "auto", CLIMATE, settings)["label1"] == "Status"
    # No target (off, or a range)
    data = _page("climate.a", "off", {"min_temp": 7, "max_temp": 30, "temperature": None}, {})
    assert (data["low"], data["high"], data["active"], data["mode1"]) == (0.0, 0.0, 0, "")
    # The panel's own thermostat has its page already
    assert cs.ring_climate(settings, {"thermostat": "climate.a"}) == ""
    assert cs.ring_climate(settings, {}) == "climate.a"


def test_media_page() -> None:
    attributes = {
        "media_title": "Song",
        "media_artist": "Band",
        "media_album_name": "Album",
        "media_duration": 236.4,
        "media_position": 100,
        "media_position_updated_at": datetime(2026, 12, 23, 21, 59, 30, tzinfo=UTC),
        "volume_level": 0.35,
        "app_name": "Radio",
    }
    data = _page("media_player.a", "playing", attributes, {})
    assert (data["title"], data["source"]) == ("Media · Living room", "=media_player.a · Radio")
    assert (data["track"], data["artist"], data["playing"]) == ("Song", "Band · Album", True)
    assert (data["position"], data["duration"], data["volume"]) == (130, 236, 35)
    assert _page("media_player.a", "paused", attributes, {})["position"] == 100
    data = _page("media_player.a", "off", {}, {})
    assert (data["track"], data["duration"], data["volume"]) == ("", 0, -1)


def test_taps() -> None:
    def tap(domain: str, **data: Any) -> tuple[str, Any] | None:
        button = cs.tap(domain, data, CLIMATE)
        return (button.service, dict(button.data)) if button else None

    assert tap("climate", action="set", index="0", value="21.50") == ("climate.set_temperature", {"temperature": 21.5})
    assert tap("climate", action="short", index="6") == ("climate.set_hvac_mode", {"hvac_mode": "off"})
    assert tap("climate", action="short", index="7") is None
    assert tap("climate", action="set", index="0", value="nan") is None
    assert tap("climate", action="short", index="x") is None
    assert tap("media_player", action="set", index="0", value="35") == (
        "media_player.volume_set",
        {"volume_level": 0.35},
    )
    assert tap("media_player", action="short", index="2") == ("media_player.media_play_pause", {})
    assert tap("media_player", action="short", index="4") is None
    assert cs.drawn_tap("t_hminus", CLIMATE) == {"action": "set", "index": 0, "value": 20.0}
    assert cs.drawn_tap("t_hplus", {}) is None
    assert cs.drawn_tap("mode2", CLIMATE) == {"action": "short", "index": 4}
    assert cs.drawn_tap("t_mtitle", {}) is None


@pytest.fixture
def custom_device(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="0.12.0")
    assert device is not None
    return device


async def _start(hass: HomeAssistant, entry: MockConfigEntry, actions: tuple[str, ...]) -> dict[str, list[ServiceCall]]:
    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in actions}
    hass.states.async_set("climate.a", "heat", CLIMATE)
    hass.states.async_set("media_player.a", "playing", {"media_title": "Song"})
    hass.states.async_set("light.a", "on", {"brightness": 255, "friendly_name": "Lamp"})
    hass.states.async_set("weather.home", "cloudy", {"temperature": 4})
    store = await async_get_profile_store(hass)
    buttons = [{"entity": "light.a"}, {"entity": "climate.b"}, {"entity": "media_player.a"}]
    await store.async_update_settings(
        "p1",
        {
            "button_pages": [{"label": "x", "buttons": buttons}],
            "entity_pages": [
                {"entities": [{"entity": "climate.b"}, {"entity": "light.a"}, {"entity": "climate.gone"}]}
            ],
            "climate_entity": "climate.a",
            "custom_media_entity": "media_player.a",
            "climate_values": [{"entity": "sensor.x"}],
        },
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return calls


async def test_panel_with_the_screens(
    hass: HomeAssistant, config_entry: MockConfigEntry, custom_device: dr.DeviceEntry, hass_storage_profiles: Any
) -> None:
    hass.states.async_set("climate.b", "heat", CLIMATE)
    calls = await _start(hass, config_entry, (*ACTIONS, *NEW_ACTIONS))
    set_temperature = async_mock_service(hass, "climate", "set_temperature")
    play = async_mock_service(hass, "media_player", "media_play_pause")

    async def event(**data: Any) -> None:
        base = {"device_id": custom_device.id, "device_name": PREFIX, "api_version": "1"}
        hass.bus.async_fire(cf.CUSTOM_EVENT, {**base, **data})
        await hass.async_block_till_done()

    async def change(entity: str, state: str, attributes: dict[str, Any]) -> None:
        hass.states.async_set(entity, state, attributes)
        await hass.async_block_till_done()

    # The configuration: second lines, and the climate and media page of the ring
    assert calls["slot_info"][0].data["info"] == "On · 100%"
    assert (calls["climate"][-1].data["key"], calls["climate"][-1].data["show"]) == ("climate.a", False)
    assert calls["media"][-1].data["track"] == "Song"
    assert [c.data for c in calls["home_text"] if c.data["field"] == "status"]
    # Only the brightness changes: the second line follows
    await change("light.a", "on", {"brightness": 51})
    assert calls["slot_info"][-1].data == {"page": 1, "slot": 1, "info": "On · 20%", "centered": False}
    # The page in the ring follows its entity and its own values
    count = len(calls["climate"])
    await change("climate.a", "heat", {**CLIMATE, "temperature": 18})
    assert calls["climate"][-1].data["target"] == 18
    await change("sensor.x", "5", {})
    assert (len(calls["climate"]), calls["climate"][-1].data["value1"]) == (count + 2, "5")

    # A tile with a climate entity opens the climate page, not the details page
    await event(type="tap", page="1", slot="2", action="short")
    assert (calls["climate"][-1].data["key"], calls["climate"][-1].data["show"]) == ("climate.b", True)
    assert not calls["details_show"]
    coordinator = config_entry.runtime_data
    await event(type="page", page="37")
    assert coordinator.details_entity == "climate.b"
    await change("climate.b", "heat", {**CLIMATE, "temperature": 19})
    assert (calls["climate"][-1].data["target"], calls["climate"][-1].data["show"]) == (19, False)
    await event(type="detail", key="climate.b", index="0", action="set", value="21.50")
    assert set_temperature[-1].data == {"entity_id": "climate.b", "temperature": 21.5}
    # The drawn page works the same, on the page that is open
    assert await coordinator.async_remote_tap("climate", "t_hplus", False) == {"kind": "actions"}
    assert set_temperature[-1].data == {"entity_id": "climate.b", "temperature": 19.5}
    assert await coordinator.async_remote_tap("media", "i_mplay", False) == {"kind": "actions"}
    assert play[-1].data == {"entity_id": "media_player.a"}
    assert (await coordinator.async_remote_tap("media", "t_mtitle", False))["kind"] == "more_info"
    await event(type="page", page="1")
    assert coordinator.details_entity is None
    # The chip of the main climate entity follows what it does
    await change("climate.a", "heat", {**CLIMATE, "hvac_action": "idle"})
    assert calls["chip"][-7].data["icon"] and not calls["chip"][-6].data["icon"]
    await change("climate.a", "heat", {**CLIMATE, "hvac_action": "heating"})
    assert calls["chip"][-6].data["icon"] == icon_char("mdi:thermometer-lines")
    # A row of an entity page with a climate entity opens its page; other rows and an absent entity do nothing
    count = len(calls["climate"])
    await event(type="tap", page="11", slot="2", action="short")
    await event(type="tap", page="11", slot="3", action="short")
    assert len(calls["climate"]) == count
    await event(type="tap", page="11", slot="1", action="short")
    assert (calls["climate"][-1].data["key"], calls["climate"][-1].data["show"]) == ("climate.b", True)


async def test_older_panel_gets_what_it_knows(
    hass: HomeAssistant, config_entry: MockConfigEntry, custom_device: dr.DeviceEntry, hass_storage_profiles: Any
) -> None:
    calls = await _start(hass, config_entry, ACTIONS)
    coordinator = config_entry.runtime_data
    assert not [item for item in coordinator.log if item["kind"] == "action_failed" and "climate" in str(item)]
    assert calls["config_done"]
    await coordinator._show_details("climate.a", "home", "", "")
    assert calls["details_show"][-1].data["key"] == "climate.a"

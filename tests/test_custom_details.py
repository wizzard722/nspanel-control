"""Tests of the details page of the custom firmware (its ADR 0028)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_coordinator
from custom_components.nspanel_easy import custom_details as cd
from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy.const import CUSTOM_MODEL
from custom_components.nspanel_easy.panel_hardware import icon_char

from .conftest import PREFIX

ACTIONS = (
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
    "weather_day",
    "screensaver",
    "config_done",
    "details_show",
    "details_update",
    "details_button",
)


@pytest.mark.parametrize(
    ("domain", "state", "attributes", "services"),
    [
        ("light", "on", {}, ["light.toggle", "light.turn_on", "light.turn_on"]),
        ("cover", "open", {}, ["cover.open_cover", "cover.stop_cover", "cover.close_cover"]),
        ("fan", "off", {}, ["fan.toggle"]),
        ("fan", "off", {"supported_features": 1}, ["fan.toggle", "fan.decrease_speed", "fan.increase_speed"]),
        ("lock", "locked", {}, ["lock.lock", "lock.unlock"]),
        ("switch", "on", {}, ["switch.toggle"]),
        ("sensor", "12", {}, []),
        ("climate", "heat", {"hvac_modes": ["off", "heat", "weird"]}, ["climate.set_hvac_mode"] * 2),
        (
            "climate",
            "heat",
            {"temperature": 20, "hvac_modes": ["off", "heat", "cool", "auto", "dry"]},
            ["climate.set_temperature"] * 2 + ["climate.set_hvac_mode"] * 4,
        ),
        (
            "media_player",
            "playing",
            {"is_volume_muted": True},
            [
                "media_player.media_previous_track",
                "media_player.media_play_pause",
                "media_player.media_next_track",
                "media_player.volume_down",
                "media_player.volume_up",
                "media_player.volume_mute",
            ],
        ),
    ],
)
def test_buttons(domain: str, state: str, attributes: dict[str, Any], services: list[str]) -> None:
    assert [b.service for b in cd.buttons(domain, state, attributes)] == services


def test_button_details() -> None:
    climate = cd.buttons("climate", "heat", {"temperature": 20, "target_temp_step": 1, "hvac_modes": ["heat"]})
    assert climate[0].data == {"temperature": 19}
    assert climate[1].data == {"temperature": 21}
    assert climate[2].active
    media = cd.buttons("media_player", "paused", {"is_volume_muted": True})
    assert media[5].data == {"is_volume_muted": False}
    assert media[5].active
    assert not media[1].active


FAN = {
    "supported_features": 15,
    "percentage": 33,
    "oscillating": True,
    "direction": "forward",
    "preset_modes": ["power", "eco", "night"],
    "preset_mode": "eco",
}


def test_fan_buttons() -> None:
    items = cd.buttons("fan", "on", FAN, slider=True)
    assert [(b.service, dict(b.data), b.active) for b in items] == [
        ("fan.toggle", {}, True),
        ("fan.oscillate", {"oscillating": False}, True),
        ("fan.set_direction", {"direction": "reverse"}, False),
        ("fan.set_preset_mode", {"preset_mode": "power"}, False),
        ("fan.set_preset_mode", {"preset_mode": "eco"}, True),
        ("fan.set_preset_mode", {"preset_mode": "night"}, False),
    ]
    assert all(icon_char(b.icon) for b in items)
    # The name of a preset is never translated, also when it is a word of ours
    labels = [data["label"] for _, data in cd.show_calls("fan.a", "", "", 0, "", "", items, "nl")[1:]]
    assert labels == ["Aan/uit", "Zwenk", "Omkeer", "power", "eco", "night"]
    reverse = cd.buttons("fan", "on", {"supported_features": 4, "direction": "reverse"}, slider=True)[1]
    assert (reverse.data, reverse.active) == ({"direction": "forward"}, True)


@pytest.mark.parametrize(
    ("current", "following"), [("eco", "night"), ("max", "power"), (None, "power"), ("gone", "power")]
)
def test_fan_with_too_many_presets(current: str | None, following: str) -> None:
    attributes = {**FAN, "preset_modes": ["power", "eco", "night", "max"], "preset_mode": current}
    items = cd.buttons("fan", "on", attributes, slider=True)
    assert [b.label for b in items] == ["power", "oscillate", "direction", "power", "eco", "next"]
    assert items[-1].data == {"preset_mode": following}
    # Firmware without the slider keeps slower and faster, which leaves one place
    items = cd.buttons("fan", "on", attributes)
    assert [b.label for b in items] == ["power", "slower", "faster", "oscillate", "direction", "next"]


def test_slider() -> None:
    speed = {"supported_features": 1}
    assert cd.slider_value("fan", "on", {**speed, "percentage": 33.3}) == 33
    assert cd.slider_value("fan", "off", {**speed, "percentage": None}) == 0
    assert cd.slider_value("fan", "unavailable", speed) == -1
    assert cd.slider_value("fan", "on", {"supported_features": 8}) is None
    assert cd.slider_value("light", "on", speed) is None
    tap = cd.slider_tap("fan", "on", speed, "150")
    assert tap is not None
    assert (tap.service, tap.data) == ("fan.set_percentage", {"percentage": 100})
    assert cd.slider_tap("fan", "on", speed, "x") is None
    assert cd.slider_tap("light", "on", {}, "50") is None


def test_brightness_slider() -> None:
    """A lamp stays on: the slider of its page stops at 1%."""
    lamp = {"supported_color_modes": ["brightness"]}
    assert cd.slider_value("light", "on", {**lamp, "brightness": 128}) == 50
    assert cd.slider_value("light", "on", {**lamp, "brightness": 1}) == 1
    assert cd.slider_value("light", "off", lamp) == 0
    assert cd.slider_value("light", "unavailable", lamp) == -1
    assert cd.slider_value("light", "on", {"supported_color_modes": ["onoff"]}) is None
    tap = cd.slider_tap("light", "on", lamp, "0")
    assert tap is not None and (tap.service, tap.data) == ("light.turn_on", {"brightness_pct": 1})
    assert cd.slider_call("light.a", "off", lamp, "nl")[0][1]["label"] == "Helderheid"


def test_info() -> None:
    assert cd.info("light", {"brightness": 128}, "en", "°C") == "50 %"
    assert cd.info("cover", {"current_position": 40}, "nl", "°C") == "Positie 40 %"
    assert cd.info("fan", {"percentage": 33}, "en", "°C") == "Speed 33 %"
    assert cd.info("fan", {"percentage": 33, "preset_mode": "eco"}, "nl", "°C") == "Snelheid 33 % · eco"
    assert cd.info("fan", {"preset_mode": "eco"}, "en", "°C") == "eco"
    assert cd.info("climate", {"temperature": 21, "current_temperature": 19.5}, "en", "°C") == (
        "19.5 °C -> Target 21.0 °C"
    )
    assert cd.info("climate", {"temperature": True}, "en", "°C") == ""
    assert cd.info("climate", {"temperature": 21}, "nl", "°C") == "Doel 21.0 °C"
    assert cd.info("media_player", {"media_title": "Song", "media_artist": "Band"}, "en", "") == "Band - Song"
    assert cd.info("media_player", {"media_title": "Song"}, "en", "") == "Song"
    assert cd.info("sensor", {}, "en", "") == ""


def test_show_and_update_calls() -> None:
    items = cd.buttons("light", "on", {})
    calls = cd.show_calls("light.a", "Lamp", "x", 1, "On", "50 %", items, "nl")
    assert calls[0] == (
        "details_show",
        {"key": "light.a", "title": "Lamp", "icon": "x", "color": 1, "state": "On", "info": "50 %"},
    )
    assert calls[1][1] == {
        "key": "light.a",
        "index": 1,
        "icon": icon_char("mdi:power"),
        "label": "Aan/uit",
        "active": True,
    }
    update = cd.update_calls("light.a", "x", 1, "Off", "", items, "xx")
    assert update[0][0] == "details_update"
    assert update[1][1]["label"] == "On/off"
    assert len(update) == 4


@pytest.fixture
def custom_device(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="0.1.0")
    assert device is not None
    return device


def _event(hass: HomeAssistant, device_id: str, **data: Any) -> None:
    hass.bus.async_fire(cf.CUSTOM_EVENT, {"device_id": device_id, "device_name": PREFIX, "api_version": "1", **data})


async def test_details_on_the_panel(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in ACTIONS}
    turn_on = async_mock_service(hass, "light", "turn_on")
    hass.states.async_set(
        "light.plafond", "on", {"brightness": 255, "supported_color_modes": ["brightness"], "friendly_name": "Plafond"}
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    # A long press on the light opens its details page
    _event(hass, custom_device.id, type="tap", page="1", slot="1", action="long")
    await hass.async_block_till_done()
    shown = calls["details_show"][-1].data
    assert shown["key"] == "light.plafond"
    assert shown["title"] == "Plafond"
    assert shown["info"] == "100 %"
    assert len(calls["details_button"]) == 3
    # Its state changes while the page is open
    hass.states.async_set("light.plafond", "off", {"supported_color_modes": ["brightness"]})
    await hass.async_block_till_done()
    assert calls["details_update"][-1].data["state"] == "off"
    # Buttons
    _event(hass, custom_device.id, type="detail", key="light.plafond", index="3", action="short")
    _event(hass, custom_device.id, type="detail", key="light.plafond", index="9", action="short")
    _event(hass, custom_device.id, type="detail", key="light.plafond", index="x", action="short")
    _event(hass, custom_device.id, type="detail", key="light.gone", index="1", action="short")
    await hass.async_block_till_done()
    assert len(turn_on) == 1
    assert turn_on[0].data == {"entity_id": "light.plafond", "brightness_step_pct": 10}
    # Leaving the page stops following the entity
    _event(hass, custom_device.id, type="page", page="1")
    await hass.async_block_till_done()
    updates = len(calls["details_update"])
    hass.states.async_set("light.plafond", "on", {"supported_color_modes": ["brightness"]})
    await hass.async_block_till_done()
    assert len(calls["details_update"]) == updates
    await config_entry.runtime_data._update_details()  # nothing shown: nothing sent
    assert len(calls["details_update"]) == updates


async def test_details_button_fails(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    for a in ACTIONS:
        async_mock_service(hass, "esphome", f"{PREFIX}_{a}")
    hass.states.async_set("cover.rolluik", "open", {"supported_features": 15})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    _event(hass, custom_device.id, type="detail", key="cover.rolluik", index="2", action="short")
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data
    assert any(item["kind"] == "action_failed" for item in coordinator.log)
    await coordinator._show_details("cover.rolluik", "home", "", "")
    await hass.config_entries.async_unload(config_entry.entry_id)


async def test_fan_slider_on_the_panel(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(custom_coordinator, "SLIDER_CHECK_S", 0)
    order: list[str] = []
    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in (*ACTIONS, "details_slider")}
    set_percentage = async_mock_service(hass, "fan", "set_percentage")

    @callback
    def _called(event: Event) -> None:
        order.append(event.data["service"].removeprefix(f"{PREFIX}_"))

    hass.bus.async_listen("call_service", _called)
    hass.states.async_set("fan.bad", "on", {"supported_features": 1, "percentage": 33})
    hass.states.async_set("switch.pomp", "on")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data
    order.clear()
    await coordinator._show_details("fan.bad", "home", "", "")
    await hass.async_block_till_done()
    assert order == ["details_show", "details_button", "details_slider"]
    slider = calls["details_slider"]
    assert slider[-1].data == {"key": "fan.bad", "label": "Speed", "value": 33}
    # The fan rounds 35 to the 33 it had: no change of state, but the panel must hear it
    _event(hass, custom_device.id, type="detail", key="fan.bad", index="0", action="set", value="35")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert set_percentage[-1].data == {"entity_id": "fan.bad", "percentage": 35}
    assert [call.data["value"] for call in slider] == [33, 33]
    hass.states.async_set("fan.bad", "off", {"supported_features": 1, "percentage": 0})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert slider[-1].data["value"] == 0
    # Another entity has no slider, and a late check does not bring it back
    await coordinator._show_details("switch.pomp", "home", "", "")
    sent = len(slider)
    await coordinator._check_slider("fan.bad")
    assert len(slider) == sent
    await hass.config_entries.async_unload(config_entry.entry_id)


async def _held(hass: HomeAssistant, device_id: str, action: str, button: str = "left") -> None:
    _event(hass, device_id, type="hw_button", button=button, action=action)
    await hass.async_block_till_done()


async def test_hold_opens_the_lamp(
    hass: HomeAssistant, config_entry: MockConfigEntry, custom_device: dr.DeviceEntry, hass_storage_profiles: Any
) -> None:
    """Holding a hardware button opens its lamp's page, where the two buttons dim it (ADR 0046)."""
    profile = hass_storage_profiles["nspanel_easy.profiles"]["data"]["profiles"]["p1"]
    profile["settings"]["hardware"] = {
        "left": {"entity": "light.a"},
        "right": {"entity": "light.a", "hold_select": "custom", "hold_action": []},
    }
    calls = {
        a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in (*ACTIONS, "details_slider", "details_dim")
    }
    turn_on = async_mock_service(hass, "light", "turn_on")
    lamp = {"supported_color_modes": ["brightness"]}
    hass.states.async_set("light.a", "on", {**lamp, "brightness": 128})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    opened, dims = calls["details_show"], calls["details_dim"]

    # It opens while the button is held; the long press on the release does not open it again
    await _held(hass, custom_device.id, "hold")
    assert [call.data["key"] for call in opened] == ["light.a"]
    slider = calls["details_slider"]
    assert (slider[-1].data["value"], dims[-1].data) == (50, {"key": "light.a", "idle_s": 10})
    assert opened[-1].data["info"] == ""  # the slider runs ahead of Home Assistant
    await _held(hass, custom_device.id, "long")
    assert len(opened) == 1
    # The panel dims, and the page follows the lamp
    _event(hass, custom_device.id, type="detail", key="light.a", index="0", action="set", value="45")
    await hass.async_block_till_done()
    assert turn_on[-1].data == {"entity_id": "light.a", "brightness_pct": 45}
    hass.states.async_set("light.a", "off", lamp)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert slider[-1].data["value"] == 0 and len(dims) == 1
    # A long press without a hold, as older firmware sends it, still opens the page
    await _held(hass, custom_device.id, "long")
    assert len(opened) == 2 and dims[-1].data["idle_s"] == 0

    # Not with own actions, or when the lamp cannot dim
    await _held(hass, custom_device.id, "hold", "right")
    hass.states.async_set("light.a", "on", {"supported_color_modes": ["onoff"]})
    await _held(hass, custom_device.id, "hold")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(opened) == len(dims) == 2
    await hass.config_entries.async_unload(config_entry.entry_id)

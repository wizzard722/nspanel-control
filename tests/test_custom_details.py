"""Tests of the details page of the custom firmware (its ADR 0028)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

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
        ("fan", "off", {}, ["fan.toggle", "fan.decrease_speed", "fan.increase_speed"]),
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


def test_info() -> None:
    assert cd.info("light", {"brightness": 128}, "en", "°C") == "50 %"
    assert cd.info("cover", {"current_position": 40}, "nl", "°C") == "Positie 40 %"
    assert cd.info("fan", {"percentage": 33}, "en", "°C") == "Speed 33 %"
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

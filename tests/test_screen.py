"""Tests of the screensaver, wake-up sensors, notification icon and home page display options."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nspanel_easy import screen
from custom_components.nspanel_easy.blueprint_import import convert, not_taken
from custom_components.nspanel_easy.const import ESPHOME_EVENT
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

from .conftest import PREFIX


def _by_id(calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    return {d["id"]: d.get("val", d.get("color", d.get("txt_list", d))) for _a, d in calls}


def test_defaults() -> None:
    calls = screen.boot_calls({}, True, lambda e: e)
    values = _by_id(calls)
    assert values["screensaver_display_time"] == 0 and values["screensaver_time_font"] == 6
    assert values["screensaver_bco"] == [0, 0, 0] and values["screensaver_pco"] == [64, 64, 64]
    assert values["notification_icon_color_normal"] == [200, 204, 200]
    assert values["notification_icon_color_unread"] == [248, 0, 0]
    assert values["bt_notific"]["icon"] == icon_char("mdi:email") and values["bt_notific"]["visible"] is False
    assert values["chip_font"] == 7 and values["chip_calendar_lead"] == 0 and values["unavailable_behavior"] == 1
    assert values["outdoor_temp_font"] == 4 and values["home_values_hide_zero"] == 0
    assert values["embedded_indoor_temperature"] == 1 and values["home_simple_names"] == []


def test_own_settings() -> None:
    settings = {
        "screensaver": {"show_time": True, "time_font": "12", "time_color": [1, 2, 3], "background": "bad"},
        "notification": {"icon": "mdi:bell", "color_read": [9, 9, 9]},
        "chip_font": 8,
        "chip_calendar_lead": 90,
        "unavailable_behavior": 5,
        "outdoor_temp_font": "x",
        "values_hide_zero": True,
        "home_buttons": [{"entity": "light.a"}, {"entity": "light.b", "name": "Lamp"}, {}],
    }
    values = _by_id(screen.boot_calls(settings, False, lambda e: f"Name of {e}"))
    assert values["screensaver_display_time"] == 1 and values["screensaver_time_font"] == 12
    assert values["screensaver_pco"] == [1, 2, 3] and values["screensaver_bco"] == [0, 0, 0]
    assert values["bt_notific"]["icon"] == icon_char("mdi:bell") and values["bt_notific"]["icon_color"] == [9, 9, 9]
    assert values["chip_font"] == 8 and values["chip_calendar_lead"] == 90 and values["unavailable_behavior"] == 1
    assert values["outdoor_temp_font"] == 4 and values["home_values_hide_zero"] == 1
    assert values["embedded_indoor_temperature"] == 0
    assert values["home_simple_names"] == ["Name of light.a", "Lamp", ""]

    assert screen.wake_up_bindings({"wake_up_sensors": "binary_sensor.door"}) == [
        {"entity": "binary_sensor.door", "page": "wakeup", "component": "sensor01"}
    ]
    assert screen.wake_up_sensors({"wake_up_sensors": ["binary_sensor.a", "bad", None]}) == ["binary_sensor.a"]


def test_schema() -> None:
    ok = SETTINGS_SCHEMA(
        {
            "screensaver": {"show_time": True, "time_font": "11", "time_color": [1, 2, 3]},
            "wake_up_sensors": ["binary_sensor.door"],
            "notification": {"icon": "mdi:bell", "color_unread": [255, 0, 0]},
            "chip_font": "8",
            "chip_calendar_lead": 30,
            "unavailable_behavior": 2,
            "outdoor_temp_font": 0,
            "values_hide_zero": False,
        }
    )
    assert ok["screensaver"]["time_font"] == 11 and ok["chip_font"] == 8
    for bad in (
        {"screensaver": {"time_font": 7}},
        {"screensaver": {"time_color": [1, 2]}},
        {"notification": {"color_read": [1, 2, 300]}},
        {"chip_font": 9},
        {"unavailable_behavior": 3},
        {"wake_up_sensors": ["bad"]},
    ):
        with pytest.raises(vol.Invalid):
            SETTINGS_SCHEMA(bad)


def test_import() -> None:
    inputs = {
        "screensaver_display_time": True,
        "screensaver_display_time_font_size": "11",
        "screensaver_display_time_font_color": [10, 10, 10],
        "screensaver_background_color": [0, 0, 1],
        "wake_up_sensors": ["binary_sensor.motion", "bad"],
        "home_button04_icon": "mdi:bell",
        "home_button04_icon_color01": [1, 1, 1],
        "home_button04_icon_color02": [2, 2, 2],
        "chip_font_size": "8",
        "chip_calendar_lead": {"days": 1, "hours": 2, "minutes": 3},
        "unavailable_behavior": "2",
        "home_outdoor_temp_font": "5",
        "value_hide_when_zero": True,
    }
    settings = convert(inputs)
    assert settings["screensaver"] == {
        "show_time": True,
        "time_font": 11,
        "time_color": [10, 10, 10],
        "background": [0, 0, 1],
    }
    assert settings["wake_up_sensors"] == ["binary_sensor.motion"]
    assert settings["notification"] == {"icon": "mdi:bell", "color_read": [1, 1, 1], "color_unread": [2, 2, 2]}
    assert settings["chip_font"] == 8 and settings["chip_calendar_lead"] == 1563
    assert settings["unavailable_behavior"] == 2 and settings["outdoor_temp_font"] == 5
    assert settings["values_hide_zero"] is True
    assert not_taken(inputs) == []
    assert "screensaver" not in convert({"wake_up_sensors": "binary_sensor.x", "chip_calendar_lead": {"days": "x"}})
    assert convert({"wake_up_sensors": "binary_sensor.x"})["wake_up_sensors"] == ["binary_sensor.x"]
    assert "chip_calendar_lead" not in convert({"chip_calendar_lead": {"days": "x"}})


async def test_boot_sends_screen_settings(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    er.async_get(hass).async_get_or_create(
        "sensor", "esphome", "t", device_id=panel_device.id, suggested_object_id="nspanel_test_temperature"
    )
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            "overrides": {
                "wake_up_sensors": ["binary_sensor.door"],
                "indoor_temp_entity": "sensor.nspanel_test_temperature",
            }
        },
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    hass.bus.async_fire(
        ESPHOME_EVENT,
        {"device_id": panel_device.id, "device_name": PREFIX, "api_version": "4.0", "type": "boot", "step": "setup"},
    )
    await hass.async_block_till_done()
    vals = {c.data["id"]: c.data["val"] for c in esphome_calls["component_val"]}
    assert vals["embedded_indoor_temperature"] == 1 and vals["screensaver_display_time"] == 0
    subs = [c.data for c in esphome_calls["api_subscribe"] if c.data["page"] == "wakeup"]
    assert subs and subs[0]["entity"] == "binary_sensor.door" and subs[0]["component"] == "sensor01"
    assert await hass.config_entries.async_unload(config_entry.entry_id)

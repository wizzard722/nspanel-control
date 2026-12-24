"""Tests of the utilities page."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nspanel_easy import utilities as ut
from custom_components.nspanel_easy.blueprint_import import convert, not_taken
from custom_components.nspanel_easy.const import ESPHOME_EVENT
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

from .conftest import PREFIX

SETTINGS: dict[str, Any] = {
    "utilities": {
        "enabled": True,
        "title": 'My "energy"',
        "cursor_width": 4,
        "groups": {
            "grid": {"value1": "sensor.grid", "value2": "sensor.missing"},
            "group01": {
                "label": "Solar",
                "icon": "mdi:solar-power",
                "value1": "sensor.solar",
                "line_ref": "sensor.solar",
            },
            "home": {"label": "", "line_ref": "sensor.flow", "line_inverted": True, "value2": "sensor.home"},
        },
    }
}


def _commands(calls: list[tuple[str, dict[str, Any]]]) -> list[str]:
    return [c for a, d in calls if a == "component_text_list" for c in d["txt_list"]]


def test_defaults_and_boot() -> None:
    config = ut.utilities({})
    assert config["enabled"] is False and config["title"] == "Utilities Dashboard"
    assert config["groups"]["grid"]["label"] == "Grid" and config["groups"]["group01"] == {"color": [192, 192, 192]}
    assert ut.enabled({"home_icons": {"utilities": True}})
    assert ut.boot_call({})[1] == {
        "page": "home",
        "id": "bt_utilities",
        "icon": icon_char("mdi:gauge"),
        "icon_color": [200, 204, 200],
        "visible": False,
    }
    assert ut.rgb565([255, 255, 255]) == 65535 and ut.rgb565("x") == ut.rgb565([192, 192, 192])
    assert ut.entities(SETTINGS) == ["sensor.grid", "sensor.missing", "sensor.solar", "sensor.home", "sensor.flow"]


async def test_page_calls(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.grid", "1.5", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.solar", "-2", {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.flow", "3")
    hass.states.async_set("sensor.home", "unavailable")
    calls = ut.page_calls(hass, SETTINGS)
    commands = _commands(calls)
    assert 'title.txt="My \\"energy\\""' in commands and f'title_icon.txt="{icon_char("mdi:gauge")}"' in commands
    refresh = {d["group_id"]: d for a, d in calls if a == "utilities_group_refresh"}
    assert refresh["grid"] == {
        "group_id": "grid",
        "value1": "1.5 kW",
        "value2": "",
        "direction": 0,
        "constructor": True,
    }
    assert refresh["group01"]["value1"] == "-2 kW" and refresh["group01"]["direction"] == -3
    assert refresh["home"]["value2"] == "" and refresh["home"]["direction"] == -3
    assert 'grid_label.txt="Grid"' in commands and "vis gridb,1" in commands and "vis grid_line,1" not in commands
    assert "home_label.txt" not in " ".join(commands) and "group01_line.wid=4" in commands
    assert any(a == "icon" and d["id"] == "group01_icon" for a, d in calls)
    assert "group02" not in refresh and "vis group02_line,1" not in commands

    # A change refreshes only the groups that use the entity, without the constructor.
    # As the blueprint: a line reference change alone does not resend values (the direction goes with them).
    assert ut.page_calls(hass, SETTINGS, constructor=False, changed="sensor.flow") == []
    calls = ut.page_calls(hass, SETTINGS, constructor=False, changed="sensor.solar")
    assert [d["value1"] for _a, d in calls] == ["-2 kW"]
    hass.states.async_set("sensor.flow", "x")
    assert ut.page_calls(hass, SETTINGS)[1:] != []


def test_schema_and_import() -> None:
    assert SETTINGS_SCHEMA(SETTINGS)["utilities"]["cursor_width"] == 4
    with pytest.raises(vol.Invalid):
        SETTINGS_SCHEMA({"utilities": {"groups": {"group09": {}}}})
    inputs = {
        "utilities_enabled": True,
        "home_button08_icon": "mdi:flash",
        "home_button08_icon_color": [1, 2, 3],
        "utilities_page_cursor_width": 6,
        "utilities_page01_label": "Energie",
        "utilities_page01_icon": "mdi:gauge",
        "utilities_page01_grid_label": "Net",
        "utilities_page01_grid_value1": "sensor.grid",
        "utilities_page01_grid_color": [9, 9, 9],
        "utilities_page01_home_label": "",
        "utilities_page01_main_line_reference": "sensor.flow",
        "utilities_page01_main_line_inverted": True,
        "utilities_page01_group01_icon": [],
        "utilities_page01_group01_value2": ["sensor.solar"],
        "utilities_page01_group01_line_inverted": False,
    }
    settings = convert(inputs)
    assert settings["utilities"] == {
        "enabled": True,
        "title": "Energie",
        "icon": "mdi:gauge",
        "home_icon": "mdi:flash",
        "home_icon_color": [1, 2, 3],
        "cursor_width": 6,
        "groups": {
            "grid": {"label": "Net", "value1": "sensor.grid", "color": [9, 9, 9]},
            "group01": {"value2": "sensor.solar"},
            "home": {"label": "", "line_ref": "sensor.flow", "line_inverted": True},
        },
    }
    assert not_taken(inputs) == []
    assert "utilities" not in convert({})


async def test_utilities_flow(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.config_entries.async_update_entry(config_entry, options={"overrides": SETTINGS})
    hass.states.async_set("sensor.grid", "1")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    def event(**data: Any) -> None:
        hass.bus.async_fire(
            ESPHOME_EVENT, {"device_id": panel_device.id, "device_name": PREFIX, "api_version": "4.0", **data}
        )

    event(type="boot", step="setup")
    await hass.async_block_till_done()
    assert next(c.data for c in esphome_calls["icon"] if c.data["id"] == "bt_utilities")["visible"] is True
    event(type="page_changed", page="utilities")
    await hass.async_block_till_done()
    assert len(esphome_calls["utilities_group_refresh"]) == 3
    hass.states.async_set("sensor.grid", "2")
    await hass.async_block_till_done()
    assert esphome_calls["utilities_group_refresh"][-1].data["value1"] == "2"
    assert esphome_calls["utilities_group_refresh"][-1].data["constructor"] is False
    event(type="page_changed", page="home")
    await hass.async_block_till_done()
    count = len(esphome_calls["utilities_group_refresh"])
    hass.states.async_set("sensor.grid", "3")
    await hass.async_block_till_done()
    assert len(esphome_calls["utilities_group_refresh"]) == count
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_utilities_without_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    hass.bus.async_fire(
        ESPHOME_EVENT,
        {
            "device_id": panel_device.id,
            "device_name": PREFIX,
            "api_version": "4.0",
            "type": "page_changed",
            "page": "utilities",
        },
    )
    await hass.async_block_till_done()
    assert esphome_calls["utilities_group_refresh"] == []
    assert await hass.config_entries.async_unload(config_entry.entry_id)

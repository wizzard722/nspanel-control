"""Tests of the own actions of buttons and of the newly editable settings."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import actions as act
from custom_components.nspanel_easy.blueprint_import import convert, not_taken
from custom_components.nspanel_easy.const import ESPHOME_EVENT
from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

from .conftest import PREFIX

NOTIFY = [{"action": "notify.test", "data": {"message": "{{ nspanel_event.component }}"}}]


def test_validate() -> None:
    assert act.validate(None) == [] and act.validate([]) == []
    assert act.validate(NOTIFY[0]) == NOTIFY
    with pytest.raises(vol.Invalid):
        act.validate([{"nonsense": 1}])
    assert act.has_actions(NOTIFY) and not act.has_actions("x")


async def test_run(hass: HomeAssistant) -> None:
    calls = async_mock_service(hass, "notify", "test")
    assert await act.async_run(hass, None, "x", {}) is None
    assert await act.async_run(hass, NOTIFY, "x", {"component": "hw_bt_left"}) is None
    await hass.async_block_till_done()
    assert calls[0].data["message"] == "hw_bt_left"
    assert await act.async_run(hass, [{"nonsense": 1}], "x", {})


def test_schema() -> None:
    ok = SETTINGS_SCHEMA(
        {
            "button_pages": [
                {"label": "A", "buttons": [{"entity": "light.a", "action": NOTIFY, "icon_color": [1, 2, 3]}]}
            ],
            "home_buttons": [{}, {"entity": "light.b", "confirm": True}],
            "hardware": {
                "left": {"entity": "light.c", "hold_select": "custom", "hold_action": NOTIFY, "label_type": "Icon"},
                "bars_pages": ["home"],
                "relay1_icon_color": None,
            },
            "climate_buttons": [{}, {"entity": "fan.a", "hold_action": NOTIFY}],
            "date_color": [1, 1, 1],
            "temperature_unit": "°F",
            "decimal_separator": ",",
            "housing_color": "white",
            "button_icon_size": 10,
            "entities_icon": "mdi:list-box",
        }
    )
    assert ok["hardware"]["left"]["hold_action"] == NOTIFY
    for bad in (
        {"hardware": {"left": {"hold_select": "x"}}},
        {"button_pages": [{"buttons": [{"entity": "light.a", "action": [{"nonsense": 1}]}]}]},
        {"decimal_separator": ".."},
        {"housing_color": "red"},
        {"home_buttons": [{}] * 8},
    ):
        with pytest.raises(vol.Invalid):
            SETTINGS_SCHEMA(bad)


def test_import() -> None:
    inputs = {
        "left_button_entity": "light.a",
        "left_button_hold_select": "Custom Action",
        "left_button_hold_custom_action": NOTIFY,
        "left_button_double_click_custom_action": NOTIFY,
        "right_button_click_custom_action": NOTIFY,
        "right_button_hold_select": "Default",
        "entity01": "light.b",
        "entity01_custom_action": NOTIFY,
        "entity02": "light.c",
        "entity02_custom_action": [],
        "climate_button08": "fan.a",
        "climate_button08_hold_custom_action": NOTIFY,
    }
    settings = convert(inputs)
    left, right = settings["hardware"]["left"], settings["hardware"]["right"]
    assert left["hold_select"] == "custom" and left["hold_action"] == NOTIFY and left["double_click_action"] == NOTIFY
    assert right == {"click_action": NOTIFY}
    assert settings["button_pages"][0]["buttons"] == [{"entity": "light.b", "action": NOTIFY}, {"entity": "light.c"}]
    assert settings["climate_buttons"] == [{"entity": "fan.a", "hold_action": NOTIFY}]
    assert not_taken(inputs) == []


async def test_clicks(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            "overrides": {
                "button_pages": [
                    {
                        "label": "A",
                        "buttons": [
                            {"entity": "light.a", "action": NOTIFY},
                            {"entity": "light.a", "hold_action": NOTIFY},
                        ],
                    }
                ],
                "hardware": {
                    "left": {"hold_select": "custom", "hold_action": NOTIFY, "double_click_action": NOTIFY},
                    "right": {"entity": "light.a", "click_action": NOTIFY, "hold_action": NOTIFY},
                },
                "climate_buttons": [{"entity": "fan.a", "hold_action": NOTIFY}],
            }
        },
    )
    hass.states.async_set("light.a", "on")
    hass.states.async_set("fan.a", "on")
    notes = async_mock_service(hass, "notify", "test")
    toggles = async_mock_service(hass, "light", "toggle")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    def click(page: str, component: str, command: str) -> None:
        base = {"device_id": panel_device.id, "device_name": PREFIX, "api_version": "4.0", "type": "button_click"}
        hass.bus.async_fire(ESPHOME_EVENT, {**base, "page": page, "component": component, "command": command})

    click("buttonpage01", "button01", "short_click")
    await hass.async_block_till_done()
    assert [c.data["message"] for c in notes] == ["button01"] and len(toggles) == 1
    click("home", "hw_bt_left", "long_click")
    click("home", "hw_bt_left", "double_click")
    click("home", "hw_bt_left", "short_click")  # no entity, no click action: nothing
    click("climate", "button08", "long_click")
    await hass.async_block_till_done()
    assert [c.data["message"] for c in notes][1:] == ["hw_bt_left", "hw_bt_left", "button08"]
    click("home", "hw_bt_right", "short_click")
    click("home", "hw_bt_right", "long_click")  # default hold: no own action
    click("buttonpage01", "button01", "double_click")
    click("home", "nothing", "short_click")
    await hass.async_block_till_done()
    assert len(notes) == 5 and len(toggles) == 2

    click("buttonpage01", "button02", "long_click")  # its own action instead of the details page
    await hass.async_block_till_done()
    assert [c.data["message"] for c in notes][5:] == ["button02"] and len(toggles) == 2

    # A failing action is recorded, not raised.
    hass.services.async_remove("notify", "test")
    click("home", "hw_bt_left", "double_click")
    await hass.async_block_till_done()
    assert config_entry.runtime_data.errors >= 1
    assert await hass.config_entries.async_unload(config_entry.entry_id)

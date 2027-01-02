"""Tests of the climate page buttons, the temperature calibration and the panel entity overrides."""

from __future__ import annotations

from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import climate_page as cl
from custom_components.nspanel_easy.blueprint_import import convert, not_taken
from custom_components.nspanel_easy.const import ESPHOME_EVENT
from custom_components.nspanel_easy.custom_screens import ring_climate
from custom_components.nspanel_easy.preview import panel_entities
from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

from .conftest import PREFIX

PANEL = {"temperature": "sensor.nspanel_temperature", "thermostat": "climate.nspanel_thermostat"}


def _event(hass: HomeAssistant, device_id: str, **data: Any) -> None:
    hass.bus.async_fire(ESPHOME_EVENT, {"device_id": device_id, "device_name": PREFIX, "api_version": "4.0", **data})


def test_climate_buttons() -> None:
    settings = {"climate_buttons": [{"entity": "fan.a", "icon": "mdi:fan", "icon_color": [1, 2, 3]}, {"entity": "x"}]}
    assert cl.climate_button_bindings(settings) == [
        {"entity": "fan.a", "page": "climate", "component": "button08", "icon": "mdi:fan", "icon_color_rgb": [1, 2, 3]}
    ]
    assert cl.find_climate_button(settings, "climate", "button08") == settings["climate_buttons"][0]
    assert cl.find_climate_button(settings, "home", "button08") is None
    assert cl.find_climate_button({"climate_buttons": [{}]}, "climate", "button09") is None


def test_calibration() -> None:
    assert cl.calibration_bindings({}, PANEL, True) == []
    assert cl.calibration_bindings({"temp_calibration_entity": "sensor.nspanel_temperature"}, PANEL, True) == []
    assert cl.calibration_bindings({"temp_calibration_entity": "sensor.room"}, PANEL, True) == [
        {"entity": "sensor.room", "attribute": "", "page": "calibration", "component": "temperature"}
    ]
    settings = {"temp_calibration_entity": "climate.room", "thermostat_use_temp_reference": True}
    assert cl.calibration_bindings(settings, PANEL, True) == [
        {
            "entity": "climate.room",
            "attribute": "current_temperature",
            "page": "calibration",
            "component": "thermostat",
        },
        {"entity": "climate.room", "page": "calibration", "component": "availability"},
    ]
    assert cl.calibration_bindings(settings, PANEL, False)[0]["component"] == "temperature"


async def test_panel_entity_overrides(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> None:
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "switch", "esphome", "r1", device_id=panel_device.id, suggested_object_id="nspanel_test_relay_1"
    )
    assert panel_entities(hass, panel_device.id)["relay1"] == "switch.nspanel_test_relay_1"
    own = panel_entities(
        hass, panel_device.id, {"relay1_entity": "switch.light", "relay2_entity": "", "thermostat_entity": "climate.t"}
    )
    assert own["relay1"] == "switch.light" and own["thermostat"] == "climate.t" and "relay2" not in own
    # Renamed: found by the unique ID, also when another entity took the name
    for domain, name in (("switch", "relay_1"), ("switch", "relay_2"), ("climate", "thermostat")):
        registry.async_get_or_create(
            domain, "esphome", f"AA:BB-{domain}-{name}", device_id=panel_device.id, suggested_object_id=f"my_{name[:5]}"
        )
    found = panel_entities(hass, panel_device.id)
    assert found == {"relay1": "switch.my_relay", "relay2": "switch.my_relay_2", "thermostat": "climate.my_therm"}


async def test_thermostat_gone_from_home_assistant(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> None:
    """Firmware 1.0.8 has no climate entity: the profile that names it still means the panel's own thermostat."""
    settings = {"climate_entity": "climate.panel_thermostat", "custom_thermostat_relay": 1}
    own = panel_entities(hass, panel_device.id, settings)
    assert own == {"thermostat": "climate.panel_thermostat"} and ring_climate(settings, own) == ""
    assert panel_entities(hass, panel_device.id, {**settings, "custom_thermostat_relay": 0}) == {}
    assert panel_entities(hass, panel_device.id, {**settings, "climate_entity": "climate.room"}) == {}
    hass.states.async_set("climate.panel_thermostat", "heat")  # another climate entity, of the house
    assert panel_entities(hass, panel_device.id, settings) == {}


def test_schema_and_import() -> None:
    ok = SETTINGS_SCHEMA(
        {
            "climate_buttons": [{"entity": "fan.a", "icon": "mdi:fan"}],
            "temp_calibration_entity": "sensor.room",
            "thermostat_use_temp_reference": True,
            "relay1_entity": "",
            "thermostat_entity": "climate.t",
        }
    )
    assert ok["climate_buttons"][0]["entity"] == "fan.a"
    with pytest.raises(vol.Invalid):
        SETTINGS_SCHEMA({"climate_buttons": [{"entity": "fan.a"}] * 3})

    inputs = {
        "climate_button08": [],
        "climate_button09": "fan.b",
        "climate_button09_icon": "mdi:fan",
        "climate_button09_icon_color": [1, 2, 3],
        "temp_calibration_reference": ["sensor.room"],
        "thermostat_use_temp_reference": True,
        "relay_1_entity": "switch.r1",
        "relay_2_entity": "",
        "thermostat_embedded_entity": "climate.t",
    }
    settings = convert(inputs)
    assert settings["climate_buttons"] == [{}, {"entity": "fan.b", "icon": "mdi:fan", "icon_color": [1, 2, 3]}]
    assert settings["temp_calibration_entity"] == "sensor.room" and settings["thermostat_use_temp_reference"] is True
    assert settings["relay1_entity"] == "switch.r1" and "relay2_entity" not in settings
    assert settings["thermostat_entity"] == "climate.t"
    assert not_taken(inputs) == []
    assert "climate_buttons" not in convert({"climate_button08": ""})


async def test_boot_and_click(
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
                "climate_buttons": [{"entity": "light.fan"}],
                "temp_calibration_entity": "sensor.room",
            }
        },
    )
    hass.states.async_set("light.fan", "off")
    toggles = async_mock_service(hass, "light", "toggle")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()
    subs = {(c.data["page"], c.data["component"]): c.data["entity"] for c in esphome_calls["api_subscribe"]}
    assert subs[("climate", "button08")] == "light.fan"
    assert subs[("calibration", "temperature")] == "sensor.room"
    _event(hass, panel_device.id, type="button_click", page="climate", component="button08", command="short_click")
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in toggles] == ["light.fan"]
    assert await hass.config_entries.async_unload(config_entry.entry_id)

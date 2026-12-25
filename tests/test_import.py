"""Tests of taking over blueprint automations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy.blueprint_import import _read_automations, convert, not_taken, summary
from custom_components.nspanel_easy.const import DOMAIN
from custom_components.nspanel_easy.preview import panel_entities
from custom_components.nspanel_easy.profiles import async_get_profile_store

BLUEPRINT = "edwardtfn/nspanel_easy_blueprint.yaml"


def test_convert() -> None:
    inputs = {
        "date_format": "%A, %d %B",
        "time_format": "%-I:%M %p",
        "compact_unit_display": True,
        "home_indoor_temp_visible": False,
        "home_outdoor_temp_visible": None,
        "weather_entity": "weather.home",
        "outdoortemp": ["sensor.outside"],
        "indoortemp": "sensor.panel_temperature",
        "date_label_color": [255, 0, 0],
        "time_label_color": [],
        "home_value01": "sensor.pressure",
        "home_value01_icon": "mdi:gauge",
        "home_value01_icon_color": [1, 2, 3],
        "home_value03": "sensor.humidity",
        "chip02": "light.hal",
        "chip02_inverted": True,
        "chip02_icon_color": "red",
        "button_page01_label": "Woonkamer",
        "entity01": "light.a",
        "entity01_name": "Plafond",
        "entity01_confirm": True,
        "entity01_state_entity": "binary_sensor.door",
        "entity02": "not an entity",
        "entity10": "cover.b",
        "button_page04_label": "",
    }
    settings = convert(inputs, own_temperature="sensor.panel_temperature")
    assert settings["date_format"] == "%A, %d %B" and settings["compact_unit_display"] is True
    assert settings["show_indoor_temp"] is False and "show_outdoor_temp" not in settings
    assert settings["outdoor_temp_entity"] == "sensor.outside"
    assert settings["indoor_temp_entity"] == ""
    assert settings["date_color"] == [255, 0, 0] and "time_color" not in settings
    assert settings["home_values"] == [
        {"entity": "sensor.pressure", "icon": "mdi:gauge", "icon_color": [1, 2, 3]},
        {"entity": "sensor.humidity"},
    ]
    assert settings["chips"] == [{"entity": "light.hal", "inverted": True}]
    assert settings["button_pages"] == [
        {
            "label": "Woonkamer",
            "buttons": [
                {"entity": "light.a", "name": "Plafond", "confirm": True, "state_entity": "binary_sensor.door"}
            ],
        },
        {"label": "", "buttons": [{"entity": "cover.b"}]},
    ]
    assert summary(settings) == {"values": 2, "chips": 1, "buttons": 2}
    assert not_taken({**inputs, "screensaver_time": True, "qrcode_label": "", "alarm_entity": "x"}) == [
        "alarm_entity",
        "screensaver_time",
    ]
    assert convert({"button_pages_icon_size": "7"})["button_icon_size"] == 7
    assert "button_icon_size" not in convert({"button_pages_icon_size": "x"})
    assert convert({"temperature_unit": "°F"})["temperature_unit"] == "°F"
    assert convert({"indoortemp": "sensor.x"})["indoor_temp_entity"] == "sensor.x"
    assert convert({})["button_pages"] == []
    assert convert({})["home_icons"] == {"utilities": False, "qrcode": False, "entities": False}


def test_convert_home_and_hardware() -> None:
    settings = convert(
        {
            "home_custom_button01": "light.fan",
            "home_custom_button01_icon": "mdi:fan",
            "home_custom_button01_confirm": True,
            "home_custom_button03": "light.desk",
            "custom_buttons_font_size": "10",
            "left_button_entity": "light.fan",
            "left_button_name": "Licht ventilator",
            "left_button_color": [255, 255, 255],
            "hw_button_bar_left_always_show": True,
            "right_button_entity": ["switch.desk"],
            "right_button_state_entity": "light.desk",
            "right_button_label_type": "Icon",
            "right_button_icon": "",
            "hw_buttons_bars_visible_pages": ["home", "buttonpage01,buttonpage02"],
            "hw_buttons_labels_pages": [],
            "hw_buttons_bar_color_on": [1, 2, 3],
            "relay_1_local_fallback": True,
            "relay01_icon": "mdi:fan",
            "relay02_icon_color": [0, 0, 255],
            "utilities_enabled": True,
            "qrcode_value": "WIFI:x",
            "entities_entity05": "light.a",
        }
    )
    assert settings["home_buttons"] == [
        {"entity": "light.fan", "icon": "mdi:fan", "confirm": True},
        {},
        {"entity": "light.desk"},
    ]
    assert settings["home_buttons_font"] == 10
    assert settings["hardware"] == {
        "left": {
            "entity": "light.fan",
            "name": "Licht ventilator",
            "color": [255, 255, 255],
            "bar_always_visible": True,
        },
        "right": {"entity": "switch.desk", "state_entity": "light.desk", "label_type": "Icon"},
        "bars_pages": ["home", "buttonpage01,buttonpage02"],
        "labels_pages": [],
        "bar_color_on": [1, 2, 3],
        "relay1_fallback": True,
        "relay1_icon": "mdi:fan",
        "relay2_icon_color": [0, 0, 255],
    }
    assert settings["home_icons"] == {"utilities": True, "qrcode": True, "entities": True}
    assert "home_buttons_font" not in convert({"custom_buttons_font_size": "x"})


def test_convert_entity_pages_and_qrcode() -> None:
    settings = convert(
        {
            "entity_page01_label": "Energie",
            "entities_entity01": "sensor.power",
            "entities_entity01_name": "Vermogen",
            "entities_entity03": "sensor.gas",
            "entities_entity03_icon": "mdi:fire",
            "entities_entity10": "sensor.water",
            "entitypages_value_alignment": "1",
            "entitypages_show_entities_icons": False,
            "home_button06_icon": "mdi:list-box",
            "home_button06_icon_color": [1, 2, 3],
            "qrcode_label": "Wifi",
            "qrcode_value": "WIFI:S:x;;",
            "qrcode_entity": "input_text.qr",
            "home_button05_icon": "mdi:wifi",
            "home_button05_icon_color": [4, 5, 6],
        }
    )
    assert settings["entity_pages"] == [
        {
            "label": "Energie",
            "entities": [
                {"entity": "sensor.power", "name": "Vermogen"},
                {},
                {"entity": "sensor.gas", "icon": "mdi:fire"},
            ],
        },
        {"label": "", "entities": [{}, {"entity": "sensor.water"}]},
    ]
    assert settings["entity_pages_alignment"] == 1 and settings["entity_pages_show_icons"] is False
    assert settings["entities_icon"] == "mdi:list-box" and settings["entities_icon_color"] == [1, 2, 3]
    assert settings["qrcode"] == {
        "title": "Wifi",
        "value": "WIFI:S:x;;",
        "icon": "mdi:wifi",
        "entity": "input_text.qr",
        "icon_color": [4, 5, 6],
    }
    assert convert({})["entity_pages"] == [] and convert({})["qrcode"] == {}
    assert "entity_pages_alignment" not in convert({"entitypages_value_alignment": "x"})


def test_convert_climate_and_globals() -> None:
    settings = convert(
        {
            "climate": ["climate.living"],
            "climate_chip_visibility": "always",
            "climate_page_button_font_size": "9",
            "button_back_font_size": "7",
            "decimal_separator": ",",
            "button_tap_behavior": "details_when_adjustable",
        }
    )
    assert settings["climate_entity"] == "climate.living" and settings["climate_chip_visibility"] == "always"
    assert settings["climate_button_font"] == 9 and settings["button_back_font"] == 7
    assert settings["decimal_separator"] == "," and settings["button_tap_behavior"] == "details_when_adjustable"
    assert "climate_entity" not in convert({"climate_chip_visibility": "x", "button_tap_behavior": "x"})


def test_read_automations(tmp_path: Path) -> None:
    assert _read_automations(str(tmp_path)) == []
    (tmp_path / "automations.yaml").write_text("key: value\n")
    assert _read_automations(str(tmp_path)) == []
    (tmp_path / "automations.yaml").write_text("- alias: x\n  value: !secret nope\n")
    assert _read_automations(str(tmp_path)) == []
    (tmp_path / "automations.yaml").write_text("- alias: x\n- 5\n")
    assert _read_automations(str(tmp_path)) == [{"alias": "x"}]


async def test_import(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    tmp_path: Path,
) -> None:
    registry = er.async_get(hass)
    temp = registry.async_get_or_create(
        "sensor", "esphome", "temp", device_id=panel_device.id, suggested_object_id="nspanel_test_temperature"
    )
    registry.async_get_or_create(
        "switch", "esphome", "relay1", device_id=panel_device.id, suggested_object_id="nspanel_test_relay_1"
    )
    registry.async_get_or_create("sensor", "other", "x", device_id=panel_device.id, suggested_object_id="x_temperature")
    assert panel_entities(hass, panel_device.id) == {
        "temperature": temp.entity_id,
        "relay1": "switch.nspanel_test_relay_1",
    }
    assert panel_entities(hass, None) == {}
    auto = registry.async_get_or_create("automation", "automation", "a1", suggested_object_id="werkkamer")
    hass.states.async_set(auto.entity_id, "on")
    turn_off = async_mock_service(hass, "automation", "turn_off")

    hass.config.config_dir = str(tmp_path)
    (tmp_path / "automations.yaml").write_text(
        f"""
- id: a1
  alias: NSPanel Werkkamer
  use_blueprint:
    path: {BLUEPRINT}
    input:
      nspanel_name: {panel_device.id}
      indoortemp: {temp.entity_id}
      home_value01: sensor.pressure
      button_page01_label: Werkkamer
      entity01: light.bureau
      alarm_entity: alarm_control_panel.huis
- id: a2
  alias: Old panel
  use_blueprint:
    path: {BLUEPRINT}
    input:
      nspanel_name: gone
      home_value01: sensor.pressure
      button_page01_label: Werkkamer
      entity01: light.bureau
      alarm_entity: alarm_control_panel.huis
- id: a3
  alias: Zolder
  use_blueprint:
    path: {BLUEPRINT}
    input: 5
- id: a4
  alias: Something else
  use_blueprint:
    path: other/thing.yaml
    input: {{}}
- alias: Plain
  triggers: []
"""
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def call(**data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(data)
        return await client.receive_json()

    found = (await call(type=f"{DOMAIN}/import/blueprints"))["result"]["automations"]
    assert [a["name"] for a in found] == ["NSPanel Werkkamer", "Old panel"]
    werkkamer = found[0]
    assert werkkamer["entity_id"] == auto.entity_id and werkkamer["enabled"] is True
    assert werkkamer["panel"] == "NSPanel Test" and werkkamer["entry_id"] == config_entry.entry_id
    assert werkkamer["summary"] == {"values": 1, "chips": 0, "buttons": 1}
    assert werkkamer["not_taken"] == ["alarm_entity"]
    assert "inputs" not in werkkamer
    assert found[1]["panel"] is None and found[1]["entity_id"] is None

    msg = await call(type=f"{DOMAIN}/import/blueprints/apply", automation_ids=["nope"])
    assert msg["error"]["code"] == "not_found"

    before = len(esphome_calls["component_val"])
    msg = await call(type=f"{DOMAIN}/import/blueprints/apply", automation_ids=["a1", "a2"], disable=True)
    result = msg["result"]
    assert len(result["profiles"]) == 1  # the same settings: one profile
    profile = result["profiles"][0]
    assert profile["name"] == "NSPanel Werkkamer (+1)"
    assert profile["automations"] == ["a1", "a2"] and profile["panels"] == [config_entry.entry_id]
    assert result["disabled"] == [auto.entity_id]
    assert turn_off[0].data["entity_id"] == [auto.entity_id]
    assert config_entry.data["profile_id"] == profile["profile_id"]
    assert config_entry.options["overrides"] == {}
    assert len(esphome_calls["component_val"]) == before + 1
    profiles = {p["profile_id"]: p for p in (await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]}
    settings = profiles[profile["profile_id"]]["settings"]
    assert settings["home_values"] == [{"entity": "sensor.pressure"}]
    assert settings["indoor_temp_entity"] == ""
    stored = (await async_get_profile_store(hass)).profiles[profile["profile_id"]]["blueprint"]
    assert stored["automations"]["a1"]["inputs"]["alarm_entity"] == "alarm_control_panel.huis"

    msg = await call(type=f"{DOMAIN}/import/blueprints/apply", automation_ids=["a2"], assign=False)
    assert msg["result"]["profiles"][0]["profile_id"] == profile["profile_id"]  # nothing changed: the same profile
    assert msg["result"]["disabled"] == []

    # Taking over again makes no second profile, unless the first one was changed (ADR 0052)
    found = (await call(type=f"{DOMAIN}/import/blueprints"))["result"]["automations"]
    assert [a["profile"] for a in found] == ["NSPanel Werkkamer (+1)"] * 2
    count = len((await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"])
    again = (await call(type=f"{DOMAIN}/import/blueprints/apply", automation_ids=["a1", "a2"]))["result"]["profiles"]
    assert (again[0]["profile_id"], again[0]["name"]) == (profile["profile_id"], "NSPanel Werkkamer (+1)")
    assert len((await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]) == count
    await call(type=f"{DOMAIN}/profiles/save", profile_id=profile["profile_id"], settings={"date_format": "%d"})
    again = (await call(type=f"{DOMAIN}/import/blueprints/apply", automation_ids=["a1", "a2"]))["result"]["profiles"]
    assert again[0]["name"] == "NSPanel Werkkamer (+1) (2)"
    unused = (await call(type=f"{DOMAIN}/profiles/unused"))["result"]["profiles"]
    changed = next(p for p in unused if p["profile_id"] == profile["profile_id"])
    assert changed["same_as"] is None  # the panel moved on, but this one has a setting of its own

    user = await hass_ws_client(hass, hass_read_only_access_token)
    await user.send_json_auto_id({"type": f"{DOMAIN}/profiles/unused"})
    assert (await user.receive_json())["error"]["code"] == "unauthorized"
    await user.send_json_auto_id({"type": f"{DOMAIN}/import/blueprints"})
    assert (await user.receive_json())["error"]["code"] == "unauthorized"

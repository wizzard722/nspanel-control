"""Tests of setup, the panel's events and the entities."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy.const import DOMAIN, ESPHOME_EVENT
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .conftest import PREFIX


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _event(hass: HomeAssistant, device_id: str, **data: Any) -> None:
    hass.bus.async_fire(ESPHOME_EVENT, {"device_id": device_id, "device_name": PREFIX, "api_version": "4.0", **data})


async def test_setup_marks_settings_stale(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    vals = esphome_calls["component_val"]
    assert vals[0].data == {"page": "mem", "id": "settings_stale", "val": 1}


async def test_setup_device_missing(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={"device_id": "missing", "profile_id": "p1"}, unique_id="missing")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_boot_sends_settings(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.states.async_set("weather.home", "sunny", {"temperature": 7.5})
    hass.states.async_set("light.plafond", "on", {"friendly_name": "Plafond"})
    await _setup(hass, config_entry)
    _event(hass, panel_device.id, type="boot", step="start")
    await hass.async_block_till_done()
    assert esphome_calls["component_text_list"][-1].data["txt_list"] == ["2026.12.0"]

    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()
    subs = esphome_calls["api_subscribe"]
    components = {c.data["component"] for c in subs}
    assert {"chip01", "button01", "button01:v", "weather", "outdoor_temp"} <= components
    end = esphome_calls["api_subscribe_end"][-1].data
    assert end["count"] == len(subs)
    setups = esphome_calls["buttons_setup"]
    assert setups[0].data["labels"] == ["Plafond", "rolluik"] or setups[0].data["page_label"] == "Woonkamer"
    ids = [c.data["id"] for c in esphome_calls["component_text_list"]]
    assert {"sun_coordinates", "date_format", "time_format", "units_separator"} <= set(ids)
    assert esphome_calls["component_val"][-1].data["id"] == "settings_end"
    assert esphome_calls["component_val"][-1].data["val"] == 256
    state = hass.states.get("sensor.nspanel_test_settings_last_sent")
    assert state is None  # disabled by default


async def test_other_panel_ignored(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    _event(hass, "other-device", type="boot", step="setup")
    await hass.async_block_till_done()
    assert esphome_calls["api_subscribe_end"] == []


async def test_icon_names_request(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    _event(hass, panel_device.id, type="icon_names_request", start=0, count=3)
    _event(hass, panel_device.id, type="icon_names_request", start="x", count=3)
    _event(hass, panel_device.id, type="icon_names_request", start=99999, count=3)
    await hass.async_block_till_done()
    calls = esphome_calls["api_subscribe_icon_names"]
    assert len(calls) == 1
    assert calls[0].data["total"] == 7447
    assert calls[0].data["names"].count(",") == 2


async def test_button_click(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    toggles = async_mock_service(hass, "light", "toggle")
    hass.states.async_set("light.plafond", "on")
    hass.states.async_set("cover.rolluik", "unavailable")
    await _setup(hass, config_entry)
    _event(hass, panel_device.id, type="button_click", page="buttonpage01", component="button01", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="buttonpage01", component="button02", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="buttonpage01", component="button03", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="buttonpage01", component="button01", command="long_click")
    await hass.async_block_till_done()
    assert len(toggles) == 1
    assert toggles[0].data["entity_id"] == "light.plafond"
    assert any(item["kind"] == "button" and "light.plafond" in item["detail"] for item in config_entry.runtime_data.log)


async def test_button_click_service_error(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    hass.states.async_set("light.plafond", "on")
    await _setup(hass, config_entry)

    async def _fail(call: ServiceCall) -> None:
        raise HomeAssistantError("boom")

    hass.services.async_register("light", "toggle", _fail)
    _event(hass, panel_device.id, type="button_click", page="buttonpage01", component="button01", command="short_click")
    await hass.async_block_till_done()
    assert "failed" in caplog.text
    assert config_entry.runtime_data.log[0]["kind"] == "action_failed"


async def test_action_failure_is_logged(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await _setup(hass, config_entry)  # no mocked esphome actions: every call fails
    _event(hass, panel_device.id, type="boot", step="start")
    await hass.async_block_till_done()
    assert "component_text_list failed" in caplog.text
    coordinator = config_entry.runtime_data
    assert coordinator.errors >= 1
    assert any(item["kind"] == "action_failed" and item["level"] == "error" for item in coordinator.log)


async def test_version_mismatch_creates_issue(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    hass.bus.async_fire(
        ESPHOME_EVENT,
        {"device_id": panel_device.id, "device_name": PREFIX, "api_version": "5.0", "type": "boot", "step": "setup"},
    )
    await hass.async_block_till_done()
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"version_{panel_device.id}") is not None
    assert esphome_calls["api_subscribe_end"] == []
    assert hass.states.get("sensor.nspanel_test_compatibility").state == "integration_outdated"
    assert config_entry.runtime_data.log[0] == {
        **config_entry.runtime_data.log[0],
        "kind": "compatibility",
        "detail": "integration_outdated",
        "level": "error",
    }

    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, f"version_{panel_device.id}") is None
    assert hass.states.get("sensor.nspanel_test_compatibility").state == "compatible"


async def test_profile_change_marks_stale(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    before = len(esphome_calls["component_val"])
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"time_format": "%H:%M"})
    await hass.async_block_till_done()
    assert len(esphome_calls["component_val"]) == before + 1
    other = await store.async_create("Ander")
    await store.async_update_settings(other, {"time_format": "%H:%M"})
    await hass.async_block_till_done()
    assert len(esphome_calls["component_val"]) == before + 1


async def test_entities_and_resync(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.nspanel_test_profile").state == "Woonruimtes"
    before = len(esphome_calls["component_val"])
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.nspanel_test_resend_settings"}, blocking=True
    )
    await hass.services.async_call(DOMAIN, "resync", {"config_entry_id": config_entry.entry_id}, blocking=True)
    assert len(esphome_calls["component_val"]) == before + 2


async def test_resync_errors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "resync", {"config_entry_id": "nope"}, blocking=True)
    other = MockConfigEntry(domain=DOMAIN, data={"device_id": "x"}, unique_id="x")
    other.add_to_hass(hass)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "resync", {"config_entry_id": other.entry_id}, blocking=True)
    coordinator = config_entry.runtime_data
    coordinator._prefix = None
    hass.states.async_set("sensor.nspanel_test_device_name", "unavailable")
    with pytest.raises(HomeAssistantError):
        await coordinator.async_resync()


async def test_availability(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await _setup(hass, config_entry)
    assert hass.states.get("sensor.nspanel_test_profile").state == "Woonruimtes"
    hass.states.async_set("sensor.nspanel_test_device_name", "unavailable")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.nspanel_test_profile").state == "unavailable"
    assert "offline" in caplog.text
    hass.states.async_set("sensor.nspanel_test_device_name", "unavailable", {"x": 1})
    await hass.async_block_till_done()
    hass.states.async_set("sensor.nspanel_test_device_name", PREFIX)
    await hass.async_block_till_done()
    assert "back online" in caplog.text
    assert [item["kind"] for item in list(config_entry.runtime_data.log)[:2]] == ["online", "offline"]


async def test_unload_and_remove_device(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    from custom_components.nspanel_easy import async_remove_config_entry_device

    await _setup(hass, config_entry)
    assert not await async_remove_config_entry_device(hass, config_entry, panel_device)
    other = dr.async_get(hass).async_get_or_create(config_entry_id=config_entry.entry_id, identifiers={(DOMAIN, "old")})
    assert await async_remove_config_entry_device(hass, config_entry, other)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_discovery_of_new_panel(hass: HomeAssistant, esphome_entry: MockConfigEntry) -> None:
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, DOMAIN, {})
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=esphome_entry.entry_id,
        identifiers={("esphome", "new")},
        name="Nieuw",
        model="NSPanel-Easy",
        sw_version="2026.12.0",
    )
    dr.async_get(hass).async_get_or_create(
        config_entry_id=esphome_entry.entry_id,
        identifiers={("esphome", "other")},
        name="Other",
        model="ESP32",
    )
    dr.async_get(hass).async_remove_device(device.id)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert len(flows) == 1
    assert flows[0]["context"]["unique_id"] == device.id


async def test_hardware_and_home_buttons(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """The boot sends what the firmware needs to be ready; the bars follow their entities; clicks act."""
    relay = er.async_get(hass).async_get_or_create(
        "switch", "esphome", "relay1", device_id=panel_device.id, suggested_object_id=f"{PREFIX}_relay_1"
    )
    overrides = {
        "home_buttons": [{"entity": "light.fan", "confirm": True}, {}, {"entity": "light.desk"}],
        "home_buttons_font": 10,
        "hardware": {
            "left": {"entity": relay.entity_id, "name": "Licht"},
            "right": {"entity": "light.desk", "state_entity": "light.lamp", "label_type": "Icon", "icon": "mdi:fan"},
            "relay1_icon": "mdi:fan",
            "relay1_icon_color": [0, 0, 255],
        },
    }
    hass.config_entries.async_update_entry(config_entry, options={"overrides": overrides})
    toggles = async_mock_service(hass, "light", "toggle")
    switch_toggles = async_mock_service(hass, "switch", "toggle")
    hass.states.async_set("light.fan", "on")
    hass.states.async_set("light.desk", "off")
    hass.states.async_set("light.lamp", "on")
    hass.states.async_set(relay.entity_id, "on")
    await _setup(hass, config_entry)
    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()

    vals = {c.data["id"]: c.data["val"] for c in esphome_calls["component_val"]}
    assert vals["custom_buttons_font"] == 10 and vals["home_confirm_mask"] == 1
    assert vals["relay_settings"] == 1 and vals["button_left"] == 1 and vals["button_right"] == 1
    assert vals["hw_bt_left"] == 1 and vals["hw_bt_right"] == 1
    lists = {c.data["id"]: c.data["txt_list"] for c in esphome_calls["component_text_list"]}
    assert lists["buttons_bars_pages"] == ["home"] and lists["button_left_label"] == ["Licht"]
    assert lists["relay1_icon"] == [icon_char("mdi:fan")] and lists["button_right_label"] == [icon_char("mdi:fan")]
    colors = {c.data["id"]: c.data["color"] for c in esphome_calls["component_color"]}
    assert colors["relay1_icon_color"] == [0, 0, 255] and colors["button_left_label_color"] == [200, 204, 200]
    homes = [c.data for c in esphome_calls["api_subscribe"] if c.data["page"] == "home"]
    assert {"button01", "button03"} <= {c["component"] for c in homes}

    # The bar follows the state entity of the button.
    hass.states.async_set("light.lamp", "off")
    await hass.async_block_till_done()
    assert esphome_calls["component_val"][-1].data == {"page": "mem", "id": "hw_bt_right", "val": 0}

    # Clicks: the left button is the panel's own relay (switched locally), the right one is toggled here.
    _event(hass, panel_device.id, type="button_click", page="home", component="hw_bt_left", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="home", component="hw_bt_right", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="home", component="button01", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="home", component="button02", command="short_click")
    _event(hass, panel_device.id, type="button_click", page="home", component="buttonx", command="short_click")
    await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in toggles] == ["light.desk", "light.fan"]
    assert switch_toggles == []

    # Without hardware entities nothing is tracked; unloading stops the tracking.
    hass.config_entries.async_update_entry(config_entry, options={"overrides": {}})
    await hass.async_block_till_done()
    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()
    count = len(esphome_calls["component_val"])
    hass.states.async_set("light.lamp", "on")
    await hass.async_block_till_done()
    assert len(esphome_calls["component_val"]) == count
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_entity_pages_and_qrcode(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """Entity pages fill when opened and follow their entities; the QR code follows its entity."""
    registry = er.async_get(hass)
    power = registry.async_get_or_create("sensor", "test", "power", suggested_object_id="power")
    registry.async_update_entity_options(power.entity_id, "sensor", {"display_precision": 1})
    overrides = {
        "compact_unit_display": True,
        "entity_pages": [
            {
                "label": "Energie",
                "entities": [
                    {"entity": power.entity_id, "name": 'Ver"mogen'},
                    {},
                    {"entity": "light.hal", "icon": "mdi:fan"},
                    {"entity": "sensor.gone"},
                ],
            }
        ],
        "entity_pages_alignment": 2,
        "qrcode": {"title": "Wifi", "value": "fixed", "entity": "input_text.qr"},
    }
    hass.config_entries.async_update_entry(config_entry, options={"overrides": overrides})
    hass.states.async_set(power.entity_id, "1234.567", {"unit_of_measurement": "W", "friendly_name": "Power"})
    hass.states.async_set("light.hal", "on", {"friendly_name": "Hal"})
    hass.states.async_set("input_text.qr", "unknown")
    await _setup(hass, config_entry)
    _event(hass, panel_device.id, type="boot", step="setup")
    await hass.async_block_till_done()

    vals = {c.data["id"]: c.data["val"] for c in esphome_calls["component_val"]}
    assert vals["ent_value_xcen"] == 2
    commands = [c.data["txt_list"] for c in esphome_calls["component_text_list"] if c.data["id"] == "command"]
    assert ["is_entitypage01=1", "is_entitypage02=0", "is_entitypage03=0", "is_entitypage04=0"] in commands
    icon = next(c.data for c in esphome_calls["icon"] if c.data["id"] == "bt_entities")
    assert icon["id"] == "bt_entities" and icon["visible"] is True and icon["icon_color"] == [200, 204, 200]
    assert esphome_calls["qrcode"][-1].data == {"title": "Wifi", "qrcode": "fixed", "show": False}

    # The QR code follows its entity.
    hass.states.async_set("input_text.qr", "WIFI:S:home;;")
    await hass.async_block_till_done()
    assert esphome_calls["qrcode"][-1].data["qrcode"] == "WIFI:S:home;;"

    # Opening the page: label, constructor and values.
    esphome_calls["component_text_list"].clear()
    _event(hass, panel_device.id, type="page_changed", page="entitypage01")
    await hass.async_block_till_done()
    sent = [(c.data["page"], c.data["id"], c.data["txt_list"]) for c in esphome_calls["component_text_list"]]
    assert ("entitypage01", "page_label", ["Energie"]) in sent
    assert ("entitypage01", "value01", ["1234.6W"]) in sent
    assert ("entitypage01", "value03", ["On"]) in sent or ("entitypage01", "value03", ["on"]) in sent
    assert ("entitypage01", "value04", ["_{_unavailable_}_"]) in sent
    constructors = [t for p, i, t in sent if i == "command"]
    assert any(t[1] == 'value01_label.txt="Ver\\"mogen"' for t in constructors)
    assert any(t[1] == 'value03_label.txt="Hal"' for t in constructors)

    # A change while open updates the values only; after leaving the page nothing is sent.
    esphome_calls["component_text_list"].clear()
    hass.states.async_set(power.entity_id, "10", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    sent = [(c.data["id"], c.data["txt_list"]) for c in esphome_calls["component_text_list"]]
    assert ("value01", ["10.0W"]) in sent and all(i != "command" for i, _ in sent)
    _event(hass, panel_device.id, type="page_changed", page="home")
    await hass.async_block_till_done()
    esphome_calls["component_text_list"].clear()
    hass.states.async_set(power.entity_id, "11", {"unit_of_measurement": "W"})
    await hass.async_block_till_done()
    assert esphome_calls["component_text_list"] == []
    assert await hass.config_entries.async_unload(config_entry.entry_id)


async def test_no_file_is_taken_for_a_hardware_platform(hass: HomeAssistant, caplog) -> None:
    """Home Assistant's hardware integration loads any hardware.py of an integration and logs an error for ours."""
    assert await async_setup_component(hass, DOMAIN, {})
    assert await async_setup_component(hass, "hardware", {})
    await hass.async_block_till_done()
    assert "Invalid hardware platform" not in caplog.text

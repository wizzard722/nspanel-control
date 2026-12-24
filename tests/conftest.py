"""Fixtures for the NSPanel Control tests."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy.const import CONF_DEVICE_ID, CONF_OVERRIDES, CONF_PROFILE_ID, DOMAIN

PREFIX = "nspanel_test"
ACTIONS = (
    "component_text_list",
    "component_val",
    "component_color",
    "api_subscribe",
    "api_subscribe_end",
    "api_subscribe_icon_names",
    "buttons_setup",
    "icon",
    "utilities_group_refresh",
    "qrcode",
    "entity_details_show",
    "entity_snapshot",
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> Generator[None]:
    """Enable custom integrations in all tests."""
    yield


@pytest.fixture(autouse=True)
def no_delay() -> Generator[None]:
    """No pauses between the firmware actions in tests."""
    with (
        patch("custom_components.nspanel_easy.coordinator.DELAY_BOOT_MS", 0),
        patch("custom_components.nspanel_easy.coordinator.DELAY_DEFAULT_MS", 0),
        patch("custom_components.nspanel_easy.custom_coordinator.SLIDER_CHECK_S", 0.01),
        patch("custom_components.nspanel_easy.custom_coordinator.ALARM_CHECK_S", 0.01),
    ):
        yield


@pytest.fixture
def esphome_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(domain="esphome", title="NSPanel Test", data={})
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def panel_device(hass: HomeAssistant, esphome_entry: MockConfigEntry) -> dr.DeviceEntry:
    """An ESPHome device with the NSPanel Easy firmware, and its device-name sensor."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=esphome_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")},
        identifiers={("esphome", "aa:bb:cc:dd:ee:ff")},
        name="NSPanel Test",
        model="NSPanel-Easy",
        sw_version="2026.12.0 (ESPHome 2026.11.0)",
    )
    ent = er.async_get(hass).async_get_or_create(
        "sensor",
        "esphome",
        "device_name",
        device_id=device.id,
        config_entry=esphome_entry,
        suggested_object_id=f"{PREFIX}_device_name",
    )
    hass.states.async_set(ent.entity_id, PREFIX)
    return device


@pytest.fixture
def esphome_calls(hass: HomeAssistant) -> dict[str, list[ServiceCall]]:
    """Mocked firmware actions of the panel."""
    return {action: async_mock_service(hass, "esphome", f"{PREFIX}_{action}") for action in ACTIONS}


@pytest.fixture
def config_entry(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="NSPanel Test",
        unique_id=panel_device.id,
        data={CONF_DEVICE_ID: panel_device.id, CONF_PROFILE_ID: "p1"},
        options={CONF_OVERRIDES: {}},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def hass_storage_profiles(hass_storage: dict[str, Any]) -> dict[str, Any]:
    hass_storage["nspanel_easy.profiles"] = {
        "version": 1,
        "minor_version": 1,
        "key": "nspanel_easy.profiles",
        "data": {
            "profiles": {
                "p1": {
                    "name": "Woonruimtes",
                    "settings": {
                        "chips": [{"entity": "light.hal"}],
                        "button_pages": [
                            {
                                "label": "Woonkamer",
                                "buttons": [{"entity": "light.plafond"}, {"entity": "cover.rolluik"}],
                            }
                        ],
                    },
                }
            }
        },
    }
    return hass_storage

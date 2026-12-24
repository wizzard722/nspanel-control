"""Tests of RoomControl alarm clocks on custom firmware panels."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_roomcontrol as rc
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .conftest import PREFIX
from .test_custom_firmware import _event, _setup

CLOCK = "switch.wekker_ochtend"
STOP = "button.wekker_ochtend_stoppen"


def _clocks(hass: HomeAssistant) -> None:
    """The entities have no area: neither has their device when RoomControl's sensors come before its light."""
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "switch", "roomcontrol", "roomcontrol_clock_slaapkamer_1_enabled", suggested_object_id="wekker_ochtend"
    )
    registry.async_get_or_create(
        "switch", "roomcontrol", "roomcontrol_clock_slaapkamer_kind_1_enabled", suggested_object_id="wekker_kind"
    )
    registry.async_get_or_create(
        "button", "roomcontrol", "roomcontrol_clock_slaapkamer_1_stop", suggested_object_id="wekker_ochtend_stoppen"
    )
    registry.async_get_or_create("switch", "other", "roomcontrol_clock_x_enabled", suggested_object_id="other")


def test_helpers(hass: HomeAssistant) -> None:
    area = ar.async_get(hass).async_create("Slaapkamer")
    _clocks(hass)
    assert rc.is_clock(hass, CLOCK)
    assert not rc.is_clock(hass, "switch.other")
    assert rc.stop_button(hass, CLOCK) == STOP
    assert rc.stop_button(hass, "switch.other") is None
    assert rc.room_clocks(hass, area.id) == [CLOCK]
    assert rc.room_clocks(hass, "slaapkamer_kind") == ["switch.wekker_kind"]
    assert rc.room_clocks(hass, None) == []
    assert rc.message("Ochtend", CLOCK, "nl")["action"] == "Stoppen"
    assert rc.message("Ochtend", CLOCK, "de")["title"] == "Alarm clock"


async def test_ringing_clock_message_and_long_press(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    calls: dict[str, list[ServiceCall]] = {
        a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in ("notify", "slot", "config_done")
    }
    area = ar.async_get(hass).async_create("Slaapkamer")
    device = dr.async_get(hass).async_update_device(
        panel_device.id, model="nspanel-custom-firmware", sw_version="0.1.0", area_id=area.id
    )
    assert device is not None
    _clocks(hass)
    hass.states.async_set(CLOCK, "on", {"ringing": False, "friendly_name": "Wekker ochtend"})
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"button_pages": [{"label": "Bed", "buttons": [{"entity": CLOCK}]}]})
    await _setup(hass, config_entry)
    hass.services.async_remove("button", "press")  # the real one came with the button platform
    presses = async_mock_service(hass, "button", "press")

    hass.states.async_set(CLOCK, "on", {"ringing": True, "friendly_name": "Wekker ochtend"})
    await hass.async_block_till_done()
    hass.states.async_set(CLOCK, "on", {"ringing": True, "friendly_name": "Wekker ochtend", "step": 2})
    await hass.async_block_till_done()
    assert len(calls["notify"]) == 1
    assert calls["notify"][0].data["notify_id"] == rc.MESSAGE_PREFIX + CLOCK

    _event(hass, device.id, type="notify_closed", reason="action", notify_id=rc.MESSAGE_PREFIX + CLOCK)
    _event(hass, device.id, type="notify_closed", reason="ok", notify_id=rc.MESSAGE_PREFIX + CLOCK)
    await hass.async_block_till_done()
    assert [p.data["entity_id"] for p in presses] == [STOP]

    # A long press on the clock's slot while it rings stops it too
    _event(hass, device.id, type="tap", page="1", slot="1", action="long")
    await hass.async_block_till_done()
    assert len(presses) == 2
    hass.states.async_set(CLOCK, "on", {"ringing": False})
    await hass.async_block_till_done()
    _event(hass, device.id, type="tap", page="1", slot="1", action="long")  # not ringing: the details page
    await hass.async_block_till_done()
    assert len(presses) == 2

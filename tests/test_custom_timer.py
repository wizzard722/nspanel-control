"""The notification in Home Assistant when the kitchen timer of a panel ends."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.components import persistent_notification as pn
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .test_custom_firmware import _event, _setup, custom_calls  # noqa: F401


@pytest.mark.parametrize(
    ("language", "title", "text"), [("nl", "Kookwekker", "Tijd is om"), ("de", "Timer", "Time is up")]
)
async def test_notification_when_the_timer_ends(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],  # noqa: F811
    hass_storage_profiles: Any,
    language: str,
    title: str,
    text: str,
) -> None:
    dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="1.0.1")
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_timer": True, "custom_language": language})
    await _setup(hass, config_entry)
    seen: dict[str, pn.Notification] = {}
    pn.async_register_callback(hass, lambda _kind, items: seen.update(items))

    for state, seconds in (("started", "60"), ("paused", "30"), ("reset", "0")):
        _event(hass, panel_device.id, type="timer", state=state, seconds=seconds)
    _event(hass, panel_device.id, type="stopwatch", state="finished", seconds="0")
    await hass.async_block_till_done()
    assert not seen

    for _ in range(2):  # the second one replaces the first
        _event(hass, panel_device.id, type="timer", state="finished", seconds="0")
    await hass.async_block_till_done()
    assert [(n["title"], n["message"]) for n in seen.values()] == [(title, f"{config_entry.runtime_data.name}: {text}")]


async def test_message_on_the_phones(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],  # noqa: F811
    hass_storage_profiles: Any,
) -> None:
    dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="1.0.1")
    store = await async_get_profile_store(hass)
    settings = {"custom_timer": True, "custom_language": "nl", "custom_timer_phones": ["gone", "phone"]}
    await store.async_update_settings("p1", settings)
    await _setup(hass, config_entry)
    sent: list[dict[str, Any]] = []

    async def _send(_hass: HomeAssistant, config: dict[str, Any], *_args: Any) -> None:
        if config["device_id"] == "gone":
            raise HomeAssistantError("Unable to resolve webhook ID from the device ID")
        sent.append(config)

    with patch("homeassistant.components.device_automation.action.async_call_action_from_config", _send):
        _event(hass, panel_device.id, type="timer", state="finished", seconds="0")
        await hass.async_block_till_done(wait_background_tasks=True)
    coordinator = config_entry.runtime_data
    assert [(c["device_id"], c["title"], c["message"]) for c in sent] == [
        ("phone", "Kookwekker", f"{coordinator.name}: Tijd is om")
    ]
    assert any("webhook" in item["detail"] for item in coordinator.log)

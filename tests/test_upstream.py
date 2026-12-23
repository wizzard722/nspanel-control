"""Tests of looking up the newest NSPanel Easy release."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import upstream
from custom_components.nspanel_easy.const import CUSTOM_MODEL, DOMAIN

RELEASE = {"tag_name": "v2026.12.1", "html_url": "https://example.invalid/r", "published_at": "2026-12-07T10:00:00Z"}


def test_release() -> None:
    known = upstream.Release(tag="v2026.12.1")
    assert known.version == (2026, 12, 1)
    assert known.newer_than("2026.12.0 (ESPHome 2026.11.0)") and not known.newer_than("2026.12.1")
    assert not known.newer_than(None) and not upstream.Release().newer_than("2026.12.0")


async def test_check(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
) -> None:
    aioclient_mock.get(upstream.LATEST_URL, json=RELEASE)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    await client.receive_json()
    await hass.async_block_till_done()
    assert upstream.release(hass).tag == "v2026.12.1"
    # The panel runs 2026.12.0: it is behind.
    await client.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    assert (await client.receive_json())["result"]["panels"][0]["update_available"] is True
    # Not again within six hours.
    upstream.check_if_due(hass)
    assert aioclient_mock.call_count == 1
    upstream.release(hass).checked = dt_util.utcnow() - timedelta(hours=7)
    with patch.object(upstream, "async_check") as check:
        upstream.check_if_due(hass)
        await hass.async_block_till_done()
    assert check.called
    upstream.release(hass).checking = False

    aioclient_mock.clear_requests()
    aioclient_mock.get(upstream.LATEST_URL, status=403)
    await client.send_json_auto_id({"type": f"{DOMAIN}/release/check"})
    result = (await client.receive_json())["result"]
    assert result["tag"] == "v2026.12.1" and result["error"] == "GitHub answered 403"


async def test_no_update_for_custom_firmware(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    """The custom firmware's own version is not compared with the NSPanel Easy release."""
    dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="0.9.0 (ESPHome 2026.11.0)")
    known = upstream.release(hass)
    known.tag, known.checked = "v2026.12.1", dt_util.utcnow()
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    assert (await client.receive_json())["result"]["panels"][0]["update_available"] is False

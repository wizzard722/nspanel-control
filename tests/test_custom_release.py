"""Tests of the custom firmware's display file served by Home Assistant (firmware ADR 0019, 0037)."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.core_config import async_process_ha_core_config
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.nspanel_easy import custom_release as cr

from .conftest import PREFIX

TFT_PATH = cr.tft_path

SOURCE = cr.SOURCE_URL.format(ref="main")
PINNED = cr.SOURCE_URL.format(ref=cr.CUSTOM_REF)


@pytest.fixture(autouse=True)
def tft_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the downloaded files out of the shared test config folder."""
    monkeypatch.setattr(cr, "tft_path", lambda _hass, ref: tmp_path / "tft" / f"{ref}.tft")


def test_tft_path(hass: HomeAssistant) -> None:
    assert str(cr.Path(hass.config.path(".storage"))) in str(TFT_PATH(hass, "main"))


async def test_fetch_and_serve(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
    aioclient_mock: AiohttpClientMocker,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    aioclient_mock.get(SOURCE, content=b"TFT1")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_client_no_auth()
    response = await client.get("/api/nspanel_easy/custom/main/nspanel_custom.tft")
    assert response.status == 200
    assert await response.read() == b"TFT1"
    # Cached: no second download while fresh
    await client.get("/api/nspanel_easy/custom/main/nspanel_custom.tft")
    assert aioclient_mock.call_count == 1
    assert (await client.get("/api/nspanel_easy/custom/x..y/nspanel_custom.tft")).status == 404
    assert await cr.async_fetch(hass, "bad ref") is None

    # main older than an hour is fetched again; a failed download keeps the old file
    path = cr.tft_path(hass, "main")
    old = time.time() - 2 * cr.MAIN_MAX_AGE_S
    await hass.async_add_executor_job(os.utime, path, (old, old))
    aioclient_mock.clear_requests()
    aioclient_mock.get(SOURCE, status=500)
    assert await cr.async_fetch(hass, "main") == path
    # A tag that cannot be downloaded and is not on disk
    aioclient_mock.get(cr.SOURCE_URL.format(ref="v9.9.9"), status=404)
    assert await cr.async_fetch(hass, "v9.9.9") is None
    assert (await client.get("/api/nspanel_easy/custom/v9.9.9/nspanel_custom.tft")).status == 404


async def test_tft_url(hass: HomeAssistant) -> None:
    assert cr.tft_url(hass) is None
    await async_process_ha_core_config(hass, {"internal_url": "http://192.168.1.2:8123"})
    assert cr.tft_url(hass) == f"http://192.168.1.2:8123/api/nspanel_easy/custom/{cr.CUSTOM_REF}/nspanel_custom.tft"


async def test_display_upload_command(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    aioclient_mock: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
) -> None:
    aioclient_mock.get(PINNED, content=b"TFT")
    uploads: list[ServiceCall] = async_mock_service(hass, "esphome", f"{PREFIX}_upload_tft")
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def upload(ids: list[str]) -> dict[str, str]:
        await client.send_json_auto_id({"type": "nspanel_easy/panel/display/upload", "entry_ids": ids})
        return (await client.receive_json())["result"]["results"]

    # NSPanel Easy: its own button
    assert await upload([config_entry.entry_id, "nope"]) == {
        config_entry.entry_id: "not_supported",
        "nope": "not_found",
    }

    dr.async_get(hass).async_update_device(
        panel_device.id, model="nspanel-custom-firmware", sw_version="0.10.0 (ESPHome 2026.12.0)"
    )
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    # Older firmware cannot talk to the pinned display file: refused, nothing sent
    assert await upload([config_entry.entry_id, "nope"]) == {
        config_entry.entry_id: "firmware_mismatch",
        "nope": "not_found",
    }
    assert not uploads
    dr.async_get(hass).async_update_device(panel_device.id, sw_version=f"{cr.CUSTOM_REF[1:]} (ESPHome 2026.12.0)")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cr, "tft_url", lambda _hass: None)
        assert await upload([config_entry.entry_id]) == {config_entry.entry_id: "no_url"}
    await async_process_ha_core_config(hass, {"internal_url": "http://192.168.1.2:8123"})
    assert await upload([config_entry.entry_id]) == {config_entry.entry_id: "started"}
    assert uploads[-1].data["url"].endswith(f"/api/nspanel_easy/custom/{cr.CUSTOM_REF}/nspanel_custom.tft")
    aioclient_mock.clear_requests()
    aioclient_mock.get(PINNED, status=500)
    path = cr.tft_path(hass, cr.CUSTOM_REF)
    await hass.async_add_executor_job(path.unlink)
    assert await upload([config_entry.entry_id]) == {config_entry.entry_id: "download_failed"}


def test_fits() -> None:
    assert cr.fits("0.11.0 (ESPHome 2026.12.0)", "v0.11.0") and cr.fits("0.1.0", "main")
    # Each build has its own number, and only the display file of the same build is offered (firmware ADR 0037)
    assert cr.fits("0.12.2 (ESPHome 2026.12.0)", "v0.12.2") and not cr.fits("0.12.1", "v0.12.2")
    assert cr.fits("1.0.0 (ESPHome 2026.12.0)", "v1.0.0") and not cr.fits("0.13.22", "v1.0.0")
    assert not any(cr.fits(version, "v0.11.0") for version in ("0.10.0", "0.12.0 (ESPHome 2026.12.0)", "dev", None))

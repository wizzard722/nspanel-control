"""Tests of the websocket API and the NSPanels sidebar page."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import floor_registry as fr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import page
from custom_components.nspanel_easy.const import DOMAIN
from custom_components.nspanel_easy.profiles import async_get_profile_store
from custom_components.nspanel_easy.settings import BLANK

from .conftest import PREFIX


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_panels(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    floor = fr.async_get(hass).async_create("Begane grond", level=0)
    area = ar.async_get(hass).async_create("Woonkamer", floor_id=floor.floor_id)
    dr.async_get(hass).async_update_device(panel_device.id, area_id=area.id)
    missing = MockConfigEntry(domain=DOMAIN, title="Zolder", data={"device_id": "gone", "profile_id": "p1"})
    missing.add_to_hass(hass)
    await _setup(hass, config_entry)
    assert missing.state is ConfigEntryState.SETUP_RETRY

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    msg = await client.receive_json()
    assert msg["success"]
    panels = msg["result"]["panels"]
    assert [p["name"] for p in panels] == ["NSPanel Test", "Zolder"]
    panel, other = panels
    assert panel == {
        "entry_id": config_entry.entry_id,
        "device_id": panel_device.id,
        "name": "NSPanel Test",
        "area": "Woonkamer",
        "area_id": "woonkamer",
        "floor": "Begane grond",
        "floor_level": 0,
        "custom": False,
        "firmware": "2026.12.0 (ESPHome 2026.11.0)",
        "tft_version": None,
        "profile_id": "p1",
        "profile_name": "Woonruimtes",
        "overrides": [],
        "state": "loaded",
        "loaded": True,
        "available": True,
        "compatibility": "unknown",
        "last_settings_sent": None,
        "last_event": None,
        "api_version": None,
        "errors": 0,
        "update_available": False,
    }
    assert other["loaded"] is False
    assert other["available"] is False
    assert other["area"] is None
    assert other["floor"] is None
    assert other["profile_name"] is None


async def test_subscribe(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe"})
    msg = await client.receive_json()
    assert msg["success"]
    sub_id = msg["id"]
    msg = await client.receive_json()
    assert msg["event"]["panels"][0]["available"] is True
    # The page loads itself again when it is of another version, so the two must be the same.
    bundle = Path(page.__file__).parent / "frontend/nspanel-easy-panel.js"
    text = await hass.async_add_executor_job(bundle.read_text)
    assert f'const VERSION = "{msg["event"]["version"]}";' in text

    # The panel goes offline: a new list.
    hass.states.async_set(f"sensor.{PREFIX}_device_name", "unavailable")
    await hass.async_block_till_done()
    msg = await client.receive_json()
    assert msg["event"]["panels"][0]["available"] is False

    # The device gets another area, here or elsewhere in Home Assistant.
    area = ar.async_get(hass).async_create("Zolder")
    dr.async_get(hass).async_update_device(config_entry.data["device_id"], area_id=area.id)
    await hass.async_block_till_done()
    msg = await client.receive_json()
    assert msg["event"]["panels"][0]["area_id"] == area.id

    # Unloading the entry: new lists while its state changes.
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()
    msg = await client.receive_json()
    while msg["event"]["panels"][0]["state"] != "not_loaded":
        msg = await client.receive_json()
    assert msg["event"]["panels"][0]["loaded"] is False

    # Entries of other integrations are ignored.
    other = MockConfigEntry(domain="esphome", data={})
    other.add_to_hass(hass)
    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": sub_id})
    msg = await client.receive_json()
    assert msg["success"]


async def test_resync(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    other = MockConfigEntry(domain=DOMAIN, data={"device_id": "gone", "profile_id": "p1"})
    other.add_to_hass(hass)
    esphome = MockConfigEntry(domain="esphome", data={})
    esphome.add_to_hass(hass)
    await _setup(hass, config_entry)
    before = len(esphome_calls["component_val"])

    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {
            "type": f"{DOMAIN}/panel/resync",
            "entry_ids": [config_entry.entry_id, other.entry_id, esphome.entry_id, "nope"],
        }
    )
    msg = await client.receive_json()
    assert msg["success"]
    assert msg["result"]["results"] == {
        config_entry.entry_id: "ok",
        other.entry_id: "not_loaded",
        esphome.entry_id: "not_found",
        "nope": "not_found",
    }
    assert len(esphome_calls["component_val"]) == before + 1

    # A panel without a known ESPHome name cannot be reached.
    config_entry.runtime_data._prefix = None
    hass.states.async_set(f"sensor.{PREFIX}_device_name", "unavailable")
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/resync", "entry_ids": [config_entry.entry_id]})
    msg = await client.receive_json()
    assert msg["result"]["results"] == {config_entry.entry_id: "not_connected"}

    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/resync", "entry_ids": []})
    msg = await client.receive_json()
    assert not msg["success"]


async def test_resync_requires_admin(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/resync", "entry_ids": [config_entry.entry_id]})
    msg = await client.receive_json()
    assert not msg["success"]
    assert msg["error"]["code"] == "unauthorized"
    # Reading is allowed for everyone.
    await client.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    assert (await client.receive_json())["success"]


async def test_sidebar_panel_registered(hass: HomeAssistant) -> None:
    hass.config.components.add("frontend")
    with (
        patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as register,
        patch("homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths", new=AsyncMock()) as static,
    ):
        assert await async_setup_component(hass, DOMAIN, {})
    register.assert_awaited_once()
    kwargs = register.await_args.kwargs
    assert kwargs["webcomponent_name"] == "nspanel-easy-panel"
    assert kwargs["frontend_url_path"] == DOMAIN
    assert kwargs["sidebar_title"] == "NSPanels"
    assert kwargs["require_admin"] is False
    assert kwargs["module_url"].startswith("/nspanel_easy/frontend/nspanel-easy-panel.js?v=")
    static.assert_awaited_once()


async def test_sidebar_panel_needs_frontend(hass: HomeAssistant) -> None:
    with patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as register:
        assert await async_setup_component(hass, DOMAIN, {})
    register.assert_not_awaited()


async def test_page_admin_only(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    hass_storage: dict[str, Any],
) -> None:
    hass_storage["nspanel_easy.page"] = {"version": 1, "minor_version": 1, "key": "nspanel_easy.page", "data": {}}
    hass.config.components.add("frontend")
    with (
        patch("homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()) as register,
        patch("homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths", new=AsyncMock()),
        patch("homeassistant.components.frontend.async_remove_panel") as remove,
    ):
        assert await async_setup_component(hass, DOMAIN, {})
        assert register.await_args.kwargs["require_admin"] is False

        admin = await hass_ws_client(hass)
        await admin.send_json_auto_id({"type": f"{DOMAIN}/page/settings"})
        assert (await admin.receive_json())["result"] == {"admin_only": False}

        # Read-only users may not change it.
        user = await hass_ws_client(hass, hass_read_only_access_token)
        await user.send_json_auto_id({"type": f"{DOMAIN}/page/settings/update", "admin_only": True})
        assert (await user.receive_json())["error"]["code"] == "unauthorized"

        # An admin limits the page: registered again for admins only.
        await admin.send_json_auto_id({"type": f"{DOMAIN}/page/settings/update", "admin_only": True})
        assert (await admin.receive_json())["result"] == {"admin_only": True}
        remove.assert_called_once_with(hass, DOMAIN)
        assert register.await_args.kwargs["require_admin"] is True
        assert hass_storage["nspanel_easy.page"]["data"] == {"admin_only": True}

        # The same value again: no new registration.
        await admin.send_json_auto_id({"type": f"{DOMAIN}/page/settings/update", "admin_only": True})
        await admin.receive_json()
        assert register.await_count == 2

    # Others can no longer read.
    for command in ("panels", "subscribe", "page/settings"):
        await user.send_json_auto_id({"type": f"{DOMAIN}/{command}"})
        msg = await user.receive_json()
        assert msg["error"]["code"] == "unauthorized"
    await admin.send_json_auto_id({"type": f"{DOMAIN}/panels"})
    assert (await admin.receive_json())["success"]


async def test_page_settings_loaded_without_frontend(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    hass_storage["nspanel_easy.page"] = {
        "version": 1,
        "minor_version": 1,
        "key": "nspanel_easy.page",
        "data": {"admin_only": True},
    }
    from custom_components.nspanel_easy.page import PAGE_SETTINGS

    assert await async_setup_component(hass, DOMAIN, {})
    settings = hass.data[PAGE_SETTINGS]
    assert settings.admin_only is True
    # Not registered (no frontend): a change does not register the page.
    await settings.async_update({"admin_only": False})
    assert settings.registered is False


async def test_profiles_and_panel_editing(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    config_entry: MockConfigEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)

    async def call(**data: Any) -> dict[str, Any]:
        await client.send_json_auto_id(data)
        return await client.receive_json()

    stale = len(esphome_calls["component_val"])
    msg = await call(type=f"{DOMAIN}/profiles")
    profile = msg["result"]["profiles"][0]
    assert profile["profile_id"] == "p1"
    assert profile["name"] == "Woonruimtes"
    assert profile["panels"] == [config_entry.entry_id]
    assert profile["settings"]["chips"] == [{"entity": "light.hal"}]
    assert profile["settings"]["date_format"] == "%A, %d.%m"
    assert "chips" in msg["result"]["groups"]["chips"]

    # Save the profile: renamed, new chips, the panel is told.
    msg = await call(
        type=f"{DOMAIN}/profiles/save", profile_id="p1", name="Living", settings={"chips": [{"entity": "light.a"}]}
    )
    assert msg["result"]["settings"]["chips"] == [{"entity": "light.a"}]
    await hass.async_block_till_done()
    assert len(esphome_calls["component_val"]) == stale + 1
    assert (await call(type=f"{DOMAIN}/panels"))["result"]["panels"][0]["profile_name"] == "Living"

    # Invalid settings are refused.
    msg = await call(type=f"{DOMAIN}/profiles/save", profile_id="p1", settings={"chips": [{"entity": "x"}] * 8})
    assert msg["error"]["code"] == "invalid_format"
    msg = await call(type=f"{DOMAIN}/profiles/save", profile_id="nope", name="x")
    assert msg["error"]["code"] == "not_found"

    # Create: empty, or as a copy.
    new_id = (await call(type=f"{DOMAIN}/profiles/create", name="Empty"))["result"]["profile_id"]
    copy_id = (await call(type=f"{DOMAIN}/profiles/create", name="Copy", copy_from="p1"))["result"]["profile_id"]
    msg = await call(type=f"{DOMAIN}/profiles/create", name="Bad", copy_from="nope")
    assert msg["error"]["code"] == "not_found"
    profiles = {p["profile_id"]: p for p in (await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]}
    assert profiles[new_id]["settings"]["chips"] == []
    assert profiles[copy_id]["settings"]["chips"] == [{"entity": "light.a"}]

    # Panel: own chips, then back to the profile.
    msg = await call(type=f"{DOMAIN}/panel/get", entry_id=config_entry.entry_id)
    assert msg["result"]["overrides"] == {}
    assert msg["result"]["effective"]["chips"] == [{"entity": "light.a"}]
    msg = await call(
        type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, set={"chips": [{"entity": "light.b"}]}
    )
    assert msg["result"]["overrides"] == {"chips": [{"entity": "light.b"}]}
    assert msg["result"]["effective"]["chips"] == [{"entity": "light.b"}]
    assert config_entry.options["overrides"]["chips"] == [{"entity": "light.b"}]
    msg = await call(type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, reset=["chips"])
    assert msg["result"]["overrides"] == {}
    msg = await call(type=f"{DOMAIN}/panel/get", entry_id="nope")
    assert msg["error"]["code"] == "not_found"
    msg = await call(type=f"{DOMAIN}/panel/overrides", entry_id="nope")
    assert msg["error"]["code"] == "not_found"
    msg = await call(type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, reset=["home_icons"])
    assert msg["error"]["code"] == "invalid_format"

    # Another profile for the panel.
    msg = await call(type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id, "nope"], profile_id=new_id)
    assert msg["result"]["results"] == {config_entry.entry_id: "ok", "nope": "not_found"}
    assert config_entry.data["profile_id"] == new_id
    msg = await call(type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id], profile_id="nope")
    assert msg["error"]["code"] == "not_found"

    # Apply a profile to panels, with or without removing their own settings.
    await call(type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, set={"chips": [{"entity": "light.b"}]})
    await call(type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id], profile_id=copy_id)
    assert config_entry.options["overrides"] == {"chips": [{"entity": "light.b"}]}
    await call(
        type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id], profile_id=new_id, clear_overrides=True
    )
    assert config_entry.options["overrides"] == {}
    assert config_entry.data["profile_id"] == new_id

    # Empty one panel: it leaves its profile, which stays; a profile picked later works in full.
    profiles = (await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]
    await call(type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, set={"custom_language": "nl"})
    result = (await call(type=f"{DOMAIN}/panel/reset", entry_id=config_entry.entry_id))["result"]
    assert (result["profile_id"], result["overrides"]) == (None, {**BLANK, "custom_language": "nl"})
    assert (result["effective"]["chips"], result["effective"]["button_pages"]) == ([], [])
    after = (await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]
    assert [p["settings"] for p in after] == [p["settings"] for p in profiles]
    assert (await call(type=f"{DOMAIN}/panel/reset", entry_id="nope"))["error"]["code"] == "not_found"
    own = {"custom_roomcontrol": ["room"], "chips": [{"entity": "light.b"}]}
    await call(type=f"{DOMAIN}/panel/overrides", entry_id=config_entry.entry_id, set=own, reset=["custom_language"])
    await call(type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id], profile_id=new_id)
    assert config_entry.options["overrides"] == own
    await call(
        type=f"{DOMAIN}/panel/set_profile", entry_ids=[config_entry.entry_id], profile_id=new_id, clear_overrides=True
    )

    # Delete: unused at once; in use only when its panels move to another profile.
    assert (await call(type=f"{DOMAIN}/profiles/delete", profile_id=copy_id))["result"] == {"moved": []}
    msg = await call(type=f"{DOMAIN}/profiles/delete", profile_id=new_id)
    assert msg["error"]["code"] == "in_use"
    msg = await call(type=f"{DOMAIN}/profiles/delete", profile_id=new_id, move_to=new_id)
    assert msg["error"]["code"] == "in_use"
    msg = await call(type=f"{DOMAIN}/profiles/delete", profile_id=new_id, move_to="nope")
    assert msg["error"]["code"] == "not_found"
    msg = await call(type=f"{DOMAIN}/profiles/delete", profile_id="nope")
    assert msg["error"]["code"] == "not_found"
    before = len(esphome_calls["component_val"])
    msg = await call(type=f"{DOMAIN}/profiles/delete", profile_id=new_id, move_to="p1")
    assert msg["result"] == {"moved": [config_entry.entry_id]}
    assert config_entry.data["profile_id"] == "p1"
    assert len(esphome_calls["component_val"]) == before + 1
    ids = [p["profile_id"] for p in (await call(type=f"{DOMAIN}/profiles"))["result"]["profiles"]]
    assert ids == ["p1"]

    # Writing needs an administrator.
    user = await hass_ws_client(hass, hass_read_only_access_token)
    for data in (
        {"type": f"{DOMAIN}/profiles/create", "name": "x"},
        {"type": f"{DOMAIN}/profiles/save", "profile_id": "p1", "name": "x"},
        {"type": f"{DOMAIN}/panel/overrides", "entry_id": config_entry.entry_id},
        {"type": f"{DOMAIN}/panel/set_profile", "entry_ids": [config_entry.entry_id], "profile_id": "p1"},
        {"type": f"{DOMAIN}/profiles/delete", "profile_id": "p1"},
    ):
        await user.send_json_auto_id(data)
        assert (await user.receive_json())["error"]["code"] == "unauthorized"


async def test_panel_diagnostics(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    hass.bus.async_fire(
        "esphome.nspanel_easy",
        {
            "device_id": panel_device.id,
            "device_name": "nspanel_test",
            "api_version": "4.0",
            "type": "boot",
            "step": "setup",
        },
    )
    await hass.async_block_till_done()
    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/diagnostics", "entry_id": config_entry.entry_id})
    result = (await client.receive_json())["result"]
    assert result["model"] == "NSPanel-Easy"
    assert result["contract"]["api_version"] == "4.0"
    runtime = result["runtime"]
    assert runtime["api_version"] == "4.0"
    assert runtime["prefix"] == "nspanel_test"
    assert runtime["errors"] == 0
    kinds = [item["kind"] for item in runtime["log"]]
    assert kinds[:3] == ["settings_sent", "compatibility", "event"]
    assert runtime["log"][2]["detail"] == "boot setup"

    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/diagnostics", "entry_id": "nope"})
    assert (await client.receive_json())["error"]["code"] == "not_found"
    await hass.config_entries.async_unload(config_entry.entry_id)
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/diagnostics", "entry_id": config_entry.entry_id})
    result = (await client.receive_json())["result"]
    assert result["runtime"] is None
    assert result["state"] == "not_loaded"


async def test_panel_live(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)

    async def live() -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"{DOMAIN}/panel/live", "entry_id": config_entry.entry_id})
        return (await client.receive_json())["result"]

    def event(**data: Any) -> None:
        hass.bus.async_fire(
            "esphome.nspanel_easy",
            {"device_id": panel_device.id, "device_name": "nspanel_test", "api_version": "4.0", **data},
        )

    event(type="boot", step="setup")
    await hass.async_block_till_done()
    result = await live()
    assert result["online"] is True and result["page"] is None and result["render"]["page"] == "home"
    event(type="page_changed", page="buttonpage01")
    await hass.async_block_till_done()
    result = await live()
    assert result["page"] == "buttonpage01" and result["render"]["page"] == "buttonpage01"
    event(type="page_changed", page="screensaver")
    await hass.async_block_till_done()
    result = await live()
    assert result["page"] == "screensaver" and result["render"]["page"] == "screensaver"
    # A details page: drawn for the entity the panel shows.
    hass.states.async_set("light.desk", "on", {"brightness": 255})
    event(type="page_changed", page="light", entity="light.desk")
    await hass.async_block_till_done()
    result = await live()
    items = {item["name"]: item for item in result["render"]["items"]}
    assert result["page"] == "light" and items["light_value"]["text"] == "100%"
    # A page the drawing does not know yet is not drawn.
    event(type="page_changed", page="select")
    await hass.async_block_till_done()
    result = await live()
    assert result["page"] == "select" and result["render"] is None
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/live", "entry_id": "nope"})
    assert (await client.receive_json())["error"]["code"] == "not_found"


async def test_screensaver_before_the_screen_goes_off(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def save(**settings: int) -> str | None:
        await client.send_json_auto_id({"type": f"{DOMAIN}/profiles/save", "profile_id": "p1", "settings": settings})
        return ((await client.receive_json()).get("error") or {}).get("code")

    async def override(**data: Any) -> str | None:
        await client.send_json_auto_id({"type": f"{DOMAIN}/panel/overrides", "entry_id": config_entry.entry_id, **data})
        return ((await client.receive_json()).get("error") or {}).get("code")

    assert await save(custom_idle_s=60) == "screensaver_too_late"  # the screen goes off after 60 s by default
    assert await save(custom_idle_s=30) is None
    assert await save(custom_idle_s=300, custom_sleep_s=0) is None  # never off
    assert await override(set={"custom_sleep_s": 120}) == "screensaver_too_late"
    assert "overrides" not in config_entry.options or not config_entry.options["overrides"]
    assert await override(set={"custom_sleep_s": 600}) is None
    assert await override(reset=["custom_sleep_s"]) is None
    # Settings from before this check do not stop another change
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_sleep_s": 60})
    assert await save(custom_idle_s=300, custom_sleep_s=60, custom_brightness=50) is None
    assert await save(custom_idle_s=301) == "screensaver_too_late"
    assert await override(set={"custom_brightness": 40}) is None

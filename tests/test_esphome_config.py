"""Tests of reading a panel's ESPHome configuration through the ESPHome dashboard."""

from __future__ import annotations

import sys
import types
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import esphome_config as ec
from custom_components.nspanel_easy.const import CUSTOM_MODEL, DOMAIN

YAML = """substitutions:
  # Settings
  device_name: "nspanel-test"
  friendly_name: Test  # comment
  wifi_password: !secret wifi_password
  api_encryption_key: abc
  heater_relay: "1"
  language: nl

packages:
  remote_package:
    url: https://github.com/edwardtfn/NSPanel-Easy
    ref: v2026.12.0
    refresh: 300s
    files:
      - nspanel_esphome.yaml
      - esphome/nspanel_esphome_addon_climate_heat.yaml
      # - esphome/nspanel_esphome_addon_cover.yaml
      - esphome/nspanel_esphome_addon_unknown.yaml
"""

DEVICES = {
    "configured": [
        {"name": "other", "configuration": "other.yaml"},
        {
            "name": "nspanel-test",
            "configuration": "nspanel-test.yaml",
            "address": "nspanel-test.local",
            "current_version": "2026.12.0",
            "deployed_version": "2026.11.0",
            "target_platform": "ESP32",
        },
    ],
    "importable": [],
}


class FakeWs:
    def __init__(self, replies: list[dict[str, Any]]) -> None:
        self.replies = replies
        self.sent: list[dict[str, Any]] = []

    async def receive_json(self) -> dict[str, Any]:
        return self.replies.pop(0)

    async def send_json(self, data: dict[str, Any]) -> None:
        self.sent.append(data)


class FakeResp:
    def __init__(self, status: int, text: str) -> None:
        self.status = status
        self._text = text

    async def text(self) -> str:
        return self._text


class FakeSession:
    def __init__(self, ws_replies: list[dict[str, Any]] | None, legacy: tuple[int, str] = (404, "")) -> None:
        self.ws_replies = ws_replies
        self.legacy = legacy
        self.ws: FakeWs | None = None

    @asynccontextmanager
    async def ws_connect(self, url: str) -> AsyncIterator[FakeWs]:
        if self.ws_replies is None:
            raise OSError("no /ws")
        self.ws = FakeWs(self.ws_replies)
        yield self.ws

    @asynccontextmanager
    async def get(self, url: str, params: dict[str, Any]) -> AsyncIterator[FakeResp]:
        yield FakeResp(*self.legacy)


class FakeApi:
    url = "http://esphome:6052"

    def __init__(self, session: Any, devices: Any = DEVICES, config: Any = None) -> None:
        self.session = session
        self.devices = devices
        self.config = config

    async def get_devices(self) -> Any:
        if isinstance(self.devices, Exception):
            raise self.devices
        return self.devices

    async def get_config(self, configuration: str) -> Any:
        if isinstance(self.config, Exception):
            raise self.config
        return self.config


def _ws_ok(text: str) -> list[dict[str, Any]]:
    return [
        {"server_version": "1"},
        {"message_id": "other", "result": None},
        {"message_id": "1", "event": "output", "data": "x"},
        {"message_id": "1", "result": text},
    ]


def test_parsers() -> None:
    assert ec.addons(YAML) == {**dict.fromkeys(ec.ADDONS, False), "climate_heat": True}
    subs = ec.substitutions(YAML)
    assert subs == {"device_name": "nspanel-test", "friendly_name": "Test", "heater_relay": "1", "language": "nl"}
    assert ec.substitutions("substitutions:\n  boot_sound: !secret x\nesphome:\n  language: en\n") == {}
    assert ec.package(YAML) == {"source": "remote", "ref": "v2026.12.0"}
    assert ec.package("packages:\n  local: !include x.yaml\n") == {"source": "local", "ref": None}
    assert ec.framework({"esp32": {"framework": {"type": "esp-idf"}}}) == "esp-idf"
    assert ec.framework({"esp32": "x"}) is None and ec.framework(None) is None
    assert ec.find_device(DEVICES, {"nobody"}) is None


async def test_command_errors() -> None:
    api = FakeApi(FakeSession([{"server_version": "1"}, {"message_id": "1", "error_code": "not_found"}]))
    with pytest.raises(ec.DashboardError, match="not_found"):
        await ec.async_command(api, "devices/get_config", {})
    with pytest.raises(ec.DashboardError):
        await ec.async_command(object(), "x", {})  # type: ignore[arg-type]
    assert await ec.async_read_yaml(object(), "x.yaml") == (None, False)  # type: ignore[arg-type]
    # An older dashboard: no /ws, the editor endpoint answers.
    assert await ec.async_read_yaml(FakeApi(FakeSession(None, (200, "old"))), "x.yaml") == ("old", False)
    assert await ec.async_read_yaml(FakeApi(FakeSession(None)), "x.yaml") == (None, False)


async def test_panel_config(hass: HomeAssistant, panel_device: dr.DeviceEntry, esphome_entry: MockConfigEntry) -> None:
    with patch.object(ec, "dashboard_api", return_value=None):
        assert await ec.async_panel_config(hass, panel_device.id, None) == {"status": "no_dashboard"}
    with patch.object(ec, "dashboard_api", return_value=FakeApi(FakeSession(None), devices=OSError())):
        assert (await ec.async_panel_config(hass, panel_device.id, None))["status"] == "unreachable"
    with patch.object(ec, "dashboard_api", return_value=FakeApi(FakeSession(None))):
        assert (await ec.async_panel_config(hass, panel_device.id, None))["status"] == "not_found"

    # The node name comes from the ESPHome config entry.
    hass.config_entries.async_update_entry(esphome_entry, data={"device_name": "nspanel-test"})
    session = FakeSession(_ws_ok(YAML))
    api = FakeApi(session, config={"esp32": {"framework": {"type": "esp-idf"}}})
    with patch.object(ec, "dashboard_api", return_value=api):
        result = await ec.async_panel_config(hass, panel_device.id, None)
    assert session.ws is not None and session.ws.sent[0]["command"] == "devices/get_config"
    assert result["status"] == "ok" and result["configuration"] == "nspanel-test.yaml"
    assert result["update_available"] and result["framework"] == "esp-idf"
    assert result["addons"]["climate_heat"] and not result["addons"]["cover"]
    assert "wifi_password" not in result["substitutions"] and "api_encryption_key" not in result["substitutions"]
    assert result["package"]["ref"] == "v2026.12.0" and result["writable"] and result["backup"] is None

    # Unreadable YAML and a failing validation still give the dashboard's facts.
    class Broken(FakeSession):
        @asynccontextmanager
        async def get(self, url: str, params: dict[str, Any]) -> AsyncIterator[FakeResp]:
            raise OSError("down")
            yield FakeResp(500, "")  # pragma: no cover

    with patch.object(ec, "dashboard_api", return_value=FakeApi(Broken(None), config=ValueError())):
        result = await ec.async_panel_config(hass, panel_device.id, "nspanel_test")
    assert result["status"] == "ok" and result["framework"] is None and not any(result["addons"].values())


def test_dashboard_api(hass: HomeAssistant) -> None:
    class Dashboard:
        api = "api"

    module = types.ModuleType("homeassistant.components.esphome.dashboard")
    module.async_get_dashboard = lambda _hass: Dashboard()  # type: ignore[attr-defined]
    package = types.ModuleType("homeassistant.components.esphome")
    with patch.dict(
        sys.modules,
        {"homeassistant.components.esphome": package, "homeassistant.components.esphome.dashboard": module},
    ):
        assert ec.dashboard_api(hass) == "api"
        module.async_get_dashboard = lambda _hass: None  # type: ignore[attr-defined]
        assert ec.dashboard_api(hass) is None


async def test_ws_panel_esphome(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    with patch.object(ec, "dashboard_api", return_value=None):
        await client.send_json_auto_id({"type": f"{DOMAIN}/panel/esphome", "entry_id": config_entry.entry_id})
        msg = await client.receive_json()
    assert msg["result"] == {"status": "no_dashboard"}
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/esphome", "entry_id": "gone"})
    assert (await client.receive_json())["error"]["code"] == "not_found"


class BuilderWs:
    def __init__(self, files: dict[str, str]) -> None:
        self.files = files
        self.queue: list[dict[str, Any]] = [{"server_version": "1"}]

    async def receive_json(self) -> dict[str, Any]:
        return self.queue.pop(0)

    async def send_json(self, data: dict[str, Any]) -> None:
        args = data["args"]
        if data["command"] == "devices/get_config":
            self.queue.append({"message_id": "1", "result": self.files[args["configuration"]]})
        elif self.files[args["configuration"]] != args["expected"]:
            self.queue.append({"message_id": "1", "error_code": "precondition_failed"})
        else:
            self.files[args["configuration"]] = args["content"]
            self.queue.append({"message_id": "1", "result": None})


class Builder(FakeSession):
    def __init__(self, files: dict[str, str]) -> None:
        super().__init__(None)
        self.files = files

    @asynccontextmanager
    async def ws_connect(self, url: str) -> AsyncIterator[BuilderWs]:  # type: ignore[override]
        yield BuilderWs(self.files)


def test_set_addons_and_substitutions() -> None:
    new = ec.set_addons(YAML, {"climate_heat": False, "cover": True, "bluetooth_proxy": True})
    assert "      # - esphome/nspanel_esphome_addon_climate_heat.yaml" in new
    assert "      - esphome/nspanel_esphome_addon_cover.yaml" in new
    # A new add-on goes after the last active file, with the same indent and folder.
    lines = new.split("\n")
    assert lines[lines.index("      - esphome/nspanel_esphome_addon_unknown.yaml") + 1].endswith(
        "addon_bluetooth_proxy.yaml"
    )
    assert ec.addons(new)["cover"] and not ec.addons(new)["climate_heat"]
    assert ec.set_addons(YAML, {"climate_heat": True}) == YAML
    plain = "packages:\n  remote_package:\n    url: x\n    files:\n      - nspanel_esphome.yaml\n    refresh: 1s\n"
    assert "      - esphome/nspanel_esphome_addon_cover.yaml\n    refresh" in ec.set_addons(plain, {"cover": True})
    with pytest.raises(ec.AddonError, match="no_files_list"):
        ec.set_addons("packages:\n  local: !include x.yaml\n", {"cover": True})

    subs = ec.set_substitutions(YAML, {"heater_relay": "2", "cooler_relay": "1"})
    assert '  heater_relay: "2"' in subs and '  cooler_relay: "1"' in subs
    assert ec.substitutions(subs)["language"] == "nl"
    commented = ec.set_substitutions("substitutions:\n  heater_relay: 1  # relay\nesphome:\n", {"heater_relay": "2"})
    assert commented == 'substitutions:\n  heater_relay: "2"  # relay\nesphome:\n'
    assert ec.set_substitutions("esphome:\n", {}) == "esphome:\n"
    assert ec.set_substitutions("esphome:\n", {"heater_relay": "1"}).startswith('substitutions:\n  heater_relay: "1"')


def test_validate_addons() -> None:
    ec.validate_addons({"climate_heat": True, "climate_backup": True}, {"heater_relay": "1"})
    for wanted, subs, code in (
        ({"nope": True}, {}, "unknown_addon"),
        ({"climate_heat": True, "climate_cool": True}, {}, "climate_one"),
        ({"climate_backup": True, "climate_pid_single": True}, {}, "backup_needs_climate"),
        ({}, {"wifi_password": "1"}, "bad_substitution"),
        ({}, {"heater_relay": "3"}, "bad_substitution"),
    ):
        with pytest.raises(ec.AddonError, match=code):
            ec.validate_addons(wanted, subs)


async def test_update_and_restore(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    esphome_entry: MockConfigEntry,
    hass_storage_profiles: Any,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(esphome_entry, data={"device_name": "nspanel-test"})
    files = {"nspanel-test.yaml": YAML}
    api = FakeApi(Builder(files))
    client = await hass_ws_client(hass)

    async def send(**data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"entry_id": config_entry.entry_id, **data})
        return await client.receive_json()

    with patch.object(ec, "dashboard_api", return_value=api):
        msg = await send(type=f"{DOMAIN}/panel/esphome/restore")
        assert msg["error"] == {"code": "invalid", "message": "no_backup"}
        msg = await send(type=f"{DOMAIN}/panel/esphome/addons", addons={"climate_heat": True, "climate_cool": True})
        assert msg["error"]["message"] == "climate_one"
        msg = await send(
            type=f"{DOMAIN}/panel/esphome/addons",
            addons={"climate_heat": False, "climate_dual": True, "climate_backup": True},
            substitutions={"cooler_relay": "2"},
        )
        assert msg["success"] and msg["result"]["changed"] and msg["result"]["backup"]
        assert msg["result"]["addons"]["climate_dual"] and not msg["result"]["addons"]["climate_heat"]
        assert '  cooler_relay: "2"' in files["nspanel-test.yaml"]
        msg = await send(type=f"{DOMAIN}/panel/esphome/addons", addons={"climate_dual": True})
        assert msg["result"]["changed"] is False

        # Someone else changed the file in between: the dashboard refuses, nothing is lost.
        real = BuilderWs.send_json

        async def racing(self: BuilderWs, data: dict[str, Any]) -> None:
            if data["command"] == "devices/update_config":
                self.files["nspanel-test.yaml"] += "\n# edited"
            await real(self, data)

        with patch.object(BuilderWs, "send_json", racing):
            msg = await send(type=f"{DOMAIN}/panel/esphome/addons", addons={"cover": True})
        assert msg["error"]["code"] == "dashboard"
        files["nspanel-test.yaml"] = files["nspanel-test.yaml"].removesuffix("\n# edited")

        msg = await send(type=f"{DOMAIN}/panel/esphome/restore")
        assert msg["success"]
        assert files["nspanel-test.yaml"] != YAML  # the racing attempt kept a copy too: back to the dual version
        msg = await send(type=f"{DOMAIN}/panel/esphome/restore")
        assert files["nspanel-test.yaml"] == YAML and msg["result"]["backup"] is None

    with patch.object(ec, "dashboard_api", return_value=None):
        msg = await send(type=f"{DOMAIN}/panel/esphome/addons", addons={})
    assert msg["error"]["message"] == "no_dashboard"
    with patch.object(ec, "dashboard_api", return_value=FakeApi(Builder(files), devices={"configured": []})):
        msg = await send(type=f"{DOMAIN}/panel/esphome/restore")
    assert msg["error"]["message"] == "not_found"

    unreadable = FakeApi(FakeSession([*_ws_ok("x")[:3], {"message_id": "1", "result": None}]))
    with patch.object(ec, "dashboard_api", return_value=unreadable):
        msg = await send(type=f"{DOMAIN}/panel/esphome/addons", addons={"cover": True})
    assert msg["error"]["message"] == "unreadable"
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/esphome/restore", "entry_id": "gone"})
    assert (await client.receive_json())["error"]["code"] == "not_found"
    await client.send_json_auto_id({"type": f"{DOMAIN}/panel/esphome/addons", "entry_id": "gone", "addons": {}})
    assert (await client.receive_json())["error"]["code"] == "not_found"


class CreatorWs(BuilderWs):
    """The Device Builder's secrets and create commands."""

    secrets: dict[str, str]
    created: list[dict[str, Any]]

    async def send_json(self, data: dict[str, Any]) -> None:
        args = data["args"]
        if data["command"] == "config/get_secrets":
            self.queue.append({"message_id": "1", "result": sorted(self.secrets)})
        elif data["command"] == "config/set_secret":
            if args["overwrite"] or args["key"] not in self.secrets:
                self.secrets[args["key"]] = args["value"]
            self.queue.append({"message_id": "1", "result": {"created": True}})
        elif data["command"] == "devices/create":
            self.created.append(args)
            self.files[f"{args['name']}.yaml"] = args["file_content"]
            self.queue.append({"message_id": "1", "result": {"configuration": f"{args['name']}.yaml"}})
        else:
            await super().send_json(data)


class Creator(Builder):
    def __init__(self, files: dict[str, str], secrets: dict[str, str]) -> None:
        super().__init__(files)
        self.secrets = secrets
        self.created: list[dict[str, Any]] = []

    @asynccontextmanager
    async def ws_connect(self, url: str) -> AsyncIterator[CreatorWs]:  # type: ignore[override]
        ws = CreatorWs(self.files)
        ws.secrets, ws.created = self.secrets, self.created
        yield ws


def test_new_config() -> None:
    text = ec.new_config(
        "nspanel-hal", 'Hal "boven"', "nl", {"climate_heat": True, "upload_tft": True}, {"heater_relay": "1"}
    )
    assert '  device_name: "nspanel-hal"' in text and "  friendly_name: \"Hal 'boven'\"" in text
    assert "  api_encryption_key: !secret api_encryption_key_nspanel_hal" in text
    assert "  wifi_password: !secret wifi_password" in text and "  language: nl" in text
    assert ec.addons(text)["climate_heat"] and ec.addons(text)["upload_tft"] and not ec.addons(text)["cover"]
    assert '  heater_relay: "1"' in text
    assert ec.package(text)["ref"] == "latest"


async def test_create_config(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    esphome_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    hass.config.language = "nl"
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    hass.config_entries.async_update_entry(esphome_entry, data={"device_name": "nspanel-hal", "noise_psk": "KEY="})
    secrets: dict[str, str] = {"wifi_ssid": "s"}
    session = Creator({}, secrets)
    api = FakeApi(session, devices={"configured": []})
    client = await hass_ws_client(hass)

    async def send(**data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"entry_id": config_entry.entry_id, **data})
        return await client.receive_json()

    with patch.object(ec, "dashboard_api", return_value=api):
        result = (await send(type=f"{DOMAIN}/panel/esphome"))["result"]
        assert result["status"] == "not_found"
        new = result["new"]
        assert (new["device_name"], new["language"], new["key"]) == ("nspanel-hal", "nl", "reuse")
        assert not new["wifi_secrets"] and "en" in new["languages"]
        msg = await send(type=f"{DOMAIN}/panel/esphome/create", language="nl")
        assert msg["error"]["message"] == "no_wifi_secrets"
        secrets["wifi_password"] = "p"
        msg = await send(type=f"{DOMAIN}/panel/esphome/create", language="xx")
        assert msg["error"]["message"] == "bad_language"
        msg = await send(type=f"{DOMAIN}/panel/esphome/create", language="nl", addons={"cover": True})
        assert msg["success"]
        assert secrets["api_encryption_key_nspanel_hal"] == "KEY="
        assert session.created[0]["name"] == "nspanel-hal" and session.created[0]["friendly_name"] == "NSPanel Test"
        assert ec.addons(session.files["nspanel-hal.yaml"])["cover"]
        assert "KEY=" not in session.files["nspanel-hal.yaml"]

        # Now the dashboard knows it: no second file.
        api.devices = {"configured": [{"name": "nspanel-hal", "configuration": "nspanel-hal.yaml"}]}
        msg = await send(type=f"{DOMAIN}/panel/esphome/create", language="nl")
        assert msg["error"]["message"] == "exists"

        # A new key when Home Assistant has none; an existing secret stays.
        api.devices = {"configured": []}
        hass.config_entries.async_update_entry(esphome_entry, data={"device_name": "nspanel-zolder"})
        assert (await send(type=f"{DOMAIN}/panel/esphome"))["result"]["new"]["key"] == "new"
        assert (await send(type=f"{DOMAIN}/panel/esphome/create", language="en"))["success"]
        assert len(secrets["api_encryption_key_nspanel_zolder"]) == 44
        assert (await send(type=f"{DOMAIN}/panel/esphome"))["result"]["new"]["key"] == "exists"

    # No Device Builder (older dashboard) or no usable node name: nothing to offer.
    with patch.object(ec, "dashboard_api", return_value=FakeApi(FakeSession(None), devices={"configured": []})):
        assert (await send(type=f"{DOMAIN}/panel/esphome"))["result"]["new"] is None
        assert (await send(type=f"{DOMAIN}/panel/esphome/create", language="en"))["error"]["message"] == "cannot_create"
        hass.config_entries.async_update_entry(esphome_entry, data={})
        assert (await send(type=f"{DOMAIN}/panel/esphome"))["result"]["new"] is None
    with patch.object(ec, "dashboard_api", return_value=None):
        assert (await send(type=f"{DOMAIN}/panel/esphome/create", language="en"))["error"]["message"] == "no_dashboard"


CUSTOM = """packages:
  nspanel: github://wizzard722/nspanel-custom-firmware/esphome/nspanel_custom.yaml@v1.0.0
  # Bluetooth proxy: add this line to switch it on
  # bluetooth_proxy: github://wizzard722/nspanel-custom-firmware/esphome/addon_bluetooth_proxy.yaml@main

wifi:
"""
FILES = """packages:
  nspanel:
    url: https://github.com/wizzard722/nspanel-custom-firmware
    ref: main
    files:
      - esphome/nspanel_custom.yaml
      - esphome/addon_encryption.yaml
"""


def test_custom_firmware_yaml() -> None:
    """The own firmware has one add-on to choose, and its line follows the place and release of the firmware."""
    assert ec.custom_addons(CUSTOM) == {"bluetooth_proxy": False}
    on = ec.set_custom_addons(CUSTOM, {"bluetooth_proxy": True})
    line = "  bluetooth_proxy: github://wizzard722/nspanel-custom-firmware/esphome/addon_bluetooth_proxy.yaml@v1.0.0"
    assert on.count("addon_bluetooth_proxy") == 1 and line in on.split("\n") and "# Bluetooth proxy: add" in on
    off = ec.set_custom_addons(on, {"bluetooth_proxy": False})
    assert f"  # {line.strip()}" in off and ec.set_custom_addons(off, {"bluetooth_proxy": True}) == on
    assert ec.set_custom_addons(on, {}) == on
    assert ec.custom_package(CUSTOM) == {"source": "remote", "ref": "v1.0.0"}

    assert "custom.yaml\n      - esphome/addon_bluetooth_proxy.yaml\n" in ec.set_custom_addons(
        FILES, {"bluetooth_proxy": True}
    )
    assert ec.custom_package(FILES) == {"source": "remote", "ref": "main"}

    local = "packages:\n  panel: !include esphome/nspanel_custom.yaml\n"
    assert "  bluetooth_proxy: !include esphome/addon_bluetooth_proxy.yaml" in ec.set_custom_addons(
        local, {"bluetooth_proxy": True}
    )
    assert ec.custom_package(local) == {"source": "local", "ref": None}

    quoted = 'packages:\n  p: "github://w/r/esphome/nspanel_custom.yaml@v1.0.0"  # tag\n'
    assert '  bluetooth_proxy: "github://w/r/esphome/addon_bluetooth_proxy.yaml@v1.0.0"\n' in ec.set_custom_addons(
        quoted, {"bluetooth_proxy": True}
    )

    own = CUSTOM + "  bt:\n    url: x\n    files:\n      - esphome/addon_bluetooth_proxy.yaml\n"
    inline = "packages:\n  p:\n    files: [esphome/nspanel_custom.yaml, esphome/addon_bluetooth_proxy.yaml]\n"
    for text, wanted in ((inline, False), (own, False), ("packages:\n  p: !include other.yaml\n", True)):
        with pytest.raises(ec.AddonError, match="no_custom_line"):
            ec.set_custom_addons(text, {"bluetooth_proxy": wanted})

    assert ec.is_custom(CUSTOM, None) and not ec.is_custom(YAML, CUSTOM_MODEL)
    assert ec.is_custom("esphome:\n", CUSTOM_MODEL) and not ec.is_custom(None, "NSPanel")


async def test_custom_firmware_panel(
    hass: HomeAssistant, panel_device: dr.DeviceEntry, esphome_entry: MockConfigEntry
) -> None:
    """A panel with the own firmware never gets a line, or a configuration, of NSPanel Easy."""
    hass.config_entries.async_update_entry(esphome_entry, data={"device_name": "nspanel-test"})
    dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL)
    files = {"nspanel-test.yaml": CUSTOM}
    with patch.object(ec, "dashboard_api", return_value=FakeApi(Builder(files))):
        result = await ec.async_panel_config(hass, panel_device.id, None)
        assert result["custom"] and result["addons"] == {"bluetooth_proxy": False}
        for wanted, subs in (({"cover": True}, {}), ({"bluetooth_proxy": True}, {"heater_relay": "1"})):
            with pytest.raises(ec.AddonError, match="unknown_addon"):
                await ec.async_update_addons(hass, panel_device.id, None, wanted, subs)
        assert files["nspanel-test.yaml"] == CUSTOM
        assert await ec.async_update_addons(hass, panel_device.id, None, {"bluetooth_proxy": True}, {})
        assert (await ec.async_panel_config(hass, panel_device.id, None))["addons"] == {"bluetooth_proxy": True}
    with patch.object(ec, "dashboard_api", return_value=FakeApi(Creator({}, {}), devices={"configured": []})):
        assert await ec.async_panel_config(hass, panel_device.id, None) == {"status": "not_found", "new": None}
        with pytest.raises(ec.AddonError, match="cannot_create"):
            await ec.async_create_config(hass, panel_device.id, None, "nl", {}, {})

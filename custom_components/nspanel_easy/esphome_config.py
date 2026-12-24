"""The ESPHome configuration of a panel, read through the ESPHome dashboard (the ESPHome add-on).

Home Assistant's ESPHome integration already knows the dashboard of the ESPHome add-on (it uses it for firmware
updates). Through that connection the integration finds the panel's YAML file, reads which NSPanel Easy add-ons
the file includes, the substitutions and the versions. Secrets never leave Home Assistant: only known, harmless
substitutions are passed on, and the raw YAML stays on the server.
"""

from __future__ import annotations

import asyncio
import base64
import os
import re
from collections.abc import Mapping
from typing import Any, Protocol

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .custom_firmware import is_custom_model
from .preview import async_get_preview_data
from .preview import language as panel_language

ADDON_PREFIX = "nspanel_esphome_addon_"
# The add-ons a panel's YAML can include, in the order of the upstream documentation.
ADDONS = (
    "upload_tft",
    "climate_heat",
    "climate_cool",
    "climate_dual",
    "climate_pid_single",
    "climate_pid_dual",
    "climate_backup",
    "cover",
    "display_light",
    "bluetooth_proxy",
    "espectre",
)
# Substitutions that are safe to show (no passwords, keys or SSIDs).
SHOWN_SUBSTITUTIONS = (
    "device_name",
    "friendly_name",
    "language",
    "nextion_update_url",
    "upload_tft_automatically",
    "boot_sound",
    "chips_page_buttons",
    "heater_relay",
    "cooler_relay",
    "backup_heater_relay",
    "backup_cooler_relay",
    "climate_backup_delay",
    "temp_min",
    "temp_max",
    "temp_units",
    "min_off_time",
    "min_run_time",
    "min_idle_time",
    "cover_device_class",
    "interlock_wait_time",
)
# The only add-on of the own firmware that is a choice: the TFT upload and the thermostat are built in.
CUSTOM_ADDONS = ("bluetooth_proxy",)
# A line that is one package or file by itself, "name: <file>" or "- <file>": nothing else is ever commented out.
_CUSTOM_LINE = (
    r"(?P<item>-|(?!files?:|path:)\w+:)\s+(?P<prefix>(?:!include\s+)?[\"']?[^\s#\"'\[{{,]*?){}\.yaml"
    r"(?P<suffix>(?:@[^\s\"'#]+)?[\"']?)(?=\s|$)"
)
_CUSTOM_MAIN = re.compile(r"^(?P<indent>\s+)" + _CUSTOM_LINE.format("nspanel_custom"))
_CUSTOM_PACKAGE = re.compile(r"^[^#\n]*(?:nspanel_custom\.yaml|nspanel-custom-firmware)", re.M)
_CUSTOM_ADDON = re.compile(
    r"^(?P<indent>\s+)(?P<comment>#\s*)?(?P<rest>" + _CUSTOM_LINE.format("addon_bluetooth_proxy") + r".*)$"
)
_FILE = re.compile(r"^(?P<indent>\s*)(?P<comment>#\s*)?-\s*(?P<path>\S*?" + ADDON_PREFIX + r"(?P<addon>[a-z_]+)\.yaml)")
_REF = re.compile(r"^\s*ref:\s*[\"']?(?P<ref>[^\s\"'#]+)", re.M)
_URL = re.compile(r"^\s*url:\s*[\"']?(?P<url>\S*NSPanel-Easy\S*?)[\"']?\s*$", re.M | re.I)
_SUB = re.compile(r"^  (?P<key>[a-z_]+):\s*(?P<value>[^#\n]*?)\s*(?:#.*)?$")


class DashboardApi(Protocol):
    """What the integration uses of esphome_dashboard_api.ESPHomeDashboardAPI."""

    url: str

    async def get_devices(self) -> Any: ...

    async def get_config(self, configuration: str) -> Any: ...


def dashboard_api(hass: HomeAssistant) -> DashboardApi | None:
    """The dashboard of the ESPHome add-on, as Home Assistant's ESPHome integration knows it."""
    try:
        from homeassistant.components.esphome.dashboard import async_get_dashboard
    except ImportError:  # pragma: no cover - the ESPHome integration is part of Home Assistant
        return None
    dashboard = async_get_dashboard(hass)
    return dashboard.api if dashboard is not None else None


def _normal(name: str) -> str:
    return name.strip().lower().replace("-", "_")


def node_names(hass: HomeAssistant, device_id: str, prefix: str | None) -> set[str]:
    """The ESPHome node names the panel may have: from its ESPHome config entry, else the action prefix."""
    names = {_normal(prefix)} if prefix else set()
    if device := dr.async_get(hass).async_get(device_id):
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is not None and entry.domain == "esphome" and (name := entry.data.get("device_name")):
                names.add(_normal(str(name)))
    return names


def find_device(devices: Mapping[str, Any], names: set[str]) -> dict[str, Any] | None:
    """The dashboard's configured device of the panel."""
    for device in devices.get("configured") or []:
        if _normal(str(device.get("name") or "")) in names:
            return dict(device)
    return None


def addons(yaml_text: str) -> dict[str, bool]:
    """Which add-ons the YAML includes (a commented-out line counts as off)."""
    found = dict.fromkeys(ADDONS, False)
    for line in yaml_text.splitlines():
        if (match := _FILE.match(line)) and match["addon"] in found:
            found[match["addon"]] = found[match["addon"]] or not match["comment"]
    return found


def substitutions(yaml_text: str) -> dict[str, str]:
    """The harmless substitutions written in the YAML (top-level substitutions block)."""
    result: dict[str, str] = {}
    inside = False
    for line in yaml_text.splitlines():
        if re.match(r"^substitutions:\s*(#.*)?$", line):
            inside = True
            continue
        if inside and line and not line.startswith((" ", "#")):
            break
        if inside and (match := _SUB.match(line)) and match["key"] in SHOWN_SUBSTITUTIONS:
            value = match["value"].strip().strip("\"'")
            if not value.startswith("!"):
                result[match["key"]] = value
    return result


def package(yaml_text: str) -> dict[str, str | None]:
    """Where the NSPanel Easy package comes from: the remote repository and its ref, or local files."""
    url = _URL.search(yaml_text)
    ref = _REF.search(yaml_text)
    return {"source": "remote" if url else "local", "ref": ref["ref"] if url and ref else None}


def is_custom(yaml_text: str | None, model: str | None) -> bool:
    """Whether the configuration builds the own firmware; one that names neither firmware goes by the panel."""
    if yaml_text and (_CUSTOM_PACKAGE.search(yaml_text) or _URL.search(yaml_text)):
        return _CUSTOM_PACKAGE.search(yaml_text) is not None
    return is_custom_model(model)


def custom_addons(yaml_text: str) -> dict[str, bool]:
    """The add-ons of the own firmware that the YAML includes, in whatever form."""
    code = (line.split("#")[0] for line in yaml_text.splitlines())
    return {CUSTOM_ADDONS[0]: any("addon_bluetooth_proxy.yaml" in line for line in code)}


def custom_package(yaml_text: str) -> dict[str, str | None]:
    """Where the own firmware's package comes from, with the branch or tag."""
    main = next((m for line in yaml_text.splitlines() if (m := _CUSTOM_MAIN.match(line))), None)
    ref = _REF.search(yaml_text)
    remote = re.search(r"^[^#\n]*nspanel-custom-firmware", yaml_text, re.M)
    if not remote:
        return {"source": "local", "ref": None}
    return {
        "source": "remote",
        "ref": main["suffix"].strip("@\"'") if main and "@" in main["suffix"] else ref["ref"] if ref else None,
    }


def set_custom_addons(yaml_text: str, wanted: Mapping[str, bool]) -> str:
    """The YAML of the own firmware with its Bluetooth proxy on or off; only that line changes."""
    on = bool(wanted.get(CUSTOM_ADDONS[0]))
    if CUSTOM_ADDONS[0] not in wanted or custom_addons(yaml_text)[CUSTOM_ADDONS[0]] == on:
        return yaml_text
    lines = yaml_text.split("\n")
    # From the same place, and of the same release, as the firmware itself
    match = next((m for line in lines if (m := _CUSTOM_MAIN.match(line))), None)
    if match is None:
        raise AddonError("no_custom_line")
    found = [_CUSTOM_ADDON.match(line) for line in lines]
    if on:
        item = "-" if match["item"] == "-" else "bluetooth_proxy:"
        lines = [line for line, old in zip(lines, found, strict=True) if not old]  # a line switched off before
        index = next(i for i, line in enumerate(lines) if _CUSTOM_MAIN.match(line))
        lines.insert(index + 1, f"{match['indent']}{item} {match['prefix']}addon_bluetooth_proxy.yaml{match['suffix']}")
        return "\n".join(lines)
    for index, old in enumerate(found):
        if old and not old["comment"] and (old["item"] == "-") == (match["item"] == "-"):
            lines[index] = f"{old['indent']}# {old['rest']}"
    new = "\n".join(lines)
    if custom_addons(new)[CUSTOM_ADDONS[0]]:  # written in a form that has no line of its own
        raise AddonError("no_custom_line")
    return new


def framework(config: Mapping[str, Any] | None) -> str | None:
    """The framework of the build (esp-idf or arduino), from the validated configuration."""
    esp32 = (config or {}).get("esp32")
    fw = esp32.get("framework") if isinstance(esp32, Mapping) else None
    kind = fw.get("type") if isinstance(fw, Mapping) else None
    return str(kind) if kind else None


class DashboardError(Exception):
    """The dashboard refused a command."""


async def async_command(api: DashboardApi, command: str, args: Mapping[str, Any], timeout: float = 30) -> Any:
    """One command over the Device Builder's websocket API (/ws), the dashboard of current ESPHome add-ons."""
    session = getattr(api, "session", None)
    if session is None:
        raise DashboardError("no session")
    async with asyncio.timeout(timeout), session.ws_connect(f"{api.url}/ws") as ws:
        await ws.receive_json()  # server info
        await ws.send_json({"command": command, "message_id": "1", "args": dict(args)})
        while True:
            msg = await ws.receive_json()
            if msg.get("message_id") != "1" or "event" in msg:
                continue
            if "error_code" in msg:
                raise DashboardError(f"{msg['error_code']}: {msg.get('details', '')}")
            return msg.get("result")


async def async_read_yaml(api: DashboardApi, configuration: str) -> tuple[str | None, bool]:
    """The raw YAML of a configuration, and whether the dashboard can also write it (Device Builder /ws).

    The Device Builder answers devices/get_config; an older dashboard only has its editor endpoint.
    """
    try:
        text = await async_command(api, "devices/get_config", {"configuration": configuration})
        if isinstance(text, str):
            return text, True
    except Exception:  # an older dashboard has no /ws; try its editor endpoint
        pass
    return await _read_legacy(api, configuration), False


async def _read_legacy(api: DashboardApi, configuration: str) -> str | None:
    session = getattr(api, "session", None)
    if session is None:
        return None
    async with session.get(f"{api.url}/edit", params={"configuration": configuration}) as resp:
        if resp.status != 200:
            return None
        legacy: str = await resp.text()
        return legacy


async def async_panel_config(hass: HomeAssistant, device_id: str, prefix: str | None) -> dict[str, Any]:
    """Everything the NSPanels page shows of the panel's ESPHome configuration."""
    if (api := dashboard_api(hass)) is None:
        return {"status": "no_dashboard"}
    panel = dr.async_get(hass).async_get(device_id)
    model = panel.model if panel else None
    try:
        devices = await api.get_devices()
    except Exception:  # the dashboard is another process; any failure means unreachable
        return {"status": "unreachable"}
    if (device := find_device(devices, node_names(hass, device_id, prefix))) is None:
        # The configuration it can write is one of NSPanel Easy.
        new = None if is_custom_model(model) else await async_new_config_proposal(hass, api, device_id)
        return {"status": "not_found", "new": new}
    configuration = str(device.get("configuration") or "")
    result: dict[str, Any] = {
        "status": "ok",
        "configuration": configuration,
        "name": device.get("name"),
        "address": device.get("address"),
        "dashboard_version": device.get("current_version") or None,
        "deployed_version": device.get("deployed_version") or None,
        "update_available": bool(
            device.get("current_version")
            and device.get("deployed_version")
            and device["current_version"] != device["deployed_version"]
        ),
        "platform": device.get("target_platform"),
        "custom": is_custom(None, model),
        "addons": dict.fromkeys(CUSTOM_ADDONS if is_custom(None, model) else ADDONS, False),
        "substitutions": {},
        "package": {"source": None, "ref": None},
        "framework": None,
        "writable": False,
        "backup": None,
    }
    try:
        text, result["writable"] = await async_read_yaml(api, configuration)
    except Exception:
        text = None
    result["backup"] = await async_last_backup(hass, configuration)
    if text is not None:
        result["custom"] = is_custom(text, model)
        result["addons"] = custom_addons(text) if result["custom"] else addons(text)
        result["substitutions"] = substitutions(text)
        result["package"] = custom_package(text) if result["custom"] else package(text)
    try:
        result["framework"] = framework(await api.get_config(configuration))
    except Exception:  # validation can fail on a broken YAML; the rest is still useful
        result["framework"] = None
    return result


# ----- changing the add-ons (v0.19) ---------------------------------------------------------------------------

CLIMATE_MODES = ("climate_heat", "climate_cool", "climate_dual", "climate_pid_single", "climate_pid_dual")
# Substitutions the NSPanels page may change: the relays of the climate add-ons.
EDITABLE_SUBSTITUTIONS = ("heater_relay", "cooler_relay", "backup_heater_relay", "backup_cooler_relay")
RELAY_VALUES = ("0", "1", "2")
BACKUP_KEY = "nspanel_easy.esphome_backups"
BACKUPS_KEPT = 5


class AddonError(ValueError):
    """A wanted combination of add-ons or a YAML the integration cannot change; the message is a code."""


def validate_addons(wanted: Mapping[str, bool], subs: Mapping[str, str]) -> None:
    """The rules of the add-ons (from the upstream documentation)."""
    if unknown := set(wanted) - set(ADDONS):
        raise AddonError(f"unknown_addon:{','.join(sorted(unknown))}")
    if sum(bool(wanted.get(mode)) for mode in CLIMATE_MODES) > 1:
        raise AddonError("climate_one")
    if wanted.get("climate_backup") and not any(
        wanted.get(m) for m in ("climate_heat", "climate_cool", "climate_dual")
    ):
        raise AddonError("backup_needs_climate")
    for key, value in subs.items():
        if key not in EDITABLE_SUBSTITUTIONS or value not in RELAY_VALUES:
            raise AddonError(f"bad_substitution:{key}")


def _files_block(lines: list[str]) -> tuple[int, str, str] | None:
    """Where the add-on lines of the remote package go: (insert after index, indent, path prefix)."""
    for index, line in enumerate(lines):
        if not re.match(r"^\s*files:\s*(#.*)?$", line):
            continue
        base = len(line) - len(line.lstrip())
        last, indent, prefix = index, "", ""
        for pos in range(index + 1, len(lines)):
            item = lines[pos]
            if not item.strip():
                continue
            if len(item) - len(item.lstrip()) <= base and not item.lstrip().startswith("#"):
                break
            if match := re.match(r"^(\s*)(#\s*)?-\s*(\S+)", item):
                if not match[2]:
                    last = pos
                indent = indent or match[1]
                if ADDON_PREFIX in match[3]:
                    prefix = match[3][: match[3].index(ADDON_PREFIX)]
                elif match[3].endswith("nspanel_esphome.yaml") and not prefix:
                    prefix = match[3][: -len("nspanel_esphome.yaml")] + "esphome/"
        return last, indent or " " * (base + 2), prefix or "esphome/"
    return None


def set_addons(yaml_text: str, wanted: Mapping[str, bool]) -> str:
    """The YAML with the wanted add-ons on or off; only the add-on lines change."""
    lines = yaml_text.split("\n")
    present: set[str] = set()
    for index, line in enumerate(lines):
        if not (match := _FILE.match(line)) or match["addon"] not in wanted:
            continue
        addon, on = match["addon"], bool(wanted[match["addon"]])
        present.add(addon)
        rest = line[len(match["indent"]) :]
        if on and match["comment"]:
            lines[index] = match["indent"] + rest[len(match["comment"]) :]
        elif not on and not match["comment"]:
            lines[index] = f"{match['indent']}# {rest}"
    missing = [addon for addon in ADDONS if wanted.get(addon) and addon not in present]
    if missing:
        if (block := _files_block(lines)) is None:
            raise AddonError("no_files_list")
        after, indent, prefix = block
        new = [f"{indent}- {prefix}{ADDON_PREFIX}{addon}.yaml" for addon in missing]
        lines[after + 1 : after + 1] = new
    return "\n".join(lines)


def set_substitutions(yaml_text: str, values: Mapping[str, str]) -> str:
    """The YAML with these substitutions set in its top-level substitutions block (added when missing)."""
    lines = yaml_text.split("\n")
    todo = dict(values)
    start = next((i for i, line in enumerate(lines) if re.match(r"^substitutions:\s*(#.*)?$", line)), None)
    if start is None:
        if not todo:
            return yaml_text
        return "\n".join(["substitutions:", *(f'  {k}: "{v}"' for k, v in todo.items()), *lines])
    last = start
    for index in range(start + 1, len(lines)):
        line = lines[index]
        if line and not line.startswith((" ", "#")):
            break
        if (match := _SUB.match(line)) is None:
            continue
        last = index
        if match["key"] in todo:
            comment = found[1] if (found := re.search(r"\s(#.*)$", line)) else ""
            value = todo.pop(match["key"])
            lines[index] = f'  {match["key"]}: "{value}"' + (f"  {comment}" if comment else "")
    lines[last + 1 : last + 1] = [f'  {k}: "{v}"' for k, v in todo.items()]
    return "\n".join(lines)


async def _backups(hass: HomeAssistant) -> tuple[Store[dict[str, Any]], dict[str, Any]]:
    store: Store[dict[str, Any]] = Store(hass, 1, BACKUP_KEY)
    return store, (await store.async_load()) or {}


async def async_last_backup(hass: HomeAssistant, configuration: str) -> str | None:
    """When the last copy of this configuration was kept, if any."""
    _store, data = await _backups(hass)
    copies = data.get(configuration) or []
    return str(copies[-1]["time"]) if copies else None


async def async_find(
    hass: HomeAssistant, device_id: str, prefix: str | None, *, configuration: str | None = None
) -> tuple[DashboardApi, str]:
    """The dashboard and the panel's configuration file (looked up unless given)."""
    if (api := dashboard_api(hass)) is None:
        raise AddonError("no_dashboard")
    if configuration:
        return api, configuration
    device = find_device(await api.get_devices(), node_names(hass, device_id, prefix))
    if device is None:
        raise AddonError("not_found")
    return api, str(device.get("configuration") or "")


async def async_update_addons(
    hass: HomeAssistant,
    device_id: str,
    prefix: str | None,
    wanted: Mapping[str, bool],
    subs: Mapping[str, str],
) -> bool:
    """Switch add-ons and set relay substitutions in the panel's YAML; False when nothing changed.

    The old YAML is kept (last five per configuration) so it can be put back, and the write only happens while
    the file still holds what was read (the Device Builder checks that).
    """
    validate_addons(wanted, subs)
    api, configuration = await async_find(hass, device_id, prefix)
    old = await async_command(api, "devices/get_config", {"configuration": configuration})
    if not isinstance(old, str):
        raise AddonError("unreadable")
    device = dr.async_get(hass).async_get(device_id)
    if is_custom(old, device.model if device else None):
        if (unknown := set(wanted) - set(CUSTOM_ADDONS)) or subs:  # a line of NSPanel Easy would break the build
            raise AddonError(f"unknown_addon:{','.join(sorted(unknown | set(subs)))}")
        new = set_custom_addons(old, wanted)
    else:
        new = set_substitutions(set_addons(old, wanted), subs)
    if new == old:
        return False
    store, data = await _backups(hass)
    copies = [*(data.get(configuration) or []), {"time": dt_util.utcnow().isoformat(), "content": old}]
    data[configuration] = copies[-BACKUPS_KEPT:]
    await store.async_save(data)
    await async_command(api, "devices/update_config", {"configuration": configuration, "content": new, "expected": old})
    return True


async def async_restore(hass: HomeAssistant, device_id: str, prefix: str | None) -> None:
    """Put the last kept copy of the panel's YAML back."""
    api, configuration = await async_find(hass, device_id, prefix)
    store, data = await _backups(hass)
    copies = data.get(configuration) or []
    if not copies:
        raise AddonError("no_backup")
    current = await async_command(api, "devices/get_config", {"configuration": configuration})
    await async_command(
        api,
        "devices/update_config",
        {"configuration": configuration, "content": copies[-1]["content"], "expected": current},
    )
    data[configuration] = copies[:-1]
    await store.async_save(data)


# ----- writing a configuration for a panel that has none (v0.27) ---------------------------------------------

PACKAGE_URL = "https://github.com/edwardtfn/NSPanel-Easy"
WIFI_SECRETS = ("wifi_ssid", "wifi_password")
_NODE_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,30}[a-z0-9])?$")
NEW_CONFIG = """substitutions:
  # Written by the NSPanel Control integration. Passwords and keys stay in secrets.yaml.
  device_name: "{device_name}"
  friendly_name: "{friendly_name}"
  wifi_ssid: !secret wifi_ssid
  wifi_password: !secret wifi_password
  api_encryption_key: !secret {key_secret}
  language: {language}
  boot_sound: false
  upload_tft_automatically: true

# Customization area
##### My customization - Start #####
##### My customization - End #####

# Core and optional configurations
packages:
  remote_package:
    url: {url}
    ref: latest
    refresh: 300s
    files:
      - nspanel_esphome.yaml # Basic package
"""


def _esphome_entry_data(hass: HomeAssistant, device_id: str) -> Mapping[str, Any]:
    if device := dr.async_get(hass).async_get(device_id):
        for entry_id in device.config_entries:
            entry = hass.config_entries.async_get_entry(entry_id)
            if entry is not None and entry.domain == "esphome":
                return entry.data
    return {}


def key_secret_name(device_name: str) -> str:
    """The secrets.yaml key of the panel's API encryption key (one per panel, as upstream advises)."""
    return "api_encryption_key_" + device_name.replace("-", "_")


def new_config(
    device_name: str, friendly_name: str, language: str, addons_on: Mapping[str, bool], subs: Mapping[str, str]
) -> str:
    """The YAML of a new panel, like the upstream install guide; secrets only as !secret references."""
    friendly = friendly_name.replace("\\", "").replace('"', "'").replace("\n", " ").strip() or device_name
    text = NEW_CONFIG.format(
        device_name=device_name,
        friendly_name=friendly,
        key_secret=key_secret_name(device_name),
        language=language,
        url=PACKAGE_URL,
    )
    return set_substitutions(set_addons(text, addons_on), subs)


async def async_new_config_proposal(hass: HomeAssistant, api: DashboardApi, device_id: str) -> dict[str, Any] | None:
    """What a new configuration for this panel would get; None when the dashboard cannot write one."""
    device_name = str(_esphome_entry_data(hass, device_id).get("device_name") or "")
    if not _NODE_NAME.match(device_name):
        return None
    try:
        secrets = await async_command(api, "config/get_secrets", {})
    except Exception:  # an older dashboard has no /ws
        return None
    names = set(secrets) if isinstance(secrets, list) else set()
    device = dr.async_get(hass).async_get(device_id)
    data = await async_get_preview_data(hass)
    return {
        "device_name": device_name,
        "friendly_name": (device.name_by_user or device.name or device_name) if device else device_name,
        "language": panel_language(hass.config.language, data["dates"]),
        "languages": sorted(data["dates"]),
        "wifi_secrets": all(name in names for name in WIFI_SECRETS),
        "key_secret": key_secret_name(device_name),
        "key": "exists"
        if key_secret_name(device_name) in names
        else ("reuse" if _esphome_entry_data(hass, device_id).get("noise_psk") else "new"),
    }


async def async_create_config(
    hass: HomeAssistant,
    device_id: str,
    prefix: str | None,
    language: str,
    wanted: Mapping[str, bool],
    subs: Mapping[str, str],
) -> str:
    """Write a new ESPHome configuration for a panel the dashboard has none for; returns its file name.

    The API encryption key goes to secrets.yaml: the key Home Assistant already uses for the panel, else a new
    one (Home Assistant's ESPHome integration then picks it up from the dashboard). An existing secret is kept.
    """
    validate_addons(wanted, subs)
    device = dr.async_get(hass).async_get(device_id)
    if device is not None and is_custom_model(device.model):  # this writes a configuration of NSPanel Easy
        raise AddonError("cannot_create")
    if (api := dashboard_api(hass)) is None:
        raise AddonError("no_dashboard")
    if find_device(await api.get_devices(), node_names(hass, device_id, prefix)) is not None:
        raise AddonError("exists")
    proposal = await async_new_config_proposal(hass, api, device_id)
    if proposal is None:
        raise AddonError("cannot_create")
    if language not in proposal["languages"]:
        raise AddonError("bad_language")
    if not proposal["wifi_secrets"]:
        raise AddonError("no_wifi_secrets")
    device_name = str(proposal["device_name"])
    if proposal["key"] != "exists":
        key = _esphome_entry_data(hass, device_id).get("noise_psk") or base64.b64encode(os.urandom(32)).decode()
        await async_command(
            api, "config/set_secret", {"key": proposal["key_secret"], "value": str(key), "overwrite": False}
        )
    content = new_config(device_name, str(proposal["friendly_name"]), language, wanted, subs)
    await async_command(
        api,
        "devices/create",
        {"name": device_name, "friendly_name": proposal["friendly_name"], "file_content": content},
        timeout=60,
    )
    return f"{device_name}.yaml"

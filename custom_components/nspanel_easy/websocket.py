"""Websocket API for the NSPanels sidebar page."""

from __future__ import annotations

import copy
from typing import Any

import voluptuous as vol
from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import async_response, require_admin, websocket_command
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntry, ConfigEntryChange, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.loader import async_get_integration, async_get_loaded_integration

from . import backup, custom_layout, custom_preview, ha_icons, old_profile, templates, unused_profiles, upstream
from . import custom_roompages as rp
from . import esphome_config as esp
from .blueprint_import import async_find
from .const import (
    API_VERSION,
    COMPAT_BLUEPRINT_VERSION,
    CONF_DEVICE_ID,
    CONF_KEPT_PROFILE,
    CONF_OVERRIDES,
    CONF_PROFILE_ID,
    DOMAIN,
    MIN_ESPHOME_VERSION,
    SIGNAL_PANELS_UPDATED,
)
from .coordinator import NSPanelCoordinator
from .custom_coordinator import CustomPanelCoordinator
from .custom_firmware import CONF_LANGUAGE, is_custom_model, rest_times
from .custom_layout import LayoutError
from .custom_release import CUSTOM_REF
from .firmware import get_manager
from .models import NSPanelConfigEntry
from .page import CONF_ADMIN_ONLY, PAGE_SETTINGS
from .preview import PAGES, async_get_preview_data, async_render, panel_entities
from .profiles import ProfileStore, async_get_profile_store
from .schema import EDITABLE_KEYS, GROUPS, SETTINGS_SCHEMA, editable
from .settings import BLANK, merge_settings, resolve_weather
from .utilities import CONF_UTILITIES

# The pages of both firmwares; which ones are drawn depends on the panel.
ALL_PAGES = list(dict.fromkeys([*PAGES, *custom_preview.PAGES]))


def _may_read(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> bool:
    """Everyone may read, unless an admin limited the page to admins."""
    settings = hass.data.get(PAGE_SETTINGS)
    if settings is not None and settings.admin_only and not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "The NSPanels page is limited to administrators")
        return False
    return True


@callback
def async_setup_websocket(hass: HomeAssistant) -> None:
    """Register the websocket commands of the sidebar page."""
    async_register_command(hass, ws_panels)
    async_register_command(hass, ws_subscribe)
    async_register_command(hass, ws_resync)
    async_register_command(hass, ws_display_upload)
    async_register_command(hass, ws_custom_layout)
    async_register_command(hass, ws_custom_layout_save)
    async_register_command(hass, ws_page_settings)
    async_register_command(hass, ws_page_settings_update)
    async_register_command(hass, ws_profiles)
    async_register_command(hass, ws_profiles_unused)
    async_register_command(hass, ws_profile_create)
    async_register_command(hass, ws_template_preview)
    async_register_command(hass, ws_backup)
    async_register_command(hass, ws_backup_restore)
    async_register_command(hass, ws_export_blueprint)
    async_register_command(hass, ws_profile_save)
    async_register_command(hass, ws_profile_delete)
    async_register_command(hass, ws_panel_diagnostics)
    async_register_command(hass, ws_import_list)
    async_register_command(hass, ws_import_apply)
    async_register_command(hass, ws_panel_get)
    async_register_command(hass, ws_panel_overrides)
    async_register_command(hass, ws_panel_reset)
    async_register_command(hass, ws_panel_set_profile)
    async_register_command(hass, ws_panel_old_profile)
    async_register_command(hass, ws_roomcontrol)
    async_register_command(hass, ws_preview_render)
    async_register_command(hass, ws_panel_live)
    async_register_command(hass, ws_panel_tap)
    async_register_command(hass, ws_panel_esphome)
    async_register_command(hass, ws_panel_esphome_addons)
    async_register_command(hass, ws_panel_esphome_restore)
    async_register_command(hass, ws_panel_esphome_create)
    async_register_command(hass, ws_builds)
    async_register_command(hass, ws_release_check)
    async_register_command(hass, ws_build_start)
    async_register_command(hass, ws_build_cancel)


def _panel(hass: HomeAssistant, entry: NSPanelConfigEntry) -> dict[str, Any]:
    """Describe one configured panel for the page."""
    device_id: str = entry.data[CONF_DEVICE_ID]
    device = dr.async_get(hass).async_get(device_id)
    area = ar.async_get(hass).async_get_area(device.area_id) if device and device.area_id else None
    floor = fr.async_get(hass).async_get_floor(area.floor_id) if area and area.floor_id else None
    coordinator: NSPanelCoordinator | None = entry.runtime_data if entry.state is ConfigEntryState.LOADED else None
    profile_id: str | None = entry.data.get(CONF_PROFILE_ID)
    profile_name = coordinator.profiles.name(profile_id) if coordinator else None
    return {
        "entry_id": entry.entry_id,
        "device_id": device_id,
        "name": (device.name_by_user or device.name) if device else entry.title,
        "area": area.name if area else None,
        "area_id": area.id if area else None,
        "floor": floor.name if floor else None,
        "floor_level": floor.level if floor else None,
        "firmware": device.sw_version if device else None,
        "tft_version": coordinator.tft_version if coordinator else None,
        "custom": device is not None and is_custom_model(device.model),
        "profile_id": profile_id,
        "profile_name": profile_name,
        "overrides": sorted(entry.options.get(CONF_OVERRIDES, {})),
        "state": entry.state.value,
        "loaded": coordinator is not None,
        "available": coordinator.available if coordinator else False,
        "compatibility": coordinator.compatibility if coordinator else "unknown",
        "last_settings_sent": coordinator.last_settings_sent.isoformat()
        if coordinator and coordinator.last_settings_sent
        else None,
        "last_event": coordinator.last_event.isoformat() if coordinator and coordinator.last_event else None,
        "api_version": coordinator.api_version if coordinator else None,
        "errors": coordinator.errors if coordinator else 0,
        # The release is NSPanel Easy's; the custom firmware has its own version numbers.
        "update_available": device is not None
        and not is_custom_model(device.model)
        and upstream.release(hass).newer_than(device.sw_version),
    }


@callback
def async_panels(hass: HomeAssistant) -> list[dict[str, Any]]:
    """All configured panels, sorted by name."""
    entries: list[NSPanelConfigEntry] = hass.config_entries.async_entries(DOMAIN)
    return sorted((_panel(hass, entry) for entry in entries), key=lambda p: str(p["name"]).casefold())


@websocket_command({vol.Required("type"): f"{DOMAIN}/panels"})
@callback
def ws_panels(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Return all panels."""
    if not _may_read(hass, connection, msg):
        return
    upstream.check_if_due(hass)
    connection.send_result(msg["id"], {"panels": async_panels(hass)})


@websocket_command({vol.Required("type"): f"{DOMAIN}/subscribe"})
@callback
def ws_subscribe(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Send all panels now and again after each change."""
    if not _may_read(hass, connection, msg):
        return

    version = str(async_get_loaded_integration(hass, DOMAIN).version)  # an open page of another version loads again

    @callback
    def _send() -> None:
        data = {"panels": async_panels(hass), "release": upstream.release(hass).as_dict(), "version": version}
        connection.send_message(event_message(msg["id"], data))

    upstream.check_if_due(hass)

    @callback
    def _entry_changed(_change: ConfigEntryChange, entry: ConfigEntry) -> None:
        if entry.domain == DOMAIN:
            _send()

    unsubs = [
        async_dispatcher_connect(hass, SIGNAL_PANELS_UPDATED, _send),
        async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed),
    ]

    @callback
    def _unsubscribe() -> None:
        for unsub in unsubs:
            unsub()

    connection.subscriptions[msg["id"]] = _unsubscribe
    connection.send_result(msg["id"])
    _send()


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/resync",
        vol.Required("entry_ids"): vol.All([str], vol.Length(min=1)),
    }
)
@require_admin
@async_response
async def ws_resync(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Send the settings again to the chosen panels; report the result per panel."""
    results: dict[str, str] = {}
    for entry_id in msg["entry_ids"]:
        entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            results[entry_id] = "not_found"
        elif entry.state is not ConfigEntryState.LOADED:
            results[entry_id] = "not_loaded"
        else:
            try:
                await entry.runtime_data.async_resync()
            except HomeAssistantError:
                results[entry_id] = "not_connected"
            else:
                results[entry_id] = "ok"
    connection.send_result(msg["id"], {"results": results})


@websocket_command({vol.Required("type"): f"{DOMAIN}/page/settings"})
@callback
def ws_page_settings(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """General settings of the page."""
    if not _may_read(hass, connection, msg):
        return
    connection.send_result(msg["id"], dict(hass.data[PAGE_SETTINGS].data))


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/page/settings/update",
        vol.Optional(CONF_ADMIN_ONLY): bool,
        vol.Optional(rp.CONF_ROOMCONTROL): [vol.In(rp.PARTS)],
    }
)
@require_admin
@async_response
async def ws_page_settings_update(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Change the general settings of the page (admins)."""
    settings = hass.data[PAGE_SETTINGS]
    await settings.async_update({key: value for key, value in msg.items() if key not in ("id", "type")})
    if rp.CONF_ROOMCONTROL in msg:
        for entry in _entries(hass):
            if _firmware(hass, entry) == custom_preview.CUSTOM:
                await _mark_stale(entry)
    connection.send_result(msg["id"], dict(settings.data))


def _entries(hass: HomeAssistant) -> list[NSPanelConfigEntry]:
    return hass.config_entries.async_entries(DOMAIN)


def _firmware(hass: HomeAssistant, entry: NSPanelConfigEntry) -> str:
    device = dr.async_get(hass).async_get(entry.data[CONF_DEVICE_ID])
    return custom_preview.CUSTOM if device and is_custom_model(device.model) else custom_preview.EASY


def _room(hass: HomeAssistant, entry: NSPanelConfigEntry) -> str:
    """The room name in the top bar of the custom firmware: the panel's area, else its name."""
    panel = _panel(hass, entry)
    return str(panel["area"] or panel["name"])


def _area_id(hass: HomeAssistant, entry: NSPanelConfigEntry) -> str | None:
    device = dr.async_get(hass).async_get(entry.data[CONF_DEVICE_ID])
    return device.area_id if device else None


def _loaded_entry(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> NSPanelConfigEntry | None:
    entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Panel not found")
        return None
    return entry


async def _mark_stale(entry: NSPanelConfigEntry) -> None:
    """Let a loaded panel fetch its settings again; ignored when it is offline."""
    if entry.state is ConfigEntryState.LOADED:
        await entry.runtime_data.async_mark_settings_stale()


@websocket_command({vol.Required("type"): f"{DOMAIN}/profiles"})
@async_response
async def ws_profiles(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """All profiles with their settings and the panels that use them."""
    if not _may_read(hass, connection, msg):
        return
    store = await async_get_profile_store(hass)
    profiles = [
        {
            "profile_id": profile_id,
            "name": profile["name"],
            "settings": editable(merge_settings(profile["settings"], {})),
            "panels": [e.entry_id for e in _entries(hass) if e.data.get(CONF_PROFILE_ID) == profile_id],
            "areas": store.areas(profile_id),
        }
        for profile_id, profile in store.profiles.items()
    ]
    profiles.sort(key=lambda p: str(p["name"]).casefold())
    connection.send_result(msg["id"], {"profiles": profiles, "groups": GROUPS})


@websocket_command({vol.Required("type"): f"{DOMAIN}/profiles/unused"})
@require_admin
@async_response
async def ws_profiles_unused(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The profiles without a panel, and whether another profile has the same settings (ADR 0052)."""
    store = await async_get_profile_store(hass)
    used = {str(e.data.get(CONF_PROFILE_ID)) for e in _entries(hass)}
    connection.send_result(msg["id"], {"profiles": unused_profiles.unused(store.profiles, used)})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/profiles/create",
        vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=64)),
        vol.Exclusive("copy_from", "source"): str,
        vol.Exclusive("template", "source"): vol.In(list(templates.TEMPLATES)),
        vol.Optional("area_id"): vol.Any(None, str),
    }
)
@require_admin
@async_response
async def ws_profile_create(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Create a profile: empty, as a copy of another, or from a template filled with an area's entities."""
    store = await async_get_profile_store(hass)
    if "copy_from" in msg and msg["copy_from"] not in store.profiles:
        connection.send_error(msg["id"], "not_found", "Profile not found")
        return
    if "template" in msg:
        settings = templates.build(hass, msg["template"], msg.get("area_id"))
    else:
        settings = store.get_settings(msg["copy_from"]) if "copy_from" in msg else {}
    profile_id = await store.async_create(msg["name"], settings)
    # A profile made for a room is that room's profile, unless the room already has one (ADR 0031).
    if "template" in msg and (area_id := msg.get("area_id")) and store.for_area(area_id) is None:
        await store.async_set_areas(profile_id, [area_id])
    connection.send_result(msg["id"], {"profile_id": profile_id})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/templates/preview",
        vol.Optional("template"): vol.Any(None, "", vol.In(list(templates.TEMPLATES))),
        vol.Optional("area_id"): vol.Any(None, str),
    }
)
@require_admin
@callback
def ws_template_preview(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The devices found in an area, the room type that fits it, and what a template would fill."""
    connection.send_result(msg["id"], templates.preview(hass, msg.get("template") or None, msg.get("area_id") or None))


def _refuse_screensaver(
    connection: ActiveConnection, msg: dict[str, Any], current: dict[str, Any], new: dict[str, Any]
) -> bool:
    """Refuse a change after which the screensaver never shows. What was already so does not stop another change."""
    idle, sleep = rest_times(new)
    if not 0 < sleep <= idle or rest_times(current) == (idle, sleep):
        return False
    connection.send_error(
        msg["id"],
        "screensaver_too_late",
        "The screensaver must start before the screen goes off: choose a shorter time",
    )
    return True


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/profiles/save",
        vol.Required("profile_id"): str,
        vol.Optional("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=64)),
        vol.Optional("settings"): SETTINGS_SCHEMA,
        vol.Optional("areas"): [str],
    }
)
@require_admin
@async_response
async def ws_profile_save(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Save a profile; every panel with it fetches its settings again."""
    store = await async_get_profile_store(hass)
    profile_id = msg["profile_id"]
    if profile_id not in store.profiles:
        connection.send_error(msg["id"], "not_found", "Profile not found")
        return
    current = merge_settings(store.get_settings(profile_id), {})
    if _refuse_screensaver(connection, msg, current, merge_settings(current, msg.get("settings"))):
        return
    if "name" in msg:
        await store.async_rename(profile_id, msg["name"])
    if msg.get("settings"):
        await store.async_update_settings(profile_id, msg["settings"])
    if "areas" in msg:
        await store.async_set_areas(profile_id, msg["areas"])
    connection.send_result(msg["id"], {"settings": editable(merge_settings(store.get_settings(profile_id), {}))})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/profiles/delete",
        vol.Required("profile_id"): str,
        vol.Optional("move_to"): str,
    }
)
@require_admin
@async_response
async def ws_profile_delete(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Delete a profile; panels that use it move to "move_to" first (required when there are any)."""
    store = await async_get_profile_store(hass)
    profile_id = msg["profile_id"]
    move_to = msg.get("move_to")
    if profile_id not in store.profiles or (move_to is not None and move_to not in store.profiles):
        connection.send_error(msg["id"], "not_found", "Profile not found")
        return
    users = [e for e in _entries(hass) if e.data.get(CONF_PROFILE_ID) == profile_id]
    if users and (move_to is None or move_to == profile_id):
        connection.send_error(msg["id"], "in_use", f"{len(users)} panels use this profile; choose another for them")
        return
    for entry in users:
        hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_PROFILE_ID: move_to})
        await _mark_stale(entry)
    await store.async_delete(profile_id)
    connection.send_result(msg["id"], {"moved": [e.entry_id for e in users]})


def _panel_settings(entry: NSPanelConfigEntry, profile_settings: dict[str, Any]) -> dict[str, Any]:
    overrides = entry.options.get(CONF_OVERRIDES, {})
    return {
        "entry_id": entry.entry_id,
        "profile_id": entry.data.get(CONF_PROFILE_ID),
        "profile": editable(merge_settings(profile_settings, {})),
        "overrides": editable(overrides),
        "effective": editable(merge_settings(profile_settings, overrides)),
    }


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/get", vol.Required("entry_id"): str})
@async_response
async def ws_panel_get(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """A panel's profile settings, its overrides and the result."""
    if not _may_read(hass, connection, msg) or (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    store = await async_get_profile_store(hass)
    result = _panel_settings(entry, store.get_settings(entry.data.get(CONF_PROFILE_ID)))
    connection.send_result(msg["id"], {**result, "old_profile": _old_profile(hass, store, entry)})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/overrides",
        vol.Required("entry_id"): str,
        vol.Optional("set", default=dict): SETTINGS_SCHEMA,
        vol.Optional("reset", default=list): [vol.In(EDITABLE_KEYS)],
    }
)
@require_admin
@async_response
async def ws_panel_overrides(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Set overrides of one panel, or put settings back to the profile ("reset")."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    overrides = dict(entry.options.get(CONF_OVERRIDES, {}))
    for key in msg["reset"]:
        overrides.pop(key, None)
    overrides.update(msg["set"])
    store = await async_get_profile_store(hass)
    profile = store.get_settings(entry.data.get(CONF_PROFILE_ID))
    current = merge_settings(profile, entry.options.get(CONF_OVERRIDES))
    if _refuse_screensaver(connection, msg, current, merge_settings(profile, overrides)):
        return
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_OVERRIDES: overrides})
    await _mark_stale(entry)
    connection.send_result(msg["id"], _panel_settings(entry, profile))


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/reset", vol.Required("entry_id"): str})
@require_admin
@async_response
async def ws_panel_reset(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Empty one panel: its own settings go and it leaves its profile, which stays as it is (ADR 0050)."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    store = await async_get_profile_store(hass)
    current = merge_settings(store.get_settings(entry.data.get(CONF_PROFILE_ID)), entry.options.get(CONF_OVERRIDES))
    language = {CONF_LANGUAGE: current[CONF_LANGUAGE]} if CONF_LANGUAGE in current else {}  # or the date turns English
    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, CONF_PROFILE_ID: None},
        options={**entry.options, CONF_OVERRIDES: {**copy.deepcopy(BLANK), **language}},
    )
    await _mark_stale(entry)
    connection.send_result(msg["id"], _panel_settings(entry, {}))


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/set_profile",
        vol.Required("entry_ids"): vol.All([str], vol.Length(min=1)),
        vol.Required("profile_id"): str,
        vol.Optional("clear_overrides", default=False): bool,
    }
)
@require_admin
@async_response
async def ws_panel_set_profile(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Give one or more panels a profile; their own settings stay unless "clear_overrides"."""
    store = await async_get_profile_store(hass)
    if msg["profile_id"] not in store.profiles:
        connection.send_error(msg["id"], "not_found", "Profile not found")
        return
    results: dict[str, str] = {}
    for entry_id in msg["entry_ids"]:
        entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            results[entry_id] = "not_found"
            continue
        overrides = {} if msg["clear_overrides"] else dict(entry.options.get(CONF_OVERRIDES, {}))
        if entry.data.get(CONF_PROFILE_ID) is None:  # emptied: what the reset stored follows the profile again
            same = store.get_settings(msg["profile_id"])
            overrides = {k: v for k, v in overrides.items() if v not in (BLANK.get(k), same.get(k))}
        hass.config_entries.async_update_entry(
            entry,
            data={**entry.data, CONF_PROFILE_ID: msg["profile_id"]},
            options={**entry.options, CONF_OVERRIDES: overrides},
        )
        await _mark_stale(entry)
        results[entry_id] = "ok"
    connection.send_result(msg["id"], {"results": results})


def _is_custom(hass: HomeAssistant, entry: NSPanelConfigEntry) -> bool:
    device = dr.async_get(hass).async_get(entry.data[CONF_DEVICE_ID])
    return device is not None and is_custom_model(device.model)


def _old_profile(hass: HomeAssistant, store: ProfileStore, entry: NSPanelConfigEntry) -> dict[str, Any] | None:
    """The question about the profile of NSPanel Easy that a panel on the custom firmware still has (ADR 0049)."""
    profile_id = entry.data.get(CONF_PROFILE_ID)
    profile = store.profiles.get(profile_id or "")
    if (
        profile is None
        or entry.data.get(CONF_KEPT_PROFILE) == profile_id
        or not _is_custom(hass, entry)
        or not old_profile.is_old(profile)
    ):
        return None
    others = [e for e in _entries(hass) if e.data.get(CONF_PROFILE_ID) == profile_id and e is not entry]
    lost = old_profile.lost(merge_settings(profile["settings"], entry.options.get(CONF_OVERRIDES)))
    return {
        "name": profile["name"],
        "lost": [*lost, *["blueprint"] * ("blueprint" in profile)],
        "custom": [_panel(hass, e)["name"] for e in others if _is_custom(hass, e)],
        "easy": [_panel(hass, e)["name"] for e in others if not _is_custom(hass, e)],
    }


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/old_profile",
        vol.Required("entry_id"): str,
        vol.Required("profile_id"): str,  # the profile the person was asked about
        vol.Required("action"): vol.In(["replace", "keep"]),
        vol.Optional("move_to"): str,
    }
)
@require_admin
@async_response
async def ws_panel_old_profile(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Replace the NSPanel Easy profile of a panel that moved to the custom firmware, or keep it and stop asking.

    Without "move_to" a new profile gets what works on the custom firmware, for all such panels with the old one; with
    it only this panel moves. The old profile is deleted, unless another panel still uses it.
    """
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    store = await async_get_profile_store(hass)
    old = msg["profile_id"]
    move_to = msg.get("move_to")
    if entry.data.get(CONF_PROFILE_ID) != old or _old_profile(hass, store, entry) is None:
        connection.send_error(msg["id"], "changed", "The panel has another profile by now")
        return
    if move_to is not None and (move_to == old or move_to not in store.profiles):
        connection.send_error(msg["id"], "not_found", "Profile not found")
        return
    users = [e for e in _entries(hass) if e.data.get(CONF_PROFILE_ID) == old]
    if msg["action"] == "keep":
        for user in users:
            if _is_custom(hass, user):
                hass.config_entries.async_update_entry(user, data={**user.data, CONF_KEPT_PROFILE: old})
        connection.send_result(msg["id"], {"profile_id": old, "deleted": False})
        return
    movers = [e for e in users if _is_custom(hass, e)] if move_to is None else [entry]
    deleted = len(movers) == len(users)
    if move_to is None:
        name = store.name(old) if deleted else str(_panel(hass, entry)["name"])[:64]
        move_to = await store.async_create(name, old_profile.clean(store.get_settings(old)))
        if deleted:
            await store.async_set_areas(move_to, store.areas(old))
    base = store.get_settings(move_to)
    for mover in movers:
        # An own utilities page stays when the profile has one: without it the panel would get the profile's
        own = mover.options.get(CONF_OVERRIDES, {})
        overrides = old_profile.clean(own)
        if CONF_UTILITIES in own and CONF_UTILITIES in base:
            overrides[CONF_UTILITIES] = own[CONF_UTILITIES]
        hass.config_entries.async_update_entry(
            mover,
            data={**mover.data, CONF_PROFILE_ID: move_to},
            options={**mover.options, CONF_OVERRIDES: overrides},
        )
        await _mark_stale(mover)
    if deleted:
        await store.async_delete(old)
    connection.send_result(msg["id"], {"profile_id": move_to, "deleted": deleted})


async def _source(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> tuple[dict[str, Any], list[NSPanelConfigEntry]] | None:
    """The settings of a panel or a profile, with the unsaved ones on top, and the panels that use them."""
    store = await async_get_profile_store(hass)
    base: dict[str, Any] = merge_settings({}, {})
    users: list[NSPanelConfigEntry] = []
    if "entry_id" in msg:
        if (entry := _loaded_entry(hass, connection, msg)) is None:
            return None
        users = [entry]
        base = merge_settings(
            store.get_settings(entry.data.get(CONF_PROFILE_ID)), entry.options.get(CONF_OVERRIDES, {})
        )
    elif "profile_id" in msg:
        if msg["profile_id"] not in store.profiles:
            connection.send_error(msg["id"], "not_found", "Profile not found")
            return None
        base = merge_settings(store.get_settings(msg["profile_id"]), {})
        users = [e for e in _entries(hass) if e.data.get(CONF_PROFILE_ID) == msg["profile_id"]]
    return {**base, **msg.get("settings", {})}, users


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/roomcontrol",
        vol.Exclusive("entry_id", "source"): str,
        vol.Exclusive("profile_id", "source"): str,
        vol.Optional("settings"): SETTINGS_SCHEMA,
    }
)
@async_response
async def ws_roomcontrol(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """What RoomControl fills in on the panels with these settings, to hide or move (ADR 0041)."""
    if not _may_read(hass, connection, msg) or (found := await _source(hass, connection, msg)) is None:
        return
    settings, users = found
    areas = list(dict.fromkeys(_area_id(hass, e) for e in users if _firmware(hass, e) == custom_preview.CUSTOM))
    if not users and "profile_id" in msg:
        areas = list((await async_get_profile_store(hass)).areas(msg["profile_id"]))
    icons = await ha_icons.async_load(hass)
    shown: list[dict[str, Any]] = []
    if areas or not users:
        shown = rp.overview(hass, settings, areas, lambda entity: ha_icons.ha_icon(hass, entity, "", icons))
    connection.send_result(msg["id"], {"parts": shown, "rooms": len(areas)})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/preview/render",
        vol.Required("page"): vol.In(ALL_PAGES),
        vol.Exclusive("entry_id", "source"): str,
        vol.Exclusive("profile_id", "source"): str,
        vol.Optional("settings"): SETTINGS_SCHEMA,
        vol.Optional("firmware"): vol.In(custom_preview.FIRMWARES),
    }
)
@async_response
async def ws_preview_render(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The panel screen for a panel or profile, optionally with unsaved settings on top.

    A profile can serve panels with both firmwares: "firmwares" says which ones, "firmware" chooses (ADR 0032).
    """
    if not _may_read(hass, connection, msg):
        return
    if (found := await _source(hass, connection, msg)) is None:
        return
    settings, users = found
    source: NSPanelConfigEntry | None = None
    # A profile without panels can be meant for any firmware in the house.
    firmwares = sorted({_firmware(hass, e) for e in users or _entries(hass)}, reverse=True) or [custom_preview.EASY]
    firmware = msg.get("firmware")
    if firmware not in firmwares:
        firmware = _firmware(hass, users[0]) if users else firmwares[0]
    # The panel's own parts (temperature, relays) come from the first panel with the profile and this firmware.
    source = next((e for e in users if _firmware(hass, e) == firmware), None)
    if firmware == custom_preview.CUSTOM:
        settings = rp.apply(hass, settings, _area_id(hass, source) if source else None)
        own: dict[str, Any] = (
            {
                **panel_entities(hass, source.data[CONF_DEVICE_ID], settings),
                "room": _room(hass, source),
                **custom_preview.panel_firmware(hass, source.data[CONF_DEVICE_ID]),
            }
            if source
            else {}
        )
        if isinstance(coordinator := getattr(source, "runtime_data", None), CustomPanelCoordinator):
            own["wakeups"] = coordinator.wakeups or []
        packs = custom_preview.packs(own)  # older firmware fills the places of home in order
        own["editor"] = True
        weather = resolve_weather(settings, sorted(hass.states.async_entity_ids("weather")))
        page = msg["page"] if custom_preview.drawable(settings, msg["page"], weather) else "home"
        try:
            render = await custom_preview.async_render(hass, settings, page, panel=own)
        except LayoutError as err:
            connection.send_error(msg["id"], "unavailable", str(err))
            return
        pages = custom_preview.editor_pages(settings, weather)
        shown = {"firmware": firmware, "firmwares": firmwares, "pages": pages, "packs": packs}
        connection.send_result(msg["id"], {**render, **shown, "pull": custom_preview.pull_page(settings, own)})
        return
    data = await async_get_preview_data(hass)
    panel: dict[str, Any] = {}
    if source is not None:
        panel = {**panel_entities(hass, source.data[CONF_DEVICE_ID], settings)}
        panel["online"] = source.state is ConfigEntryState.LOADED and source.runtime_data.available
        if source.state is ConfigEntryState.LOADED:
            panel["chips_buttons"] = source.runtime_data.chips_on_button_pages
    page = msg["page"] if msg["page"] in PAGES else "home"
    render = await async_render(hass, data, settings, page, panel=panel)
    connection.send_result(msg["id"], {**render, "firmware": firmware, "firmwares": firmwares})


async def _custom_live(
    hass: HomeAssistant, entry: NSPanelConfigEntry, online: bool, number: str | None, asked: str | None
) -> dict[str, Any]:
    """The live view of a panel with the custom firmware, which reports its pages by number (ADR 0032)."""
    page = custom_preview.PAGE_NAMES.get(number, number) if number else None
    result: dict[str, Any] = {"online": online, "page": page, "render": None}
    if not online:
        return result
    store = await async_get_profile_store(hass)
    settings = merge_settings(
        store.get_settings(entry.data.get(CONF_PROFILE_ID)), entry.options.get(CONF_OVERRIDES, {})
    )
    settings = rp.apply(hass, settings, _area_id(hass, entry))
    panel: dict[str, Any] = {**panel_entities(hass, entry.data[CONF_DEVICE_ID], settings)}
    panel["room"] = _room(hass, entry)
    panel |= custom_preview.panel_firmware(hass, entry.data[CONF_DEVICE_ID])
    if isinstance(entry.runtime_data, CustomPanelCoordinator):
        panel["wakeups"] = entry.runtime_data.wakeups
    weather = resolve_weather(settings, sorted(hass.states.async_entity_ids("weather")))
    result["pages"] = custom_preview.live_pages(settings, panel, weather)
    result["pull"] = custom_preview.pull_page(settings, panel)
    opened = str(getattr(entry.runtime_data, "details_entity", None) or "")  # a page opened from a tile
    if page == "climate" and page not in (*result["pages"], result["pull"]) and not opened.startswith("climate."):
        page = result["page"] = "thermostat"  # the thermostat on the panel itself has the same number
    shown = asked or page or "home"
    # A page that opens from a button is only drawn with the entity that the panel shows on it
    known = shown not in (custom_preview.DETAILS, custom_preview.COVER) or (shown == page and opened)
    if known and custom_preview.draws(shown, panel):
        if isinstance(entry.runtime_data, CustomPanelCoordinator):
            panel["timer"] = entry.runtime_data.kitchen_timer
            panel["stopwatch"] = entry.runtime_data.stopwatch
        if shown == page:
            panel["entity"] = opened
        try:
            result["render"] = await custom_preview.async_render(hass, settings, shown, panel=panel)
        except LayoutError:
            result["error"] = "layout"
    return result


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/live",
        vol.Required("entry_id"): str,
        vol.Optional("page"): vol.In(ALL_PAGES),
    }
)
@async_response
async def ws_panel_live(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """What a panel shows right now: the page it last reported, drawn with its settings and the current states.

    With "page" another page is drawn (swiping on the NSPanels page); the real panel stays on its page.
    """
    if not _may_read(hass, connection, msg):
        return
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    loaded = entry.state is ConfigEntryState.LOADED
    online = loaded and entry.runtime_data.available
    page = entry.runtime_data.current_page if loaded else None
    if _firmware(hass, entry) == custom_preview.CUSTOM:
        connection.send_result(msg["id"], await _custom_live(hass, entry, online, page, msg.get("page")))
        return
    result: dict[str, Any] = {"online": online, "page": page, "render": None}
    shown = msg.get("page") or page or "home"
    if online and shown in PAGES:
        store = await async_get_profile_store(hass)
        settings = merge_settings(
            store.get_settings(entry.data.get(CONF_PROFILE_ID)), entry.options.get(CONF_OVERRIDES, {})
        )
        panel = {
            **panel_entities(hass, entry.data[CONF_DEVICE_ID], settings),
            "online": True,
            "chips_buttons": entry.runtime_data.chips_on_button_pages,
            # The details page entity only goes with the page the panel shows.
            "entity": entry.runtime_data.current_entity if shown == page else None,
        }
        data = await async_get_preview_data(hass)
        result["render"] = await async_render(hass, data, settings, shown, panel=panel)
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/tap",
        vol.Required("entry_id"): str,
        vol.Required("page"): vol.In(ALL_PAGES),
        vol.Required("name"): str,
        vol.Optional("hold", default=False): bool,
    }
)
@async_response
async def ws_panel_tap(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """A tap on the drawn screen: does what the same tap on the panel does (everyone who may see the page)."""
    if not _may_read(hass, connection, msg):
        return
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    if entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_loaded", "Panel not loaded")
        return
    result = await entry.runtime_data.async_remote_tap(msg["page"], msg["name"], msg["hold"])
    connection.send_result(msg["id"], result)


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/esphome", vol.Required("entry_id"): str})
@require_admin
@async_response
async def ws_panel_esphome(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The panel's ESPHome configuration, read through the ESPHome dashboard (admins)."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    if entry.state is ConfigEntryState.LOADED:
        result = await entry.runtime_data.async_read_esphome()
    else:
        result = await esp.async_panel_config(hass, entry.data[CONF_DEVICE_ID], None)
    connection.send_result(msg["id"], result)


def _prefix(entry: NSPanelConfigEntry) -> str | None:
    return entry.runtime_data.prefix if entry.state is ConfigEntryState.LOADED else None


async def _esphome_change(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any], entry: NSPanelConfigEntry, change: Any
) -> None:
    try:
        changed = await change
    except esp.AddonError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    except esp.DashboardError as err:
        connection.send_error(msg["id"], "dashboard", str(err))
        return
    result = await esp.async_panel_config(hass, entry.data[CONF_DEVICE_ID], _prefix(entry))
    connection.send_result(msg["id"], {**result, "changed": changed is not False})


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/esphome/addons",
        vol.Required("entry_id"): str,
        vol.Required("addons"): {str: bool},
        vol.Optional("substitutions", default={}): {str: str},
    }
)
@require_admin
@async_response
async def ws_panel_esphome_addons(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Switch NSPanel Easy add-ons (and the climate relays) in the panel's ESPHome YAML (admins)."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    change = esp.async_update_addons(
        hass, entry.data[CONF_DEVICE_ID], _prefix(entry), msg["addons"], msg["substitutions"]
    )
    await _esphome_change(hass, connection, msg, entry, change)


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/esphome/restore", vol.Required("entry_id"): str})
@require_admin
@async_response
async def ws_panel_esphome_restore(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Put the last kept copy of the panel's ESPHome YAML back (admins)."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    await _esphome_change(
        hass, connection, msg, entry, esp.async_restore(hass, entry.data[CONF_DEVICE_ID], _prefix(entry))
    )


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/panel/esphome/create",
        vol.Required("entry_id"): str,
        vol.Required("language"): str,
        vol.Optional("addons", default={}): {str: bool},
        vol.Optional("substitutions", default={}): {str: str},
    }
)
@require_admin
@async_response
async def ws_panel_esphome_create(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Write an ESPHome configuration for a panel the dashboard has none for (admins)."""
    if (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    change = esp.async_create_config(
        hass, entry.data[CONF_DEVICE_ID], _prefix(entry), msg["language"], msg["addons"], msg["substitutions"]
    )
    await _esphome_change(hass, connection, msg, entry, change)


@websocket_command({vol.Required("type"): f"{DOMAIN}/release/check"})
@require_admin
@async_response
async def ws_release_check(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Look up the newest NSPanel Easy release now (admins)."""
    connection.send_result(msg["id"], (await upstream.async_check(hass)).as_dict())


@websocket_command({vol.Required("type"): f"{DOMAIN}/builds"})
@callback
def ws_builds(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The last firmware build of every panel (progress, phase, the last lines of output)."""
    if not _may_read(hass, connection, msg):
        return
    builds = get_manager(hass).builds
    connection.send_result(msg["id"], {entry_id: build.as_dict() for entry_id, build in builds.items()})


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/build/start", vol.Required("entry_ids"): [str]})
@require_admin
@async_response
async def ws_build_start(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Build and install the firmware of the chosen panels (the Device Builder queues them); result per panel."""
    manager = get_manager(hass)
    results: dict[str, str] = {}
    for entry_id in msg["entry_ids"]:
        entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            results[entry_id] = "not_found"
            continue
        try:
            await manager.async_start(entry_id, entry.data[CONF_DEVICE_ID], _prefix(entry))
        except esp.AddonError as err:
            results[entry_id] = str(err)
        except Exception:  # the dashboard is another process; any other failure means unreachable
            results[entry_id] = "unreachable"
        else:
            results[entry_id] = "started"
    connection.send_result(msg["id"], {"results": results})


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/display/upload", vol.Required("entry_ids"): [str]})
@require_admin
@async_response
async def ws_display_upload(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Put the display file on the chosen panels (custom firmware, served by Home Assistant); result per panel."""
    results: dict[str, str] = {}
    for entry_id in msg["entry_ids"]:
        entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
            results[entry_id] = "not_found"
            continue
        results[entry_id] = await entry.runtime_data.async_upload_display()
    connection.send_result(msg["id"], {"results": results, "release": CUSTOM_REF})


@websocket_command({vol.Required("type"): f"{DOMAIN}/custom/layout"})
@require_admin
@async_response
async def ws_custom_layout(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The custom firmware's layout with the changes made in the HMI editor."""
    try:
        layout = await custom_layout.async_layout(hass)
    except custom_layout.LayoutError as err:
        connection.send_error(msg["id"], "unavailable", str(err))
        return
    overrides = await custom_layout.async_overrides(hass)
    connection.send_result(
        msg["id"],
        {"layout": layout, "overrides": overrides, "problems": custom_layout.check(layout, overrides)},
    )


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/custom/layout/save",
        vol.Required("overrides"): {str: {vol.In(custom_layout.EDITABLE): vol.Any(int, str)}},
    }
)
@require_admin
@async_response
async def ws_custom_layout_save(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Keep the editor's changes when they would build; answer the overrides.json for the firmware."""
    try:
        layout = await custom_layout.async_layout(hass)
    except custom_layout.LayoutError as err:
        connection.send_error(msg["id"], "unavailable", str(err))
        return
    overrides = custom_layout.clean(layout, msg["overrides"])
    if problems := custom_layout.check(layout, overrides):
        connection.send_error(msg["id"], "invalid", "; ".join(problems))
        return
    await custom_layout.async_save(hass, overrides)
    connection.send_result(msg["id"], {"overrides": overrides, "file": custom_layout.overrides_file(overrides)})


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/build/cancel", vol.Required("entry_id"): str})
@require_admin
@async_response
async def ws_build_cancel(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Stop a running build or install."""
    try:
        await get_manager(hass).async_cancel(msg["entry_id"])
    except esp.AddonError as err:
        connection.send_error(msg["id"], "invalid", str(err))
        return
    connection.send_result(msg["id"], {})


@websocket_command({vol.Required("type"): f"{DOMAIN}/panel/diagnostics", vol.Required("entry_id"): str})
@callback
def ws_panel_diagnostics(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Versions, status and the recent happenings of one panel."""
    if not _may_read(hass, connection, msg) or (entry := _loaded_entry(hass, connection, msg)) is None:
        return
    device = dr.async_get(hass).async_get(entry.data[CONF_DEVICE_ID])
    runtime = entry.runtime_data.diagnostics() if entry.state is ConfigEntryState.LOADED else None
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "state": entry.state.value,
            "model": device.model if device else None,
            "firmware": device.sw_version if device else None,
            "contract": {
                "blueprint_version": COMPAT_BLUEPRINT_VERSION,
                "min_esphome_version": ".".join(map(str, MIN_ESPHOME_VERSION)),
                "api_version": ".".join(map(str, API_VERSION)),
            },
            "runtime": runtime,
        },
    )


@websocket_command({vol.Required("type"): f"{DOMAIN}/import/blueprints"})
@require_admin
@async_response
async def ws_import_list(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The NSPanel Easy blueprint automations that can be taken over."""
    found = await async_find(hass)
    profiles = (await async_get_profile_store(hass)).profiles
    hidden = ("settings", "inputs")
    connection.send_result(
        msg["id"],
        {
            "automations": [
                {k: v for k, v in a.items() if k not in hidden}
                | {"profile": unused_profiles.taken_as(profiles, a["automation_id"])}
                for a in found
            ]
        },
    )


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/import/blueprints/apply",
        vol.Required("automation_ids"): vol.All([str], vol.Length(min=1)),
        vol.Optional("assign", default=True): bool,
        vol.Optional("disable", default=False): bool,
    }
)
@require_admin
@async_response
async def ws_import_apply(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Make profiles from blueprint automations; identical settings share one profile.

    Taking over again what did not change gives the profile of the first time, not a second one (ADR 0052).
    With "assign" the panels of the automations get their profile (their own settings removed); with
    "disable" the automations are turned off, so they no longer act on the panels next to the integration.
    """
    wanted = set(msg["automation_ids"])
    chosen = [a for a in await async_find(hass) if a["automation_id"] in wanted]
    if not chosen:
        connection.send_error(msg["id"], "not_found", "No NSPanel Easy blueprint automation found")
        return
    groups: list[list[dict[str, Any]]] = []
    for automation in chosen:
        group = next((g for g in groups if g[0]["settings"] == automation["settings"]), None)
        if group is None:
            groups.append([automation])
        else:
            group.append(automation)
    store = await async_get_profile_store(hass)
    profiles = []
    for group in groups:
        name = group[0]["name"][:64] if len(group) == 1 else f"{group[0]['name'][:56]} (+{len(group) - 1})"
        blueprint = {
            "automations": {a["automation_id"]: {"name": a["name"], "inputs": a["inputs"]} for a in group},
        }
        profile_id = unused_profiles.same_import(store.profiles, group)
        if profile_id is None:
            name = unused_profiles.free_name(store.profiles, name)
            profile_id = await store.async_create(name, group[0]["settings"], blueprint)
        panels = []
        if msg["assign"]:
            for automation in group:
                entry: NSPanelConfigEntry | None = (
                    hass.config_entries.async_get_entry(automation["entry_id"]) if automation["entry_id"] else None
                )
                if entry is None:
                    continue
                hass.config_entries.async_update_entry(
                    entry,
                    data={**entry.data, CONF_PROFILE_ID: profile_id},
                    options={**entry.options, CONF_OVERRIDES: {}},
                )
                await _mark_stale(entry)
                panels.append(entry.entry_id)
        profiles.append(
            {
                "profile_id": profile_id,
                "name": store.name(profile_id),
                "automations": [a["automation_id"] for a in group],
                "panels": panels,
            }
        )
    disabled = []
    if msg["disable"]:
        targets = [a["entity_id"] for a in chosen if a["entity_id"] and a["enabled"]]
        if targets:
            await hass.services.async_call("automation", "turn_off", {"entity_id": targets}, blocking=True)
            disabled = targets
    connection.send_result(msg["id"], {"profiles": profiles, "disabled": disabled})


@websocket_command({vol.Required("type"): f"{DOMAIN}/backup"})
@require_admin
@async_response
async def ws_backup(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """The integration's backup: profiles and, per panel, its profile and own settings."""
    integration = await async_get_integration(hass, DOMAIN)
    connection.send_result(msg["id"], await backup.async_backup(hass, str(integration.version)))


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/backup/restore",
        vol.Required("backup"): dict,
        vol.Optional("replace", default=False): bool,
    }
)
@require_admin
@async_response
async def ws_backup_restore(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Put a backup back; the panels it names fetch their settings again."""
    try:
        result = await backup.async_restore(hass, msg["backup"], msg["replace"])
    except vol.Invalid as err:
        connection.send_error(msg["id"], "invalid_backup", str(err))
        return
    for entry_id in result["panels"]:
        if (entry := hass.config_entries.async_get_entry(entry_id)) is not None:
            await _mark_stale(entry)
    connection.send_result(msg["id"], result)


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/export/blueprint",
        vol.Optional("entry_ids"): [str],
    }
)
@require_admin
@async_response
async def ws_export_blueprint(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Blueprint automations for the panels (YAML), to go back to the NSPanel Easy blueprint."""
    connection.send_result(msg["id"], await backup.async_blueprint_export(hass, msg.get("entry_ids")))

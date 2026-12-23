"""Actions of the NSPanel Control integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .models import NSPanelConfigEntry

SERVICE_RESYNC = "resync"
SERVICE_NOTIFY = "notify"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
EVENT_MESSAGE_CLOSED = f"{DOMAIN}_message_closed"
LEVELS = ("info", "warning", "doorbell", "alarm")
# Priority when the call gives none: an alarm before the doorbell before a warning before information.
LEVEL_PRIORITY = {"info": 10, "warning": 50, "doorbell": 70, "alarm": 90}

RESYNC_SCHEMA = vol.Schema({vol.Required(ATTR_CONFIG_ENTRY_ID): cv.string})
NOTIFY_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): vol.All(cv.ensure_list, [cv.string]),
        vol.Required("title"): cv.string,
        vol.Optional("message", default=""): cv.string,
        vol.Optional("level", default="info"): vol.In(LEVELS),
        vol.Optional("priority"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
        vol.Optional("timeout", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=86400)),
        vol.Optional("beep"): cv.boolean,
        vol.Optional("action", default=""): cv.string,
        vol.Optional("id", default=""): cv.string,
    }
)


def message(data: dict[str, Any]) -> dict[str, Any]:
    """The message of a `notify` call, with the level's priority and sound when the call gives none."""
    level = data.get("level", "info")
    return {
        "title": data["title"],
        "message": data.get("message", ""),
        "level": level,
        "priority": data.get("priority", LEVEL_PRIORITY[level]),
        "timeout_s": data.get("timeout", 0),
        "beep": data.get("beep", level in ("doorbell", "alarm")),
        "action": data.get("action", ""),
        "notify_id": data.get("id", ""),
    }


def _get_entry(hass: HomeAssistant, entry_id: str) -> NSPanelConfigEntry:
    entry: NSPanelConfigEntry | None = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_found",
            translation_placeholders={"entry_id": entry_id},
        )
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_loaded",
            translation_placeholders={"entry_id": entry_id},
        )
    return entry


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""

    async def _resync(call: ServiceCall) -> None:
        entry = _get_entry(hass, call.data[ATTR_CONFIG_ENTRY_ID])
        await entry.runtime_data.async_resync()

    hass.services.async_register(DOMAIN, SERVICE_RESYNC, _resync, schema=RESYNC_SCHEMA)

    async def _notify(call: ServiceCall) -> None:
        """A message to the panels given, or to all loaded panels."""
        if ids := call.data.get(ATTR_CONFIG_ENTRY_ID):
            entries = [_get_entry(hass, entry_id) for entry_id in ids]
        else:
            entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
        msg = message(dict(call.data))
        for entry in entries:
            await entry.runtime_data.async_notify(msg)

    hass.services.async_register(DOMAIN, SERVICE_NOTIFY, _notify, schema=NOTIFY_SCHEMA)

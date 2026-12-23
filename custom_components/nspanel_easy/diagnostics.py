"""Diagnostics of the NSPanel Control integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import API_VERSION, COMPAT_BLUEPRINT_VERSION, MIN_ESPHOME_VERSION
from .entity_pages import CONF_QRCODE
from .models import NSPanelConfigEntry

TO_REDACT = {"latitude", "longitude"}
REDACTED = "**REDACTED**"


def _redact_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Settings without location and without the QR code text, which often holds a WiFi password."""
    result: dict[str, Any] = async_redact_data(settings, TO_REDACT)
    qrcode = result.get(CONF_QRCODE)
    if isinstance(qrcode, dict) and qrcode.get("value"):
        result[CONF_QRCODE] = {**qrcode, "value": REDACTED}
    return result


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: NSPanelConfigEntry) -> dict[str, Any]:
    """Diagnostics for one panel."""
    coordinator = entry.runtime_data
    device = dr.async_get(hass).async_get(coordinator.device_id)
    return {
        "entry": {"data": dict(entry.data), "options": async_redact_data(dict(entry.options), TO_REDACT)},
        "device": {
            "model": device.model if device else None,
            "sw_version": device.sw_version if device else None,
        },
        "contract": {
            "blueprint_version": COMPAT_BLUEPRINT_VERSION,
            "min_esphome_version": ".".join(map(str, MIN_ESPHOME_VERSION)),
            "api_version": ".".join(map(str, API_VERSION)),
        },
        "state": {**coordinator.diagnostics(), "profile": coordinator.profiles.name(coordinator.profile_id)},
        "settings": _redact_settings(coordinator.settings),
    }

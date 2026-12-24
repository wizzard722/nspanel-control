"""Entity details pages (light, cover, fan, climate, media, ...), as the blueprint drives them.

A long press on a button (or a tap on an entity that only has a details page) asks the panel to open the
details page of the entity (``entity_details_show``). The panel reports the page change with the entity, and
the integration sends a snapshot of the entity (``entity_snapshot``): its state, name and the attributes the
page needs; the firmware draws the page from it (upstream issue #636). While the page stays open, each change
of the entity sends a new snapshot. What the user does on the page comes back as ``action_call`` events.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .panel_hardware import Call
from .settings import is_entity

CONF_TAP_BEHAVIOR = "button_tap_behavior"
TAP_TOGGLE = "toggle"
TAP_DETAILS = "details_when_adjustable"

# Details page per entity domain (blueprint page_entity_domains).
DETAIL_PAGES: dict[str, str] = {
    "light": "light",
    "cover": "cover",
    "fan": "fan",
    "media_player": "media_player",
    "alarm_control_panel": "alarm",
    "climate": "climate",
    "button": "button",
    "input_button": "button",
    "switch": "switch",
    "input_boolean": "switch",
    "humidifier": "water_heater",
    "water_heater": "water_heater",
    "select": "select",
    "input_select": "select",
    "timer": "timer",
    "vacuum": "vacuum",
    "lawn_mower": "vacuum",
}
PAGES = frozenset(DETAIL_PAGES.values())
# Domains whose only use on the panel is their details page (a tap opens it).
DETAILED_ONLY = frozenset(
    {"alarm_control_panel", "climate", "input_select", "lawn_mower", "media_player", "select", "vacuum", "water_heater"}
)

_ICON = ["icon", "device_class"]
# Attributes each domain sends in a snapshot (blueprint snapshot_attributes).
SNAPSHOT_ATTRIBUTES: dict[str, list[str]] = {
    "light": [
        "supported_features",
        "supported_color_modes",
        "brightness",
        "color_temp_kelvin",
        "min_color_temp_kelvin",
        "max_color_temp_kelvin",
        "effect",
        "effect_list",
        *_ICON,
    ],
    "cover": ["current_position", "current_tilt_position", "supported_features", "battery", *_ICON],
    "fan": [
        "supported_features",
        "percentage",
        "percentage_step",
        "oscillating",
        "preset_mode",
        "preset_modes",
        *_ICON,
    ],
    "media_player": [
        "supported_features",
        "mass_player_type",
        "is_volume_muted",
        "volume_level",
        "media_title",
        "media_artist",
        "media_duration",
        "media_position",
        "media_position_updated_at",
        *_ICON,
    ],
    "alarm_control_panel": ["supported_features", "code_format", "code_arm_required", *_ICON],
    "climate": [
        "supported_features",
        "hvac_modes",
        "hvac_action",
        "current_temperature",
        "temperature",
        "target_temp_high",
        "target_temp_low",
        "target_temp_step",
        "target_temperature_step",
        "min_temp",
        "max_temp",
        "preset_modes",
        "preset_mode",
        "fan_modes",
        "fan_mode",
    ],
    "button": _ICON,
    "input_button": _ICON,
    "switch": _ICON,
    "input_boolean": _ICON,
    "water_heater": [
        "supported_features",
        "current_temperature",
        "temperature",
        "target_temp_step",
        "target_temperature_step",
        "min_temp",
        "max_temp",
        "operation_mode",
        "operation_list",
        *_ICON,
    ],
    "humidifier": [
        "supported_features",
        "current_humidity",
        "humidity",
        "target_humidity_step",
        "min_humidity",
        "max_humidity",
        "mode",
        "available_modes",
        "device_class",
    ],
    "select": ["options", *_ICON],
    "input_select": ["options", *_ICON],
    "timer": ["duration", "remaining", "finishes_at", *_ICON],
    "vacuum": ["supported_features", "battery_level", *_ICON],
    "lawn_mower": ["supported_features", "battery_level", *_ICON],
    "sensor": ["unit_of_measurement", *_ICON],
}
# Pages that show a battery next to the entity.
BATTERY_DOMAINS = ("cover", "vacuum", "lawn_mower")


def detail_page(entity_id: str) -> str | None:
    return DETAIL_PAGES.get(entity_id.split(".")[0])


def has_details(state: State) -> bool:
    """Whether a long press opens a details page (blueprint "Long click" conditions)."""
    domain = state.domain
    if domain not in DETAIL_PAGES:
        return False
    features = int(state.attributes.get("supported_features") or 0)
    if domain == "light":
        return _light_adjustable(state) or bool(state.attributes.get("effect_list"))
    if domain == "fan":
        return bool(features & 11)
    return True


def tap_opens_details(state: State, tap_behavior: str) -> bool:
    """Whether a short tap opens the details page instead of the short press action."""
    if state.domain in DETAILED_ONLY:
        return True
    if tap_behavior != TAP_DETAILS:
        return False
    features = int(state.attributes.get("supported_features") or 0)
    return (
        (state.domain == "cover" and bool(features & 132))
        or (state.domain == "fan" and bool(features & 11))
        or (state.domain == "light" and _light_adjustable(state))
    )


def _light_adjustable(state: State) -> bool:
    modes = state.attributes.get("supported_color_modes") or []
    return any(m not in ("onoff", "unknown") for m in modes)


def show_calls(entity_id: str, back_page: str, name: str = "", icon: str = "") -> list[Call]:
    """Open the details page of an entity; the panel reports the title and icon back with the page change."""
    calls: list[Call] = [
        ("component_text_list", {"page": "mem", "id": "details_overlap", "txt_list": [entity_id, name, icon]}),
        ("entity_details_show", {"entity": entity_id, "back_page": back_page}),
    ]
    if name:
        calls.append(("component_text_list", {"page": "", "id": "page_label", "txt_list": [name]}))
    return calls


def battery_entity(hass: HomeAssistant, entity_id: str) -> str:
    """The battery shown with a cover or vacuum without a battery attribute (as the blueprint finds it)."""
    state = hass.states.get(entity_id)
    if state is None or _number(state.attributes.get("battery")) or _number(state.attributes.get("battery_level")):
        return ""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is not None and entry.device_id and dr.async_get(hass).async_get(entry.device_id):
        for other in er.async_entries_for_device(er.async_get(hass), entry.device_id):
            st = hass.states.get(other.entity_id)
            if st is not None and st.attributes.get("device_class") == "battery" and _number(st.state):
                return st.entity_id
    domain = entity_id.split(".")[0]
    for candidate in (
        entity_id.replace(f"{domain}.", "sensor.") + "_battery",
        entity_id.replace(f"{domain}.", "sensor.").replace(domain, "battery"),
    ):
        st = hass.states.get(candidate)
        if st is not None and _number(st.state):
            return candidate
    return ""


def roles(hass: HomeAssistant, page: str, entity_id: str) -> dict[str, str]:
    """The entities shown on a details page, by role."""
    result = {"main": entity_id}
    if page in ("cover", "vacuum") and (battery := battery_entity(hass, entity_id)):
        result["battery"] = battery
    return result


def snapshot_call(
    hass: HomeAssistant, page: str, entity_roles: Mapping[str, str], *, constructor: bool, settled: bool, compact: bool
) -> Call:
    """The ``entity_snapshot`` action for a details page."""
    entities = []
    for role, entity_id in entity_roles.items():
        state = hass.states.get(entity_id) if is_entity(entity_id) else None
        attributes: dict[str, Any] = {}
        if state is not None:
            for name in SNAPSHOT_ATTRIBUTES.get(state.domain, []):
                value = state.attributes.get(name)
                if value is not None:
                    attributes[name] = value.isoformat() if isinstance(value, datetime) else value
        entities.append(
            {
                "role": role,
                "entity_id": entity_id,
                "exists": state is not None,
                "state": state.state if state is not None else "unknown",
                "name": state.name if state is not None else "",
                "attributes": attributes,
            }
        )
    snapshot = {
        "page": page,
        "constructor": constructor,
        "compact_unit_display": compact,
        "settled": settled,
        "entities": entities,
    }
    return ("entity_snapshot", {"snapshot": json.dumps(snapshot, default=str, ensure_ascii=False)})


def _number(value: Any) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


# Values of these keys are names, also when they look like numbers (a select option "1").
TEXT_KEYS = frozenset(
    {"option", "preset_mode", "hvac_mode", "fan_mode", "operation_mode", "mode", "effect", "source", "duration"}
)


def _typed(value: Any, key: str = "") -> Any:
    """Event values arrive as text: numbers and true/false become typed again, as in the blueprint's templates."""
    if isinstance(value, str) and key not in TEXT_KEYS:
        if value.lower() in ("true", "false"):
            return value.lower() == "true"
        for kind in (int, float):
            try:
                return kind(value)
            except ValueError:
                continue
    return value


def action_call(hass: HomeAssistant, data: Mapping[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """The service calls for an ``action_call`` event of a details page (blueprint "NSPanel action call").

    Only actions of the entity's own domain are allowed, and never alarm actions: the alarm page has its own
    event, with the code.
    """
    action = str(data.get("action") or "")
    entity = str(data.get("entity") or "")
    if action == "_vacuum_start_pause_toggle_" and is_entity(entity):
        state = hass.states.get(entity)
        service = "pause" if state is not None and state.state in ("cleaning", "returning") else "start"
        return [("vacuum", service, {"entity_id": entity})]
    if action == "_lawn_mower_start_pause_toggle_" and is_entity(entity):
        state = hass.states.get(entity)
        service = "pause" if state is not None and state.state in ("mowing", "returning") else "start_mowing"
        return [("lawn_mower", service, {"entity_id": entity})]
    if action.count(".") != 1 or not is_entity(entity):
        return []
    domain, service = action.split(".")
    if not domain or not service or domain != entity.split(".")[0] or domain == "alarm_control_panel":
        return []
    target = {"entity_id": entity}
    key = data.get("key")
    if not (isinstance(key, str) and key):
        return [(domain, service, target)]
    if action == "climate.set_temperature" and key in ("target_temp_high", "target_temp_low"):
        state = hass.states.get(entity)
        values = {k: (state.attributes.get(k) if state else None) for k in ("target_temp_low", "target_temp_high")}
        if "value" in data:
            values[key] = _typed(data["value"])
        if not all(_number(v) for v in values.values()):
            return []
        return [(domain, service, {**target, **values})]
    if action == "fan.oscillate" and key == "oscillating":
        state = hass.states.get(entity)
        oscillating = state.attributes.get("oscillating", True) if state else True
        return [(domain, service, {**target, "oscillating": not (isinstance(oscillating, bool) and oscillating)})]
    if action == "fan.turn_on" and key == "percentage" and "value" in data:
        return [
            (domain, "turn_on", target),
            (domain, "set_percentage", {**target, "percentage": _typed(data["value"])}),
        ]
    if action == "light.turn_on" and key == "rgb_color" and all(c in data for c in ("red", "green", "blue")):
        rgb = [_typed(data[c]) for c in ("red", "green", "blue")]
        return [(domain, service, {**target, "rgb_color": rgb})]
    if "value" not in data:
        return []
    return [(domain, service, {**target, key: _typed(data["value"], key)})]

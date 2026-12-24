"""The four values of the climate and water heater pages (blueprint climate/water heater/humidifier values).

When the climate page or the water heater page opens, the integration sends the values with their icons and
colours, and sends a value again when its entity changes while the page is open. The water heater page also
shows humidifiers: the page's entity chooses the water heater or the humidifier values.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State

from .entity_pages import UNAVAILABLE, _rounded, format_value
from .panel_hardware import Call, icon_char
from .screen import CONF_HIDE_ZERO
from .settings import is_entity
from .utilities import rgb565

CONF_CLIMATE_VALUES = "climate_values"
CONF_WATER_HEATER_VALUES = "water_heater_values"
CONF_HUMIDIFIER_VALUES = "humidifier_values"
VALUE_COUNT = 4
DEFAULT_COLOR = [200, 204, 200]

IconFn = Callable[[State | None, str], str]


def page_values(settings: Mapping[str, Any], page: str, entity: str) -> list[dict[str, Any]]:
    """The values shown on a details page for its entity, with their page and component."""
    domain = entity.split(".")[0]
    if page == "climate" and domain == "climate":
        key, target = CONF_CLIMATE_VALUES, "climate"
    elif page == "water_heater" and domain == "water_heater":
        key, target = CONF_WATER_HEATER_VALUES, "water_heater"
    elif page == "water_heater" and domain == "humidifier":
        key, target = CONF_HUMIDIFIER_VALUES, "water_heater"
    else:
        return []
    found = []
    for index, value in enumerate((settings.get(key) or [])[:VALUE_COUNT], start=1):
        if isinstance(value, Mapping) and is_entity(value.get("entity")):
            found.append({**value, "page": target, "component": f"value{index:02d}"})
    return found


def _is_zero(hass: HomeAssistant, state: State) -> bool:
    try:
        return float(_rounded(hass, state, float(state.state))) == 0
    except ValueError:
        return False


def _visibility(item: Mapping[str, Any], visible: bool) -> Call:
    ids = [item["component"], f"{item['component']}_icon"]
    return "components_visibility", {"page": item["page"], "ids": ids, "visible": visible}


def value_calls(
    hass: HomeAssistant, settings: Mapping[str, Any], item: Mapping[str, Any], icon: IconFn, *, constructor: bool
) -> list[Call]:
    """One value as the blueprint's display_value, plus its colours when the page opens."""
    page, component = item["page"], item["component"]
    state = hass.states.get(item["entity"])
    calls: list[Call] = []
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        calls.append(("component_text_list", {"page": page, "id": component, "txt_list": [UNAVAILABLE]}))
        calls.append(_visibility(item, True))
    elif settings.get(CONF_HIDE_ZERO) and _is_zero(hass, state):
        calls.append(_visibility(item, False))
    else:
        if char := icon_char(icon(state, str(item.get("icon") or ""))):
            calls.append(("component_text_list", {"page": page, "id": f"{component}_icon", "txt_list": [char]}))
        text = format_value(hass, state, bool(settings.get("compact_unit_display")))
        calls.append(("component_text_list", {"page": page, "id": component, "txt_list": [text]}))
        calls.append(_visibility(item, True))
    if not constructor:
        return calls
    label = item.get("label_color")
    label = list(label) if isinstance(label, (list, tuple)) and len(label) == 3 else None
    if page == "climate" and label is not None and label != DEFAULT_COLOR:
        color = rgb565(label)
        commands = [f"{component}.pco={color}", f"{component}_icon.pco={color}"]
        calls.append(("component_text_list", {"page": "mem", "id": "command", "txt_list": commands}))
    if page == "water_heater":
        if char := icon_char(item.get("icon")):
            calls.append(("component_text_list", {"page": page, "id": f"{component}_icon", "txt_list": [char]}))
        if label is not None and label != DEFAULT_COLOR:
            calls.append(("component_color", {"page": page, "id": component, "color": label}))
    return calls

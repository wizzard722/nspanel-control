"""The home page values (colours, decimals, graph flags) and the graph page, as the blueprint sends them.

The panel draws the four home page values itself from its subscriptions. At boot it also gets their colours, icons
and the decimals Home Assistant rounds them to, and which values have a graph. A tap on such a value opens the
graph page: the integration sends the name, icon, unit and bounds, the current value and the 5-minute means of
the last 24 hours from the recorder; every 5 minutes the panel asks for the newest periods.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import CONF_HOME_VALUES, CONF_INDOOR_ICON, CONF_INDOOR_ICON_COLOR, HOME_VALUE_COUNT
from .entity_pages import UNAVAILABLE, _rounded, format_value
from .panel_hardware import Call, icon_char
from .settings import is_entity

CONF_OUTDOOR_COLOR = "outdoor_temp_color"
CONF_INDOOR_COLOR = "indoor_temp_color"
DEFAULT_TEMP_COLOR = [255, 255, 255]
DEFAULT_VALUE_COLOR = [200, 204, 200]
GRAPH_PAGE = "graph"
INDOOR_ICON = "\ue50e"  # mdi:thermometer
SLOT_SECONDS = 300
SLOTS = 288  # 24 hours
GRAPH_STATE_CLASSES = ("measurement", "measurement_angle")

IconFn = Callable[[State | None, str], str]


def _color(value: Any) -> list[int] | None:
    if isinstance(value, (list, tuple)) and len(value) == 3:
        return [int(c) for c in value]
    return None


def values(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The home page values with their component (value01-04); empty slots are left out."""
    found = []
    for index, value in enumerate((settings.get(CONF_HOME_VALUES) or [])[:HOME_VALUE_COUNT], start=1):
        if isinstance(value, Mapping) and is_entity(value.get("entity")):
            found.append({**value, "component": f"value{index:02d}"})
    return found


def decimals(hass: HomeAssistant, entity: str) -> int:
    """The decimals Home Assistant rounds the entity to; 255 when it has no number now."""
    state = hass.states.get(entity)
    if state is None:
        return 255
    try:
        number = float(state.state)
    except ValueError:
        return 255
    rounded = _rounded(hass, state, number)
    return len(rounded.split(".")[1]) if "." in rounded else 0


def decimals_calls(hass: HomeAssistant, settings: Mapping[str, Any]) -> list[Call]:
    return [
        ("component_val", {"page": "mem", "id": f"home_{v['component']}_decimals", "val": decimals(hass, v["entity"])})
        for v in values(settings)
    ]


def has_graph(hass: HomeAssistant, value: Mapping[str, Any]) -> bool:
    state = hass.states.get(str(value.get("entity")))
    return bool(value.get("graph")) and state is not None and state.attributes.get("state_class") in GRAPH_STATE_CLASSES


def graph_entities(hass: HomeAssistant, settings: Mapping[str, Any]) -> list[str]:
    """One entry per home value (value01-04): its entity when it has a graph, else ""."""
    slots = [""] * HOME_VALUE_COUNT
    for value in values(settings):
        if has_graph(hass, value):
            slots[int(value["component"][-2:]) - 1] = value["entity"]
    return slots


def boot_calls(hass: HomeAssistant, settings: Mapping[str, Any]) -> list[Call]:
    """Label colours of the temperatures and values, value icons and colours, decimals and graph flags."""
    calls: list[Call] = [
        (
            "component_color",
            {
                "page": "home",
                "id": "outdoor_temp",
                "color": _color(settings.get(CONF_OUTDOOR_COLOR)) or DEFAULT_TEMP_COLOR,
            },
        ),
        (
            "component_color",
            {"page": "home", "id": "indr_temp", "color": _color(settings.get(CONF_INDOOR_COLOR)) or DEFAULT_TEMP_COLOR},
        ),
    ]
    calls += [
        (
            "component_text_list",
            {
                "page": "home",
                "id": "indr_temp_icon",
                "txt_list": [icon_char(settings.get(CONF_INDOOR_ICON)) or INDOOR_ICON],
            },
        ),
        (
            "component_color",
            {
                "page": "home",
                "id": "indr_temp_icon",
                "color": _color(settings.get(CONF_INDOOR_ICON_COLOR)) or DEFAULT_TEMP_COLOR,
            },
        ),
    ]
    calls += decimals_calls(hass, settings)
    for value in values(settings):
        component = value["component"]
        label = _color(value.get("label_color"))
        if label is not None and label != DEFAULT_VALUE_COLOR:
            calls.append(("component_color", {"page": "home", "id": component, "color": label}))
        color = _color(value.get("icon_color"))
        if color is not None and color != DEFAULT_VALUE_COLOR:
            calls.append(("component_color", {"page": "home", "id": f"{component}_icon", "color": color}))
        if char := icon_char(value.get("icon")):
            calls.append(("component_text_list", {"page": "home", "id": f"{component}_icon", "txt_list": [char]}))
    calls.append(
        ("component_text_list", {"page": "mem", "id": "graph_entities", "txt_list": graph_entities(hass, settings)})
    )
    return calls


def graph_value(settings: Mapping[str, Any], entity: str) -> dict[str, Any] | None:
    """The home value with a graph for the entity the graph page shows."""
    return next((v for v in values(settings) if v["entity"] == entity and v.get("graph")), None)


def _bound(value: Any) -> str:
    text = str(value if value is not None else "").strip().replace(",", ".")
    try:
        float(text)
    except ValueError:
        return ""
    return text


def value_now(hass: HomeAssistant, settings: Mapping[str, Any], entity: str) -> Call:
    state = hass.states.get(entity)
    compact = bool(settings.get("compact_unit_display"))
    text = UNAVAILABLE if state is None else format_value(hass, state, compact)
    return "component_text_list", {"page": "mem", "id": "graph_value_now", "txt_list": [text]}


def config_calls(hass: HomeAssistant, settings: Mapping[str, Any], entity: str, icon: IconFn) -> list[Call]:
    """Name, icon, unit, bounds and decimals of the graph, and its current value."""
    value = graph_value(settings, entity)
    state = hass.states.get(entity)
    if value is None or state is None:
        return []
    unit = state.attributes.get("unit_of_measurement")
    config = [
        state.name,
        icon_char(icon(state, str(value.get("icon") or ""))),
        unit if isinstance(unit, str) else "",
        _bound(value.get("graph_min")),
        _bound(value.get("graph_max")),
        str(0 if (d := decimals(hass, entity)) == 255 else d),
    ]
    return [
        ("component_text_list", {"page": "mem", "id": "graph_config", "txt_list": config}),
        value_now(hass, settings, entity),
    ]


def period(now: datetime, since: int | None = None) -> tuple[int, int]:
    """Start and end (epoch seconds) of the periods to send: the last 24 hours, or those after ``since``."""
    end = int((now.timestamp() - 60) // SLOT_SECONDS * SLOT_SECONDS)
    start = end - SLOTS * SLOT_SECONDS
    if since is not None:
        start = max(start, since + SLOT_SECONDS)
    return start, end


def _timestamp(value: Any) -> int | None:
    if isinstance(value, datetime):
        return int(value.timestamp())
    if isinstance(value, (int, float)):
        return int(value / 1000 if value > 1e11 else value)
    if isinstance(value, str) and (parsed := dt_util.parse_datetime(value)) is not None:
        return int(parsed.timestamp())
    return None


def history(rows: list[Mapping[str, Any]], start: int, end: int) -> list[str]:
    """``[start, v0, v1, ...]``: one mean per 5-minute period, oldest first, "" for a period without data."""
    means: dict[int, float] = {}
    for row in rows:
        when = _timestamp(row.get("start"))
        mean = row.get("mean")
        if when is not None and isinstance(mean, (int, float)) and not isinstance(mean, bool):
            means[when] = float(mean)
    out = [str(start)]
    for slot in range((end - start) // SLOT_SECONDS):
        mean = means.get(start + slot * SLOT_SECONDS)
        out.append("" if mean is None else f"{mean:.6g}")
    return out


async def async_history(hass: HomeAssistant, entity: str, start: int, end: int) -> list[str] | None:
    """The 5-minute means from the recorder (as the blueprint, through recorder.get_statistics)."""
    if not hass.services.has_service("recorder", "get_statistics"):
        return None
    try:
        response = await hass.services.async_call(
            "recorder",
            "get_statistics",
            {
                "statistic_ids": [entity],
                "start_time": dt_util.utc_from_timestamp(start).isoformat(),
                "end_time": dt_util.utc_from_timestamp(end).isoformat(),
                "period": "5minute",
                "types": ["mean"],
            },
            blocking=True,
            return_response=True,
        )
    except HomeAssistantError:
        return None
    statistics: Any = (response or {}).get("statistics") or {}
    rows = statistics.get(entity) if isinstance(statistics, Mapping) else None
    return history([r for r in rows if isinstance(r, Mapping)] if isinstance(rows, list) else [], start, end)

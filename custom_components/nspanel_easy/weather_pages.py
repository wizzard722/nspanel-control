"""Weather pages (weather01-05: today and the next four days), as the blueprint fills them.

When the panel opens a weather page, the integration gets the forecast of the weather entity and sends the
day's picture, the minimum and maximum temperature and up to five values (sun hours, thunderstorm, rain, UV,
wind, humidity, pressure).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .entity_pages import UNAVAILABLE
from .panel_hardware import Call

CONF_WEATHER_MAX_FIRST = "weather_forecast_max_first"
WEATHER_PAGES = ("weather01", "weather02", "weather03", "weather04", "weather05")

# Weather pictures of the TFT (blueprint nextion.pic.weather*).
PICTURES: dict[str, int] = {
    "sunny": 2,
    "cloudy": 3,
    "rainy": 4,
    "pouring": 5,
    "snowy": 6,
    "hail": 7,
    "snowy-rainy": 7,
    "fog": 8,
    "windy": 8,
    "windy-variant": 8,
    "lightning": 10,
    "partlycloudy": 11,
    "lightning-rainy": 13,
    "exceptional": 13,
    "clear-night": 15,
}
NIGHT = {"sunny": 15, "partlycloudy": 12, "lightning-rainy": 14, "exceptional": 14}
DAY = {"clear-night": 2}

ICONS = {
    "hours_of_sun": "",  # mdi:white-balance-sunny
    "thunderstorm_probability": "",  # mdi:weather-lightning
    "precipitation": "",  # mdi:weather-pouring
    "uv_index": "",  # mdi:shield-sun
    "wind_speed": "",  # mdi:weather-windy
    "humidity": "",  # mdi:water-percent
    "pressure": "",  # mdi:gauge
}
DEFAULT_UNITS = {
    "humidity": "%",
    "hours_of_sun": "h",
    "precipitation": "",
    "precipitation_probability": "%",
    "pressure": "",
    "thunderstorm_probability": "%",
    "uv_index": "",
    "wind_speed": "",
}
DECIMALS = {"precipitation": {"in": 2, "mm": 1}, "pressure": {"inHg": 2, "kPa": 1}}
FIELDS = (
    ("precipitation", "sum"),
    ("precipitation_probability", "max"),
    ("pressure", "max"),
    ("wind_speed", "max"),
    ("hours_of_sun", "sum"),
    ("uv_index", "max"),
    ("thunderstorm_probability", "max"),
    ("humidity", "max"),
)


def forecast_type(supported_features: int) -> str | None:
    if supported_features == 0 or supported_features & 1:
        return "daily"
    if supported_features & 4:
        return "twice_daily"
    if supported_features & 2:
        return "hourly"
    return None


async def async_forecast(hass: HomeAssistant, weather: str) -> tuple[str | None, list[dict[str, Any]]]:
    """The forecast of a weather entity (daily, else twice daily, else hourly)."""
    state = hass.states.get(weather)
    if state is None:
        return None, []
    kind = forecast_type(int(state.attributes.get("supported_features") or 0))
    if kind is None:
        return None, []
    try:
        response = await hass.services.async_call(
            "weather", "get_forecasts", {"entity_id": weather, "type": kind}, blocking=True, return_response=True
        )
    except HomeAssistantError:
        return kind, []
    data: Any = (response or {}).get(weather) or {}
    forecast = data.get("forecast") if isinstance(data, Mapping) else None
    return kind, [dict(f) for f in forecast if isinstance(f, Mapping)] if isinstance(forecast, list) else []


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def day_slots(forecast: list[dict[str, Any]], index: int, now: datetime) -> list[dict[str, Any]]:
    """The forecast slots of day ``index`` (0 = today), in local time."""
    start = dt_util.start_of_local_day(now) + timedelta(days=index)
    end = start + timedelta(days=1)
    slots = []
    for slot in forecast:
        when = dt_util.parse_datetime(str(slot.get("datetime") or ""))
        if when is not None and start <= when < end:
            slots.append(slot)
    return slots


def is_night(kind: str | None, slots: list[dict[str, Any]], hass: HomeAssistant) -> bool:
    """True only when every slot of a forecast day is known to be at night (blueprint forecast_is_night)."""
    if not slots or kind == "daily":
        return False
    if kind == "twice_daily":
        return all(s.get("is_daytime") is False for s in slots)
    if kind != "hourly":
        return False
    sun = hass.states.get("sun.sun")
    rising = dt_util.parse_datetime(str(sun.attributes.get("next_rising"))) if sun else None
    setting = dt_util.parse_datetime(str(sun.attributes.get("next_setting"))) if sun else None
    now = dt_util.utcnow()
    if (
        rising is None
        or setting is None
        or (rising - now).total_seconds() > 93600
        or (setting - now).total_seconds() > 93600
    ):
        return False
    rising, setting = dt_util.as_local(rising), dt_util.as_local(setting)
    setting_s = setting.hour * 3600 + setting.minute * 60 + setting.second
    night_s = (rising.hour * 3600 + rising.minute * 60 + rising.second - setting_s) % 86400
    for slot in slots:
        when = dt_util.parse_datetime(str(slot.get("datetime") or ""))
        if when is None:
            return False
        when = dt_util.as_local(when)
        after = (when.hour * 3600 + when.minute * 60 + when.second - setting_s) % 86400
        if after + 3600 > night_s:
            return False
    return True


def _low(slot: Mapping[str, Any]) -> float | None:
    """The low of a slot: its templow, else its temperature (hourly slots)."""
    low = _number(slot.get("templow"))
    return low if low is not None else _number(slot.get("temperature"))


def _with_unit(value: Any, unit: str, compact: bool) -> str:
    if value is None:
        return ""
    return f"{value}{'' if compact else ' '}{unit}".strip()


def _fmt(total: float, decimals: int) -> str:
    return str(round(total)) if decimals == 0 else f"{total:.{decimals}f}"


def page_calls(
    hass: HomeAssistant,
    settings: Mapping[str, Any],
    page: str,
    weather: str,
    kind: str | None,
    forecast: list[dict[str, Any]],
    now: datetime,
) -> list[Call]:
    """What the blueprint sends when a weather page opens."""
    index = WEATHER_PAGES.index(page)
    state = hass.states.get(weather) if weather else None
    slots = day_slots(forecast, index, now)
    if not slots and index == 0 and state is not None:
        slots = [
            {
                "condition": state.state,
                "temperature": state.attributes.get("temperature"),
                "wind_speed": state.attributes.get("wind_speed"),
            }
        ]
    if not slots:
        return [("component_text_list", {"page": page, "id": "value01", "txt_list": [UNAVAILABLE]})]
    compact = bool(settings.get("compact_unit_display"))
    attributes = state.attributes if state is not None else {}
    units = {k: str(attributes.get(f"{k}_unit") or v) for k, v in DEFAULT_UNITS.items()}
    lows_known = [v for s in slots if (v := _low(s)) is not None]
    highs = [v for s in slots if (v := _number(s.get("temperature"))) is not None]
    temp_min = min(lows_known) if lows_known else None
    temp_max = max(highs) if highs else None
    condition = next((str(s["condition"]) for s in slots if s.get("condition")), None)
    calls: list[Call] = []
    if condition not in (None, "unknown"):
        cond = str(condition).replace("_", "-")
        night = is_night(kind, slots, hass)
        if index == 0:
            sun = hass.states.get("sun.sun")
            sun_up = sun is None or sun.state != "below_horizon"
            picture = {"sunny": 2 if sun_up else 15, "partlycloudy": 11 if sun_up else 12}.get(cond) or PICTURES.get(
                cond, 1
            )
            if cond in ("lightning-rainy", "exceptional"):
                picture = 13 if sun_up else 14
        elif night and cond in NIGHT:
            picture = NIGHT[cond]
        elif not night and cond in DAY:
            picture = DAY[cond]
        else:
            picture = PICTURES.get(cond, 1)
        calls.append(("component_val", {"page": "mem", "id": "weather_icon", "val": picture}))
    temp_unit = str(attributes.get("temperature_unit") or settings.get("temperature_unit") or "°C")
    separator = "" if compact else " "
    low = f"{round(temp_min)}{separator}{temp_unit}" if temp_min is not None else ""
    high = f"{round(temp_max)}{separator}{temp_unit}" if temp_max is not None and temp_min != temp_max else ""
    temps = [high, low] if settings.get(CONF_WEATHER_MAX_FIRST) else [low, high]
    if text := " / ".join(t for t in temps if t):
        calls.append(("component_text_list", {"page": page, "id": "temperature", "txt_list": [text]}))

    values: dict[str, str | None] = {}
    for field, operation in FIELDS:
        numbers = [v for s in slots if (v := _number(s.get(field))) is not None]
        if not numbers:
            values[field] = None
            continue
        total = sum(numbers) if operation == "sum" else max(numbers)
        values[field] = _fmt(total, DECIMALS.get(field, {}).get(units.get(field, ""), 0))
    rain = " - ".join(
        t
        for t in (
            _with_unit(values["precipitation"], units["precipitation"], compact),
            _with_unit(values["precipitation_probability"], units["precipitation_probability"], compact),
        )
        if t
    )
    rows = [
        (name, _with_unit(values[name], units[name], compact)) for name in ("hours_of_sun", "thunderstorm_probability")
    ]
    rows.append(("precipitation", rain))
    rows += [
        (name, _with_unit(values[name], units[name], compact))
        for name in ("uv_index", "wind_speed", "humidity", "pressure")
    ]
    for number, (name, text) in enumerate([r for r in rows if r[1]][:5], start=1):
        calls.append(("component_text_list", {"page": page, "id": f"value0{number}", "txt_list": [text]}))
        calls.append(("component_text_list", {"page": page, "id": f"value0{number}_icon", "txt_list": [ICONS[name]]}))
    return calls

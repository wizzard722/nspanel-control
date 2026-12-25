"""What the tile, climate and media screens of the custom firmware show (firmware ADR 0041, integration ADR 0035).

Pure functions, as in ``custom_firmware``: they turn settings and states into the actions ``slot_info``,
``home_value_label``, ``climate`` and ``media``. Only firmware 0.12.0 and newer has those (``FEATURE_ACTION``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import State
from homeassistant.util import dt as dt_util

from . import custom_firmware as cf
from .climate_page import climate_entity
from .const import CONF_HOME_VALUES
from .custom_details import Button, climate_modes
from .page_values import CONF_CLIMATE_VALUES, DEFAULT_COLOR
from .panel_hardware import ON_STATES
from .settings import is_entity
from .utilities import rgb565
from .weather_pages import day_slots

FEATURE_ACTION = "slot_info"  # a panel with this action has the new screens
CONF_MEDIA = "custom_media_entity"  # media player of the media page in the page ring

CLIMATE_PAGE, MEDIA_PAGE = "37", "39"  # their numbers in the page event
CLIMATE_MODES = 4
CLIMATE_ROWS = 3
SECURE_COLOR = [111, 211, 154]  # the mockups' green: a door that is closed, a lock that is locked
SECURE_COLOR_LIGHT = [38, 112, 70]  # the same on a light theme, where the mockups' green is hard to read
_CLOSED_CLASSES = ("door", "garage_door", "opening", "window", "lock")

WORDS: dict[str, dict[str, str]] = {
    "en": {
        "on": "On",
        "off": "Off",
        "active": "Active",
        "climate": "Climate",
        "media": "Media",
        "status": "Status",
        "humidity": "Humidity",
        "outdoor": "Outdoor",
        "heat": "Heat",
        "cool": "Cool",
        "auto": "Auto",
        "heat_cool": "H/C",
        "dry": "Dry",
        "fan_only": "Fan",
        "heating": "Heating",
        "preheating": "Heating",
        "cooling": "Cooling",
        "drying": "Drying",
        "fan": "Fan",
        "idle": "Idle",
        "defrosting": "Defrosting",
    },
    "nl": {
        "on": "Aan",
        "off": "Uit",
        "active": "Actief",
        "climate": "Klimaat",
        "media": "Media",
        "status": "Status",
        "humidity": "Vocht",
        "outdoor": "Buiten",
        "heat": "Warm",
        "cool": "Koel",
        "auto": "Auto",
        "heat_cool": "W/K",
        "dry": "Droog",
        "fan_only": "Vent",
        "heating": "Verwarmt",
        "preheating": "Verwarmt",
        "cooling": "Koelt",
        "drying": "Droogt",
        "fan": "Ventileert",
        "idle": "Rust",
        "defrosting": "Ontdooit",
    },
}


def word(key: str, settings: Mapping[str, Any]) -> str:
    language = str(settings.get(cf.CONF_LANGUAGE) or "en")
    return WORDS.get(language, WORDS["en"]).get(key, key)


# ----- home and the tiles -----


def _percent(domain: str, get: Callable[[str], Any]) -> str:
    if domain == "light" and (brightness := cf.as_number(get("brightness"))) is not None:
        return f"{max(1, round(brightness / 2.55))}%"
    if domain == "fan" and (speed := cf.as_number(get("percentage"))) is not None:
        return f"{round(speed)}%"
    if domain == "cover" and (position := cf.as_number(get("current_position"))) is not None and 0 < position < 100:
        return f"{round(position)}%"
    return ""


def slot_info_call(
    page: int,
    slot: int,
    button: Mapping[str, Any],
    settings: Mapping[str, Any],
    get_state: cf.StateGetter,
    get_attr: cf.AttrGetter,
    fmt: cf.ValueFormatter,
) -> cf.Call:
    """The second line of a tile ("On · 80%"), and whether the tile is centred (a scene)."""
    centered = str(button["entity"]).split(".")[0] in cf.CENTERED
    entity = cf.state_entity(button)
    domain = entity.split(".")[0]
    state = get_state(entity)
    if centered or domain in cf.CENTERED:
        text = word("active", settings) if state in ON_STATES else ""
    else:
        text = word(state, settings) if state in ("on", "off") and domain != "binary_sensor" else fmt(entity)
        extra = ""
        if state not in (None, "off", "closed", *cf.UNAVAILABLE):
            if domain == "climate":
                extra = cf.degrees(get_attr(entity, "current_temperature"), settings)
            else:
                extra = _percent(domain, lambda name: get_attr(entity, name))
        text = " · ".join(part for part in (text, extra) if part)
    return ("slot_info", {"page": page, "slot": slot, "info": text, "centered": centered})


def slot_info_calls(
    settings: Mapping[str, Any],
    get_state: cf.StateGetter,
    get_attr: cf.AttrGetter,
    fmt: cf.ValueFormatter,
    entity: str = "",
) -> list[cf.Call]:
    """The second lines of all tiles, or of those that show ``entity``."""
    return [
        slot_info_call(page, slot, button, settings, get_state, get_attr, fmt)
        for page, slot, button in cf.used_slots(settings)
        if not entity or cf.state_entity(button) == entity
    ]


def home_value_label_calls(
    settings: Mapping[str, Any],
    get_state: cf.StateGetter,
    get_attr: cf.AttrGetter,
    friendly_name: Callable[[str], str],
) -> list[cf.Call]:
    """The name above each value on home, and the value's colour: its own, green when closed or locked, else -1."""
    calls: list[cf.Call] = []
    secure_color = SECURE_COLOR_LIGHT if sum(cf.theme(settings)["tile"]) > 384 else SECURE_COLOR
    for index in range(1, len(settings.get(CONF_HOME_VALUES) or []) + 1):
        if not (value := cf.home_value(settings, index)):
            continue
        entity = str(value["entity"])
        state = get_state(entity)
        secure = state == "locked" or (state == "off" and get_attr(entity, "device_class") in _CLOSED_CLASSES)
        own = value.get("label_color")
        if own is None or own == DEFAULT_COLOR:  # the profile page fills in this one
            own = secure_color if secure else None
        label = str(value.get("name") or friendly_name(entity) or entity)
        calls.append(
            ("home_value_label", {"index": index, "label": label, "color": rgb565(own) if own is not None else -1})
        )
    return calls


def status_call(settings: Mapping[str, Any], weather_text: str, day: list[dict[str, Any]]) -> cf.Call:
    """The line under the outdoor temperature: "Cloudy · 1° / 6°", from today's forecast slots."""
    highs = [v for slot in day if (v := cf.as_number(slot.get("temperature"))) is not None]
    lows = [v for slot in day if (v := cf.as_number(slot.get("templow"))) is not None] or highs
    # One slot without a low is only the weather now: no range
    known = bool(highs) and (len(day) > 1 or min(lows) < max(highs))
    span = f"{cf.degrees(min(lows), settings, 0)} / {cf.degrees(max(highs), settings, 0)}" if known else ""
    return ("home_text", {"field": "status", "value": " · ".join(part for part in (weather_text, span) if part)})


def weather_calls(
    settings: Mapping[str, Any],
    state: State | None,
    text: str,
    source: str,
    forecast: list[dict[str, Any]],
    now: datetime,
    card: bool,
) -> list[cf.Call]:
    """The weather page; ``card``: as the weather card of Home Assistant, with the weather now on top (ADR 0051)."""
    days = [day_slots(forecast, index, now) for index in range(cf.CUSTOM_WEATHER_DAYS)]
    condition, attributes = (state.state, state.attributes) if state else (None, {})
    if not days[0] and state is not None:
        days[0] = [{"condition": condition, "temperature": attributes.get("temperature")}]
    unit = str(attributes.get("temperature_unit") or settings.get("temperature_unit") or "°C")
    calls = cf.weather_day_calls(settings, days, now.weekday(), unit, card)
    if card:
        top = cf.weather_now_call(settings, condition, text, source, attributes.get("temperature"), unit, calls[0])
        calls.insert(0, top)
    return calls


# ----- the climate page -----


def climate_call(
    entity: str,
    name: str,
    state: str,
    attributes: Mapping[str, Any],
    rows: list[tuple[str, str]],
    settings: Mapping[str, Any],
    show: bool = False,
) -> cf.Call:
    """The climate page of an entity; with ``show`` the panel opens it. No entity: out of the page ring."""
    target = cf.as_number(attributes.get("temperature"))
    low, high = cf.as_number(attributes.get("min_temp")), cf.as_number(attributes.get("max_temp"))
    if target is None or low is None or high is None:
        low = high = 0.0  # no target to set (e.g. off, or a range)
    modes = climate_modes(attributes) if entity else []
    data: dict[str, Any] = {
        "key": entity,
        "title": f"{word('climate', settings)} · {name}" if entity else "",
        "target": target or 0.0,
        "low": low,
        "high": high,
        "step": cf.as_number(attributes.get("target_temp_step")) or 0.5,
        "current": cf.degrees(attributes.get("current_temperature"), settings),
        "active": modes.index(state) + 1 if state in modes else 0,
        "show": show,
    }
    for index in range(CLIMATE_MODES):
        data[f"mode{index + 1}"] = word(modes[index], settings) if index < len(modes) else ""
    for index in range(CLIMATE_ROWS):
        label, value = rows[index] if index < len(rows) else ("", "")
        data[f"label{index + 1}"], data[f"value{index + 1}"] = label, value
    return ("climate", data)


def climate_values(settings: Mapping[str, Any], entity: str) -> list[Mapping[str, Any]]:
    """The profile's own values for the climate page: they belong to the main climate entity."""
    if entity != climate_entity(settings):
        return []
    values = [v for v in settings.get(CONF_CLIMATE_VALUES) or [] if isinstance(v, Mapping)]
    return [v for v in values if is_entity(v.get("entity"))][:CLIMATE_ROWS]


def climate_rows(
    entity: str,
    attributes: Mapping[str, Any],
    settings: Mapping[str, Any],
    outdoor: str,
    fmt: cf.ValueFormatter,
    friendly_name: Callable[[str], str],
) -> list[tuple[str, str]]:
    """The lines under the modes: the profile's own values, else what the climate does, humidity and outdoors."""
    if own := climate_values(settings, entity):
        return [(str(v.get("name") or friendly_name(str(v["entity"]))), fmt(str(v["entity"]))) for v in own]
    action = str(attributes.get("hvac_action") or "")
    humidity = cf.as_number(attributes.get("current_humidity"))
    rows = [
        ("status", word(action, settings)),
        ("humidity", f"{round(humidity)}%" if humidity is not None else ""),
        ("outdoor", outdoor),
    ]
    return [(word(label, settings), value) for label, value in rows if value]


def ring_climate(settings: Mapping[str, Any], panel: Mapping[str, str]) -> str:
    """The climate entity of the page ring; not the panel's own thermostat, which has its page already."""
    entity = climate_entity(settings)
    return "" if entity and entity == panel.get("thermostat") else entity


# ----- the media page -----


def media_entity(settings: Mapping[str, Any]) -> str:
    entity = settings.get(CONF_MEDIA)
    return str(entity) if is_entity(entity) else ""


def media_call(
    entity: str,
    name: str,
    state: str,
    state_text: str,
    attributes: Mapping[str, Any],
    settings: Mapping[str, Any],
    now: datetime,
    show: bool = False,
) -> cf.Call:
    """The media page of a media player; with ``show`` the panel opens it. No entity: out of the page ring."""
    playing = state == "playing"
    duration = cf.as_number(attributes.get("media_duration")) or 0
    position = cf.as_number(attributes.get("media_position")) or 0
    updated = attributes.get("media_position_updated_at")
    if isinstance(updated, str):
        updated = dt_util.parse_datetime(updated)
    if playing and isinstance(updated, datetime):
        position += max(0.0, (now - updated).total_seconds())
    volume = cf.as_number(attributes.get("volume_level"))

    def line(*keys: str) -> str:
        return " · ".join(str(attributes[key]) for key in keys if attributes.get(key))

    return (
        "media",
        {
            "key": entity,
            "title": f"{word('media', settings)} · {name}" if entity else "",
            "source": " · ".join(p for p in (state_text, line("app_name") or line("source")) if p) if entity else "",
            "track": line("media_title"),
            "artist": line("media_artist", "media_album_name"),
            "playing": playing,
            "position": int(min(position, duration)),
            "duration": int(duration),
            "volume": round(volume * 100) if volume is not None else -1,
            "show": show,
        },
    )


def page_call(
    entity: str,
    domain: str,
    settings: Mapping[str, Any],
    weather: str,
    get_state: cf.StateGetter,
    attributes: Mapping[str, Any],
    get_attr: cf.AttrGetter,
    fmt: cf.ValueFormatter,
    friendly_name: Callable[[str], str],
    now: datetime,
    name: str = "",
    show: bool = False,
) -> cf.Call:
    """The climate or media page of an entity ("" = take it out of the page ring)."""
    state = (get_state(entity) if entity else None) or "unavailable"
    name = name or (friendly_name(entity) if entity else "") or entity
    if domain == "media_player":
        return media_call(entity, name, state, fmt(entity) if entity else "", attributes, settings, now, show)
    rows = []
    if entity:
        outdoor = cf.degrees(cf.outdoor_temperature(settings, weather, get_state, get_attr), settings, 0)
        rows = climate_rows(entity, attributes, settings, outdoor, fmt, friendly_name)
    return climate_call(entity, name, state, attributes, rows, settings, show)


# ----- taps -----


def tap(domain: str, data: Mapping[str, Any], attributes: Mapping[str, Any]) -> Button | None:
    """What a touch on the climate or media page does (the ``detail`` event), None when it means nothing."""
    try:
        index = int(data.get("index", 0))
    except (TypeError, ValueError):
        return None
    if data.get("action") == "set":
        value = cf.as_number(data.get("value"))
        if value is None:
            return None
        if domain == "climate":
            return Button("", "target", "climate.set_temperature", {"temperature": value})
        return Button("", "volume", "media_player.volume_set", {"volume_level": max(0.0, min(value / 100, 1.0))})
    if domain == "climate":
        modes = climate_modes(attributes)
        if 3 <= index < 3 + len(modes):  # 1 and 2 are minus and plus, sent as a new target
            return Button("", modes[index - 3], "climate.set_hvac_mode", {"hvac_mode": modes[index - 3]})
        return None
    service = {1: "media_previous_track", 2: "media_play_pause", 3: "media_next_track"}.get(index)
    return Button("", "", f"media_player.{service}", {}) if service else None


def drawn_tap(name: str, attributes: Mapping[str, Any]) -> dict[str, Any] | None:
    """The panel's ``detail`` event for a part of the drawn climate or media page; None: it does nothing."""
    if name in ("t_hminus", "t_hplus"):
        target = cf.as_number(attributes.get("temperature"))
        if target is None:
            return None
        step = cf.as_number(attributes.get("target_temp_step")) or 0.5
        return {"action": "set", "index": 0, "value": round(target + (step if name == "t_hplus" else -step), 2)}
    index = {"i_mprev": 1, "i_mplay": 2, "i_mnext": 3, **{f"mode{n}": n + 2 for n in range(1, 5)}}.get(name)
    return {"action": "short", "index": index} if index else None

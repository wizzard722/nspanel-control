"""RoomControl on panels with the custom firmware: pages that fill themselves (ADR 0037).

``apply`` lays the chosen parts over the settings of a panel each time they are read: a button page for the room, one
for the house, the thermostat of the room, energy, what comes up and what is still open. Nothing is written into a
profile, and only pages the person left free are used. RoomControl's entities are found by their device and unique ID.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import custom_firmware as cf
from . import utilities as ut
from .climate_page import CONF_CLIMATE, climate_entity
from .const import CONF_BUTTON_PAGES
from .custom_roomcontrol import PLATFORM
from .entity_pages import CONF_ENTITY_PAGES
from .page import PAGE_SETTINGS

CONF_ROOMCONTROL = "custom_roomcontrol"  # the parts to show; not set = the general setting of the NSPanels page
ROOM, HOUSE, CLIMATE, ENERGY, UPCOMING, DEPARTURE, SMOKE = PARTS = (
    "room",
    "house",
    "climate",
    "energy",
    "upcoming",
    "departure",
    "smoke",
)
SOURCES = "roomcontrol_sources"  # in the settings of `apply`: entities whose attributes the pages show
GENERAL = "general"  # RoomControl's device for the whole house
PREFIX = f"{PLATFORM}_"
ALL_OFF, LOCK_ALL, SMOKE_CLEAR = "all_off", "lock_all", "smoke_clear"
SMOKE_ID = "roomcontrol_smoke"  # RoomControl uses the same id, so there is one message
CONFIRM_PAGE = "roomcontrol"  # "page" of the confirm message of an action
UNAVAILABLE = ("unavailable", "unknown")
CLIMATES: HassKey[dict[str, list[str]]] = HassKey("nspanel_easy_roomcontrol_climates")

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "lights": "Lights",
        "all_lights": "All lights",
        "house": "House",
        "energy": "Energy",
        "upcoming": "Coming up",
        "departure": "Everything in order?",
        "gone": "RoomControl not available",
        "nothing": "Nothing planned",
        "fine": "Everything is in order",
        "more": "{n} more",
        ALL_OFF: "Devices off",
        "not_lights": "not the lights",
        LOCK_ALL: "Lock all",
        SMOKE_CLEAR: "All safe",
        "smoke": "Smoke",
        "smoke_text": "Smoke detected: {names}",
        "smoke_unknown": "Smoke detected",
        "safe": "All safe",
        "safe_text": "The smoke alarm is over",
        "grid": "Grid",
        "solar": "Solar",
        "price": "Price",
        "cheapest": "Cheapest",
        "car": "Car",
        "today": "Today",
        "use_now": "Use now?",
        "home": "House",
        "yes": "Good moment",
        "no": "Rather later",
        "slot_on": "{names} on",
        "slot_off": "{names} off",
        "slot_dim": "{names} to Dim",
        "covers_open": "Curtains open",
        "covers_close": "Curtains close",
        "all_dim_on": "All dim",
        "all_dim_off": "All dim ends",
        "clock": "Alarm clock {names}",
        "clock_skip": "Alarm clock {names} skips",
        "grace_off": "{names} off without motion",
        "switch_timer": "{names} off",
        "switch_temp": "{names} off",
        "wd_done": "{names} done",
        "pred_start": "Probably in use",
        "pred_end": "Probably nobody any more",
        "openings": "Open",
        "climate": "On",
        "devices": "On",
        "switches": "On",
        "locks": "Unlocked",
        "media": "Playing",
    },
    "nl": {
        "lights": "Verlichting",
        "all_lights": "Alle lampen",
        "house": "Huis",
        "energy": "Energie",
        "upcoming": "Straks",
        "departure": "Alles in orde?",
        "gone": "RoomControl niet beschikbaar",
        "nothing": "Niets gepland",
        "fine": "Alles is in orde",
        "more": "nog {n}",
        ALL_OFF: "Apparaten uit",
        "not_lights": "niet de lampen",
        LOCK_ALL: "Alles op slot",
        SMOKE_CLEAR: "Alles veilig",
        "smoke": "Rook",
        "smoke_text": "Rook gemeld: {names}",
        "smoke_unknown": "Er is rook gemeld",
        "safe": "Alles veilig",
        "safe_text": "Het rookalarm is voorbij",
        "grid": "Net",
        "solar": "Zon",
        "price": "Prijs",
        "cheapest": "Goedkoopst",
        "car": "Auto",
        "today": "Vandaag",
        "use_now": "Nu gebruiken?",
        "home": "Huis",
        "yes": "Goed moment",
        "no": "Liever later",
        "slot_on": "{names} aan",
        "slot_off": "{names} uit",
        "slot_dim": "{names} op Dim",
        "covers_open": "Gordijnen open",
        "covers_close": "Gordijnen dicht",
        "all_dim_on": "Alles dim",
        "all_dim_off": "Alles dim voorbij",
        "clock": "Wekker {names}",
        "clock_skip": "Wekker {names} slaat over",
        "grace_off": "{names} uit zonder beweging",
        "switch_timer": "{names} uit",
        "switch_temp": "{names} uit",
        "wd_done": "{names} klaar",
        "pred_start": "Waarschijnlijk in gebruik",
        "pred_end": "Waarschijnlijk niemand meer",
        "openings": "Open",
        "climate": "Aan",
        "devices": "Aan",
        "switches": "Aan",
        "locks": "Van slot",
        "media": "Speelt",
    },
}
KIND_ICONS = {
    "slot": "mdi:lightbulb-outline",
    "covers": "mdi:curtains",
    "all": "mdi:weather-night",
    "clock": "mdi:alarm",
    "grace": "mdi:lightbulb-off-outline",
    "switch": "mdi:power-socket-eu",
    "wd": "mdi:washing-machine",
    "pred": "mdi:account-outline",
    "openings": "mdi:door-open",
    "climate": "mdi:thermostat",
    "devices": "mdi:washing-machine",
    "switches": "mdi:power-socket-eu",
    "locks": "mdi:lock-open-variant",
    "media": "mdi:music",
}


def text(key: str, settings: Mapping[str, Any], **values: Any) -> str:
    language = str(settings.get(cf.CONF_LANGUAGE) or "en")
    return TEXTS.get(language, TEXTS["en"])[key].format(**values)


def parts(hass: HomeAssistant, settings: Mapping[str, Any]) -> list[str]:
    """What this panel shows of RoomControl: its own choice, else the general one."""
    own = settings.get(CONF_ROOMCONTROL)
    if own is None:
        page = hass.data.get(PAGE_SETTINGS)
        own = page.data.get(CONF_ROOMCONTROL) if page else None
    return [part for part in PARTS if part in (own or [])]


# ----- RoomControl's entities -----


def _device_entities(hass: HomeAssistant, key: str) -> list[er.RegistryEntry]:
    """The entities on RoomControl's device of a room (its area ID) or of the house, without the hidden ones."""
    device = dr.async_get(hass).async_get_device(identifiers={(PLATFORM, key)})
    if device is None:
        return []
    entries = er.async_entries_for_device(er.async_get(hass), device.id)
    return sorted(
        (e for e in entries if e.platform == PLATFORM and e.hidden_by is None), key=lambda e: (e.domain, e.unique_id)
    )


def _entity(hass: HomeAssistant, domain: str, unique_id: str) -> str:
    """The entity ID of an enabled entity of RoomControl, else ""."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(domain, PLATFORM, unique_id)
    entry = registry.async_get(entity_id) if entity_id else None
    return entry.entity_id if entry and not entry.disabled else ""


def _tile(entry: er.RegistryEntry, name: str = "", *, confirm: bool = False) -> dict[str, Any]:
    """A button; its name is without the room, which is the title of the page."""
    button = {"entity": entry.entity_id, "name": entry.name or name or entry.original_name or ""}
    return {**button, "confirm": True} if confirm else button


def room_tiles(
    hass: HomeAssistant, area_id: str, settings: Mapping[str, Any], climates: list[str]
) -> list[dict[str, Any]]:
    """The buttons of a room, the most used first. No locks: a tap on one would unlock the door."""
    entries = {(e.domain, e.unique_id): e for e in _device_entities(hass, area_id)}
    prefix = f"{PREFIX}{area_id}"

    def group(domain: str, start: str) -> list[er.RegistryEntry]:
        return [e for (d, unique_id), e in entries.items() if d == domain and unique_id.startswith(start)]

    tiles: list[dict[str, Any]] = []
    bundles, covers = group("light", f"{prefix}_group_"), group("cover", f"{prefix}_covergroup_")
    if light := entries.get(("light", prefix)):
        tiles.append(_tile(light, text("all_lights" if bundles else "lights", settings)))
    tiles += [_tile(e) for e in bundles]
    if every := entries.get(("cover", f"{prefix}_covers")):
        tiles.append(_tile(every))
        covers = covers if len(covers) > 1 else []  # one group is the same as all of them
    tiles += [_tile(e) for e in covers]
    tiles += [{"entity": entity, "name": ""} for entity in climates]
    for domain, suffix, confirm in (
        ("fan", "_fans", False),
        ("select", "_schedule", False),
        ("switch", "_dim", False),
        ("switch", "_manual", False),
        ("button", "_lock_all", True),
    ):
        if entry := entries.get((domain, prefix + suffix)):
            tiles.append(_tile(entry, confirm=confirm))
    return tiles


def house_tiles(hass: HomeAssistant) -> list[dict[str, Any]]:
    """The modes of the whole house. Vacation asks first: it also arms the alarm."""
    found = _device_entities(hass, GENERAL)
    order = ("all_dim", "leave", "vacation", "late_home_", "general_schedule")
    return [
        _tile(entry, confirm=key == "vacation")
        for key in order
        for entry in found
        if entry.domain in ("switch", "select")
        and (entry.unique_id.startswith(PREFIX + key) if key.endswith("_") else entry.unique_id == PREFIX + key)
    ]


def room_light(hass: HomeAssistant, area_id: str | None) -> str:
    """The light of a whole room: its attributes tell more about the room."""
    return _entity(hass, "light", f"{PREFIX}{area_id}") if area_id else ""


def room_climates(hass: HomeAssistant, area_id: str) -> list[str]:
    """The thermostat of a room and its air conditioners, as chosen in RoomControl.

    While RoomControl is away the last answer counts, so that no button comes and goes. RoomControl before 5.15 does
    not tell: then it is RoomMind's thermostat, which RoomControl also uses.
    """
    known = hass.data.setdefault(CLIMATES, {})
    state = hass.states.get(room_light(hass, area_id))
    if state and isinstance(found := state.attributes.get("climate_entities"), (list, tuple)):
        known[area_id] = [str(entity) for entity in found if str(entity).startswith("climate.")]
    if area_id in known:
        return known[area_id]
    entity = f"climate.roommind_{area_id}"
    return [entity] if er.async_get(hass).async_get(entity) or hass.states.get(entity) else []


def smoke_source(hass: HomeAssistant, area_id: str | None) -> str:
    """A room light of RoomControl; each has the smoke alarm of the whole house in its attributes."""
    if own := room_light(hass, area_id):
        return own
    return next(
        (
            e.entity_id
            for e in sorted(er.async_get(hass).entities.values(), key=lambda e: e.unique_id)
            if e.platform == PLATFORM and e.domain == "light" and "_group_" not in e.unique_id and not e.disabled
        ),
        "",
    )


# ----- pages of text -----


def _known(state: State | None) -> bool:
    return state is not None and state.state != "unavailable"


def _row(name: str, value: str = "", icon: str = "", action: str = "") -> dict[str, Any]:
    return {"text": name, "value": value, "icon": icon, "action": action}


def _items(state: State | None) -> list[Mapping[str, Any]]:
    items = state.attributes.get("items") if state else None
    return [item for item in items if isinstance(item, Mapping)] if isinstance(items, (list, tuple)) else []


def _time(value: Any) -> str:
    """The local time of an ISO time; with the date in front when that is not today."""
    moment = value if isinstance(value, datetime) else dt_util.parse_datetime(str(value or ""))
    if moment is None:
        return ""
    local = dt_util.as_local(moment)
    today = dt_util.now().date()
    return f"{local:%H:%M}" if local.date() == today else f"{local.day}-{local.month} {local:%H:%M}"


def upcoming_rows(state: State | None, settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What RoomControl is going to do in the room, with the time: an old list shows by itself that it is old."""
    if not _known(state):
        return [_row(text("gone", settings))]
    rows = []
    for item in _items(state)[: cf.CUSTOM_ENTITY_ROWS]:
        kind = str(item.get("kind") or "")
        names = ", ".join(str(name) for name in item.get("names") or [])
        key = "clock_skip" if kind.startswith("clock_skip") else kind
        name = " ".join(text(key, settings, names=names).split()) if key in TEXTS["en"] else names or kind
        rows.append(_row(name, _time(item.get("at")), KIND_ICONS.get(kind.split("_")[0], "mdi:clock-outline")))
    return rows or [_row(text("nothing", settings), icon="mdi:check")]


def departure_rows(hass: HomeAssistant, state: State | None, settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What is still open or on in the house, and two buttons under it that ask first."""
    if not _known(state):
        return [_row(text("gone", settings))]
    actions = []
    if _entity(hass, "button", f"{PREFIX}{ALL_OFF}"):
        actions.append(_row(text(ALL_OFF, settings), text("not_lights", settings), "mdi:power", ALL_OFF))
    if locks(hass):
        actions.append(_row(text(LOCK_ALL, settings), icon="mdi:lock", action=LOCK_ALL))
    room = cf.CUSTOM_ENTITY_ROWS - len(actions)
    items = _items(state)
    rows = []
    for item in items if len(items) <= room else items[: room - 1]:
        kind = str(item.get("kind") or "")
        value = text(kind, settings) if kind in TEXTS["en"] else ""
        name = str(item.get("name") or item.get("entity_id") or "")
        rows.append(_row(name, value, KIND_ICONS.get(kind, "mdi:alert-circle-outline")))
    if len(items) > room:
        rows.append(_row(text("more", settings, n=len(items) - room + 1)))
    return [*(rows or [_row(text("fine", settings), icon="mdi:check")]), *actions]


def _number(value: Any, unit: str, decimals: int, settings: Mapping[str, Any]) -> str:
    return "" if cf.as_number(value) is None else cf.value_text(value, unit, decimals, settings)


def energy_groups(hass: HomeAssistant, now: str, car: str, moment: str, settings: Mapping[str, Any]) -> dict[str, Any]:
    """The groups of the utilities page, from what RoomControl's energy, car and "good moment" entities know."""

    def read(entity: str) -> tuple[Mapping[str, Any], str]:
        state = hass.states.get(entity) if entity else None
        return (state.attributes, state.state) if state and state.state not in UNAVAILABLE else ({}, "")

    (a, house), (ev, power), (sun, good) = read(now), read(car), read(moment)
    price = a.get("price", ev.get("price_now"))
    start, end = (_time(a.get(f"cheapest_{key}") or ev.get(f"cheapest_{key}")) for key in ("start", "end"))
    grid, solar = cf.as_number(a.get("grid_w")), cf.as_number(a.get("solar_w"))
    level = ev.get("battery_level", ev.get("battery_level_estimate"))

    def group(key: str, icon: str, value1: str, value2: str = "", flow: float | None = None) -> dict[str, Any]:
        sign = 0 if flow is None else (flow > 0) - (flow < 0)
        label = text(key, settings)
        return {"label": label, "icon": icon, "text1": value1 or "-", "text2": value2, "flow": sign}

    groups: dict[str, Any] = {}
    if now:
        groups["grid"] = group("grid", "mdi:transmission-tower", _number(grid, "W", 0, settings), flow=grid)
        groups["home"] = group("home", "mdi:home-lightning-bolt-outline", _number(house, "W", 0, settings))
        groups["group01"] = group("solar", "mdi:solar-power", _number(solar, "W", 0, settings), flow=solar)
        used, cost = _number(a.get("today_kwh"), "kWh", 1, settings), _number(a.get("today_cost"), "€", 2, settings)
        groups["group02"] = group("today", "mdi:counter", used, cost)
    if now or car:
        groups["group03"] = group("price", "mdi:currency-eur", _number(price, "€", 2, settings))
        groups["group04"] = group("cheapest", "mdi:clock-outline", start, f"- {end}" if end else "")
    if car:
        percent = _number(level, "%", 0, settings)
        groups["group05"] = group("car", "mdi:car-electric", _number(power, "kW", 1, settings), percent)
    if moment:
        advice = text("yes" if good == "on" else "no", settings) if good else ""
        surplus = _number(sun.get("surplus_w"), "W", 0, settings)
        groups["group06"] = group("use_now", "mdi:leaf", advice, surplus)
    return groups


# ----- the layer -----


def _title(hass: HomeAssistant, area_id: str) -> str:
    from homeassistant.helpers import area_registry as ar

    area = ar.async_get(hass).async_get_area(area_id)
    return area.name if area else ""


def apply(hass: HomeAssistant, settings: dict[str, Any], area_id: str | None) -> dict[str, Any]:
    """The settings of a panel with the chosen parts of RoomControl on the pages that are free."""
    chosen = parts(hass, settings)
    if not chosen:
        return settings
    result = dict(settings)
    sources: list[str] = []
    slots = cf.CUSTOM_GRID_SLOTS
    climates = room_climates(hass, area_id) if CLIMATE in chosen and area_id else []
    if climates and not climate_entity(settings):  # the first has the climate page, the others a button
        result[CONF_CLIMATE] = climates[0]
    others = [entity for entity in climates if entity != climate_entity(result)]
    room = [{"entity": entity, "name": ""} for entity in others]
    if ROOM in chosen and area_id:
        room = room_tiles(hass, area_id, settings, others)
    house = house_tiles(hass) if HOUSE in chosen else []
    own = list(settings.get(CONF_BUTTON_PAGES) or [])[: cf.grid_page_count(settings)]
    free = cf.CUSTOM_GRID_PAGES - len(own)
    pages = [{"label": _title(hass, area_id or ""), "buttons": room[i : i + slots]} for i in range(0, len(room), slots)]
    if house:  # the house goes before a second page of the room
        pages = [*pages[: max(free - 1, 1)], {"label": text("house", settings), "buttons": house[:slots]}]
    if pages[:free]:
        result[CONF_BUTTON_PAGES] = own + pages[:free]

    rows = []
    if UPCOMING in chosen and area_id and (entity := _entity(hass, "sensor", f"{PREFIX}{area_id}_upcoming")):
        sources.append(entity)
        rows.append({"label": text("upcoming", settings), "entities": upcoming_rows(hass.states.get(entity), settings)})
    if DEPARTURE in chosen and (entity := _entity(hass, "sensor", f"{PREFIX}departure")):
        sources.append(entity)
        items = departure_rows(hass, hass.states.get(entity), settings)
        rows.append({"label": text("departure", settings), "entities": items})
    if rows:
        kept = list(settings.get(CONF_ENTITY_PAGES) or [])[: cf.entity_page_count(settings)]
        result[CONF_ENTITY_PAGES] = [*kept, *rows][: cf.CUSTOM_ENTITY_PAGES]

    if ENERGY in chosen and not ut.enabled(settings):
        now, car = (_entity(hass, "sensor", PREFIX + key) for key in ("energy_now", "ev_charging"))
        moment = _entity(hass, "binary_sensor", f"{PREFIX}good_moment")
        if found := [e for e in (now, car, moment) if e]:
            sources += found
            groups = energy_groups(hass, now, car, moment, settings)
            result[ut.CONF_UTILITIES] = {"enabled": True, "title": text("energy", settings), "groups": groups}
    result[SOURCES] = sources
    return result


def layer(settings: Mapping[str, Any]) -> dict[str, Any]:
    """What a change of RoomControl's entities can change, without the texts, which follow by themselves."""
    return {
        "buttons": settings.get(CONF_BUTTON_PAGES),
        "climate": climate_entity(settings),
        "rows": [page.get("label") for page in settings.get(CONF_ENTITY_PAGES) or []],
        "utilities": sorted((settings.get(ut.CONF_UTILITIES) or {}).get("groups") or {}),
        "sources": settings.get(SOURCES),
    }


# ----- actions -----


def locks(hass: HomeAssistant) -> list[str]:
    """All locks RoomControl manages."""
    entries = er.async_get(hass).entities.values()
    return sorted(e.entity_id for e in entries if e.platform == PLATFORM and e.domain == "lock" and not e.disabled)


def action(hass: HomeAssistant, key: str) -> tuple[str, str, str | list[str]] | None:
    """The service (domain, service, entities) of a button that is not a tile; there is none that unlocks."""
    if key == LOCK_ALL:
        return ("lock", "lock", locks(hass))
    if key in (ALL_OFF, SMOKE_CLEAR) and (button := _entity(hass, "button", PREFIX + key)):
        return ("button", "press", button)
    return None


# ----- smoke -----


def smoke_status(state: State | None) -> Mapping[str, Any]:
    status = state.attributes.get("smoke") if state else None
    return status if isinstance(status, Mapping) else {}


def smoke_message(hass: HomeAssistant, status: Mapping[str, Any], settings: Mapping[str, Any]) -> dict[str, Any]:
    """The smoke alarm: in front of everything, until somebody closes it or it is safe."""
    names = [name for area in status.get("areas") or [] if (name := _title(hass, str(area)))]
    if not names:
        found = [hass.states.get(str(entity)) for entity in status.get("smoke_now") or []]
        names = [state.name for state in found if state]
    message = text("smoke_text", settings, names=", ".join(names)) if names else text("smoke_unknown", settings)
    return {
        "title": text("smoke", settings),
        "message": message,
        "level": "alarm",
        "priority": 100,
        "timeout_s": 0,
        "beep": True,
        "action": text(SMOKE_CLEAR, settings) if action(hass, SMOKE_CLEAR) else "",
        "notify_id": SMOKE_ID,
    }


def safe_message(settings: Mapping[str, Any]) -> dict[str, Any]:
    """Takes the place of the smoke alarm, for a moment."""
    return {
        "title": text("safe", settings),
        "message": text("safe_text", settings),
        "level": "info",
        "priority": 100,
        "timeout_s": 30,
        "beep": False,
        "action": "",
        "notify_id": SMOKE_ID,
    }

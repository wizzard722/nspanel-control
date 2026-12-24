"""RoomControl on panels with the custom firmware: pages that fill themselves (ADR 0037).

``apply`` lays the chosen parts over the settings of a panel each time they are read: a button page for the room, one
for the house, the thermostat of the room, energy, what comes up and what is still open. Nothing is written into a
profile, and only pages the person left free are used. RoomControl's entities are found by their device and unique ID.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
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
CONF_LAYOUT = "custom_roomcontrol_layout"  # {"hidden": [key], "order": {part: [key]}}: what a person hid or moved
ARRANGED = (ROOM, HOUSE, ENERGY, DEPARTURE)  # the parts with an order; a button can move between room and house
PART = "roomcontrol"  # in a page of `apply`: the part that filled it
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
        "room": "Room",
        "climate_page": "Thermostat",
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
        "room": "Kamer",
        "climate_page": "Thermostaat",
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
# The places of the utilities page, in the order of ut.GROUPS.
ENERGY_ICONS = {
    "grid": "mdi:transmission-tower",
    "solar": "mdi:solar-power",
    "today": "mdi:counter",
    "price": "mdi:currency-eur",
    "cheapest": "mdi:clock-outline",
    "car": "mdi:car-electric",
    "use_now": "mdi:leaf",
    "home": "mdi:home-lightning-bolt-outline",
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


# ----- what a person hid or moved -----


def hidden(settings: Mapping[str, Any]) -> set[str]:
    return set((settings.get(CONF_LAYOUT) or {}).get("hidden") or [])


def arrange(settings: Mapping[str, Any], found: Mapping[str, Iterable[str]]) -> dict[str, list[str]]:
    """The keys of each part in the person's order, hidden ones and ones that are away included.

    A key the person never moved comes after the one it follows by default, so something new in RoomControl shows up
    where it belongs and nothing else changes place.
    """
    chosen = (settings.get(CONF_LAYOUT) or {}).get("order") or {}
    moved: set[str] = set()
    result: dict[str, list[str]] = {}
    for part in found:
        result[part] = [key for key in dict.fromkeys(chosen.get(part) or []) if key not in moved]
        moved.update(result[part])
    for part, keys in found.items():
        order, before = result[part], -1
        for key in keys:
            if key not in moved:
                order.insert(before + 1, key)
            if key in order:
                before = order.index(key)
    return result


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
    hass: HomeAssistant, area_id: str, settings: Mapping[str, Any], climates: Mapping[str, str]
) -> dict[str, dict[str, Any]]:
    """The buttons of a room by key, the most used first. No locks: a tap on one would unlock the door.

    The key is the unique ID without the room, so a choice in a profile counts for the same button in every room, and
    a new name changes nothing.
    """
    entries = {(e.domain, e.unique_id): e for e in _device_entities(hass, area_id)}
    prefix = f"{PREFIX}{area_id}"

    def group(domain: str, start: str) -> list[er.RegistryEntry]:
        return [e for (d, unique_id), e in entries.items() if d == domain and unique_id.startswith(start)]

    tiles: dict[str, dict[str, Any]] = {}

    def add(entry: er.RegistryEntry, name: str = "", *, confirm: bool = False) -> None:
        tiles[f"{entry.domain}:{entry.unique_id.removeprefix(prefix)}"] = _tile(entry, name, confirm=confirm)

    bundles, covers = group("light", f"{prefix}_group_"), group("cover", f"{prefix}_covergroup_")
    if light := entries.get(("light", prefix)):
        add(light, text("all_lights" if bundles else "lights", settings))
    for entry in bundles:
        add(entry)
    if every := entries.get(("cover", f"{prefix}_covers")):
        add(every)
        covers = covers if len(covers) > 1 else []  # one group is the same as all of them
    for entry in covers:
        add(entry)
    tiles |= {key: {"entity": entity, "name": ""} for key, entity in climates.items()}
    for domain, suffix, confirm in (
        ("fan", "_fans", False),
        ("select", "_schedule", False),
        ("switch", "_dim", False),
        ("switch", "_manual", False),
        ("button", "_lock_all", True),
    ):
        if one := entries.get((domain, prefix + suffix)):
            add(one, confirm=confirm)
    return tiles


def house_tiles(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    """The modes of the whole house. Vacation asks first: it also arms the alarm."""
    found = _device_entities(hass, GENERAL)
    order = ("all_dim", "leave", "vacation", "late_home_", "general_schedule")
    return {
        f"{entry.domain}:{entry.unique_id.removeprefix(PREFIX)}": _tile(entry, confirm=key == "vacation")
        for key in order
        for entry in found
        if entry.domain in ("switch", "select")
        and (entry.unique_id.startswith(PREFIX + key) if key.endswith("_") else entry.unique_id == PREFIX + key)
    }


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


def _name(hass: HomeAssistant, entity: str) -> str:
    state = hass.states.get(entity)
    return state.name if state else entity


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


def departure_actions(hass: HomeAssistant, settings: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    rows = {}
    if _entity(hass, "button", f"{PREFIX}{ALL_OFF}"):
        rows[ALL_OFF] = _row(text(ALL_OFF, settings), text("not_lights", settings), "mdi:power", ALL_OFF)
    if locks(hass):
        rows[LOCK_ALL] = _row(text(LOCK_ALL, settings), icon="mdi:lock", action=LOCK_ALL)
    return rows


def departure_rows(hass: HomeAssistant, state: State | None, settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What is still open or on in the house, and two buttons under it that ask first."""
    if not _known(state):
        return [_row(text("gone", settings))]
    found, hide = departure_actions(hass, settings), hidden(settings)
    order = arrange(settings, {DEPARTURE: found})[DEPARTURE]
    actions = [found[key] for key in order if key in found and key not in hide]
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
    """The groups of the utilities page by key, from what RoomControl's energy, car and "good moment" entities know."""

    def read(entity: str) -> tuple[Mapping[str, Any], str]:
        state = hass.states.get(entity) if entity else None
        return (state.attributes, state.state) if state and state.state not in UNAVAILABLE else ({}, "")

    (a, house), (ev, power), (sun, good) = read(now), read(car), read(moment)
    price = a.get("price", ev.get("price_now"))
    start, end = (_time(a.get(f"cheapest_{key}") or ev.get(f"cheapest_{key}")) for key in ("start", "end"))
    grid, solar = cf.as_number(a.get("grid_w")), cf.as_number(a.get("solar_w"))
    level = ev.get("battery_level", ev.get("battery_level_estimate"))

    groups: dict[str, Any] = {}

    def group(key: str, value1: str, value2: str = "", flow: float | None = None) -> None:
        sign = 0 if flow is None else (flow > 0) - (flow < 0)
        shown = {"label": text(key, settings), "icon": ENERGY_ICONS[key]}
        groups[key] = {**shown, "text1": value1 or "-", "text2": value2, "flow": sign}

    if now:
        group("grid", _number(grid, "W", 0, settings), flow=grid)
        group("home", _number(house, "W", 0, settings))
        group("solar", _number(solar, "W", 0, settings), flow=solar)
        used, cost = _number(a.get("today_kwh"), "kWh", 1, settings), _number(a.get("today_cost"), "€", 2, settings)
        group("today", used, cost)
    if now or car:
        group("price", _number(price, "€", 2, settings))
        group("cheapest", start, f"- {end}" if end else "")
    if car:
        percent = _number(level, "%", 0, settings)
        group("car", _number(power, "kW", 1, settings), percent)
    if moment:
        advice = text("yes" if good == "on" else "no", settings) if good else ""
        surplus = _number(sun.get("surplus_w"), "W", 0, settings)
        group("use_now", advice, surplus)
    return groups


# ----- the layer -----


def _title(hass: HomeAssistant, area_id: str) -> str:
    from homeassistant.helpers import area_registry as ar

    area = ar.async_get(hass).async_get_area(area_id)
    return area.name if area else ""


def _climate_key(hass: HomeAssistant, entity: str) -> str:
    entry = er.async_get(hass).async_get(entity)
    return f"climate:{entry.id if entry else entity}"


def _tiles(
    hass: HomeAssistant, settings: Mapping[str, Any], area_id: str | None, chosen: list[str]
) -> tuple[dict[str, str], dict[str, dict[str, dict[str, Any]]]]:
    """The climate for the climate page (when the person has none) and the buttons of a room and of the house."""
    found = room_climates(hass, area_id) if CLIMATE in chosen and area_id else []
    climates = {_climate_key(hass, entity): entity for entity in found}
    own = climate_entity(settings)
    main = {} if own else dict(list(climates.items())[:1])  # the first has the climate page, the others a button
    others = {key: entity for key, entity in climates.items() if key not in main and entity != own}
    room = {key: {"entity": entity, "name": ""} for key, entity in others.items()}
    if ROOM in chosen and area_id:
        room = room_tiles(hass, area_id, settings, others)
    return main, {ROOM: room, HOUSE: house_tiles(hass) if HOUSE in chosen else {}}


def apply(hass: HomeAssistant, settings: dict[str, Any], area_id: str | None) -> dict[str, Any]:
    """The settings of a panel with the chosen parts of RoomControl on the pages that are free."""
    chosen = parts(hass, settings)
    if not chosen:
        return settings
    result = dict(settings)
    sources: list[str] = []
    slots = cf.CUSTOM_GRID_SLOTS
    hide = hidden(settings)
    main, tiles = _tiles(hass, settings, area_id, chosen)
    for key, entity in main.items():
        if key not in hide:
            result[CONF_CLIMATE] = entity
    known = {key: tile for key, tile in (tiles[ROOM] | tiles[HOUSE]).items() if key not in hide}
    order = arrange(settings, tiles)
    room, house = ([known[key] for key in order[part] if key in known] for part in (ROOM, HOUSE))
    own = list(settings.get(CONF_BUTTON_PAGES) or [])[: cf.grid_page_count(settings)]
    free = cf.CUSTOM_GRID_PAGES - len(own)
    title = _title(hass, area_id or "")
    pages = [{"label": title, "buttons": room[i : i + slots], PART: ROOM} for i in range(0, len(room), slots)]
    if house:  # the house goes before a second page of the room
        page = {"label": text("house", settings), "buttons": house[:slots], PART: HOUSE}
        pages = [*pages[: max(free - 1, 1)], page]
    if pages[:free]:
        result[CONF_BUTTON_PAGES] = own + pages[:free]

    rows = []
    if UPCOMING in chosen and area_id and (entity := _entity(hass, "sensor", f"{PREFIX}{area_id}_upcoming")):
        sources.append(entity)
        items = upcoming_rows(hass.states.get(entity), settings)
        rows.append({"label": text("upcoming", settings), "entities": items, PART: UPCOMING})
    if DEPARTURE in chosen and (entity := _entity(hass, "sensor", f"{PREFIX}departure")):
        sources.append(entity)
        items = departure_rows(hass, hass.states.get(entity), settings)
        rows.append({"label": text("departure", settings), "entities": items, PART: DEPARTURE})
    if rows:
        kept = list(settings.get(CONF_ENTITY_PAGES) or [])[: cf.entity_page_count(settings)]
        result[CONF_ENTITY_PAGES] = [*kept, *rows][: cf.CUSTOM_ENTITY_PAGES]

    found, groups = _energy(hass, settings, chosen)
    if any(key not in hide for key in groups):
        sources += found
        places = (key for key in arrange(settings, {ENERGY: ENERGY_ICONS})[ENERGY] if key in ENERGY_ICONS)
        shown = {name: groups[key] for name, key in zip(ut.GROUPS, places, strict=True) if key in groups.keys() - hide}
        result[ut.CONF_UTILITIES] = {"enabled": True, "title": text("energy", settings), "groups": shown}
    result[SOURCES] = sources
    return result


def _energy(hass: HomeAssistant, settings: Mapping[str, Any], chosen: list[str]) -> tuple[list[str], dict[str, Any]]:
    """The entities and the groups for the utilities page, when the person does not use that page."""
    if ENERGY not in chosen or ut.enabled(settings):
        return [], {}
    now, car = (_entity(hass, "sensor", PREFIX + key) for key in ("energy_now", "ev_charging"))
    moment = _entity(hass, "binary_sensor", f"{PREFIX}good_moment")
    return [e for e in (now, car, moment) if e], energy_groups(hass, now, car, moment, settings)


def overview(
    hass: HomeAssistant, settings: dict[str, Any], areas: list[str | None], icon: Callable[[str], str]
) -> list[dict[str, Any]]:
    """What RoomControl fills in, for the settings: per part its pages on the panel and its buttons or groups by key.

    A profile can serve several rooms: then the buttons of all of them are there, and the pages are those of the first.
    """
    chosen = parts(hass, settings)
    if not chosen:
        return []
    hide, shown = hidden(settings), apply(hass, settings, areas[0] if areas else None)
    of_areas = [_tiles(hass, settings, area, chosen) for area in areas or [None]]
    entities = {key: tile for _main, tiles in of_areas for part in tiles.values() for key, tile in part.items()}
    names = {
        key: {"name": tile["name"] or _name(hass, tile["entity"]), "icon": icon(tile["entity"])}
        for key, tile in entities.items()
    }

    def rooms(key: str) -> str:
        """The rooms that have this button, when not all rooms of the profile do."""
        having = [
            area or "" for area, (main, tiles) in zip(areas, of_areas, strict=False) if key in {**main, **tiles[ROOM]}
        ]
        return ", ".join(_title(hass, area) for area in having) if 0 < len(having) < len(areas) else ""

    order: dict[str, list[str]] = {ROOM: [], HOUSE: list(of_areas[0][1][HOUSE])}
    for _main, tiles in of_areas:  # the default order of all rooms together
        order[ROOM] = arrange({CONF_LAYOUT: {"order": {ROOM: order[ROOM]}}}, {ROOM: tiles[ROOM]})[ROOM]
    order = arrange(settings, order)
    actions = departure_actions(hass, settings) if DEPARTURE in chosen else {}
    order |= arrange(settings, {DEPARTURE: actions})
    names |= {key: {"name": row["text"], "icon": row["icon"]} for key, row in actions.items()}
    _found, groups = _energy(hass, settings, chosen)
    order |= {ENERGY: [k for k in arrange(settings, {ENERGY: ENERGY_ICONS})[ENERGY] if k in ENERGY_ICONS]}
    names |= {key: {"name": group["label"], "icon": group["icon"]} for key, group in groups.items()}
    order[CLIMATE] = []
    for main, _part in of_areas:
        for key, entity in main.items():
            order[CLIMATE].append(key)
            names[key] = {"name": _name(hass, entity), "icon": icon(entity)}

    def rows(part: str) -> list[dict[str, str]]:
        """The lines RoomControl fills in now, without the ones that are a button."""
        return [
            {"name": row["text"], "value": row["value"], "icon": row["icon"]}
            for page in shown.get(CONF_ENTITY_PAGES) or []
            if page.get(PART) == part
            for row in page["entities"]
            if not row["action"]
        ]

    titles = {
        ROOM: _title(hass, (areas[0] if areas else None) or "") or text("room", settings),
        CLIMATE: text("climate_page", settings),
        **{part: text(part, settings) for part in (HOUSE, ENERGY, UPCOMING, DEPARTURE)},
    }
    first = {**of_areas[0][1][ROOM], **of_areas[0][1][HOUSE]}
    result: list[dict[str, Any]] = []
    for part in (ROOM, HOUSE, CLIMATE, ENERGY, UPCOMING, DEPARTURE):
        items = [
            {
                **{"key": key, "hidden": key in hide, **names.get(key, {"away": True}), "rooms": rooms(key)},
                **({"tile": first[key]} if key in first else {}),  # the button on the drawn pages
            }
            for key in dict.fromkeys(order.get(part, []))
        ]
        lines = rows(part)
        if not lines and all(item.get("away") for item in items):
            continue
        setting = CONF_BUTTON_PAGES if part in (ROOM, HOUSE) else CONF_ENTITY_PAGES
        filled = [(n, page) for n, page in enumerate(shown.get(setting) or [], start=1) if page.get(PART) == part]
        found: dict[str, Any] = {
            "part": part,
            "title": titles[part],
            "pages": [n for n, _page in filled],
            "items": items,
        }
        if part in (ROOM, HOUSE):
            wanted = sum(key in first and key not in hide for key in order[part])
            found["left_out"] = wanted - sum(len(page["buttons"]) for _n, page in filled)  # no place on the panel
        result.append({**found, "rows": lines})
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

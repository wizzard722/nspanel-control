"""Live preview of the panel screen for the NSPanels page.

The layout (positions, sizes, colours, fonts) comes from the NSPanel Easy TFT source files and the
icon choice from the firmware's icon rules, both in data/preview.json (scripts/build_preview_data.py,
ADR 0005). This module decides what each component shows; the page only draws it (principle 9).
The panel itself draws some details differently (fonts, button pictures): the preview is close, not exact.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import preview_details as pd
from . import preview_pages as pp
from .climate_page import ICON_NAMES, chip_style, climate_entity
from .const import (
    BUTTON_PAGES,
    CHIP_COUNT,
    COLOR_OFF,
    COLOR_ON,
    CONF_BUTTON_PAGES,
    CONF_CHIPS,
    CONF_COMPACT_UNITS,
    CONF_DATE_FORMAT,
    CONF_HOME_VALUES,
    CONF_HOUSING_COLOR,
    CONF_INDOOR_TEMP,
    CONF_OUTDOOR_TEMP,
    CONF_RELAY1_ENTITY,
    CONF_RELAY2_ENTITY,
    CONF_SHOW_INDOOR,
    CONF_SHOW_OUTDOOR,
    CONF_TEMPERATURE_UNIT,
    CONF_THERMOSTAT_ENTITY,
    CONF_TIME_FORMAT,
    DOMAIN,
    FRONTEND_URL,
    HOME_VALUE_COUNT,
    HOUSING_COLORS,
)
from .custom_firmware import CONF_THERMOSTAT_RELAY
from .entity_pages import (
    CONF_ENTITY_PAGES_ICONS,
    CONF_QRCODE,
    ENTITY_PAGES,
    UNAVAILABLE,
    entity_pages,
    format_value,
    page_has_entities,
)
from .icons import icon_names
from .page_values import page_values, value_calls
from .panel_hardware import (
    CONF_HOME_BUTTONS,
    CONF_HOME_ICONS,
    DEFAULT_LABEL_COLOR,
    HOME_BUTTON_COUNT,
    Call,
    button_entity,
    button_on,
    hardware_settings,
    page_list,
)
from .screen import DEFAULT_SCREENSAVER
from .settings import is_entity, resolve_weather
from .utilities import enabled as utilities_enabled
from .utilities import page_calls as utilities_calls
from .weather_pages import async_forecast
from .weather_pages import page_calls as weather_calls

DATA_FILE = Path(__file__).parent / "data" / "preview.json"
StateFn = Callable[[str], State | None]
PREVIEW_DATA: HassKey[dict[str, Any]] = HassKey(f"{DOMAIN}_preview")
# Pages drawn from the firmware actions the integration sends (preview_pages.py).
ACTION_PAGES = (*pp.WEATHER_PAGES, "qrcode", "utilities")
PAGES = ["home", *BUTTON_PAGES, *ENTITY_PAGES, *ACTION_PAGES, "screensaver", *pd.PAGES]
# The settings card a tap on such a page opens.
PAGE_CARDS = {
    **dict.fromkeys(pp.WEATHER_PAGES, "home"),
    "qrcode": "qrcode",
    "utilities": "utilities",
    "screensaver": "screensaver",
    "climate": "climate",
}
# Fixed home page icons that go to another page.
_PAGE_ICONS = {
    "bt_entities": "entitypage01",
    "bt_utilities": "utilities",
    "bt_qrcode": "qrcode",
    "weather": "weather01",
    "outdoor_temp": "weather01",
}


def remote_component(page: str, name: str) -> str | None:
    """The panel component a tap on a drawn part clicks: a button, a hardware button, or "page:<page>"."""
    if page in BUTTON_PAGES and (match := re.fullmatch(r"(button\d\d)(pic|icon|text|bri)?", name)):
        return match[1]
    if page == "home" and re.fullmatch(r"button0[1-7]", name):
        return name
    if match := re.fullmatch(r"(left|right)_bt_(text|bar)", name):
        return f"hw_bt_{match[1]}"
    if name == "button_back":
        return "page:home"
    if page == "home" and name in _PAGE_ICONS:
        return f"page:{_PAGE_ICONS[name]}"
    return None


# Colours of the panel (as the firmware uses them).
GREY = "#cecfce"
DIM = "#848284"
WHITE = "#ffffff"
GREEN = "#00ff00"
RED = "#ff0000"
INDOOR_ICON = "mdi:thermometer"
HOME_ICONS = ("utilities", "qrcode", "entities", "notific")
# Hardware button bars and labels on the EU model (firmware hardware.h, hw_buttons.yaml).
BAR_AREAS = ((47, 312, 120, 3), (288, 312, 120, 3))
BUTTON_ON = "#cecfce"
BUTTON_OFF = "#212421"
ACTIVE_STATES = {STATE_ON, "open", "opening", "closing", "playing", "home", "heat", "cool", "heat_cool", "auto"}


async def async_get_preview_data(hass: HomeAssistant) -> dict[str, Any]:
    """The layout and icon rules, read once (file read in the executor)."""
    if (data := hass.data.get(PREVIEW_DATA)) is None:
        loaded: dict[str, Any] = await hass.async_add_executor_job(_read_data)
        hass.data[PREVIEW_DATA] = loaded
        return loaded
    return data


def _read_data() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return data


def panel_entities(
    hass: HomeAssistant, device_id: str | None, settings: Mapping[str, Any] | None = None
) -> dict[str, str]:
    """The panel's own entities: its temperature sensor, its two relays and its thermostat (Climate add-on).

    The settings can name the relays and the thermostat when their entity ids were renamed.
    """
    found = _panel_entities(hass, device_id)
    for key, conf in (
        ("relay1", CONF_RELAY1_ENTITY),
        ("relay2", CONF_RELAY2_ENTITY),
        ("thermostat", CONF_THERMOSTAT_ENTITY),
    ):
        own = (settings or {}).get(conf)
        if isinstance(own, str) and "." in own:
            found[key] = own
    # Firmware 1.0.8 keeps its thermostat out of Home Assistant. A profile that still names that entity must not put an
    # empty climate page over the one of the panel.
    if settings and "thermostat" not in found and settings.get(CONF_THERMOSTAT_RELAY):
        entity = climate_entity(settings)
        known = hass.states.get(entity) or er.async_get(hass).async_get(entity)
        if entity.endswith("_thermostat") and not known:
            found["thermostat"] = entity
    return found


# What the firmware calls its parts: the end of the unique ID (<mac>-<type>-<name>), which a rename does not change
PARTS = {
    ("sensor", "temperature"): "temperature",
    ("switch", "relay_1"): "relay1",
    ("switch", "relay_2"): "relay2",
    ("climate", "thermostat"): "thermostat",
}


def _panel_entities(hass: HomeAssistant, device_id: str | None) -> dict[str, str]:
    found: dict[str, str] = {}
    sure: dict[str, str] = {}
    if not device_id:
        return found
    for entry in er.async_entries_for_device(er.async_get(hass), device_id):
        if entry.platform != "esphome":
            continue
        entity_id = entry.entity_id
        if part := PARTS.get((entry.domain, entry.unique_id.rsplit("-", 1)[-1])):
            sure[part] = entity_id
        elif entity_id.startswith("sensor.") and entity_id.endswith("_temperature"):
            found.setdefault("temperature", entity_id)
        elif entity_id.startswith("switch.") and entity_id.endswith(("_relay_1", "_relay_2")):
            found[f"relay{entity_id[-1]}"] = entity_id
        elif entity_id.startswith("climate.") and entity_id.endswith("_thermostat"):
            found.setdefault("thermostat", entity_id)
    return found | sure


def weather_picture(data: Mapping[str, Any], condition: str, sun_up: bool) -> str:
    """URL of the weather picture the panel shows (dark theme), as the firmware chooses it."""
    pictures: Mapping[str, list[int]] = data.get("weather_pictures", {})
    pair = pictures.get(condition.replace("-", "_")) or pictures.get("", [1, 1])
    return picture_url(pair[0 if sun_up else 1])


def picture_url(number: int) -> str:
    """URL of a picture of the TFT that the page serves (frontend/pictures)."""
    return f"{FRONTEND_URL}/pictures/picture-{number:04d}.png"


def entity_icon(state: State | None, rules: Mapping[str, str], own_icon: str = "") -> str:
    """The icon of an entity, like the firmware: own icon, then device class and state, then domain."""
    if own_icon:
        return own_icon
    if state is None:
        return rules.get("unknown", "mdi:alert-circle")
    if isinstance(icon := state.attributes.get("icon"), str) and icon.startswith("mdi:"):
        return icon
    domain = state.domain
    device_class = state.attributes.get("device_class")
    for key in (
        f"{domain}.{device_class}-{state.state}" if device_class else None,
        f"{domain}.{device_class}" if device_class else None,
        f"{domain}-{state.state}",
        domain,
    ):
        if key and key in rules:
            return rules[key]
    return rules.get("unknown", "mdi:alert-circle")


def _tft_icon(text: str) -> str:
    """A fixed icon in the TFT: a character from U+E000 on, by its index in the icon names."""
    names = icon_names()
    index = ord(text[0]) - 0xE000 if text else -1
    return f"mdi:{names[index]}" if 0 <= index < len(names) else "mdi:help"


def _is_glyph(text: str) -> bool:
    return len(text) == 1 and ord(text) >= 0xE000


def hex_color(rgb: Any, default: list[int]) -> str:
    """#rrggbb for an [r, g, b] colour of the blueprint, or the default."""
    if not (isinstance(rgb, (list, tuple)) and len(rgb) == 3):
        rgb = default
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(c))) for c in rgb))


def icon_color(item: Mapping[str, Any], active: bool) -> str:
    """The icon colour of a binding as the firmware paints it: its own colour, else on/off grey."""
    return hex_color(item.get("icon_color"), COLOR_ON if active else COLOR_OFF)


def language(code: str | None, dates: Mapping[str, Any]) -> str:
    """The panel language for a Home Assistant language code (nl, en-GB, zh-Hant, ...)."""
    code = (code or "en").lower()
    aliases = {"zh-hans": "zh-cn", "zh-hant": "zh-tw", "no": "nb"}
    for candidate in (aliases.get(code, code), code.split("-")[0]):
        if candidate in dates:
            return candidate
    return "en"


def format_date(now: datetime, fmt: str, names: Mapping[str, list[str]] | None) -> str:
    """strftime with the weekday and month names of the panel language, as the firmware does."""
    if names:
        for key, index in (("A", now.weekday()), ("a", now.weekday()), ("B", now.month - 1), ("b", now.month - 1)):
            fmt = fmt.replace(f"%{key}", names[key][index].replace("%", "%%"))
    fmt = fmt.replace("%-d", str(now.day)).replace("%-m", str(now.month))
    return now.strftime(fmt)


def _temperature(state: State | None, compact: bool, unit: str, attribute: str = "") -> str:
    """A temperature as the firmware writes it: one decimal (none in °F) and its own unit."""
    if state is None:
        return ""
    raw: Any = state.attributes.get(attribute) if attribute else state.state
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return "--"
    separator = "" if compact else " "
    if unit == "°F":
        return f"{number:.0f}{separator}°F"
    return f"{number:.1f}{separator}°C"


def _hardware_label(put: Callable[..., None], side: str, button: Mapping[str, Any], state: StateFn) -> None:
    """The label of a hardware button: its name, or its icon (label type), in the label colour."""
    color = hex_color(button.get("color"), DEFAULT_LABEL_COLOR)
    kind = button.get("label_type", "Text")
    if kind == "Text" and button.get("name"):
        put(f"{side}_bt_text", text=str(button["name"]), color=color)
    elif kind == "Icon":
        entity = button_entity(button)
        st = state(entity) if entity else None
        own = st.attributes.get("icon") if st is not None else None
        icon = button.get("icon") or (own if isinstance(own, str) else "") or "mdi:alert-circle"
        put(f"{side}_bt_text", icon=icon, color=color)


def _value(state: State | None, compact: bool, attribute: str = "") -> str:
    if state is None:
        return ""
    raw = state.attributes.get(attribute) if attribute else state.state
    if raw in (None, STATE_UNKNOWN, STATE_UNAVAILABLE):
        return "--"
    unit = state.attributes.get("temperature_unit" if attribute == "temperature" else "unit_of_measurement") or ""
    if attribute in ("temperature", "current_temperature") and not unit:
        unit = "°"
    try:
        number = float(raw)
        text = f"{number:.1f}".rstrip("0").rstrip(".") if not number.is_integer() else str(int(number))
    except (TypeError, ValueError):
        text = str(raw)
    if not unit:
        return text
    return f"{text}{unit}" if compact else f"{text} {unit}"


def _active(state: State | None) -> bool:
    return state is not None and state.state in ACTIVE_STATES


def housing_color(settings: Mapping[str, Any]) -> str:
    """The colour of the panel's housing: black (default) or white."""
    value = settings.get(CONF_HOUSING_COLOR)
    return value if value in HOUSING_COLORS else HOUSING_COLORS[0]


def render(
    hass: HomeAssistant,
    data: Mapping[str, Any],
    settings: Mapping[str, Any],
    page: str,
    now: datetime | None = None,
    panel: Mapping[str, Any] | None = None,
    calls: list[Call] | None = None,
) -> dict[str, Any]:
    """What the panel shows on one page for these settings and the current states.

    "calls" are the firmware actions the integration sends for the pages of ACTION_PAGES (see page_actions).

    "panel" holds the panel's own entities (see panel_entities) and "online"; without it (a profile
    that no panel uses yet) the parts that come from the panel itself show placeholders.
    """
    panel = panel or {}
    layout = data["pages"][page]
    rules: Mapping[str, str] = data["icon_rules"]
    compact = bool(settings.get(CONF_COMPACT_UNITS))
    now = now or dt_util.now()
    shown: dict[str, dict[str, Any]] = {}
    entities: set[str] = set()

    def state(entity_id: str) -> State | None:
        if not is_entity(entity_id):
            return None
        entities.add(entity_id)
        return hass.states.get(entity_id)

    def state_value(entity_id: str) -> str | None:
        st = state(entity_id)
        return st.state if st is not None else None

    def put(component: str, card: str | None = None, **values: Any) -> None:
        shown[component] = {**values, **({"card": card} if card else {})}

    def merge(component: str, **values: Any) -> None:
        """Like the panel: an action changes only what it names."""
        known = {k: v for k, v in values.items() if v is not None}
        shown[component] = {**shown.get(component, {}), **known, "card": PAGE_CARDS.get(page, "")}

    def hide(component: str) -> None:
        shown.pop(component, None)

    background = layout.get("bco", "#000000")

    hardware = hardware_settings(settings)
    unit = str(settings.get(CONF_TEMPERATURE_UNIT) or "°C")

    # Chips on the button pages only when the firmware is built with chips_page_buttons (default off); the
    # page title then goes under the chips (label_chips) instead of at the top.
    chips_here = page == "home" or (page in BUTTON_PAGES and bool(panel.get("chips_buttons")))

    # The panel's own chips: a relay chip shows while the relay is on (firmware, hw_relays).
    for number in (1, 2) if chips_here else ():
        rst = state(panel.get(f"relay{number}", ""))
        if rst is not None and rst.state == STATE_ON:
            color = hex_color(hardware[f"relay{number}_icon_color"], COLOR_ON)
            put(f"chip_relay{number}", icon=hardware[f"relay{number}_icon"], entity=rst.entity_id, color=color)

    # The climate chip: drawn by the panel's own thermostat or pushed by the integration, the same way.
    climate = climate_entity(settings) if chips_here else ""
    if (cst := state(climate)) is not None:
        glyph, rgb, visible = chip_style(settings, cst)
        if visible:
            put(
                "chip_climate",
                "climate",
                icon=ICON_NAMES.get(glyph, "mdi:thermostat"),
                entity=climate,
                color=hex_color(rgb, COLOR_OFF),
            )

    # Chips: on the home page, and on the button pages when the firmware shows them there.
    for index, chip in enumerate(settings.get(CONF_CHIPS, [])[:CHIP_COUNT] if chips_here else [], start=1):
        entity_id = chip.get("entity", "")
        st = state(entity_id)
        if st is None or (not _active(st) and st.domain in ("light", "switch", "binary_sensor", "input_boolean")):
            continue  # the firmware hides a chip whose entity is off
        icon = entity_icon(st, rules, chip.get("icon", ""))
        put(f"chip{index:02d}", "chips", icon=icon, entity=entity_id, color=icon_color(chip, _active(st)))

    if page == "home":
        time_format = settings.get(CONF_TIME_FORMAT) or "%H:%M"
        put("time", "datetime", text=now.strftime(time_format.replace(" %p", "")).strip())
        if "%p" in time_format:
            put("meridiem", "datetime", text=now.strftime("%p"))
        dates = data.get("dates", {})
        names = dates.get(language(hass.config.language, dates))
        put("date", "datetime", text=format_date(now, settings.get(CONF_DATE_FORMAT) or "%A, %d.%m", names))

        weather_entities = sorted(hass.states.async_entity_ids("weather"))
        weather = resolve_weather(settings, weather_entities)
        if (wst := state(weather)) is not None:
            sun = hass.states.get("sun.sun")
            sun_up = sun is None or sun.state != "below_horizon"
            entities.add("sun.sun")
            put("weather", "home", picture=weather_picture(data, wst.state, sun_up), entity=weather)
        online = panel.get("online", True)
        put("wifi_icon", icon="mdi:wifi" if online else "mdi:wifi-off", color=GREEN if online else RED)
        if settings.get(CONF_SHOW_OUTDOOR, True):
            outdoor = settings.get(CONF_OUTDOOR_TEMP) or weather
            ost = state(outdoor)
            put(
                "outdoor_temp",
                "home",
                text=_temperature(ost, compact, unit, "temperature" if outdoor == weather else ""),
                entity=outdoor,
            )
        if settings.get(CONF_SHOW_INDOOR, True):
            # Without an indoor entity (or while it has no number) the panel shows its own sensor.
            indoor = settings.get(CONF_INDOOR_TEMP) or ""
            attribute = "current_temperature" if indoor.startswith("climate.") else ""
            text = _temperature(state(indoor), compact, unit, attribute) if indoor else ""
            if text in ("", "--"):
                own = panel.get("temperature", "")
                text = _temperature(state(own), compact, unit) or "--"
                indoor = own or indoor
            put("indr_temp_icon", "home", icon=INDOOR_ICON, color=WHITE)
            put("indr_temp", "home", text=text, entity=indoor)
        for index, item in enumerate(settings.get(CONF_HOME_VALUES, [])[:HOME_VALUE_COUNT], start=1):
            entity_id = item.get("entity", "")
            if (vst := state(entity_id)) is None:
                continue
            icon = entity_icon(vst, rules, item.get("icon", ""))
            put(f"value{index:02d}_icon", "home", icon=icon, entity=entity_id, color=icon_color(item, True))
            put(f"value{index:02d}", "home", text=_value(vst, compact), entity=entity_id)
        # The home page's own buttons (button01-07) and the icons the blueprint shows there.
        for index, button in enumerate(settings.get(CONF_HOME_BUTTONS, [])[:HOME_BUTTON_COUNT], start=1):
            entity_id = button.get("entity", "")
            if (hst := state(entity_id)) is None:
                continue
            icon = entity_icon(hst, rules, button.get("icon", ""))
            put(f"button{index:02d}", "home", icon=icon, entity=entity_id, color=icon_color(button, _active(hst)))
        icons = dict(settings.get(CONF_HOME_ICONS) or {})
        icons["entities"] = icons.get("entities") or any(page_has_entities(p) for p in entity_pages(settings))
        qrcode = settings.get(CONF_QRCODE) or {}
        icons["utilities"] = utilities_enabled(settings)
        icons["qrcode"] = icons.get("qrcode") or bool(qrcode.get("value") or qrcode.get("entity"))
        for name in HOME_ICONS:
            if icons.get(name):
                put(f"bt_{name}", "entities_1" if name == "entities" else "qrcode" if name == "qrcode" else "home")
        # Labels of the hardware buttons, drawn on the page by the firmware (home only on this model).
        if "home" in page_list(hardware["labels_pages"]):
            for side in ("left", "right"):
                _hardware_label(put, side, hardware[side], state)
    elif page in ACTION_PAGES:
        pp.play(page, calls or [], merge, hide, picture_url)
        if page in pp.WEATHER_PAGES:
            dates = data.get("dates", {})
            lang = language(hass.config.language, dates)
            names = dates.get(lang)
            fmt = settings.get(CONF_DATE_FORMAT) or "%A, %d.%m"
            pp.weather_extras(
                merge, page, now, data.get("words", {}).get(lang, {}), lambda day: format_date(day, fmt, names)
            )
        elif page == "qrcode":
            qrcode = settings.get(CONF_QRCODE) or {}
            if qrcode.get("value") or is_entity(qrcode.get("entity")):
                # Only a sign of the code: its text (often a Wi-Fi password) stays on the server.
                merge("qr", qr=True)
            merge("page_label", text=str(qrcode.get("title") or ""))
            merge("icon_state", icon=qrcode.get("icon") or "mdi:qrcode-scan", color=icon_color(qrcode, True))
    elif page in pd.PAGES:
        # The entity of the details page: the one the panel shows, else the main climate for the climate page.
        entity_id = str(panel.get("entity") or (climate_entity(settings) if page == "climate" else "") or "")
        if (dst := state(entity_id)) is not None and pd.page_for(entity_id) == page:
            pd.draw(
                merge,
                page,
                dst,
                str(dst.attributes.get("friendly_name") or entity_id),
                entity_icon(dst, rules),
                data.get("words", {}).get(language(hass.config.language, data.get("dates", {})), {}),
                unit,
            )
            pp.play(page, calls or [], merge, hide, picture_url)
            for name in shown:
                shown[name]["entity"] = entity_id
    elif page == "screensaver":
        time_format = settings.get(CONF_TIME_FORMAT) or "%H:%M"
        background = pp.screensaver(merge, settings, now, DEFAULT_SCREENSAVER, time_format)
    elif page in ENTITY_PAGES:
        number = ENTITY_PAGES.index(page) + 1
        card = f"entities_{number}"
        config = entity_pages(settings)[number - 1]
        put("page_label", card, text=config["label"])
        show_icons = settings.get(CONF_ENTITY_PAGES_ICONS, True)
        for index, item in enumerate(config["entities"], start=1):
            entity_id = item.get("entity", "")
            if not is_entity(entity_id):
                continue
            est = state(entity_id)
            if show_icons:
                put(
                    f"value{index:02d}_icon", card, icon=entity_icon(est, rules, item.get("icon", "")), entity=entity_id
                )
            name = item.get("name") or (est.name if est is not None else entity_id)
            put(f"value{index:02d}_label", card, text=str(name), entity=entity_id)
            value = format_value(hass, est, compact)
            put(f"value{index:02d}", card, text="--" if value == UNAVAILABLE else value, entity=entity_id)
    else:
        number = BUTTON_PAGES.index(page) + 1
        card = f"buttons_{number}"
        pages = settings.get(CONF_BUTTON_PAGES, [])
        config = pages[number - 1] if number <= len(pages) else {}
        button_pics: list[int] = data["button_pictures"]
        put("label_chips" if chips_here else "page_label", card, text=str(config.get("label") or ""))
        put("page_index", card, text=f"{number}/{len(BUTTON_PAGES)}")
        for index, button in enumerate(config.get("buttons", [])[:8], start=1):
            entity_id = button.get("entity", "")
            bst = state(entity_id)
            if bst is None and not is_entity(entity_id):
                continue
            active = _active(bst)
            fg = BUTTON_OFF if active else GREY
            name = button.get("name") or (bst.attributes.get("friendly_name") if bst else None) or entity_id
            # The button picture is a crop of a full-screen picture at the button's place, as on the panel.
            put(f"button{index:02d}pic", card, crop=picture_url(button_pics[1 if active else 0]), entity=entity_id)
            put(f"button{index:02d}icon", card, icon=entity_icon(bst, rules, button.get("icon", "")), color=fg)
            put(f"button{index:02d}text", card, text=str(name), color=fg)
            brightness = bst.attributes.get("brightness") if bst is not None and active else None
            if isinstance(brightness, (int, float)):
                put(f"button{index:02d}bri", card, text=f"{round(brightness * 100 / 255)}%", color=fg)

    items = []
    for comp in layout["components"]:
        what = shown.get(comp["name"])
        # Fixed icons of the TFT: the back button always, the home page icons only when the blueprint shows them.
        drawn = what is not None and bool(set(what) & {"icon", "text", "picture", "crop", "fill", "level", "qr"})
        static = (
            comp.get("txt")
            if comp["name"] == "button_back"
            or (what is not None and set(what) == {"card"} and comp["name"].startswith("bt_"))
            # A details page part that only got a colour keeps the TFT's own icon.
            or (page in pd.PAGES and what is not None and not drawn and _is_glyph(str(comp.get("txt") or "")))
            else None
        )
        if what is None and not static:
            continue
        item = {key: comp[key] for key in ("name", "x", "y", "w", "h") if key in comp}
        item["size"] = comp.get("size", 24)
        item["align"] = {0: "left", 1: "center", 2: "right"}.get(comp.get("xcen", 1), "center")
        item["color"] = comp.get("pco") or GREY
        if static:
            item["icon"] = _tft_icon(str(static))  # a fixed icon of the TFT (utilities, QR code, back, ...)
        item.update(what or {})
        items.append(item)
    # Bars of the hardware buttons, drawn on the page by the firmware.
    if page in page_list(hardware["bars_pages"]):
        for (x, y, w, h), side in zip(BAR_AREAS, ("left", "right"), strict=True):
            button = hardware[side]
            if not (button.get("bar_always_visible") or button_entity(button)):
                continue
            on = button_on(button, state_value)
            color = hex_color(hardware["bar_color_on" if on else "bar_color_off"], COLOR_ON)
            items.append({"name": f"{side}_bt_bar", "x": x, "y": y, "w": w, "h": h, "fill": color})
    return {
        "page": page,
        "background": background,
        "background_picture": picture_url(layout["picture"]) if layout.get("picture") is not None else None,
        "width": data["width"],
        "height": data["height"],
        "release": data["release"],
        "housing": housing_color(settings),
        "items": items,
        "entities": sorted(entities),
    }


async def async_page_calls(
    hass: HomeAssistant, settings: Mapping[str, Any], page: str, now: datetime, entity: str = ""
) -> list[Call]:
    """The firmware actions the integration sends when the panel opens one of the ACTION_PAGES."""
    if page in pp.WEATHER_PAGES:
        weather = resolve_weather(settings, sorted(hass.states.async_entity_ids("weather")))
        kind, forecast = await async_forecast(hass, weather) if weather else (None, [])
        return weather_calls(hass, settings, page, weather or "", kind, forecast, now)
    if page == "utilities":
        return utilities_calls(hass, settings)
    if page in ("climate", "water_heater") and (
        target := str(entity or (climate_entity(settings) if page == "climate" else ""))
    ):
        rules: Mapping[str, str] = (await async_get_preview_data(hass))["icon_rules"]
        calls: list[Call] = []
        for item in page_values(settings, page, target):
            calls += value_calls(hass, settings, item, lambda st, own: entity_icon(st, rules, own), constructor=True)
        return calls
    return []


async def async_render(
    hass: HomeAssistant,
    data: Mapping[str, Any],
    settings: Mapping[str, Any],
    page: str,
    now: datetime | None = None,
    panel: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """render(), with the firmware actions of the page when it needs them (weather forecasts are asked here)."""
    now = now or dt_util.now()
    calls = (
        await async_page_calls(hass, settings, page, now, str((panel or {}).get("entity") or ""))
        if page in (*ACTION_PAGES, "climate", "water_heater")
        else None
    )
    return render(hass, data, settings, page, now, panel, calls)

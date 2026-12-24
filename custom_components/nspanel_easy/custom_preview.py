"""The screen of a panel with the custom firmware, for the live preview and "Now on the panel" (ADR 0032).

The places, fonts and theme roles come from the firmware's own ``layout/layout.json``; what is on the screen comes
from the actions the integration sends to such a panel (``custom_firmware.config_calls``), replayed here the way the
firmware draws them (its ``draw_home``, ``draw_grid`` and ``draw_timer``).
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import custom_alarm as ca
from . import custom_firmware as cf
from . import home_values as hv
from .const import BUTTON_PAGES, CONF_CHIPS, CONF_HOME_VALUES
from .custom_layout import LayoutError, async_layout
from .custom_release import CUSTOM_REF
from .ha_icons import async_load, ha_icon
from .hardware import CONF_HOME_BUTTONS, icon_char
from .preview import async_get_preview_data, housing_color
from .preview_pages import glyph_icon, rgb565_hex
from .settings import is_entity, resolve_weather
from .utilities import enabled as utilities_enabled
from .utilities import rgb565

EASY, CUSTOM = "easy", "custom"
FIRMWARES = (EASY, CUSTOM)
TIMER = "timer"  # the kitchen timer page (firmware ADR 0032)
PAGES = ("home", *BUTTON_PAGES, TIMER)  # the pages drawn so far

# Page numbers in the firmware's page event (its docs/api.md) -> the integration's page names.
PAGE_NAMES = {
    "0": "home",
    **{str(number): page for number, page in enumerate(BUTTON_PAGES, start=1)},
    "8": "boot",
    "9": "notification",
    **{str(10 + number): f"entitypage0{number}" for number in range(1, 5)},
    "20": "weather01",
    "21": "screensaver",
    "30": "details",
    "31": "qrcode",
    "32": "utilities",
    "33": "graph",
    "34": TIMER,
    "35": "alarm",
    "36": "countdown",
    "37": "thermostat",
    "38": "diagnostics",
    "41": "stopwatch",
    "42": "wakeups",
    "43": "wakeup",
    "44": "wakeup_opt",
}

# layout.json has no text alignment (the generator's "xcen"), and before 0.10.0 no text colour role ("fg").
# shortcut: these follow tools/gen_pages.py by hand, drop them once layout.json has both.
_RIGHT = re.compile(r"t_temp_out|t_temp_in|t_status|t_index")
_CENTER = re.compile(r"[hg]s\dl|t_tleft|t_tstate|b_t\d")
_MUTED = re.compile(r"t_room|t_date|t_temp_in|t_status|t_index|c\d|[hg]s\dl")
# Before 0.10.0 the background role is only known by the colour of the default theme.
_BG_ROLE_BY_COLOR = {"#0b1a2e": "bg", "#1c3a5e": "tile", "#13263f": "nav"}
_ROLE_KEYS = {
    "bg": "background",
    "tile": "tile",
    "nav": "nav",
    "accent": "accent",
    "text": "text_color",
    "muted": "muted",
}
_HOME_TEXTS = {"room": "t_room", "temp_out": "t_temp_out", "temp_in": "t_temp_in", "weather_icon": "i_weather"}
_TIMER_TEXTS = {
    "nl": {"title": "Kookwekker", "finished": "Tijd is om", "started": "Loopt", "paused": "Gepauzeerd"},
    "en": {"title": "Timer", "finished": "Time is up", "started": "Running", "paused": "Paused"},
}
UNAVAILABLE_COLOR = rgb565_hex(0x4208)

DAYS = {
    "nl": ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"),
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
}
MONTHS = {
    "nl": (
        *("januari", "februari", "maart", "april", "mei", "juni"),
        *("juli", "augustus", "september", "oktober", "november", "december"),
    ),
    "en": (
        *("January", "February", "March", "April", "May", "June"),
        *("July", "August", "September", "October", "November", "December"),
    ),
}

RETRY_S = 60  # after a failed download; the page asks every 2 seconds


@dataclass
class _Download:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    failed_at: float | None = None


DOWNLOAD: HassKey[_Download] = HassKey("nspanel_easy_custom_preview_download")


async def _async_layout(hass: HomeAssistant) -> dict[str, Any]:
    """The firmware's layout; one download at a time, and a pause after one that failed."""
    download = hass.data.setdefault(DOWNLOAD, _Download())
    async with download.lock:
        if download.failed_at is not None and time.monotonic() - download.failed_at < RETRY_S:
            raise LayoutError("not available")
        try:
            layout = await async_layout(hass)
        except LayoutError:
            download.failed_at = time.monotonic()
            raise
        download.failed_at = None
        return layout


def live_pages(settings: Mapping[str, Any]) -> list[str]:
    """The drawn pages that the panel has with these settings."""
    return ["home", *BUTTON_PAGES[: cf.grid_page_count(settings)], *([TIMER] if settings.get(cf.CONF_TIMER) else [])]


def clock_text(seconds: int) -> str:
    """The time left as the firmware's mmss() writes it."""
    minutes, rest = divmod(seconds, 60)
    return f"{minutes // 60}:{minutes % 60:02}:{rest:02}" if seconds >= 3600 else f"{minutes:02}:{rest:02}"


def remote_component(page: str, name: str, pages: list[str]) -> str | None:
    """The component a tap on a drawn part clicks, as preview.remote_component does for NSPanel Easy.

    "pages" are the panel's live_pages(): after home they form the page ring.
    """
    ring = pages[1:]
    prefix = "hs" if page == "home" else "gs"
    if match := re.fullmatch(rf"{prefix}(\d)[il]", name):
        return f"button0{match[1]}"
    if page == "home":
        if name in ("t_hwl", "t_hwr"):
            return "hw_bt_left" if name == "t_hwl" else "hw_bt_right"
        return f"page:{ring[0]}" if name == "b_more" and ring else None
    if name in ("b_home", "b_thome"):
        return "page:home"
    if name in ("b_prev", "b_next", "b_tprev", "b_tnext") and page in ring:
        step = 1 if name.endswith("next") else -1
        return f"page:{ring[(ring.index(page) + step) % len(ring)]}"
    return None


def localize(fmt: str, now: datetime, language: str) -> str:
    """strftime with the firmware's day and month names (short: 2 letters of the day, 3 of the month)."""
    day = DAYS.get(language, DAYS["en"])[now.weekday()]
    month = MONTHS.get(language, MONTHS["en"])[now.month - 1]
    names = {"%A": day, "%a": day[:2], "%B": month, "%b": month[:3]}
    return now.strftime(re.sub(r"%[AaBb]", lambda match: names[match[0]], fmt))


def _ring_in_use(settings: Mapping[str, Any], qrcode_value: str) -> bool:
    """Whether the panel has a page behind home: only then home has its grid button."""
    return bool(
        cf.grid_page_count(settings)
        or cf.entity_page_count(settings)
        or utilities_enabled(settings)
        or settings.get(cf.CONF_TIMER)
        or settings.get(cf.CONF_THERMOSTAT_RELAY)
        or ca.alarm_entity(settings)
        or cf.qrcode_call(settings, qrcode_value)[1]["value"]
    )


def _links(settings: Mapping[str, Any], page: str, weather: str, indoor: str) -> dict[str, dict[str, str]]:
    """Per component: the settings card a tap in the editor opens, and the entity it shows."""
    links: dict[str, dict[str, str]] = {}

    def link(items: Any, names: tuple[str, ...], card: str) -> None:
        for index, item in enumerate(items or [], start=1):
            entity = str(item.get("entity") or "") if isinstance(item, Mapping) else ""
            for name in names:
                links[name.format(index)] = {"card": card, "entity": entity}

    if page == TIMER:
        return {name: {"card": "custom"} for name in ("t_ttitle", "t_tleft", "t_tstate")}
    if page != "home":
        number = BUTTON_PAGES.index(page)
        card = f"buttons_{number + 1}"
        pages = settings.get("button_pages") or []
        link(pages[number].get("buttons") if number < len(pages) else [], ("gs{}i", "gs{}l"), card)
        links["t_title"] = {"card": card}
        return links
    outdoor = str(settings.get("outdoor_temp_entity") or "") or weather
    link(settings.get(CONF_HOME_BUTTONS), ("hs{}i", "hs{}l"), "home")
    link(settings.get(CONF_HOME_VALUES), ("v{}i", "v{}t"), "home")
    link(settings.get(CONF_CHIPS), ("c{}",), "chips")
    links["t_time"] = links["t_date"] = {"card": "datetime"}
    links["i_weather"] = {"card": "home", "entity": weather}
    links["t_temp_out"] = {"card": "home", "entity": outdoor}
    links["t_temp_in"] = {"card": "home", "entity": indoor}
    return links


async def async_render(
    hass: HomeAssistant,
    settings: Mapping[str, Any],
    page: str,
    now: datetime | None = None,
    panel: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """What a panel with the custom firmware shows on one of PAGES, in the form preview.render() answers.

    "panel" holds the panel's own entities (preview.panel_entities), its "room" and its "timer" (state and
    seconds left). Raises LayoutError.
    """
    layout = await _async_layout(hass)
    size = await async_get_preview_data(hass)
    icon_sets = await async_load(hass)
    panel = panel or {}
    now = now or dt_util.now()
    entities: set[str] = set()

    def get_state(entity: str) -> str | None:
        entities.add(entity)
        state = hass.states.get(entity)
        return state.state if state else None

    def get_attr(entity: str, attribute: str) -> Any:
        entities.add(entity)
        state = hass.states.get(entity)
        return state.attributes.get(attribute) if state else None

    def get_icon(entity: str, own: str) -> str:
        entities.add(entity)
        return ha_icon(hass, entity, own, icon_sets)

    def friendly_name(entity: str) -> str:
        state = hass.states.get(entity)
        return state.name if state else ""

    def decimals(entity: str) -> int | None:
        value = hv.decimals(hass, entity)
        return None if value == 255 else value

    weather = resolve_weather(settings, sorted(hass.states.async_entity_ids("weather")))
    calls = cf.config_calls(
        settings,
        weather,
        get_state,
        get_attr,
        get_icon,
        friendly_name,
        "",
        panel,
        decimals,
        str(panel.get("room") or ""),
    )
    colors = {role: rgb565_hex(rgb565(cf.theme(settings)[key])) for role, key in _ROLE_KEYS.items()}
    language = str(settings.get(cf.CONF_LANGUAGE) or "en")
    grid_page = -1 if page == TIMER else PAGES.index(page)  # -1: no slots
    grid_pages = cf.grid_page_count(settings)

    shown: dict[str, dict[str, Any]] = {}  # component -> what the firmware changed on it
    hidden: set[str] = set()
    indoor = str(settings.get("indoor_temp_entity") or "")

    def put(name: str, text: str, color: str | None = None) -> None:
        shown[name] = {"text": text, **({"color": color} if color else {})}

    if page == "home":
        put("t_time", now.strftime(str(settings.get("time_format") or "%H:%M")))
        put("t_date", localize(str(settings.get("date_format") or "%A %e %B"), now, language))
        # A bar the integration does not set follows the panel's relay.
        for name, relay in (("t_hwl", "relay1"), ("t_hwr", "relay2")):
            entity = str(panel.get(relay) or "")
            on = bool(entity) and get_state(entity) == STATE_ON
            shown[name] = {"text": "", "bg": colors["accent" if on else "nav"]}
        qrcode = cf.qrcode_entity(settings)
        if not _ring_in_use(settings, (get_state(qrcode) or "") if qrcode else ""):
            hidden.add("b_more")
    elif page == TIMER:
        state, left = panel.get("timer") or ("", 0)
        texts = _TIMER_TEXTS.get(language, _TIMER_TEXTS["en"])
        put("t_ttitle", texts["title"])
        put("t_tleft", clock_text(left), colors["accent"] if state == "finished" else None)
        put("t_tstate", texts.get(state, ""))
        put("b_tstart", icon_char("mdi:pause" if state == "started" else "mdi:play"))
    else:
        put("t_title", "")
        put("t_index", f"{grid_page}/{max(grid_pages, grid_page)}")
        if grid_pages <= 1:
            hidden |= {"b_prev", "b_next"}
        hidden |= {f"gs{n}{part}" for n in range(1, cf.CUSTOM_GRID_SLOTS + 1) for part in "il"}

    for action, data in calls:
        if action == "slot" and data["page"] == grid_page:
            names = [f"{'gs' if grid_page else 'hs'}{data['slot']}{part}" for part in "il"]
            if not data["icon"] and not data["label"]:
                hidden.update(names)
                continue
            hidden.difference_update(names)
            icon_color = rgb565_hex(data["color_on"] if data["state"] > 0 else data["color_off"])
            off = data["state"] < 0
            put(names[0], data["icon"], UNAVAILABLE_COLOR if off else icon_color)
            put(names[1], data["label"], UNAVAILABLE_COLOR if off else colors["muted"])
        elif action == "grid_page" and page != "home" and data["page"] == grid_page:
            put("t_title", data["title"])
        elif page != "home":
            continue
        elif action == "home_text":
            put(_HOME_TEXTS[data["field"]], data["value"])
        elif action == "home_value":
            names = [f"v{data['index']}i", f"v{data['index']}t"]
            if not data["icon"] and not data["value"]:
                hidden.update(names)
            put(names[0], data["icon"], rgb565_hex(data["color"]))
            put(names[1], data["value"])
        elif action == "chip":
            put(f"c{data['index']}", data["icon"], rgb565_hex(data["color"]))
            if not data["icon"]:
                hidden.add(f"c{data['index']}")
        elif action == "hw_bar":
            bar = "t_hwl" if data["side"] == "left" else "t_hwr"
            shown[bar] = {"text": "", "bg": colors["accent" if data["state"] > 0 else "nav"]}
            if data["state"] < 0:
                hidden.add(bar)

    if page == "home" and not shown["t_temp_in"]["text"]:  # the panel's own sensor
        indoor = str(panel.get("temperature") or "")
        put("t_temp_in", cf.temperature(get_state(indoor), settings) if indoor else "")

    links = _links(settings, page, weather, indoor)
    items = []
    drawn = "grid" if page in BUTTON_PAGES else page
    for comp in next((p["components"] for p in layout.get("pages", []) if p["name"] == drawn), []):
        if comp["name"] in hidden:
            continue
        what = shown.get(comp["name"], {})
        text = str(what.get("text", comp.get("txt") or ""))
        icons = str(comp.get("font") or "").startswith("Icons")
        bg = comp.get("bg") or _BG_ROLE_BY_COLOR.get(str(comp.get("bco")), "bg")
        fg = comp.get("fg") or ("muted" if _MUTED.fullmatch(comp["name"]) else "text")
        item = {key: comp[key] for key in ("name", "x", "y", "w", "h")}
        item["size"] = int(re.sub(r"\D", "", str(comp.get("font") or "")) or 16)
        item["color"] = what.get("color") or colors[fg]
        item["align"] = (
            "right"
            if _RIGHT.fullmatch(comp["name"])
            else "center"
            if icons or _CENTER.fullmatch(comp["name"])
            else "left"
        )
        box = what.get("bg") or colors[bg]
        if box != colors["bg"]:
            item["box"] = box
        if icons:
            if icon := glyph_icon(text):
                item["icon"] = icon
        elif text.strip():
            item["text"] = text
        if not {"box", "icon", "text"} & set(item):
            continue
        items.append({**item, **{k: v for k, v in links.get(comp["name"], {}).items() if v}})
    return {
        "page": page,
        "background": colors["bg"],
        "background_picture": None,
        "width": size["width"],
        "height": size["height"],
        "release": CUSTOM_REF,
        "housing": housing_color(settings),
        "items": items,
        "entities": sorted(e for e in entities if is_entity(e)),
    }

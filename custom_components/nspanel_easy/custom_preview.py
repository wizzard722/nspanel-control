"""The screen of a panel with the custom firmware, for the live preview and "Now on the panel" (ADR 0032).

The places, fonts, theme roles and tiles come from the firmware's own ``layout/layout.json``; what is on the screen
comes from the actions the integration sends to such a panel (``custom_firmware`` and ``custom_screens``), replayed
here the way the firmware draws them (its ``draw_home``, ``draw_grid``, ``draw_timer``, ``draw_stopwatch``,
``draw_wakeups``, ``draw_weather``, ``draw_climate``, ``draw_media``, ``draw_alarm``, ``draw_details``,
``draw_cover`` and ``draw_saver``).
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey

from . import custom_alarm as ca
from . import custom_covers as cc
from . import custom_details as cd
from . import custom_firmware as cf
from . import custom_screens as cs
from . import custom_wakeups as cw
from . import home_values as hv
from .climate_page import climate_entity
from .const import BUTTON_PAGES, FRONTEND_URL, HOME_VALUE_COUNT
from .custom_layout import LayoutError, async_layout
from .custom_release import CUSTOM_REF
from .entity_pages import UNAVAILABLE, format_value
from .ha_icons import async_load, ha_icon
from .panel_hardware import ON_STATES, icon_char
from .preview import async_get_preview_data, housing_color
from .preview_pages import glyph_icon, rgb565_hex
from .settings import is_entity, resolve_weather
from .utilities import enabled as utilities_enabled
from .utilities import rgb565
from .versions import parse_firmware_version
from .weather_pages import async_forecast, day_slots

EASY, CUSTOM = "easy", "custom"
FIRMWARES = (EASY, CUSTOM)
# Settings page of the buttons -> the firmware's grid page. A page shows 6 slots; the rest is on its second part.
GRIDS = {"homebuttons": 0, **{page: number for number, page in enumerate(BUTTON_PAGES, start=1)}}
SECOND = "-2"
WEATHER = "weather"  # as the weather card of Home Assistant (firmware ADR 0061)
TILES = 6
TIMER = "timer"  # the kitchen timer page (firmware ADR 0032)
STOPWATCH = "stopwatch"  # firmware ADR 0044
WAKEUPS = "wakeups"  # the alarm clocks (firmware ADR 0045), 3 a page
WAKEUP_PAGES = (WAKEUPS, "wakeups2", "wakeups3")
WAKEUP_ROWS = 3
# The pages outside the page ring: opened from a button, and the clock that comes when nobody touches the panel
DETAILS, COVER, SCREENSAVER = "details", "cover", "screensaver"
# The pages that are drawn, in the order of the page ring
PAGES = (
    "home",
    *(page + part for page in GRIDS for part in ("", SECOND)),
    *(WEATHER, TIMER, STOPWATCH, *WAKEUP_PAGES, "climate", "media"),
    *("alarm", DETAILS, COVER, SCREENSAVER),
)

# Page numbers in the firmware's page event (its docs/api.md) -> the integration's page names.
PAGE_NAMES = {
    "0": "home",
    **{str(number): page for number, page in enumerate(BUTTON_PAGES, start=1)},
    "7": "homebuttons",
    "8": "boot",
    "9": "notification",
    **{str(10 + number): f"entitypage0{number}" for number in range(1, 5)},
    "20": WEATHER,
    "21": SCREENSAVER,
    "30": DETAILS,
    "31": "qrcode",
    "32": "utilities",
    "33": "graph",
    "34": TIMER,
    "35": "alarm",
    "36": "countdown",
    "37": "climate",
    "38": "diagnostics",
    "39": "media",
    "41": STOPWATCH,
    "42": WAKEUPS,
    "43": "wakeup",
    "44": "wakeup_opt",
    "45": "settings",
    cc.COVER_PAGE: COVER,
}

# layout.json has no text alignment (the generator's "xcen").
# shortcut: these follow tools/gen_pages.py by hand, drop them once layout.json has it.
_RIGHT = re.compile(r"t_temp_out|t_status|t_hr\dv|t_mlen|t_mvol|t_stime|t_dsv|t_now|t_range")
_CENTER = re.compile(r"g\d[jmk]|t_h(label|set|now)|t_t[hms][02]?|t_tc\d|t_sstate|b_w\w+|d\dl")
_LEFT_ICON = re.compile(r"g\di|(qr|alarm)_icon")
PARTS = ("icon", "label")  # of a button for a page on home
_BOLD = ("Inter20", "Inter26", "Inter44", "Inter60", "Inter110")  # drawn semi-bold (the firmware's make_fonts.py)
_ROLE_KEYS = {
    "bg": "background",
    "tile": "tile",
    "nav": "nav",
    "accent": "accent",
    "text": "text_color",
    "muted": "muted",
    "pressed": "tile_pressed",
}
_TIMER_TEXTS = {
    "nl": {"title": "Kookwekker", "finished": "Tijd is om", "started": "Kookwekker loopt"},
    "en": {"title": "Timer", "finished": "Time is up", "started": "Timer running"},
}
_STOPWATCH_TEXTS = {
    "nl": {"started": "Loopt", "stopped": "Gestopt"},
    "en": {"started": "Running", "stopped": "Stopped"},
}
_WAKEUP_TEXTS = {
    "nl": {"title": "Wekkers", "new": "Nieuwe wekker", "on": "Aan", "off": "Uit"},
    "en": {"title": "Alarm clocks", "new": "New alarm clock", "on": "On", "off": "Off"},
}
ART_COLOR = 0x7D7C  # the note on the media page, and the glass on the page of a cover
ALARM_ICONS = {
    "disarm": "mdi:shield-off",
    "arm_away": "mdi:lock",
    "arm_home": "mdi:home",
    "arm_night": "mdi:weather-night",
    "arm_vacation": "mdi:airplane",
}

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

# The firmware versions that changed what is drawn
CLIMATE_PULL_VERSION = QR_BUTTON_VERSION = (0, 13, 6)  # the climate page left the page ring; the QR code button came
BLUETOOTH_ICON_VERSION = (0, 13, 7)
QR_RING_VERSION = (0, 13, 9)  # the QR code page left the page ring while home has its button
WEATHER_TAP_VERSION = (1, 0, 3)  # the weather page left the page ring: only a tap on the weather on home opens it
HUNDREDTHS_VERSION = (0, 13, 12)  # the stopwatch shows them
DIM_BAR_VERSION = SMALL_BLUETOOTH_VERSION = (0, 13, 14)  # the bar in the button of a lamp; the icon as small as Wi-Fi
COVER_BAR_VERSION = (0, 13, 15)  # the covered part in the button of a cover (ADR 0044)
# These pages looked different before; without an entry a page is drawn for all firmware
PAGE_VERSIONS = {"alarm": (0, 13, 22), SCREENSAVER: (0, 13, 18), WEATHER: (1, 0, 2)}
ALARM_BUTTON_VERSION = (0, 13, 22)  # on home; the alarm page then leaves the page ring
HOME_PLACES_VERSION = SMALL_CHIP_VERSION = (1, 0, 1)  # what is where on home; chips as small as Wi-Fi
SLIDER_VERSION = (0, 13, 17)  # on the details page (ADR 0042)
DIM_VERSION = (1, 0, 1)  # the hardware buttons change that slider for a lamp (ADR 0046)
# The domains with something to show on the details page, the one for the preview of the settings first
DETAIL_DOMAINS = ("fan", "light", "select", "lock")

# The panel's own choice of screensaver (firmware ADR 0055): the options of its "Screensaver" select
SAVER_CLOCK, SAVER_WEATHER, SAVER_PICTURES = "Clock", "Clock and weather", "Pictures"
SAVER_PICTURE_MIN = 10

# The bar in the button of a dimmable lamp (ADR 0040): on a dark and on a light theme
DIM_BAR_DARK, DIM_BAR_LIGHT = [127, 102, 60], [251, 209, 101]
HALF_BUTTON = 63  # the width of the alarm and the QR code button on home when both are there
DIM_BAR_MIN = 4  # pixels, so that 1% shows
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


def panel_firmware(hass: HomeAssistant, device_id: str) -> dict[str, Any]:
    """What the drawing needs to know of the panel's firmware: its version, and whether it is a Bluetooth proxy.

    The bluetooth integration has an entry for each proxy, and removes it when the firmware loses the proxy.
    shortcut: a proxy that stopped scanning still counts, ask the scanner itself if that shows up in practice.
    """
    device = dr.async_get(hass).async_get(device_id)
    return {
        "firmware": parse_firmware_version(device.sw_version if device else None),
        "bluetooth": any(
            entry.data.get("source_device_id") == device_id for entry in hass.config_entries.async_entries("bluetooth")
        ),
        **{
            key: entry.entity_id
            for entry in er.async_entries_for_device(er.async_get(hass), device_id)
            for key, domain, end in (
                ("saver", "select", "_screensaver"),
                ("saver_picture_min", "number", "_screensaver_picture_time"),
            )
            if entry.platform == "esphome" and entry.domain == domain and entry.entity_id.endswith(end)
        },
    }


def _before(panel: Mapping[str, Any] | None, version: tuple[int, int, int]) -> bool:
    """Whether the panel has older firmware; without a panel, or a version, the drawing follows the newest."""
    own = (panel or {}).get("firmware")
    return own is not None and own < version


def packs(panel: Mapping[str, Any]) -> bool:
    """Whether the panel fills the places of home in order, because its firmware does not know home_places."""
    return _before(panel, HOME_PLACES_VERSION)


def draws(page: str, panel: Mapping[str, Any]) -> bool:
    """Whether a page can be drawn as the panel shows it: some looked different on older firmware."""
    return page in PAGES and not _before(panel, PAGE_VERSIONS.get(page, (0, 0, 0)))


def _qr_button(settings: Mapping[str, Any], panel: Mapping[str, Any] | None, code: str) -> bool:
    """Whether home has the button for the QR code page: switched on, with a code, on firmware that has it."""
    return bool(
        cf.qrcode_button_call(settings)[1]["enabled"]
        and cf.qrcode_call(settings, code)[1]["value"]
        and not _before(panel, QR_BUTTON_VERSION)
    )


def _alarm_button(settings: Mapping[str, Any], panel: Mapping[str, Any] | None) -> bool:
    return bool(ca.button_call(settings)[1]["enabled"]) and not _before(panel, ALARM_BUTTON_VERSION)


def _alarm_in_ring(settings: Mapping[str, Any], panel: Mapping[str, Any] | None) -> bool:
    return bool(ca.alarm_entity(settings)) and not _alarm_button(settings, panel)


def _weather_in_ring(settings: Mapping[str, Any], panel: Mapping[str, Any] | None, weather: str) -> bool:
    page = weather and settings.get(cf.CONF_WEATHER_PAGE) is not False
    return bool(page) and _before(panel, WEATHER_TAP_VERSION)


def button_page(page: str) -> str:
    """The page of the settings behind a drawn page of buttons ("home" for the home buttons)."""
    base = page.removesuffix(SECOND)
    return "home" if base == "homebuttons" else base


def _part(page: str) -> int:
    return 1 if page.endswith(SECOND) else 0


def live_pages(settings: Mapping[str, Any], panel: Mapping[str, Any] | None = None, weather: str = "") -> list[str]:
    """The drawn pages in the page ring that the panel has with these settings; ``weather``: its weather entity.

    The climate page is only in it on firmware before 0.13.6; see pull_page.
    """
    used = {(page, (slot - 1) // TILES) for page, slot, _button in cf.used_slots(settings)}
    pages = ["home"]
    for page, number in GRIDS.items():
        if (number, 0) in used or 0 < number <= cf.grid_page_count(settings):
            pages.append(page)
        if (number, 1) in used:
            pages.append(page + SECOND)
    if _weather_in_ring(settings, panel, weather) and draws(WEATHER, panel or {}):
        pages.append(WEATHER)
    if settings.get(cf.CONF_TIMER):
        pages.append(TIMER)
    if settings.get(cf.CONF_STOPWATCH):
        pages.append(STOPWATCH)
    clocks = (panel or {}).get(WAKEUPS, [])  # None: RoomControl does not know the panel's room
    if settings.get(cw.CONF_WAKEUPS) and clocks is not None:
        pages += WAKEUP_PAGES[: max(1, -(-len(clocks) // WAKEUP_ROWS))]
    if _before(panel, CLIMATE_PULL_VERSION) and cs.ring_climate(settings, panel or {}):
        pages.append("climate")
    if cs.media_entity(settings):
        pages.append("media")
    if _alarm_in_ring(settings, panel) and draws("alarm", panel or {}):
        pages.append("alarm")
    return pages


def pull_page(settings: Mapping[str, Any], panel: Mapping[str, Any]) -> str | None:
    """The page a swipe down opens, when it is not one of the sideways pages (firmware 0.13.6)."""
    return "climate" if not _before(panel, CLIMATE_PULL_VERSION) and cs.ring_climate(settings, panel) else None


def _example(settings: Mapping[str, Any], page: str) -> str:
    """The entity to show in the editor on a page that opens from a button; "" when no button opens it."""
    entities = [str(button["entity"]) for _page, _slot, button in cf.used_slots(settings)]
    domains = ("cover",) if page == COVER else DETAIL_DOMAINS
    return next((entity for domain in domains for entity in entities if entity.startswith(f"{domain}.")), "")


def editor_pages(settings: Mapping[str, Any], weather: str = "") -> list[str]:
    """The pages to choose from in the editor: also the button pages that are still empty."""
    live = live_pages(settings) + [page for page in (DETAILS, COVER) if _example(settings, page)]
    if weather and settings.get(cf.CONF_WEATHER_PAGE) is not False:
        live.append(WEATHER)
    if ca.alarm_entity(settings):
        live.append("alarm")
    if cf.rest_times(settings)[0]:
        live.append(SCREENSAVER)
    return [page for page in PAGES if page in live or page in BUTTON_PAGES or page == pull_page(settings, {})]


def drawable(settings: Mapping[str, Any], page: str, weather: str = "") -> bool:
    """Whether the editor can ask for this page: also the second part of a page of buttons, to fill its places."""
    return page in editor_pages(settings, weather) or page.removesuffix(SECOND) in GRIDS


def _button_places(place: Any, count: int) -> list[list[int]]:
    """The place on home for the alarm and the QR code button: one has all of it, two have a half each."""
    x, y, w, h = place
    return [[x, y, w, h]] if count < 2 else [[x, y, HALF_BUTTON, h], [x + w - HALF_BUTTON, y, HALF_BUTTON, h]]


def places(layout: Mapping[str, Any], page: str, buttons: Sequence[str] = ()) -> dict[str, list[int]]:
    """Where the person can put something on a page, empty or not: name of the part -> x, y, w, h (ADR 0045).

    ``buttons``: those that share the last place on home.
    """
    tiles = layout.get("tiles") or {}
    if page == "home":
        found = {f"v{number}": tile for number, tile in enumerate(tiles.get("home", []), start=1)}
        shared = _button_places(tiles["qr"], len(buttons)) if "qr" in tiles else []
        chips = {c["name"]: c for p in layout.get("pages", []) if p["name"] == "home" for c in p["components"]}
        if (first := chips.get("c1")) and (last := chips.get("c4")):  # room for four: more would lie over the dots
            found["chips"] = [last["x"], last["y"], first["x"] + first["w"] - last["x"], last["h"]]
        return found | dict(zip(buttons, shared, strict=False))
    if page.removesuffix(SECOND) not in GRIDS:
        return {}
    slots = cf.CUSTOM_GRID_SLOTS if GRIDS[page.removesuffix(SECOND)] else cf.CUSTOM_HOME_SLOTS
    shown = slots - TILES if _part(page) else TILES
    return {f"g{number}": tile for number, tile in enumerate(tiles.get("grid", [])[:shown], start=1)}


def _ring(
    settings: Mapping[str, Any], drawn: list[str], weather: str, code: str, panel: Mapping[str, Any]
) -> list[str]:
    """Every page in the page ring, in the panel's order, also those that are not drawn: they count for the dots."""
    qr = cf.qrcode_call(settings, code)[1]["value"] and (
        _before(panel, QR_RING_VERSION) or not _qr_button(settings, panel, code)
    )
    buttons = [page for page in drawn if page == "home" or page.removesuffix(SECOND) in GRIDS]
    return [
        *buttons,
        *["entities"] * cf.entity_page_count(settings),
        *[WEATHER] * _weather_in_ring(settings, panel, weather),
        *["utilities"] * bool(utilities_enabled(settings)),
        *[page for page in drawn if page in (TIMER, STOPWATCH, *WAKEUP_PAGES)],
        *["thermostat"] * bool(settings.get(cf.CONF_THERMOSTAT_RELAY) and _before(panel, CLIMATE_PULL_VERSION)),
        *[page for page in drawn if page in ("climate", "media")],
        *["alarm"] * _alarm_in_ring(settings, panel),
        *["qrcode"] * bool(qr),
    ]


def clock_text(seconds: int) -> str:
    """The time left as the firmware's mmss() writes it."""
    minutes, rest = divmod(seconds, 60)
    return f"{minutes // 60}:{minutes % 60:02}:{rest:02}" if seconds >= 3600 else f"{minutes:02}:{rest:02}"


def remote_component(page: str, name: str) -> str | None:
    """The component a tap on a drawn part clicks, as preview.remote_component does for NSPanel Easy."""
    if name in ("i_close", "b_dback") or page == SCREENSAVER:
        return "page:home"
    if name == "t_top":
        return None if page == "home" else "page:home"
    if page == "home":
        return {
            "t_hwl": "hw_bt_left",
            "t_hwr": "hw_bt_right",
            **dict.fromkeys(("i_weather", "t_temp_out", "t_status"), f"page:{WEATHER}"),
            **dict.fromkeys(("qr", "qr_icon", "qr_label"), "page:qrcode"),
            **dict.fromkeys(("alarm", "alarm_icon", "alarm_label"), "page:alarm"),
        }.get(name)
    if page.removesuffix(SECOND) in GRIDS and (match := re.fullmatch(r"g(\d)[a-z]?", name)):
        return f"button0{int(match[1]) + _part(page) * TILES}"
    return None


def localize(fmt: str, now: datetime, language: str) -> str:
    """strftime with the firmware's day and month names (short: 2 letters of the day, 3 of the month)."""
    day = DAYS.get(language, DAYS["en"])[now.weekday()]
    month = MONTHS.get(language, MONTHS["en"])[now.month - 1]
    names = {"%A": day, "%a": day[:2], "%B": month, "%b": month[:3]}
    return now.strftime(re.sub(r"%[AaBb]", lambda match: names[match[0]], fmt))


def _mix(one: int, two: int, percent: int) -> int:
    """The firmware's mix(): part of the way from one RGB565 colour to another."""
    parts = []
    for shift, mask in ((11, 31), (5, 63), (0, 31)):
        a, b = one >> shift & mask, two >> shift & mask
        parts.append((a * (100 - percent) + b * percent + 50) // 100 << shift)
    return sum(parts)


def _to_and_fro(step: int, span: int) -> int:
    """The firmware's to_and_fro(): up and down between 0 and "span", one step each time."""
    step %= 2 * span
    return min(step, 2 * span - step)


def _luma(color: int) -> int:
    return (color >> 11) * 6 + (color >> 5 & 63) * 6 + (color & 31) * 2


def _background(layout: Mapping[str, Any], page: str, theme: Mapping[str, Any]) -> str | None:
    """The picture behind a page: when the display file has one with the theme's name, on the pages that show it."""
    name = theme["name"]
    shown = any(p["name"] == page and p.get("background") for p in layout.get("pages", []))
    if not shown or name not in cf.BACKGROUND_THEMES or name not in layout.get("backgrounds", []):
        return None
    return f"{FRONTEND_URL}/pictures/background-{name}.png"


class _Screen:
    """The parts of a drawn page, in the order the firmware draws them; colours are RGB565 as on the panel."""

    def __init__(self, layout: Mapping[str, Any], page: str, theme: Mapping[str, Any]) -> None:
        self.picture = _background(layout, page, theme)
        self.comps = {c["name"]: c for p in layout.get("pages", []) if p["name"] == page for c in p["components"]}
        self.tiles: Mapping[str, list[list[int]]] = layout.get("tiles") or {}
        self.color = {role: rgb565(theme[key]) for role, key in _ROLE_KEYS.items()}
        self.color["secondary"] = _mix(self.color["text"], self.color["muted"], 65)
        self.color["on_accent"] = self.text_on(self.color["accent"])
        self.items: list[dict[str, Any]] = []

    def text_on(self, color: int) -> int:
        """The text colour on a colour: background or text, whichever differs most from it."""
        bg, text = self.color["bg"], self.color["text"]
        return bg if abs(_luma(bg) - _luma(color)) >= abs(_luma(text) - _luma(color)) else text

    def box(self, name: str, place: Sequence[float], radius: float, fill: int, border: int = -1) -> None:
        x, y, w, h = place
        item = {"name": name, "x": x, "y": y, "w": w, "h": h, "box": rgb565_hex(fill), "radius": radius}
        if border not in (-1, fill):
            item["border"] = rgb565_hex(border)
        self.items.append(item)

    def text(self, name: str, text: str, color: int | None = None) -> None:
        comp = self.comps.get(name)
        if comp is None or not text.strip():
            return
        font = str(comp.get("font") or "")
        icons = font.startswith("Icons")
        item = {key: comp[key] for key in ("name", "x", "y", "w", "h")}
        item["size"] = int(re.sub(r"\D", "", font) or 16)
        item["color"] = rgb565_hex(self.color[comp.get("fg") or "text"] if color is None else color)
        if _RIGHT.fullmatch(name):
            item["align"] = "right"
        else:
            centered = _CENTER.fullmatch(name) or (icons and not _LEFT_ICON.fullmatch(name))
            item["align"] = "center" if centered else "left"
        if icons:
            if (icon := glyph_icon(text)) is None:
                return
            item["icon"] = icon
        else:
            item["text"] = text
            if font in _BOLD:
                item["bold"] = True
        self.items.append(item)

    def bar(self, name: str, x: int, y: int, w: int, part: int, color: int) -> None:
        self.box(name, (x - 3, y, w + 6, 7), 3.5, self.color["nav"])
        if part > 0:
            self.box(name, (x - 3, y, min(part, w) + 6, 7), 3.5, color)

    def top(self, title: str, total: int, shown: int, chips: int = 0) -> None:
        """The top bar: title, Wi-Fi and a dot for each page in the ring (many: "3/12"), if the chips leave room."""
        self.text("t_top", title)
        self.text("i_wifi", icon_char("mdi:wifi"))
        if "i_close" in self.comps:  # the cross to home, on every page but home
            self.text("i_close", icon_char("mdi:close"))
        width = 48 if total > 9 else (total - 1) * 12 + 8
        if total < 2 or shown < 0 or 225 + width / 2 > 416 - 32 * chips:
            return
        if total > 9:
            place = {"name": "dots", "x": 201, "y": 6, "w": 48, "h": 18, "size": 16, "align": "center"}
            self.items.append({**place, "color": rgb565_hex(self.color["muted"]), "text": f"{shown + 1}/{total}"})
            return
        off = _mix(self.color["bg"], self.color["muted"], 40)
        for index in range(total):
            x = 225 - (total - 1) * 6 + index * 12
            self.box("dots", (x - 3.5, 11.5, 7, 7), 3.5, self.color["accent"] if index == shown else off)

    # ----- the pages -----

    def home(
        self, state: Mapping[str, Any], own_temperature: str, indoor: str, bars: tuple[bool, bool], places: list[int]
    ) -> list[int]:
        """Home; answers which value each tile shows (0 = the indoor temperature, -1 = none).

        ``places``: what goes where; without it the tiles fill up in order, as before firmware 1.0.1.
        """
        color, texts = self.color, state["texts"]
        self.text("t_time", state["time"])
        self.text("t_date", state["date"], color["secondary"])
        self.text("i_weather", texts.get("weather_icon", ""), color["accent"])
        self.text("t_temp_out", texts.get("temp_out", ""))
        self.text("t_status", texts.get("status", ""), color["secondary"])
        temperature = texts.get("temp_in") or own_temperature
        tiles = [(0, indoor, temperature, -1)] if temperature.strip() else []  # a space hides the panel's own sensor
        tiles += [(n, *state["values"][n]) for n in sorted(state["values"]) if places or n <= HOME_VALUE_COUNT]
        if places:
            shown = {tile[0]: tile for tile in tiles}
            tiles = [shown.get(place, (-1, "", "", -1)) for place in places]
        for number, (tile, (n, label, value, own)) in enumerate(
            zip(self.tiles.get("home", []), tiles, strict=False), 1
        ):
            if n < 0:
                continue
            self.box(f"v{number}", tile, 8, color["tile"])
            self.text(f"v{number}l", label)
            self.text(f"v{number}t", value, own if own >= 0 else None)
        for number, (icon, chip_color) in enumerate(state["chips"], start=1):
            self.text(f"c{number}", icon, chip_color)
        for name, on in zip(("t_hwl", "t_hwr"), bars, strict=True):
            comp = self.comps[name]
            if on or not self.picture:
                self.box(name, [comp[key] for key in "xywh"], 0, color["accent" if on else "bg"])
        return [tile[0] for tile in tiles]

    def home_buttons(self, buttons: Sequence[tuple[str, str, int, str]]) -> None:
        """The buttons for the alarm and the QR code page: one with its name, or both as an icon in half the place."""
        both = len(buttons) > 1
        shared = _button_places(self.tiles["qr"], len(buttons))
        for place, (name, icon, color, label) in zip(shared, buttons, strict=False):
            self.box(name, place, 8, self.color["tile"], self.color["nav"])
            self.comps |= {f"{name}_{part}": {**self.comps[f"qr_{part}"], "name": f"{name}_{part}"} for part in PARTS}
            if both:
                self.comps[f"{name}_icon"] |= {"x": place[0] + 14, "y": place[1] + 13, "w": 34, "h": 34}
            self.text(f"{name}_icon", icon, color)
            if not both:
                self.text(f"{name}_label", label)

    def grid(self, slots: Mapping[int, dict[str, Any]], part: int, dim_bars: bool, cover_bars: bool) -> None:
        color = self.color
        fabric = _mix(color["tile"], color["text"], 25)
        bar_color = rgb565_hex(rgb565(DIM_BAR_LIGHT if _luma(color["tile"]) > 313 else DIM_BAR_DARK))
        for number, tile in enumerate(self.tiles.get("grid", []), start=1):
            if (slot := slots.get(part * TILES + number)) is None:
                continue
            on, gone = slot["state"] > 0, slot["state"] < 0
            dimmed = _mix(color["muted"], color["tile"], 40)  # unavailable
            self.box(f"g{number}", tile, 9, color["pressed" if on else "tile"], color["accent" if on else "nav"])
            icon_color = slot["color_on"] if on else slot["color_off"]
            if bar := dim_bars and on and slot.get("dim", -1) > 0:
                height = max(DIM_BAR_MIN, (tile[3] * slot["dim"] + 50) // 100)
                self.items[-1] |= {"bar": height, "bar_color": bar_color}
                place = self.comps[f"g{number}i"]
                if tile[1] + tile[3] - height < place["y"] + place["h"]:  # the accent is hard to read on the bar
                    icon_color = color["text"]
            level, shape = slot.get("cover", (cc.NO_POSITION, ""))
            part_covered = 0 if level == cc.NO_POSITION or gone or not cover_bars else cc.covered(level, shape)
            if part_covered:
                if shape == "curtain":  # the width of each side
                    size, side = (tile[2] * part_covered + 100) // 200, "sides"
                else:
                    size, side = (tile[3] * part_covered + 50) // 100, "top"
                self.items[-1] |= {"bar": max(DIM_BAR_MIN, size), "bar_color": rgb565_hex(fabric), "bar_from": side}
                if not on:
                    icon_color = color["text"]
            icon, label, info = "jmk" if slot.get("centered") else "ins"
            self.text(f"g{number}{icon}", slot["icon"], dimmed if gone else icon_color)
            self.text(f"g{number}{label}", slot["label"], dimmed if gone else color["text"])
            info_color = _mix(color["accent"], color["text"], 85 if bar else 50) if on else color["muted"]
            if part_covered:
                info_color = _mix(color["text"], color["muted"], 35)
            self.text(f"g{number}{info}", slot.get("info", ""), info_color)

    def keys(self, shown: Mapping[str, str], accent: Sequence[str] = ()) -> None:
        """A page with keys of the display itself: their boxes, and the texts of the layout or those in "shown"."""
        for name, comp in self.comps.items():
            if name == "i_close":  # drawn with the top bar
                continue
            if (role := comp.get("bg") or "bg") != "bg":
                self.box(name, [comp[key] for key in "xywh"], 0, self.color[role])
            self.text(name, shown.get(name, comp.get("txt") or ""), self.color["accent"] if name in accent else None)

    def timer(self, state: str, left: int) -> None:
        """Hours, minutes and seconds as wheels; the numbers above and below only show while it stands still."""
        shown = {"b_tstart": icon_char("mdi:pause" if state == "started" else "mdi:play")}
        for name, value, size in (("t_th", left // 3600, 24), ("t_tm", left // 60 % 60, 60), ("t_ts", left % 60, 60)):
            shown[name] = f"{value:02}"
            if state not in ("started", "finished"):
                shown[f"{name}0"] = f"{(value - 1) % size:02}"
                shown[f"{name}2"] = f"{(value + 1) % size:02}"
        self.keys(shown, ("t_th", "t_tm", "t_ts") if state == "finished" else ())

    def stopwatch(self, state: str, seconds: int, texts: Mapping[str, str], separator: str | None) -> None:
        """The separator of the hundredths, None on firmware without them. Its event has whole seconds, so only zero
        shows them: any other number would be made up."""
        play = icon_char("mdi:pause" if state == "started" else "mdi:play")
        shown = {"t_stime": clock_text(seconds), "t_sstate": texts.get(state, ""), "b_sstart": play}
        if separator and state in ("", "reset"):
            shown["t_shund"] = f"{',' if separator == ',' else '.'}00"
        self.keys(shown)
        if separator is None:  # the time stood in the middle of the page
            next(item for item in self.items if item["name"] == "t_stime").update(w=425, align="center")

    def wakeups(self, clocks: Sequence[Mapping[str, Any]], first: int, texts: Mapping[str, str]) -> None:
        """Three alarm clocks, each with its switch, and the button for a new one."""
        color = self.color

        def button(name: str, text: str, on: bool = False) -> None:
            place = [self.comps[name][key] for key in "xywh"]
            self.box(name, place, 0, color["pressed" if on else "tile"])
            self.text(name, text, color["accent" if on else "text"])

        for number, clock in enumerate(clocks[first : first + WAKEUP_ROWS], start=1):
            on = clock["enabled"]
            self.box(f"w{number}b", [self.comps[f"w{number}b"][key] for key in "xywh"], 0, color["tile"])
            self.text(f"w{number}t", clock["clock_time"], None if on else color["muted"])
            self.text(f"w{number}n", clock["name"], None if on else color["muted"])
            self.text(f"w{number}d", clock["info"])
            button(f"b_w{number}", texts["on" if on else "off"], on)
        if len(clocks) < cw.MAX_CLOCKS:
            button("b_wnew", texts["new"])

    def climate(self, data: Mapping[str, Any], dutch: bool, separator: str) -> None:
        color, has_target = self.color, data["high"] > data["low"]
        level = (data["target"] - data["low"]) / (data["high"] - data["low"]) if has_target else -1
        self.items.append(
            {
                "name": "arc",
                **{"x": 21, "y": 72, "w": 194, "h": 194},
                "arc": round(max(0.0, min(level, 1.0)), 3) if has_target else -1,
                "color": rgb565_hex(color["accent"]),
                "track": rgb565_hex(color["nav"]),
            }
        )
        self.text("t_hlabel", "Ingesteld" if dutch else "Target")
        target = f"{data['target']:.{1 if data['step'] < 1 else 0}f}".replace(".", separator)
        self.text("t_hset", f"{target}°" if has_target else "-")
        self.text(
            "t_hnow", f"{'Nu' if dutch else 'Now'} {data['current']}" if data["current"] else "", color["secondary"]
        )
        for name, icon, x in (("t_hminus", "mdi:minus", 236), ("t_hplus", "mdi:plus", 345)):
            self.box(name, (x, 75, 99, 56), 9, color["tile"], color["nav"])
            self.text(name, icon_char(icon))
        modes = [mode for n in range(1, 5) if (mode := data[f"mode{n}"])]
        if modes:
            self.box("modes", (236, 143, 208, 48), 9, color["tile"])
        width = 200 // max(1, len(modes))
        for number, mode in enumerate(modes, start=1):
            x, active = 240 + (number - 1) * width, data["active"] == number
            if active:
                self.box(f"mode{number}", (x, 147, width, 40), 7, color["accent"])
            place = {"name": f"mode{number}", "x": x, "y": 155, "w": width, "h": 24, "align": "center"}
            text_color = rgb565_hex(color["on_accent" if active else "secondary"])
            self.items.append(
                {**place, "text": mode, "size": 20 if active else 19, "bold": active, "color": text_color}
            )
        for number in range(1, 4):
            self.text(f"t_hr{number}l", data[f"label{number}"], color["secondary"])
            self.text(f"t_hr{number}v", data[f"value{number}"])

    def weather(self, calls: Sequence[cf.Call], icons: Mapping[str, Any]) -> None:
        """The weather now, and five days; ``icons``: the shapes and colours in the firmware's layout."""

        def icon(name: str, glyph: str) -> None:
            place = {key: self.comps[name][key] for key in ("name", "x", "y", "w", "h")}
            light = _luma(self.color["bg"]) > 313
            if parts := icons.get("icons", {}).get(glyph):
                layers = [
                    {"path": icons["shapes"][shape], "color": icons["colors"][color][light], "at": at}
                    for color, shape, *at in parts
                ]
                self.items.append({**place, "layers": layers})
            elif found := glyph_icon(glyph):
                paint = rgb565_hex(self.color["accent"])
                self.items.append({**place, "icon": found, "color": paint, "size": 48, "align": "center"})

        self.box("line", (12, 145, 426, 1), 0, self.color["nav"])
        for action, data in calls:
            if action == cf.WEATHER_NOW_ACTION:
                icon("i_now", data["icon"])
                for key in ("state", "source", "range"):
                    self.text(f"t_{key}", data[key])
                self.text("t_now", data["temp"])
                continue
            day = f"w{data['day']}"
            icon(f"{day}i", data["icon"])
            for part, key in (("d", "name"), ("h", "high"), ("l", "low"), ("p", "extra")):
                if data[key]:
                    self.text(day + part, data[key])
                    self.items[-1]["align"] = "center"

    def media(self, data: Mapping[str, Any]) -> None:
        color = self.color
        self.box("i_mart", (18, 35, 112, 112), 8, color["nav"])
        self.text("i_mart", icon_char("mdi:music"), ART_COLOR)
        self.text("t_msource", data["source"])
        self.text("t_mtitle", data["track"])
        self.text("t_martist", data["artist"], color["secondary"])
        if duration := data["duration"]:
            self.bar("progress", 20, 183, 420, data["position"] * 420 // duration, color["accent"])
            for name, seconds in (("t_mpos", data["position"]), ("t_mlen", duration)):
                hours, rest = divmod(seconds, 3600)
                clock = f"{hours}:{rest // 60:02d}" if hours else f"{rest // 60}"
                self.text(name, f"{clock}:{rest % 60:02d}")
        play = "mdi:pause" if data["playing"] else "mdi:play"
        for name, icon, x, radius in (
            ("i_mprev", "mdi:skip-previous", 42, 26),
            ("i_mplay", play, 110, 30),
            ("i_mnext", "mdi:skip-next", 178, 26),
        ):
            fill, border = (color["accent"], -1) if name == "i_mplay" else (color["tile"], color["nav"])
            self.box(name, (x - radius, 275 - radius, 2 * radius, 2 * radius), radius, fill, border)
            self.text(name, icon_char(icon), color["on_accent"] if name == "i_mplay" else None)
        if data["volume"] >= 0:
            self.text("i_mvol", icon_char("mdi:volume-high"))
            self.text("t_mvol", str(data["volume"]))
            self.bar("volume", 247, 272, 160, data["volume"] * 8 // 5, color["secondary"])

    def alarm(self, data: Mapping[str, Any], more: Mapping[str, Any]) -> None:
        """The state, and the bar with the modes: an icon over a label, the current one in the colour of the state."""
        color, state = self.color, data["color"]
        self.box("shield", (16, 64, 81, 81), 40.5, state)
        self.box("shield", (19, 67, 75, 75), 37.5, color["bg"])
        self.text("i_astate", more["icon"] or icon_char("mdi:shield-outline"), state)
        self.text("t_astate", data["state"])
        self.text("t_ainfo", more["info"], color["secondary"])
        modes = [(key, data[f"mode{n}"]) for n in range(1, ca.MODES + 1) if (key := data[f"key{n}"])]
        if not modes:
            return
        self.box("modes", (12, 184, 432, 116), 14, color["tile"])
        width = 424 // len(modes)
        for n, (key, label) in enumerate(modes):
            x, name, active = 16 + n * width, f"mode{n + 1}", key == more["active"]
            if active:
                self.box(name, (x, 188, width, 108), 11, state)
            paint = rgb565_hex(self.text_on(state) if active else color["text"])
            icon = {"name": name, "x": x + width // 2 - 17, "y": 206, "w": 34, "h": 34, "size": 32, "align": "center"}
            self.items.append({**icon, "color": paint, "icon": ALARM_ICONS.get(key, "mdi:shield-outline")})
            place = {"name": name, "x": x + 2, "y": 252, "w": width - 4, "h": 24, "align": "center"}
            self.items.append({**place, "color": paint, "text": label, "size": 16 if len(modes) > 3 else 19})

    def details(self, calls: Sequence[cf.Call], dims: bool) -> None:
        """The page of details_show, its buttons and its slider; ``dims``: the hardware buttons change the slider."""
        color = self.color
        for action, data in calls:
            if action == "details_show":
                self.text("t_dtitle", data["title"])
                self.text("i_dicon", data["icon"], data["color"])
                self.text("t_dstate", data["state"])
                self.text("t_dinfo", data["info"])
            elif action == "details_button":
                name = f"d{data['index']}"
                x, y, w, h = (self.comps[f"{name}i"][key] for key in "xywh")
                self.box(f"{name}i", (x, y, w, h + self.comps[f"{name}l"]["h"]), 0, color["tile"])
                self.text(f"{name}i", data["icon"], color["accent" if data["active"] else "text"])
                self.text(f"{name}l", data["label"])
            elif data["value"] >= 0:
                self.text("t_dsl", data["label"])
                self.text("t_dsv", f"{data['value']}%")
                self.bar("slider", 124, 249, 240, data["value"] * 12 // 5, color["accent"])
                if dims:
                    self.text("t_dminus", icon_char("mdi:minus"))
                    self.text("t_dplus", icon_char("mdi:plus"))
        self.box("b_dback", [self.comps["b_dback"][key] for key in "xywh"], 0, color["nav"])
        self.text("b_dback", self.comps["b_dback"]["txt"])

    def _window(self, level: int, shape: str) -> None:
        """A window with its curtain, screen or awning; empty and grey when the position is not known."""
        color, x0, y0, w, h = self.color, 22, 48, 200, 240
        frame, fabric = _mix(color["nav"], color["text"], 15), _mix(color["tile"], color["text"], 25)
        fold, hem_color = _mix(fabric, color["text"], 15), _mix(fabric, color["text"], 50)
        known, sides, hem = level != cc.NO_POSITION, shape == "curtain", 4

        def fill(start: int, end: int, paint: int) -> None:
            """Fabric from the top, or from both sides inwards."""
            if start < end and sides:
                self.box("window", (x0 + start, y0, end - start, h), 0, paint)
                self.box("window", (x0 + w - end, y0, end - start, h), 0, paint)
            elif start < end:
                self.box("window", (x0, y0 + start, w, end - start), 0, paint)

        self.box("window", (x0 - 6, y0 - 6, w + 12, h + 12), 6, frame)
        self.box("window", (x0, y0, w, h), 0, _mix(ART_COLOR, color["bg"], 45) if known else color["tile"])
        self.box("window", (x0 + w // 2 - 2, y0, 4, h), 0, frame)
        self.box("window", (x0, y0 + h // 2 - 2, w, 4), 0, frame)
        if not known:
            return
        size, least = (w // 2, 14) if sides else (h, hem)  # an open curtain hangs beside the glass
        part = least + (size - least) * cc.covered(level, shape) // 100
        fill(0, part - hem, fabric)
        for start in range(0, part - hem, 20) if sides else ():
            fill(start, min(part - hem, start + 5), fold)
        fill(part - hem, part, hem_color)

    def cover(self, data: Mapping[str, Any], dutch: bool) -> None:
        color, shape, level = self.color, data["style"], data["position"]
        self._window(level, shape)
        self.text("t_cpos", "" if level == cc.NO_POSITION else f"{level}%")
        self.text("t_cstate", data["state"])
        words = {1: "Open", 2: "Stop", 3: "Dicht" if dutch else "Close"}
        if shape == "awning":
            words |= {1: "Uitrollen", 3: "Oprollen"} if dutch else {1: "Extend", 3: "Retract"}
        icons = ("mdi:arrow-up", "mdi:stop", "mdi:arrow-down")
        if shape == "curtain":
            icons = ("mdi:arrow-expand-horizontal", "mdi:stop", "mdi:arrow-collapse-horizontal")
        for n, icon in enumerate(icons):
            if not data["buttons"] >> ((number := cc.button_number(n, shape)) - 1) & 1:
                continue
            lit = data["active"] == number
            fill, border = ("pressed", "accent") if lit else ("tile", "nav")
            self.box(f"c{n}", (248, 104 + n * 66, 196, 60), 9, color[fill], color[border])
            self.text(f"i_c{n}", icon_char(icon), color["accent" if lit else "text"])
            self.text(f"t_c{n}", words[number])

    def saver(self, clock: str, date: str, minute: int, state: Mapping[str, str], picture: str | None) -> None:
        """The clock that stands somewhere else every minute; ``state``: the texts of home, empty without weather."""
        color, width = {"text": self.color["text"], "muted": self.color["secondary"]}, 400
        if picture:
            theme = cf.THEMES[picture]
            color = {"text": rgb565(theme["text_color"]), "muted": rgb565(theme["muted"])}
            self.picture = f"{FRONTEND_URL}/pictures/background-{picture}.png"
        top, bottom = (4, 164) if picture else (10, 310)  # the pictures are quiet in their upper half only
        height = 138 + (84 if state else 0)
        x, y = 4 + _to_and_fro(minute * 7, 42), top + _to_and_fro(minute * 11, bottom - top - height)

        def write(place: Sequence[int], size: int, paint: int, text: str, **more: Any) -> None:
            item = dict(zip(("x", "y", "w", "h"), place, strict=True))
            if text.strip():
                style = {"size": size, "color": rgb565_hex(paint), "bold": size > 22, "align": "center", **more}
                self.items.append({"name": "saver", **item, **style, "text": text})

        write((x, y, width, 110), 60 if len(clock) > 5 else 110, color["text"], clock)
        write((x, y + 110, width, 28), 22, color["muted"], date)
        if not state:
            return
        outside = state.get("temp_out", "")
        left = x + max(0, (width - 60 - 21 * len(outside)) // 2)
        if icon := glyph_icon(state.get("weather_icon", "")):
            place = {"name": "saver", "x": left, "y": y + 146, "w": 48, "h": 48, "size": 48, "align": "center"}
            self.items.append({**place, "color": rgb565_hex(self.color["accent"]), "icon": icon})
        write((left + 60, y + 148, x + width - left - 60, 44), 44, color["text"], outside, align="left")
        write((x, y + 200, width, 20), 16, color["muted"], state.get("status", ""))


def _replay(calls: list[cf.Call]) -> dict[str, Any]:
    """What the panel remembers of the actions: texts, values, slots, titles and the bars set for it."""
    state: dict[str, Any] = {"texts": {}, "values": {}, "slots": {}, "titles": {}, "bars": {}}
    for action, data in calls:
        if action == "home_text":
            state["texts"][data["field"]] = data["value"]
        elif action == "home_value" and data["value"]:
            state["values"][data["index"]] = ("", data["value"], -1)
        elif action == "home_value_label" and (value := state["values"].get(data["index"])):
            state["values"][data["index"]] = (data["label"], value[1], data["color"])
        elif action == "slot" and (data["icon"] or data["label"]):
            state["slots"].setdefault(data["page"], {})[data["slot"]] = dict(data)
        elif action == "slot_info":
            state["slots"][data["page"]][data["slot"]].update(info=data["info"], centered=data["centered"])
        elif action == "slot_dim" and (slot := state["slots"].get(data["page"], {}).get(data["slot"])):
            slot["dim"] = data["brightness"]
        elif action == cc.SLOT_ACTION and (slot := state["slots"].get(data["page"], {}).get(data["slot"])):
            slot["cover"] = (data["position"], data["style"])
        elif action == "grid_page":
            state["titles"][data["page"]] = data["title"]
        elif action == "hw_bar":
            state["bars"][data["side"]] = data["state"] > 0
    return state


def _links(
    settings: Mapping[str, Any], page: str, tiles: list[int], entity: Mapping[str, str]
) -> dict[str, dict[str, str]]:
    """Per part of the screen: the settings card a tap in the editor opens, and the entity it shows.

    "tiles": the values on home; "entity": the weather, outdoor, indoor, climate and media entity.
    """
    if page in (TIMER, STOPWATCH, *WAKEUP_PAGES):
        return {"": {"card": "custom"}}
    if page == SCREENSAVER:
        return {"": {"card": "custom"}}
    if page == WEATHER:
        return {"": {"card": "home", "entity": entity["weather"]}}
    if page in ("climate", "media", "alarm"):
        return {"": {"card": "page_values" if page == "climate" else "custom", "entity": entity[page]}}
    if page in (DETAILS, COVER):
        shown = entity[page]
        number = next((of for of, _slot, button in cf.used_slots(settings) if button["entity"] == shown), 0)
        return {"": {"card": f"buttons_{number}" if number else "home_buttons", "entity": shown}}
    if page != "home":
        number = GRIDS[page.removesuffix(SECOND)]
        card = f"buttons_{number}" if number else "home_buttons"
        links = {"t_top": {"card": card}}
        for of_page, slot, button in cf.used_slots(settings):
            if of_page == number and (slot - 1) // TILES == _part(page):
                links[f"g{(slot - 1) % TILES + 1}"] = {"card": card, "entity": str(button["entity"])}
        return links
    links = {name: {"card": "datetime"} for name in ("t_time", "t_date")}
    links["i_weather"] = {"card": "home", "entity": entity["weather"]}
    links |= {name: {"card": "qrcode"} for name in ("qr", "qr_icon", "qr_label")}
    links |= {name: {"card": "custom", "entity": entity["alarm"]} for name in ("alarm", "alarm_icon", "alarm_label")}
    links["t_temp_out"] = {"card": "home", "entity": entity["outdoor"]}
    links["t_status"] = {"card": "home", "entity": entity["weather"]}
    for number, value in enumerate(tiles, start=1):
        if value < 0:
            continue
        shown = str(cf.home_value(settings, value)["entity"]) if value else entity["indoor"]
        links[f"v{number}"] = {"card": f"home_value_{value}" if value else "home", "entity": shown}
    return links


async def async_render(
    hass: HomeAssistant,
    settings: Mapping[str, Any],
    page: str,
    now: datetime | None = None,
    panel: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """What a panel with the custom firmware shows on one of PAGES, in the form preview.render() answers.

    "panel" holds the panel's own entities (preview.panel_entities), its "room", its "timer" and "stopwatch" (state
    and seconds), its "wakeups" (the alarm clocks as sent to it), its
    panel_firmware, and the "entity" of an opened climate or media page.
    Raises LayoutError.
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

    def fmt(entity: str) -> str:
        entities.add(entity)
        text = format_value(hass, hass.states.get(entity), bool(settings.get("compact_unit_display")))
        return "-" if text == UNAVAILABLE else text

    weather = resolve_weather(settings, sorted(hass.states.async_entity_ids("weather")))
    theme = cf.theme(settings)
    language = str(settings.get(cf.CONF_LANGUAGE) or "en")
    qrcode = cf.qrcode_entity(settings)
    code = (get_state(qrcode) or "") if qrcode else ""
    ring = _ring(settings, live_pages(settings, panel, weather), weather, code, panel)
    shown = ring.index(page) if page in ring else -1
    total = len(ring)
    tiles: list[int] = []
    shown_buttons = ["qr"] if _before(panel, ALARM_BUTTON_VERSION) else ["alarm", "qr"]
    bluetooth = panel.get("bluetooth") and not _before(panel, BLUETOOTH_ICON_VERSION)
    outdoor = str(settings.get("outdoor_temp_entity") or "") or weather
    indoor = str(settings.get("indoor_temp_entity") or "") or str(panel.get("temperature") or "")
    links_to = {"weather": weather, "outdoor": outdoor, "indoor": indoor, "alarm": ca.alarm_entity(settings)}

    if page in (TIMER, STOPWATCH):
        screen = _Screen(layout, page, theme)
        clock_state, seconds = panel.get(page) or ("", 0)
        if page == TIMER:
            screen.timer(clock_state, seconds)
            texts = _TIMER_TEXTS.get(language, _TIMER_TEXTS["en"])
            title = texts.get(clock_state, texts["title"])
        else:
            texts = _STOPWATCH_TEXTS.get(language, _STOPWATCH_TEXTS["en"])
            separator = str(settings.get("decimal_separator") or ".")
            screen.stopwatch(clock_state, seconds, texts, None if _before(panel, HUNDREDTHS_VERSION) else separator)
            title = "Stopwatch"
        screen.top(title, total, shown)
    elif page in WAKEUP_PAGES:
        screen = _Screen(layout, WAKEUPS, theme)
        texts = _WAKEUP_TEXTS.get(language, _WAKEUP_TEXTS["en"])
        screen.wakeups(panel.get(WAKEUPS) or [], WAKEUP_PAGES.index(page) * WAKEUP_ROWS, texts)
        screen.top(texts["title"], total, shown)
    elif page == WEATHER:
        screen = _Screen(layout, page, theme)
        state = hass.states.get(weather) if weather else None
        _kind, forecast = await async_forecast(hass, weather) if weather else (None, [])
        text, source = (fmt(weather), friendly_name(weather)) if state else ("", "")
        calls = cs.weather_calls(settings, state, text, source, forecast, now, True)
        screen.weather(calls, layout.get("weather") or {})
        screen.top("Weer" if language == "nl" else "Weather", total, shown)
    elif page in ("climate", "media"):
        domain = "media_player" if page == "media" else "climate"
        entity = str(panel.get("entity") or "")
        if entity.split(".")[0] != domain:
            entity = cs.media_entity(settings) if page == "media" else cs.ring_climate(settings, panel)
        elif entity != (cs.media_entity(settings) if page == "media" else cs.ring_climate(settings, panel)):
            shown = -1  # opened from a tile: no page dots
        state = hass.states.get(entity) if entity else None
        call = cs.page_call(
            *(entity, domain, settings, weather, get_state, state.attributes if state else {}),
            *(get_attr, fmt, friendly_name, now),
        )[1]
        links_to[page] = entity
        screen = _Screen(layout, "media" if page == "media" else "thermostat", theme)
        if entity:
            if page == "media":
                screen.media(call)
            else:
                screen.climate(call, language == "nl", str(settings.get("decimal_separator") or "."))
        screen.top(call["title"], total, shown)
    elif page in ("alarm", DETAILS, COVER):
        entity = ca.alarm_entity(settings) if page == "alarm" else str(panel.get("entity") or _example(settings, page))
        links_to[page] = entity
        value = get_state(entity) or "unavailable" if entity else "unavailable"
        attributes = state.attributes if (state := hass.states.get(entity)) else {}
        own_button = next((b for _page, _slot, b in cf.used_slots(settings) if b["entity"] == entity), {})
        title = str(own_button.get("name") or "") or friendly_name(entity) or entity
        icon = icon_char(get_icon(entity, str(own_button.get("icon") or "") if page == DETAILS else ""))
        screen = _Screen(layout, page, theme)
        if page == "alarm":
            title = friendly_name(entity) or entity
            data = ca.alarm_call(title, value, attributes, language, True)[1]
            screen.alarm(data, ca.info_call(value, attributes, icon, language, bar=True)[1])
        elif page == COVER:
            screen.cover(cc.page_call(entity, title, value, fmt(entity), attributes, True)[1], language == "nl")
        else:
            slider, domain = not _before(panel, SLIDER_VERSION), entity.split(".")[0]
            paint = screen.color["accent" if value in ON_STATES else "text"]
            info = cd.info(domain, attributes, language, str(settings.get("temperature_unit") or "°C"), slider)
            buttons = cd.buttons(domain, value, attributes, slider)
            details = cd.show_calls(entity, title, icon, paint, fmt(entity), info, buttons, language)
            details += cd.slider_call(entity, value, attributes, language) if slider else []
            screen.details(details, domain == "light" and not _before(panel, DIM_VERSION))
        if page != DETAILS:
            screen.top(title, total, shown)
    else:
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
            fmt,
        )
        calls += cs.slot_info_calls(settings, get_state, get_attr, fmt)
        calls += cf.slot_dim_calls(settings, get_state, get_attr)
        calls += cc.slot_calls(settings, get_attr)
        calls += cs.home_value_label_calls(settings, get_state, get_attr, friendly_name)
        if page in ("home", SCREENSAVER):
            _kind, forecast = await async_forecast(hass, weather) if weather else (None, [])
            calls.append(cs.status_call(settings, fmt(weather) if weather else "", day_slots(forecast, 0, now)))
        panel_state = _replay(calls)
        screen = _Screen(layout, {"home": "home", SCREENSAVER: "clock"}.get(page, "grid"), theme)
        panel_state["time"] = now.strftime(str(settings.get("time_format") or "%H:%M"))
        panel_state["date"] = localize(str(settings.get("date_format") or "%A %e %B"), now, language)
        if page == SCREENSAVER:
            # shortcut: while the panel is in its cleaning mode it shows a countdown here, which it does not report
            kind = get_state(str(panel["saver"])) if panel.get("saver") else SAVER_WEATHER
            minutes = (
                cf.as_number(get_state(str(panel["saver_picture_min"]))) if panel.get("saver_picture_min") else None
            )
            minute, texts = now.hour * 60 + now.minute, panel_state["texts"]
            picture = str(kind).lower().replace(" ", "-")
            if kind == SAVER_PICTURES:
                names = cf.BACKGROUND_THEMES
                picture = names[minute // max(1, int(minutes or SAVER_PICTURE_MIN)) % len(names)]
            if picture not in cf.BACKGROUND_THEMES:
                picture = ""
            date = panel_state["date"]
            if picture and texts.get("temp_out", "").strip():
                date += f" · {texts['temp_out']}"
            screen.saver(
                panel_state["time"], date, minute, {} if picture or kind == SAVER_CLOCK else texts, picture or None
            )
        elif page == "home":
            own = cf.degrees(get_state(str(panel["temperature"])), settings) if panel.get("temperature") else ""
            # A bar the integration does not set follows the panel's relay.
            relays = [str(panel.get(relay) or "") for relay in ("relay1", "relay2")]
            left, right = (
                panel_state["bars"].get(side, bool(relay) and get_state(relay) == STATE_ON)
                for side, relay in zip(("left", "right"), relays, strict=True)
            )
            if _before(panel, SMALL_CHIP_VERSION):
                screen.comps |= {f"c{n}": {**screen.comps[f"c{n}"], "font": "Icons32"} for n in range(1, 9)}
            chips = [chip for chip in cf.chips(settings, get_state, get_attr, get_icon) if chip[1]]
            panel_state["chips"] = [(icon, color) for _entity, icon, color in chips]
            if bluetooth:  # it takes the first place, the chips move up
                panel_state["chips"].insert(0, (icon_char("mdi:bluetooth"), screen.color["muted"]))
                if not _before(panel, SMALL_BLUETOOTH_VERSION):
                    screen.comps["c1"] = screen.comps["i_bt"]
            # In the editor the places are drawn as they are set, also for a panel that waits for its update.
            home_places = [] if packs(panel) and not panel.get("editor") else cf.home_places(settings)
            tiles = screen.home(
                panel_state, own, "Binnen" if language == "nl" else "Indoor", (left, right), home_places
            )
            openers = []
            if _alarm_button(settings, panel):
                paint = ca.color(get_state(links_to["alarm"]) or "unavailable")
                icon = icon_char(get_icon(links_to["alarm"], "")) or icon_char("mdi:shield-outline")
                openers.append(("alarm", icon, paint, ca.button_call(settings)[1]["label"]))
            if _qr_button(settings, panel, code):
                button = cf.qrcode_button_call(settings)[1]
                icon = button["icon"] or icon_char("mdi:qrcode")
                openers.append(("qr", icon, screen.color["text"], button["label"]))
            screen.home_buttons(openers)
            # Without a button both can be added; next to one the other is added from the list of fixed places
            shown_buttons = [opener[0] for opener in openers] or shown_buttons
            screen.top(panel_state["texts"].get("room", ""), total, shown, len(panel_state["chips"]))
        else:
            number = GRIDS[page.removesuffix(SECOND)]
            slots = panel_state["slots"].get(number, {})
            bars = [not _before(panel, version) for version in (DIM_BAR_VERSION, COVER_BAR_VERSION)]
            screen.grid(slots, _part(page), *bars)
            title = panel_state["titles"].get(number, "") if number else "Knoppen" if language == "nl" else "Buttons"
            if on := sum(slot["state"] > 0 and not slot.get("centered") for slot in slots.values()):
                title += f" · {on} {'aan' if language == 'nl' else 'on'}"
            screen.top(title, total, shown)

    links = _links(settings, page, tiles, links_to)
    if page == "home":  # the chip of the main climate entity has its own card
        first = 2 if bluetooth else 1
        links |= {f"c{number}": {"card": "chips"} for number in range(first, first + len(chips))}
        for number, (entity, _icon, _color) in enumerate(chips, start=first):
            if entity == climate_entity(settings):
                links[f"c{number}"] = {"card": "climate", "entity": entity}
    items = []
    for item in screen.items:
        # The texts on a tile belong to it: g1i, g1n ... -> g1
        link = (
            links.get(item["name"]) or links.get(re.sub(r"(?<=^[gv]\d)[a-z]$", "", item["name"])) or links.get("", {})
        )
        items.append({**item, **{k: v for k, v in link.items() if v}})
    spots = places(layout, page, shown_buttons)
    if bluetooth and "chips" in spots:  # the first place is the Bluetooth icon's
        spots["chips"][2] -= 32
    return {
        "page": page,
        "background": rgb565_hex(screen.color["bg"]),
        "background_picture": screen.picture,
        "width": size["width"],
        "height": size["height"],
        "release": CUSTOM_REF,
        "housing": housing_color(settings),
        "font": "Inter",
        "items": items,
        "places": spots,
        "entities": sorted(e for e in entities if is_entity(e)),
    }

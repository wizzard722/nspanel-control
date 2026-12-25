"""Pure functions for the NSPanel custom firmware (github.com/wizzard722/nspanel-custom-firmware).

That firmware has its own small API (its docs/api.md, API version 1): generic slots that the integration fills.
These functions turn a panel's effective settings into the actions of that API. They hold no Home Assistant
state, so they are easy to test (ADR 0023 of this integration).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components.light import brightness_supported
from homeassistant.core import State

from . import utilities as ut
from .climate_page import chip_style, climate_entity
from .const import (
    BUTTON_PAGES,
    BUTTONS_PER_PAGE,
    CHIP_COUNT,
    CONF_CHIPS,
    CONF_DECIMAL_SEPARATOR,
    CONF_HOME_PLACES,
    CONF_HOME_VALUES,
    CONF_TEMPERATURE_UNIT,
    CUSTOM_HOME_PLACES,
    CUSTOM_MODEL,
)
from .panel_hardware import (
    CONF_HOME_BUTTONS,
    ON_STATES,
    button_entity,
    button_on,
    hardware_settings,
    icon_char,
    page_list,
)
from .settings import is_entity
from .utilities import rgb565

CUSTOM_EVENT = "esphome.nspanel_custom"
CUSTOM_API_VERSIONS = ("1",)

# The custom firmware's screen (its ADR 0026): 7 slots, 4 values and 7 chips on home, 4 grid pages of 8 slots.
CUSTOM_HOME_SLOTS = 7
CUSTOM_GRID_PAGES = len(BUTTON_PAGES)
CUSTOM_GRID_SLOTS = BUTTONS_PER_PAGE

CONF_THEME = "custom_theme"
CONF_LANGUAGE = "custom_language"
CONF_SLEEP_S = "custom_sleep_s"
CONF_BRIGHTNESS = "custom_brightness"
CONF_HOME_AFTER_S = "custom_home_after_s"
CONF_NIGHT_BRIGHTNESS = "custom_night_brightness"
CONF_NIGHT_FROM = "custom_night_from"  # "HH:MM"; equal to custom_night_to (or unset) = no night brightness
CONF_NIGHT_TO = "custom_night_to"
CONF_WEATHER_PAGE = "custom_weather"  # weather page in the page ring; on unless it is switched off
CONF_TIMER = "custom_timer"  # kitchen timer page in the page ring
CONF_STOPWATCH = "custom_stopwatch"  # stopwatch page in the page ring (firmware 0.13.0)
CONF_THERMOSTAT_RELAY = "custom_thermostat_relay"  # 0 = no thermostat on the panel, 1 or 2 = its relay
CONF_TEMP_OFFSET = "custom_temp_offset"
CONF_IDLE_S = "custom_idle_s"  # screensaver after this many seconds without a touch (0 = off)

CUSTOM_ENTITY_PAGES = 4
CUSTOM_ENTITY_ROWS = 8
ENTITY_TAP_PAGE = 11  # tap event page of the first entity page
CUSTOM_WEATHER_DAYS = 5
WEATHER_NOW_ACTION = "weather_now"  # the weather page as the weather card of Home Assistant (ADR 0051)
DAY_NAMES = {
    "en": ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"),
    "nl": ("ma", "di", "wo", "do", "vr", "za", "zo"),
}
TODAY = {"en": "Today", "nl": "Vandaag"}

# Ready-made themes for the custom firmware (its theme action): one colour per role, as RGB. "graphite", the
# default, has the colours of the mockups, as compiled into the display (ADR 0033, 0035). The light themes suit the
# white housing (ADR 0025).
THEMES: dict[str, dict[str, Any]] = {
    "default-dark": {
        "background": [11, 26, 46],
        "tile": [28, 58, 94],
        "nav": [19, 38, 63],
        "text_color": [255, 255, 255],
        "muted": [159, 179, 200],
        "accent": [240, 160, 32],
        "tile_pressed": [42, 85, 133],
    },
    "graphite": {
        "background": [8, 12, 16],  # as compiled into the display; the mockups' colours turn greenish in 16 bits
        "tile": [24, 28, 40],
        "nav": [35, 42, 53],
        "text_color": [232, 236, 242],
        "muted": [142, 152, 168],
        "accent": [245, 165, 36],
        "tile_pressed": [46, 38, 21],
    },
    "light": {
        "background": [244, 245, 242],
        "tile": [255, 255, 255],
        "nav": [230, 232, 227],
        "text_color": [29, 33, 39],
        "muted": [95, 104, 115],
        "accent": [214, 122, 0],
        "tile_pressed": [217, 221, 227],
    },
    "light-blue": {
        "background": [238, 243, 248],
        "tile": [255, 255, 255],
        "nav": [223, 231, 240],
        "text_color": [22, 36, 54],
        "muted": [88, 105, 128],
        "accent": [33, 115, 214],
        "tile_pressed": [208, 222, 240],
    },
    "sand": {
        "background": [245, 241, 234],
        "tile": [255, 252, 247],
        "nav": [234, 227, 215],
        "text_color": [43, 38, 32],
        "muted": [117, 106, 92],
        "accent": [196, 98, 45],
        "tile_pressed": [228, 218, 202],
    },
    "linen": {
        "background": [246, 243, 238],
        "tile": [235, 229, 220],
        "nav": [225, 217, 205],
        "text_color": [42, 38, 34],
        "muted": [110, 101, 92],
        "accent": [194, 87, 47],
        "tile_pressed": [246, 223, 210],
    },
    "frost": {
        "background": [244, 247, 250],
        "tile": [230, 236, 242],
        "nav": [214, 222, 232],
        "text_color": [22, 32, 43],
        "muted": [90, 102, 118],
        "accent": [47, 111, 214],
        "tile_pressed": [221, 232, 251],
    },
    "sage": {
        "background": [242, 244, 239],
        "tile": [227, 232, 223],
        "nav": [212, 220, 207],
        "text_color": [31, 38, 32],
        "muted": [92, 102, 93],
        "accent": [79, 125, 91],
        "tile_pressed": [220, 233, 223],
    },
    # The five with a background picture (BACKGROUND_THEMES): the firmware picks the picture by the name.
    "canal-houses": {
        "background": [16, 25, 54],
        "tile": [27, 37, 71],
        "nav": [51, 64, 110],
        "text_color": [242, 244, 251],
        "muted": [163, 174, 208],
        "accent": [255, 178, 62],
        "tile_pressed": [58, 49, 70],
    },
    "polder": {
        "background": [31, 33, 64],
        "tile": [28, 29, 56],
        "nav": [75, 60, 96],
        "text_color": [255, 244, 232],
        "muted": [211, 193, 204],
        "accent": [255, 183, 101],
        "tile_pressed": [76, 50, 71],
    },
    "horizon": {
        "background": [7, 7, 15],
        "tile": [23, 21, 31],
        "nav": [51, 41, 58],
        "text_color": [247, 241, 234],
        "muted": [168, 158, 166],
        "accent": [255, 157, 60],
        "tile_pressed": [58, 35, 32],
    },
    "dunes": {
        "background": [242, 239, 231],
        "tile": [251, 248, 241],
        "nav": [201, 180, 140],
        "text_color": [42, 42, 36],
        "muted": [95, 97, 87],
        "accent": [163, 78, 23],
        "tile_pressed": [246, 223, 192],
    },
    "contours": {
        "background": [8, 12, 16],
        "tile": [20, 28, 35],
        "nav": [44, 64, 72],
        "text_color": [233, 239, 241],
        "muted": [147, 165, 172],
        "accent": [245, 165, 36],
        "tile_pressed": [48, 41, 15],
    },
}
# Themes for the white housing; linen, frost and sage come from the white-housing mockups.
LIGHT_THEMES = ("linen", "frost", "sage", "light", "light-blue", "sand", "dunes")
# Themes with a picture behind the texts (docs/backgrounds); firmware without the pictures shows only the colours.
BACKGROUND_THEMES = ("canal-houses", "polder", "horizon", "dunes", "contours")
DEFAULT_THEME = "graphite"
THEME_COLORS = ("background", "tile", "nav", "text_color", "muted", "accent", "tile_pressed")

UNAVAILABLE = ("unavailable", "unknown")

Call = tuple[str, dict[str, Any]]
StateGetter = Callable[[str], str | None]
AttrGetter = Callable[[str, str], Any]
ValueFormatter = Callable[[str], str]  # entity -> formatted state
IconGetter = Callable[[str, str], str]  # (entity, own icon) -> mdi icon name

# Weather condition -> MDI icon, for the home page.
WEATHER_ICONS = {
    "clear-night": "mdi:weather-night",
    "cloudy": "mdi:weather-cloudy",
    "exceptional": "mdi:alert-circle-outline",
    "fog": "mdi:weather-fog",
    "hail": "mdi:weather-hail",
    "lightning": "mdi:weather-lightning",
    "lightning-rainy": "mdi:weather-lightning-rainy",
    "partlycloudy": "mdi:weather-partly-cloudy",
    "pouring": "mdi:weather-pouring",
    "rainy": "mdi:weather-rainy",
    "snowy": "mdi:weather-snowy",
    "snowy-rainy": "mdi:weather-snowy-rainy",
    "sunny": "mdi:weather-sunny",
    "windy": "mdi:weather-windy",
    "windy-variant": "mdi:weather-windy-variant",
}


def is_custom_model(model: str | None) -> bool:
    return model == CUSTOM_MODEL


def slot_state(entity: str, get_state: StateGetter) -> int:
    """1 on, 0 off, -1 unavailable (the firmware dims the slot)."""
    state = get_state(entity) if entity else None
    if state is None or state in UNAVAILABLE:
        return -1 if entity else 0
    return 1 if state in ON_STATES else 0


# Domains that do something, instead of being on or off: a centred tile.
CENTERED = ("scene", "script", "button", "input_button")


def state_entity(button: Mapping[str, Any]) -> str:
    """The entity whose state a button shows."""
    return str(button["state_entity"] if is_entity(button.get("state_entity")) else button["entity"])


def _glyph(entity: str, item: Mapping[str, Any], get_icon: IconGetter) -> str:
    """The icon on the screen: the item's own, else the entity's; "?" when the font has neither."""
    return icon_char(item.get("icon")) or icon_char(get_icon(entity, "")) or icon_char("mdi:help-circle-outline")


def _slot(
    page: int,
    slot: int,
    button: Mapping[str, Any] | None,
    get_state: StateGetter,
    get_icon: IconGetter,
    friendly_name: Callable[[str], str],
    theme: Mapping[str, Any],
    tiles: bool = False,
) -> Call:
    button = button or {}
    entity = str(button.get("entity") or "")
    if not is_entity(entity):
        empty = {"icon": "", "label": "", "state": 0, "color_on": 0, "color_off": 0}
        return ("slot", {"page": page, "slot": slot, **empty})
    icon = _glyph(entity, button, get_icon)
    on_color = button.get("icon_color") or theme.get("accent")
    off_color = theme.get("text_color")
    if tiles:  # firmware 0.12.0: a tile that is off is quiet; a scene keeps its colour
        off_color = on_color if entity.split(".")[0] in CENTERED else theme.get("muted")
    return (
        "slot",
        {
            "page": page,
            "slot": slot,
            "icon": icon,
            "label": str(button.get("name") or friendly_name(entity)),
            "state": slot_state(state_entity(button), get_state),
            "color_on": rgb565(on_color),
            "color_off": rgb565(off_color),
        },
    )


def theme(settings: Mapping[str, Any]) -> dict[str, Any]:
    """The theme: a ready-made one by name, or own colours on top of one (key "base", default DEFAULT_THEME)."""
    own = settings.get(CONF_THEME) or {}
    if isinstance(own, str):
        own = {"base": own}
    base = str(own.get("base") or DEFAULT_THEME)
    if base not in THEMES:
        base = DEFAULT_THEME
    colours = {k: v for k, v in own.items() if k in THEME_COLORS and v is not None}
    # The name chooses the picture, so own colours keep the name of a theme with one, and no other theme takes it
    name = str(own.get("name") or (base if not colours else "custom"))
    if base in BACKGROUND_THEMES or name in BACKGROUND_THEMES:
        name = base
    return {**THEMES[base], **colours, "name": name}


def theme_call(settings: Mapping[str, Any]) -> Call:
    t = theme(settings)
    data: dict[str, Any] = {"name": str(t.get("name") or "custom")}
    for key in THEME_COLORS:
        data[key] = rgb565(t.get(key))
    return ("theme", data)


def _night_brightness(settings: Mapping[str, Any]) -> int:
    return int(settings.get(CONF_NIGHT_BRIGHTNESS, 20) or 20)


def settings_call(
    settings: Mapping[str, Any],
    relays: Mapping[str, str] | None = None,
    dimmed: bool = False,
    tiles: bool = False,
) -> Call:
    """The settings action. A hardware button switches its relay itself when it has no entity or its own relay.

    dimmed: the alarm dims the screen of a panel without `night_now`. Its day brightness is then the night brightness,
    because a `night` window cannot cover all 24 hours (the firmware limits it to 23:59, exclusive).
    """
    hw = hardware_settings(settings)
    relays = relays or {}
    relays_local = {
        side: str((hw.get(side) or {}).get("entity") or "") in ("", relays.get(relay, "-"))
        for side, relay in (("left", "relay1"), ("right", "relay2"))
    }
    day = int(settings.get(CONF_BRIGHTNESS, 100) or 100)
    return (
        "settings",
        {
            "time_format": str(settings.get("time_format") or "%H:%M"),
            "date_format": str(settings.get("date_format") or "%A %e %B"),
            "language": str(settings.get(CONF_LANGUAGE) or "en"),
            "sleep_s": int(settings.get(CONF_SLEEP_S, 60) or 0),
            "brightness": _night_brightness(settings) if dimmed else day,
            "relay1_local": relays_local["left"],
            "relay2_local": relays_local["right"],
            "home_after_s": int(settings.get(CONF_HOME_AFTER_S, 60) or 0),
            "decimal_separator": str(settings.get(CONF_DECIMAL_SEPARATOR) or "."),
            "temp_decimals": 1,
            "temp_unit": "°" if tiles else str(settings.get(CONF_TEMPERATURE_UNIT) or "°C"),
            "unit_space": not tiles and not bool(settings.get("compact_unit_display", False)),
        },
    )


def grid_page_count(settings: Mapping[str, Any]) -> int:
    """Grid pages up to the last one with a button."""
    count = 0
    for index, page in enumerate(settings.get("button_pages", [])[:CUSTOM_GRID_PAGES], start=1):
        if any(is_entity(b.get("entity")) for b in page.get("buttons", []) if isinstance(b, Mapping)):
            count = index
    return count


def slot_calls(
    settings: Mapping[str, Any],
    get_state: StateGetter,
    get_icon: IconGetter,
    friendly_name: Callable[[str], str],
    tiles: bool = False,
) -> list[Call]:
    t = theme(settings)
    calls: list[Call] = []
    home = settings.get(CONF_HOME_BUTTONS) or []
    for index in range(CUSTOM_HOME_SLOTS):
        button = home[index] if index < len(home) and isinstance(home[index], Mapping) else None
        calls.append(_slot(0, index + 1, button, get_state, get_icon, friendly_name, t, tiles))
    pages = settings.get("button_pages", [])
    for page_index in range(grid_page_count(settings)):
        page = pages[page_index]
        calls.append(("grid_page", {"page": page_index + 1, "title": str(page.get("label") or "")}))
        buttons = page.get("buttons", [])
        for index in range(CUSTOM_GRID_SLOTS):
            button = buttons[index] if index < len(buttons) and isinstance(buttons[index], Mapping) else None
            calls.append(_slot(page_index + 1, index + 1, button, get_state, get_icon, friendly_name, t, tiles))
    return calls


def slot_relay_calls(settings: Mapping[str, Any], relays: Mapping[str, str]) -> list[Call]:
    """Which relay of the panel each slot switches (0 = none): those work without Home Assistant (firmware ADR 0047).

    A button that asks first is left out, because without Home Assistant the panel would not ask.
    """
    numbers = {relays[key]: number for number, key in enumerate(("relay1", "relay2"), start=1) if relays.get(key)}
    own = {
        (page, slot): numbers.get(str(button["entity"]), 0)
        for page, slot, button in used_slots(settings)
        if not button.get("confirm")
    }
    return [
        ("slot_relay", {"page": page, "slot": slot, "relay": own.get((page, slot), 0)})
        for page, slot in all_slots(settings)
    ]


def dim_level(button: Mapping[str, Any], get_state: StateGetter, get_attr: AttrGetter) -> int:
    """The brightness a slide over the button starts from (0 = off); -1 when sliding does not dim it.

    A button that asks first does not dim, because sliding would skip the question.
    """
    entity = str(button.get("entity") or "")
    state = get_state(entity) if entity.startswith("light.") else None
    if state not in ("on", "off") or button.get("confirm"):
        return -1
    if not brightness_supported(get_attr(entity, "supported_color_modes")):
        return -1
    brightness = as_number(get_attr(entity, "brightness")) if state == "on" else None
    return 0 if brightness is None else min(100, max(1, round(brightness / 2.55)))


def slot_dim_calls(settings: Mapping[str, Any], get_state: StateGetter, get_attr: AttrGetter) -> list[Call]:
    """For every slot whether a slide over it dims a lamp, and from which brightness (ADR 0039)."""
    levels = {(page, slot): dim_level(button, get_state, get_attr) for page, slot, button in used_slots(settings)}
    return [
        ("slot_dim", {"page": page, "slot": slot, "brightness": levels.get((page, slot), -1)})
        for page, slot in all_slots(settings)
    ]


def all_slots(settings: Mapping[str, Any]) -> list[tuple[int, int]]:
    """Page and slot of the home buttons and of the grid pages in use, the empty slots too."""
    pages = [(0, CUSTOM_HOME_SLOTS), *((p, CUSTOM_GRID_SLOTS) for p in range(1, grid_page_count(settings) + 1))]
    return [(page, slot) for page, slots in pages for slot in range(1, slots + 1)]


def used_slots(settings: Mapping[str, Any]) -> list[tuple[int, int, Mapping[str, Any]]]:
    """The slots with an entity: page (0 = the home buttons), slot and button."""
    rows = [(0, (settings.get(CONF_HOME_BUTTONS) or [])[:CUSTOM_HOME_SLOTS])]
    pages = settings.get("button_pages", [])
    for index in range(grid_page_count(settings)):
        rows.append((index + 1, pages[index].get("buttons", [])[:CUSTOM_GRID_SLOTS]))
    return [
        (page, slot, button)
        for page, buttons in rows
        for slot, button in enumerate(buttons, start=1)
        if isinstance(button, Mapping) and is_entity(button.get("entity"))
    ]


def slot_entities(settings: Mapping[str, Any]) -> dict[str, list[tuple[int, int]]]:
    """Entity whose state or icon a slot shows -> the slots (page, slot) that show it."""
    result: dict[str, list[tuple[int, int]]] = {}
    for page, slot, button in used_slots(settings):
        for entity in {str(button["entity"]), state_entity(button)}:
            result.setdefault(entity, []).append((page, slot))
    return result


def degrees(value: Any, settings: Mapping[str, Any], decimals: int = 1) -> str:
    """A temperature without its unit, as in the mockups: "20.5°"; "" when it is no number."""
    if (temp := as_number(value)) is None:
        return ""
    text = f"{round(temp, decimals) + 0.0:.{decimals}f}"  # + 0.0: no "-0"
    return text.replace(".", str(settings.get(CONF_DECIMAL_SEPARATOR) or ".")) + "°"


def temperature(value: Any, settings: Mapping[str, Any]) -> str:
    """A temperature as the panel shows it; "" when it is no number."""
    if (temp := as_number(value)) is None:
        return ""
    text = f"{temp:.1f}".replace(".", str(settings.get(CONF_DECIMAL_SEPARATOR) or "."))
    space = "" if settings.get("compact_unit_display") else " "
    return f"{text}{space}{settings.get(CONF_TEMPERATURE_UNIT) or '°C'}"


def outdoor_temperature(settings: Mapping[str, Any], weather: str, get_state: StateGetter, get_attr: AttrGetter) -> Any:
    """The outdoor temperature: of its own entity, else of the weather entity."""
    entity = str(settings.get("outdoor_temp_entity") or "")
    if is_entity(entity) and not entity.startswith("weather."):
        return get_state(entity)
    source = entity if is_entity(entity) else weather
    return get_attr(source, "temperature") if source else None


def home_text_calls(
    settings: Mapping[str, Any], weather: str, get_state: StateGetter, get_attr: AttrGetter, tiles: bool = False
) -> list[Call]:
    """Outdoor and indoor temperature and the weather icon on the home page."""
    temp = degrees if tiles else temperature
    outdoor = ""
    if settings.get("show_outdoor_temp", True) is not False:
        value = outdoor_temperature(settings, weather, get_state, get_attr)
        outdoor = degrees(value, settings, 0) if tiles else temperature(value, settings)
    indoor_entity = str(settings.get("indoor_temp_entity") or "")
    if settings.get("show_indoor_temp", True) is False:
        indoor = " "  # a space: show nothing, not the panel's own sensor
    elif indoor_entity.startswith("climate."):
        indoor = temp(get_attr(indoor_entity, "current_temperature"), settings)
    elif is_entity(indoor_entity):
        indoor = temp(get_state(indoor_entity), settings)
    else:
        indoor = ""  # the panel's own sensor
    condition = get_state(weather) if weather else None
    icon = icon_char(WEATHER_ICONS.get(condition or "", "")) if condition else ""
    return [
        ("home_text", {"field": "temp_out", "value": outdoor}),
        ("home_text", {"field": "temp_in", "value": indoor}),
        ("home_text", {"field": "weather_icon", "value": icon}),
    ]


def home_text_entities(settings: Mapping[str, Any], weather: str) -> list[str]:
    candidates = (settings.get("outdoor_temp_entity"), settings.get("indoor_temp_entity"), weather)
    return [str(e) for e in candidates if is_entity(e)]


DecimalsGetter = Callable[[str], int | None]


def value_text(value: Any, unit: Any, decimals: int | None, settings: Mapping[str, Any]) -> str:
    """A state as the panel shows it: rounded, with the decimal separator and the unit."""
    if value is None or value in UNAVAILABLE:
        return "-"
    text = str(value)
    try:
        number = float(text)
    except ValueError:
        pass
    else:
        if decimals is not None and 0 <= decimals < 10:
            text = f"{number:.{decimals}f}"
        text = text.replace(".", str(settings.get(CONF_DECIMAL_SEPARATOR) or "."))
    if unit:
        text += ("" if settings.get("compact_unit_display") else " ") + str(unit)
    return text


def home_value_calls(
    settings: Mapping[str, Any],
    get_state: StateGetter,
    get_attr: AttrGetter,
    get_icon: IconGetter,
    get_decimals: DecimalsGetter,
    fmt: ValueFormatter | None = None,
) -> list[Call]:
    """The values on home, five from firmware 1.0.1 on: icon, colour and formatted state; unused ones empty (hidden).

    With ``fmt`` a state that is no number is shown in words ("Closed", not "off").
    """
    t = theme(settings)
    values = settings.get(CONF_HOME_VALUES) or []
    calls: list[Call] = []
    for index in range(1, CUSTOM_HOME_PLACES + 1):
        value = values[index - 1] if index - 1 < len(values) and isinstance(values[index - 1], Mapping) else {}
        entity = str(value.get("entity") or "")
        if not is_entity(entity):
            calls.append(("home_value", {"index": index, "icon": "", "value": "", "color": 0}))
            continue
        icon = _glyph(entity, value, get_icon)
        text = value_text(get_state(entity), get_attr(entity, "unit_of_measurement"), get_decimals(entity), settings)
        if fmt is not None and as_number(get_state(entity)) is None:
            text = fmt(entity)
        color = rgb565(value.get("icon_color") or t.get("text_color"))
        calls.append(("home_value", {"index": index, "icon": icon, "value": text, "color": color}))
    return calls


def chips(
    settings: Mapping[str, Any], get_state: StateGetter, get_attr: AttrGetter, get_icon: IconGetter
) -> list[tuple[str, str, int]]:
    """Entity, icon and colour of the 7 chips: in colour while their entity is on (off when inverted), else grey.

    The chip of the main climate entity takes the first place that is not in use.
    """
    t = theme(settings)
    chips = settings.get(CONF_CHIPS) or []
    result: list[tuple[str, str, int]] = []
    for index in range(1, CHIP_COUNT + 1):
        chip = chips[index - 1] if index - 1 < len(chips) and isinstance(chips[index - 1], Mapping) else {}
        entity = str(chip.get("entity") or "")
        if not is_entity(entity):
            result.append(("", "", 0))
            continue
        active = (get_state(entity) in ON_STATES) != bool(chip.get("inverted"))
        color = (chip.get("icon_color") or t.get("accent")) if active else t.get("muted")
        result.append((entity, _glyph(entity, chip, get_icon), rgb565(color)))
    climate = climate_entity(settings)
    if climate and (state := get_state(climate)):
        attributes = {"hvac_action": get_attr(climate, "hvac_action")}
        icon, rgb, visible = chip_style(settings, State(climate, state, attributes))
        free = next((index for index, (entity, _icon, _color) in enumerate(result) if not entity), None)
        if visible and free is not None:
            result[free] = (climate, icon, rgb565(rgb))
    return result


def chip_calls(
    settings: Mapping[str, Any], get_state: StateGetter, get_attr: AttrGetter, get_icon: IconGetter
) -> list[Call]:
    return [
        ("chip", {"index": index, "icon": icon, "color": color})
        for index, (_entity, icon, color) in enumerate(chips(settings, get_state, get_attr, get_icon), start=1)
    ]


def hw_bar_calls(settings: Mapping[str, Any], get_state: StateGetter, relays: Mapping[str, str]) -> list[Call]:
    """The bars of the hardware buttons on home. A bar of the panel's own relay is left to the panel."""
    hw = hardware_settings(settings)
    on_home = "home" in page_list(hw.get("bars_pages"))
    calls: list[Call] = []
    for side, relay in (("left", "relay1"), ("right", "relay2")):
        button = hw.get(side) or {}
        entity = button_entity(button)
        if on_home and (not entity or entity == relays.get(relay)):
            continue  # the bar follows the relay on the panel itself
        state = (1 if button_on(button, get_state) else 0) if on_home and entity else -1
        calls.append(("hw_bar", {"side": side, "state": state}))
    return calls


def home_entities(settings: Mapping[str, Any]) -> list[str]:
    """Entities whose change redraws the values, chips and bars on home."""
    found: list[str] = []
    for key in (CONF_HOME_VALUES, CONF_CHIPS):
        for item in settings.get(key) or []:
            if isinstance(item, Mapping) and is_entity(item.get("entity")):
                found.append(str(item["entity"]))
    hw = hardware_settings(settings)
    if climate := climate_entity(settings):
        found.append(climate)
    found += [e for e in (button_entity(hw.get(side) or {}) for side in ("left", "right")) if e]
    return sorted(set(found))


def home_calls(
    settings: Mapping[str, Any],
    get_state: StateGetter,
    get_attr: AttrGetter,
    get_icon: IconGetter,
    get_decimals: DecimalsGetter,
    relays: Mapping[str, str] | None = None,
    fmt: ValueFormatter | None = None,
) -> list[Call]:
    return [
        *home_value_calls(settings, get_state, get_attr, get_icon, get_decimals, fmt),
        *chip_calls(settings, get_state, get_attr, get_icon),
        *hw_bar_calls(settings, get_state, relays or {}),
    ]


def _entity_page_list(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    pages = [p for p in (settings.get("entity_pages") or [])[:CUSTOM_ENTITY_PAGES] if isinstance(p, Mapping)]
    return [
        {
            "label": str(p.get("label") or ""),
            "entities": [e for e in (p.get("entities") or [])[:CUSTOM_ENTITY_ROWS] if isinstance(e, Mapping)],
        }
        for p in pages
    ]


def _row_used(item: Mapping[str, Any]) -> bool:
    """A row with an entity, or with a text of its own (the pages of RoomControl, ADR 0037)."""
    return is_entity(item.get("entity")) or bool(item.get("text"))


def entity_page_count(settings: Mapping[str, Any]) -> int:
    """Entity pages up to the last one with a row."""
    count = 0
    for index, page in enumerate(_entity_page_list(settings), start=1):
        if any(_row_used(e) for e in page["entities"]):
            count = index
    return count


def entity_row_call(
    page: int,
    row: int,
    item: Mapping[str, Any] | None,
    settings: Mapping[str, Any],
    icon: IconGetter,
    fmt: ValueFormatter,
    friendly_name: Callable[[str], str],
) -> Call:
    item = item or {}
    entity = str(item.get("entity") or "")
    if item.get("text"):
        shown = {"icon": icon_char(item.get("icon")), "name": str(item["text"]), "value": str(item.get("value") or "")}
        own_color = theme(settings).get("accent" if item.get("action") else "text_color")
        return ("entity_row", {"page": page, "row": row, **shown, "color": rgb565(own_color)})
    if not is_entity(entity):
        empty = {"icon": "", "name": "", "value": "", "color": 0}
        return ("entity_row", {"page": page, "row": row, **empty})
    show_icons = settings.get("entity_pages_show_icons", True)
    char = icon_char(icon(entity, str(item.get("icon") or ""))) if show_icons else ""
    color = rgb565(item.get("icon_color") or settings.get("entities_icon_color") or theme(settings).get("text_color"))
    name = str(item.get("name") or friendly_name(entity) or entity)
    return ("entity_row", {"page": page, "row": row, "icon": char, "name": name, "value": fmt(entity), "color": color})


def entity_page_calls(
    settings: Mapping[str, Any], icon: IconGetter, fmt: ValueFormatter, friendly_name: Callable[[str], str]
) -> list[Call]:
    pages = _entity_page_list(settings)
    count = entity_page_count(settings)
    calls: list[Call] = [("entity_pages", {"count": count})]
    for index in range(count):
        page = pages[index]
        calls.append(("entity_page", {"page": index + 1, "title": page["label"]}))
        for row in range(CUSTOM_ENTITY_ROWS):
            item = page["entities"][row] if row < len(page["entities"]) else None
            calls.append(entity_row_call(index + 1, row + 1, item, settings, icon, fmt, friendly_name))
    return calls


def entity_rows(settings: Mapping[str, Any]) -> dict[str, list[tuple[int, int, Mapping[str, Any]]]]:
    """Entity -> the rows (page, row, item) of the entity pages that show it."""
    found: dict[str, list[tuple[int, int, Mapping[str, Any]]]] = {}
    for p, page in enumerate(_entity_page_list(settings)[: entity_page_count(settings)], start=1):
        for r, item in enumerate(page["entities"], start=1):
            if is_entity(item.get("entity")):
                found.setdefault(str(item["entity"]), []).append((p, r, item))
    return found


def tapped_row(settings: Mapping[str, Any], data: Mapping[str, Any]) -> Mapping[str, Any]:
    """The row of an entity page that is tapped; empty when it is none."""
    try:
        page, row = int(data.get("page", 0)) - ENTITY_TAP_PAGE, int(data.get("slot", 0))
    except (TypeError, ValueError):
        return {}
    pages = _entity_page_list(settings)
    if not (0 <= page < len(pages) and 1 <= row <= len(pages[page]["entities"])):
        return {}
    row_item: Mapping[str, Any] = pages[page]["entities"][row - 1]
    return row_item


def row_action(settings: Mapping[str, Any], data: Mapping[str, Any]) -> str:
    """What a tap on a row of an entity page does ("" = nothing)."""
    return str(tapped_row(settings, data).get("action") or "")


def _temp(number: float, unit: str, settings: Mapping[str, Any], short: bool = False) -> str:
    if short:
        return degrees(number, settings, 0)
    return f"{round(number)}{'' if settings.get('compact_unit_display') else ' '}{unit}"


def weather_day_calls(
    settings: Mapping[str, Any],
    days: list[list[dict[str, Any]]],
    first_weekday: int,
    temp_unit: str,
    short: bool = False,
) -> list[Call]:
    """The 5 days of the weather page from the forecast slots of each day (0 = today); ``short``: "11°", no unit."""
    if settings.get(CONF_WEATHER_PAGE) is False:
        days = []  # without a first day the firmware leaves the page out of the page ring
    language = str(settings.get(CONF_LANGUAGE) or "en")
    names = DAY_NAMES.get(language, DAY_NAMES["en"])
    calls: list[Call] = []
    for index in range(CUSTOM_WEATHER_DAYS):
        slots = days[index] if index < len(days) else []
        name = TODAY.get(language, TODAY["en"]) if index == 0 else names[(first_weekday + index) % 7]
        highs = [v for s in slots if (v := as_number(s.get("temperature"))) is not None]
        lows = [v for s in slots if (v := as_number(s.get("templow"))) is not None] or highs
        condition = next((str(s["condition"]) for s in slots if s.get("condition")), "")
        rain = [v for s in slots if (v := as_number(s.get("precipitation"))) is not None]
        extra = (
            f"{sum(rain):.1f}".replace(".", str(settings.get(CONF_DECIMAL_SEPARATOR) or ".")) + " mm" if rain else ""
        )
        high = _temp(max(highs), temp_unit, settings, short) if highs else ""
        low = _temp(min(lows), temp_unit, settings, short) if lows else ""
        if settings.get("weather_forecast_max_first") is False:
            high, low = low, high
        data = {
            "day": index + 1,
            "name": name if slots else "",
            "icon": icon_char(WEATHER_ICONS.get(condition.replace("_", "-"), "")) if condition else "",
            "high": high,
            "low": low,
            "extra": extra,
        }
        calls.append(("weather_day", data))
    return calls


def weather_now_call(
    settings: Mapping[str, Any], condition: str | None, state: str, source: str, value: Any, unit: str, today: Call
) -> Call:
    """The top of the weather page: the weather now, all of the chosen weather entity, and the range of ``today``."""
    data = dict.fromkeys(("icon", "state", "source", "temp", "range"), "")
    if settings.get(CONF_WEATHER_PAGE) is not False and condition:
        high, low = today[1]["high"], today[1]["low"]
        data |= {
            "icon": icon_char(WEATHER_ICONS.get(condition, "")),
            "state": state,
            "source": source,
            "temp": temperature(value, {**settings, CONF_TEMPERATURE_UNIT: unit}),
            "range": f"{high} / {low}" if high != low else "",  # without a forecast both are the weather now
        }
    return (WEATHER_NOW_ACTION, data)


def as_number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


CUSTOM_QR_MAX = 200  # characters the firmware's QR code takes


def qrcode_call(settings: Mapping[str, Any], entity_value: str) -> Call:
    """The QR code page: the entity's value, else the fixed value; empty (no page) when too long or unset."""
    qrcode = settings.get("qrcode") or {}
    value = entity_value or str(qrcode.get("value") or "")
    if len(value) > CUSTOM_QR_MAX:
        value = ""
    text = str(qrcode.get("text") or "") if value else ""
    return ("qrcode", {"title": str(qrcode.get("title") or ""), "value": value, "message": text})


def qrcode_button_call(settings: Mapping[str, Any]) -> Call:
    """The button on home that opens the QR code page (firmware 0.13.6); the panel shows it only when it has a code."""
    qrcode = settings.get("qrcode") or {}
    label = str(qrcode.get("title") or "") or ("QR-code" if settings.get(CONF_LANGUAGE) == "nl" else "QR code")
    data = {"enabled": bool(qrcode.get("home_button")), "icon": icon_char(qrcode.get("icon")), "color": -1}
    return ("qrcode_button", {**data, "label": label})


def qrcode_entity(settings: Mapping[str, Any]) -> str:
    entity = (settings.get("qrcode") or {}).get("entity")
    return str(entity) if is_entity(entity) else ""


# ---- utilities page and graph page (firmware ADR 0030) ----

UTILITY_GROUPS = 8
GRAPH_POINTS = 288
TAP_PAGE_VALUES = 40  # tap event page of a home value
UTILITIES_PAGE = "32"
GRAPH_PAGE = "33"


def _utility_used(group: Mapping[str, Any]) -> bool:
    return any(is_entity(group.get(key)) for key in ("value1", "value2")) or bool(group.get("text1"))


def utility_call(
    index: int,
    group: Mapping[str, Any],
    settings: Mapping[str, Any],
    get_state: StateGetter,
    get_attr: AttrGetter,
    get_decimals: DecimalsGetter,
) -> Call:
    """One group of the utilities page: icon, colour, label, two values and the flow arrow; unused ones hidden."""
    if not _utility_used(group):
        return ("utility", {"index": index, "icon": "", "color": 0, "label": "", "value1": "", "value2": "", "flow": 0})

    def _text(key: str) -> str:
        entity = str(group.get(key) or "")
        if not is_entity(entity):
            return str(group.get(key.replace("value", "text")) or "")
        return value_text(get_state(entity), get_attr(entity, "unit_of_measurement"), get_decimals(entity), settings)

    flow = int(group.get("flow") or 0)
    reference = str(group.get("line_ref") or "")
    if is_entity(reference) and (number := as_number(get_state(reference))) is not None:
        flow = (number > 0) - (number < 0)
        if group.get("line_inverted"):
            flow = -flow
    return (
        "utility",
        {
            "index": index,
            "icon": icon_char(group.get("icon")) or icon_char("mdi:flash"),
            "color": rgb565(group.get("color")),
            "label": str(group.get("label") or ""),
            "value1": _text("value1"),
            "value2": _text("value2"),
            "flow": flow,
        },
    )


def utilities_calls(
    settings: Mapping[str, Any], get_state: StateGetter, get_attr: AttrGetter, get_decimals: DecimalsGetter
) -> list[Call]:
    """The utilities page: on or off, its title and the 8 groups (grid, 6 groups, home)."""
    config = ut.utilities(settings)
    calls: list[Call] = [("utilities", {"enabled": bool(config["enabled"]), "title": str(config["title"] or "")})]
    for index, name in enumerate(ut.GROUPS, start=1):
        calls.append(utility_call(index, config["groups"][name], settings, get_state, get_attr, get_decimals))
    return calls


def utility_entities(settings: Mapping[str, Any]) -> dict[str, list[int]]:
    """Entity -> the groups (1-8) whose values or flow it changes."""
    config = ut.utilities(settings)
    found: dict[str, list[int]] = {}
    if not config["enabled"]:
        return found
    for index, name in enumerate(ut.GROUPS, start=1):
        group = config["groups"][name]
        for key in ("value1", "value2", "line_ref"):
            entity = group.get(key)
            if is_entity(entity) and index not in found.setdefault(str(entity), []):
                found[str(entity)].append(index)
    return found


def home_value(settings: Mapping[str, Any], index: int) -> Mapping[str, Any]:
    """Home value 1-5 as configured, {} when unused."""
    values = settings.get(CONF_HOME_VALUES) or []
    value = values[index - 1] if 1 <= index <= len(values) else None
    return value if isinstance(value, Mapping) and is_entity(value.get("entity")) else {}


def home_places(settings: Mapping[str, Any]) -> list[int]:
    """What is on each place of home: -1 nothing, 0 the indoor temperature, 1-5 a value.

    What has no place yet (or lost it, after a change elsewhere) goes to the first free one, in order.
    """
    used = {index for index in range(1, CUSTOM_HOME_PLACES + 1) if home_value(settings, index)}
    if settings.get("show_indoor_temp", True) is not False:
        used.add(0)
    places: list[int] = []
    for place in [*(settings.get(CONF_HOME_PLACES) or []), *[-1] * CUSTOM_HOME_PLACES][:CUSTOM_HOME_PLACES]:
        places.append(place if place in used and place not in places else -1)
    for shown in sorted(used - set(places)):
        if -1 in places:
            places[places.index(-1)] = shown
    return places


def home_places_call(settings: Mapping[str, Any]) -> Call:
    """Firmware 1.0.1 and newer; older firmware fills the places in order."""
    return "home_places", {f"v{number}": shown for number, shown in enumerate(home_places(settings), start=1)}


def relay_fallback_call(settings: Mapping[str, Any]) -> Call:
    """Which buttons switch their relay on the panel itself while Home Assistant is away (firmware 1.0.1)."""
    hw = hardware_settings(settings)
    return "relay_fallback", {relay: bool(hw.get(f"{relay}_fallback")) for relay in ("relay1", "relay2")}


def graph_points(history: list[str], low: Any = None, high: Any = None) -> tuple[str, list[float]]:
    """The points of the graph page from ``[start, v0, v1, ...]`` (home_values.history).

    Scaled to 0-255 between the bounds (the value's own, else the lowest and highest value), gaps filled with the
    value before (leading gaps with the first value). Returns the comma separated points and the numbers found.
    """
    numbers = [as_number(v) if v != "" else None for v in history[1:]][-GRAPH_POINTS:]
    found = [n for n in numbers if n is not None]
    if not found:
        return "", []
    bottom = as_number(low)
    top = as_number(high)
    bottom = min(found) if bottom is None else bottom
    top = max(found) if top is None else top
    if top <= bottom:
        top, bottom = bottom + 1, bottom - 1
    points: list[str] = []
    last = found[0]
    for number in numbers:
        last = last if number is None else number
        points.append(str(round(max(0.0, min(1.0, (last - bottom) / (top - bottom))) * 255)))
    return ",".join(points), found


def graph_call(
    title: str,
    icon: str,
    color: int,
    now: str,
    history: list[str],
    value: Mapping[str, Any],
    fmt: Callable[[float], str],
) -> Call:
    """The graph page of a home value; the texts formatted by ``fmt`` (unit and decimals of the entity)."""
    points, found = graph_points(history, value.get("graph_min"), value.get("graph_max"))
    stats = ("", "", "") if not found else (fmt(max(found)), fmt(min(found)), fmt(sum(found) / len(found)))
    return (
        "graph",
        {
            "title": title,
            "icon": icon,
            "color": color,
            "now": now,
            "high": stats[0],
            "low": stats[1],
            "mean": stats[2],
            "points": points,
        },
    )


def _minutes(value: Any) -> int:
    """ "HH:MM" (or "HH:MM:SS") as minutes after midnight; 0 when not a time."""
    try:
        hours, minutes = (int(part) for part in str(value).split(":")[:2])
    except (TypeError, ValueError):
        return 0
    return max(0, min(hours * 60 + minutes, 1439))


def night_call(settings: Mapping[str, Any]) -> Call:
    """The night brightness and its window (firmware ADR 0031); the panel switches by itself."""
    return (
        "night",
        {
            "brightness": _night_brightness(settings),
            "from_min": _minutes(settings.get(CONF_NIGHT_FROM)),
            "to_min": _minutes(settings.get(CONF_NIGHT_TO)),
        },
    )


def feature_calls(settings: Mapping[str, Any]) -> list[Call]:
    """Kitchen timer, thermostat and calibration (firmware ADR 0032, 0033)."""
    relay = int(settings.get(CONF_THERMOSTAT_RELAY, 0) or 0)
    offset = as_number(settings.get(CONF_TEMP_OFFSET))
    return [
        ("timer_page", {"enabled": bool(settings.get(CONF_TIMER))}),
        ("thermostat", {"relay": relay if relay in (1, 2) else 0}),
        ("calibration", {"offset": max(-10.0, min(offset or 0.0, 10.0))}),
    ]


def stopwatch_call(settings: Mapping[str, Any]) -> Call:
    """The stopwatch page (firmware ADR 0044); firmware before 0.13.0 does not have this action."""
    return ("stopwatch_page", {"enabled": bool(settings.get(CONF_STOPWATCH))})


def rest_times(settings: Mapping[str, Any]) -> tuple[int, int]:
    """Seconds without a touch until the screensaver, and until the screen goes off; 0 = never."""
    return int(settings.get(CONF_IDLE_S, 0) or 0), int(settings.get(CONF_SLEEP_S, 60) or 0)


def screensaver_call(settings: Mapping[str, Any]) -> Call:
    return ("screensaver", {"idle_s": int(settings.get(CONF_IDLE_S, 0) or 0)})


def config_calls(
    settings: Mapping[str, Any],
    weather: str,
    get_state: StateGetter,
    get_attr: AttrGetter,
    get_icon: IconGetter,
    friendly_name: Callable[[str], str],
    version: str,
    relays: Mapping[str, str] | None = None,
    get_decimals: DecimalsGetter | None = None,
    room: str = "",
    fmt: ValueFormatter | None = None,
    dimmed: bool = False,
) -> list[Call]:
    """Everything the panel needs after it starts, ending with config_done.

    ``fmt`` is only given for firmware with the tile screens (0.12.0): then the texts are in their form.
    """
    tiles = fmt is not None
    return [
        settings_call(settings, relays, dimmed, tiles),
        theme_call(settings),
        ("grid_pages", {"count": grid_page_count(settings)}),
        *slot_calls(settings, get_state, get_icon, friendly_name, tiles),
        *home_text_calls(settings, weather, get_state, get_attr, tiles),
        ("home_text", {"field": "room", "value": room}),
        *home_calls(settings, get_state, get_attr, get_icon, get_decimals or (lambda _e: None), relays, fmt),
        screensaver_call(settings),
        night_call(settings),
        *feature_calls(settings),
        ("config_done", {"version": version}),
    ]


CONFIRM_PREFIX = "confirm:"  # id of a confirm message; page and component follow
CONFIRM_LABELS = {"en": ("Are you sure?", "Yes"), "nl": ("Weet je het zeker?", "Ja")}


def confirm_message(label: str, page: str, component: str, language: str) -> dict[str, Any]:
    """The message that asks before a button marked confirm runs (as NSPanel Easy's confirm popup)."""
    question, yes = CONFIRM_LABELS.get(language, CONFIRM_LABELS["en"])
    return {
        "title": label,
        "message": question,
        "timeout_s": 15,
        "level": "info",
        "notify_id": f"{CONFIRM_PREFIX}{page}:{component}",
        "beep": False,
        "priority": 90,  # in front of other messages: the person is waiting for it
        "action": yes,
    }


def confirmed_click(notify_id: str) -> dict[str, Any] | None:
    """The click a confirm message stands for, once its Yes button is pressed."""
    if not notify_id.startswith(CONFIRM_PREFIX):
        return None
    page, _, component = notify_id[len(CONFIRM_PREFIX) :].partition(":")
    if not page or not component:
        return None
    return {"command": "short_click", "page": page, "component": component}


def click_data(data: Mapping[str, Any]) -> dict[str, Any] | None:
    """A custom firmware tap or hardware button as the NSPanel Easy button_click the coordinator handles."""
    action = str(data.get("action") or "")
    command = {"short": "short_click", "long": "long_click", "double": "double_click"}.get(action)
    if command is None:
        return None
    if data.get("type") == "hw_button":
        button = str(data.get("button") or "")
        if button not in ("left", "right"):
            return None
        return {"command": command, "page": "home", "component": f"hw_bt_{button}"}
    try:
        page, slot = int(data.get("page", -1)), int(data.get("slot", 0))
    except (TypeError, ValueError):
        return None
    if page == 0 and 1 <= slot <= CUSTOM_HOME_SLOTS:
        return {"command": command, "page": "home", "component": f"button{slot:02d}"}
    if 1 <= page <= CUSTOM_GRID_PAGES and 1 <= slot <= CUSTOM_GRID_SLOTS:
        return {"command": command, "page": BUTTON_PAGES[page - 1], "component": f"button{slot:02d}"}
    return None

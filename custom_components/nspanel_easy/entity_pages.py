"""Entity pages (entitypage01-04) and the QR code page, as the blueprint fills them.

Entity pages are filled when the panel opens one (event ``page_changed``): the page label, per entity its icon
and name (the "constructor") and its value. While the page is open, a value follows its entity. The home page
shows the entities icon only when a page has entities. The QR code is sent at boot and again when its entity
changes.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_translate_state

from .const import COLOR_ON
from .panel_hardware import Call, icon_char
from .settings import is_entity

CONF_ENTITY_PAGES = "entity_pages"
CONF_ENTITY_PAGES_ALIGNMENT = "entity_pages_alignment"
CONF_ENTITY_PAGES_ICONS = "entity_pages_show_icons"
CONF_ENTITIES_ICON = "entities_icon"
CONF_ENTITIES_ICON_COLOR = "entities_icon_color"
CONF_QRCODE = "qrcode"

ENTITY_PAGES = ("entitypage01", "entitypage02", "entitypage03", "entitypage04")
ENTITIES_PER_PAGE = 8
UNAVAILABLE = "_{_unavailable_}_"  # the firmware shows its own translation of this
DEFAULT_ENTITIES_ICON = "mdi:format-list-bulleted-square"
DEFAULT_QRCODE_ICON = "mdi:qrcode-scan"
QRCODE_MAX_LENGTH = 300

IconFn = Callable[[State | None, str], str]


def entity_pages(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The four entity pages (label and entities), padded."""
    pages = [dict(p) for p in (settings.get(CONF_ENTITY_PAGES) or [])[: len(ENTITY_PAGES)] if isinstance(p, Mapping)]
    pages += [{} for _ in range(len(ENTITY_PAGES) - len(pages))]
    return [
        {
            "label": str(p.get("label") or ""),
            "entities": [e for e in (p.get("entities") or [])[:ENTITIES_PER_PAGE] if isinstance(e, Mapping)],
        }
        for p in pages
    ]


def page_has_entities(page: Mapping[str, Any]) -> bool:
    return any(is_entity(e.get("entity")) for e in page["entities"])


def page_entities(settings: Mapping[str, Any], page: str) -> list[str]:
    """The entities shown on an entity page."""
    if page not in ENTITY_PAGES:
        return []
    config = entity_pages(settings)[ENTITY_PAGES.index(page)]
    return [str(e["entity"]) for e in config["entities"] if is_entity(e.get("entity"))]


def boot_calls(settings: Mapping[str, Any]) -> list[Call]:
    """Alignment, which entity pages are in use, the home page entities icon and the QR code."""
    pages = entity_pages(settings)
    used = [page_has_entities(p) for p in pages]
    calls: list[Call] = [
        ("component_val", {"page": "mem", "id": "ent_value_xcen", "val": _alignment(settings)}),
        (
            "component_text_list",
            {
                "page": "mem",
                "id": "command",
                "txt_list": [f"is_{name}={int(u)}" for name, u in zip(ENTITY_PAGES, used, strict=True)],
            },
        ),
        (
            "icon",
            {
                "page": "home",
                "id": "bt_entities",
                "icon": icon_char(settings.get(CONF_ENTITIES_ICON)) or icon_char(DEFAULT_ENTITIES_ICON),
                "icon_color": _color(settings.get(CONF_ENTITIES_ICON_COLOR)),
                "visible": any(used),
            },
        ),
    ]
    qrcode = settings.get(CONF_QRCODE) or {}
    calls += [
        (
            "component_text_list",
            {
                "page": "mem",
                "id": "qrcode_icon",
                "txt_list": [icon_char(qrcode.get("icon")) or icon_char(DEFAULT_QRCODE_ICON)],
            },
        ),
        ("component_color", {"page": "mem", "id": "qrcode_icon_color", "color": _color(qrcode.get("icon_color"))}),
    ]
    return calls


def qrcode_call(hass: HomeAssistant, settings: Mapping[str, Any]) -> Call | None:
    """The QR code: the entity's value, else the fixed value; nothing when both are empty."""
    qrcode = settings.get(CONF_QRCODE) or {}
    value = ""
    entity = qrcode.get("entity")
    state = hass.states.get(str(entity)) if is_entity(entity) else None
    if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        value = format_value(hass, state, compact=False)
    value = value or str(qrcode.get("value") or "")
    if not value or len(value) > QRCODE_MAX_LENGTH:
        return None
    return ("qrcode", {"title": str(qrcode.get("title") or ""), "qrcode": value, "show": False})


def page_calls(
    hass: HomeAssistant, settings: Mapping[str, Any], page: str, icon: IconFn, *, constructor: bool = True
) -> list[Call]:
    """What the blueprint sends when an entity page opens (constructor) or one of its entities changes."""
    if page not in ENTITY_PAGES:
        return []
    config = entity_pages(settings)[ENTITY_PAGES.index(page)]
    compact = bool(settings.get("compact_unit_display"))
    show_icons = settings.get(CONF_ENTITY_PAGES_ICONS, True)
    calls: list[Call] = []
    if constructor and config["label"]:
        calls.append(("component_text_list", {"page": page, "id": "page_label", "txt_list": [config["label"]]}))
    for index, item in enumerate(config["entities"], start=1):
        entity = item.get("entity")
        if not is_entity(entity):
            continue
        component = f"value{index:02d}"
        state = hass.states.get(entity)
        if constructor:
            char = icon_char(icon(state, str(item.get("icon") or ""))) if show_icons else ""
            name = str(item.get("name") or (state.name if state is not None else entity))
            calls.append(
                (
                    "component_text_list",
                    {
                        "page": "mem",
                        "id": "command",
                        "txt_list": [
                            f'{component}_icon.txt="{_escape(char)}"',
                            f'{component}_label.txt="{_escape(name)}"',
                        ],
                    },
                )
            )
        calls.append(
            ("component_text_list", {"page": page, "id": component, "txt_list": [format_value(hass, state, compact)]})
        )
    return calls


def format_value(hass: HomeAssistant, state: State | None, compact: bool) -> str:
    """A state as the blueprint shows it: rounded with its unit, or the translated state."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return UNAVAILABLE
    unit = state.attributes.get("unit_of_measurement")
    try:
        number = float(state.state)
    except ValueError:
        return " ".join(_translated(hass, state).split())
    text = _rounded(hass, state, number)
    if isinstance(unit, str) and unit:
        text += ("" if compact else " ") + unit
    return text


def _rounded(hass: HomeAssistant, state: State, number: float) -> str:
    """Rounded to the display precision of the entity (as ``states(..., rounded=True)``)."""
    entry = er.async_get(hass).async_get(state.entity_id)
    precision = None
    if entry is not None:
        options: Mapping[str, Any] = entry.options.get("sensor", {})
        precision = options.get("display_precision", options.get("suggested_display_precision"))
    if isinstance(precision, int):
        return f"{number:.{precision}f}"
    return state.state


def _translated(hass: HomeAssistant, state: State) -> str:
    entry = er.async_get(hass).async_get(state.entity_id)
    return async_translate_state(
        hass,
        state.state,
        state.domain,
        entry.platform if entry else None,
        entry.translation_key if entry else None,
        state.attributes.get("device_class"),
    )


def _alignment(settings: Mapping[str, Any]) -> int:
    try:
        value = int(settings.get(CONF_ENTITY_PAGES_ALIGNMENT, 0))
    except (TypeError, ValueError):
        return 0
    return value if 0 <= value <= 2 else 0


def _color(value: Any) -> list[int]:
    return [int(c) for c in value] if isinstance(value, (list, tuple)) and len(value) == 3 else list(COLOR_ON)


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')

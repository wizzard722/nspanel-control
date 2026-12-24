"""Hardware buttons, relay chips and the home page's own buttons, as the blueprint sets them up.

The firmware only calls itself ready (and shows the Wi-Fi icon instead of the Home Assistant icon) after
it got the home page settings (custom_buttons_font) and the hardware buttons settings (buttons_bars_pages)
at boot, so these are always sent, with the blueprint's defaults when nothing is set.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .const import COLOR_ON
from .icons import icon_names
from .settings import is_entity

CONF_HARDWARE = "hardware"
CONF_HOME_BUTTONS = "home_buttons"
CONF_HOME_BUTTONS_FONT = "home_buttons_font"
CONF_HOME_ICONS = "home_icons"
HOME_BUTTON_COUNT = 7
SIDES = ("left", "right")
ON_STATES = {"on", "open", "opening", "closing", "playing", "home", "unlocked", "active"}
ON_STATES |= {"heat", "cool", "heat_cool", "auto", "dry", "fan_only"}  # a climate entity in any mode but "off"

# Defaults of the blueprint inputs.
DEFAULT_HARDWARE: dict[str, Any] = {
    "left": {},
    "right": {},
    "bars_pages": ["home"],
    "labels_pages": ["home"],
    "bar_color_on": [31, 169, 255],
    "bar_color_off": [44, 44, 44],
    "relay1_fallback": False,
    "relay2_fallback": False,
    "relay1_icon": "mdi:numeric-1-box-outline",
    "relay2_icon": "mdi:numeric-2-box-outline",
    "relay1_icon_color": None,
    "relay2_icon_color": None,
}
DEFAULT_LABEL_COLOR = [200, 204, 200]
ALERT_ICON = ""  # mdi:alert-circle, as the blueprint

Call = tuple[str, dict[str, Any]]
StateGetter = Callable[[str], str | None]
AttrGetter = Callable[[str, str], Any]


def icon_char(icon: Any) -> str:
    """The panel's character for an ``mdi:`` icon (U+E000 + its index), or "" when the font lacks it."""
    if not isinstance(icon, str) or not icon.startswith("mdi:"):
        return ""
    names = icon_names()
    name = icon[4:]
    return chr(0xE000 + names.index(name)) if name in names else ""


def hardware_settings(settings: Mapping[str, Any]) -> dict[str, Any]:
    """The hardware settings with the blueprint's defaults filled in."""
    own = settings.get(CONF_HARDWARE) or {}
    return {**DEFAULT_HARDWARE, **{k: v for k, v in own.items() if v is not None}}


def button_entity(button: Mapping[str, Any]) -> str:
    """The entity whose state the bar of a hardware button shows."""
    for key in ("state_entity", "entity"):
        if is_entity(button.get(key)):
            return str(button[key])
    return ""


def button_on(button: Mapping[str, Any], get_state: StateGetter) -> bool:
    entity = button_entity(button)
    return bool(entity) and get_state(entity) in ON_STATES


def label(button: Mapping[str, Any], get_attr: AttrGetter) -> str:
    """The label text of a hardware button: its name, or an icon, or nothing (label type)."""
    kind = button.get("label_type", "Text")
    if kind == "Icon":
        if char := icon_char(button.get("icon")):
            return char
        entity = button_entity(button)
        return (icon_char(get_attr(entity, "icon")) if entity else "") or ALERT_ICON
    if kind == "Text":
        return str(button.get("name") or "")
    return ""


def boot_calls(
    settings: Mapping[str, Any],
    relays: Mapping[str, str],
    get_state: StateGetter,
    get_attr: AttrGetter,
) -> list[Call]:
    """Firmware actions for the home page buttons font, the relays and the hardware buttons."""
    hw = hardware_settings(settings)
    calls: list[Call] = [
        (
            "component_val",
            {"page": "mem", "id": "custom_buttons_font", "val": int(settings.get(CONF_HOME_BUTTONS_FONT, 8))},
        ),
        (
            "component_val",
            {"page": "mem", "id": "home_confirm_mask", "val": home_confirm_mask(settings)},
        ),
    ]
    for number in (1, 2):
        char = icon_char(hw[f"relay{number}_icon"])
        if char:
            calls.append(("component_text_list", {"page": "mem", "id": f"relay{number}_icon", "txt_list": [char]}))
        color = hw[f"relay{number}_icon_color"]
        if isinstance(color, list) and len(color) == 3:
            calls.append(("component_color", {"page": "mem", "id": f"relay{number}_icon_color", "color": color}))
    left, right = hw["left"], hw["right"]
    local1 = bool(left.get("entity")) and left.get("entity") == relays.get("relay1")
    local2 = bool(right.get("entity")) and right.get("entity") == relays.get("relay2")
    relay_settings = int(local1) + int(bool(hw["relay1_fallback"])) * 2 + int(local2) * 16
    relay_settings += int(bool(hw["relay2_fallback"])) * 32
    calls.append(("component_val", {"page": "mem", "id": "relay_settings", "val": relay_settings}))
    calls += [
        ("component_color", {"page": "mem", "id": "button_bar_color_on", "color": hw["bar_color_on"]}),
        ("component_color", {"page": "mem", "id": "button_bar_color_off", "color": hw["bar_color_off"]}),
    ]
    for side, button in (("left", left), ("right", right)):
        shown = bool(button.get("bar_always_visible")) or bool(button_entity(button))
        calls.append(("component_val", {"page": "mem", "id": f"button_{side}", "val": int(shown)}))
    calls.append(
        ("component_text_list", {"page": "mem", "id": "buttons_bars_pages", "txt_list": page_list(hw["bars_pages"])})
    )
    for side, button in (("left", left), ("right", right)):
        calls.append(
            ("component_val", {"page": "mem", "id": f"hw_bt_{side}", "val": int(button_on(button, get_state))})
        )
    calls.append(
        (
            "component_text_list",
            {"page": "mem", "id": "buttons_labels_pages", "txt_list": page_list(hw["labels_pages"])},
        )
    )
    for side, button in (("left", left), ("right", right)):
        color = button.get("color") if isinstance(button.get("color"), list) else DEFAULT_LABEL_COLOR
        calls.append(("component_color", {"page": "mem", "id": f"button_{side}_label_color", "color": color}))
    for side, button in (("left", left), ("right", right)):
        calls.append(
            (
                "component_text_list",
                {"page": "mem", "id": f"button_{side}_label", "txt_list": [label(button, get_attr)]},
            )
        )
    return calls


def page_list(pages: Any) -> list[str]:
    """Pages as the blueprint sends them: comma-separated options split, an empty list as ['']."""
    names = [p for option in (pages or []) for p in str(option).split(",") if p]
    return names or [""]


def home_confirm_mask(settings: Mapping[str, Any]) -> int:
    return sum(2**i for i, b in enumerate(settings.get(CONF_HOME_BUTTONS, [])[:HOME_BUTTON_COUNT]) if b.get("confirm"))


def home_button_bindings(settings: Mapping[str, Any]) -> list[dict[str, Any]]:
    """API subscriptions of the home page's own buttons (button01-07)."""
    items = []
    for index, button in enumerate(settings.get(CONF_HOME_BUTTONS, [])[:HOME_BUTTON_COUNT], start=1):
        if not isinstance(button, Mapping) or not is_entity(button.get("entity")):
            continue
        items.append(
            {
                "entity": button["entity"],
                "page": "home",
                "component": f"button{index:02d}",
                "icon": button.get("icon", ""),
                "icon_color_rgb": button.get("icon_color") or COLOR_ON,
            }
        )
    return items


def hardware_button(settings: Mapping[str, Any], component: str) -> dict[str, Any] | None:
    """The hardware button behind a click event (hw_bt_left / hw_bt_right)."""
    if component not in ("hw_bt_left", "hw_bt_right"):
        return None
    button: dict[str, Any] = hardware_settings(settings)[component.removeprefix("hw_bt_")]
    return button

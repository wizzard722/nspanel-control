"""The details page of the NSPanel custom firmware: what it shows and what its buttons do (firmware ADR 0028).

The firmware has one generic details page with up to 6 control buttons. These pure functions decide, per domain,
the state text, the info line, the buttons and the action of each button.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from homeassistant.components.light import brightness_supported

from .panel_hardware import ON_STATES, icon_char

LABELS: dict[str, dict[str, str]] = {
    "en": {
        "power": "On/off",
        "dim": "Dimmer",
        "bright": "Brighter",
        "open": "Open",
        "stop": "Stop",
        "close": "Close",
        "slower": "Slower",
        "faster": "Faster",
        "oscillate": "Swing",
        "direction": "Reverse",
        "colder": "Colder",
        "warmer": "Warmer",
        "prev": "Prev",
        "play": "Play",
        "next": "Next",
        "quieter": "Vol -",
        "louder": "Vol +",
        "mute": "Mute",
        "lock": "Lock",
        "unlock": "Unlock",
        "target": "Target",
        "position": "Position",
        "speed": "Speed",
        "brightness": "Brightness",
        "volume": "Volume",
    },
    "nl": {
        "power": "Aan/uit",
        "dim": "Dimmer",
        "bright": "Feller",
        "open": "Open",
        "stop": "Stop",
        "close": "Dicht",
        "slower": "Lager",
        "faster": "Hoger",
        "oscillate": "Zwenk",
        "direction": "Omkeer",
        "colder": "Kouder",
        "warmer": "Warmer",
        "prev": "Vorige",
        "play": "Speel",
        "next": "Volgende",
        "quieter": "Zachter",
        "louder": "Harder",
        "mute": "Dempen",
        "lock": "Op slot",
        "unlock": "Open",
        "target": "Doel",
        "position": "Positie",
        "speed": "Snelheid",
        "brightness": "Helderheid",
        "volume": "Volume",
    },
}

TOGGLE_DOMAINS = ("switch", "input_boolean", "light", "fan", "automation", "siren", "humidifier")
HVAC_ICONS = {
    "off": "mdi:power",
    "heat": "mdi:fire",
    "cool": "mdi:snowflake",
    "auto": "mdi:thermostat-auto",
    "heat_cool": "mdi:sun-snowflake-variant",
    "dry": "mdi:water-percent",
    "fan_only": "mdi:fan",
}
# fan supported features
FAN_SPEED = 1
FAN_OSCILLATE = 2
FAN_DIRECTION = 4
FAN_PRESET = 8
MAX_BUTTONS = 6


@dataclass(frozen=True)
class Button:
    """A control button: its icon, label key (or text), whether it shows as active, and its action."""

    icon: str
    label: str
    service: str  # domain.service
    data: Mapping[str, Any]
    active: bool = False
    own_text: bool = False  # the label is a name from Home Assistant, not a key of LABELS


def _label(key: str, language: str) -> str:
    return LABELS.get(language, LABELS["en"]).get(key, key)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def climate_modes(attributes: Mapping[str, Any]) -> list[str]:
    """At most 4 modes to choose from; "off" is last and always among them, as in the mockups."""
    modes = [m for m in attributes.get("hvac_modes") or [] if m in HVAC_ICONS]
    off = ["off"] if "off" in modes else []
    return [m for m in modes if m != "off"][: 4 - len(off)] + off


def _choices(options: list[str], current: Any, service: str, key: str) -> list[Button]:
    """One button per option, the current one marked."""
    return [
        Button(
            "mdi:check" if option == current else "mdi:circle-outline",
            option,
            service,
            {key: option},
            option == current,
            own_text=True,
        )
        for option in options
    ]


def _fan_buttons(on: bool, attributes: Mapping[str, Any], slider: bool) -> list[Button]:
    """Power and what the fan supports; its presets take the places left, the last one the next preset if needed."""
    features = int(attributes.get("supported_features") or 0)
    result = [Button("mdi:power", "power", "fan.toggle", {}, on)]
    if features & FAN_SPEED and not slider:
        result += [
            Button("mdi:fan-minus", "slower", "fan.decrease_speed", {}),
            Button("mdi:fan-plus", "faster", "fan.increase_speed", {}),
        ]
    if features & FAN_OSCILLATE:
        swings = attributes.get("oscillating") is True
        result.append(
            Button("mdi:arrow-oscillating", "oscillate", "fan.oscillate", {"oscillating": not swings}, swings)
        )
    if features & FAN_DIRECTION:
        reverse = attributes.get("direction") == "reverse"
        turned = {"direction": "forward" if reverse else "reverse"}
        result.append(Button("mdi:swap-horizontal", "direction", "fan.set_direction", turned, reverse))
    presets = [str(preset) for preset in attributes.get("preset_modes") or []] if features & FAN_PRESET else []
    current, service = attributes.get("preset_mode"), "fan.set_preset_mode"
    choices = _choices(presets, current, service, "preset_mode")
    if len(choices) > (places := MAX_BUTTONS - len(result)):
        following = presets[(presets.index(current) + 1) % len(presets) if current in presets else 0]
        choices = [*choices[: places - 1], Button("mdi:skip-next", "next", service, {"preset_mode": following})]
    return result + choices


def slider_value(domain: str, state: str, attributes: Mapping[str, Any]) -> int | None:
    """The value of the slider (firmware ADR 0054): 0-100, -1 while unavailable; None: the entity has no slider."""
    if domain == "light" and brightness_supported(attributes.get("supported_color_modes")):
        if state in ("unavailable", "unknown"):
            return -1
        brightness = _number(attributes.get("brightness")) if state == "on" else None
        return 0 if brightness is None else max(1, min(100, round(brightness / 2.55)))
    if domain != "fan" or not int(attributes.get("supported_features") or 0) & FAN_SPEED:
        return None
    if state in ("unavailable", "unknown"):
        return -1
    return max(0, min(100, round(_number(attributes.get("percentage")) or 0)))


def slider_call(key: str, state: str, attributes: Mapping[str, Any], language: str) -> list[tuple[str, dict[str, Any]]]:
    """details_slider for an entity with a percentage to set; details_show takes the slider away."""
    domain = key.split(".")[0]
    value = slider_value(domain, state, attributes)
    label = _label("brightness" if domain == "light" else "speed", language)
    return [] if value is None else [("details_slider", {"key": key, "label": label, "value": value})]


def slider_tap(domain: str, state: str, attributes: Mapping[str, Any], value: Any) -> Button | None:
    """What the value chosen on the slider does; 0 turns a fan off, a lamp stays on."""
    if slider_value(domain, state, attributes) is None:
        return None
    try:
        percentage = max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return None
    if domain == "light":
        return Button("", "brightness", "light.turn_on", {"brightness_pct": max(1, percentage)})
    return Button("", "speed", "fan.set_percentage", {"percentage": percentage})


def buttons(domain: str, state: str, attributes: Mapping[str, Any], slider: bool = False) -> list[Button]:
    """The control buttons of an entity, at most 6. ``slider``: the panel has one for the speed of a fan."""
    on = state in ON_STATES
    if domain == "light":
        return [
            Button("mdi:power", "power", "light.toggle", {}, on),
            Button("mdi:brightness-5", "dim", "light.turn_on", {"brightness_step_pct": -10}),
            Button("mdi:brightness-7", "bright", "light.turn_on", {"brightness_step_pct": 10}),
        ]
    if domain == "cover":
        return [
            Button("mdi:arrow-up", "open", "cover.open_cover", {}, state == "open"),
            Button("mdi:stop", "stop", "cover.stop_cover", {}),
            Button("mdi:arrow-down", "close", "cover.close_cover", {}, state == "closed"),
        ]
    if domain == "fan":
        return _fan_buttons(on, attributes, slider)
    if domain == "climate":
        target = _number(attributes.get("temperature"))
        step = _number(attributes.get("target_temp_step")) or 0.5
        result = []
        if target is not None:
            result += [
                Button("mdi:minus", "colder", "climate.set_temperature", {"temperature": round(target - step, 1)}),
                Button("mdi:plus", "warmer", "climate.set_temperature", {"temperature": round(target + step, 1)}),
            ]
        for mode in climate_modes(attributes):
            result.append(Button(HVAC_ICONS[mode], mode, "climate.set_hvac_mode", {"hvac_mode": mode}, state == mode))
        return result[:6]
    if domain == "media_player":
        return [
            Button("mdi:skip-previous", "prev", "media_player.media_previous_track", {}),
            Button("mdi:play-pause", "play", "media_player.media_play_pause", {}, state == "playing"),
            Button("mdi:skip-next", "next", "media_player.media_next_track", {}),
            Button("mdi:volume-minus", "quieter", "media_player.volume_down", {}),
            Button("mdi:volume-plus", "louder", "media_player.volume_up", {}),
            Button(
                "mdi:volume-off",
                "mute",
                "media_player.volume_mute",
                {"is_volume_muted": not attributes.get("is_volume_muted")},
                bool(attributes.get("is_volume_muted")),
            ),
        ]
    if domain == "lock":
        return [
            Button("mdi:lock", "lock", "lock.lock", {}, state == "locked"),
            Button("mdi:lock-open-variant", "unlock", "lock.unlock", {}, state == "unlocked"),
        ]
    if domain == "select":
        options = [str(option) for option in attributes.get("options") or []]
        choices = _choices(options, state, "select.select_option", "option")
        # shortcut: options past the sixth are only reached with "next", until the firmware has a page with a list.
        return (
            choices if len(choices) <= 6 else [*choices[:5], Button("mdi:skip-next", "next", "select.select_next", {})]
        )
    if domain in TOGGLE_DOMAINS:
        return [Button("mdi:power", "power", f"{domain}.toggle", {}, on)]
    return []


def drawn_tap(name: str, _attributes: Mapping[str, Any]) -> dict[str, Any] | None:
    """The panel's ``detail`` event for a part of the drawn page; None: it does nothing."""
    match = re.fullmatch(r"d(\d)[il]", name)
    return {"action": "short", "index": int(match[1])} if match else None


def button_at(items: list[Button], index: Any) -> Button | None:
    """The button with number ``index`` (from 1) of a tap on the details page."""
    try:
        number = int(index)
    except (TypeError, ValueError):
        return None
    return items[number - 1] if 1 <= number <= len(items) else None


def info(domain: str, attributes: Mapping[str, Any], language: str, unit: str, slider: bool = False) -> str:
    """One line with the most useful attribute of the entity; ``slider``: the panel shows a lamp's brightness there."""
    if domain == "light" and not slider and (brightness := _number(attributes.get("brightness"))) is not None:
        return f"{round(brightness / 2.55)} %"
    if domain == "cover" and (position := _number(attributes.get("current_position"))) is not None:
        return f"{_label('position', language)} {round(position)} %"
    if domain == "fan":
        speed = _number(attributes.get("percentage"))
        shown = f"{_label('speed', language)} {round(speed)} %" if speed is not None else ""
        return " · ".join(part for part in (shown, str(attributes.get("preset_mode") or "")) if part)
    if domain == "climate" and (target := _number(attributes.get("temperature"))) is not None:
        current = _number(attributes.get("current_temperature"))
        now = f"{current:.1f} {unit} -> " if current is not None else ""
        return f"{now}{_label('target', language)} {target:.1f} {unit}"
    if domain == "media_player" and attributes.get("media_title"):
        artist = attributes.get("media_artist")
        return f"{artist} - {attributes['media_title']}" if artist else str(attributes["media_title"])
    return ""


def show_calls(
    key: str, title: str, icon: str, color: int, state_text: str, info_text: str, items: list[Button], language: str
) -> list[tuple[str, dict[str, Any]]]:
    """details_show, then one details_button per button."""
    calls: list[tuple[str, dict[str, Any]]] = [
        (
            "details_show",
            {"key": key, "title": title, "icon": icon, "color": color, "state": state_text, "info": info_text},
        )
    ]
    for index, item in enumerate(items[:MAX_BUTTONS], start=1):
        label = item.label if item.own_text else _label(item.label, language)
        calls.append(
            (
                "details_button",
                {"key": key, "index": index, "icon": icon_char(item.icon), "label": label, "active": item.active},
            )
        )
    return calls


def update_calls(
    key: str, icon: str, color: int, state_text: str, info_text: str, items: list[Button], language: str
) -> list[tuple[str, dict[str, Any]]]:
    """details_update and the buttons again (their active state may change)."""
    return [
        ("details_update", {"key": key, "icon": icon, "color": color, "state": state_text, "info": info_text}),
        *show_calls(key, "", icon, color, state_text, info_text, items, language)[1:],
    ]

"""The alarm page and the arming countdown of the NSPanel custom firmware (firmware ADR 0034).

The panel shows the alarm's state and up to 4 mode buttons and sends the chosen mode with the code typed; Home
Assistant checks the code. While the alarm is arming (or pending after a trigger), the panel counts down by itself.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .panel_hardware import Call
from .settings import is_entity

CONF_ALARM = "custom_alarm_entity"
CONF_BUTTON = "custom_alarm_button"  # the button on home that opens the alarm page
CONF_BUTTON_NAME = "custom_alarm_button_name"
CONF_EXIT_S = "custom_alarm_exit_s"  # seconds of the countdown while arming
CONF_ENTRY_S = "custom_alarm_entry_s"  # seconds of the countdown while pending (after a trigger)
CONF_NIGHT_ALARM = "custom_night_alarm"  # dim while the alarm is armed home or night
CONF_NO_WAKE_ALARM = "custom_no_wake_alarm"  # and no wake on motion while it is
DEFAULT_DELAY_S = 30
BUTTON_ACTION = "alarm_button"  # came with the bar of all modes on the alarm page (firmware 0.13.22)
MODES = 4

# alarm_control_panel supported features
FEATURE_HOME = 1
FEATURE_AWAY = 2
FEATURE_NIGHT = 4
FEATURE_VACATION = 32
FEATURE_BYPASS = 16
UNKNOWN = ("unavailable", "unknown")

STATES = {
    "en": {
        "disarmed": "Disarmed",
        "armed_home": "Armed home",
        "armed_away": "Armed away",
        "armed_night": "Armed night",
        "armed_vacation": "Armed vacation",
        "armed_custom_bypass": "Armed",
        "arming": "Arming",
        "pending": "Pending",
        "triggered": "Triggered",
        "disarming": "Disarming",
        "unavailable": "Unavailable",
    },
    "nl": {
        "disarmed": "Uitgeschakeld",
        "armed_home": "Thuis",
        "armed_away": "Afwezig",
        "armed_night": "Nacht",
        "armed_vacation": "Vakantie",
        "armed_custom_bypass": "Ingeschakeld",
        "arming": "Inschakelen",
        "pending": "Wacht",
        "triggered": "Alarm!",
        "disarming": "Uitschakelen",
        "unavailable": "Niet beschikbaar",
    },
}
MODE_LABELS = {
    "en": {
        "arm_home": "Home",
        "arm_away": "Away",
        "arm_night": "Night",
        "arm_vacation": "Vacation",
        "arm_custom_bypass": "Bypass",
        "disarm": "Disarm",
    },
    "nl": {
        "arm_home": "Thuis",
        "arm_away": "Afwezig",
        "arm_night": "Nacht",
        "arm_vacation": "Vakantie",
        "arm_custom_bypass": "Bypass",
        "disarm": "Uit",
    },
}
COUNTDOWN = {
    "en": {"arming": ("Arming", "The alarm turns on"), "pending": ("Alarm", "Enter the code to disarm")},
    "nl": {
        "arming": ("Inschakelen", "Het alarm gaat aan"),
        "pending": ("Alarm", "Voer de code in om uit te schakelen"),
    },
}
# The line under the state (alarm_info): what the code does, and why a mode was refused
TEXTS = {
    "en": {
        "code": "Code to disarm",
        "wrong_code": "Wrong code",
        "no_code": "Enter the code first",
        "refused": "That did not work",
    },
    "nl": {
        "code": "Code om uit te schakelen",
        "wrong_code": "Verkeerde code",
        "no_code": "Voer eerst de code in",
        "refused": "Dat is niet gelukt",
    },
}
# RGB565 colours of the state
GREEN = 0x07E8
AMBER = 0xF520
RED = 0xF8A2
GREY = 0x8410


def alarm_entity(settings: Mapping[str, Any]) -> str:
    entity = settings.get(CONF_ALARM)
    return str(entity) if is_entity(entity) and str(entity).startswith("alarm_control_panel.") else ""


def dims(settings: Mapping[str, Any], get_state: Callable[[str], str | None]) -> bool | None:
    """Whether the alarm dims the screen now, whatever the time; None while its state is not known."""
    return _armed_inside(settings, CONF_NIGHT_ALARM, get_state)


def stays_dark(settings: Mapping[str, Any], get_state: Callable[[str], str | None]) -> bool | None:
    """Whether motion leaves the screen off now; None while the alarm's state is not known."""
    return _armed_inside(settings, CONF_NO_WAKE_ALARM, get_state)


def _armed_inside(settings: Mapping[str, Any], option: str, get_state: Callable[[str], str | None]) -> bool | None:
    entity = alarm_entity(settings) if settings.get(option) else ""
    if not entity:
        return False
    state = get_state(entity)
    return None if state in (None, "unavailable", "unknown") else state in ("armed_home", "armed_night")


def _language(language: str) -> str:
    return language if language in STATES else "en"


def code_required(state: str, attributes: Mapping[str, Any]) -> bool:
    """Whether the panel shows its keypad: the alarm has a code, and wants it for what can be done now."""
    if state in UNKNOWN or attributes.get("code_format") is None:
        return False
    return state != "disarmed" or attributes.get("code_arm_required") is not False


def modes(state: str, features: int, bar: bool = False) -> list[str]:
    """The mode keys for the buttons: disarm while armed or busy, else the arm modes the alarm supports.

    ``bar``: the panel shows all modes next to each other and lights the current one, so it always gets them all.
    """
    if state in UNKNOWN:
        return []
    if state != "disarmed" and not bar:
        return ["disarm"]
    found = [
        key
        for key, flag in (
            ("arm_away", FEATURE_AWAY),
            ("arm_home", FEATURE_HOME),
            ("arm_night", FEATURE_NIGHT),
            ("arm_vacation", FEATURE_VACATION),
            ("arm_custom_bypass", FEATURE_BYPASS),
        )
        if features & flag
    ]
    return ["disarm", *found][:MODES] if bar else found[:MODES]


def color(state: str) -> int:
    if state == "disarmed":
        return GREEN
    if state in ("triggered",):
        return RED
    if state in ("arming", "pending", "disarming"):
        return AMBER
    if state.startswith("armed"):
        return RED
    return GREY


def alarm_call(title: str, state: str | None, attributes: Mapping[str, Any], language: str, bar: bool = False) -> Call:
    """The alarm page for the alarm's state now; ``bar`` as for modes()."""
    lang = _language(language)
    value = state or "unavailable"
    features = int(attributes.get("supported_features") or 0)
    keys = modes(value, features, bar)
    data: dict[str, Any] = {
        "title": title,
        "state": STATES[lang].get(value, value),
        "color": color(value),
        "code_required": code_required(value, attributes),
    }
    for index in range(1, MODES + 1):
        key = keys[index - 1] if index <= len(keys) else ""
        data[f"mode{index}"] = MODE_LABELS[lang].get(key, "") if key else ""
        data[f"key{index}"] = key
    return ("alarm", data)


def button_call(settings: Mapping[str, Any]) -> Call:
    """The button on home that opens the alarm page; the panel gives it the icon and the colour of the alarm."""
    label = str(settings.get(CONF_BUTTON_NAME) or "").strip() or "Alarm"
    enabled = bool(settings.get(CONF_BUTTON) and alarm_entity(settings))
    return (BUTTON_ACTION, {"enabled": enabled, "icon": "", "color": -1, "label": label})


def info_call(
    state: str | None, attributes: Mapping[str, Any], icon: str, language: str, error: str = "", bar: bool = False
) -> Call:
    """More for the alarm page (firmware ADR 0053), after every alarm_call. ``error`` is a key of TEXTS.

    With the ``bar`` the keypad opens when a mode is chosen, or at once for the mode in ``ok``. Without it the check key
    does the only mode there is.
    """
    value = state or "unavailable"
    now = bar and value in ("pending", "triggered")
    texts = TEXTS[_language(language)]
    busy = value != "disarmed" and code_required(value, attributes)
    active = value.replace("armed_", "arm_", 1) if value.startswith("armed_") else ""
    if bar and value == "disarmed":
        active = "disarm"
    return (
        "alarm_info",
        {
            "icon": icon,
            "info": texts["code"] if busy and (now or not bar) else "",
            "active": active,
            "ok": "disarm" if now else "",
            "error": texts.get(error, ""),
        },
    )


def reached(mode: str, state: str | None) -> bool:
    """Whether the alarm did what was asked: some alarms ignore a wrong code without saying so."""
    if mode == "disarm":
        return state in ("disarmed", "disarming")
    return state in (mode.replace("arm_", "armed_", 1), "arming", "pending")


def seconds_left(call: Call, passed: float) -> Call | None:
    """A countdown that began ``passed`` seconds ago; None when there is none or it is over."""
    action, data = call
    left = round(data.get("seconds", 0) - passed)
    return (action, {**data, "seconds": left}) if left > 0 else None


def countdown_call(state: str | None, settings: Mapping[str, Any], language: str) -> Call:
    """The countdown while arming or pending, the cancel once the alarm left those states."""
    lang = _language(language)
    if state in ("arming", "pending"):
        key = CONF_EXIT_S if state == "arming" else CONF_ENTRY_S
        title, message = COUNTDOWN[lang][state]
        seconds = int(settings.get(key, DEFAULT_DELAY_S) or DEFAULT_DELAY_S)
        return ("countdown", {"title": title, "seconds": seconds, "message": message})
    return ("countdown_cancel", {})


def service(mode: str) -> str | None:
    """The alarm_control_panel service of a mode key from the panel."""
    if mode in ("disarm", "arm_home", "arm_away", "arm_night", "arm_vacation", "arm_custom_bypass"):
        return f"alarm_{mode}"
    return None

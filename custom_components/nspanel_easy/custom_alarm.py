"""The alarm page and the arming countdown of the NSPanel custom firmware (firmware ADR 0034).

The panel shows the alarm's state and up to 4 mode buttons and sends the chosen mode with the code typed; Home
Assistant checks the code. While the alarm is arming (or pending after a trigger), the panel counts down by itself.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from .hardware import Call
from .settings import is_entity

CONF_ALARM = "custom_alarm_entity"
CONF_EXIT_S = "custom_alarm_exit_s"  # seconds of the countdown while arming
CONF_ENTRY_S = "custom_alarm_entry_s"  # seconds of the countdown while pending (after a trigger)
CONF_NIGHT_ALARM = "custom_night_alarm"  # night brightness while the alarm is armed home or night
DEFAULT_DELAY_S = 30
MODES = 4

# alarm_control_panel supported features
FEATURE_HOME = 1
FEATURE_AWAY = 2
FEATURE_NIGHT = 4
FEATURE_VACATION = 32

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
        "disarm": "Disarm",
    },
    "nl": {
        "arm_home": "Thuis",
        "arm_away": "Afwezig",
        "arm_night": "Nacht",
        "arm_vacation": "Vakantie",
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
# RGB565 colours of the state
GREEN = 0x07E8
AMBER = 0xF520
RED = 0xF8A2
GREY = 0x8410


def alarm_entity(settings: Mapping[str, Any]) -> str:
    entity = settings.get(CONF_ALARM)
    return str(entity) if is_entity(entity) and str(entity).startswith("alarm_control_panel.") else ""


def dims(settings: Mapping[str, Any], get_state: Callable[[str], str | None]) -> bool | None:
    """Whether the alarm asks for the night brightness now, whatever the time; None while its state is not known."""
    entity = alarm_entity(settings) if settings.get(CONF_NIGHT_ALARM) else ""
    if not entity:
        return False
    state = get_state(entity)
    return None if state in (None, "unavailable", "unknown") else state in ("armed_home", "armed_night")


def _language(language: str) -> str:
    return language if language in STATES else "en"


def modes(state: str, features: int) -> list[str]:
    """The mode keys for the buttons: disarm while armed or busy, else the arm modes the alarm supports."""
    if state not in ("disarmed", "unavailable", "unknown"):
        return ["disarm"]
    found = [
        key
        for key, flag in (
            ("arm_away", FEATURE_AWAY),
            ("arm_home", FEATURE_HOME),
            ("arm_night", FEATURE_NIGHT),
            ("arm_vacation", FEATURE_VACATION),
        )
        if features & flag
    ]
    return found[:MODES]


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


def alarm_call(title: str, state: str | None, attributes: Mapping[str, Any], language: str) -> Call:
    """The alarm page for the alarm's state now."""
    lang = _language(language)
    value = state or "unavailable"
    features = int(attributes.get("supported_features") or 0)
    keys = modes(value, features)
    data: dict[str, Any] = {
        "title": title,
        "state": STATES[lang].get(value, value),
        "color": color(value),
        "code_required": attributes.get("code_format") is not None,
    }
    for index in range(1, MODES + 1):
        key = keys[index - 1] if index <= len(keys) else ""
        data[f"mode{index}"] = MODE_LABELS[lang].get(key, "") if key else ""
        data[f"key{index}"] = key
    return ("alarm", data)


def countdown_call(state: str | None, settings: Mapping[str, Any], language: str) -> Call | None:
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
    if mode in ("disarm", "arm_home", "arm_away", "arm_night", "arm_vacation"):
        return f"alarm_{mode}"
    return None

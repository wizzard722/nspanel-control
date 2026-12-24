"""RoomControl alarm clocks on panels with the custom firmware (firmware plan, phase 4).

RoomControl (github.com/wizzard722/RoomControl) has per alarm clock a switch (on/off, attribute ``ringing``) and a
"stop" button, both found by their unique IDs. A slot on the switch turns the clock on and off as any switch; a long
press on it while it rings stops it. When a clock in the panel's room starts ringing, the panel shows a message with
a Stop button.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

PLATFORM = "roomcontrol"
PREFIX = "roomcontrol_clock_"
SWITCH_SUFFIX = "_enabled"
STOP_SUFFIX = "_stop"
MESSAGE_PREFIX = "roomcontrol_clock:"  # id of the ringing message; the switch's entity id follows
LABELS = {"en": ("Alarm clock", "Stop"), "nl": ("Wekker", "Stoppen")}


def is_clock(hass: HomeAssistant, entity_id: str) -> bool:
    entry = er.async_get(hass).async_get(entity_id)
    return bool(
        entry
        and entry.platform == PLATFORM
        and entry.unique_id.startswith(PREFIX)
        and entry.unique_id.endswith(SWITCH_SUFFIX)
    )


def stop_button(hass: HomeAssistant, clock: str) -> str | None:
    """The stop button of an alarm clock switch."""
    registry = er.async_get(hass)
    entry = registry.async_get(clock)
    if entry is None or not is_clock(hass, clock):
        return None
    unique_id = entry.unique_id[: -len(SWITCH_SUFFIX)] + STOP_SUFFIX
    return registry.async_get_entity_id("button", PLATFORM, unique_id)


def room_clocks(hass: HomeAssistant, area_id: str | None) -> list[str]:
    """The alarm clock switches of a room. The room is in the unique ID (its area ID, then the ID of the clock): the
    device of the room has no area when a sensor of RoomControl was there before its light."""
    if not area_id:
        return []
    return sorted(
        entry.entity_id
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "switch"
        and is_clock(hass, entry.entity_id)
        and entry.unique_id[len(PREFIX) : -len(SWITCH_SUFFIX)].rpartition("_")[0] == area_id
    )


def is_ringing(hass: HomeAssistant, clock: str) -> bool:
    state = hass.states.get(clock)
    return bool(state and state.attributes.get("ringing"))


def message(name: str, clock: str, language: str) -> dict[str, object]:
    title, action = LABELS.get(language, LABELS["en"])
    return {
        "title": title,
        "message": name,
        "level": "warning",
        "priority": 60,
        "timeout_s": 900,
        "beep": False,  # the alarm clock makes its own sound
        "action": action,
        "notify_id": MESSAGE_PREFIX + clock,
    }

"""RoomControl's alarm clocks on the panel: see, change and add them (ADR 0036, firmware ADR 0045).

RoomControl keeps the clocks. The panel sets the time, the days, once and on by itself; light, music and curtains are
rows of text made here. A tap on a row changes the draft, which is only saved with the clock.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from .custom_firmware import Call

CONF_WAKEUPS = "custom_wakeups"  # alarm clocks page in the page ring (firmware 0.13.0)
GET_ACTION = "get_alarm_clocks"  # of RoomControl
SAVE_ACTION = "save_alarm_clock"
SECTIONS = ("light", "music", "covers")  # the buttons of a clock on the panel; bit 1, 2 and 4 of `options`
MAX_CLOCKS = 9
ROWS = 6
MAX_SNOOZES = 10
MAX_SNOOZE_MINUTES = 60

TEXTS = {
    "en": {
        "days": ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"),
        "every_day": "Every day",
        "working_days": "Working days",
        "weekend": "Weekend",
        "once": "Once",
        "clock": "Alarm clock",
        "light": "Light",
        "music": "Music",
        "covers": "Curtains",
        "on": "On",
        "off": "Off",
        "snooze": "Step by step",
        "snoozes": "Extra steps",
        "snooze_minutes": "Time per step",
        "player": "Player",
        "media": "Plays",
        "volume": "Volume",
        "volume_start": "Volume at first",
        "volume_end": "Volume at last",
        "covers_open": "Open curtains",
        "more": "More",
        "failed": "Not saved. RoomControl did not accept the change.",
    },
    "nl": {
        "days": ("ma", "di", "wo", "do", "vr", "za", "zo"),
        "every_day": "Elke dag",
        "working_days": "Werkdagen",
        "weekend": "Weekend",
        "once": "Eenmalig",
        "clock": "Wekker",
        "light": "Licht",
        "music": "Muziek",
        "covers": "Gordijnen",
        "on": "Aan",
        "off": "Uit",
        "snooze": "Stapsgewijs",
        "snoozes": "Extra stappen",
        "snooze_minutes": "Tijd per stap",
        "player": "Speler",
        "media": "Speelt",
        "volume": "Volume",
        "volume_start": "Volume begin",
        "volume_end": "Volume eind",
        "covers_open": "Gordijnen openen",
        "more": "Meer",
        "failed": "Niet opgeslagen. RoomControl nam de wijziging niet over.",
    },
}


def _texts(language: str) -> Mapping[str, Any]:
    return TEXTS.get(language, TEXTS["en"])


@dataclass
class Draft:
    """The clock that is open on the panel, with the changes to its light, music and curtains."""

    clock_id: str  # "" = a new clock
    clock: dict[str, Any]
    room: Mapping[str, Any]  # the answer of get_alarm_clocks
    section: str = ""
    part: int = 0  # the rows shown, when there are more than fit
    changes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Row:
    label: str
    value: str
    change: Callable[[int], dict[str, Any]]  # 1 = the next value, -1 = the one before
    active: bool = False


def draft(room: Mapping[str, Any], clock_id: str) -> Draft | None:
    """The start of the changes to a clock of the room, or to a new one ("")."""
    if not clock_id:
        return Draft("", dict(room.get("defaults") or {}), room)
    clock = next((c for c in room["clocks"] if c.get("id") == clock_id), None)
    return Draft(clock_id, dict(clock), room) if clock else None


# ----- the list -----


def info(clock: Mapping[str, Any], language: str) -> str:
    """The line under the name: when it repeats."""
    t = _texts(language)
    days = sorted(clock.get("days") or [])
    if clock.get("once") or not days:
        return str(t["once"])
    known = {tuple(range(7)): "every_day", (0, 1, 2, 3, 4): "working_days", (5, 6): "weekend"}
    if key := known.get(tuple(days)):
        return str(t[key])
    return ", ".join(t["days"][day] for day in days)


def list_calls(room: Mapping[str, Any] | None, language: str) -> list[Call]:
    """The alarm clocks page; without a room it is out of the page ring."""
    if room is None:
        return [("wakeups", {"enabled": False, "count": 0, "options": 0})]
    clocks = room["clocks"][:MAX_CLOCKS]
    has = (room.get("bundles"), room.get("players") and room.get("media"), room.get("covers"))
    options = sum(1 << bit for bit, found in enumerate(has) if found)
    return [
        ("wakeups", {"enabled": True, "count": len(clocks), "options": options}),
        *(
            (
                "wakeup",
                {
                    "index": index,
                    "clock_id": str(clock["id"]),
                    "clock_time": str(clock.get("time") or ""),
                    "days": "".join(str(day) for day in sorted(clock.get("days") or [])),
                    "once": bool(clock.get("once")),
                    "enabled": bool(clock.get("enabled", True)),
                    "name": str(clock.get("name") or "").strip() or str(_texts(language)["clock"]),
                    "info": info(clock, language),
                },
            )
            for index, clock in enumerate(clocks, 1)
        ),
    ]


# ----- light, music and curtains -----


def _turn(value: int, step: int, low: int, high: int, size: int = 1) -> int:
    """The next or previous multiple of `size`. Past the highest it starts over; it never jumps to the highest, as that
    can be a loud volume."""
    new = (value // size + 1) * size if step > 0 else (-(-value // size) - 1) * size
    return low if new > high else max(low, new)


def _next(ids: list[str], now: str, step: int) -> str:
    if now not in ids:
        return ids[0]
    return ids[(ids.index(now) + step) % len(ids)]


def _music_on(clock: Mapping[str, Any]) -> bool:
    """As in RoomControl: a clock without the switch plays when it has something to play."""
    if (music := clock.get("music")) is not None:
        return bool(music)
    return bool(clock.get("media_player") and (clock.get("media") or {}).get("media_content_id"))


def _light_rows(clock: Mapping[str, Any], room: Mapping[str, Any], t: Mapping[str, Any]) -> list[Row]:
    bundles = {str(b["id"]): str(b["name"]) for b in room.get("bundles") or []}
    if not bundles:
        return []
    # A bundle that was removed from the room stays in the clock, and RoomControl refuses to save it.
    chosen = [b for b in clock.get("bundles") or [] if b in bundles]

    def bundle(key: str) -> Row:
        on = key in chosen
        new = [b for b in chosen if b != key] if on else [*chosen, key]
        return Row(bundles[key], t["on" if on else "off"], lambda _step: {"bundles": new}, on)

    snooze = bool(clock.get("snooze"))
    rows = [bundle(key) for key in bundles]
    rows.append(Row(t["snooze"], t["on" if snooze else "off"], lambda _step: {"snooze": not snooze}, snooze))
    if snooze:
        snoozes, minutes = int(clock.get("snoozes", 3)), int(clock.get("snooze_minutes", 5))
        rows += [
            Row(t["snoozes"], str(snoozes), lambda step: {"snoozes": _turn(snoozes, step, 1, MAX_SNOOZES)}),
            Row(
                t["snooze_minutes"],
                f"{minutes} min",
                lambda step: {"snooze_minutes": _turn(minutes, step, 1, MAX_SNOOZE_MINUTES)},
            ),
        ]
    return rows


def _music_rows(clock: Mapping[str, Any], room: Mapping[str, Any], t: Mapping[str, Any]) -> list[Row]:
    players = {str(p["entity_id"]): str(p["name"]) for p in room.get("players") or []}
    media = {str(m["media_content_id"]): m for m in room.get("media") or []}
    if not players or not media:
        return []
    on = _music_on(clock)
    player = str(clock.get("media_player") or "")
    playing = str((clock.get("media") or {}).get("media_content_id") or "")

    def play(key: str) -> dict[str, Any]:
        return {"media": dict(media[key])}  # with its title, which RoomControl keeps

    def switch(_step: int) -> dict[str, Any]:
        """Music needs a player and something to play."""
        if on:
            return {"music": False}
        return {
            "music": True,
            **({} if player else {"media_player": next(iter(players))}),
            **({} if playing else play(next(iter(media)))),
        }

    def volume(key: str, label: str, default: int) -> Row:
        value = int(clock.get(key, default))
        return Row(t[label], f"{value}%", lambda step: {key: _turn(value, step, 5, 100, 5)})

    rows = [Row(t["music"], t["on" if on else "off"], switch, on)]
    if not on:
        return rows
    title = str(media[playing].get("title") or playing) if playing in media else playing.rsplit("/", 1)[-1]
    # shortcut: a tap takes the next one; make it a list to pick from when rooms get more than about 12 of them
    rows += [
        Row(t["player"], players.get(player, player), lambda s: {"media_player": _next(list(players), player, s)}),
        Row(t["media"], title, lambda s: play(_next(list(media), playing, s))),
    ]
    if clock.get("snooze"):
        rows += [volume("volume_start", "volume_start", 10), volume("volume_end", "volume_end", 35)]
    else:  # RoomControl then starts at the last volume
        rows.append(volume("volume_end", "volume", 35))
    return rows


def _cover_rows(clock: Mapping[str, Any], room: Mapping[str, Any], t: Mapping[str, Any]) -> list[Row]:
    on = bool(clock.get("covers_open"))
    row = Row(t["covers_open"], t["on" if on else "off"], lambda _step: {"covers_open": not on}, on)
    return [row] if room.get("covers") else []


def _shown(d: Draft, language: str) -> list[Row]:
    """The rows on the panel. When they don't fit, the last one goes to the next ones."""
    t = _texts(language)
    make = {"light": _light_rows, "music": _music_rows, "covers": _cover_rows}.get(d.section)
    rows = make(d.clock, d.room, t) if make else []
    if len(rows) <= ROWS:
        return rows
    size = ROWS - 1
    parts = -(-len(rows) // size)
    d.part %= parts  # rows can go away, and "more" on the last ones starts over

    def more(step: int) -> dict[str, Any]:
        d.part += step
        return {}

    return [*rows[d.part * size :][:size], Row(t["more"], f"{d.part + 1}/{parts}", more)]


def change(d: Draft, index: int, step: int, language: str) -> None:
    """A tap on row `index` (from 1)."""
    rows = _shown(d, language)
    if 1 <= index <= len(rows):
        new = rows[index - 1].change(step)
        d.clock.update(new)
        d.changes.update(new)


def options_call(d: Draft, language: str) -> Call | None:
    """The rows of the open section; nothing when the room has none for it."""
    rows = _shown(d, language)
    if not rows:
        return None
    data: dict[str, Any] = {"title": str(_texts(language)[d.section])}
    for number in range(1, ROWS + 1):
        row = rows[number - 1] if number <= len(rows) else None
        data[f"label{number}"] = row.label if row else ""
        data[f"value{number}"] = row.value if row else ""
    data["active"] = sum(1 << bit for bit, row in enumerate(rows) if row.active)
    return ("wakeup_options", data)


def save_data(data: Mapping[str, Any], d: Draft | None) -> dict[str, Any]:
    """The fields to save from the panel's event: only what the panel knows and what was changed on it."""
    clock_id = str(data.get("clock_id") or "")
    return {
        **({"clock_id": clock_id} if clock_id else {}),
        "time": str(data.get("clock_time") or ""),
        "days": [int(day) for day in str(data.get("days") or "") if day.isdecimal()],
        "once": is_true(data.get("once")),
        "enabled": is_true(data.get("enabled")),
        **(d.changes if d and d.clock_id == clock_id else {}),
    }


def is_true(value: Any) -> bool:
    """ESPHome sends the fields of an event as text."""
    return str(value).lower() == "true"


def failed_message(language: str) -> dict[str, Any]:
    t = _texts(language)
    return {
        "title": t["clock"],
        "message": t["failed"],
        "timeout_s": 15,
        "level": "warning",
        "notify_id": "wakeup_failed",
        "beep": False,
        "priority": 60,
        "action": "",
    }

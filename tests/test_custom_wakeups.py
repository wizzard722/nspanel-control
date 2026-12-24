"""Tests of RoomControl's alarm clocks page on custom firmware panels (ADR 0036)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import custom_wakeups as cw
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .conftest import PREFIX
from .test_custom_firmware import _event, _setup
from .test_custom_preview import layout  # noqa: F401

CLOCK = "switch.wekker_ochtend"
MEDIA = [{"media_content_id": f"lib/{n}", "media_content_type": "playlist", "title": f"List {n}"} for n in (1, 2)]


def _room(**extra: Any) -> dict[str, Any]:
    return {
        "clocks": [
            {
                "id": "w1",
                "name": "Work",
                "time": "06:45",
                "days": [0, 1, 2, 3, 4],
                "enabled": True,
                "bundles": ["b1", "gone"],
                "persons": ["person.paul"],
            },
            {"id": "w2", "time": "09:00", "days": [], "once": True, "enabled": False},
        ],
        "defaults": {
            "name": "",
            "time": "07:00",
            "days": [0],
            "enabled": True,
            "bundles": ["b1", "b2"],
            "music": False,
        },
        "bundles": [{"id": "b1", "name": "Bed"}, {"id": "b2", "name": "Ceiling"}],
        "covers": True,
        "players": [{"entity_id": "media_player.a", "name": "Speaker"}, {"entity_id": "media_player.b", "name": "TV"}],
        "media": MEDIA,
        **extra,
    }


# ----- pure functions ------------------------------------------------------


@pytest.mark.parametrize(
    ("clock", "language", "text"),
    [
        ({"days": [0, 1, 2, 3, 4, 5, 6]}, "nl", "Elke dag"),
        ({"days": [4, 3, 2, 1, 0]}, "nl", "Werkdagen"),
        ({"days": [5, 6]}, "en", "Weekend"),
        ({"days": [2, 0]}, "nl", "ma, wo"),
        ({"days": [2, 0], "once": True}, "nl", "Eenmalig"),
        ({}, "de", "Once"),
    ],
)
def test_info(clock: dict[str, Any], language: str, text: str) -> None:
    assert cw.info(clock, language) == text


def test_list_calls() -> None:
    assert cw.list_calls(None, "en") == [("wakeups", {"enabled": False, "count": 0, "options": 0})]
    calls = cw.list_calls(_room(), "nl")
    assert calls[0] == ("wakeups", {"enabled": True, "count": 2, "options": 7})
    assert calls[1][1] == {
        "index": 1,
        "clock_id": "w1",
        "clock_time": "06:45",
        "days": "01234",
        "once": False,
        "enabled": True,
        "name": "Work",
        "info": "Werkdagen",
    }
    assert calls[2][1]["name"] == "Wekker"
    many = _room(clocks=[{"id": str(n)} for n in range(12)], bundles=[], media=[], covers=False)
    calls = cw.list_calls(many, "nl")
    assert calls[0][1] == {"enabled": True, "count": 9, "options": 0}
    assert len(calls) == 10


def test_turn() -> None:
    assert cw._turn(35, 1, 5, 100, 5) == 40
    assert cw._turn(12, 1, 5, 100, 5) == 15
    assert cw._turn(12, -1, 5, 100, 5) == 10
    assert cw._turn(100, 1, 5, 100, 5) == 5
    assert cw._turn(5, -1, 5, 100, 5) == 5  # never from quiet to the loudest


def _open(section: str, clock_id: str = "w1", **extra: Any) -> cw.Draft:
    d = cw.draft(_room(**extra), clock_id)
    assert d is not None
    d.section = section
    return d


def _rows(d: cw.Draft) -> list[tuple[str, str]]:
    call = cw.options_call(d, "en")
    assert call is not None
    data = call[1]
    return [(data[f"label{n}"], data[f"value{n}"]) for n in range(1, 7) if data[f"label{n}"]]


def test_light_rows() -> None:
    assert cw.draft(_room(), "unknown") is None
    d = _open("light")
    assert _rows(d) == [("Bed", "On"), ("Ceiling", "Off"), ("Step by step", "Off")]
    cw.change(d, 2, 1, "en")
    cw.change(d, 3, 1, "en")
    call = cw.options_call(d, "en")
    assert call is not None and call[1]["active"] == 0b111
    assert _rows(d)[3:] == [("Extra steps", "3"), ("Time per step", "5 min")]
    cw.change(d, 4, 1, "en")
    cw.change(d, 5, -1, "en")
    cw.change(d, 6, 1, "en")  # an empty row
    # The bundle that no longer exists is not sent: RoomControl refuses it
    assert d.changes == {"bundles": ["b1", "b2"], "snooze": True, "snoozes": 4, "snooze_minutes": 4}
    cw.change(d, 1, 1, "en")
    assert d.changes["bundles"] == ["b2"]


def test_more_rows_than_fit() -> None:
    d = _open("light", bundles=[{"id": f"b{n}", "name": f"Lamp {n}"} for n in range(1, 8)])
    assert _rows(d)[4:] == [("Lamp 5", "Off"), ("More", "1/2")]
    cw.change(d, 6, 1, "en")
    assert _rows(d) == [("Lamp 6", "Off"), ("Lamp 7", "Off"), ("Step by step", "Off"), ("More", "2/2")]
    cw.change(d, 1, 1, "en")
    assert d.changes == {"bundles": ["b1", "b6"]}
    cw.change(d, 4, 1, "en")
    assert _rows(d)[-1] == ("More", "1/2")
    cw.change(d, 6, -1, "en")
    assert _rows(d)[-1] == ("More", "2/2")


def test_music_rows() -> None:
    d = _open("music")
    assert _rows(d) == [("Music", "Off")]
    cw.change(d, 1, 1, "en")  # music needs a player and something to play
    assert d.changes == {"music": True, "media_player": "media_player.a", "media": MEDIA[0]}
    assert _rows(d) == [("Music", "On"), ("Player", "Speaker"), ("Plays", "List 1"), ("Volume", "35%")]
    cw.change(d, 2, 1, "en")
    cw.change(d, 3, -1, "en")
    cw.change(d, 4, 1, "en")
    assert d.changes == {"music": True, "media_player": "media_player.b", "media": MEDIA[1], "volume_end": 40}
    d.clock["snooze"] = True
    assert _rows(d)[3:] == [("Volume at first", "10%"), ("Volume at last", "40%")]
    cw.change(d, 1, 1, "en")
    assert d.changes["music"] is False

    # A clock from before the switch, with a player and music the room no longer offers
    old = {"id": "w1", "media_player": "media_player.x", "media": {"media_content_id": "radio/one"}}
    d = _open("music", clocks=[old])
    assert _rows(d)[:3] == [("Music", "On"), ("Player", "media_player.x"), ("Plays", "one")]
    cw.change(d, 2, 1, "en")
    assert d.changes == {"media_player": "media_player.a"}


def test_covers_and_missing_parts() -> None:
    d = _open("covers", "")
    cw.change(d, 1, 1, "en")
    assert _rows(d) == [("Open curtains", "On")]
    assert cw.save_data(
        {"clock_id": "", "clock_time": "07:10", "days": "06", "once": "false", "enabled": "true"}, d
    ) == {
        "time": "07:10",
        "days": [0, 6],
        "once": False,
        "enabled": True,
        "covers_open": True,
    }
    for section in ("", *cw.SECTIONS):
        d = _open(section, bundles=[], players=[], covers=False)
        assert cw.options_call(d, "en") is None


# ----- on a panel ----------------------------------------------------------


@pytest.fixture
def panel(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dict[str, list[ServiceCall]]:
    """The panel's actions, in a room that RoomControl knows."""
    area = ar.async_get(hass).async_create("Bedroom")
    dr.async_get(hass).async_update_device(
        panel_device.id, model="nspanel-custom-firmware", sw_version="0.13.0", area_id=area.id
    )
    actions = ("wakeups", "wakeup", "wakeup_options", "notify", "config_done")
    return {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in actions}


class RoomControl:
    """The two actions of RoomControl."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.room = _room()
        self.error = ""
        self.saved: list[dict[str, Any]] = []
        self.asked: list[str] = []
        hass.services.async_register("roomcontrol", cw.SAVE_ACTION, self._save)
        hass.services.async_register("roomcontrol", cw.GET_ACTION, self._get, supports_response=SupportsResponse.ONLY)

    async def _get(self, call: ServiceCall) -> dict[str, Any]:
        self.asked.append(call.data["area_id"])
        if self.error:
            raise ServiceValidationError(self.error)
        return self.room

    async def _save(self, call: ServiceCall) -> None:
        if self.error:
            raise ServiceValidationError(self.error)
        self.saved.append(dict(call.data))


async def _start(hass: HomeAssistant, entry: MockConfigEntry, on: bool = True) -> Callable[..., Any]:
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_wakeups": on})
    await _setup(hass, entry)

    async def event(action: str, clock_id: str = "w1", **data: Any) -> None:
        fields = {"index": "0", "step": "0", "clock_time": "06:50", "days": "01", "once": "false", "enabled": "true"}
        _event(hass, entry.data["device_id"], type="wakeup", action=action, clock_id=clock_id, **{**fields, **data})

    return event


async def test_change_a_clock(
    hass: HomeAssistant, config_entry: MockConfigEntry, panel: Any, hass_storage_profiles: Any
) -> None:
    rc = RoomControl(hass)
    event = await _start(hass, config_entry)
    assert rc.asked == ["bedroom"]
    assert panel["wakeups"][-1].data == {"enabled": True, "count": 2, "options": 7}
    assert [c.data["clock_id"] for c in panel["wakeup"]] == ["w1", "w2"]

    # All at once, as fast taps: they are handled in order
    await event("edit")
    await event("light")
    await event("option", index="2", step="1")
    await event("option", index="x")
    await event("covers")
    await event("option", index="1", step="1")
    await event("save")
    await hass.async_block_till_done()
    assert [c.data["title"] for c in panel["wakeup_options"]] == ["Light", "Light", "Curtains", "Curtains"]
    assert rc.saved == [
        {
            "area_id": "bedroom",
            "clock_id": "w1",
            "time": "06:50",
            "days": [0, 1],
            "once": False,
            "enabled": True,
            "bundles": ["b1", "b2"],
            "covers_open": True,
        }
    ]
    assert len(panel["wakeups"]) == 2  # sent again after saving

    # Cancelled changes are gone when the clock is opened again; a new clock has no id
    await event("edit")
    await event("covers")
    await event("option", index="1", step="1")
    await event("edit")
    await event("save")
    await event("edit", "")
    await event("save", "")
    await event("enabled", enabled="false")
    await event("unknown")
    await hass.async_block_till_done()
    assert "covers_open" not in rc.saved[1]
    assert "clock_id" not in rc.saved[2]
    assert rc.saved[3] == {"area_id": "bedroom", "clock_id": "w1", "enabled": False}


async def test_refused_changes(
    hass: HomeAssistant, config_entry: MockConfigEntry, panel: Any, hass_storage_profiles: Any
) -> None:
    rc = RoomControl(hass)
    event = await _start(hass, config_entry)
    # Home Assistant restarted while the clock was open: its options still open
    await event("light")
    await hass.async_block_till_done()
    assert len(panel["wakeup_options"]) == 1

    def refuse(call: ServiceCall) -> None:
        raise ServiceValidationError("no")

    hass.services.async_register("roomcontrol", cw.SAVE_ACTION, refuse)
    for number, action in enumerate(("save", "enabled"), 1):
        await event(action)
        await hass.async_block_till_done()
        assert len(panel["notify"]) == number
        assert panel["notify"][-1].data["level"] == "warning"
        assert len(panel["wakeups"]) == 1 + number  # the panel shows the clocks as they are

    rc.error = "unknown room"
    await event("edit")
    await event("light")
    await hass.async_block_till_done()
    assert len(panel["wakeup_options"]) == 1


async def test_follows_roomcontrol(
    hass: HomeAssistant, config_entry: MockConfigEntry, panel: Any, hass_storage_profiles: Any
) -> None:
    """RoomControl starts later, and clocks change, come and go there."""

    async def settle() -> None:
        await hass.async_block_till_done(wait_background_tasks=True)

    await _start(hass, config_entry)
    assert panel["wakeups"][-1].data["enabled"] is False
    rc = RoomControl(hass)
    await settle()
    assert panel["wakeups"][-1].data["enabled"] is True

    registry = er.async_get(hass)
    registry.async_get_or_create(
        "switch", "roomcontrol", "roomcontrol_clock_bedroom_w1_enabled", suggested_object_id="wekker_ochtend"
    )
    await settle()
    sent = len(panel["wakeups"])
    hass.states.async_set(CLOCK, "on", {"time": "06:45"})
    await settle()
    assert len(panel["wakeups"]) == sent  # nothing new for the panel
    rc.room["clocks"][0]["time"] = "07:15"
    hass.states.async_set(CLOCK, "on", {"time": "07:15"})
    await settle()
    assert len(panel["wakeups"]) == sent + 1
    assert panel["wakeup"][-2].data["clock_time"] == "07:15"

    rc.room["clocks"].pop(0)
    registry.async_remove(CLOCK)
    await settle()
    assert panel["wakeups"][-1].data["count"] == 1
    rc.error = "unknown room"
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_wakeups": True, "custom_timer": True})
    await settle()
    assert panel["wakeups"][-1].data["enabled"] is False


async def test_off_by_default_and_older_firmware(
    hass: HomeAssistant, config_entry: MockConfigEntry, panel: Any, hass_storage_profiles: Any
) -> None:
    rc = RoomControl(hass)
    await _start(hass, config_entry, on=False)
    assert [c.data["enabled"] for c in panel["wakeups"]] == [False]
    hass.services.async_remove("esphome", f"{PREFIX}_wakeups")
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_wakeups": True})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert rc.asked == []
    assert not any("wakeup" in item["detail"] for item in config_entry.runtime_data.log)


async def test_switch_in_now_on_the_panel(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel: Any,
    hass_storage_profiles: Any,
    hass_ws_client: WebSocketGenerator,
    layout: None,  # noqa: F811
) -> None:
    rc = RoomControl(hass)
    rc.room["clocks"] = [{"id": f"w{n}", "time": "07:00", "days": [n]} for n in range(4)]
    await _start(hass, config_entry)
    client = await hass_ws_client(hass)

    async def ask(kind: str, **data: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": f"nspanel_easy/{kind}", **data})
        result: dict[str, Any] = (await client.receive_json())["result"]
        return result

    entry_id = config_entry.entry_id
    _event(hass, config_entry.data["device_id"], type="page", page="42")
    await hass.async_block_till_done()
    live = await ask("panel/live", entry_id=entry_id)
    assert (live["page"], live["pages"][-2:]) == ("wakeups", ["wakeups", "wakeups2"])
    assert {i["name"]: i for i in live["render"]["items"]}["w2d"]["text"] == "Tu"
    editor = await ask("preview/render", entry_id=entry_id, page="wakeups")
    assert editor["page"] == "wakeups"
    assert any(i["name"] == "w3t" for i in editor["items"])

    assert await ask("panel/tap", entry_id=entry_id, page="wakeups2", name="b_w1") == {"kind": "actions"}
    assert rc.saved == [{"area_id": "bedroom", "clock_id": "w3", "enabled": False}]
    for name in ("b_w2", "b_wnew", "w1b"):  # no clock there, and a clock can only be opened on the panel
        await ask("panel/tap", entry_id=entry_id, page="wakeups2", name=name)
    assert len(rc.saved) == 1

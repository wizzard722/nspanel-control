"""Tests of the HMI editor for the custom firmware (integration ADR 0029, firmware ADR 0038)."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import custom_layout as cl

URL = cl.LAYOUT_URL.format(ref=cl.CUSTOM_REF)


def _comp(name: str, x: int, y: int, w: int, h: int, *, touch: bool = False, font: str = "Sarasa16") -> dict[str, Any]:
    return {"name": name, "type": "text", "x": x, "y": y, "w": w, "h": h, "font": font, "touch": touch}


LAYOUT: dict[str, Any] = {
    "version": 1,
    "screen": {"w": 480, "h": 320, "usable_w": 450},
    "fonts": ["Sarasa16", "Sarasa22"],
    "editable": ["x", "y", "w", "h", "font"],
    "pages": [
        {
            "name": "home",
            "components": [
                _comp("t_time", 10, 10, 100, 40, touch=True),
                _comp("b_a", 200, 10, 50, 50, touch=True),
                _comp("t_label", 10, 100, 100, 20),
            ],
        },
        {"name": "grid", "components": [_comp("b_a", 10, 10, 50, 50, touch=True)]},
    ],
}


def test_check() -> None:
    assert cl.check(LAYOUT, {}) == []
    assert cl.check(LAYOUT, {"home.t_label": {"x": 200, "font": "Sarasa22"}}) == []
    # Another page's touch area is no overlap
    assert cl.check(LAYOUT, {"home.b_a": {"x": 20}}) == ["home.b_a: overlaps the touch area t_time"]
    assert cl.check(LAYOUT, {"home.b_a": {"x": 20}, "home.t_time": {"y": 200}}) == []
    problems = cl.check(
        LAYOUT,
        {
            "home.nope": {"x": 1},
            "home.t_label": {"x": 400, "y": -1, "w": 2, "txt": "x", "font": "Comic"},
        },
    )
    assert problems == [
        "home.nope: no such component",
        "home.t_label: only x, y, w, h, font, bg, fg, icon can change, not txt",
        "home.t_label: unknown font Comic",
        "home.t_label: must stay between y 0 and 320",
        "home.t_label: smaller than 4 x 4",
    ]
    assert cl.check(LAYOUT, {"home.t_label": {"x": 400}}) == ["home.t_label: must stay between x 0 and 450"]
    assert cl.check(LAYOUT, {"home.t_label": {"x": "a"}}) == ["home.t_label: position and size must be whole numbers"]


def test_roles_and_icons() -> None:
    layout = {
        **LAYOUT,
        "pages": [
            {
                "name": "home",
                "components": [
                    {**_comp("t_label", 10, 100, 100, 20), "bg": "bg", "fg": "muted"},
                    {**_comp("b_home", 10, 10, 40, 40, font="Icons32"), "bg": "nav", "fg": "text"},
                    _comp("qr", 200, 10, 100, 100),  # fixed colours: no roles
                ],
            }
        ],
    }
    assert cl.check(layout, {"home.t_label": {"bg": "tile", "fg": "text"}, "home.b_home": {"icon": "mdi:home"}}) == []
    assert cl.check(layout, {"home.t_label": {"bg": "pink", "icon": "mdi:home"}, "home.qr": {"fg": "text"}}) == [
        "home.t_label: unknown bg role pink",
        "home.t_label: not an icon",
        "home.qr: its fg colour is fixed, it has no theme role",
    ]
    assert cl.check(layout, {"home.b_home": {"icon": "mdi:no-such-icon"}}) == [
        "home.b_home: unknown icon mdi:no-such-icon"
    ]
    assert cl.overrides_file({"home.b_home": {"icon": "mdi:home"}})["components"]["home.b_home"] == {
        "txt": "\ue2db"  # mdi:home, as the firmware's ICON_HOME
    }


def test_clean_and_file() -> None:
    cleaned = cl.clean(LAYOUT, {"home.t_label": {"x": 10, "y": 120}, "home.t_time": {"x": 10}, "x.y": {"x": 1}})
    assert cleaned == {"home.t_label": {"y": 120}, "x.y": {"x": 1}}
    assert cl.overrides_file({"b.c": {"x": 1}, "a.b": {"y": 2}}) == {
        "version": 1,
        "components": {"a.b": {"y": 2}, "b.c": {"x": 1}},
    }


async def test_websocket(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
    aioclient_mock: AiohttpClientMocker,
    hass_ws_client: WebSocketGenerator,
) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    # Not reachable
    aioclient_mock.get(URL, status=500)
    await client.send_json_auto_id({"type": "nspanel_easy/custom/layout"})
    assert (await client.receive_json())["error"]["code"] == "unavailable"
    await client.send_json_auto_id({"type": "nspanel_easy/custom/layout/save", "overrides": {}})
    assert (await client.receive_json())["error"]["code"] == "unavailable"

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, json=LAYOUT)
    await client.send_json_auto_id({"type": "nspanel_easy/custom/layout"})
    result = (await client.receive_json())["result"]
    assert result == {"layout": LAYOUT, "overrides": {}, "problems": []}

    await client.send_json_auto_id({"type": "nspanel_easy/custom/layout/save", "overrides": {"home.b_a": {"x": 20}}})
    error = (await client.receive_json())["error"]
    assert error["code"] == "invalid"
    assert "overlaps" in error["message"]

    await client.send_json_auto_id(
        {"type": "nspanel_easy/custom/layout/save", "overrides": {"home.t_label": {"x": 10, "y": 150}}}
    )
    result = (await client.receive_json())["result"]
    assert result["overrides"] == {"home.t_label": {"y": 150}}
    assert result["file"] == {"version": 1, "components": {"home.t_label": {"y": 150}}}

    # Kept, and the layout is fetched once
    await client.send_json_auto_id({"type": "nspanel_easy/custom/layout"})
    assert (await client.receive_json())["result"]["overrides"] == {"home.t_label": {"y": 150}}
    assert aioclient_mock.call_count == 1

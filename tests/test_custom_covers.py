"""Tests of curtains, screens and awnings on the custom firmware (its ADR 0052)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_covers as cc
from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy.const import CUSTOM_MODEL

from .conftest import PREFIX
from .test_custom_details import ACTIONS

ALL = 1 | 2 | 4 | 8


def test_slot_calls() -> None:
    attributes: dict[str, dict[str, Any]] = {
        "cover.curtain": {"current_position": 40, "device_class": "curtain", "supported_features": ALL},
        "cover.awning": {"current_position": 100, "device_class": "awning", "supported_features": ALL},
        "cover.fixed": {"current_position": 0, "device_class": "shutter", "supported_features": 3},
        "cover.garage": {"device_class": "garage", "supported_features": 3},
        "light.lamp": {"current_position": 40, "supported_features": ALL},
    }
    buttons = [{"entity": entity} for entity in attributes]
    buttons.append({"entity": "cover.curtain", "confirm": True})  # type: ignore[dict-item]
    settings = {"button_pages": [{"buttons": buttons}]}
    calls = cc.slot_calls(settings, lambda entity, name: attributes.get(entity, {}).get(name))
    assert {action for action, _data in calls} == {"slot_cover"}
    assert len(calls) == 15  # every slot: 7 on home, 8 on the page
    sent = {data["slot"]: (data["position"], data["style"], data["slide"]) for _, data in calls if data["page"] == 1}
    assert sent == {
        1: (40, "curtain", True),
        2: (100, "awning", True),
        3: (0, "screen", False),
        4: (-1, "screen", False),
        5: (-1, "screen", False),  # a lamp has slot_dim
        6: (40, "curtain", False),  # asks first
        7: (-1, "screen", False),
        8: (-1, "screen", False),
    }


def test_page_call() -> None:
    attributes = {"current_position": 40, "device_class": "drape", "supported_features": ALL}
    assert cc.page_call("cover.a", "Raam", "closing", "Sluit", attributes, True) == (
        "cover",
        {
            "key": "cover.a",
            "title": "Raam",
            "state": "Sluit",
            "position": 40,
            "style": "curtain",
            "slide": True,
            "buttons": 7,
            "active": 3,
            "show": True,
        },
    )
    data = cc.page_call("cover.a", "", "opening", "", {"supported_features": 1 | 2}, False)[1]
    assert (data["position"], data["slide"], data["buttons"], data["active"]) == (-1, False, 5, 1)
    data = cc.page_call("cover.a", "", "unavailable", "", {}, False)[1]
    assert (data["position"], data["slide"], data["buttons"], data["active"]) == (-1, False, 0, 0)


@pytest.mark.parametrize(
    ("data", "features", "expected"),
    [
        ({"index": "1", "action": "short"}, ALL, ("cover.open_cover", {})),
        ({"index": "2", "action": "short"}, ALL, ("cover.stop_cover", {})),
        ({"index": "3", "action": "long"}, ALL, ("cover.close_cover", {})),
        ({"index": "2", "action": "short"}, 3, None),
        ({"index": "4", "action": "short"}, ALL, None),
        ({"index": "x", "action": "short"}, ALL, None),
        ({"index": "0", "action": "set", "value": "35"}, ALL, ("cover.set_cover_position", {"position": 35})),
        ({"index": "0", "action": "set", "value": "x"}, ALL, None),
        ({"index": "0", "action": "set", "value": "35"}, 3, None),
    ],
)
def test_tap(data: dict[str, str], features: int, expected: tuple[str, dict[str, Any]] | None) -> None:
    item = cc.tap(data, {"supported_features": features})
    assert (None if item is None else (item.service, item.data)) == expected


@pytest.fixture
def custom_device(hass: HomeAssistant, panel_device: dr.DeviceEntry) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="0.13.15")
    assert device is not None
    return device


async def test_cover_on_the_panel(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    custom_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
) -> None:
    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in (*ACTIONS, "slot_cover", "cover")}
    moves = async_mock_service(hass, "cover", "set_cover_position")
    stops = async_mock_service(hass, "cover", "stop_cover")
    attributes = {"supported_features": ALL, "current_position": 40, "friendly_name": "Rolluik"}
    hass.states.async_set("cover.rolluik", "open", attributes)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data

    def event(**data: Any) -> None:
        hass.bus.async_fire(
            cf.CUSTOM_EVENT, {"device_id": custom_device.id, "device_name": PREFIX, "api_version": "1", **data}
        )

    slot = next(call.data for call in calls["slot_cover"] if call.data["position"] == 40)
    assert slot["slide"] is True
    place = {"page": str(slot["page"]), "slot": str(slot["slot"])}
    # Only the slot that changed
    sent = len(calls["slot_cover"])
    hass.states.async_set("cover.rolluik", "open", {**attributes, "current_position": 60})
    await hass.async_block_till_done()
    assert [call.data["position"] for call in calls["slot_cover"][sent:]] == [60]
    # A slide over the button, and slides that mean nothing
    event(type="cover", **place, value="0")
    event(type="cover", **place, value="x")
    event(type="cover", page="x", slot="1", value="5")
    event(type="cover", page="4", slot="8", value="5")
    await hass.async_block_till_done()
    assert [call.data for call in moves] == [{"entity_id": "cover.rolluik", "position": 0}]

    # A long press opens its own page instead of the details page; it follows the cover without opening again
    event(type="tap", **place, action="long")
    await hass.async_block_till_done()
    assert not calls["details_show"]
    assert (calls["cover"][-1].data["key"], calls["cover"][-1].data["show"]) == ("cover.rolluik", True)
    assert calls["cover"][-1].data["title"] == "Rolluik"
    event(type="page", page="46")
    hass.states.async_set("cover.rolluik", "closing", {**attributes, "current_position": 50})
    await hass.async_block_till_done()
    shown = calls["cover"][-1].data
    assert (shown["show"], shown["active"], shown["position"]) == (False, 3, 50)
    event(type="detail", key="cover.rolluik", index="2", action="short")
    event(type="detail", key="cover.rolluik", index="0", action="set", value="75")
    await hass.async_block_till_done()
    assert len(stops) == 1
    assert moves[-1].data["position"] == 75
    # The same buttons on the drawn page
    assert await coordinator.async_remote_tap("cover", "t_c1", False) == {"kind": "actions"}
    assert len(stops) == 2
    assert (await coordinator.async_remote_tap("cover", "window", False))["kind"] == "none"
    # The panel reconnects: the open page again, without opening it
    count = len(calls["cover"])
    await coordinator._send_config()
    assert [call.data["show"] for call in calls["cover"][count:]] == [False]
    # Home Assistant refuses
    async_mock_service(hass, "cover", "set_cover_position", raise_exception=HomeAssistantError("stuck"))
    event(type="cover", **place, value="10")
    await hass.async_block_till_done()
    assert coordinator.log[0]["kind"] == "action_failed"
    # Another page: it stops following
    event(type="page", page="0")
    await hass.async_block_till_done()
    count = len(calls["cover"])
    hass.states.async_set("cover.rolluik", "open", attributes)
    await hass.async_block_till_done()
    assert len(calls["cover"]) == count
    await hass.config_entries.async_unload(config_entry.entry_id)

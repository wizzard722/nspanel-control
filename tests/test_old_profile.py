"""The question about the NSPanel Easy profile of a panel that moved to the custom firmware (ADR 0049)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import old_profile
from custom_components.nspanel_easy.const import CONF_DEVICE_ID, CUSTOM_MODEL, DOMAIN

EMPTY = {"enabled": True, "groups": {"grid": {"label": "Grid"}}}
FILLED = {"groups": {"grid": {"value1": "sensor.power"}}}
OLD = {
    "chips": [{"entity": "light.a"}],
    "home_icons": {"utilities": True},
    "date_color": [1, 2, 3],
    "climate_buttons": [{"entity": "light.b"}],
    "utilities": EMPTY,
}


def test_clean_keeps_what_works() -> None:
    assert old_profile.clean(OLD) == {"chips": [{"entity": "light.a"}]}
    assert old_profile.lost(OLD) == ["utilities", "looks", "climate"]
    # A page with values works; the home icon that switched it on does not come along
    assert old_profile.clean({**OLD, "utilities": FILLED})["utilities"] == {**FILLED, "enabled": True}
    assert "utilities" not in old_profile.lost({**OLD, "utilities": FILLED})


def test_is_old() -> None:
    assert old_profile.is_old({"settings": OLD})
    assert old_profile.is_old({"settings": {}, "blueprint": {"automations": {}}})
    assert not old_profile.is_old({"settings": old_profile.clean(OLD)})


@pytest.fixture
def panels(
    hass: HomeAssistant,
    esphome_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    hass_storage_profiles: Any,
    hass_storage: dict[str, Any],
) -> list[MockConfigEntry]:
    """Two panels with the old profile p1, the first on the custom firmware; p2 is another profile."""
    profiles = hass_storage["nspanel_easy.profiles"]["data"]["profiles"]
    profiles["p1"] = {"name": "Werkkamer", "settings": OLD, "areas": ["office"], "blueprint": {"automations": {}}}
    profiles["p2"] = {"name": "Other", "settings": {}}
    registry = dr.async_get(hass)
    registry.async_update_device(panel_device.id, model=CUSTOM_MODEL, sw_version="1.0.1")
    second = registry.async_get_or_create(
        config_entry_id=esphome_entry.entry_id, identifiers={("esphome", "2")}, name="Hal", model="NSPanel-Easy"
    )
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=second.id, data={CONF_DEVICE_ID: second.id, "profile_id": "p1"}, options={}
    )
    entry.add_to_hass(hass)
    return [config_entry, entry]


async def _client(hass: HomeAssistant, hass_ws_client: WebSocketGenerator, entry: MockConfigEntry) -> Any:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    async def call(command: str, **data: Any) -> Any:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{command}", **data})
        msg = await client.receive_json()
        return msg["result"] if msg["success"] else msg["error"]["code"]

    return call


async def test_profile_in_use_stays(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, panels: list[MockConfigEntry]
) -> None:
    """Another panel on NSPanel Easy has the profile: it is not deleted, and keeps its rooms."""
    first, second = panels
    call = await _client(hass, hass_ws_client, first)
    asked = (await call("panel/get", entry_id=first.entry_id))["old_profile"]
    assert asked == {
        "name": "Werkkamer",
        "lost": ["utilities", "looks", "climate", "blueprint"],
        "custom": [],
        "easy": ["Hal"],
    }
    assert (await call("panel/get", entry_id=second.entry_id))["old_profile"] is None  # still NSPanel Easy
    answer = {"entry_id": first.entry_id, "profile_id": "p1", "action": "replace"}
    assert await call("panel/old_profile", **{**answer, "move_to": "nope"}) == "not_found"
    result = await call("panel/old_profile", **answer)
    assert not result["deleted"]
    assert (first.data["profile_id"], second.data["profile_id"]) == (result["profile_id"], "p1")
    profiles = {p["profile_id"]: p for p in (await call("profiles"))["profiles"]}
    assert (profiles["p1"]["areas"], profiles[result["profile_id"]]["areas"]) == (["office"], [])
    assert await call("panel/old_profile", **answer) == "changed"  # a second press


async def test_replace_deletes_the_old_one(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, panels: list[MockConfigEntry]
) -> None:
    """All panels with it are on the custom firmware: they move together, and the rooms with them."""
    first, second = panels
    dr.async_get(hass).async_update_device(second.data[CONF_DEVICE_ID], model=CUSTOM_MODEL)
    own = {"custom_theme": "polder", "date_color": [1, 1, 1], "utilities": EMPTY}
    hass.config_entries.async_update_entry(second, options={"overrides": own})
    call = await _client(hass, hass_ws_client, first)
    result = await call("panel/old_profile", entry_id=first.entry_id, profile_id="p1", action="replace")
    assert result["deleted"]
    assert first.data["profile_id"] == second.data["profile_id"] == result["profile_id"]
    assert second.options["overrides"] == {"custom_theme": "polder"}
    profiles = {p["profile_id"]: p for p in (await call("profiles"))["profiles"]}
    assert set(profiles) == {"p2", result["profile_id"]}
    new = profiles[result["profile_id"]]
    assert (new["name"], new["areas"], new["settings"]["chips"]) == ("Werkkamer", ["office"], [{"entity": "light.a"}])
    assert (await call("panel/get", entry_id=first.entry_id))["old_profile"] is None


async def test_other_profile_moves_only_this_panel(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, panels: list[MockConfigEntry]
) -> None:
    first, second = panels
    dr.async_get(hass).async_update_device(second.data[CONF_DEVICE_ID], model=CUSTOM_MODEL)
    call = await _client(hass, hass_ws_client, first)
    answer = {"profile_id": "p1", "action": "replace", "move_to": "p2"}
    assert not (await call("panel/old_profile", entry_id=first.entry_id, **answer))["deleted"]
    assert (first.data["profile_id"], second.data["profile_id"]) == ("p2", "p1")
    assert (await call("panel/old_profile", entry_id=second.entry_id, **answer))["deleted"]


async def test_keep_is_remembered(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, panels: list[MockConfigEntry]
) -> None:
    first, _second = panels
    call = await _client(hass, hass_ws_client, first)
    await call("panel/old_profile", entry_id=first.entry_id, profile_id="p1", action="keep")
    assert first.data["profile_id"] == "p1"
    assert (await call("panel/get", entry_id=first.entry_id))["old_profile"] is None

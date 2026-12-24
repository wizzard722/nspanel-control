"""Tests of RoomControl's pages on custom firmware panels (ADR 0037)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from homeassistant.core import CoreState, HomeAssistant, ServiceCall, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.nspanel_easy import custom_details as cd
from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy import custom_roompages as rp
from custom_components.nspanel_easy.const import DOMAIN
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .conftest import PREFIX
from .test_custom_firmware import _event, _setup
from .test_custom_preview import layout  # noqa: F401

NL = {"custom_language": "nl"}
ACTIONS = ("slot", "grid_page", "entity_pages", "entity_page", "entity_row", "utilities", "utility")
ACTIONS += ("notify", "config_done", "details_show", "details_update", "details_button", "graph", "slot_relay")
ACTIONS += ("graph_key",)


class House:
    """RoomControl with one room, as its registry entries look."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.area = ar.async_get(hass).async_create("Woonkamer").id
        self.entry = MockConfigEntry(domain="roomcontrol")
        self.entry.add_to_hass(hass)

    def add(
        self, domain: str, key: str, name: str = "", *, general: bool = False, state: str = "off", **attrs: Any
    ) -> str:
        where = rp.GENERAL if general else self.area
        device = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.entry.entry_id, identifiers={("roomcontrol", where)}
        )
        unique_id = f"roomcontrol_{key}" if general else f"roomcontrol_{self.area}{key}"
        entry = er.async_get(self.hass).async_get_or_create(
            domain,
            "roomcontrol",
            unique_id,
            device_id=device.id,
            original_name=name or None,
            suggested_object_id=f"rc_{unique_id}",
        )
        self.hass.states.async_set(entry.entity_id, state, attrs)
        return entry.entity_id


@pytest.fixture
def house(hass: HomeAssistant) -> House:
    return House(hass)


@pytest.fixture
def panel(hass: HomeAssistant, panel_device: dr.DeviceEntry, house: House) -> dr.DeviceEntry:
    device = dr.async_get(hass).async_update_device(
        panel_device.id, model="nspanel-custom-firmware", sw_version="0.13.0", area_id=house.area
    )
    assert device is not None
    return device


@pytest.fixture
def calls(hass: HomeAssistant) -> dict[str, list[ServiceCall]]:
    return {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in ACTIONS}


async def _profile(hass: HomeAssistant, **settings: Any) -> None:
    await (await async_get_profile_store(hass)).async_update_settings("p1", {**NL, **settings})


async def _later(hass: HomeAssistant, seconds: int = 6) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


# ----- the layer -----------------------------------------------------------


async def test_room_and_house_pages(hass: HomeAssistant, house: House) -> None:
    light = house.add("light", "")
    bundle = house.add("light", "_group_a", "Eettafel")
    covers = house.add("cover", "_covers", "Gordijnen")
    house.add("cover", "_covergroup_1", "Groep 1")  # one group is the same as all curtains
    house.add("lock", "_lock_front", "Voordeur")  # never a tile: a tap would unlock it
    lock_all = house.add("button", "_lock_all", "Alles op slot")
    hidden = house.add("switch", "_dim", "Dim")
    er.async_get(hass).async_update_entity(hidden, hidden_by=er.RegistryEntryHider.USER)
    dim = house.add("switch", "all_dim", "Alles dim", general=True)
    vacation = house.add("switch", "vacation", "Vakantie", general=True)
    late = house.add("switch", "late_home_person_a", "Later thuis A", general=True)

    settings = rp.apply(hass, {**NL, "custom_roomcontrol": ["room", "house"]}, house.area)
    room, whole = settings["button_pages"]
    assert room["label"] == "Woonkamer"
    assert room["buttons"] == [
        {"entity": light, "name": "Alle lampen"},
        {"entity": bundle, "name": "Eettafel"},
        {"entity": covers, "name": "Gordijnen"},
        {"entity": lock_all, "name": "Alles op slot", "confirm": True},
    ]
    assert whole["label"] == "Huis"
    assert [(b["entity"], b.get("confirm", False)) for b in whole["buttons"]] == [
        (dim, False),
        (vacation, True),
        (late, False),
    ]


async def test_own_pages_stay(hass: HomeAssistant, house: House) -> None:
    """Only free pages are used; the house goes before a second page of the room."""
    for number in range(9):
        house.add("light", f"_group_{number}", f"Lamp {number}")
    house.add("switch", "leave", "Verlof", general=True)
    own = [{"label": f"Eigen {n}", "buttons": [{"entity": "light.x"}]} for n in range(4)]
    chosen: dict[str, Any] = {"custom_roomcontrol": ["room", "house"]}

    def labels(count: int) -> list[str]:
        settings = {**NL, **chosen, "button_pages": own[:count]}
        result = rp.apply(hass, settings, house.area)["button_pages"]
        assert result[:count] == own[:count]
        return [page["label"] for page in result[count:]]

    assert labels(1) == ["Woonkamer", "Woonkamer", "Huis"]
    assert labels(2) == ["Woonkamer", "Huis"]
    assert labels(3) == ["Woonkamer"]
    assert labels(4) == []
    assert rp.apply(hass, NL, house.area) is NL  # off
    nothing = rp.apply(hass, {**NL, **chosen}, None)["button_pages"]  # a panel without a room
    assert [page["label"] for page in nothing] == ["Huis"]


async def test_climate(hass: HomeAssistant, house: House) -> None:
    chosen = {"custom_roomcontrol": ["climate"]}
    assert "climate_entity" not in rp.apply(hass, chosen, house.area)
    entity = f"climate.roommind_{house.area}"
    hass.states.async_set(entity, "heat")
    assert rp.apply(hass, chosen, house.area)["climate_entity"] == entity
    own = {**chosen, "climate_entity": "climate.own"}
    assert rp.apply(hass, own, house.area)["climate_entity"] == "climate.own"

    # RoomControl tells which ones the room has: the first has the page, the others a button
    light = house.add("light", "", climate_entity=None, climate_entities=["climate.ac", "climate.ac2"])
    result = rp.apply(hass, chosen, house.area)
    assert result["climate_entity"] == "climate.ac"
    assert result["button_pages"] == [
        {"label": "Woonkamer", "buttons": [{"entity": "climate.ac2", "name": ""}], "roomcontrol": "room"}
    ]
    hass.states.async_set(light, "unavailable")  # RoomControl restarts: nothing goes away
    assert rp.apply(hass, chosen, house.area) == result
    both = rp.apply(hass, {**own, "custom_roomcontrol": ["room", "climate"]}, house.area)["button_pages"][0]
    assert [b["entity"] for b in both["buttons"]] == [light, "climate.ac", "climate.ac2"]


async def test_upcoming_rows(hass: HomeAssistant) -> None:
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    now = dt_util.now().replace(hour=21, minute=30)
    items = [
        {"at": now.isoformat(), "kind": "slot_off", "names": ["Eettafel", "Bank"]},
        {"at": "2020-01-02T07:00:00+01:00", "kind": "clock_skip_home", "names": []},
        {"at": "?", "kind": "new_kind", "names": []},
    ]
    rows = rp.upcoming_rows(State("sensor.x", "x", {"items": items}), NL)
    assert [(r["text"], r["value"]) for r in rows] == [
        ("Eettafel, Bank uit", "21:30"),
        ("Wekker slaat over", "2-1 07:00"),
        ("new_kind", ""),
    ]
    assert rp.upcoming_rows(State("sensor.x", "unknown"), NL)[0]["text"] == "Niets gepland"
    for gone in (None, State("sensor.x", "unavailable")):
        assert rp.upcoming_rows(gone, NL)[0]["text"] == "RoomControl niet beschikbaar"
        assert rp.departure_rows(hass, gone, NL)[0]["text"] == "RoomControl niet beschikbaar"


async def test_departure_rows(hass: HomeAssistant, house: House) -> None:
    def rows(count: int) -> list[str]:
        items = [{"kind": "locks", "name": f"Deur {n}"} for n in range(count)]
        return [r["text"] for r in rp.departure_rows(hass, State("sensor.x", str(count), {"items": items}), NL)]

    assert rows(0) == ["Alles is in orde"]
    house.add("button", "all_off", general=True)
    house.add("lock", "_lock_front")
    assert rows(0) == ["Alles is in orde", "Apparaten uit", "Alles op slot"]
    assert len(rows(6)) == 8
    assert rows(7)[4:] == ["Deur 4", "nog 2", "Apparaten uit", "Alles op slot"]


async def test_energy(hass: HomeAssistant, house: House) -> None:
    chosen: dict[str, Any] = {**NL, "custom_roomcontrol": ["energy"]}
    assert "utilities" not in rp.apply(hass, chosen, None)
    attrs = {"price_now": 0.253, "cheapest_start": "x", "battery_level_estimate": 54.6}
    car = house.add("sensor", "ev_charging", general=True, state="7.4", **attrs)
    house.add("binary_sensor", "good_moment", general=True, state="on", surplus_w=812)

    def shown() -> dict[int, tuple[str, str, int]]:
        settings = rp.apply(hass, chosen, None)
        found = cf.utilities_calls(settings, lambda _e: None, lambda _e, _a: None, lambda _e: None)
        assert found[0][1] == {"enabled": True, "title": "Energie"}
        return {d["index"]: (d["value1"], d["value2"], d["flow"]) for _a, d in found[1:] if d["value1"]}

    assert shown() == {4: ("0.25 €", "", 0), 5: ("-", "", 0), 6: ("7.4 kW", "55 %", 0), 7: ("Goed moment", "812 W", 0)}
    house.add("sensor", "energy_now", general=True, state="450", grid_w=-300, solar_w=750, today_kwh=3.21, price=0.3)
    result = shown()
    assert (result[1], result[2], result[8]) == (("-300 W", "", -1), ("750 W", "", 1), ("450 W", "", 0))
    assert result[3] == ("3.2 kWh", "", 0)
    assert result[4][0] == "0.30 €"
    hass.states.async_set(car, "unavailable")
    assert shown()[6] == ("-", "", 0)
    own = {**chosen, "utilities": {"enabled": True, "title": "Eigen"}}
    assert rp.apply(hass, own, None)["utilities"]["title"] == "Eigen"


def test_select_options() -> None:
    few = cd.buttons("select", "b", {"options": ["a", "b"]})
    assert [(b.label, b.active, b.data) for b in few] == [("a", False, {"option": "a"}), ("b", True, {"option": "b"})]
    many = cd.buttons("select", "1", {"options": [str(n) for n in range(9)]})
    assert len(many) == 6
    assert many[-1].service == "select.select_next"


# ----- on the panel --------------------------------------------------------


async def test_departure_on_the_panel(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    sensor = house.add("sensor", "departure", general=True, state="0", items=[])
    lock = house.add("lock", "_lock_front")
    button = house.add("button", "all_off", general=True)
    await _profile(hass, custom_roomcontrol=["departure"], entity_pages=[{"entities": [{"entity": "sensor.own"}]}])
    await _setup(hass, config_entry)
    pressed = async_mock_service(hass, "button", "press")
    locked = async_mock_service(hass, "lock", "lock")
    assert calls["entity_pages"][-1].data["count"] == 2
    assert calls["entity_page"][-1].data["title"] == "Alles in orde?"

    # Only the rows that changed are sent
    calls["entity_row"].clear()
    hass.states.async_set(sensor, "1", {"items": [{"kind": "openings", "name": "Achterdeur"}]})
    await hass.async_block_till_done()
    assert [(c.data["row"], c.data["name"], c.data["value"]) for c in calls["entity_row"]] == [
        (1, "Achterdeur", "Open")
    ]

    for slot, key in ((2, "all_off"), (3, "lock_all")):
        _event(hass, panel.id, type="tap", page="12", slot=str(slot), action="short")
        await hass.async_block_till_done()
        assert calls["notify"][-1].data["notify_id"] == f"confirm:roomcontrol:{key}"
        assert not pressed + locked if slot == 2 else pressed
        _event(hass, panel.id, type="notify_closed", reason="ok", notify_id=f"confirm:roomcontrol:{key}")
        _event(hass, panel.id, type="notify_closed", reason="action", notify_id=f"confirm:roomcontrol:{key}")
        await hass.async_block_till_done()
    assert [c.data["entity_id"] for c in pressed] == [button]
    assert [c.data["entity_id"] for c in locked] == [[lock]]
    # A row that does nothing, a row that is not there, and nonsense
    asked = len(calls["notify"])
    for page, slot in (("12", "1"), ("14", "1"), ("12", "x")):
        _event(hass, panel.id, type="tap", page=page, slot=slot, action="short")
    await hass.async_block_till_done()
    assert len(calls["notify"]) == asked

    async def refuse(_call: ServiceCall) -> None:
        raise HomeAssistantError("no")

    hass.services.async_register("button", "press", refuse)
    _event(hass, panel.id, type="notify_closed", reason="action", notify_id="confirm:roomcontrol:all_off")
    _event(hass, panel.id, type="notify_closed", reason="action", notify_id="confirm:roomcontrol:unknown")
    await hass.async_block_till_done()
    assert "button.press: no" in str(config_entry.runtime_data.diagnostics()["log"])


async def test_smoke(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    light = house.add("light", "", smoke={"active": False})
    await _profile(hass, custom_roomcontrol=["smoke"])
    await _setup(hass, config_entry)
    sent = calls["notify"]
    assert not sent
    alarm = {"smoke": {"active": True, "areas": [house.area], "smoke_now": []}}
    hass.states.async_set(light, "off", alarm)
    await hass.async_block_till_done()
    hass.states.async_set(light, "on", alarm)
    await hass.async_block_till_done()
    assert len(sent) == 1
    message = sent[0].data
    assert (message["level"], message["message"], message["timeout_s"]) == ("alarm", "Rook gemeld: Woonkamer", 0)
    assert message["action"] == ""  # RoomControl cannot be told that it is safe

    # RoomControl away is not "safe"; a panel that restarted gets the message again
    hass.states.async_set(light, "unavailable")
    await hass.async_block_till_done()
    assert len(sent) == 1
    house.add("button", "smoke_clear", general=True)
    pressed = async_mock_service(hass, "button", "press")
    hass.states.async_set(light, "on", alarm)
    _event(hass, panel.id, type="boot")
    await hass.async_block_till_done()
    assert (len(sent), sent[-1].data["action"]) == (2, "Alles veilig")

    # Over while the panel was away: it hears that when it is back
    name = f"sensor.{PREFIX}_device_name"
    hass.states.async_set(name, "unavailable")
    hass.states.async_set(light, "on", {"smoke": {"active": False}})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(sent) == 2
    hass.states.async_set(name, PREFIX)
    _event(hass, panel.id, type="config_request")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert sent[-1].data["title"] == "Alles veilig"
    hass.states.async_set(light, "on", alarm)
    await hass.async_block_till_done(wait_background_tasks=True)

    # "All safe" asks first; without a yes the alarm comes back
    _event(hass, panel.id, type="notify_closed", reason="action", notify_id="roomcontrol_smoke")
    await hass.async_block_till_done()
    assert sent[-1].data["notify_id"] == "confirm:roomcontrol:smoke_clear"
    _event(hass, panel.id, type="notify_closed", reason="timeout", notify_id="confirm:roomcontrol:smoke_clear")
    await hass.async_block_till_done()
    assert sent[-1].data["level"] == "alarm"
    # RoomControl's own message had replaced ours and closed by itself: there is still smoke
    before = len(sent)
    _event(hass, panel.id, type="notify_closed", reason="timeout", notify_id="roomcontrol_smoke")
    await hass.async_block_till_done()
    assert (len(sent), sent[-1].data["timeout_s"]) == (before + 1, 0)
    assert not pressed
    _event(hass, panel.id, type="notify_closed", reason="action", notify_id="confirm:roomcontrol:smoke_clear")
    await hass.async_block_till_done()
    assert len(pressed) == 1
    hass.states.async_set(light, "on", {"smoke": {"active": False}})
    await hass.async_block_till_done()
    assert (sent[-1].data["notify_id"], sent[-1].data["timeout_s"]) == ("roomcontrol_smoke", 30)
    before = len(sent)
    _event(hass, panel.id, type="notify_closed", reason="timeout", notify_id="roomcontrol_smoke")
    await hass.async_block_till_done()
    assert len(sent) == before


async def test_smoke_message_names(hass: HomeAssistant, house: House) -> None:
    assert rp.smoke_source(hass, None) == ""
    light = house.add("light", "")
    assert rp.smoke_source(hass, "other") == light  # any room knows it
    hass.states.async_set("binary_sensor.hal", "on", {"friendly_name": "Rookmelder hal"})
    assert "Rookmelder hal" in rp.smoke_message(hass, {"smoke_now": ["binary_sensor.hal"]}, NL)["message"]
    assert rp.smoke_message(hass, {}, {})["message"] == "Smoke detected"


async def test_follows_roomcontrol_and_reconnect(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    house.add("light", "")
    await _profile(hass, custom_roomcontrol=["room", "climate"])
    await _setup(hass, config_entry)
    done = calls["config_done"]
    assert len(done) == 1
    er.async_get(hass).async_get_or_create("light", "demo", "1")  # not RoomControl's: nothing
    await hass.async_block_till_done()
    await _later(hass)
    assert len(done) == 1
    house.add("light", "_group_a", "Eettafel")
    house.add("light", "_group_b", "Bank")
    await hass.async_block_till_done()
    await _later(hass)
    assert len(done) == 2  # one configuration for both
    assert "Bank" in [c.data["label"] for c in calls["slot"]]

    # Another air conditioner chosen in RoomControl; the other attributes change often and mean nothing here
    light = rp.room_light(hass, house.area)
    for attrs in ({"brightness": 5}, {"climate_entities": ["climate.ac"]}):
        hass.states.async_set(light, "on", attrs)
        await hass.async_block_till_done(wait_background_tasks=True)
        await _later(hass)
    assert len(done) == 3
    done.pop()

    # The panel was away
    name = f"sensor.{PREFIX}_device_name"
    hass.states.async_set(name, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(name, PREFIX)
    await hass.async_block_till_done()
    await _later(hass)
    assert len(done) == 3
    # The panel restarted: it asked by itself
    hass.states.async_set(name, "unavailable")
    await hass.async_block_till_done()
    hass.states.async_set(name, PREFIX)
    _event(hass, panel.id, type="boot")
    await hass.async_block_till_done()
    await _later(hass)
    assert len(done) == 4
    # To another room
    other = ar.async_get(hass).async_create("Hal")
    dr.async_get(hass).async_update_device(panel.id, area_id=other.id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await _later(hass)
    assert len(done) == 4  # unloaded: nothing is sent any more


async def test_startup_of_home_assistant(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """While Home Assistant starts the panel keeps what it shows, unless it asks."""
    hass.set_state(CoreState.starting)
    await _setup(hass, config_entry)
    assert not calls["config_done"]
    _event(hass, panel.id, type="config_request")
    await hass.async_block_till_done()
    assert len(calls["config_done"]) == 1
    await hass.async_start()
    await hass.async_block_till_done()
    assert len(calls["config_done"]) == 2


async def test_select_tile(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    select = house.add("select", "_schedule", "Schemakeuze", state="Werk", options=["Werk", "Vrij"])
    await _profile(hass, custom_roomcontrol=["room"])
    await _setup(hass, config_entry)
    chosen = async_mock_service(hass, "select", "select_option")
    _event(hass, panel.id, type="tap", page="2", slot="1", action="short")
    await hass.async_block_till_done()
    assert calls["details_show"][-1].data["title"] == "Schemakeuze"
    _event(hass, panel.id, type="detail", key=select, index="2", action="short")
    await hass.async_block_till_done()
    assert chosen[0].data == {"entity_id": [select], "option": "Vrij"} or chosen[0].data["option"] == "Vrij"
    result = await config_entry.runtime_data.async_remote_tap("buttonpage02", "g1", False)
    assert result == {"kind": "more_info", "entity": select}


async def test_general_choice_and_preview(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    house: House,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    layout: None,  # noqa: F811
) -> None:
    house.add("light", "")
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)

    async def ask(command: str, **data: Any) -> Any:
        await client.send_json_auto_id({"type": f"{DOMAIN}/{command}", **data})
        return (await client.receive_json())["result"]

    entry_id = config_entry.entry_id
    sent = len(calls["config_done"])
    before = (await ask("panel/get", entry_id=entry_id))["effective"]["button_pages"]
    await ask("page/settings/update", custom_roomcontrol=["room"])
    await hass.async_block_till_done()
    assert len(calls["config_done"]) == sent + 1
    assert calls["grid_page"][-1].data["title"] == "Woonkamer"
    assert "buttonpage02" in (await ask("panel/live", entry_id=entry_id))["pages"]
    drawn = await ask("preview/render", entry_id=entry_id, page="buttonpage02")
    assert "Lights" in str(drawn["items"])
    # The page never gets into what is edited and stored
    assert (await ask("panel/get", entry_id=entry_id))["effective"]["button_pages"] == before
    # A panel that differs
    await ask("panel/overrides", entry_id=entry_id, set={"custom_roomcontrol": []})
    assert "buttonpage02" not in (await ask("panel/live", entry_id=entry_id))["pages"]


# ----- without Home Assistant ----------------------------------------------


def test_slot_relay() -> None:
    settings = {
        "home_buttons": [{"entity": "switch.p_relay_2"}],
        "button_pages": [{"buttons": [{"entity": "switch.p_relay_1", "confirm": True}, {"entity": "light.x"}]}],
    }
    calls = cf.slot_relay_calls(settings, {"relay1": "switch.p_relay_1", "relay2": "switch.p_relay_2"})
    assert len(calls) == 7 + 8  # also 0, because the panel remembers it
    assert [d for _a, d in calls if d["relay"]] == [{"page": 0, "slot": 1, "relay": 2}]


async def test_open_page_after_a_restart(
    hass: HomeAssistant,
    panel: dr.DeviceEntry,
    config_entry: MockConfigEntry,
    calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    """The panel says which page is open; it gets its values again, and nothing opens another page."""

    def sensor(key: str, value: str) -> str:
        entry = er.async_get(hass).async_get_or_create(
            "sensor", "esphome", key, device_id=panel.id, suggested_object_id=f"{PREFIX}_{key}"
        )
        hass.states.async_set(entry.entity_id, value)
        return entry.entity_id

    detail, page = sensor("detailed_entity", "switch.pump"), sensor("current_page", "details")
    hass.states.async_set("switch.pump", "on", {"friendly_name": "Pump"})
    graph = {"entity": "sensor.power", "graph": True}
    await _profile(hass, home_values=[graph])
    await _setup(hass, config_entry)
    assert [c.data["key"] for c in calls["details_update"]] == ["switch.pump"]
    assert not calls["details_show"]
    assert calls["slot_relay"]
    hass.states.async_set("switch.pump", "off")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(calls["details_update"]) == 2  # followed again

    # The configuration went out before the panel said what is open
    for entity in (detail, page):
        hass.states.async_set(entity, "unavailable")
    await hass.async_block_till_done()
    assert not calls["graph"]
    hass.states.async_set(detail, "")
    hass.states.async_set(page, "graph")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert calls["graph"]

    # Two graphs: only the one opened before is known
    calls["graph"].clear()
    await _profile(hass, home_values=[graph, {"entity": "sensor.gas", "graph": True}])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(calls["graph"]) == 1
    config_entry.runtime_data._graph = None
    _event(hass, panel.id, type="config_request")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert len(calls["graph"]) == 1

    # The panel names the graph (firmware 0.13.1): not a details page, and the right one of the two
    assert [c.data["key"] for c in calls["graph_key"]][-1] == "sensor.power"
    shown = len(calls["details_update"])
    hass.states.async_set(detail, "sensor.gas")
    _event(hass, panel.id, type="config_request")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data["key"] for c in calls["graph_key"]][-1] == "sensor.gas"
    assert len(calls["details_update"]) == shown


# ----- hidden and moved (ADR 0044) -----


def _labels(settings: dict[str, Any]) -> dict[str, list[str]]:
    return {page["label"]: [b["name"] for b in page["buttons"]] for page in settings["button_pages"]}


async def test_layout_survives_changes(hass: HomeAssistant, house: House) -> None:
    house.add("light", "")
    dim = house.add("switch", "_dim", "Dim")
    house.add("switch", "_manual", "Overnemen")
    house.add("switch", "all_dim", "Alles dim", general=True)
    house.add("switch", "vacation", "Vakantie", general=True)
    choice = {
        "hidden": ["switch:_manual"],
        "order": {"room": ["switch:_dim", "switch:gone", "switch:vacation", "light:"], "house": ["switch:vacation"]},
    }
    settings = {**NL, "custom_roomcontrol": ["room", "house"], "custom_roomcontrol_layout": choice}
    shown = rp.apply(hass, settings, house.area)
    assert _labels(shown) == {"Woonkamer": ["Dim", "Vakantie", "Verlichting"], "Huis": ["Alles dim"]}
    assert shown["button_pages"][0]["buttons"][1]["confirm"] is True  # vacation still asks first

    # A new name and a new entity ID change nothing; something new comes after what it follows by default
    er.async_get(hass).async_update_entity(dim, new_entity_id="switch.anders", name="Gedimd")
    house.add("fan", "_fans", "Ventilator")
    house.add("switch", "leave", "Verlof", general=True)
    house.add("light", "_group_a", "Bank")
    assert _labels(rp.apply(hass, settings, house.area)) == {
        "Woonkamer": ["Gedimd", "Vakantie", "Alle lampen", "Bank", "Ventilator"],
        "Huis": ["Alles dim", "Verlof"],
    }

    # Gone and back again: in the same place
    er.async_get(hass).async_remove("switch.anders")
    assert _labels(rp.apply(hass, settings, house.area))["Woonkamer"][0] == "Vakantie"
    house.add("switch", "_dim", "Dim")
    assert (
        _labels(rp.apply(hass, settings, house.area))["Woonkamer"][0] == "Gedimd"
    )  # Home Assistant remembers the name


async def test_layout_climate_energy_departure(hass: HomeAssistant, house: House) -> None:
    house.add("light", "", climate_entity="climate.t", climate_entities=["climate.t", "climate.ac"])
    house.add("sensor", "energy_now", general=True, state="700", grid_w=-500)
    house.add("sensor", "departure", general=True, state="0", items=[])
    house.add("button", "all_off", general=True)
    house.add("lock", "_lock_front")
    choice: dict[str, Any] = {
        "hidden": ["climate:climate.t", "today", "all_off"],
        "order": {"energy": ["price", "nonsense", "grid"], "departure": ["lock_all", "all_off"]},
    }
    settings = {
        **NL,
        "custom_roomcontrol": ["climate", "energy", "departure"],
        "custom_roomcontrol_layout": choice,
    }
    shown = rp.apply(hass, settings, house.area)
    assert "climate_entity" not in shown  # hidden; the air conditioner does not take its place
    assert [b["entity"] for b in shown["button_pages"][0]["buttons"]] == ["climate.ac"]
    groups = shown["utilities"]["groups"]
    assert {name: g["label"] for name, g in groups.items()} == {
        "grid": "Prijs",
        "group01": "Goedkoopst",
        "group04": "Huis",
        "group05": "Net",
        "group06": "Zon",
    }
    assert [r["text"] for r in shown["entity_pages"][0]["entities"]] == ["Alles is in orde", "Alles op slot"]
    everything = {"hidden": list(rp.ENERGY_ICONS)}
    assert "utilities" not in rp.apply(hass, {**settings, "custom_roomcontrol_layout": everything}, house.area)


async def test_overview(
    hass: HomeAssistant,
    house: House,
    panel: dr.DeviceEntry,
    calls: dict[str, list[ServiceCall]],
    config_entry: MockConfigEntry,
    hass_storage_profiles: Any,
    hass_ws_client: Any,
) -> None:
    house.add("light", "", climate_entities=["climate.t"])
    house.add("switch", "_dim", "Dim")
    for number in range(9):
        house.add("switch", f"late_home_{number}", f"Later {number}", general=True)
    house.add("sensor", "departure", general=True, state="0", items=[])
    house.add("button", "all_off", general=True)
    house.add("sensor", "energy_now", general=True, state="700")
    await _setup(hass, config_entry)
    client = await hass_ws_client(hass)

    async def ask(**msg: Any) -> dict[str, Any]:
        await client.send_json_auto_id({"type": "nspanel_easy/roomcontrol", **msg})
        return await client.receive_json()

    assert (await ask(entry_id=config_entry.entry_id))["result"] == {"parts": [], "rooms": 1}  # off
    settings = {
        "custom_roomcontrol": list(rp.PARTS),
        "custom_roomcontrol_layout": {"hidden": ["switch:_dim"], "order": {"room": ["switch:_dim", "switch:gone"]}},
    }
    result = (await ask(entry_id=config_entry.entry_id, settings=settings))["result"]["parts"]
    found = {part["part"]: part for part in result}
    assert list(found) == ["room", "house", "climate", "energy", "departure"]
    assert found["room"]["pages"] == [2]  # page 1 is the person's own
    assert [(i["key"], i["hidden"], i.get("away", False)) for i in found["room"]["items"]] == [
        ("light:", False, False),
        ("switch:_dim", True, False),
        ("switch:gone", False, True),
    ]
    # The button itself, to copy to a page of one's own: also a hidden one, not one that is away
    assert ["tile" in i for i in found["room"]["items"]] == [True, True, False]
    assert found["room"]["items"][1]["tile"]["name"] == "Dim"
    assert (found["room"]["left_out"], found["house"]["left_out"]) == (0, 1)
    assert [i["name"] for i in found["climate"]["items"]] == ["climate.t"]
    assert [i["key"] for i in found["energy"]["items"]] == list(rp.ENERGY_ICONS)
    assert [i["key"] for i in found["departure"]["items"]] == ["all_off"]
    assert found["departure"]["rows"] == [{"name": "Everything is in order", "value": "", "icon": "mdi:check"}]

    # A profile without a panel: its rooms; and one that does not exist
    store = await async_get_profile_store(hass)
    profile_id = await store.async_create("Leeg", settings)
    other = ar.async_get(hass).async_create("Keuken").id
    await store.async_set_areas(profile_id, [house.area, other])
    result = (await ask(profile_id=profile_id))["result"]
    assert result["rooms"] == 2
    assert [i["rooms"] for i in result["parts"][0]["items"]] == ["Woonkamer", "Woonkamer", ""]
    assert (await ask(profile_id="x"))["error"]["code"] == "not_found"
    bad = {"custom_roomcontrol_layout": {"order": {"smoke": []}}}
    assert (await ask(entry_id=config_entry.entry_id, settings=bad))["error"]["code"] == "invalid_format"

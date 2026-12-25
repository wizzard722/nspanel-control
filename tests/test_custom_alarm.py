"""Tests of the alarm page and the arming countdown of the custom firmware (firmware ADR 0034)."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import custom_alarm as ca
from custom_components.nspanel_easy import custom_coordinator
from custom_components.nspanel_easy import custom_firmware as cf
from custom_components.nspanel_easy.profiles import async_get_profile_store

from .test_custom_firmware import _event, _setup


def test_alarm_entity() -> None:
    assert ca.alarm_entity({"custom_alarm_entity": "alarm_control_panel.home"}) == "alarm_control_panel.home"
    assert ca.alarm_entity({"custom_alarm_entity": "light.x"}) == ""
    assert ca.alarm_entity({}) == ""


def test_modes_and_colors() -> None:
    assert ca.modes("disarmed", 1 | 2 | 4 | 32) == ["arm_away", "arm_home", "arm_night", "arm_vacation"]
    assert ca.modes("disarmed", 2) == ["arm_away"]
    assert ca.modes("armed_away", 3) == ["disarm"]
    assert ca.modes("arming", 3) == ["disarm"]
    assert ca.modes("disarmed", 63) == ["arm_away", "arm_home", "arm_night", "arm_vacation"]  # 4 places
    assert ca.modes("disarmed", 2 | 16) == ["arm_away", "arm_custom_bypass"]
    assert ca.modes("unavailable", 3) == []
    # A panel with the bar always gets them all
    for state in ("disarmed", "armed_away", "triggered"):
        assert ca.modes(state, 3, bar=True) == ["disarm", "arm_away", "arm_home"]
    assert ca.modes("disarmed", 63, bar=True) == ["disarm", "arm_away", "arm_home", "arm_night"]
    assert ca.modes("unavailable", 3, bar=True) == []
    assert ca.color("disarmed") == ca.GREEN
    assert ca.color("armed_home") == ca.RED
    assert ca.color("triggered") == ca.RED
    assert ca.color("arming") == ca.AMBER
    assert ca.color("unavailable") == ca.GREY


def test_alarm_call() -> None:
    action, data = ca.alarm_call("House", "disarmed", {"supported_features": 3, "code_format": "number"}, "nl")
    assert action == "alarm"
    assert data["state"] == "Uitgeschakeld"
    assert data["code_required"] is True
    assert (data["mode1"], data["key1"], data["mode2"], data["key2"]) == ("Afwezig", "arm_away", "Thuis", "arm_home")
    assert (data["mode3"], data["key3"]) == ("", "")
    _, data = ca.alarm_call("House", None, {}, "fr")
    assert data["state"] == "Unavailable"
    assert data["code_required"] is False
    assert data["key1"] == ""
    assert ca.alarm_call("House", "odd", {}, "en")[1]["state"] == "odd"


def test_code_required() -> None:
    code = {"code_format": "number"}
    assert ca.code_required("disarmed", code)
    assert not ca.code_required("disarmed", {**code, "code_arm_required": False})
    assert ca.code_required("armed_away", {**code, "code_arm_required": False})
    assert not ca.code_required("armed_away", {"code_arm_required": True})
    assert not ca.code_required("unavailable", code)


def test_info_call() -> None:
    code = {"supported_features": 3, "code_format": "number"}
    empty = {"icon": "", "info": "", "active": "", "ok": "", "error": ""}
    assert ca.info_call("disarmed", code, "", "nl") == ("alarm_info", empty)
    armed = ca.info_call("armed_away", code, "x", "nl")[1]
    assert armed == {**empty, "icon": "x", "info": "Code om uit te schakelen", "active": "arm_away"}
    assert ca.info_call("armed_away", {}, "", "nl")[1] == {**empty, "active": "arm_away"}
    # The bar lights the current mode; the keypad opens by itself only to stop what is going on
    for state, active, ok in (
        ("disarmed", "disarm", ""),
        ("armed_home", "arm_home", ""),
        ("arming", "", ""),
        ("pending", "", "disarm"),
        ("triggered", "", "disarm"),
    ):
        data = ca.info_call(state, code, "", "nl", bar=True)[1]
        assert (data["active"], data["ok"], bool(data["info"])) == (active, ok, bool(ok))
    assert ca.info_call("triggered", code, "", "en", "wrong_code")[1]["error"] == "Wrong code"
    assert ca.info_call(None, {}, "", "en")[1] == empty


@pytest.mark.parametrize(
    ("mode", "state", "reached"),
    [
        ("disarm", "disarmed", True),
        ("disarm", "armed_away", False),
        ("disarm", None, False),
        ("arm_away", "arming", True),
        ("arm_away", "armed_away", True),
        ("arm_away", "disarmed", False),
        ("arm_custom_bypass", "armed_custom_bypass", True),
    ],
)
def test_reached(mode: str, state: str | None, reached: bool) -> None:
    assert ca.reached(mode, state) is reached


def test_button_call() -> None:
    house = {"custom_alarm_entity": "alarm_control_panel.house"}
    off = {"enabled": False, "icon": "", "color": -1, "label": "Alarm"}
    assert ca.button_call(house) == ("alarm_button", off)
    assert ca.button_call({**house, "custom_alarm_button": True, "custom_alarm_button_name": "Huis"})[1] == {
        **off,
        **{"enabled": True, "label": "Huis"},
    }
    assert ca.button_call({"custom_alarm_button": True})[1] == off  # nothing to open


def test_seconds_left() -> None:
    call = ca.countdown_call("arming", {"custom_alarm_exit_s": 45}, "en")
    assert (left := ca.seconds_left(call, 10.2)) is not None
    assert left[1] == {**call[1], "seconds": 35}
    assert ca.seconds_left(call, 60) is None
    assert ca.seconds_left(("countdown_cancel", {}), 0) is None


def test_countdown_call() -> None:
    assert ca.countdown_call("arming", {"custom_alarm_exit_s": 45}, "en") == (
        "countdown",
        {"title": "Arming", "seconds": 45, "message": "The alarm turns on"},
    )
    assert ca.countdown_call("pending", {}, "nl")[1]["seconds"] == ca.DEFAULT_DELAY_S
    assert ca.countdown_call("armed_away", {}, "en") == ("countdown_cancel", {})


def test_service() -> None:
    assert ca.service("arm_away") == "alarm_arm_away"
    assert ca.service("disarm") == "alarm_disarm"
    assert ca.service("open_door") is None


def test_feature_calls() -> None:
    assert cf.feature_calls({"custom_timer": True, "custom_thermostat_relay": 2, "custom_temp_offset": "-1.5"}) == [
        ("timer_page", {"enabled": True}),
        ("thermostat", {"relay": 2}),
        ("calibration", {"offset": -1.5}),
    ]
    assert cf.feature_calls({"custom_thermostat_relay": 7, "custom_temp_offset": 50})[1:] == [
        ("thermostat", {"relay": 0}),
        ("calibration", {"offset": 10.0}),
    ]


def test_dims() -> None:
    house = {"custom_alarm_entity": "alarm_control_panel.house"}
    on = {**house, "custom_night_alarm": True, "custom_brightness": 90, "custom_night_brightness": 15}
    for settings, state, dimmed in (
        (on, "armed_home", True),
        (on, "armed_night", True),
        (on, "armed_away", False),
        (on, "disarmed", False),
        (on, "triggered", False),
        (on, "unavailable", None),
        (on, None, None),
        ({**on, "custom_night_alarm": False}, "armed_home", False),
        ({**on, "custom_alarm_entity": ""}, "armed_home", False),
    ):
        assert ca.dims(settings, lambda _e, s=state: s) is dimmed
    assert cf.settings_call(on, None, True)[1]["brightness"] == 15
    assert cf.settings_call(on)[1]["brightness"] == 90
    data = cf.settings_call(on, None, True, True)[1]  # firmware 0.12.0 up to 0.12.3: tiles, but no night_now
    assert (data["brightness"], data["temp_unit"]) == (15, "°")
    assert cf.settings_call(on, None, False, True)[1]["brightness"] == 90


async def test_screen_dims_while_armed_home(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    from .conftest import PREFIX

    for action in ALARM_ACTIONS:
        async_mock_service(hass, "esphome", f"{PREFIX}_{action}")
    dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="0.1.0")
    alarm = "alarm_control_panel.house"
    hass.states.async_set(alarm, "armed_home")
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_alarm_entity": alarm, "custom_night_alarm": True})
    await _setup(hass, config_entry)
    assert custom_calls["settings"][-1].data["brightness"] == 20
    sent = len(custom_calls["settings"])
    hass.states.async_set(alarm, "unavailable")
    await hass.async_block_till_done()
    assert len(custom_calls["settings"]) == sent
    for state, brightness in (("disarmed", 100), ("armed_home", 20), ("triggered", 100)):
        hass.states.async_set(alarm, state)
        await hass.async_block_till_done()
        assert custom_calls["settings"][-1].data["brightness"] == brightness

    # Firmware with night_now: the brightness in settings stays the day's, also while the alarm is armed
    night_now = async_mock_service(hass, "esphome", f"{PREFIX}_night_now")
    hass.states.async_set(alarm, "armed_night")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data for c in night_now] == [{"enabled": True}]
    assert custom_calls["settings"][-1].data["brightness"] == 100
    await store.async_update_settings("p1", {"custom_brightness": 80})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert custom_calls["settings"][-1].data["brightness"] == 80
    assert [c.data["enabled"] for c in night_now] == [True, True]
    hass.states.async_set(alarm, "unavailable")
    await store.async_update_settings("p1", {"custom_brightness": 70})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert custom_calls["settings"][-1].data["brightness"] == 70
    assert len(night_now) == 2  # the panel keeps what it has
    hass.states.async_set(alarm, "disarmed")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert night_now[-1].data == {"enabled": False}
    hass.states.async_set(alarm, "armed_home")
    await store.async_update_settings("p1", {"custom_night_alarm": False})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert night_now[-1].data == {"enabled": False}


ALARM_ACTIONS = ("alarm", "alarm_open", "countdown", "countdown_cancel", "timer_page", "thermostat", "calibration")


async def test_alarm_follows_its_entity_and_takes_modes(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    from .conftest import PREFIX

    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in ALARM_ACTIONS}
    device = dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="0.1.0")
    assert device is not None
    alarm = "alarm_control_panel.house"
    attrs = {"supported_features": 3, "code_format": "number", "friendly_name": "House"}
    hass.states.async_set(alarm, "disarmed", attrs)
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_alarm_entity": alarm, "custom_timer": True})
    await _setup(hass, config_entry)
    assert calls["alarm"][-1].data["key1"] == "arm_away"
    assert calls["timer_page"][-1].data == {"enabled": True}
    assert calls["thermostat"][-1].data == {"relay": 0}

    hass.states.async_set(alarm, "arming", attrs)
    await hass.async_block_till_done()
    assert calls["countdown"][-1].data["title"] == "Arming"
    hass.states.async_set(alarm, "armed_away", attrs)
    await hass.async_block_till_done()
    assert len(calls["countdown_cancel"]) == 1
    assert calls["alarm"][-1].data["key1"] == "disarm"
    hass.states.async_set(alarm, "triggered", attrs)
    await hass.async_block_till_done()
    assert len(calls["alarm_open"]) == 1

    disarm = async_mock_service(hass, "alarm_control_panel", "alarm_disarm")
    _event(hass, device.id, type="alarm", mode="disarm", code="1234")
    _event(hass, device.id, type="alarm", mode="self_destruct", code="1")
    _event(hass, device.id, type="timer", state="finished", seconds="0")
    await hass.async_block_till_done()
    assert len(disarm) == 1
    assert disarm[0].data == {"entity_id": alarm, "code": "1234"}
    coordinator = config_entry.runtime_data
    assert not any("1234" in item["detail"] for item in coordinator.log)
    assert any(item["kind"] == "timer" and "finished" in item["detail"] for item in coordinator.log)

    # The stopwatch page needs firmware 0.13.0: the action is only called when the panel has it
    assert not any("stopwatch" in item["detail"] for item in coordinator.log)
    assert not any("qrcode_button" in item["detail"] for item in coordinator.log)
    qrcode_button = async_mock_service(hass, "esphome", f"{PREFIX}_qrcode_button")
    stopwatch = async_mock_service(hass, "esphome", f"{PREFIX}_stopwatch_page")
    await store.async_update_settings("p1", {"custom_stopwatch": True})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert stopwatch[-1].data == {"enabled": True}
    assert qrcode_button[-1].data["enabled"] is False
    _event(hass, device.id, type="stopwatch", state="stopped", seconds="12")
    await hass.async_block_till_done()
    assert (coordinator.log[0]["kind"], coordinator.log[0]["detail"]) == ("stopwatch", "stopped 12")

    # A wrong code: the alarm refuses, the panel shows the state again
    hass.services.async_remove("alarm_control_panel", "alarm_disarm")
    async_mock_service(hass, "alarm_control_panel", "alarm_disarm", raise_exception=HomeAssistantError("code"))
    sent = len(calls["alarm"])
    _event(hass, device.id, type="alarm", mode="disarm", code="")
    await hass.async_block_till_done()
    assert len(calls["alarm"]) == sent + 1

    # No alarm any more: an empty title takes its page off the panel
    await store.async_update_settings("p1", {"custom_alarm_entity": ""})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert (calls["alarm"][-1].data["title"], calls["alarm"][-1].data["key1"]) == ("", "")


@pytest.fixture
def custom_calls(hass: HomeAssistant) -> dict[str, list[ServiceCall]]:
    from .conftest import PREFIX
    from .test_custom_firmware import CUSTOM_ACTIONS

    return {action: async_mock_service(hass, "esphome", f"{PREFIX}_{action}") for action in CUSTOM_ACTIONS}


async def test_alarm_info_on_the_panel(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    custom_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from .conftest import PREFIX

    monkeypatch.setattr(custom_coordinator, "ALARM_CHECK_S", 0)
    calls = {a: async_mock_service(hass, "esphome", f"{PREFIX}_{a}") for a in (*ALARM_ACTIONS, "alarm_info")}
    device = dr.async_get(hass).async_update_device(panel_device.id, model=cf.CUSTOM_MODEL, sw_version="0.13.16")
    assert device is not None
    alarm = "alarm_control_panel.house"
    attrs = {"supported_features": 3, "code_format": "number"}
    hass.states.async_set(alarm, "pending", attrs)
    store = await async_get_profile_store(hass)
    await store.async_update_settings("p1", {"custom_alarm_entity": alarm, "custom_alarm_entry_s": 60})
    await _setup(hass, config_entry)
    # The panel comes back during a countdown, or while the alarm goes off
    assert 55 <= calls["countdown"][-1].data["seconds"] <= 60
    assert not calls["alarm_open"]
    coordinator = config_entry.runtime_data
    hass.states.async_set(alarm, "triggered", attrs)
    await hass.async_block_till_done()
    opened, counted = len(calls["alarm_open"]), len(calls["countdown"])
    await coordinator._send_config()
    assert (len(calls["alarm_open"]), len(calls["countdown"])) == (opened + 1, counted)
    # A button with the alarm opens its page
    await coordinator._show_details(alarm, "home", "", "")
    assert len(calls["alarm_open"]) == opened + 2

    # Refused by Home Assistant: the panel says why
    info = calls["alarm_info"]
    for key, code, text in (
        ("invalid_code", "1234", "Wrong code"),
        ("code_arm_required", "", "Enter the code first"),
        (None, "1234", "That did not work"),
    ):
        error = ServiceValidationError("no", translation_domain="alarm_control_panel", translation_key=key)
        async_mock_service(hass, "alarm_control_panel", "alarm_disarm", raise_exception=error)
        _event(hass, device.id, type="alarm", mode="disarm", code=code)
        await hass.async_block_till_done()
        assert info[-1].data["error"] == text
    # Ignored without a word: the state did not change
    async_mock_service(hass, "alarm_control_panel", "alarm_disarm")
    sent = len(info)
    _event(hass, device.id, type="alarm", mode="disarm", code="9876")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [call.data["error"] for call in info[sent:]] == ["That did not work"]
    assert not any("1234" in item["detail"] or "9876" in item["detail"] for item in coordinator.log)
    # Accepted: no error, and the new state takes the old one away
    hass.states.async_set(alarm, "disarmed", attrs)
    sent = len(info)
    _event(hass, device.id, type="alarm", mode="disarm", code="1234")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [call.data["error"] for call in info[sent:]] == [""]
    # Firmware 0.13.22: the button on home, after the alarm it takes its colour from, and every mode on the page
    order: list[str] = []
    button = async_mock_service(hass, "esphome", f"{PREFIX}_alarm_button")
    hass.bus.async_listen(
        "call_service", callback(lambda event: order.append(event.data["service"].removeprefix(f"{PREFIX}_")))
    )
    await store.async_update_settings("p1", {"custom_alarm_button": True})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert button[-1].data == {"enabled": True, "icon": "", "color": -1, "label": "Alarm"}
    shown = [action for action in order if action in ("alarm", "alarm_info", "alarm_button", "config_done")]
    assert shown[-4:] == ["alarm", "alarm_info", "alarm_button", "config_done"]
    assert (calls["alarm"][-1].data["key1"], info[-1].data["active"]) == ("disarm", "disarm")
    await store.async_update_settings("p1", {"custom_alarm_entity": ""})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert button[-1].data["enabled"] is False
    await hass.config_entries.async_unload(config_entry.entry_id)

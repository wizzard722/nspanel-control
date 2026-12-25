"""Unit tests of the pure modules."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.nspanel_easy import settings as s
from custom_components.nspanel_easy.icons import icon_names, icon_names_block, is_known_icon
from custom_components.nspanel_easy.versions import check, parse_api_version, parse_firmware_version


def no_attr(_entity: str, _attr: str) -> Any:
    return None


def test_merge_settings() -> None:
    merged = s.merge_settings(
        {"time_format": "%I:%M", "chips": [{"entity": "a.b"}]}, {"time_format": "%H:%M", "x": None}
    )
    assert merged["time_format"] == "%H:%M"
    assert merged["chips"] == [{"entity": "a.b"}]
    assert merged["date_format"] == "%A, %d.%m"
    assert "x" not in merged


def test_build_bindings_full() -> None:
    attrs = {("light.plafond", "icon"): "mdi:ceiling-light", ("light.leeslamp", "icon"): "mdi:lamp"}
    cfg = s.merge_settings(
        {
            "chips": [{"entity": "binary_sensor.deur", "inverted": True}, "bad"],
            "indoor_temp_entity": "climate.woonkamer",
            "home_values": [{"entity": "sensor.power"}, {"entity": "invalid"}],
            "button_pages": [
                {
                    "label": "L",
                    "buttons": [
                        {"entity": "light.plafond", "icon": "mdi:lightbulb", "state_entity": "binary_sensor.x"},
                        {"entity": "light.leeslamp"},
                        {"entity": ""},
                        {"entity": "switch.a", "state_entity": "switch.a"},
                    ],
                }
            ],
        },
        None,
    )
    bindings = s.build_bindings(cfg, "weather.home", lambda e, a: attrs.get((e, a)))
    comps = {(b["page"], b["component"]) for b in bindings}
    assert ("chips", "chip01") in comps
    assert ("buttonpage01", "button01:v") in comps
    assert ("buttonpage01", "button01:c") in comps
    assert ("buttonpage01", "button01:s") in comps
    assert ("buttonpage01", "button01:i") not in comps  # icon override set
    assert ("buttonpage01", "button02:i") in comps
    assert ("buttonpage01", "button04:s") not in comps
    assert ("home", "value01:u") in comps
    outdoor = next(b for b in bindings if b["component"] == "outdoor_temp")
    assert outdoor["attribute"] == "temperature"
    indoor = next(b for b in bindings if b["component"] == "indr_temp")
    assert indoor["attribute"] == "current_temperature"


def test_build_bindings_hidden_temps() -> None:
    cfg = s.merge_settings(
        {"show_outdoor_temp": False, "show_indoor_temp": False, "indoor_temp_entity": "sensor.t"}, None
    )
    bindings = s.build_bindings(cfg, "", no_attr)
    assert bindings == []


def test_resolve_weather() -> None:
    assert s.resolve_weather({"weather_entity": ""}, ["weather.a"]) == "weather.a"
    assert s.resolve_weather({"weather_entity": "weather.b"}, ["weather.a"]) == "weather.b"
    assert s.resolve_weather({}, []) == ""
    assert s.resolve_weather(s.BLANK, ["weather.a"]) == ""
    assert s.resolve_weather({**s.BLANK, "weather_entity": "weather.b"}, ["weather.a"]) == "weather.b"


def test_subscribe_payload() -> None:
    attrs = {("cover.r", "icon"): "mdi:blinds", ("cover.r", "device_class"): "shutter", ("light.l", "icon"): "mdi:lamp"}
    get = lambda e, a: attrs.get((e, a))  # noqa: E731
    p = s.subscribe_payload({"entity": "cover.r", "page": "home", "component": "x"}, "id1", get)
    assert p["icon_name"] == ""
    assert p["device_class"] == "shutter"
    assert p["color_on"] == s.COLOR_ON
    p = s.subscribe_payload(
        {
            "entity": "light.l",
            "page": "home",
            "component": "x",
            "icon": "mdi:ceiling-light",
            "icon_color_rgb": [1, 2, 3],
        },
        "id1",
        get,
    )
    assert p["icon_name"] == "mdi:ceiling-light"
    assert p["color_off"] == [1, 2, 3]
    p = s.subscribe_payload(
        {"entity": "light.l", "page": "home", "component": "x", "icon": "mdi:not-an-icon-xyz"}, "i", get
    )
    assert p["icon_name"] == "mdi:lamp"


def test_buttons_setup_payloads() -> None:
    cfg = s.merge_settings(
        {
            "button_pages": [
                {
                    "label": "A",
                    "buttons": [
                        {"entity": "light.a", "confirm": True},
                        {"entity": "x", "name": "N", "state_value": "on"},
                    ],
                }
            ]
        },
        None,
    )
    payloads = s.buttons_setup_payloads(cfg, lambda e: "Lamp A")
    assert len(payloads) == 4
    assert payloads[0]["labels"] == ["Lamp A", "N"]
    assert payloads[0]["confirm"] == 1
    assert payloads[0]["state_values"] == ["", "on"]
    assert payloads[1]["labels"] == []


def test_settings_end_value() -> None:
    assert s.settings_end_value("b", ["c", "a", "b"]) == 3 * 256 + 1
    assert s.settings_end_value("z", ["a"]) == 2 * 256 + 1


@pytest.mark.parametrize(
    ("entity", "state", "features", "expected"),
    [
        ("cover.a", "opening", 0, "cover.stop_cover"),
        ("cover.a", "open", 0, "cover.toggle"),
        ("light.a", "on", 0, "light.toggle"),
        ("group.a", "on", 0, "homeassistant.turn_off"),
        ("group.a", "off", 0, "homeassistant.turn_on"),
        ("group.a", "x", 0, "homeassistant.update_entity"),
        ("button.a", "x", 0, "button.press"),
        ("lawn_mower.a", "mowing", 0, "lawn_mower.pause"),
        ("lawn_mower.a", "docked", 0, "lawn_mower.start_mowing"),
        ("lock.a", "locked", 0, "lock.unlock"),
        ("lock.a", "unlocked", 0, "lock.lock"),
        ("scene.a", "x", 0, "scene.turn_on"),
        ("media_player.a", "x", 0, "media_player.media_play_pause"),
        ("timer.a", "active", 0, "timer.pause"),
        ("timer.a", "idle", 0, "timer.start"),
        ("vacuum.a", "cleaning", 0, "vacuum.pause"),
        ("vacuum.a", "docked", 0, "vacuum.start"),
        ("sensor.a", "1", 0, "homeassistant.update_entity"),
    ],
)
def test_short_click_action(entity: str, state: str, features: int, expected: str) -> None:
    assert s.short_click_action(entity, state, features) == expected


def test_find_button() -> None:
    cfg = {"button_pages": [{"buttons": [{"entity": "light.a"}, {"entity": ""}]}]}
    assert s.find_button(cfg, "buttonpage01", "button01") == {"entity": "light.a"}
    assert s.find_button(cfg, "buttonpage01", "button02") is None
    assert s.find_button(cfg, "buttonpage01", "button09") is None
    assert s.find_button(cfg, "buttonpage02", "button01") is None
    assert s.find_button(cfg, "home", "button01") is None
    assert s.find_button(cfg, "buttonpage01", "buttonxx") is None


def test_versions() -> None:
    assert parse_firmware_version("2026.12.0 (ESPHome 2026.11.0)") == (2026, 12, 0)
    assert parse_firmware_version("dev") is None
    assert parse_firmware_version(None) is None
    assert parse_api_version("4.0") == (4, 0)
    assert parse_api_version(None) is None
    assert parse_api_version("x") is None
    assert check((2026, 12, 0), (4, 0)).ok
    assert check((2026, 12, 0), None).ok
    assert check(None, None).reason == "firmware_unknown"
    assert check((2026, 1, 0), None).reason == "firmware_outdated"
    assert check((2026, 12, 0), (3, 9)).reason == "firmware_outdated"
    assert check((2026, 12, 0), (5, 0)).reason == "integration_outdated"


def test_icons() -> None:
    names = icon_names()
    assert len(names) == 7447
    assert names[0] == "vector-square"
    assert is_known_icon("mdi:ceiling-light")
    assert is_known_icon("mdi:blank")
    assert not is_known_icon("ceiling-light")
    assert not is_known_icon(None)
    block = icon_names_block(0, 2)
    assert block == (7447, "vector-square,access-point-network")
    assert icon_names_block(-1, 2) is None
    assert icon_names_block(0, 2000) is None


def test_hardware_label() -> None:
    from custom_components.nspanel_easy.panel_hardware import ALERT_ICON, icon_char, label

    attrs = {("light.a", "icon"): "mdi:fan"}
    get = lambda e, a: attrs.get((e, a))  # noqa: E731
    assert icon_char("fan") == "" and icon_char(None) == ""
    assert label({"label_type": "Icon", "entity": "light.a"}, get) == icon_char("mdi:fan")
    assert label({"label_type": "Icon", "entity": "light.b"}, get) == ALERT_ICON
    assert label({"label_type": "Icon"}, get) == ALERT_ICON
    assert label({"label_type": "None", "name": "x"}, get) == ""


def test_entity_pages_schema_and_values() -> None:
    import pytest
    import voluptuous as vol

    from custom_components.nspanel_easy.entity_pages import _alignment, _color
    from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

    ok = SETTINGS_SCHEMA({"entity_pages": [{"entities": [{}, {"entity": "sensor.a"}]}], "entity_pages_alignment": "2"})
    assert ok["entity_pages"][0]["label"] == "" and ok["entity_pages_alignment"] == 2
    with pytest.raises(vol.Invalid):
        SETTINGS_SCHEMA({"entity_pages_alignment": 3})
    with pytest.raises(vol.Invalid):
        SETTINGS_SCHEMA({"entity_pages": [{"entities": [{"entity": "bad"}]}]})
    assert _alignment({"entity_pages_alignment": "x"}) == 0 and _alignment({"entity_pages_alignment": 5}) == 0
    assert _color("red") == [200, 204, 200] and _color([1, 2, 3]) == [1, 2, 3]

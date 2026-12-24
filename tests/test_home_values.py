"""Tests of the home page values (colours, decimals, graph flags) and the graph page."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.nspanel_easy import home_values as hv
from custom_components.nspanel_easy.blueprint_import import convert, not_taken
from custom_components.nspanel_easy.const import ESPHOME_EVENT
from custom_components.nspanel_easy.panel_hardware import icon_char
from custom_components.nspanel_easy.schema import SETTINGS_SCHEMA

from .conftest import PREFIX

SETTINGS: dict[str, Any] = {
    "home_values": [
        {"entity": "sensor.power", "graph": True, "graph_min": "0", "graph_max": "1,5", "icon": "mdi:flash"},
        {"entity": "sensor.text", "label_color": [1, 2, 3], "icon_color": [4, 5, 6]},
        {"entity": "sensor.plain", "graph": True, "label_color": [200, 204, 200]},
    ],
    "outdoor_temp_color": [9, 9, 9],
}


def _ids(calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    return {f"{d['page']}.{d['id']}": d.get("val", d.get("color", d.get("txt_list"))) for _a, d in calls}


async def test_boot_calls(hass: HomeAssistant) -> None:
    registry = er.async_get(hass)
    entry = registry.async_get_or_create("sensor", "x", "p", suggested_object_id="power")
    registry.async_update_entity_options(entry.entity_id, "sensor", {"display_precision": 2})
    hass.states.async_set("sensor.power", "1.234", {"state_class": "measurement"})
    hass.states.async_set("sensor.text", "on")
    hass.states.async_set("sensor.plain", "5")
    values = _ids(hv.boot_calls(hass, SETTINGS))
    assert values["home.outdoor_temp"] == [9, 9, 9] and values["home.indr_temp"] == [255, 255, 255]
    assert values["mem.home_value01_decimals"] == 2 and values["mem.home_value02_decimals"] == 255
    assert values["mem.home_value03_decimals"] == 0
    assert values["home.value02"] == [1, 2, 3] and values["home.value02_icon"] == [4, 5, 6]
    assert "home.value03" not in values and values["home.value01_icon"] == [icon_char("mdi:flash")]
    # Only sensors with a state class get a graph.
    assert values["mem.graph_entities"] == ["sensor.power", "", "", ""]
    assert hv.decimals(hass, "sensor.none") == 255


def test_history_and_period() -> None:
    now = datetime(2026, 12, 7, 12, 3, 30, tzinfo=UTC)
    start, end = hv.period(now)
    assert end % 300 == 0 and end - start == 288 * 300 and now.timestamp() - end >= 60
    assert hv.period(now, end - 600) == (end - 300, end)
    rows = [
        {"start": datetime.fromtimestamp(start, UTC), "mean": 1.0},
        {"start": (start + 600) * 1000, "mean": 2.123456789},
        {"start": dt_util.utc_from_timestamp(start + 900).isoformat(), "mean": None},
        {"start": "nonsense", "mean": 3},
    ]
    points = hv.history(rows, start, start + 1200)
    assert points == [str(start), "1", "", "2.12346", ""]


async def test_config_and_history(hass: HomeAssistant) -> None:
    hass.states.async_set("sensor.power", "1.5", {"unit_of_measurement": "kW", "friendly_name": "Power"})
    calls = hv.config_calls(hass, SETTINGS, "sensor.power", lambda _st, own: own or "mdi:help")
    assert calls[0][1]["txt_list"] == ["Power", icon_char("mdi:flash"), "kW", "0", "1.5", "1"]
    assert calls[1][1]["txt_list"] == ["1.5 kW"]
    assert hv.config_calls(hass, SETTINGS, "sensor.text", lambda _st, own: own) == []
    assert hv.value_now(hass, {}, "sensor.none")[1]["txt_list"] == ["_{_unavailable_}_"]

    assert await hv.async_history(hass, "sensor.power", 0, 600) is None  # no recorder
    async_mock_service(
        hass,
        "recorder",
        "get_statistics",
        response={"statistics": {"sensor.power": [{"start": 300, "mean": 4}, "x"]}},
    )
    assert await hv.async_history(hass, "sensor.power", 0, 600) == ["0", "", "4"]
    assert await hv.async_history(hass, "sensor.other", 0, 300) == ["0", ""]
    hass.services.async_remove("recorder", "get_statistics")
    async_mock_service(hass, "recorder", "get_statistics", raise_exception=HomeAssistantError("x"))
    assert await hv.async_history(hass, "sensor.power", 0, 600) is None


def test_schema_and_import() -> None:
    assert SETTINGS_SCHEMA(SETTINGS)["home_values"][0]["graph"] is True
    with pytest.raises(vol.Invalid):
        SETTINGS_SCHEMA({"home_values": [{"entity": "sensor.a", "label_color": [1, 2]}]})
    inputs = {
        "home_value01": "sensor.power",
        "home_value01_label_color": [1, 2, 3],
        "home_value01_graph": True,
        "home_value01_graph_min": "0",
        "home_value01_graph_max": "",
        "home_outdoor_temp_label_color": [7, 7, 7],
        "home_indoor_temp_label_color": [8, 8, 8],
    }
    settings = convert(inputs)
    assert settings["home_values"] == [
        {"entity": "sensor.power", "label_color": [1, 2, 3], "graph": True, "graph_min": "0"}
    ]
    assert settings["outdoor_temp_color"] == [7, 7, 7] and settings["indoor_temp_color"] == [8, 8, 8]
    assert not_taken(inputs) == []


async def test_graph_flow(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    panel_device: dr.DeviceEntry,
    esphome_calls: dict[str, list[ServiceCall]],
    hass_storage_profiles: Any,
) -> None:
    hass.config_entries.async_update_entry(config_entry, options={"overrides": SETTINGS})
    hass.states.async_set("sensor.power", "1", {"state_class": "measurement"})
    stats = async_mock_service(hass, "recorder", "get_statistics", response={"statistics": {}})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    def event(**data: Any) -> None:
        base = {"device_id": panel_device.id, "device_name": PREFIX, "api_version": "4.0"}
        hass.bus.async_fire(ESPHOME_EVENT, {**base, **data})

    def texts(component: str) -> list[list[str]]:
        return [c.data["txt_list"] for c in esphome_calls["component_text_list"] if c.data["id"] == component]

    event(type="home_value_format")
    await hass.async_block_till_done()
    assert any(c.data["id"] == "home_value01_decimals" for c in esphome_calls["component_val"])

    event(type="page_changed", page="graph", entity="sensor.power")
    await hass.async_block_till_done()
    assert texts("graph_config") and len(texts("graph_history")[0]) == 289
    hass.states.async_set("sensor.power", "2", {"state_class": "measurement"})
    await hass.async_block_till_done()
    assert texts("graph_value_now")[-1] == ["2"]

    _start, end = hv.period(dt_util.now())
    event(type="generic", page="graph", component="graph", event="refresh", value=str(end - 600), entity="sensor.power")
    await hass.async_block_till_done()
    assert texts("graph_append") == [[str(end - 300), ""]]
    count = len(stats)
    event(type="generic", page="graph", component="graph", event="refresh", value=str(end), entity="sensor.power")
    event(type="generic", page="graph", component="graph", event="refresh", value="x", entity="sensor.power")
    event(type="generic", page="graph", component="graph", event="refresh", value="0", entity="sensor.text")
    await hass.async_block_till_done()
    assert len(stats) == count

    # A value without a graph does not open it.
    event(type="page_changed", page="graph", entity="sensor.text")
    await hass.async_block_till_done()
    assert len(texts("graph_config")) == 1
    assert await hass.config_entries.async_unload(config_entry.entry_id)

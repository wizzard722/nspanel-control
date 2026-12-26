"""Runtime of one NSPanel: answers the panel's events, as the blueprint did.

The panel pushes events; nothing is polled.
"""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from . import actions as act
from . import climate_page as cl
from . import details as d
from . import esphome_config as esp
from . import home_values as hv
from . import page_values as pv
from . import screen
from . import settings as s
from . import utilities as ut
from . import weather_pages as wp
from .const import (
    BOOT_SETTINGS_STEPS,
    BUTTON_PAGES,
    COMPAT_BLUEPRINT_VERSION,
    CONF_AUTOMATION_ACTION,
    CONF_BACK_FONT,
    CONF_COMPACT_UNITS,
    CONF_DATE_COLOR,
    CONF_DATE_FORMAT,
    CONF_DECIMAL_SEPARATOR,
    CONF_DETAILS_DEBOUNCE,
    CONF_DETAILS_INTERVAL,
    CONF_DEVICE_ID,
    CONF_ICON_COLOR_OFF,
    CONF_ICON_COLOR_ON,
    CONF_INDOOR_TEMP,
    CONF_MEDIA_DELAY,
    CONF_MEDIA_INTERVAL,
    CONF_OVERRIDES,
    CONF_PROFILE_ID,
    CONF_SUN_ZONE,
    CONF_TEMPERATURE_UNIT,
    CONF_TIME_COLOR,
    CONF_TIME_FORMAT,
    DELAY_BOOT_MS,
    DELAY_DEFAULT_MS,
    DEVICE_MODELS,
    DOMAIN,
    ESPHOME_EVENT,
    PAGE_HOME,
    SIGNAL_PANELS_UPDATED,
)
from .entity_pages import CONF_QRCODE, page_calls, page_entities, qrcode_call
from .entity_pages import boot_calls as entity_boot_calls
from .health import PanelHealth
from .icons import icon_names_block
from .models import NSPanelConfigEntry
from .panel_hardware import (
    boot_calls,
    button_entity,
    button_on,
    hardware_button,
    hardware_settings,
    home_button_bindings,
)
from .preview import async_get_preview_data, entity_icon, panel_entities, remote_component
from .profiles import ProfileStore
from .versions import check, parse_api_version, parse_firmware_version

_LOGGER = logging.getLogger(__name__)


def _rgb(value: Any) -> list[int] | None:
    return [int(c) for c in value] if isinstance(value, (list, tuple)) and len(value) == 3 else None


LOG_SIZE = 30
# Entity details pages (blueprint defaults): wait for the entity to be quiet, fallback refresh, media polling.
DETAILS_DEBOUNCE_S = 1.0
DETAILS_INTERVAL = timedelta(seconds=60)
DETAILS_MEDIA_INTERVAL = timedelta(seconds=5)
MEDIA_UPDATE_DELAY_S = 0.5


class NSPanelCoordinator:
    """One panel, bound to its ESPHome device."""

    def __init__(self, hass: HomeAssistant, entry: NSPanelConfigEntry, profiles: ProfileStore) -> None:
        self.hass = hass
        self.entry = entry
        self.profiles = profiles
        self.device_id: str = entry.data[CONF_DEVICE_ID]
        self._prefix: str | None = None
        self.chips_on_button_pages = False  # firmware option chips_page_buttons (read from ESPHome)
        self._lock = asyncio.Lock()
        self._unsubs: list[Callable[[], None]] = []
        self._listeners: list[Callable[[], None]] = []
        self.compatibility: str = "unknown"
        self._available = False
        self.health = PanelHealth(hass, self.device_id, lambda: self.name)
        self.last_settings_sent: datetime | None = None
        self.last_event: datetime | None = None
        self.api_version: str | None = None
        self.tft_version: str | None = None  # of the custom firmware's display file, kept while the panel is offline
        self.errors = 0
        self.log: deque[dict[str, str]] = deque(maxlen=LOG_SIZE)
        self._hw_unsub: Callable[[], None] | None = None
        self._qr_unsub: Callable[[], None] | None = None
        self._climate_unsub: Callable[[], None] | None = None
        self._page_unsub: Callable[[], None] | None = None
        self._page_timers: list[Callable[[], None]] = []
        self._debounce: Callable[[], None] | None = None
        self.current_page: str | None = None
        # The entity of the details page the panel shows (for "Now on the panel").
        self.current_entity: str | None = None

    # ----- configuration -------------------------------------------------

    @property
    def profile_id(self) -> str | None:
        return self.entry.data.get(CONF_PROFILE_ID)

    @property
    def settings(self) -> dict[str, Any]:
        return s.merge_settings(
            self.profiles.get_settings(self.profile_id),
            self.entry.options.get(CONF_OVERRIDES, {}),
        )

    # ----- lifecycle -----------------------------------------------------

    async def async_start(self) -> None:
        self._unsubs.append(self.hass.bus.async_listen(ESPHOME_EVENT, self._handle_event, self._event_filter))
        self._unsubs.append(self.profiles.async_add_listener(self._profile_changed))
        panel_entities = [
            entry.entity_id
            for entry in er.async_entries_for_device(er.async_get(self.hass), self.device_id)
            if entry.platform == "esphome"
        ]
        if panel_entities:
            self._unsubs.append(async_track_state_change_event(self.hass, panel_entities, self._panel_state_changed))
        self._available = self._panel_online()
        self.health.online_changed(self._available)
        self._unsubs.append(async_dispatcher_connect(self.hass, SIGNAL_PANELS_UPDATED, self._check_firmware))
        self._unsubs.append(
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED,
                self._device_updated,
                self._own_device,
            )
        )
        self._check_firmware()
        await self.async_mark_settings_stale()
        self.entry.async_create_background_task(self.hass, self.async_read_esphome(), "nspanel_easy esphome options")

    async def async_read_esphome(self) -> dict[str, Any]:
        """Read the panel's ESPHome configuration; keep what the drawing needs (chips on the button pages)."""
        result = await esp.async_panel_config(self.hass, self.device_id, self._prefix)
        self.esphome_seen(result)
        return result

    @callback
    def esphome_seen(self, result: Mapping[str, Any]) -> None:
        """Remember the build options of the panel that change what it shows."""
        if result.get("status") == "ok":
            value = str((result.get("substitutions") or {}).get("chips_page_buttons", "false")).lower()
            self.chips_on_button_pages = value in ("true", "1", "yes", "on")

    # ----- availability --------------------------------------------------

    @property
    def prefix(self) -> str | None:
        """The ESPHome device name the panel's actions start with, once known."""
        return self._prefix

    @property
    def available(self) -> bool:
        return self._available

    def _panel_online(self) -> bool:
        for entry in er.async_entries_for_device(er.async_get(self.hass), self.device_id):
            if entry.platform != "esphome":
                continue
            state = self.hass.states.get(entry.entity_id)
            if state is not None and state.state != STATE_UNAVAILABLE:
                return True
        return False

    @callback
    def _panel_state_changed(self, _event: Event[EventStateChangedData]) -> None:
        online = self._panel_online()
        if online == self._available:
            return
        self._available = online
        if online:
            _LOGGER.info("NSPanel %s is back online", self.name)
        else:
            _LOGGER.info("NSPanel %s is offline", self.name)
        self._record("online" if online else "offline")
        self.health.online_changed(online)
        self._notify()

    # ----- listeners for entities ----------------------------------------

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()
        async_dispatcher_send(self.hass, SIGNAL_PANELS_UPDATED)

    @callback
    def _record(self, kind: str, detail: str = "", *, error: bool = False) -> None:
        """Keep the recent happenings of this panel for the diagnostics tab (newest first)."""
        if error:
            self.errors += 1
        self.log.appendleft(
            {
                "time": datetime.now(UTC).isoformat(),
                "kind": kind,
                "detail": detail,
                "level": "error" if error else "info",
            }
        )

    def diagnostics(self) -> dict[str, Any]:
        """What the diagnostics tab and the diagnostics download show of the runtime."""
        return {
            "available": self.available,
            "compatibility": self.compatibility,
            "prefix": self._prefix,
            "api_version": self.api_version,
            "last_event": self.last_event.isoformat() if self.last_event else None,
            "last_settings_sent": self.last_settings_sent.isoformat() if self.last_settings_sent else None,
            "errors": self.errors,
            "log": list(self.log),
        }

    @property
    def name(self) -> str:
        device = self._device()
        return (device.name_by_user or device.name or self.device_id) if device else self.device_id

    async def async_upload_display(self) -> str:
        """Put the display file on the panel. NSPanel Easy does that itself (its Update TFT button)."""
        return "not_supported"

    async def async_notify(self, message: Mapping[str, Any]) -> None:
        """Show a message (the `notify` action). NSPanel Easy has one message at a time, with title and text."""
        await self._call("notification_show", {"label": message["title"], "message": message["message"]}, 0)

    async def async_resync(self) -> None:
        """Ask the panel to request its settings again."""
        if self._resolve_prefix(None) is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="panel_not_connected",
                translation_placeholders={"panel": self.name},
            )
        await self.async_mark_settings_stale()

    @callback
    def _own_device(self, data: Mapping[str, Any]) -> bool:
        return bool(data.get("device_id") == self.device_id)

    @callback
    def _device_updated(self, _event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        self._check_firmware()

    @callback
    def _check_firmware(self) -> None:
        device = self._device()
        self.health.firmware_seen(device.sw_version if device else None)

    async def async_stop(self) -> None:
        self.health.stop()
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        for name in ("_hw_unsub", "_qr_unsub", "_climate_unsub"):
            if unsub := getattr(self, name):
                unsub()
                setattr(self, name, None)
        self._stop_page()

    @callback
    def _stop_page(self) -> None:
        """Stop following the entities of the page that was open."""
        for unsub in (self._page_unsub, self._debounce, *self._page_timers):
            if unsub:
                unsub()
        self._page_unsub = self._debounce = None
        self._page_timers = []

    def _state(self, entity_id: str) -> str | None:
        state = self.hass.states.get(entity_id)
        return state.state if state else None

    @callback
    def _track_hardware_buttons(self) -> None:
        """Keep the bars of the hardware buttons in step with their entities, as the blueprint does."""
        if self._hw_unsub:
            self._hw_unsub()
            self._hw_unsub = None
        hw = hardware_settings(self.settings)
        sides = {side: button_entity(hw[side]) for side in ("left", "right")}
        entities = sorted({e for e in sides.values() if e})
        if not entities:
            return

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            for side, entity in sides.items():
                if entity == event.data["entity_id"]:
                    value = int(button_on(hw[side], self._state))
                    self.entry.async_create_background_task(
                        self.hass,
                        self._call("component_val", {"page": "mem", "id": f"hw_bt_{side}", "val": value}, 0),
                        "nspanel_easy_hw_button_bar",
                    )

        self._hw_unsub = async_track_state_change_event(self.hass, entities, _changed)

    @callback
    def _event_filter(self, event_data: Mapping[str, Any]) -> bool:
        return event_data.get("device_id") == self.device_id

    @callback
    def _profile_changed(self, profile_id: str) -> None:
        if profile_id == self.profile_id:
            self.entry.async_create_background_task(
                self.hass, self.async_mark_settings_stale(), "nspanel_easy_settings_stale"
            )

    async def async_mark_settings_stale(self) -> None:
        """Tell the panel its settings changed; it then requests them itself."""
        if self._resolve_prefix(None) is None:
            return
        await self._call("component_val", {"page": "mem", "id": "settings_stale", "val": 1})

    # ----- helpers -------------------------------------------------------

    def _device(self) -> dr.DeviceEntry | None:
        return dr.async_get(self.hass).async_get(self.device_id)

    def _resolve_prefix(self, event_data: Mapping[str, Any] | None) -> str | None:
        name = (event_data or {}).get("device_name")
        if isinstance(name, str) and name:
            self._prefix = name
            return name
        if self._prefix:
            return self._prefix
        for entry in er.async_entries_for_device(er.async_get(self.hass), self.device_id):
            if entry.domain == "sensor" and entry.entity_id.endswith("_device_name"):
                state = self.hass.states.get(entry.entity_id)
                if state and state.state not in ("unknown", "unavailable", ""):
                    self._prefix = state.state
                    return state.state
        return None

    def _get_attr(self, entity_id: str, attribute: str) -> Any:
        state = self.hass.states.get(entity_id)
        return state.attributes.get(attribute) if state else None

    def _friendly_name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else ""

    def _panel_device_ids(self) -> list[str]:
        return [device.id for device in dr.async_get(self.hass).devices.values() if device.model in DEVICE_MODELS]

    def _service(self, action: str) -> str:
        """ESPHome names a device's actions with "-" in its name as "_" (nspanel-dev -> esphome.nspanel_dev_...)."""
        return f"{(self._prefix or '').replace('-', '_')}_{action}"

    async def _call(self, action: str, data: dict[str, Any], delay_ms: int | None = None) -> None:
        prefix = self._prefix
        if not prefix:
            return
        try:
            await self.hass.services.async_call("esphome", self._service(action), data, blocking=True)
        except HomeAssistantError as err:
            _LOGGER.warning("NSPanel %s: action %s failed: %s", prefix, action, err)
            self._record("action_failed", f"{action}: {err}", error=True)
        if delay_ms is None:
            delay_ms = DELAY_DEFAULT_MS
        if delay_ms:
            await asyncio.sleep(delay_ms / 1000)

    # ----- events --------------------------------------------------------

    async def _handle_event(self, event: Event[dict[str, Any]]) -> None:
        data = event.data
        if self._resolve_prefix(data) is None:
            return
        event_type = data.get("type")
        self.last_event = datetime.now(UTC)
        if data.get("api_version") is not None:
            self.api_version = str(data["api_version"])
        self._record("event", " ".join(str(v) for v in (event_type, data.get("step") or data.get("component")) if v))
        if not self._compatible(data):
            return
        if event_type == "boot":
            step = data.get("step")
            if step == "start":
                await self._send_blueprint_version()
            elif step in BOOT_SETTINGS_STEPS:
                async with self._lock:
                    await self._send_settings()
        elif event_type == "icon_names_request":
            await self._send_icon_names(data)
        elif event_type == "button_click":
            await self._handle_button_click(data)
        elif event_type == "page_changed":
            await self._page_changed(str(data.get("page") or ""), data)
        elif event_type == "action_call":
            await self._action_call(data)
        elif event_type == "generic":
            await self._generic(data)
        elif event_type == "home_value_format":
            for action, call_data in hv.decimals_calls(self.hass, self.settings):
                await self._call(action, call_data)

    async def _generic(self, data: Mapping[str, Any]) -> None:
        """Other panel events (blueprint "Other events"): light settings and the climate chip."""
        page, component = data.get("page"), data.get("component")
        entity = str(data.get("entity") or "")
        if page == "light" and component in ("rgb_color", "brightness_pct", "color_temp_kelvin"):
            if entity.startswith("light.") and "value" in data:
                await self._action_call(
                    {"action": "light.turn_on", "entity": entity, "key": component, "value": data["value"]}
                )
        elif page == hv.GRAPH_PAGE and component == "graph" and data.get("event") == "refresh":
            await self._graph_append(entity, data.get("value"))
        elif (
            page == PAGE_HOME
            and component == "climate"
            and data.get("value") == "release"
            and (climate := cl.climate_entity(self.settings))
        ):
            for action, call_data in d.show_calls(climate, PAGE_HOME):
                await self._call(action, call_data)

    async def _page_changed(self, page: str, data: Mapping[str, Any]) -> None:
        """Fill an entity page or details page when it opens, and keep it up to date while it is open."""
        self.current_page = page
        self._stop_page()
        entity = str(data.get("entity") or "")
        self.current_entity = entity or None
        if page == "climate" and not entity.startswith("climate."):
            # The climate page opened from the home page: the main climate entity, unless the panel runs it.
            climate = cl.climate_entity(self.settings)
            if not climate or cl.is_embedded(
                self.settings, panel_entities(self.hass, self.device_id, self.settings).get("thermostat")
            ):
                return
            entity = climate
            self.current_entity = climate
            await self._call("entity_details_show", {"entity": entity, "back_page": ""})
        if page in d.PAGES and s.is_entity(entity):
            await self._open_details(page, entity)
            return
        if page == PAGE_HOME:
            await self._send_climate_chip()
        if page in wp.WEATHER_PAGES:
            await self._send_weather_page(page)
        if page == ut.PAGE:
            await self._open_utilities()
            return
        if page == hv.GRAPH_PAGE:
            await self._open_graph(entity)
            return
        entities = page_entities(self.settings, page)
        if not entities:
            return
        await self._send_page(page, constructor=True)

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            if self.current_page == page:
                self.entry.async_create_background_task(
                    self.hass, self._send_page(page, constructor=False), "nspanel_easy_entity_page"
                )

        self._page_unsub = async_track_state_change_event(self.hass, entities, _changed)

    async def _run_actions(self, value: Any, name: str, event: Mapping[str, Any]) -> None:
        if not act.has_actions(value):
            return
        if error := await act.async_run(self.hass, value, f"NSPanel {self._prefix} {name}", event):
            _LOGGER.warning("NSPanel %s: own action of %s failed: %s", self._prefix, name, error)
            self._record("action_failed", f"{name}: {error}", error=True)
        else:
            self._record("button", f"own action {name}")

    async def _open_graph(self, entity: str) -> None:
        """Fill the graph page of a home value, and keep its current value up to date while it is open."""
        rules = (await async_get_preview_data(self.hass))["icon_rules"]
        calls = hv.config_calls(self.hass, self.settings, entity, lambda st, own: entity_icon(st, rules, own))
        if not calls:
            return
        for action, data in calls:
            await self._call(action, data)
        start, end = hv.period(dt_util.now())
        if (points := await hv.async_history(self.hass, entity, start, end)) is not None:
            await self._call("component_text_list", {"page": "mem", "id": "graph_history", "txt_list": points})

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            if self.current_page == hv.GRAPH_PAGE:
                self.entry.async_create_background_task(
                    self.hass, self._call(*hv.value_now(self.hass, self.settings, entity)), "nspanel_easy_graph"
                )

        self._page_unsub = async_track_state_change_event(self.hass, [entity], _changed)

    async def _graph_append(self, entity: str, since: Any) -> None:
        """The periods completed since the newest one the graph shows."""
        if self.current_page != hv.GRAPH_PAGE or hv.graph_value(self.settings, entity) is None:
            return
        try:
            start, end = hv.period(dt_util.now(), int(since))
        except (TypeError, ValueError):
            return
        if end <= start:
            return
        points = await hv.async_history(self.hass, entity, start, end)
        if points is not None and len(points) > 1:
            await self._call("component_text_list", {"page": "mem", "id": "graph_append", "txt_list": points})

    async def _open_utilities(self) -> None:
        """Fill the utilities page, and send a group again when one of its entities changes while it is open."""
        for action, data in ut.page_calls(self.hass, self.settings):
            await self._call(action, data)
        if not (watched := ut.entities(self.settings)):
            return

        async def _refresh(entity: str) -> None:
            for action, data in ut.page_calls(self.hass, self.settings, constructor=False, changed=entity):
                await self._call(action, data)

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            if self.current_page == ut.PAGE:
                self.entry.async_create_background_task(
                    self.hass, _refresh(event.data["entity_id"]), "nspanel_easy_utilities"
                )

        self._page_unsub = async_track_state_change_event(self.hass, watched, _changed)

    async def _open_details(self, page: str, entity: str) -> None:
        """Send the snapshot of a details page, and again on each change of its entities while it is open."""
        roles = d.roles(self.hass, page, entity)
        media = page == "media_player"
        if media:
            await self._update_entity(entity)  # polled players only refresh when asked
        await self._send_snapshot(page, roles, constructor=True, settled=False)

        def _refresh(settled: bool) -> None:
            self.entry.async_create_background_task(
                self.hass, self._send_snapshot(page, roles, constructor=False, settled=settled), "nspanel_easy_details"
            )

        debounce = self._timing(CONF_DETAILS_DEBOUNCE, DETAILS_DEBOUNCE_S, 0.001)

        @callback
        def _settle(_now: datetime) -> None:
            self._debounce = None
            _refresh(True)

        @callback
        def _debounced(_now: datetime) -> None:
            _refresh(False)
            # The fan page keeps a press pending until the entity is quiet again: one more pass, settled.
            self._debounce = async_call_later(self.hass, debounce, _settle) if page == "fan" else None

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            if self._debounce:
                self._debounce()
            self._debounce = async_call_later(self.hass, debounce, _debounced)

        @callback
        def _interval(_now: datetime) -> None:
            self.entry.async_create_background_task(
                self.hass, self._details_interval(page, roles), "nspanel_easy_details_interval"
            )

        self._page_unsub = async_track_state_change_event(self.hass, list(roles.values()), _changed)
        interval = (
            timedelta(seconds=self._timing(CONF_MEDIA_INTERVAL, DETAILS_MEDIA_INTERVAL.total_seconds(), 0.001))
            if media
            else timedelta(seconds=self._timing(CONF_DETAILS_INTERVAL, DETAILS_INTERVAL.total_seconds()))
        )
        self._page_timers.append(async_track_time_interval(self.hass, _interval, interval))
        await self._open_page_values(page, entity)

    async def _open_page_values(self, page: str, entity: str) -> None:
        """The values of the climate and water heater pages, kept up to date while the page is open."""
        if not (items := pv.page_values(self.settings, page, entity)):
            return
        rules = (await async_get_preview_data(self.hass))["icon_rules"]

        def icon(state: State | None, own: str) -> str:
            return entity_icon(state, rules, own)

        for item in items:
            for action, data in pv.value_calls(self.hass, self.settings, item, icon, constructor=True):
                await self._call(action, data)

        async def _send(changed: str) -> None:
            for item in items:
                if item["entity"] == changed:
                    for action, data in pv.value_calls(self.hass, self.settings, item, icon, constructor=False):
                        await self._call(action, data)

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            if self.current_page == page:
                self.entry.async_create_background_task(
                    self.hass, _send(event.data["entity_id"]), "nspanel_easy_page_values"
                )

        watched = list(dict.fromkeys(item["entity"] for item in items))
        self._page_timers.append(async_track_state_change_event(self.hass, watched, _changed))

    async def _details_interval(self, page: str, roles: Mapping[str, str]) -> None:
        """Fallback refresh; a media player is polled and only sent when the poll brought something new."""
        if page == "media_player":
            before = self.hass.states.get(roles["main"])
            await self._update_entity(roles["main"])
            after = self.hass.states.get(roles["main"])
            if before is not None and after is not None and after.last_updated == before.last_updated:
                return
        await self._send_snapshot(page, roles, constructor=False, settled=True)

    async def _update_entity(self, entity_id: str) -> None:
        try:
            await self.hass.services.async_call(
                "homeassistant", "update_entity", {"entity_id": entity_id}, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.debug("NSPanel %s: update of %s failed: %s", self._prefix, entity_id, err)

    async def _send_snapshot(self, page: str, roles: Mapping[str, str], *, constructor: bool, settled: bool) -> None:
        compact = bool(self.settings.get(CONF_COMPACT_UNITS))
        action, data = d.snapshot_call(
            self.hass, page, roles, constructor=constructor, settled=settled, compact=compact
        )
        await self._call(action, data)

    async def _action_call(self, data: Mapping[str, Any]) -> None:
        """What the user does on a details page (blueprint "NSPanel action call")."""
        calls = d.action_call(self.hass, data)
        if not calls:
            self._record("action_refused", str(data.get("action") or ""), error=True)
            return
        for domain, service, service_data in calls:
            try:
                await self.hass.services.async_call(domain, service, service_data, blocking=True)
            except HomeAssistantError as err:
                _LOGGER.warning("NSPanel %s: %s.%s failed: %s", self._prefix, domain, service, err)
                self._record("action_failed", f"{domain}.{service}: {err}", error=True)
                return
        self._record("details", f"{calls[-1][0]}.{calls[-1][1]} {calls[-1][2].get('entity_id')}")
        if calls[0][0] == "media_player":
            await asyncio.sleep(self._timing(CONF_MEDIA_DELAY, MEDIA_UPDATE_DELAY_S, 0.001))
            await self._update_entity(str(calls[0][2]["entity_id"]))

    async def _send_weather_page(self, page: str) -> None:
        weather = s.resolve_weather(self.settings, sorted(self.hass.states.async_entity_ids("weather")))
        kind, forecast = await wp.async_forecast(self.hass, weather) if weather else (None, [])
        for action, data in wp.page_calls(self.hass, self.settings, page, weather, kind, forecast, dt_util.now()):
            await self._call(action, data)

    async def _send_page(self, page: str, *, constructor: bool) -> None:
        rules = (await async_get_preview_data(self.hass))["icon_rules"]
        for action, data in page_calls(
            self.hass, self.settings, page, lambda st, own: entity_icon(st, rules, own), constructor=constructor
        ):
            await self._call(action, data)

    async def _send_climate_chip(self) -> None:
        cfg = self.settings
        entity = cl.climate_entity(cfg)
        thermostat = panel_entities(self.hass, self.device_id, self.settings).get("thermostat")
        if chip := cl.chip_call(cfg, self.hass.states.get(entity) if entity else None, thermostat):
            await self._call(*chip)

    @callback
    def _track_climate(self) -> None:
        """Keep the climate chip in step with the climate entity, as the blueprint does."""
        if self._climate_unsub:
            self._climate_unsub()
            self._climate_unsub = None
        if not (entity := cl.climate_entity(self.settings)):
            return

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            self.entry.async_create_background_task(self.hass, self._send_climate_chip(), "nspanel_easy_climate_chip")

        self._climate_unsub = async_track_state_change_event(self.hass, [entity], _changed)

    @callback
    def _track_qrcode(self) -> None:
        """Send the QR code again when its entity changes, as the blueprint does."""
        if self._qr_unsub:
            self._qr_unsub()
            self._qr_unsub = None
        entity = (self.settings.get(CONF_QRCODE) or {}).get("entity")
        if not s.is_entity(entity):
            return

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            if qrcode := qrcode_call(self.hass, self.settings):
                self.entry.async_create_background_task(self.hass, self._call(*qrcode), "nspanel_easy_qrcode")

        self._qr_unsub = async_track_state_change_event(self.hass, [str(entity)], _changed)

    def _compatible(self, data: Mapping[str, Any]) -> bool:
        device = self._device()
        result = check(
            parse_firmware_version(device.sw_version if device else None),
            parse_api_version(data.get("api_version")),
        )
        issue_id = f"version_{self.device_id}"
        new_state = "compatible" if result.ok else str(result.reason)
        if new_state != self.compatibility:
            self.compatibility = new_state
            self._record("compatibility", new_state, error=not result.ok)
            self._notify()
        if result.ok:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return True
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key=result.reason or "firmware_unknown",
            translation_placeholders={"panel": self.name},
        )
        return False

    async def _send_blueprint_version(self) -> None:
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "ver_blueprint", "txt_list": [COMPAT_BLUEPRINT_VERSION]},
            DELAY_BOOT_MS,
        )

    def _sun_coordinates(self) -> list[str]:
        """The coordinates of the sun zone (blueprint: sun_zone), else of the home."""
        zone = self.hass.states.get(str(self.settings.get(CONF_SUN_ZONE) or ""))
        if zone is not None:
            latitude, longitude = zone.attributes.get("latitude"), zone.attributes.get("longitude")
            if isinstance(latitude, (int, float)) and isinstance(longitude, (int, float)):
                return [str(latitude), str(longitude)]
        return [str(self.hass.config.latitude), str(self.hass.config.longitude)]

    def _timing(self, key: str, default: float, scale: float = 1.0) -> float:
        """A timing option of the settings (milliseconds or seconds), else the blueprint's default."""
        value = self.settings.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
            return float(value) * scale
        return default

    async def _send_settings(self) -> None:
        """Everything the blueprint's "Boot init" sends, for the supported pages."""
        cfg = self.settings
        await self._send_blueprint_version()

        # Sun position, for the day and night weather pictures
        await self._call(
            "component_text_list",
            {
                "page": "mem",
                "id": "sun_coordinates",
                "txt_list": self._sun_coordinates(),
            },
        )

        # API subscriptions
        weather = s.resolve_weather(cfg, sorted(self.hass.states.async_entity_ids("weather")))
        own = panel_entities(self.hass, self.device_id, cfg)
        thermostat_state = self.hass.states.get(own["thermostat"]) if own.get("thermostat") else None
        bindings = (
            s.build_bindings(cfg, weather, self._get_attr)
            + home_button_bindings(cfg)
            + cl.climate_button_bindings(cfg)
            + screen.wake_up_bindings(cfg)
            + cl.calibration_bindings(cfg, own, thermostat_state is not None)
        )
        push_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        for binding in bindings:
            payload = s.subscribe_payload(
                binding, push_id, self._get_attr, _rgb(cfg.get(CONF_ICON_COLOR_ON)), _rgb(cfg.get(CONF_ICON_COLOR_OFF))
            )
            await self._call("api_subscribe", payload)
        await self._call("api_subscribe_end", {"push_id": push_id, "count": len(bindings)})

        for payload in s.buttons_setup_payloads(cfg, self._friendly_name):
            await self._call("buttons_setup", payload)
        # Which button pages are in use: without this the panel does not swipe to them.
        await self._call(
            "component_text_list", {"page": "mem", "id": "command", "txt_list": s.button_pages_mask_command(cfg)}
        )

        # Home page buttons, relays and hardware buttons; the panel needs these to call itself ready.
        relays = panel_entities(self.hass, self.device_id, self.settings)
        for action, data in boot_calls(cfg, relays, self._state, self._get_attr):
            await self._call(action, data, DELAY_BOOT_MS)
        self._track_hardware_buttons()

        # Entity pages, the home page entities icon and the QR code.
        for action, data in entity_boot_calls(cfg):
            await self._call(action, data, DELAY_BOOT_MS)
        if qrcode := qrcode_call(self.hass, cfg):
            await self._call(*qrcode, DELAY_BOOT_MS)
        self._track_qrcode()

        # Climate: chip, climate page, the panel's own thermostat.
        thermostat = relays.get("thermostat")
        name = self._friendly_name(cl.climate_entity(cfg)) if cl.climate_entity(cfg) else ""
        for action, data in cl.boot_calls(cfg, thermostat, name):
            await self._call(action, data, DELAY_BOOT_MS)
        await self._send_climate_chip()
        self._track_climate()

        await self._call(*ut.boot_call(cfg), DELAY_BOOT_MS)
        for action, data in hv.boot_calls(self.hass, cfg):
            await self._call(action, data, DELAY_BOOT_MS)

        # Screensaver, notification icon and home page display options.
        indoor = str(cfg.get(CONF_INDOOR_TEMP) or "")
        embedded_indoor = not indoor or indoor == relays.get("temperature")
        for action, data in screen.boot_calls(cfg, embedded_indoor, self._friendly_name):
            await self._call(action, data, DELAY_BOOT_MS)

        # Date and time
        await self._call(
            "component_color", {"page": "mem", "id": "date_color", "color": cfg[CONF_DATE_COLOR]}, DELAY_BOOT_MS
        )
        await self._call(
            "component_color", {"page": "mem", "id": "time_color", "color": cfg[CONF_TIME_COLOR]}, DELAY_BOOT_MS
        )
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "date_format", "txt_list": [cfg[CONF_DATE_FORMAT]]},
            DELAY_BOOT_MS,
        )
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "time_format", "txt_list": [cfg[CONF_TIME_FORMAT]]},
            DELAY_BOOT_MS,
        )
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "units_separator", "txt_list": ["none" if cfg[CONF_COMPACT_UNITS] else "space"]},
            DELAY_BOOT_MS,
        )
        # Global settings
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "decimal_separator", "txt_list": [str(cfg[CONF_DECIMAL_SEPARATOR])]},
            DELAY_BOOT_MS,
        )
        await self._call(
            "component_text_list",
            {"page": "mem", "id": "temp_unit", "txt_list": [str(cfg[CONF_TEMPERATURE_UNIT])]},
            DELAY_BOOT_MS,
        )
        await self._call(
            "component_val", {"page": "mem", "id": "button_back_font", "val": int(cfg[CONF_BACK_FONT])}, DELAY_BOOT_MS
        )

        # End of settings: the panel count and this panel's position
        await self._call(
            "component_val",
            {
                "page": "mem",
                "id": "settings_end",
                "val": s.settings_end_value(self.device_id, self._panel_device_ids()),
            },
        )
        self.last_settings_sent = datetime.now(UTC)
        self._record("settings_sent", f"{len(bindings)} subscriptions")
        self._notify()

    async def _send_icon_names(self, data: Mapping[str, Any]) -> None:
        try:
            start, count = int(data.get("start", 0)), int(data.get("count", 0))
        except (TypeError, ValueError):
            return
        block = icon_names_block(start, count)
        if block is None:
            return
        total, names = block
        await self._call("api_subscribe_icon_names", {"start": start, "total": total, "names": names}, 0)

    async def _show_details(self, entity_id: str, back: str, name: str, icon: str) -> None:
        """Open the details page of an entity on the panel."""
        for action_name, call_data in d.show_calls(entity_id, back, name, icon):
            await self._call(action_name, call_data)
        self._record("details", f"open {entity_id}")

    def _remote_component(self, page: str, name: str) -> str | None:
        return remote_component(page, name)

    def _remote_page(self, page: str) -> str:
        """The page of the settings behind a drawn page."""
        return page

    async def async_remote_tap(self, page: str, name: str, hold: bool) -> dict[str, Any]:
        """A tap on the drawn screen of the NSPanels page, carried out as the same tap on the panel would be.

        The real panel stays on its page: where the panel would open a details page, the browser shows Home
        Assistant's more-info dialog instead.
        """
        component = self._remote_component(page, name)
        if component is None:
            return {"kind": "none"}
        if component.startswith("page:"):
            return {"kind": "page", "page": component[len("page:") :]}
        data = {
            "page": self._remote_page(page),
            "component": component,
            "command": "long_click" if hold else "short_click",
        }
        return await self._handle_button_click(data, remote=True) or {"kind": "none"}

    async def _handle_button_click(self, data: Mapping[str, Any], *, remote: bool = False) -> dict[str, Any] | None:
        """A click on the panel (or, with remote, on the drawn screen of the NSPanels page)."""
        command = data.get("command")
        if command not in ("short_click", "long_click", "double_click"):
            return None
        page, component = str(data.get("page", "")), str(data.get("component", ""))
        cfg = self.settings
        hardware = component in ("hw_bt_left", "hw_bt_right")
        climate_button = cl.find_climate_button(cfg, page, component)
        button = (
            s.find_button(cfg, page, component)
            or hardware_button(cfg, component)
            or s.find_home_button(cfg, page, component)
            or climate_button
        )
        if button is None:
            return None
        # Own actions (blueprint "custom action"): double click and hold of the hardware buttons, and the hold of
        # the climate page buttons and of a button with its own, replace the default; a click runs its own in addition.
        if command == "double_click":
            if hardware:
                await self._run_actions(button.get("double_click_action"), f"{component} double click", data)
            return None
        if command == "long_click" and (
            button.get("hold_select") == act.HOLD_CUSTOM
            if hardware
            else climate_button is not None or button.get("hold_action")
        ):
            await self._run_actions(button.get("hold_action"), f"{component} hold", data)
            return {"kind": "actions"}
        if command == "short_click" and hardware:
            await self._run_actions(button.get("click_action"), f"{component} click", data)
        if not s.is_entity(button.get("entity")):
            return {"kind": "actions"} if button.get("click_action") or button.get("action") else None
        relays = panel_entities(self.hass, self.device_id, self.settings)
        own_relay = hardware and button["entity"] == relays.get("relay1" if component == "hw_bt_left" else "relay2")
        if own_relay and not remote:
            return None  # the panel switches its own relay (local control)
        entity_id = button["entity"]
        state = self.hass.states.get(entity_id)
        if state is None or state.state == "unavailable":
            return {"kind": "unavailable", "entity": entity_id}
        # The hardware buttons are not affected by the tap behaviour.
        tap = d.TAP_TOGGLE if hardware else str(cfg.get(d.CONF_TAP_BEHAVIOR) or d.TAP_TOGGLE)
        if d.has_details(state) and (command == "long_click" or d.tap_opens_details(state, tap)):
            if remote:  # the real panel stays where it is; the browser shows the entity instead
                return {"kind": "more_info", "entity": entity_id}
            back = page if page in BUTTON_PAGES else PAGE_HOME
            await self._show_details(entity_id, back, str(button.get("name") or ""), str(button.get("icon") or ""))
            return None
        if command != "short_click":
            return {"kind": "more_info", "entity": entity_id} if remote else None
        if not hardware:
            await self._run_actions(button.get("action"), f"{page} {component} click", data)
        action = s.short_click_action(
            entity_id,
            state.state,
            int(state.attributes.get("supported_features", 0) or 0),
            str(cfg.get(CONF_AUTOMATION_ACTION) or "toggle"),
        )
        domain, service = action.split(".")
        try:
            await self.hass.services.async_call(domain, service, {"entity_id": entity_id}, blocking=True)
        except HomeAssistantError as err:
            _LOGGER.warning("NSPanel %s: %s on %s failed: %s", self._prefix, action, entity_id, err)
            self._record("action_failed", f"{action} {entity_id}: {err}", error=True)
            return {"kind": "failed", "entity": entity_id, "error": str(err)}
        self._record("button", f"{action} {entity_id}" + (" (NSPanels page)" if remote else ""))
        return {"kind": "done", "action": action, "entity": entity_id}

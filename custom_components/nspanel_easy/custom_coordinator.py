"""The coordinator for a panel with the NSPanel custom firmware (github.com/wizzard722/nspanel-custom-firmware).

It reuses the NSPanel Easy coordinator for everything that does not depend on the firmware (profiles, availability,
health, the button logic) and speaks the custom firmware's own small API for the rest (ADR 0023).
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

import voluptuous as vol
from homeassistant.components import persistent_notification
from homeassistant.const import EVENT_SERVICE_REGISTERED
from homeassistant.core import CoreState, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from . import custom_alarm as ca
from . import custom_covers as cc
from . import custom_details as cd
from . import custom_firmware as cf
from . import custom_preview, custom_release, ha_icons, screen
from . import custom_roomcontrol as rc
from . import custom_roompages as rp
from . import custom_screens as cs
from . import custom_wakeups as cw
from . import home_values as hv
from . import settings as s
from . import utilities as ut
from . import weather_pages as wp
from .actions import HOLD_CUSTOM
from .const import CUSTOM_HOME_PLACES, DOMAIN, HOME_VALUE_COUNT
from .coordinator import NSPanelCoordinator
from .entity_pages import UNAVAILABLE, format_value
from .panel_hardware import ON_STATES, hardware_button, icon_char
from .preview import panel_entities
from .services import EVENT_MESSAGE_CLOSED
from .utilities import rgb565

_LOGGER = logging.getLogger(__name__)
DETAILS_PAGE = "30"  # page number of the details page in the page event
# The page on which the details of an entity are shown: climate and media have their own (ADR 0035)
OWN_PAGE_NAMES = {"climate": "climate", "media": "media_player"}
OWN_PAGES = {"climate": cs.CLIMATE_PAGE, "media_player": cs.MEDIA_PAGE}
TIMER_PAGE = "34"
HOLD_IDLE_S = 10  # back to home this long after the hardware buttons were last used on a lamp's page (ADR 0046)
DETAIL_SENSOR, PAGE_SENSOR = OPEN_PAGE_SENSORS = ("_detailed_entity", "_current_page")  # what the panel has open
TFT_SENSOR = "_tft_version"
SLIDER_CHECK_S = 2  # after a touch of the slider: the value the fan really took, also when its state did not change
ALARM_CHECK_S = 4  # an alarm that did not react by then has refused the mode or the code
SETTLE_S = 5  # after a reconnect or a change of RoomControl: one configuration for everything that comes with it


class CustomPanelCoordinator(NSPanelCoordinator):
    """One panel with the custom firmware."""

    event_type = cf.CUSTOM_EVENT

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._state_unsub: Callable[[], None] | None = None
        self._slots: dict[str, list[tuple[int, int]]] = {}
        self._slot_icons: dict[tuple[int, int], str] = {}  # as last sent
        self._slot_slides: dict[tuple[str, int, int], dict[str, Any]] = {}  # as last sent
        self._dim_wanted: dict[str, int] = {}  # lamp being dimmed -> the brightness asked for last
        self._config_version = 0
        self._icons: ha_icons.Icons | None = None
        self._rows: dict[str, list[tuple[int, int, Mapping[str, Any]]]] = {}
        self._details: tuple[str, str] | None = None  # entity and own icon of the details page shown
        self._details_name = ""  # the button's own name for that entity
        self._holds: set[str] = set()  # hardware buttons whose hold opened a lamp's page
        self._details_unsub: Callable[[], None] | None = None
        self._utilities: dict[str, list[int]] = {}
        self._wake: set[str] = set()
        self._dark = False  # the alarm keeps the screen off on motion
        self._clocks: set[str] = set()
        self._sources: set[str] = set()  # RoomControl's entities behind pages of text
        self._ringing: set[str] = set()
        self._wakeups_lock = asyncio.Lock()  # one tap after the other, in the order of the panel
        self._wakeups_sent: list[cf.Call] = []
        self._wakeup_draft: cw.Draft | None = None
        self._graph_unsub: Callable[[], None] | None = None
        self._graph: Mapping[str, Any] | None = None  # the home value of the graph opened last
        self._timer: tuple[str, int, datetime] | None = None  # state, seconds left, and when the panel said so
        self._stopwatch: tuple[str, int, datetime] | None = None  # the same, with the seconds measured
        self._layer: dict[str, Any] = {}  # the settings of RoomControl's pages, as last sent
        self._layer_sent: list[cf.Call] = []
        self._smoke_entity = self._room_light = ""
        self._smoke = False  # the panel got the smoke alarm message
        self._resend_unsub: Callable[[], None] | None = None
        self._away_since: datetime | None = None

    @property
    def settings(self) -> dict[str, Any]:
        """The effective settings, with RoomControl on the free pages (ADR 0037)."""
        return rp.apply(self.hass, super().settings, self._area_id())

    async def async_start(self) -> None:
        self._unsubs.append(self.hass.bus.async_listen(cf.CUSTOM_EVENT, self._handle_event, self._event_filter))
        self._unsubs.append(self.profiles.async_add_listener(self._profile_changed))
        self._unsubs.append(
            self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._clocks_updated, self._is_clock_update)
        )
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_SERVICE_REGISTERED, self._clocks_updated, self._is_clock_action)
        )
        panel_entities_ids = [
            entry.entity_id
            for entry in er.async_entries_for_device(er.async_get(self.hass), self.device_id)
            if entry.platform == "esphome"
        ]
        if panel_entities_ids:
            self._unsubs.append(
                async_track_state_change_event(self.hass, panel_entities_ids, self._panel_state_changed)
            )
        self._unsubs.append(self.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._roomcontrol_updated))
        self._unsubs.append(
            self.hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._device_changed, self._own_device)
        )
        self.tft_version = self._own_sensor(TFT_SENSOR) or None
        self._available = self._panel_online()
        self.health.online_changed(self._available)
        if self.hass.state is CoreState.running:
            await self.async_mark_settings_stale()
        else:  # while Home Assistant starts, the panel keeps what it shows: most entities are not there yet
            self._unsubs.append(async_at_started(self.hass, self._started))

    async def _started(self, _hass: HomeAssistant) -> None:
        await self.async_mark_settings_stale()

    @callback
    def _panel_state_changed(self, event: Event[EventStateChangedData]) -> None:
        """Back online: what changed while the panel was away has not reached it."""
        was = self._available
        super()._panel_state_changed(event)
        old, new = event.data["old_state"], event.data["new_state"]
        if (
            event.data["entity_id"].endswith(TFT_SENSOR)
            and new is not None
            and new.state not in cf.UNAVAILABLE
            and new.state != self.tft_version
        ):
            self.tft_version = new.state
            self._notify()
        if (
            self.last_settings_sent is not None
            and event.data["entity_id"].endswith(OPEN_PAGE_SENSORS)
            and new is not None
            and new.state not in cf.UNAVAILABLE
            and (old is None or old.state in cf.UNAVAILABLE)
        ):  # the configuration was sent before the panel said what is open
            self.entry.async_create_background_task(self.hass, self._refresh_open_page(), "nspanel_custom_open_page")
        if was and not self._available:
            self._away_since = datetime.now(UTC)
        elif self._available and not was and self.hass.state is CoreState.running:
            self._resend_later(self._away_since)
            self.entry.async_create_background_task(self.hass, self._send_smoke(), "nspanel_custom_smoke")

    @callback
    def _resend_later(self, since: datetime | None = None) -> None:
        """Send the configuration in a moment, unless the panel got it after `since` (it asks for it when it starts)."""
        if self._resend_unsub:
            self._resend_unsub()
        since = since or datetime.now(UTC)

        async def _resend(_now: datetime) -> None:
            self._resend_unsub = None
            if self.last_settings_sent is None or self.last_settings_sent < since:
                await self.async_mark_settings_stale()

        self._resend_unsub = async_call_later(self.hass, SETTLE_S, _resend)

    @callback
    def _device_changed(self, event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        """The panel moved to another room, or got other firmware (the page shows its version)."""
        if event.data["action"] != "update":
            return
        if "area_id" in event.data["changes"]:
            self._resend_later()
        if "sw_version" in event.data["changes"]:
            self._notify()

    @callback
    def _roomcontrol_updated(self, _event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """RoomControl got other entities, or other names: only then the pages are sent again."""
        if self.last_settings_sent is not None and rp.layer(self.settings) != self._layer:
            self._resend_later()

    async def async_stop(self) -> None:
        self._stop_tracking()
        self._stop_details()
        self._stop_graph()
        if self._resend_unsub:
            self._resend_unsub()
            self._resend_unsub = None
        await super().async_stop()

    @callback
    def _check_firmware(self) -> None:
        """The NSPanel Easy release check does not apply to this firmware."""

    @callback
    def _track_hardware_buttons(self) -> None:
        """The custom firmware has no bars for the hardware buttons."""

    def _compatible(self, data: Mapping[str, Any]) -> bool:
        api = str(data.get("api_version") or "")
        ok = api in cf.CUSTOM_API_VERSIONS
        new_state = "compatible" if ok else "api_unsupported"
        if new_state != self.compatibility:
            self.compatibility = new_state
            self._record("compatibility", f"{new_state} (API {api or '?'})", error=not ok)
            self._notify()
        issue_id = f"version_{self.device_id}"
        if ok:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        else:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="custom_api_unsupported",
                translation_placeholders={"panel": self.name, "api": api or "?"},
            )
        return ok

    async def async_mark_settings_stale(self) -> None:
        """A profile changed: send the configuration again, live (no restart of the panel)."""
        if self._resolve_prefix(None) is None:
            return
        async with self._lock:
            await self._send_config()

    async def _handle_event(self, event: Event[dict[str, Any]]) -> None:
        data = event.data
        if self._resolve_prefix(data) is None:
            return
        event_type = data.get("type")
        self.last_event = datetime.now(UTC)
        if data.get("api_version") is not None:
            self.api_version = str(data["api_version"])
        self._record("event", " ".join(str(v) for v in (event_type, data.get("page"), data.get("slot")) if v))
        if not self._compatible(data):
            return
        if event_type == "boot":
            self._timer = self._stopwatch = None
            self._smoke = False
        if event_type in ("boot", "config_request"):
            async with self._lock:
                await self._send_config()
        elif event_type == "tap" and str(data.get("page")) == str(cf.TAP_PAGE_VALUES):
            await self._value_tap(data)
        elif event_type == "tap" and (key := cf.row_action(self.settings, data)):
            await self._ask(key)
        elif event_type == "tap" and str((row := cf.tapped_row(self.settings, data)).get("entity")).startswith(
            "climate."
        ):
            if self._state(str(row["entity"])) not in (None, "unavailable"):
                await self._show_details(
                    str(row["entity"]), "home", str(row.get("name") or ""), str(row.get("icon") or "")
                )
        elif event_type == "hw_button" and await self._hold(data):
            pass
        elif event_type in ("tap", "hw_button"):
            if (click := cf.click_data(data)) is not None:
                await self._handle_button_click(click)
        elif event_type == "dim":
            await self._dim(data)
        elif event_type == "cover":
            await self._move_cover(data)
        elif event_type == "page":
            self.current_page = str(data.get("page") or "")
            if self._details and self.current_page != self._own_page(self._details[0], DETAILS_PAGE):
                self._stop_details()
            if self.current_page != cf.GRAPH_PAGE:
                self._stop_graph()
            if self._timer and self._timer[0] == "finished" and self.current_page != TIMER_PAGE:
                self._timer = None  # leaving the page is a touch, which silences the timer
        elif event_type == "detail":
            await self._detail_tap(data)
        elif event_type == "alarm":
            await self._alarm_mode(data)
        elif event_type == "wakeup":
            await self._wakeup_event(data)
        elif event_type in ("timer", "stopwatch"):
            self._record(event_type, f"{data.get('state') or ''} {data.get('seconds') or ''}".strip())
            self._clock_changed(event_type, data)
            if (event_type, data.get("state")) == ("timer", "finished"):
                self._timer_notification()
        elif event_type == "notify_closed":
            await self._message_closed(data)
            self._record("notification", f"{data.get('notify_id') or ''} {data.get('reason') or ''}".strip())
            self.hass.bus.async_fire(
                EVENT_MESSAGE_CLOSED,
                {
                    "device_id": self.device_id,
                    "panel": self.name,
                    "id": str(data.get("notify_id") or ""),
                    "reason": str(data.get("reason") or ""),
                },
            )

    @callback
    def _clock_changed(self, kind: str, data: Mapping[str, Any]) -> None:
        try:
            seconds = max(0, int(data.get("seconds") or 0))
        except (TypeError, ValueError):
            return
        state = str(data.get("state") or "")
        if state == "changed":  # the time was set on the panel, which can be while it runs (firmware ADR 0044)
            state = "" if not seconds else "started" if self._timer and self._timer[0] == "started" else "paused"
        if kind == "timer":
            self._timer = (state, seconds, dt_util.utcnow())
        else:
            self._stopwatch = (state, seconds, dt_util.utcnow())

    @callback
    def _timer_notification(self) -> None:
        """Tell it in Home Assistant too; the next time on this panel replaces the message."""
        texts = custom_preview.TIMER_TEXTS.get(self._language(), custom_preview.TIMER_TEXTS["en"])
        persistent_notification.async_create(
            self.hass, f"{self.name}: {texts['finished']}", texts["title"], f"{DOMAIN}_timer_{self.device_id}"
        )
        for phone in self.settings.get(cf.CONF_TIMER_PHONES) or []:  # one by one: a phone that is gone stops no other
            action = {
                "domain": "mobile_app",
                "type": "notify",
                "device_id": phone,
                "title": texts["title"],
                "message": f"{self.name}: {texts['finished']}",
                "data": {"ttl": 0, "priority": "high"},  # Android: now, also while the phone sleeps
            }
            self.entry.async_create_background_task(
                self.hass, self._run_actions(action, "kitchen timer on phone", {}), "nspanel_custom_timer_phone"
            )

    @property
    def kitchen_timer(self) -> tuple[str, int]:
        """The state and the seconds left. The panel counts by itself and only reports changes (firmware ADR 0032)."""
        if self._timer is None:
            return ("", 0)
        state, seconds, since = self._timer
        if state == "started":
            seconds = max(0, seconds - int((dt_util.utcnow() - since).total_seconds()))
        return (state, seconds)

    @property
    def stopwatch(self) -> tuple[str, int]:
        """The state and the seconds measured; the panel counts by itself (firmware ADR 0044)."""
        if self._stopwatch is None:
            return ("", 0)
        state, seconds, since = self._stopwatch
        return (state, seconds + (int((dt_util.utcnow() - since).total_seconds()) if state == "started" else 0))

    async def _send_config(self) -> None:
        cfg = self.settings
        weather = s.resolve_weather(cfg, sorted(self.hass.states.async_entity_ids("weather")))
        self._config_version += 1
        relays = panel_entities(self.hass, self.device_id, cfg)
        tiles = self._has_tiles()
        self._icons = await ha_icons.async_load(self.hass)
        calls = cf.config_calls(
            cfg,
            weather,
            self._state,
            self._get_attr,
            self._icon,
            self._friendly_name,
            str(self._config_version),
            relays,
            self._decimals,
            self._room(),
            self._format if tiles else None,
            bool(ca.dims(cfg, self._state)) and not self._has_action("night_now"),
        )
        for action, data in self._known(calls[:-1]):  # config_done last, after the pages
            await self._call(action, data, 0)
        for extra in (cf.home_places_call(cfg), cf.relay_fallback_call(cfg)):
            if self._has_action(extra[0]):
                await self._call(*extra, 0)
        self._slot_icons = {(d["page"], d["slot"]): d["icon"] for action, d in calls if action == "slot"}
        if self._has_action("slot_relay"):
            for action, data in cf.slot_relay_calls(cfg, relays):
                await self._call(action, data, 0)
        await self._send_slides(cfg, force=True)
        if tiles:
            await self._send_tile_texts(cfg)
            for entity, domain in ((cs.ring_climate(cfg, relays), "climate"), (cs.media_entity(cfg), "media_player")):
                await self._call(*self._own_page_call(entity, domain), 0)
        self._layer = rp.layer(cfg)
        rows, utilities = self._text_page_calls(cfg)
        self._layer_sent = [*rows, *utilities]
        for action, data in rows:
            await self._call(action, data, 0)
        await self._send_weather(cfg, weather)
        await self._call(*cf.qrcode_call(cfg, self._qr_value(cfg)), 0)
        qrcode_button = cf.qrcode_button_call(cfg)
        if self._has_action(qrcode_button[0]):
            await self._call(*qrcode_button, 0)
        for action, data in utilities:
            await self._call(action, data, 0)
        if alarm := ca.alarm_entity(cfg):
            await self._send_alarm(alarm)
        elif self._has_action("alarm"):  # without a title the page leaves the panel, which keeps it otherwise
            await self._call(*ca.alarm_call("", None, {}, self._language()), 0)
        if self._has_action(ca.BUTTON_ACTION):
            await self._call(*ca.button_call(cfg), 0)
        if alarm:
            await self._resume_alarm(alarm)
        stopwatch = cf.stopwatch_call(cfg)
        if self._has_action(stopwatch[0]):
            await self._call(*stopwatch, 0)
        if self._has_action("night_now") and (dimmed := ca.dims(cfg, self._state)) is not None:
            await self._call("night_now", {"enabled": dimmed}, 0)
        await self._send_wakeups(force=True)
        await self._refresh_open_page()
        await self._call(*calls[-1], 0)
        self._track_states(cfg, weather)
        await self._send_smoke()
        self.last_settings_sent = datetime.now(UTC)
        self._record("settings_sent", f"{len(calls)} actions")
        self._notify()

    # ----- RoomControl's own pages and messages (ADR 0037) -----

    def _text_page_calls(self, cfg: Mapping[str, Any]) -> tuple[list[cf.Call], list[cf.Call]]:
        """The entity pages and the utilities page."""
        return (
            cf.entity_page_calls(cfg, self._icon, self._format, self._friendly_name),
            cf.utilities_calls(cfg, self._state, self._get_attr, self._decimals),
        )

    async def _send_text_pages(self) -> None:
        """What changed on the pages with RoomControl's texts."""
        async with self._lock:
            rows, utilities = self._text_page_calls(self.settings)
            before, self._layer_sent = self._layer_sent, [*rows, *utilities]
            for call in self._layer_sent:
                if call not in before:
                    await self._call(*call, 0)

    async def _send_smoke(self) -> None:
        """The smoke alarm of RoomControl as a message, once; and that it is over."""
        if not self._smoke_entity or not self._available:  # away: it gets the message when it is back
            return
        cfg = self.settings
        status = rp.smoke_status(self.hass.states.get(self._smoke_entity))
        active = bool(status.get("active"))
        if active == self._smoke or not status:  # without a status RoomControl is away: that is not "safe"
            return
        self._smoke = active
        await self.async_notify(rp.smoke_message(self.hass, status, cfg) if active else rp.safe_message(cfg))

    async def _ask(self, key: str) -> None:
        """An action for the whole house asks first."""
        label = rp.text(key, self.settings)
        if key == rp.ALL_OFF:
            label += f" ({rp.text('not_lights', self.settings)})"
        await self.async_notify(cf.confirm_message(label, rp.CONFIRM_PAGE, key, self._language()))

    async def _run_action(self, key: str) -> None:
        if (found := rp.action(self.hass, key)) is None:
            return
        domain, service, entities = found
        try:
            await self.hass.services.async_call(domain, service, {"entity_id": entities}, blocking=True)
        except HomeAssistantError as err:
            self._record("action_failed", f"{domain}.{service}: {err}", error=True)
            return
        self._record("button", f"{key} (RoomControl)")

    # ----- tiles, climate and media page (firmware ADR 0041) -----

    def _has_tiles(self) -> bool:
        """Firmware 0.12.0 and newer; older panels keep getting what they know."""
        return self._has_action(cs.FEATURE_ACTION)

    async def _send_tile_texts(self, cfg: Mapping[str, Any], entity: str = "") -> None:
        """The second lines of the tiles (of one entity, or all) and the names of the home values."""
        calls = cs.slot_info_calls(cfg, self._state, self._get_attr, self._format, entity)
        if not entity or entity in cf.home_entities(cfg):
            calls += cs.home_value_label_calls(cfg, self._state, self._get_attr, self._friendly_name)
        for action, data in self._known(calls):
            await self._call(action, data, 0)

    # ----- sliding over a button dims its lamp or moves its cover (ADR 0039, 0044) -----

    async def _send_slides(self, cfg: Mapping[str, Any], *, force: bool = False) -> None:
        """The brightness or position of every button, and whether it slides; only what changed, unless forced."""
        calls = cf.slot_dim_calls(cfg, self._state, self._get_attr) if self._has_action("slot_dim") else []
        calls += cc.slot_calls(cfg, self._get_attr) if self._has_action(cc.SLOT_ACTION) else []
        for action, data in calls:
            place = (action, data["page"], data["slot"])
            if force or self._slot_slides.get(place) != data:
                self._slot_slides[place] = data
                await self._call(action, data, 0)

    async def _move_cover(self, data: Mapping[str, Any]) -> None:
        """A slide over the button of a cover; the panel sends it once, when the finger rests."""
        try:
            place = (int(data.get("page", -1)), int(data.get("slot", 0)))
        except (TypeError, ValueError):
            return
        button = next((b for page, slot, b in cf.used_slots(self.settings) if (page, slot) == place), {})
        item = cc.set_position(data.get("value"))
        if item is None or not cc.slides(button, self._get_attr):
            return
        entity = str(button["entity"])
        if await self._press(entity, item):
            self._record("button", f"{item.service} {entity} {item.data['position']}%")

    async def _dim(self, data: Mapping[str, Any]) -> None:
        """A slide over a button."""
        try:
            place, value = (int(data.get("page", -1)), int(data.get("slot", 0))), int(data.get("value", 0))
        except (TypeError, ValueError):
            return
        button = next((b for page, slot, b in cf.used_slots(self.settings) if (page, slot) == place), {})
        if value < 1 or cf.dim_level(button, self._state, self._get_attr) < 0:
            return
        await self._dim_to(str(button["entity"]), value)

    async def _dim_to(self, entity: str, value: int) -> None:
        """One call at a time per lamp, then the newest value, so a slow lamp keeps up."""
        running = entity in self._dim_wanted
        self._dim_wanted[entity] = min(value, 100)
        if running:
            return
        sent = 0
        try:
            while (level := self._dim_wanted[entity]) != sent:
                sent = level
                try:
                    await self.hass.services.async_call(
                        "light", "turn_on", {"entity_id": entity, "brightness_pct": level}, blocking=True
                    )
                except HomeAssistantError as err:
                    self._record("action_failed", f"light.turn_on {entity}: {err}", error=True)
        finally:
            del self._dim_wanted[entity]
        self._record("button", f"dim {entity} {sent}%")

    async def _hold(self, data: Mapping[str, Any]) -> bool:
        """A hardware button held on a lamp opens the lamp's page at once; there the two buttons dim it (ADR 0046).

        True when nothing else is to be done: also for the long press that follows on the release.
        """
        component = f"hw_bt_{data.get('button')}"
        if data.get("action") != "hold":
            opened = component in self._holds
            self._holds.discard(component)
            return opened and data.get("action") == "long"
        self._holds.discard(component)
        button = hardware_button(self.settings, component) or {}
        if (
            self._has_action("details_dim")
            and button.get("hold_select") != HOLD_CUSTOM
            and cf.dim_level(button, self._state, self._get_attr) >= 0
        ):
            self._holds.add(component)
            name, icon = str(button.get("name") or ""), str(button.get("icon") or "")
            await self._show_details(str(button["entity"]), "home", name, icon, HOLD_IDLE_S)
        return True

    def _own_page(self, entity: str, default: str) -> str:
        """The number of the page that shows the details of an entity."""
        domain = entity.split(".")[0]
        if domain == "cover":
            return cc.COVER_PAGE if self._has_action(cc.PAGE_ACTION) else default
        return OWN_PAGES.get(domain, default) if self._has_tiles() else default

    def _own_page_call(
        self, entity: str, domain: str, name: str = "", show: bool = False
    ) -> tuple[str, dict[str, Any]]:
        """The climate or media page of an entity ("" = take it out of the page ring), or the page of a cover."""
        cfg = self.settings
        state = self.hass.states.get(entity) if entity else None
        if domain == "cover":
            value, attributes = (state.state, state.attributes) if state else ("unavailable", {})
            title = name or self._friendly_name(entity) or entity
            return cc.page_call(entity, title, value, self._format(entity), attributes, show)
        return cs.page_call(
            entity,
            domain,
            cfg,
            s.resolve_weather(cfg, sorted(self.hass.states.async_entity_ids("weather"))),
            self._state,
            state.attributes if state else {},
            self._get_attr,
            self._format,
            self._friendly_name,
            dt_util.utcnow(),
            name,
            show,
        )

    def _known(self, calls: list[cf.Call]) -> list[cf.Call]:
        """Without the fifth value of home, for firmware that has no room for it."""
        if self._has_action("home_places"):
            return calls
        return [c for c in calls if not (c[0].startswith("home_value") and c[1]["index"] > HOME_VALUE_COUNT)]

    def _has_action(self, action: str) -> bool:
        """Whether the panel's firmware is new enough for an action."""
        return self.hass.services.has_service("esphome", self._service(action))

    # ----- details page (firmware ADR 0028) -----

    def _language(self) -> str:
        return str(self.settings.get(cf.CONF_LANGUAGE) or "en")

    def _details_view(self, entity: str, own_icon: str) -> tuple[str, int, str, str, list[cd.Button]]:
        state = self.hass.states.get(entity)
        value = state.state if state else "unavailable"
        attributes = state.attributes if state else {}
        t = cf.theme(self.settings)
        on = value in ON_STATES
        color = rgb565(t["accent"] if on else t["text_color"])
        unit = str(self.settings.get("temperature_unit") or "°C")
        slider = self._has_action("details_slider")
        return (
            icon_char(self._icon(entity, own_icon)),
            color,
            self._format(entity),
            cd.info(entity.split(".")[0], attributes, self._language(), unit, slider),
            cd.buttons(entity.split(".")[0], value, attributes, slider),
        )

    async def _send_slider(self, entity: str) -> None:
        """The slider of the open details page, after its buttons (firmware 0.13.17)."""
        if not self._has_action("details_slider"):
            return
        state = self.hass.states.get(entity)
        value, attributes = (state.state, state.attributes) if state else ("unavailable", {})
        for action, data in cd.slider_call(entity, value, attributes, self._language()):
            await self._call(action, data, 0)

    async def _check_slider(self, entity: str) -> None:
        await asyncio.sleep(SLIDER_CHECK_S)
        if self._details and self._details[0] == entity:
            await self._send_slider(entity)

    async def _show_details(self, entity_id: str, back: str, name: str, icon: str, idle_s: int = 0) -> None:
        if entity_id == ca.alarm_entity(self.settings):
            await self._call("alarm_open", {}, 0)  # the alarm has a page of its own
            self._record("details", f"open {entity_id}")
            return
        if self._icons is None:
            self._icons = await ha_icons.async_load(self.hass)
        domain = entity_id.split(".")[0]
        if self._own_page(entity_id, ""):
            await self._call(*self._own_page_call(entity_id, domain, name, show=True), 0)
        else:
            glyph, color, text, line, items = self._details_view(entity_id, icon)
            title = name or self._friendly_name(entity_id) or entity_id
            for action, data in cd.show_calls(entity_id, title, glyph, color, text, line, items, self._language()):
                await self._call(action, data, 0)
            await self._send_slider(entity_id)
            if domain == "light" and self._has_action("details_dim"):  # only here: it does nothing without a slider
                await self._call("details_dim", {"key": entity_id, "idle_s": idle_s}, 0)
        self._follow_details(entity_id, name, icon)
        self._record("details", f"open {entity_id}")

    @callback
    def _follow_details(self, entity_id: str, name: str, icon: str) -> None:
        """Keep the details page that is open in step with its entity."""
        follow = [entity_id]
        if self._own_page(entity_id, ""):
            follow += [str(v["entity"]) for v in cs.climate_values(self.settings, entity_id)]
        self._details_name = name
        self._details = (entity_id, icon)
        self._stop_details_tracking()

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            self.entry.async_create_background_task(self.hass, self._update_details(), "nspanel_custom_details")

        self._details_unsub = async_track_state_change_event(self.hass, follow, _changed)

    def _own_sensor(self, suffix: str) -> str:
        """The value of a text sensor of the panel, "" when it does not say."""
        for entry in er.async_entries_for_device(er.async_get(self.hass), self.device_id):
            if entry.platform == "esphome" and entry.domain == "sensor" and entry.entity_id.endswith(suffix):
                state = self._state(entry.entity_id)
                return "" if state is None or state in cf.UNAVAILABLE else state
        return ""

    async def _refresh_open_page(self) -> None:
        """The open details or graph page again: the panel does not ask for it (firmware ADR 0047).

        After a restart of Home Assistant only the panel knows what is open. Nothing here opens another page.
        """
        entity = self._own_sensor(DETAIL_SENSOR)
        if self._own_sensor(PAGE_SENSOR) == "graph":
            values = [
                v
                for index in range(1, CUSTOM_HOME_PLACES + 1)
                if (v := cf.home_value(self.settings, index)) and v.get("graph")
            ]
            known = [v for v in values if v["entity"] == entity]
            shown = self._graph if self._graph in (known or values) else None
            # shortcut: firmware before 0.13.1 does not say which graph is open; then only one graph is certain.
            if value := shown or (known[0] if known else values[0] if len(values) == 1 else None):
                await self._open_custom_graph(str(value["entity"]), value)
            return
        if self.hass.states.get(entity) if entity else self._details:
            if entity and (self._details is None or self._details[0] != entity):
                button = next((b for _p, _s, b in cf.used_slots(self.settings) if b["entity"] == entity), {})
                self._follow_details(entity, str(button.get("name") or ""), str(button.get("icon") or ""))
            await self._update_details()

    async def _update_details(self) -> None:
        if self._details is None:
            return
        entity, own = self._details
        if self._own_page(entity, ""):
            await self._call(*self._own_page_call(entity, entity.split(".")[0], self._details_name), 0)
            return
        glyph, color, text, line, items = self._details_view(entity, own)
        for action, data in cd.update_calls(entity, glyph, color, text, line, items, self._language()):
            await self._call(action, data, 0)
        await self._send_slider(entity)

    async def _detail_tap(self, data: Mapping[str, Any]) -> None:
        entity = str(data.get("key") or "")
        state = self.hass.states.get(entity)
        if state is None:
            return
        item: cd.Button | None
        if state.domain == "cover" and self._own_page(entity, ""):
            item = cc.tap(data, state.attributes)
        elif self._own_page(entity, ""):
            item = cs.tap(state.domain, data, state.attributes)
        elif data.get("action") == "set":
            item = cd.slider_tap(state.domain, state.state, state.attributes, data.get("value"))
            if item is not None and state.domain == "light":  # up to four a second while a button is held (ADR 0046)
                await self._dim_to(entity, item.data["brightness_pct"])
                item = None
            self.entry.async_create_background_task(self.hass, self._check_slider(entity), "nspanel_custom_slider")
        else:
            slider = self._has_action("details_slider")
            item = cd.button_at(cd.buttons(state.domain, state.state, state.attributes, slider), data.get("index"))
        if item is not None and await self._press(entity, item):
            self._record("button", f"{item.service} {entity} (details)")

    async def _press(self, entity: str, item: cd.Button) -> bool:
        """Carry out what a touch means; False when Home Assistant refused."""
        domain, service = item.service.split(".")
        try:
            await self.hass.services.async_call(domain, service, {"entity_id": entity, **item.data}, blocking=True)
        except HomeAssistantError as err:
            self._record("action_failed", f"{item.service} {entity}: {err}", error=True)
            return False
        return True

    @callback
    def _stop_details_tracking(self) -> None:
        if self._details_unsub:
            self._details_unsub()
            self._details_unsub = None

    @callback
    def _stop_details(self) -> None:
        self._stop_details_tracking()
        self._details = None

    async def async_upload_display(self) -> str:
        """Upload the pinned release's display file from Home Assistant (firmware ADR 0019, 0037)."""
        if self._resolve_prefix(None) is None:
            return "offline"
        device = self._device()
        firmware = device.sw_version if device else None
        if not custom_release.fits(firmware):
            self._record("display", f"refused: firmware {firmware}, file {custom_release.CUSTOM_REF}", error=True)
            return "firmware_mismatch"
        if (url := custom_release.tft_url(self.hass)) is None:
            return "no_url"
        if await custom_release.async_fetch(self.hass, custom_release.CUSTOM_REF) is None:
            self._record(
                "display", f"no file for {custom_release.CUSTOM_REF}: not released yet, or no internet", error=True
            )
            return "download_failed"
        await self._call("upload_tft", {"url": url}, 0)
        self._record("display", f"upload {custom_release.CUSTOM_REF}")
        return "started"

    async def async_notify(self, message: Mapping[str, Any]) -> None:
        """A message in the panel's queue (firmware ADR 0036)."""
        await self._call("notify", dict(message), 0)

    # ----- alarm (firmware ADR 0035) -----

    async def _send_alarm(self, entity: str, error: str = "") -> None:
        """The alarm page, with why the last mode was refused (firmware 0.13.16)."""
        state = self.hass.states.get(entity)
        value, attributes = (state.state, state.attributes) if state else (None, {})
        title, language = self._friendly_name(entity) or entity, self._language()
        bar = self._has_action(ca.BUTTON_ACTION)
        await self._call(*ca.alarm_call(title, value, attributes, language, bar), 0)
        if self._has_action("alarm_info"):
            icon = icon_char(self._icon(entity, ""))
            await self._call(*ca.info_call(value, attributes, icon, language, error, bar), 0)

    async def _resume_alarm(self, entity: str) -> None:
        """After a reconnect: the open alarm page, or what is left of the countdown.

        Older firmware would open a countdown again that the user has hidden. After a restart of Home Assistant
        the alarm's state looks new, so the countdown can then be too long.
        """
        state = self.hass.states.get(entity)
        if state is None or not self._has_action("alarm_info"):
            return
        if state.state == "triggered":
            await self._call("alarm_open", {}, 0)
        passed = (dt_util.utcnow() - state.last_changed).total_seconds()
        if call := ca.seconds_left(ca.countdown_call(state.state, self.settings, self._language()), passed):
            await self._call(*call, 0)

    async def _check_alarm(self, entity: str, mode: str) -> None:
        await asyncio.sleep(ALARM_CHECK_S)
        if entity == ca.alarm_entity(self.settings) and not ca.reached(mode, self._state(entity)):
            self._record("action_failed", f"{mode} {entity}: the alarm did not react", error=True)
            await self._send_alarm(entity, "refused")

    async def _alarm_mode(self, data: Mapping[str, Any]) -> None:
        """A mode chosen on the alarm page: the alarm's service, with the code typed (checked by the alarm)."""
        entity = ca.alarm_entity(self.settings)
        mode = str(data.get("mode") or "")
        service = ca.service(mode)
        if not entity or service is None:
            return
        payload: dict[str, Any] = {"entity_id": entity}
        if code := str(data.get("code") or ""):
            payload["code"] = code
        try:
            await self.hass.services.async_call("alarm_control_panel", service, payload, blocking=True)
        except HomeAssistantError as err:
            self._record("action_failed", f"{service} {entity}: {err}", error=True)
            key = err.translation_key
            wrong = "wrong_code" if key == "invalid_code" else "no_code" if key == "code_arm_required" else "refused"
            await self._send_alarm(entity, wrong)
            return
        self._record("button", f"{service} {entity} (alarm page)")  # the code is never logged
        self.entry.async_create_background_task(self.hass, self._check_alarm(entity, mode), "nspanel_custom_alarm")

    # ----- alarm clocks of RoomControl (ADR 0036, firmware ADR 0045) -----

    @callback
    def _is_clock_update(self, data: er.EventEntityRegistryUpdatedData) -> bool:
        """A clock of RoomControl that comes, goes or gets another entity ID."""
        return data["entity_id"] in self._clocks or rc.is_clock(self.hass, data["entity_id"])

    @callback
    def _is_clock_action(self, data: Mapping[str, Any]) -> bool:
        """RoomControl can start after the panel got its configuration."""
        return bool(data["domain"] == rc.PLATFORM and data["service"] == cw.GET_ACTION)

    @callback
    def _clocks_updated(self, _event: Event[Any]) -> None:
        if self.last_settings_sent is None:
            return
        if set(rc.room_clocks(self.hass, self._area_id())) != self._clocks:
            cfg = self.settings
            self._track_states(cfg, s.resolve_weather(cfg, sorted(self.hass.states.async_entity_ids("weather"))))
        self.entry.async_create_background_task(self.hass, self._send_wakeups(), "nspanel_custom_wakeups")

    @property
    def wakeups(self) -> list[dict[str, Any]] | None:
        """The alarm clocks as sent to the panel; None when their page is not in the page ring."""
        if not self._wakeups_sent or not self._wakeups_sent[0][1]["enabled"]:
            return None
        return [data for _action, data in self._wakeups_sent[1:]]

    async def _alarm_clocks(self) -> Mapping[str, Any] | None:
        """The clocks of the panel's room; None without RoomControl, or when it does not know the room."""
        area = self._area_id()
        if not area or not self.hass.services.has_service(rc.PLATFORM, cw.GET_ACTION):
            return None
        try:
            return await self.hass.services.async_call(
                rc.PLATFORM, cw.GET_ACTION, {"area_id": area}, blocking=True, return_response=True
            )
        except HomeAssistantError as err:
            _LOGGER.debug("NSPanel %s: no alarm clocks: %s", self.name, err)
            return None

    async def _send_wakeups(self, *, force: bool = False) -> None:
        async with self._wakeups_lock:
            await self._push_wakeups(force)

    async def _push_wakeups(self, force: bool) -> None:
        """The alarm clocks page, when it changed; `force` when the panel can show something else than was sent."""
        if not self._has_action("wakeups"):
            return  # firmware before 0.13.0
        room = await self._alarm_clocks() if self.settings.get(cw.CONF_WAKEUPS) else None
        calls = cw.list_calls(room, self._language())
        if calls == self._wakeups_sent and not force:
            return
        self._wakeups_sent = calls
        for action, data in calls:
            await self._call(action, data, 0)

    async def _wakeup_event(self, data: Mapping[str, Any]) -> None:
        """Something is done with an alarm clock on the panel."""
        action, clock_id = str(data.get("action") or ""), str(data.get("clock_id") or "")
        async with self._wakeups_lock:
            if action == "save":
                changes = cw.save_data(data, self._wakeup_draft)
                self._wakeup_draft = None
                await self._save_clock(changes)
                await self._push_wakeups(True)
            elif action == "enabled":
                if not await self._save_clock({"clock_id": clock_id, "enabled": cw.is_true(data.get("enabled"))}):
                    await self._push_wakeups(True)
            elif action in ("edit", "option", *cw.SECTIONS):
                await self._change_options(action, clock_id, data)

    async def _change_options(self, action: str, clock_id: str, data: Mapping[str, Any]) -> None:
        d = self._wakeup_draft
        if action == "edit" or d is None or d.clock_id != clock_id:  # the last two: a restart while the clock was open
            room = await self._alarm_clocks()
            d = self._wakeup_draft = cw.draft(room, clock_id) if room else None
        if d is None or action == "edit":
            return
        if action in cw.SECTIONS:
            d.section, d.part = action, 0
        else:
            try:
                index, step = int(data.get("index") or 0), int(data.get("step") or 1)
            except (TypeError, ValueError):
                return
            cw.change(d, index, step, self._language())
        if call := cw.options_call(d, self._language()):
            await self._call(*call, 0)

    async def _save_clock(self, changes: Mapping[str, Any]) -> bool:
        payload = {"area_id": self._area_id(), **changes}
        try:
            await self.hass.services.async_call(rc.PLATFORM, cw.SAVE_ACTION, payload, blocking=True)
        except (HomeAssistantError, vol.Invalid) as err:
            self._record("action_failed", f"{cw.SAVE_ACTION}: {err}", error=True)
            await self.async_notify(cw.failed_message(self._language()))
            return False
        self._record("button", f"{cw.SAVE_ACTION} {changes.get('clock_id') or '(new)'}")
        return True

    # ----- home values: graph or details (firmware ADR 0030) -----

    async def _value_tap(self, data: Mapping[str, Any]) -> None:
        """A tap on a home value: its graph when it has one (short tap), else its details page."""
        try:
            index = int(data.get("slot", 0))
        except (TypeError, ValueError):
            return
        value = cf.home_value(self.settings, index)
        if not value:
            return
        entity = str(value["entity"])
        if value.get("graph") and data.get("action") == "short":
            await self._open_custom_graph(entity, value)
        else:
            await self._show_details(entity, "home", "", str(value.get("icon") or ""))

    def _graph_text(self, entity: str, number: float) -> str:
        unit = self._get_attr(entity, "unit_of_measurement")
        decimals = self._decimals(entity)
        return cf.value_text(number, unit, 1 if decimals is None else decimals, self.settings)

    async def _open_custom_graph(self, entity: str, value: Mapping[str, Any]) -> None:
        if self._icons is None:
            self._icons = await ha_icons.async_load(self.hass)
        start, end = hv.period(dt_util.now())
        history = await hv.async_history(self.hass, entity, start, end) or []
        t = cf.theme(self.settings)
        call = cf.graph_call(
            self._friendly_name(entity) or entity,
            icon_char(self._icon(entity, str(value.get("icon") or ""))),
            rgb565(value.get("icon_color") or t["text_color"]),
            self._format(entity),
            history,
            value,
            lambda number: self._graph_text(entity, number),
        )
        await self._call(*call, 0)
        if self._has_action("graph_key"):
            await self._call("graph_key", {"key": entity}, 0)
        self._stop_graph()

        @callback
        def _changed(_event: Event[EventStateChangedData]) -> None:
            self.entry.async_create_background_task(
                self.hass, self._call("graph_now", {"now": self._format(entity)}, 0), "nspanel_custom_graph"
            )

        self._graph = value
        self._graph_unsub = async_track_state_change_event(self.hass, [entity], _changed)
        self._record("graph", f"open {entity}")

    @callback
    def _stop_graph(self) -> None:
        if self._graph_unsub:
            self._graph_unsub()
            self._graph_unsub = None

    def _icon(self, entity: str, own: str) -> str:
        return ha_icons.ha_icon(self.hass, entity, own, self._icons) if self._icons else own

    def _format(self, entity: str) -> str:
        text = format_value(self.hass, self.hass.states.get(entity), bool(self.settings.get("compact_unit_display")))
        return "-" if text == UNAVAILABLE else text

    async def _send_weather(self, cfg: Mapping[str, Any], weather: str) -> None:
        """The 5 days of the weather page, from the weather entity's forecast."""
        _kind, forecast = await wp.async_forecast(self.hass, weather) if weather else (None, [])
        now = dt_util.now()
        state = self.hass.states.get(weather) if weather else None
        text, source = (self._format(weather), self._friendly_name(weather)) if state else ("", "")
        if self._has_tiles():
            await self._call(*cs.status_call(cfg, text, wp.day_slots(forecast, 0, now)), 0)
        card = self._has_action(cf.WEATHER_NOW_ACTION)
        for action, data in cs.weather_calls(cfg, state, text, source, forecast, now, card):
            await self._call(action, data, 0)

    def _qr_value(self, cfg: Mapping[str, Any]) -> str:
        entity = cf.qrcode_entity(cfg)
        state = self.hass.states.get(entity) if entity else None
        if state is None or state.state in ("unavailable", "unknown", ""):
            return ""
        return state.state

    def _decimals(self, entity: str) -> int | None:
        value = hv.decimals(self.hass, entity)
        return None if value == 255 else value

    def _area_id(self) -> str | None:
        device = self._device()
        return device.area_id if device is not None else None

    async def _message_closed(self, data: Mapping[str, Any]) -> None:
        """The Stop button of a ringing alarm clock message stops the clock (RoomControl)."""
        notify_id = str(data.get("notify_id") or "")
        if data.get("reason") != "action":
            refused = notify_id == f"{cf.CONFIRM_PREFIX}{rp.CONFIRM_PAGE}:{rp.SMOKE_CLEAR}"
            # Ours has no timeout: then RoomControl's own message, with the same id, had taken its place.
            if refused or (notify_id == rp.SMOKE_ID and data.get("reason") == "timeout"):
                self._smoke = False  # not safe: the alarm again
                await self._send_smoke()
            return
        if notify_id == rp.SMOKE_ID:
            await self._ask(rp.SMOKE_CLEAR)
            return
        if notify_id.startswith(rc.MESSAGE_PREFIX):
            await self._stop_clock(notify_id[len(rc.MESSAGE_PREFIX) :])
        elif (click := cf.confirmed_click(notify_id)) is not None and click["page"] == rp.CONFIRM_PAGE:
            await self._run_action(click["component"])
        elif click is not None:
            await super()._handle_button_click(click)

    async def _stop_clock(self, clock: str) -> bool:
        if (button := rc.stop_button(self.hass, clock)) is None:
            return False
        await self.hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
        self._record("button", f"stop {clock}")
        return True

    async def _handle_button_click(self, data: Mapping[str, Any], *, remote: bool = False) -> dict[str, Any] | None:
        """A long press on the slot of a ringing RoomControl alarm clock stops it; a tap on a button marked confirm
        asks first (the message's Yes runs it); the rest as usual."""
        page, component = str(data.get("page", "")), str(data.get("component", ""))
        button = s.find_button(self.settings, page, component) or s.find_home_button(self.settings, page, component)
        if data.get("command") == "long_click":
            entity = str((button or {}).get("entity") or "")
            if entity and rc.is_ringing(self.hass, entity) and await self._stop_clock(entity):
                return {"kind": "actions"}
        if data.get("command") == "short_click" and not remote and button and button.get("confirm"):
            entity = str(button.get("entity") or "")
            label = str(button.get("name") or (self._friendly_name(entity) if entity else ""))
            await self.async_notify(cf.confirm_message(label, page, component, self._language()))
            return {"kind": "confirm"}
        entity = str((button or {}).get("entity") or "")
        if entity.startswith("select.") and data.get("command") != "double_click" and self.hass.states.get(entity):
            if remote:
                return {"kind": "more_info", "entity": entity}
            await self._show_details(entity, page, str((button or {}).get("name") or ""), "")  # its options
            return None
        return await super()._handle_button_click(data, remote=remote)

    @property
    def details_entity(self) -> str | None:
        """The entity whose details, climate or media page the panel shows."""
        return self._details[0] if self._details else None

    def _remote_component(self, page: str, name: str) -> str | None:
        component = custom_preview.remote_component(page, name)
        off = self.settings.get(cf.CONF_WEATHER_PAGE) is False
        return None if off and component == f"page:{custom_preview.WEATHER}" else component

    def _remote_page(self, page: str) -> str:
        return custom_preview.button_page(page)

    async def async_remote_tap(self, page: str, name: str, hold: bool) -> dict[str, Any]:
        """As for NSPanel Easy; the drawn climate, media and alarm clocks page work like the panel's."""
        if page in custom_preview.WAKEUP_PAGES and (row := re.fullmatch(r"b_w(\d)", name)):
            index = custom_preview.WAKEUP_PAGES.index(page) * custom_preview.WAKEUP_ROWS + int(row[1]) - 1
            if index < len(clocks := self.wakeups or []):
                clock = clocks[index]
                await self._save_clock({"clock_id": clock["clock_id"], "enabled": not clock["enabled"]})
                await self._send_wakeups()
                return {"kind": "actions"}
        if page in (custom_preview.DETAILS, custom_preview.COVER):
            entity = self.details_entity or ""
            state = self.hass.states.get(entity) if entity else None
            tap = cc.drawn_tap if page == custom_preview.COVER else cd.drawn_tap
            if state is not None and (event := tap(name, state.attributes)):
                await self._detail_tap({"key": entity, **event})
                return {"kind": "actions"}
        if page not in OWN_PAGE_NAMES or name in ("t_top", "i_close"):  # both go to home
            return await super().async_remote_tap(page, name, hold)
        entity = self.details_entity or ""
        if entity.split(".")[0] != OWN_PAGE_NAMES[page]:
            relays = panel_entities(self.hass, self.device_id, self.settings)
            entity = cs.ring_climate(self.settings, relays) if page == "climate" else cs.media_entity(self.settings)
        state = self.hass.states.get(entity) if entity else None
        if state is None or (data := cs.drawn_tap(name, state.attributes)) is None:
            return {"kind": "more_info", "entity": entity} if entity else {"kind": "none"}
        await self._detail_tap({"key": entity, **data})
        return {"kind": "actions"}

    def _room(self) -> str:
        """The panel's area, else its name, for the top bar of home."""
        device = self._device()
        if device is not None and device.area_id and (area := ar.async_get(self.hass).async_get_area(device.area_id)):
            return area.name
        return self.name

    def _ring_entities(self, cfg: Mapping[str, Any]) -> dict[str, list[str]]:
        """Entity -> the climate or media entities of the page ring whose page it changes."""
        climate = cs.ring_climate(cfg, panel_entities(self.hass, self.device_id, cfg))
        found: dict[str, list[str]] = {e: [e] for e in (climate, cs.media_entity(cfg)) if e}
        for value in cs.climate_values(cfg, climate) if climate else []:
            found.setdefault(str(value["entity"]), []).append(climate)
        return found

    @callback
    def _stop_tracking(self) -> None:
        if self._state_unsub:
            self._state_unsub()
            self._state_unsub = None

    @callback
    def _track_states(self, cfg: Mapping[str, Any], weather: str) -> None:
        """Keep the slots and the home texts in step with their entities: only what changed is sent."""
        self._stop_tracking()
        self._slots = cf.slot_entities(cfg)
        texts = set(cf.home_text_entities(cfg, weather))
        home = set(cf.home_entities(cfg))
        self._rows = cf.entity_rows(cfg)
        self._utilities = cf.utility_entities(cfg)
        self._wake = set(screen.wake_up_sensors(cfg))
        self._check_dark(cfg)
        self._clocks = set(rc.room_clocks(self.hass, self._area_id()))
        ring = self._ring_entities(cfg)
        self._sources = set(cfg.get(rp.SOURCES, []))
        parts = rp.parts(self.hass, cfg)
        smoke = rp.SMOKE in parts
        self._room_light = rp.room_light(self.hass, self._area_id()) if rp.CLIMATE in parts else ""
        self._smoke_entity = rp.smoke_source(self.hass, self._area_id()) if smoke else ""
        extra = {e for e in (weather, cf.qrcode_entity(cfg), ca.alarm_entity(cfg)) if e} | self._clocks
        extra |= self._sources | ({self._smoke_entity, self._room_light} - {""})
        entities = sorted(
            set(self._slots) | texts | home | set(self._rows) | set(self._utilities) | self._wake | extra | set(ring)
        )
        if not entities:
            return

        @callback
        def _changed(event: Event[EventStateChangedData]) -> None:
            entity = event.data["entity_id"]
            self.entry.async_create_background_task(
                self.hass,
                self._send_changed(entity, entity in texts, entity in home, weather),
                "nspanel_custom_state",
            )

        self._state_unsub = async_track_state_change_event(self.hass, entities, _changed)

    def _check_dark(self, cfg: Mapping[str, Any]) -> None:
        """An alarm that is unavailable for a moment at night changes nothing: the last known state counts."""
        if (dark := ca.stays_dark(cfg, self._state)) is not None:
            self._dark = dark

    async def _send_changed(self, entity: str, home_text: bool, home: bool, weather: str) -> None:
        if entity in self._clocks:
            ringing = rc.is_ringing(self.hass, entity)
            if ringing and entity not in self._ringing:
                name = self._friendly_name(entity) or entity
                await self.async_notify(rc.message(name, entity, self._language()))
            self._ringing.discard(entity)
            if ringing:
                self._ringing.add(entity)
            await self._send_wakeups()
        if entity == self._smoke_entity:
            await self._send_smoke()
        if entity == self._room_light and rp.layer(self.settings) != self._layer:
            self._resend_later()  # other air conditioners chosen in RoomControl
        if entity in self._sources:
            await self._send_text_pages()
        self._check_dark(self.settings)
        if entity in self._wake and self._state(entity) in ON_STATES and not self._dark:
            await self._call("wake", {}, 0)  # wake on motion (firmware ADR 0031)
        tiles = self._has_tiles()
        if slots := self._slots.get(entity):
            calls = cf.slot_calls(self.settings, self._state, self._icon, self._friendly_name, tiles)
            sent = {(data["page"], data["slot"]): data for action, data in calls if action == "slot"}
            for page, slot in slots:
                if (data := sent.get((page, slot))) is None:
                    continue  # a profile change that is still being sent
                if data["icon"] != self._slot_icons.get((page, slot)):  # such as a cover that opened
                    self._slot_icons[page, slot] = data["icon"]
                    await self._call("slot", data, 0)
                else:
                    await self._call("slot_state", {"page": page, "slot": slot, "state": data["state"]}, 0)
            await self._send_slides(self.settings)
        if tiles:
            await self._send_tile_texts(self.settings, entity)
            for ring_entity in self._ring_entities(self.settings).get(entity, []):
                await self._call(*self._own_page_call(ring_entity, ring_entity.split(".")[0]), 0)
        if home_text:
            for action, data in cf.home_text_calls(self.settings, weather, self._state, self._get_attr, tiles):
                await self._call(action, data, 0)
        cfg = self.settings
        for page, row, item in self._rows.get(entity, []):
            await self._call(
                *cf.entity_row_call(page, row, item, cfg, self._icon, self._format, self._friendly_name), 0
            )
        if entity == weather:
            await self._send_weather(cfg, weather)
        if entity == cf.qrcode_entity(cfg):
            await self._call(*cf.qrcode_call(cfg, self._qr_value(cfg)), 0)
        if entity == ca.alarm_entity(cfg):
            await self._send_alarm(entity)
            # An unavailable alarm keeps the brightness, so a restart at night does not light up the room.
            if cfg.get(ca.CONF_NIGHT_ALARM) and (dimmed := ca.dims(cfg, self._state)) is not None:
                if self._has_action("night_now"):
                    await self._call("night_now", {"enabled": dimmed}, 0)
                else:
                    relays = panel_entities(self.hass, self.device_id, cfg)
                    await self._call(*cf.settings_call(cfg, relays, dimmed, self._has_tiles()), 0)
            await self._call(*ca.countdown_call(self._state(entity), cfg, self._language()), 0)
            if self._state(entity) == "triggered":
                await self._call("alarm_open", {}, 0)
        if indexes := self._utilities.get(entity):
            groups = ut.utilities(cfg)["groups"]
            for index in indexes:
                group = groups[ut.GROUPS[index - 1]]
                await self._call(*cf.utility_call(index, group, cfg, self._state, self._get_attr, self._decimals), 0)
        if home:
            fmt = self._format if tiles else None
            calls = cf.home_calls(self.settings, self._state, self._get_attr, self._icon, self._decimals, fmt)
            for action, data in self._known(calls):
                await self._call(action, data, 0)

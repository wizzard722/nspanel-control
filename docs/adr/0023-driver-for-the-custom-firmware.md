# 0023. A second driver for the NSPanel custom firmware

- Status: Accepted
- Date: 2026-12-08
- Amends: [ADR 0002](0002-unchanged-firmware-contract.md)

## Context

Paul builds his own ESPHome firmware and Nextion screen for the Sonoff NSPanel EU
([nspanel-custom-firmware](https://github.com/wizzard722/nspanel-custom-firmware)). It has its own small API
(version 1, its `docs/api.md`): generic slots that the integration fills, events `esphome.nspanel_custom`. He wants
to control those panels from this integration, with the same profiles, page and health checks. ADR 0002 says the
integration speaks only the NSPanel Easy contract.

## Decision

- The integration gets a second driver. The ESPHome device model chooses it: `NSPanel-Easy` uses
  `NSPanelCoordinator`, `nspanel-custom-firmware` uses `CustomPanelCoordinator`, a subclass that reuses everything
  that does not depend on the firmware (profiles, availability, health, the button logic) and replaces the
  events, the compatibility check and the sending of settings.
- `custom_firmware.py` holds the pure functions that turn a profile into the custom firmware's actions
  (`settings`, `theme`, `slot`, `grid_page`, `home_text`, `config_done`) and its taps into the button clicks the
  shared button logic already handles. NSPanel Easy's API 4.0 is not copied.
- The custom firmware applies everything live (its ADR 0024): on a profile change the driver sends the whole
  configuration again instead of asking the panel to request it. After that it sends only `slot_state` and
  `home_text` for entities that change.
- Compatibility is the API version in the events: `CUSTOM_API_VERSIONS`. Another version stops the driver for that
  panel and raises the Repairs issue `custom_api_unsupported`. The NSPanel Easy release check does not apply.

## Consequences

- Both firmwares work side by side; a profile can be used for panels with either firmware.
- Home maps one to one (firmware ADR 0026): the 7 home buttons to slots, the 4 home values to `home_value`, the 7
  chips to `chip` (in colour while on, or off when inverted, else grey), the hardware button bars to `hw_bar` (a
  bar of the panel's own relay is left to the panel), and the panel's area name to the top bar.
- Entity pages, the weather page and the screensaver (firmware ADR 0027): the entity pages map to `entity_pages`,
  `entity_page` and `entity_row` (values formatted as on NSPanel Easy, unavailable as "-"), the forecast to 5
  `weather_day` calls (sent again when the weather entity changes), and `custom_idle_s` to `screensaver`.
- Details (firmware ADR 0028): a long press (or a tap, per tap behaviour) opens the generic details page;
  `custom_details.py` decides per domain the state, info line and up to 6 buttons (light, cover, fan, climate, media
  player, lock, toggles) and carries out a `detail` tap. The page follows the entity while it is open.
- QR code (firmware ADR 0029): the `qrcode` settings map to `qrcode`, the entity's value before the fixed value;
  a value over 200 characters takes the page out of the ring.
- Utilities and graph (firmware ADR 0030): the utilities settings map to `utilities` and 8 `utility` calls (grid,
  6 groups, home; groups without entities hidden; the flow arrow from the sign of the line reference, inverted when
  set), sent again per group when one of its entities changes. A short tap on a home value with a graph sends
  `graph`: the recorder's 5-minute means of 24 hours scaled to 0-255 between the value's own bounds (else the lowest
  and highest value), gaps filled, with highest, lowest and mean formatted as the value; `graph_now` follows the
  value while the page is open. Any other tap on a home value opens its details page.
- Screen (firmware ADR 0031): `custom_night_brightness`, `custom_night_from` and `custom_night_to` map to `night`
  (the panel switches by itself). With `custom_night_alarm` the screen also dims while the chosen alarm is `armed_home`
  or `armed_night`. A panel with the action `night_now` (firmware 0.12.4, its ADR 0043) gets it on every change of the
  alarm and with every full configuration. It then dims to its own entity "Display brightness dimmed", not to
  `custom_night_brightness`, and `settings` always holds the day brightness, which the panel shares with its entity
  "Display brightness". Older firmware gets the night brightness as the day brightness in `settings`, because a `night`
  window cannot cover all 24 hours. An alarm that becomes unavailable changes nothing on the screen. The existing
  wake-up sensors call `wake` when one turns on. Child lock and cleaning mode are entities of the panel itself (a switch
  and a button), so they need no driver.
- Timer, thermostat and alarm (firmware ADR 0032-0034): `custom_timer` maps to `timer_page`, timer events are
  logged; `custom_thermostat_relay` and `custom_temp_offset` map to `thermostat` and `calibration`;
  `custom_alarm_entity` maps to `alarm` (state in the display language, arm modes the alarm supports, disarm while
  armed), `arming`/`pending` start `countdown` with `custom_alarm_exit_s`/`custom_alarm_entry_s` and other states
  cancel it, `triggered` opens the alarm page. An `alarm` event calls the alarm's service with the code; the code is
  never stored or logged (`custom_alarm.py`).
- Stopwatch (firmware ADR 0044): `custom_stopwatch` maps to `stopwatch_page`, only called when the panel has that action
  (firmware 0.13.0); its events are logged. On the timer and stopwatch page the panel keeps the hardware buttons to
  itself and sends no `hw_button`, so their own function needs no exception here.
- Messages (firmware ADR 0036, integration ADR 0026): `nspanel_easy.notify` maps to `notify` with level, priority,
  timeout, sound, action button and id; `notify_closed` becomes `nspanel_easy_message_closed`.
- RoomControl alarm clocks (ADR 0027): stop by a long press on the clock's slot or the Stop button of the ringing
  message in the panel's room.
- Updates (ADR 0028): the display file of the pinned release is served by Home Assistant and uploaded per panel or
  for many; firmware builds go through the Device Builder as for NSPanel Easy.
- Layout (ADR 0029): the HMI editor on the General tab changes the position, size and font of the custom firmware's
  components and exports the firmware's `layout/overrides.json`.
- Later features of the custom firmware (alarm, timers, ...) need driver work here, with tests.
- The sidebar page draws the custom firmware's own screen ([ADR 0032](0032-preview-of-the-custom-firmware.md)).
- Icons (2026-12-24): an item without an icon of its own shows the one Home Assistant shows for the entity. The icon is
  only in the state when it was set on the entity, so `ha_icons.py` also reads the integrations' `icons.json`, like the
  frontend. An icon can follow the state; the slot is then sent again.

# 0032. The preview draws the custom firmware from its own layout file

- Status: Accepted
- Date: 2026-12-23
- Amends: [ADR 0023](0023-driver-for-the-custom-firmware.md)

## Context

A profile works for panels with either firmware (ADR 0023), but the live preview and *Now on the panel* always drew
the NSPanel Easy screen. The custom firmware also reports its pages by number, which the drawing did not know: after
the first page change *Now on the panel* showed no picture at all.

## Decision

- The profile stays shared; only the drawing follows the firmware. `custom_preview.py` draws a panel with the
  custom firmware.
- Places, fonts and theme roles come from the firmware's `layout/layout.json` of the pinned release (`CUSTOM_REF`),
  the same download the HMI editor uses (ADR 0029). A failed download is tried again after a minute.
- What is on the screen comes from the actions the integration sends (`custom_firmware.config_calls`), replayed as
  the firmware draws them, like ADR 0030 does for NSPanel Easy. What the panel adds itself (clock, date, own
  temperature, relay bars, grid button) is added next to it.
- `PAGE_NAMES` turns the firmware's page numbers into the integration's page names.
- *Now on the panel* follows the panel's device model. The preview of a profile answers which firmwares its panels
  run (`firmwares`); with both, the page shows a choice. A profile without panels offers every firmware in use.
- Home and the button pages are drawn first; other pages are named, not drawn.
- 2026-12-24: the kitchen timer page is drawn too. The panel counts by itself and only sends an event when the timer
  starts, pauses, resets or finishes, so the coordinator counts along from the last event. Firmware v0.11.0 sends none
  for -1/+1/+5/+10 minutes: the time drawn is off after such a tap, until the next event.

## Consequences

- A new layout shows up once `CUSTOM_REF` points at it. A panel on another version than the pinned one can differ.
- `layout.json` lacks the text alignment (`xcen` in the firmware's generator), and v0.9.0 also lacks the roles `bg`
  and `fg`. Small tables in `custom_preview.py` fill these in; they can go once the file has them.
- Changes saved in the HMI editor are drawn only once they are part of a firmware release.

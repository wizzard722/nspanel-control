# 0035. The screens of the mockups on the custom firmware

- Status: Accepted
- Date: 2026-12-23
- Amends: [ADR 0032](0032-preview-of-the-custom-firmware.md), [ADR 0033](0033-mockups-as-design-reference.md)

## Context

Paul chose to rebuild the panel's screens exactly as mockups 1 to 5. Firmware 0.12.0 has them (its ADR 0041) and
new actions to fill them: `slot_info`, `home_value_label`, `climate` and `media`.

## Decision

- `custom_screens.py` holds what those screens show, as pure functions.
- A panel that has the action `slot_info` gets the new actions and texts in the form of the mockups ("20.5°"). A
  panel without it gets exactly what it got before.
- A tap that opened the details page of a climate or media entity opens the climate or media page. The other
  domains keep the details page.
- The main climate entity (`climate_entity`) gets a page to swipe to, unless it is the panel's own thermostat, which
  has one. Its lines are the profile's climate page values, else what the climate does, humidity and outdoors. The
  new setting `custom_media_entity` does the same for a media player.
- At most 4 climate modes, "off" last. Presets such as "Eco" are not modes and are not shown.
- A home value of a closed door or window, or a locked lock, is green, unless it has a text colour of its own.
- The preview draws home, the home buttons, the button pages, climate and media from the same actions. The panel
  shows 6 buttons at a time, so buttons 7 and 8 have a second page, named `<page>-2`.
- 2026-12-24, firmware 0.13.0 (its ADR 0042 and 0044): the timer page shows hours, minutes and seconds as wheels, and
  `custom_stopwatch` adds a stopwatch page. The coordinator counts along from their events. The panel shows tenths on a
  stopped stopwatch; its event has whole seconds, so the drawing does too.
- 2026-12-24, firmware 0.13.6: the climate page is no longer one of the sideways pages; a swipe down opens it and a
  swipe up closes it. Older panels keep it between the sideways pages.
- 2026-12-24, firmware 0.13.9: with its button on home, the QR code page is not one of the sideways pages either. The
  preview tells such changes apart by the firmware version of the panel.
- `graphite` has the colours that are compiled into the display.

## Consequences

- `CUSTOM_REF` is v0.13.0: **release that firmware first**. Until then the preview has no layout and *Upload
  display* has no file.
- The preview draws only the layout of 0.13.0. A panel on older firmware looks different from its preview.
- The preview cannot tell the panel's own thermostat from the climate page when a profile has both: the panel reports
  one page number for them.

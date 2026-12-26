# 0051. Weather page as the weather card

- Status: Accepted
- Date: 2026-12-25
- Extends [ADR 0023](0023-driver-for-the-custom-firmware.md)

## Context

Paul wants the weather page of the custom firmware to look like the weather card of Home Assistant: the weather now on
top, and five days with coloured icons below it. The page only gets the five days.

## Decision

- A new action `weather_now` carries the top of the page: icon, state, source, temperature and today's range, all as text.
- Everything on the page comes from the weather entity chosen in the settings, and its name is the source. A separate
  outdoor sensor only counts on home.
- `weather_day` stays as it is. A panel that has `weather_now` gets its temperatures without the unit ("11°").
- The firmware takes the colours of an icon from the icon itself, so no colour is sent.
- From firmware 1.0.3 the page is not in the page ring: only a tap on the weather on home opens it (Paul, 2026-12-26).
  The firmware decides that; the drawing follows the panel's version.

## Consequences

- Panels without the action get what they got before.
- With the weather page off, `weather_now` is sent empty.

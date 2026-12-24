# 0046. The hardware buttons dim on the page of the lamp

- Status: Accepted; the names in the firmware's API are a proposal until its docs/api.md has them
- Date: 2026-12-24

## Context

Paul wants to dim with the hardware buttons. His first idea was one button that starts again at 0% after 100%. He chose
something better: a long press opens the lamp's page, where the left button dims and the right one brightens, and which
goes back to home when the buttons are not used for a moment. A long press already opened the details page, but only on
the release, and a short press there still switched a lamp or a relay.

## Decision

- The firmware sends `hw_button` with the action `hold` as soon as a press is long. When the button's entity is a lamp
  that can dim, the integration opens its details page then, and ignores the `long` that follows on the release.
- With `details_dim` (`key`, `value`, `idle_s`) the panel uses its hardware buttons for that lamp while the page is
  open. `value` is the brightness (0 = off, -1 = does not dim). It goes out with the page and at every change of the lamp.
- The panel counts up and down itself and sends the event `dim` with `key` and `value` (1 to 100), so a release cannot
  get lost on the way. The lamp is set as for a slide over its button (ADR 0039).
- `idle_s` is 10 when a hardware button opened the page. When a touch opened it, it is 0: the page then closes as every
  other page, but the buttons dim there too.
- Own actions on a hold (`hold_select: custom`) go first. There is no new setting.
- The page shows the brightness on the slider that fans have (ADR 0042). Moving it to 0 leaves the lamp on 1%.

## Consequences

- Firmware without `hold` and `details_dim` does what it did: the page opens on the release.
- Without Home Assistant the page does not open and the buttons do what they do then on home.

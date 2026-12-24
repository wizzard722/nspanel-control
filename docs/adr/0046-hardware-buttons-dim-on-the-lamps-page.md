# 0046. The hardware buttons dim on the page of the lamp

- Status: Accepted; agreed with the firmware (its ADR 0060), which has not built it yet
- Date: 2026-12-24

## Context

Paul wants to dim with the hardware buttons. His first idea was one button that starts again at 0% after 100%. He chose
something better: a long press opens the lamp's page, where the left button dims and the right one brightens, and which
goes back to home when the buttons are not used for a moment. A long press already opened the details page, but only on
the release, and a short press there still switched a lamp or a relay.

## Decision

- The firmware sends `hw_button` with the action `hold` as soon as a press is long. When the button's entity is a lamp
  that can dim, the integration opens its details page then, and ignores the `long` that follows on the release.
- The page shows the brightness on the slider that fans have (ADR 0042), and no longer in its line of text, because the
  slider runs ahead of Home Assistant. Moving it to 0 leaves the lamp on 1%.
- With `details_dim` (`key`, `idle_s`), sent once after `details_slider`, the hardware buttons change that slider. The
  panel counts up and down itself, so a release cannot get lost on the way, and sends the slider's event `detail` at most
  every 250 ms. The lamp is set as for a slide over its button (ADR 0039): one call at a time, then the newest value.
- `idle_s` is 10 when a hardware button opened the page. When a touch opened it, it is 0: the page then closes as every
  other page, but the buttons dim there too.
- Own actions on a hold (`hold_select: custom`) go first. There is no new setting.

## Consequences

- Firmware without `hold` and `details_dim` does what it did: the page opens on the release.
- Without Home Assistant the page does not open and the buttons do what they do then on home.

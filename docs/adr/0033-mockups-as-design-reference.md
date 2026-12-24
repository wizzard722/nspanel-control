# 0033. The mockups are the design reference

- Status: Accepted
- Date: 2026-12-23
- Amends: [ADR 0024](0024-housing-colour.md), [ADR 0025](0025-themes-for-the-custom-firmware.md)

## Context

The screen mockups were only in the firmware repository, and the integration looked different: its own drawing of the
housing, and a dark blue default theme. Paul wants the integration to look like the mockups.

## Decision

- The mockups and their colours are in `docs/mockups/`.
- Every drawing of a panel has the mockups' housing: the sizes of the front, screen and two flat buttons, and the
  colours of the black and the white one.
- `graphite`, the mockups' dark colours, is the default theme of the custom firmware. Its pressed colour is the
  mockups' "on" tile. The dark blue `default-dark` stays, for who picks it.
- The preview keeps drawing what the panel really shows (ADR 0032), so it does not draw what only a mockup has.

## Consequences

- A panel with the custom firmware and no theme of its own changes from dark blue to graphite with this version.
  Until the panel has its configuration, its boot screen is still dark blue: that is compiled into the display.
- These parts of the mockups need the firmware first: a tile that is on in its own colour with a border, rounded
  tiles, page dots, a label above a value, the larger clock, the 3 x 2 tiles with a state line, the thermostat dial
  and the media page. The preview follows once the firmware has them.

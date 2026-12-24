# 0038. A background picture belongs to a theme

- Status: Accepted
- Date: 2026-12-24

## Context

Paul chose five background pictures for the panel (`docs/backgrounds`). A picture is fixed in the display file, and
texts are only readable on it with colours that suit it.

## Decision

- A background is a ready-made theme (ADR 0025) with a picture: `canal-houses`, `polder`, `horizon`, `contours` and
  `dunes`. There is no separate setting, so a picture never gets colours that do not suit it by accident.
- The firmware picks the picture by the `name` in its `theme` action, which exists already. Such a theme keeps its
  name when it has own colours.
- The preview draws the picture when the firmware's `layout.json` lists it (`backgrounds`) and the page shows it
  (`background`).

## Consequences

- Per profile and per panel, as every theme. The default theme has no picture.
- Firmware without the pictures shows only the colours.
- A new picture needs a new display file, and an entry in `THEMES` and `BACKGROUND_THEMES`.

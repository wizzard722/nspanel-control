# 0044. Curtains and screens in their button and on a page of their own

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants curtains and screens on the panel before version 1.0. A button opened and closed them, and the details page had
open, stop and close, but no way to choose a position. Firmware 0.13.15 adds the actions `slot_cover` and `cover` and the
event `cover` (firmware ADR 0052).

## Decision

- `custom_covers.py` holds what the panel gets and what a touch does. Positions are those of Home Assistant: 100 is open.
  The panel turns the drawing of an awning around.
- The device class chooses the drawing: `curtain` and `drape` close from the sides, `awning` is out when open, all others
  come from the top.
- A slide over the button sets the position when the cover supports it. Not on a button that asks first, because sliding
  would skip the question (as in ADR 0039).
- A long press opens the page of the cover. It has only the buttons the cover supports.
- A cover that only knows open or closed has no position (-1): no bar and no percentage.
- Without these actions the details page stays.
- The preview draws the covered part of the button in grey: from the top edge, `max(4, (height * covered + 50) / 100)`
  pixels high, or for curtains from both sides, each `max(4, (width * covered + 100) / 200)` wide. Nothing when open.

## Consequences

- The slats of a blind (tilt) cannot be set on the panel.
- Without Home Assistant the panel greys out the button and the page itself.
- The preview draws the page of the first cover with a button; *Now on the panel* that of the cover the panel shows. The
  buttons work there, dragging in the window does not.

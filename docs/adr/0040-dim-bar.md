# 0040. A bar in a lamp's button shows its brightness

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants to see the brightness of a lamp in its button: a yellowish bar from the bottom edge, as wide as the button.
Paul approved a mockup of it.

## Decision

- The panel draws the bar from the `brightness` it already gets with `slot_dim` (ADR 0039). No new action.
- A button has a bar when it is on and its `slot_dim` brightness is 1 to 100.
- The height is `max(4, (height * brightness + 50) / 100)` in whole pixels, so 1% still shows. The bar keeps the rounded
  corners of the button, and the border, the icon and the texts are drawn over it.
- One colour for dark themes (127, 102, 60) and one for light themes (251, 209, 101), not a mix with the theme: a mix
  turned greenish on the blue `default-dark`. The theme is light when the luma of its tile colour is over 313, the half.
- On a button with a bar the second line is 85% on the way from the accent to the text colour (50% without), to stay
  readable on the bar.
- When the top of the bar is above the bottom of the icon's place, the icon gets the text colour, also an icon with a
  colour of its own. That is a bar of more than 87 pixels: a brightness of 67 and higher.
- No bar while Home Assistant is away: the brightness is then unknown. The preview has no such state.
- The preview draws it for firmware `DIM_BAR_VERSION` and newer.

## Consequences

- A lamp's button that asks for a confirmation has no bar, because it does not dim (`slot_dim` is -1).
- `DIM_BAR_VERSION` is 0.13.14, the first build that is given out with the bar (firmware ADR 0051).

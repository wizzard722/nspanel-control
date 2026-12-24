# 0042. The speed of a fan is a slider on the details page

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants to control a fan before version 1.0. The details page of the custom firmware only had power, slower and faster.
Firmware 0.13.17 adds the action `details_slider` (firmware ADR 0054).

## Decision

- A fan with a speed gets the slider. A touch sets the percentage; 0 turns the fan off.
- The buttons are power, oscillate and direction, as far as the fan supports them, then its presets. When the presets do
  not all fit in the 6 places, the last button chooses the next one. The active preset is also in the info line.
- Firmware without `details_slider` keeps slower and faster.
- 2 seconds after a touch the panel gets the fan's speed again. A fan that rounds 35 to the 33 it had does not change its
  state, so nothing else would correct the slider.

## Consequences

- Without Home Assistant the panel greys out the buttons and the slider itself.
- Sliding over the button of a fan does nothing yet; that stays for lamps (ADR 0039).
- The preview draws the details page of the first fan with a button, else of a lamp, a select or a lock; *Now on the
  panel* that of the entity the panel shows. The slider cannot be moved there.

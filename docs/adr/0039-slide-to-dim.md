# 0039. Sliding over a lamp's button dims it

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants to slide up over a lamp's button to make it brighter, and down to dim it. On the button pages a swipe up or
down already opens the settings and the thermostat (firmware ADR 0046), so the panel must know which buttons dim.

## Decision

- The action `slot_dim` (`page`, `slot`, `brightness`) tells the panel per button whether it dims: -1 = no, 0 to 100 =
  yes, from this brightness. It goes out for every slot with the configuration, and for a slot when it changes. Only a
  panel that has the action (firmware 0.13.11) gets it.
- A button dims when its own entity is a light whose colour modes support brightness. That covers light groups and
  RoomControl's room lights. A state entity of its own does not matter: the slide works on what the button switches.
- A button that asks for a confirmation does not dim, because a slide would skip the question.
- The panel answers with the event `dim` (`page`, `slot`, `value` 1 to 100). The integration sets `brightness_pct`, which
  also turns on a lamp that is off. Per lamp one call runs at a time; then only the newest value follows, so a slow lamp
  does not lag behind the finger.

## Consequences

- No setting: a slide that starts on any other button does what it did.
- The lamp reports its brightness while the finger still slides. The panel keeps its own number until 2.5 s after the
  last step.
- Without Home Assistant the button does not dim.

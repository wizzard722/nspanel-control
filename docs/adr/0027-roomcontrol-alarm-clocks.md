# 0027. RoomControl alarm clocks on custom firmware panels

- Status: Accepted
- Date: 2026-12-08

## Context

RoomControl (github.com/wizzard722/RoomControl) has alarm clocks per room: a switch per clock (on/off, attribute
`ringing`) and a *stop* button. Paul wants to turn them on and off from the panel and to stop a ringing one there.
RoomControl already sends its messages to panels with `notification_show`, which the custom firmware keeps.

## Decision

- A slot on a clock's switch turns it on and off like any switch; nothing special is needed.
- A long press on that slot while the clock rings presses the clock's stop button instead of opening details.
- When a clock in the panel's room (the panel's area) starts ringing, the panel gets a `warning` message with a
  *Stop* button and no sound of its own (the clock makes the sound). *Stop* presses the stop button.
- Clocks and their stop buttons are found in the entity registry by RoomControl's unique IDs
  (`roomcontrol_clock_<room>_<id>_enabled` and `..._stop`), so a renamed entity keeps working. No change to
  RoomControl.

## Consequences

- If RoomControl changes its unique IDs, `custom_roomcontrol.py` must follow.
- Only panels in the clock's area show the message; others can still stop it with a long press on a slot.
- ADR 0036 adds pages to change the clocks on the panel.

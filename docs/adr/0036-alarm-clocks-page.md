# 0036. RoomControl's alarm clocks can be set on the panel

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0027](0027-roomcontrol-alarm-clocks.md); the other side of firmware ADR 0045

## Context

With ADR 0027 a clock can be switched and stopped on the panel, but not changed. Firmware 0.13.0 has pages for the
clocks of the room, one clock and its options, and RoomControl gets the actions `get_alarm_clocks` and
`save_alarm_clock`. The three projects agreed on that interface before building.

## Decision

- RoomControl keeps the clocks; this integration only passes them on and holds no copy that outlives a change.
- `custom_wakeups` puts the page in the page ring. It is off by default, like the kitchen timer and the stopwatch:
  RoomControl knows most rooms, and a hall needs no alarm clocks.
- The page is only sent when the panel has the action `wakeups`, and only shown when RoomControl knows the panel's
  room. The clocks are sent again when a clock's switch changes, comes or goes and when RoomControl starts, but only
  when something on the page is different.
- Light, music and curtains are rows of text made in `custom_wakeups.py`. A tap takes the next value, a long press the
  one before. With more than 6 rows the last one shows the rest. A volume never goes from quiet to the loudest.
- The options are a draft until *Save*. Saving sends the time, days, once and on from the panel and only the options
  that were changed, so persons, vacation and the rest stay as they are in RoomControl.
- When RoomControl refuses, the panel gets a message and the clocks as they are.
- The room of a clock comes from its unique ID, no longer from the area of its device. That area is empty when a sensor
  of RoomControl created the device, and then a ringing clock showed no message.

- The preview and *Now on the panel* draw the list, from what was sent to the panel, and its switches work there. One
  clock and its options are not drawn: the panel does not report the time while it is being set.

## Consequences

- Clocks are removed, and their name, persons and vacation set, in RoomControl.
- Music can only be chosen from what RoomControl's clocks already play; without any there is no music button.
- The panel shows at most 9 clocks, 3 on a page. It does not report which 3, so *Now on the panel* starts with the first.

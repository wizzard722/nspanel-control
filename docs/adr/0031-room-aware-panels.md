# 0031. Room-aware panels: a profile can belong to rooms

- Status: Accepted
- Date: 2026-12-08

## Context

Paul wants room-aware panels: a panel should show what belongs to the room it hangs in, without picking a profile
by hand for every panel. Home Assistant already knows the room: the panel's device has an area. Ready-made profiles
(ADR 0020) can already fill a profile from an area.

## Decision

- A profile has an optional list of **rooms** (`areas`, Home Assistant area ids), kept next to its settings. A room
  belongs to at most one profile: linking a room to a profile takes it away from any other profile.
- The profile editor shows the rooms as chips, with a list to add one (rooms of another profile show its name).
  `nspanel_easy/profiles` returns `areas`, `nspanel_easy/profiles/save` takes them.
- A profile made from a template for a room is linked to that room, unless the room already has a profile.
- **Setting up a panel**: the profile step suggests the profile of the panel's room. Choosing *New profile* in a room
  without a profile builds it from the room type that fits the room (ADR 0020) and links it to the room.
- **Moving a panel**: when its device moves to another room that has a profile, and the panel uses a room profile
  (a profile linked to rooms), it switches to the new room's profile and reloads (`rooms.py`). A profile picked for
  its own sake (no rooms) is never replaced.
- **Choosing the room on the page** (2026-12-24): the *Overview* tab of a panel sets the area of its device in Home
  Assistant, with Home Assistant's own command; the integration keeps no area of its own. When the panel would switch
  profile with it, the page says so first and waits for a yes.
- Backups hold the rooms, as part of the profile.

## Consequences

- New panels need no choice when their room is known, and moving a panel brings its buttons along.
- Rooms are Home Assistant area ids; a deleted area stays in the list until it is removed in the editor.
- The custom firmware already shows the room name and finds RoomControl clocks per area (ADR 0023, 0027).

# 0041. What a person hides or moves on RoomControl's pages is stored by key

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0037](0037-roomcontrol-on-the-panel.md)

## Context

RoomControl's pages fill themselves, and could only be switched on or off per part. The person wants to see in the
settings what is filled in, hide some buttons and put others in another position. The pages keep changing: RoomControl
adds, removes and renames things, and one profile can serve several rooms.

## Decision

- The setting `custom_roomcontrol_layout` holds only the person's choices:
  `{"hidden": [key], "order": {"room": [key], "house": [key], "energy": [key], "departure": [key]}}`.
  The pages themselves are still not stored.
- A key is the domain and the unique ID without the room (`switch:_dim`, `light:_group_a`, `switch:vacation`), the
  registry ID for a climate entity, and a fixed word for a group of the energy page or a button under *Everything in
  order?*. A new name or entity ID changes nothing, and one choice counts for the same button in every room.
- What is not in the order comes after the item it follows by default, so something new shows up in its own place. A key
  that is away is ignored and kept: when it returns, it is hidden or in its place again.
- A button can move between the pages of the room and the house. The eight places of the energy page are fixed: moving
  changes places, hiding leaves the place empty. A hidden thermostat leaves the climate page unfilled; the air
  conditioner does not take its place.
- `nspanel_easy/roomcontrol` answers what is filled in for a panel or a profile, with unsaved settings on top. For a
  profile it has the buttons of all its rooms. Whoever saves an order sends **all** keys of that part in the order
  shown, also the ones marked `away`, so that nothing is forgotten.

## Consequences

- The confirmation of *Vacation* and *Lock all* belongs to the button and moves with it.
- A panel's own layout replaces the one of its profile as a whole, like every setting.
- A lamp group that is removed and made again in RoomControl has a new unique ID, so it counts as new.
- The lines of *Coming up* and of what is still open can not be hidden one by one; the whole part can.
- The settings screen for it is part of [ADR 0045](0045-tap-a-place-settings-screen.md).

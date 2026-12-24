# 0037. RoomControl fills free pages of the panel by itself

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0027](0027-roomcontrol-alarm-clocks.md) and [ADR 0036](0036-alarm-clocks-page.md)

## Context

RoomControl knows the room a panel hangs in: its lamps, curtains, fan, schedule, what it is going to do and whether
there is smoke. Until now each of those had to be put on a button by hand, in every profile. With twelve panels that is
not done. The panel also has to stay usable while Home Assistant is away or restarting.

## Decision

- `custom_roompages.apply` lays RoomControl's pages over the settings of a panel **each time they are read**. Nothing
  is written into a profile, so an export, a backup and the editor only contain what a person chose.
- Only **free** pages are used, after the last page with a button or a row of the person. Without room for everything,
  the house goes before a second page of the room. The main climate entity and the utilities page are only filled when
  the person has none.
- `custom_roomcontrol` is a list of parts: `room`, `house`, `climate`, `energy`, `upcoming`, `departure`, `smoke`. The
  general choice on the page's *General* tab counts for every panel with the custom firmware; a profile or a panel can
  differ. All parts are off by default.
- RoomControl's entities are found by the identifier of its device and their unique ID, never by their name. Entities
  that are disabled or hidden are left out, and a part whose entity does not exist (yet) shows no page.
- The existing pages of the firmware are used: button pages, entity pages with rows of text, the climate page, the
  utilities page and messages. A `select` opens its options on the details page.
- **No tile and no row unlocks a door**: locks are not among the tiles. Vacation, *Devices off*, *Lock all* and *All safe*
  ask first, with the same message as a button marked *confirm*.
- Smoke is a message of level `alarm` that stays until it is closed. Its id is `roomcontrol_smoke`, so that a message
  RoomControl sends itself with that id takes its place. *All safe* that is not confirmed brings the alarm back,
  and so does a message of RoomControl that closes by itself while there is still smoke.

### Without Home Assistant

- The panel keeps its pages. While Home Assistant starts, a panel only gets a configuration when it asks for one; the
  others get it once everything has started, so nobody sees half-filled pages.
- A panel that comes back online gets its configuration again, because changes in between did not reach it.
- What comes up is shown with its time, and with its date when that is not today: an old list shows that it is old.
- When RoomControl itself is away, the pages say so, energy shows "-", and no smoke alarm is taken for over.
- From firmware 0.13.1 (its ADR 0047) the panel greys out what needs Home Assistant and asks for its configuration on
  every connection. For all pages, not only RoomControl's:
  - `slot_relay` tells it which slots switch its own relays; those keep working. A button that asks first is left out,
    because the panel alone would not ask.
  - An open details, climate, media or graph page gets its values again, before `config_done`. After a restart of Home
    Assistant the panel's sensors *Detailed entity* and *Current page* say what is open; nothing opens another page.
    The action `graph_key`, right after `graph`, gives the panel the entity of an open graph for that.
  - A smoke alarm that starts or ends while the panel is away reaches it when it is back.

## Consequences

- `room`, `house`, `climate` (the thermostat), `energy` (car, price and good moment) and `smoke` work with RoomControl
  5.14. Taking over a room, *Coming up*, *Everything in order?*, the energy of the house, *All safe* and the air
  conditioners need the RoomControl release after it: `switch …_manual`, `sensor …_upcoming`,
  `sensor roomcontrol_departure`, `button roomcontrol_all_off`, `sensor roomcontrol_energy_now`,
  `button roomcontrol_smoke_clear` and the attribute `climate_entities` of the room's light. Agreed on 2026-12-24.
- RoomControl's *all off* leaves the lights on, so the panel calls it *Devices off*, *not the lights*.
- After *All safe* the alarm message makes way for "All safe", which closes by itself after 30 seconds: a message with
  the same id replaces the earlier one, so the firmware needs no action to close a single message.
- The preview and *Now on the panel* draw the button and climate pages; pages with rows and utilities only count in the
  dots, as before.
- A select with more than six options shows five and *Next*.

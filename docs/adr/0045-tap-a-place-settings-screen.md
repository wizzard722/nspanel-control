# 0045. Panels on the custom firmware get a settings screen of their own

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0011](0011-options-flow-points-to-page.md) and [ADR 0041](0041-hide-and-move-roomcontrol-buttons.md)

## Context

The settings of a panel were a list of cards that follows the pages and limits of NSPanel Easy. For the custom firmware
half of the fields do nothing, and it is hard to see which field ends up where on the screen. Out of three mockups Paul
chose the one that starts from an empty screen: tap a place, choose what goes there.

## Decision

- The device model decides: a panel on the custom firmware gets the new screen, any other panel keeps the cards. A
  profile gets the new screen when all its panels are on the custom firmware, and a switch when it has both.
- It is another view of the **same settings**. No key is added or moved for it, so existing profiles, the backup and the
  drivers do not change. Only an empty place (below) is new: older versions do not accept it.
- The preview tells where the places are: `nspanel_easy/preview/render` answers `places` from the firmware's `layout.json`, so
  the page has no positions of its own. The alarm and the QR code share one place on home, a half each.
- An empty place between two buttons is `{}` in `button_pages[].buttons`. The values on home close up, as on the panel.
- The person adds and removes pages. Alarm clocks, kitchen timer, stopwatch and media player are pages of their own. The
  weather page is there by itself, as before; `custom_weather: false` leaves it out (1.0.1) by sending empty days. The
  thermostat opens from the top; the QR code and the alarm have a fixed place on home.
- RoomControl's pages are hidden and moved with ADR 0041. Choosing something else for such a page, or *Make this page
  my own*, copies its buttons to an own page and hides them on RoomControl's. Not for a profile with several rooms:
  every room has its own buttons there.
- Saving for the whole profile writes only the changed keys to the profile and lets the panel follow it for those keys.
- Locks are not offered: nothing on the panel unlocks a door.

## Consequences

- Settings without a place on the screen stay in a list below it.
- A setting the custom firmware does not use is left out (1.0.1). One that works but is rarely needed is shown only
  while it has a value, so nobody is stuck with it. The stored values stay, for panels that go back to NSPanel Easy.
- The two screens share the fields of the cards, so a new field is written once, but it has to be given a place in the
  new screen by hand.
- An emptied page is not stored, so a page without buttons is gone after leaving the editor.
- A page made your own no longer gets what RoomControl adds later.
- The order of the kinds of pages is the firmware's and can not be changed.

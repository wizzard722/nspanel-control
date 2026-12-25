# 0050. Empty one panel

- Status: Accepted
- Date: 2026-12-25
- Extends [ADR 0045](0045-tap-a-place-settings-screen.md)

## Context

Paul wants a reset per panel that leaves all its settings empty, also on its screen. Most of what a panel shows comes from
its profile, which other panels share. A panel without any setting is not empty either: it shows the weather, its own
temperature and RoomControl's pages.

## Decision

- The button is at the bottom of a panel's settings, for administrators, and asks first.
- The panel leaves its profile and loses its own settings. The profile and other panels do not change.
- The few things that fill a panel by themselves are stored as switched off (`BLANK` in `settings.py`). What is left is the
  time and the date.
- The language stays: without it the date turns English.
- A profile picked later works in full: what the reset switched off follows that profile again.
- The weather of the first weather entity in the house is not used while both the weather page and the outdoor temperature
  are off.

## Consequences

- A panel without a profile keeps its settings itself, until it gets a profile again. Moving it to a room with a profile
  gives it that profile, but what the reset switched off then stays off.
- The panel's own settings are gone; only a backup of NSPanel Control brings them back.
- Something new that fills a panel without a setting has to go into `BLANK`.

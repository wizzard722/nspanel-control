# 0049. After a move to the custom firmware, ask about the old profile

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0023](0023-driver-for-the-custom-firmware.md) and [ADR 0045](0045-tap-a-place-settings-screen.md)

## Context

A panel that moves from NSPanel Easy to the custom firmware keeps its profile. That profile holds settings the custom
firmware does nothing with, and often a utilities page without values, which then stands in the settings screen.

## Decision

- The settings of such a panel, and its profile, ask whether the old profile may go. Nothing happens without an answer.
- A profile is old when it was taken over from the blueprint, or has settings that only NSPanel Easy uses
  (`old_profile.py`). So the question also comes for panels that moved before this version.
- "Yes" makes a new profile with what works on the custom firmware, for every panel on that firmware with the old one,
  and links it to the same rooms. A person can also choose an existing profile; then only this panel moves.
- The old profile is deleted only when no panel uses it any more. The question names what is lost and which panels keep it.
- "No" is kept with the panel, for that profile. Another old profile asks again.

## Consequences

- A setting that the custom firmware starts to use has to leave the list in `old_profile.py`.
- The copy of the blueprint's inputs goes with the old profile. A backup of NSPanel Control brings it back.

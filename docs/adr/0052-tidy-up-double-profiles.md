# 0052. One profile per take-over, and tidy up unused profiles

- Status: Accepted
- Date: 2026-12-25
- Extends [ADR 0013](0013-take-over-from-blueprint.md)

## Context

Every take-over from the blueprint made a new profile, also of an automation that was taken over before, and the page
ticked all automations again each time. After a few times there were three profiles with the same name per room, and
nothing told which one a panel used.

## Decision

- A take-over uses the profile an earlier one made, as long as its settings and the kept inputs are the same.
- When they differ, a new profile is made and nothing is overwritten. It gets a number behind the name.
- The page ticks only automations that are on and were not taken over before.
- The General tab lists the profiles without a panel. Ticked are only those of which another profile that stays has the
  same settings and blueprint inputs. The others say in what they differ, and a person ticks them.
- A profile linked to a room is never ticked: a new panel in that room gets it.
- Nothing is deleted without a yes, and Home Assistant refuses a profile that a panel uses by then.

## Consequences

- Profiles that differ only because an older version took over less have to be ticked by hand.
- A profile made by hand that no panel uses is in the list too.

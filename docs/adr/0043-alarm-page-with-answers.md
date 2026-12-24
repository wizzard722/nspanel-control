# 0043. The alarm page says why a code is refused

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants an alarm panel before version 1.0. The alarm page of the custom firmware (ADR 0023) said nothing when a code
was refused, and lost a running countdown when the panel or Home Assistant restarted. Firmware 0.13.16 adds the action
`alarm_info` (firmware ADR 0053).

## Decision

- While the alarm is armed and has a code, the arm modes stay on the page with the current one marked, and the check key
  disarms. Without a code the panel has no check key, so there the page keeps its *Disarm* button. The same goes for
  arming, pending and triggered: then disarming is the only thing to do.
- The keypad is hidden while the alarm is off and does not want a code to arm (`code_arm_required`).
- A refused mode shows an error. Some alarms ignore a wrong code without an error, so an alarm that has not reacted
  after 4 seconds counts as refused too.
- After a reconnect the panel gets the open alarm page again while the alarm is triggered, and what is left of the
  countdown. Only with `alarm_info`: older firmware opens a countdown again that the user has hidden.
- A button with the panel's alarm opens the alarm page. An alarm that is not the panel's has no controls.
- The code is passed on to Home Assistant and nothing else: it is not kept, and not in the log.

## Consequences

- After a restart of Home Assistant the alarm's state looks new, so the countdown can then show too many seconds.
- A slow alarm can show the error for a moment; its next state takes it away.
- The panel has 4 mode buttons: *Bypass* only shows when the alarm has fewer than 4 other modes.
- The preview draws the alarm page from firmware 0.13.16. Its keys and modes do nothing there: a tap opens the alarm in
  Home Assistant, so no code passes through the page.

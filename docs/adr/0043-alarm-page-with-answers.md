# 0043. The alarm page says why a code is refused

- Status: Accepted
- Date: 2026-12-24

## Context

Paul wants an alarm panel before version 1.0. The alarm page of the custom firmware (ADR 0023) said nothing when a code
was refused, and lost a running countdown when the panel or Home Assistant restarted. Firmware 0.13.16 adds the action
`alarm_info` (firmware ADR 0053).

## Decision

- From firmware 0.13.22 the page has one bar with all modes, *Disarm* first, and lights the current one. The panel opens
  the keypad when a mode is chosen that wants a code, and at once while pending or triggered (`ok`). Firmware with this
  bar is known by its action `alarm_button`. Older firmware gets the arm modes while the alarm is off and only *Disarm*
  in every other state.
- `alarm_button` puts a button on home that opens the page: `custom_alarm_button`, off by default, with an own name in
  `custom_alarm_button_name`. The panel gives it the icon and the colour of the alarm. The page then leaves the page ring.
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
- The panel has 4 mode buttons: *Bypass* only shows when the alarm has fewer than 4 other modes. In the bar *Disarm*
  takes one, so an alarm with all other modes loses *Vacation* there.
- From one armed mode to another the panel asks for a code that is not always needed.
- The preview draws the alarm page and the button from firmware 0.13.22. The modes do nothing there: a tap opens the alarm
  in Home Assistant, so no code passes through the page. The panel does not say when its keypad is open: *Now on the panel*
  then shows the page behind it.

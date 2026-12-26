# 0053. No wake on motion while the alarm is on inside

- Status: Accepted
- Date: 2026-12-26
- Extends [ADR 0023](0023-driver-for-the-custom-firmware.md)

## Context

Paul wants the screen to stay off on motion while the alarm is *Armed home* or *Armed night*, as an option. On the custom
firmware the integration follows the motion sensors and calls the panel's action `wake`. On NSPanel Easy the panel
subscribes to the sensors itself.

## Decision

- `custom_no_wake_alarm`, off by default: the integration does not call `wake` while the panel's alarm
  (`custom_alarm_entity`) is armed home or armed night. The firmware does not change.
- In every other state, also *Armed away* and *Triggered*, motion wakes the screen as before.
- While the alarm is unavailable its last known state counts, so a short drop-out at night does not light up the room.
- Only for the custom firmware, as dimming with the alarm.

## Consequences

- A tap, a message and the alarm page still turn the screen on: they do not use the motion sensor.
- Without Home Assistant motion never wakes the panel, with or without this option.

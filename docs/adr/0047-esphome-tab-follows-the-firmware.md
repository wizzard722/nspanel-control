# 0047. The ESPHome tab shows what the firmware in the YAML has

- Status: Accepted
- Date: 2026-12-24
- Extends [ADR 0016](0016-esphome-dashboard.md)

## Context

The ESPHome tab listed the add-ons of NSPanel Easy for every panel. The custom firmware has none of those files: a line
for one of them in its YAML would break the build. Its TFT upload and its thermostat are part of the firmware; its own
optional packages are the Bluetooth proxy and the encryption of the connection.

## Decision

- The YAML decides which firmware it builds: `nspanel_custom.yaml` or the custom firmware's repository, or else the
  repository of NSPanel Easy. Only a YAML that names neither goes by the model of the panel.
- For the custom firmware the tab shows one switch, the Bluetooth proxy. The server refuses every other add-on and every
  substitution, whatever a page asks for.
- The new line copies the place and the release (`@v1.0.0`) of the firmware's own line, as a package or as a file in a
  list, whichever the YAML uses. A form without a line of its own is refused, with a message, not guessed at.
- The encryption is not a switch: without the right key in Home Assistant the panel would be out of reach.
- A panel on the custom firmware without a YAML gets no offer to write one: that YAML would be NSPanel Easy's.

## Consequences

- A new optional package of the firmware has to be added to `CUSTOM_ADDONS` here.
- With local files the package file has to be in the same folder as `nspanel_custom.yaml`; the build says so if it is
  not, and the copy of the old YAML can be put back.

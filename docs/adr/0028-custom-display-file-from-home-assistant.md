# 0028. The custom firmware's display file comes from Home Assistant

- Status: Accepted
- Date: 2026-12-08

## Context

Firmware ADR 0019 and 0037: panels with the custom firmware should get their display file (TFT, about 7 MB) over the
local network from Home Assistant, of the firmware release the integration pins, and the NSPanels page should update
one panel or many at once.

## Decision

- `custom_release.py` pins the firmware release (`CUSTOM_REF`: a tag, or `main` before the first release). It
  downloads that release's TFT from GitHub once, keeps it under `.storage/nspanel_easy_tft/` (main is fetched again
  after an hour), and serves it at `/api/nspanel_easy/custom/<ref>/nspanel_custom.tft` without login, because a
  panel cannot log in and the file is public. The ref is checked against a strict pattern, so no other file can be
  read.
- The websocket command `nspanel_easy/panel/display/upload` (admins) calls `upload_tft` with Home Assistant's
  internal URL on each chosen custom panel; NSPanel Easy panels answer `not_supported` (they have their own button).
  The NSPanels page has an *Upload display* button for the selected panels, next to *Build and install*.
- Firmware updates of custom panels use the existing build through the Device Builder, per panel or for many.
- Amendment (2026-12-24): the upload is refused (`firmware_mismatch`) unless the panel's firmware has the version of
  the pinned release. Firmware and display file share one version, and firmware before 0.11.0 cannot talk to a newer
  display file (the display runs at another baud rate), which leaves the panel without a working screen.

## Consequences

- Display updates work without internet once the file is cached, and are faster.
- Since the first firmware release the integration pins a tag (now `v0.11.0`); a new firmware release means a new
  `CUSTOM_REF` here, so the display file always fits the integration's driver.
- Home Assistant needs an internal URL the panels can reach; without one the command answers `no_url`.

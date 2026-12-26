# Architecture Decision Records

Every decision with lasting consequences gets an ADR. New ADR: copy `template.md`, give it the next number and
set the status to *Proposed* until it is accepted.

| No. | Title | Status |
| --- | --- | --- |
| [0001](0001-integration-instead-of-blueprint.md) | Custom integration instead of a blueprint | Accepted |
| [0002](0002-unchanged-firmware-contract.md) | Use the NSPanel Easy firmware and API contract unchanged | Accepted |
| [0003](0003-esphome-as-transport.md) | ESPHome as transport, entities on the existing device | Accepted |
| [0004](0004-profiles-with-overrides.md) | Profiles with overrides per panel | Accepted |
| [0005](0005-live-preview-from-tft-sources.md) | Live preview from the TFT source files and the icon set | Accepted |
| [0006](0006-follow-upstream.md) | Follow upstream releases automatically | Withdrawn |
| [0007](0007-quality-target-platinum.md) | Quality target Platinum | Accepted |
| [0008](0008-mit-license.md) | MIT license with attribution | Accepted |
| [0009](0009-own-sidebar-page.md) | Own NSPanels sidebar page next to the config flow | Accepted |
| [0010](0010-frontend-as-one-bundle.md) | Frontend as one JS bundle without a build | Accepted |
| [0011](0011-options-flow-points-to-page.md) | The options flow points to the NSPanels page | Accepted |
| [0012](0012-preview-drawing.md) | Drawing the live preview | Accepted |
| [0013](0013-take-over-from-blueprint.md) | Taking over settings from blueprint automations | Accepted |
| [0014](0014-boot-settings-the-firmware-waits-for.md) | Always send the boot settings the firmware waits for | Accepted |
| [0015](0015-details-pages-from-snapshots.md) | Details pages from entity snapshots, and which panel actions are carried out | Accepted |
| [0016](0016-esphome-dashboard.md) | The panel's ESPHome configuration through the ESPHome dashboard | Accepted |
| [0017](0017-control-from-live-view.md) | Controlling the panel from the live view | Accepted |
| [0018](0018-release-check-on-github.md) | Looking up the newest NSPanel Easy release on GitHub | Accepted |
| [0019](0019-panel-health-repairs.md) | Panel health in Repairs | Accepted |
| [0020](0020-profile-templates.md) | Ready-made profiles from a room type and an area | Accepted |
| [0021](0021-backup-and-back-to-blueprint.md) | Backups, and always a way back to the blueprint | Accepted |
| [0022](0022-write-a-missing-esphome-configuration.md) | Write a missing ESPHome configuration | Accepted |
| [0023](0023-driver-for-the-custom-firmware.md) | A second driver for the NSPanel custom firmware | Accepted |
| [0024](0024-housing-colour.md) | The panel's housing colour is a setting | Accepted |
| [0025](0025-themes-for-the-custom-firmware.md) | Ready-made themes for the custom firmware, also for the white panel | Accepted |
| [0026](0026-one-notify-action.md) | One notify action for all panels | Accepted |
| [0027](0027-roomcontrol-alarm-clocks.md) | RoomControl alarm clocks on custom firmware panels | Accepted |
| [0028](0028-custom-display-file-from-home-assistant.md) | The custom firmware's display file comes from Home Assistant | Accepted |
| [0029](0029-hmi-editor-for-the-custom-firmware.md) | An HMI editor for the custom firmware, with the firmware's own rules | Accepted |
| [0030](0030-preview-replays-firmware-actions.md) | The preview draws action pages by replaying the firmware actions | Accepted |
| [0031](0031-room-aware-panels.md) | Room-aware panels: a profile can belong to rooms | Accepted |
| [0032](0032-preview-of-the-custom-firmware.md) | The preview draws the custom firmware from its own layout file | Accepted |
| [0033](0033-mockups-as-design-reference.md) | The mockups are the design reference | Accepted |
| [0034](0034-the-name-nspanel-control.md) | The integration is called NSPanel Control, the domain stays | Accepted |
| [0035](0035-screens-of-the-mockups.md) | The screens of the mockups on the custom firmware | Accepted |
| [0036](0036-alarm-clocks-page.md) | RoomControl's alarm clocks can be set on the panel | Accepted |
| [0037](0037-roomcontrol-on-the-panel.md) | RoomControl fills free pages of the panel by itself | Accepted |
| [0038](0038-background-pictures-are-themes.md) | A background picture belongs to a theme | Accepted |
| [0039](0039-slide-to-dim.md) | Sliding over a lamp's button dims it | Accepted |
| [0040](0040-dim-bar.md) | A bar in a lamp's button shows its brightness | Accepted |
| [0041](0041-hide-and-move-roomcontrol-buttons.md) | What a person hides or moves on RoomControl's pages is stored by key | Accepted |
| [0042](0042-slider-for-a-fan.md) | The speed of a fan is a slider on the details page | Accepted |
| [0043](0043-alarm-page-with-answers.md) | The alarm page says why a code is refused | Accepted |
| [0044](0044-curtains-and-screens.md) | Curtains and screens in their button and on a page of their own | Accepted |
| [0045](0045-tap-a-place-settings-screen.md) | Panels on the custom firmware get a settings screen of their own | Accepted |
| [0046](0046-hardware-buttons-dim-on-the-lamps-page.md) | The hardware buttons dim on the page of the lamp | Accepted |
| [0047](0047-esphome-tab-follows-the-firmware.md) | The ESPHome tab shows what the firmware in the YAML has | Accepted |
| [0048](0048-one-green-run-per-commit.md) | One green CI run per commit | Accepted |
| [0049](0049-ask-about-the-old-profile.md) | After a move to the custom firmware, ask about the old profile | Accepted |
| [0050](0050-empty-one-panel.md) | Empty one panel | Accepted |
| [0051](0051-weather-page-as-the-weather-card.md) | Weather page as the weather card | Accepted |
| [0052](0052-tidy-up-double-profiles.md) | One profile per take-over, and tidy up unused profiles | Accepted |
| [0053](0053-no-wake-on-motion-while-armed.md) | No wake on motion while the alarm is on inside | Accepted |

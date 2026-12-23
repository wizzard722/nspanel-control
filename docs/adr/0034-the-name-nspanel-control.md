# 0034. The integration is called NSPanel Control, the domain stays

- Status: Accepted
- Date: 2026-12-23

## Context

The integration had the same name as Edward Firmo's NSPanel Easy: the firmware and blueprint it works with. Since
ADR 0023 it also drives panels with the NSPanel custom firmware, so the name no longer said what it is.

## Decision

- The visible name is **NSPanel Control** (chosen by Paul). The GitHub repository becomes `nspanel-control`.
- The domain stays `nspanel_easy`, and with it the folder, storage files, websocket commands, actions, entity ids
  and the web component. The sidebar page stays **NSPanels**.
- *NSPanel Easy* is only used for Edward Firmo's firmware, ESPHome package, blueprint and releases, and for the
  attribution in `LICENSE` and `NOTICE.md` (ADR 0008).

## Consequences

- Existing setups keep working without a migration.
- The name and the domain differ; the README says so.
- Home Assistant can't rename a domain. Changing it later needs a migration of config entries, storage, entities and
  the automations that use the actions.
- GitHub redirects the old repository address, as long as no new repository takes the old name.

# Architecture

NSPanel Control (domain `nspanel_easy`, ADR 0034) replaces the NSPanel Easy blueprint automation. It talks to the same ESPHome
firmware and changes nothing there.

## Overview

```
 NSPanel (NSPanel Easy ESPHome firmware)
        │  event esphome.nspanel_easy (boot, icon_names_request, button_click, ...)
        ▼
 ESPHome integration (transport, owns the connection)
        │                                   ▲
        ▼                                   │  actions esphome.<prefix>_component_*, _api_subscribe, _buttons_setup, ...
 NSPanelCoordinator (one per panel) ────────┘
        │  reads settings
        ▼
 ProfileStore (.storage/nspanel_easy.profiles)  +  panel overrides (config entry options)

 NSPanels sidebar page (frontend/nspanel-easy-panel.js)
        │  websocket nspanel_easy/panels, /subscribe, /profiles*, /panel/*, /preview/render, /import/*, /page/settings*
        ▼
 websocket.py ── reads config entries and coordinators, listens to SIGNAL_PANELS_UPDATED
 page.py ─────── registers the page (panel_custom) and keeps its settings (.storage/nspanel_easy.page)
```

| Module | Responsibility |
| --- | --- |
| `__init__.py` | Setup, platforms, discovery of new panels, registering actions, websocket and page |
| `config_flow.py` | Wizard (device, profile), reconfigure (switch profile), options: rename the profile, link to the page |
| `coordinator.py` | One panel: handle events, send settings, availability, version check, recent happenings (in memory) |
| `settings.py` | Pure functions: merge settings and turn them into firmware payloads |
| `profiles.py` | Store shared profiles and report changes |
| `versions.py` | Parse and compare firmware and API versions |
| `icons.py` | Icon names of the NSPanel Easy icon set |
| `entity.py`, `sensor.py`, `button.py` | Entities on the panel's ESPHome device |
| `services.py` | Action `nspanel_easy.resync` |
| `diagnostics.py` | Diagnostics download; the runtime part comes from the coordinator, as on the Diagnostics tab |
| `websocket.py` | Websocket commands of the sidebar page (read: everyone unless limited, write: admins) |
| `page.py` | Registration of the NSPanels page and its general settings (`admin_only`, `custom_roomcontrol`) |
| `blueprint_import.py` | Take over settings from blueprint automations in automations.yaml (ADR 0013) |
| `preview.py` | Live preview: what each component of a page shows, from `data/preview.json` (ADR 0012) |
| `preview_pages.py` | Live preview of the pages filled by firmware actions: plays those actions on the TFT layout (ADR 0030) |
| `preview_details.py` | Live preview of the details pages, drawn from the entity's state (ADR 0030) |
| `ha_icons.py` | The icon Home Assistant shows for an entity, for the custom firmware (ADR 0023) |
| `custom_preview.py` | Live preview of the custom firmware: its `layout.json` filled with the actions sent to it (ADR 0032) |
| `custom_roompages.py` | RoomControl on the free pages of a custom firmware panel: laid over the settings when they are read, never stored; only what a person hid or moved is (ADR 0037, 0041) |
| `schema.py` | What the page may save: validation of settings and the setting keys per card |
| `panel_hardware.py` | Hardware buttons, relay chips and the home page's own buttons (ADR 0014) |
| `entity_pages.py`, `details.py` | Entity pages, QR page and entity details pages (ADR 0015) |
| `climate_page.py`, `page_values.py` | Climate chip and climate page; values of the climate and water heater pages |
| `weather_pages.py`, `home_values.py`, `screen.py`, `utilities.py` | Weather pages; home values and graph page; screensaver and notifications; utilities page |
| `actions.py` | Own actions of buttons, run as a script sequence |
| `esphome_config.py`, `firmware.py` | The panel's ESPHome YAML and add-ons, a new YAML when there is none; build and install with progress; the add-ons follow the firmware the YAML builds (ADR 0016, 0022, 0047) |
| `upstream.py` | The newest NSPanel Easy release on GitHub (ADR 0018) |
| `backup.py`, `blueprint_export.py` | Integration backup and restore (JSON); export to blueprint automations, the reverse of the import (ADR 0021) |
| `templates.py` | Ready-made profiles: a room type filled with an area's entities (ADR 0020) |
| `health.py` | Repairs for a panel that stays offline or runs older firmware (ADR 0019) |
| `frontend/nspanel-easy-panel.js` | The NSPanels sidebar page: one bundle without a build (ADR 0010), with a settings screen of its own for the custom firmware (ADR 0045) |

## Principles

1. **The firmware leads.** The API contract of the NSPanel Easy firmware (`api_version`, actions, events)
   decides what the integration does. We don't deviate from it and pin the version in `const.py`.
2. **No connection of our own to the panels.** ESPHome is the transport: no polling and no external library.
   Two exceptions use Home Assistant's own sessions: the ESPHome dashboard (Device Builder) for reading the
   YAML and building firmware (ADR 0016), and one anonymous GitHub lookup of the newest release (ADR 0018).
3. **The panel asks, the integration answers.** Like the blueprint since v2026.11.18, the integration doesn't
   push settings; it sets `settings_stale` and the panel requests them itself, in its own time slot. That keeps
   12 or more panels that start at the same time calm.
4. **Set up once, use everywhere.** Settings belong to a profile. A panel only records what differs.
   Effective settings = defaults ← profile ← panel; RoomControl's pages come on top, on pages left free (ADR 0037).
5. **Keep logic pure.** Everything that computes payloads lives in `settings.py` without Home Assistant state,
   so it can be tested on its own and follow upstream changes easily.
6. **Match the blueprint where behaviour is visible.** Button actions, icon choice and ordering follow the
   blueprint, so a panel looks and works the same after switching.
7. **Quality is a requirement.** The target is Integration Quality Scale Platinum: strict typing, ≥ 95% test
   coverage, translatable texts, diagnostics and repairs. `quality_scale.yaml` tracks the status.
8. **Following upstream is done by hand.** `upstream.json` records which NSPanel Easy release the integration
   follows; a new release is ported on request (the automatic check was removed, see ADR 0006).
9. **The page shows, Python decides.** The sidebar page gets ready-made data through the websocket and computes
   nothing that is needed elsewhere. All rules and checks live in Python, where they are tested.
10. **Everyone may look, administrators change.** Reading is open to every user unless an administrator limits
    the page; every write command requires an administrator. Switching an entity from the live view is open to
    readers, as they may switch it in HA anyway (ADR 0017).
11. **One shared state per Home Assistant.** Profiles, the release and builds are kept once per HA instance
    (`hass.data`), created under a lock, and every panel reads that one copy; panels never keep their own copy.
12. **Problems surface where users look.** Lasting problems with a panel go to Repairs and clear themselves
    when solved (ADR 0019); short ones only go to the log and the Diagnostics tab.
13. **One integration, a driver per firmware.** Profiles, the page, health and the button logic are shared; only
    the translation into a firmware's actions and events differs per driver. The device model picks the driver
    (ADR 0023).
14. **Draw the panel as it hangs.** Every drawing of a panel uses its housing colour, black or white (ADR 0024).
15. **A theme is data.** A new theme is one named entry of colours; light themes go with the white panel (ADR 0025).
16. **One action per intent.** An automation says what it wants (show a message) once; the drivers translate it for
    each firmware (ADR 0026).
17. **Updates over the local network.** Files a panel needs come from Home Assistant, not from the internet at update
    time (ADR 0028).
18. **One set of rules, checked twice.** The editor checks a layout as the firmware's generator does, for quick
    feedback, and Python checks it again before saving, so a saved layout always builds (ADR 0029).
19. **The room decides, the user can overrule.** A panel takes the profile of its room; a profile picked by hand is
    never replaced (ADR 0031).
20. **Set it where you see it.** On the custom firmware a setting that has a place on the screen is made by tapping that
    place in the drawing; only what has no place is a field in a list (ADR 0045).

## Decisions

See [adr/](adr/README.md).

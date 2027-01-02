<img src="docs/images/icon.png" alt="NSPanel Control integration icon" width="128" align="right">

# NSPanel Control – Home Assistant integration

A Home Assistant integration for Sonoff NSPanels running the [NSPanel Easy](https://github.com/edwardtfn/NSPanel-Easy)
firmware, and for NSPanels with the [NSPanel custom firmware](https://github.com/wizzard722/nspanel-custom-firmware).
It replaces the NSPanel Easy blueprint: no more automation per panel, but setup through **Devices & services**,
shared **profiles** for many panels and rooms, and an **NSPanels** page in the sidebar.

NSPanel Control was called *NSPanel Easy* until v0.31.0. The domain is still `nspanel_easy`, so existing setups,
entities and automations keep working (ADR 0034). *NSPanel Easy* now only means Edward Firmo's firmware and blueprint.

> Status: NSPanel Easy panels: the home page, chips, button and entity pages, details, climate, weather,
> QR code, hardware buttons, screensaver, date/time and icons work. Custom firmware panels (v1.0.7): all pages and
> features are built; they still need testing on a real panel. See [Known limitations](#known-limitations).

## What it does

- Binds to the panel's existing ESPHome device; it has no connection of its own.
- Answers the panel's requests (settings, icon names) and runs button presses.
- Lets the panel follow entities itself through the firmware's API subscriptions: no automation run per state change.
- Profiles: set up once, use on every panel. Each panel can override settings.
- Checks the firmware and API version and reports problems in **Repairs**, as well as a panel that stays
  offline for 15 minutes and a panel whose firmware is older than the newest NSPanel Easy release.
- An **NSPanels** page in the sidebar with all panels at a glance.
- Rooms: a panel takes the profile of the room it hangs in.
- One `nspanel_easy.notify` action for messages on one, several or all panels.
- A second driver for the custom firmware, with its own pages, alarm, timer, thermostat, display updates from Home
  Assistant and an HMI editor.

### Use cases

- Twelve panels in a house with three profiles: *Living areas*, *Bedrooms* and *Annex*.
- One panel in the living room with its own lights on button page 1, everything else from the profile.
- After a change to a profile, every panel with that profile fetches its new settings.
- A panel moved from the hall to the kitchen shows the kitchen's buttons.
- The doorbell rings: every panel shows it on top of other messages, with a button to open the door.

## Supported devices

| Device | Supported |
| --- | --- |
| Sonoff NSPanel (EU/US, landscape) with NSPanel Easy firmware ≥ 2026.11.18 | Yes |
| NSPanel with older NSPanel Easy firmware | No: update the firmware first |
| Sonoff NSPanel EU with the [NSPanel custom firmware](https://github.com/wizzard722/nspanel-custom-firmware) v1.0.7 (API 1) | Yes, see [Panels with the custom firmware](#panels-with-the-custom-firmware) (ADR 0023) |
| NSPanel Pro, or an NSPanel with other firmware | No |

The integration follows NSPanel Easy **v2026.12.0**, API version **4.0** (see `upstream.json`).

## Installation

Requirements: Home Assistant 2026.11 or newer, and the panel must already be in the ESPHome integration.

1. Go to **Settings → Marketplace** (formerly HACS), choose **Add from link**, add
   `https://github.com/wizzard722/nspanel-control` and install **NSPanel Control**. The Marketplace asks for a GitHub
   connection for this. Updates show up under **Settings → Updates**.
   Or copy `custom_components/nspanel_easy` to `config/custom_components/`, or unzip `nspanel_easy.zip` from the
   [latest release](https://github.com/wizzard722/nspanel-control/releases/latest) there.
   For a pre-release, enable and turn on the *Pre-release* switch of NSPanel Control's Marketplace device. Make a
   backup first: going back is restoring it.
2. Restart Home Assistant.
3. New panels show up under **Settings → Devices & services** as *Discovered*. Or choose
   **Add integration → NSPanel Control**.
4. Then turn off the old NSPanel Easy blueprint automation of that panel.

### Setup fields

| Field | Description |
| --- | --- |
| NSPanel device | The panel's ESPHome device (model `NSPanel-Easy` or `nspanel-custom-firmware`). |
| Profile | An existing profile, or *New profile*. The profile of the panel's room is suggested; a new profile in a room is built for that room (see *Rooms*). |
| Name of the new profile | Only for a new profile. |
| Date format, Time format | `strftime` format, for example `%A, %d.%m` and `%H:%M`. Only for a new profile. |

To pick another profile later, use **⋮ → Reconfigure** or the panel's Overview tab on the NSPanels page.

## Configuration

Panels and profiles are set up on the **NSPanels** page in the sidebar (see below). **Configure** on the
integration entry only points there. Settings belong to a profile; a panel can have its own setting per card.

| Card | Setting | Description |
| --- | --- | --- |
| Date and time | Date format, Time format | `strftime` format of the date and the clock; pick one or type your own. |
| | Compact units | Values without a space before the unit (21°C). |
| Home page | Weather | Weather entity; empty = the first one found. |
| | Outdoor temperature | Sensor or weather entity; empty = the weather's temperature. |
| | Indoor temperature | Sensor or climate entity; empty = the panel's own temperature sensor. |
| | Show outdoor/indoor temperature | On or off on the home page. |
| | Values | Up to 4 entities with a unit. |
| | Outdoor/indoor temperature colour | Text colour of the temperatures on the home page. |
| Home value 1–4 | Icon, icon and text colour, Graph (min, max) | Per home value; with *Graph*, a tap on the value opens a graph of the last 24 hours (5-minute means from the recorder). |
| | Weather pages: maximum first | The weather pages (today and the next four days) show the maximum temperature before the minimum. |
| Chips | Chips | Up to 7 status icons at the top. NSPanel Easy shows one while its entity is on; on custom firmware it is always there, grey while the entity is off. |
| Button page 1–4 | Page title | Title at the top. |
| | Buttons | Up to 8 buttons: entity, name, icon, colour, confirm, state from another entity and own actions on a tap (run in addition). A short press toggles (light, switch, cover, scene, script, ...). |
| Home page buttons | Buttons, Icon size | The 7 buttons of the home page (entity, name, icon, confirm). |
| Hardware buttons and relays | Left/right button, bars, labels, relays | Entity, label, colour, bar; own actions on a click (in addition), a double click and a hold (*custom*). Relay local fallback and chip icons. |
| Colours, units and fonts | Date/time colour, temperature unit, decimal separator, sizes, housing colour (black or white, for the drawings) | The panel-wide display options. |
| Entity page 1–4 | Page title, Entities | Up to 8 entities with their value (rounded as in Home Assistant, states translated). |
| Entity pages: display | Value alignment, Show icons | As the blueprint's entity page options. |
| Climate | Main climate entity, Climate chip | Chip on the home page and the climate page. The panel's own thermostat is left to the panel. On custom firmware the chip takes a place that none of your own 7 chips uses. |
| | Climate page buttons | Two own buttons on the climate page (entity, icon, colour). |
| Panel sensor, relays and thermostat | Calibration reference | A room sensor or climate the panel calibrates its own temperature sensor against (the panel does the calibration itself). |
| | Own thermostat regulates on the reference | The panel's thermostat (Climate add-on) uses the reference directly. |
| | Relay 1/2 entity, Own thermostat entity | Only when the panel's entities were renamed and are not recognised. |
| Tapping a button | A tap | *Switch*, or *open the details page when there is something to adjust*. A long press always opens the details page. |
| QR code | Title, Fixed value, Entity, Button on the home page | The QR code page; the entity's value goes before the fixed value. The button (custom firmware 0.13.6) shows the title next to a QR icon and opens the page; from firmware 0.13.9 the page is then no longer one of the swipe pages. |
| Utilities page | Icon on the home page, title, icon, cursor width | The utilities (energy) page and its icon on the home page. |
| Utilities: grid, home, group 1–6 | Label, icon, value 1 and 2, colour, flow direction | Each group shows two values; the flow line moves with the sign of its reference sensor. |
| Screensaver | Time while sleeping, font size, colours | What the panel shows while it sleeps. |
| | Wake-up sensors | Binary sensors (motion, door, ...) that wake the panel; it stays on while one is on. |
| Notification icon | Icon, colours | The icon on the home page for notifications sent with the panel's `notification_show` action. |
| Home page: display | Chip icon size, outdoor temperature font, unavailable buttons, hide zero values, calendar chip lead time | As the blueprint's options. |
| Climate and water heater page values | Climate, water heater and humidifier values | Up to 4 values per page (entity, icon, colours), kept up to date while the page is open. |
| System | Sun zone, automation buttons, icon colours, timings | Zone for day and night pictures; a button with an automation switches it or runs it; fallback icon colours; details page and media player timings. |

### Coming from the blueprint

The full step-by-step move, checks and clean-up are in [docs/migration.md](docs/migration.md).

Already using the NSPanel Easy blueprint? **NSPanels → General → Take over from the blueprint** reads your
blueprint automations (from `automations.yaml`) and makes profiles of them: date and time formats and colours,
temperature unit, weather, outdoor and indoor temperature, the four home values (with icon and colour), the chips and the four
button pages (name, icon, colour, confirm, state entity, icon size), the home page's own buttons, and the
hardware buttons and relays (entity, label, colours, bar and label pages, local fallback, relay chip icons), the
entity pages, the QR code, the climate settings, the weather page order, the screensaver and wake-up sensors, the notification icon, the
home page display options, the climate page buttons, the calibration reference, the entity overrides, the
utilities page, the home value colours and graphs, the tap behaviour, the climate and water heater page values
and the system options. Since v0.17.0 every input of the blueprint is taken over, except a few that only
matter to the blueprint itself (delays, version checks, device name override). Automations with exactly the same settings share
one profile. Optionally the panels get their new profile right away, and the blueprint automations are turned
off so they don't act on the panels as well. Settings of pages the integration does not handle yet (entities,
climate, alarm, media, screensaver, ...) stay in the automation; the list shows them per automation. All
inputs are kept with the profile, so later versions can take over more without importing again.

## The NSPanels page in the sidebar

After installation **NSPanels** appears in the Home Assistant sidebar, with all panels in one overview:

- **Per profile** or **Per floor**: panels are grouped by profile, or by floor (lowest floor first, sorted by
  area), like RoomControl. The choice is remembered in the browser.
- Each group is a card with a one-line summary (panels, online, needing attention, settings last sent).
- Per panel: online or offline, area, firmware (and the display file when that is of another version), compatibility, when the settings were last sent and how many
  own settings the panel has.
- A search field (name, area, profile or firmware) and a **Needs attention** tab with panels that are offline,
  not loaded or not compatible.
- **Send settings again** for one panel or a selection (administrators only).
- **Now on the panel** (the screen icon): what the panel shows right now. The page the panel last reported,
  drawn from its settings and the current states, refreshed every 2 seconds. Pages the live preview can't draw
  yet (select lists, notifications, ...) are named instead. The window also links to the device.
  You can use the drawn screen like the panel: **tap** a button (button pages, the home page's own buttons,
  the hardware button labels and bars) and the integration does exactly what that tap on the panel does
  (switch, own actions, automation trigger, ...). **Hold** (or a tap where the panel would open a details
  page) shows Home Assistant's more-info dialog instead, and tapping a chip or value shows its entity.
  **Swipe** left or right to look at the other pages; the real panel stays on its page (*Follow the panel*
  goes back).
- An orange **update** icon when a newer NSPanel Easy release exists than the panel's firmware (checked on
  GitHub at most every six hours; **General → NSPanel Easy release → Check now** checks at once). For
  administrators the icon builds and installs the firmware (ESPHome Device Builder). The build installs what
  the panel's YAML asks for: with `ref: latest` that is the new release.
- A shortcut to the panel's settings.
- **General** tab (administrators): **Only administrators see this page**. Off (default): every user sees the
  overview and only administrators can change anything. On: the page disappears from other users' sidebar and
  its websocket commands refuse them. **Take over from the blueprint**: see *Coming from the blueprint*.
  **HMI editor (custom firmware)**: see *Panels with the custom firmware*.
- **Reset panel** (administrators), at the bottom of a panel's settings: after a question all settings of that
  panel go except the language, also from its screen. It leaves its profile; the profile and other panels do not change.
- **Diagnostics** tab: one row per panel with firmware, the API version the panel reports, compatibility, its
  last message, when the settings were last sent and the number of errors. Panels with errors come first; a
  row opens the panel's own Diagnostics tab.
- **Apply profile** (administrators): select panels with their check boxes, press **Apply profile**, pick the
  profile and choose whether their own settings are removed (off: they keep them). Each panel then fetches its
  new settings.

The page updates live.

### Backup, and back to the blueprint

**NSPanels → General → Backup and back to the blueprint**:

- **Download backup** saves all profiles and, per panel, its profile and own settings as a JSON file.
  **Restore backup** puts them back (profiles by id; panels set up here, matched by device, get their settings
  back and fetch them again). Tick *Remove profiles that are not in the backup* for an exact restore.
- **Export as blueprint automations** writes one NSPanel Easy blueprint automation per panel (selected panels,
  or all) as YAML. It holds everything the integration knows, plus inputs kept from the automation a profile
  was taken over from. Paste it into `automations.yaml`, remove the panel from the integration, then turn the
  automation on.

### Ready-made profiles

**+ New profile** can start from a template: living room, bedroom, kitchen, hallway, bathroom or office. Pick
an area as well, and the profile is filled with that area's lights and switches, scenes, covers, media and
fans (button pages), chips, climate entity, temperature sensor and, for the hallway and bathroom, a motion
sensor that wakes the panel. Before you create it, the page lists the devices it found in the area and what
the profile will get; an area without a chosen room type gets one that fits its name or its devices. Without a
name the profile is named after the area. The NSPanels' own relays are
left out. Afterwards it is an ordinary profile, linked to the area as its room (see below).

### Rooms

A profile can belong to one or more **rooms** (Home Assistant areas); set them under the profile's name in the
editor. A room belongs to one profile. Then:

- Setting up a panel in that room suggests the room's profile. *New profile* in a room without one builds it from
  the room type that fits the room and links it.
- A panel whose device moves to another room takes that room's profile, if the panel used a room profile. A
  profile you picked for its own sake (without rooms) is never replaced.
- You can choose a panel's area on its *Overview* tab. It changes the area of the device in Home Assistant; when the
  panel gets another profile with it, the page asks first.

See ADR 0031.

### Editing a profile

Open a profile with the pencil on its card (grouping *Per profile*), or create one with **New profile**.

- **Settings** tab: the name, a search field and one collapsible card per part (Date and time, Home page,
  Chips, Button page 1–4, Entity page 1–4, Entity pages: display, QR code), each with a one-line summary.
- **Panels** tab: the panels that use the profile.
- **Duplicate** (copy icon next to the name) makes a copy named *… (copy)* and opens it.
- **Delete** (bin icon): a profile that no panel uses is deleted at once after confirming. When panels use it,
  you choose the profile they get instead; the last profile that is still in use can't be deleted.
- Changes are kept until you press **Save** (the head shows *Not saved*). On save, every panel with the
  profile fetches its new settings.

### Editing a panel

Open a panel by its name or the cog.

- **Overview** tab: status, compatibility, area, floor, firmware, display file (custom firmware), when the settings were last sent, the
  **profile** (change it here) and **Send settings again**.
- **Settings** tab: the same cards as the profile. Each card shows *From profile* or *Own setting*. Turn on
  **Own setting for this panel** to change that card for this panel only; turn it off to go back to the
  profile. The four button pages are one setting: an own setting covers all four.
- **ESPHome** tab (admins): the panel's ESPHome configuration, read through the ESPHome dashboard that Home
  Assistant already knows (ESPHome Device Builder add-on): the YAML file, address, ESPHome version on the panel
  and in the dashboard, framework, where the NSPanel Easy package comes from, which add-ons are in the
  configuration, and the harmless substitutions (no passwords, keys or Wi-Fi names). See ADR 0016.
  With the ESPHome Device Builder, admins can also switch the NSPanel Easy add-ons here (one climate add-on,
  its relays, the climate backup, cover, display light, Bluetooth proxy, ESPectre, upload TFT). Only those
  lines of the YAML change; for a panel on the custom firmware that is only its Bluetooth proxy (ADR 0047). The integration keeps the last five versions and can put the previous one back,
  and the Device Builder refuses the write if the file changed in the meantime. Build and install the
  firmware afterwards.
  **No configuration yet?** When the dashboard has no YAML for the panel, the tab offers to write one like the
  upstream install guide: the NSPanel Easy package, the add-ons you pick, and the panel language. Wi-Fi and the
  API encryption key stay in `secrets.yaml` (`wifi_ssid`, `wifi_password` must be there; the panel's current key
  is stored as `api_encryption_key_<name>`). See ADR 0022.
  **Build and install** builds the firmware in the Device Builder and installs it over Wi-Fi, with a progress
  bar (waiting in the queue, compiling with a percentage, installing on the panel), the last lines of output
  and a stop button. Select several panels in the overview and use **Build and install (n)** to update them
  all; the Device Builder builds them one after the other and each row shows its own bar. An offline panel
  is built now and installed by the Device Builder when it comes back.
- **Diagnostics** tab: model, firmware, the minimum firmware and API version the integration needs, the API
  version the panel reports, its ESPHome name, last message, last settings sent, the error count and the last
  30 happenings (messages from the panel, settings sent, button presses, failed actions, online/offline,
  compatibility changes). **Download diagnostics** saves the same as Home Assistant's diagnostics download.
  The happenings are kept in memory since Home Assistant started.

Only administrators can change settings; other users see everything read-only.

### The settings of a panel with the custom firmware

These panels, and the profiles that only they use, have a settings screen that starts from the panel's own screen
(ADR 0045). At the top is the version of the firmware:

- **Tap an empty place** and choose what goes there. The list has everything of the panel's room; the search looks in
  all of Home Assistant. Locks are not offered. Tap a button to rename, move or remove it, or drag it to another place;
  dragging it off the screen removes it. *Places 7 and 8* are the second part of a page.
- **+ Page** adds a page of buttons, a list, the alarm clocks, the kitchen timer, the stopwatch or the media player. A
  page of buttons shows on the panel once it has a button. When the kitchen timer ends, Home Assistant shows a
  notification with the name of the panel. The phones you choose on that page get the message too.
- **Remove page** takes a page off the panel. The weather page is there by itself when Home Assistant has a weather
  entity; without it the weather stays on home. Without the alarm clocks page an alarm clock still rings.
- **Home** has five places for values, of which the indoor temperature takes one, and fixed places for the chips (top right), the QR code and, from firmware 0.13.22, the alarm. The thermostat
  opens with a swipe down from the top, so it is above the screen and not among the pages.
- **The two buttons under the screen** are set by tapping them in the drawing, on any page.
- **Pages that fill themselves** are RoomControl's. Hide or move their buttons, or choose *Make this page my own* to turn
  such a page into a page of your own that no longer follows RoomControl.
- **Applies to** in the save bar: only this panel, or the whole profile.

A profile that also has panels on NSPanel Easy has both screens, with a switch between them.

### Live preview

Next to the settings of a profile or panel (above them on narrow screens) the page draws the panel screen:

- **Now**: the screen as the panel shows it with the saved settings and the current states (a light that is on
  is a light button, the clock and temperatures are live). It follows Home Assistant while you look.
- **With your change**: as soon as you change something that is not saved yet, the preview shows the new
  screen with a *Not saved* badge. **Compare** puts *Now* and *With your change* side by side.
- **Pages**: Home, Buttons 1–4, Entities 1–4, Weather (swipe for the next four days), Climate (the main climate
  entity), Utilities, QR code and Screensaver. Opening a card jumps to its page (a button page card shows that page).
- **Tap** a button, chip or value in the preview to open its setting.
- **Swipe** left or right over the preview to go to the next or previous page, as on the panel.
- **NSPanel Easy / Custom firmware**: for a profile that serves panels with both firmwares, choose which screen is
  drawn. A panel's own preview follows its firmware.

The layout (position, size, colour and font size of every component) is read from the NSPanel Easy TFT source
files of the release the integration follows, and the icons follow the firmware's icon rules. The background,
the button pictures and the weather picture are the panel's own pictures (dark theme); the weather picture follows day and night as the sun does. What the panel shows by itself
is drawn too: its own temperature when no indoor temperature entity is set, the relay chips while a relay is
on, and the Wi-Fi icon (green when the panel is online, red when not). Dates use the weekday and month names
of the panel (in the Home Assistant language), temperatures have one decimal as on the panel, and the labels
and bars of the hardware buttons are drawn on the pages where the panel shows them. A profile's preview takes these from
the first panel that uses the profile. Fonts and button
pictures are drawn by the browser, so the preview is close to the panel but not pixel-exact. The preview of a
profile uses the profile's settings; a panel's preview includes its own settings.

The weather and utilities pages are drawn from the same firmware actions the integration sends when the panel
opens them (forecast, values, icons, colours), played on the TFT layout; the relative day, date and page dots
are added as the firmware does. The QR code page shows only a sign of the code, not its text, which often holds
a Wi-Fi password. The screensaver shows its background colour and, when set, the time in its font and colour
(ADR 0030). The details pages (light, cover, fan, switch, climate, media player, alarm, timer, vacuum and water heater
or humidifier) are drawn from the
entity's state: its name and icon, the value and slider, the buttons it supports and which one is active. In
*Now on the panel* they show the entity the panel has open.

### Websocket API

| Command | Does | Who |
| --- | --- | --- |
| `nspanel_easy/panels` | All panels with status, profile, area, floor and versions | everyone (admins only when limited) |
| `nspanel_easy/subscribe` | The same list now and after every change | everyone (admins only when limited) |
| `nspanel_easy/panel/resync` | Send the settings again to `entry_ids`; result per panel | admins |
| `nspanel_easy/panel/display/upload` | Custom firmware: put the display file (served by Home Assistant) on `entry_ids`; result per panel | admins |
| `nspanel_easy/custom/layout` | Custom firmware: the layout of the pinned release, the editor's changes and their problems | admins |
| `nspanel_easy/custom/layout/save` | Custom firmware: keep the editor's `overrides` when they build; answers the `overrides.json` | admins |
| `nspanel_easy/page/settings` | General settings of the page | everyone (admins only when limited) |
| `nspanel_easy/page/settings/update` | Change `admin_only` or `custom_roomcontrol` | admins |
| `nspanel_easy/profiles` | All profiles with their settings and panels, plus the card groups | everyone (admins only when limited) |
| `nspanel_easy/profiles/unused` | The profiles without a panel; `same_as` names a profile that stays with the same settings, `like` and `differs` what is different (ADR 0052) | admins |
| `nspanel_easy/profiles/create` | New profile (`name`, optional `copy_from`) | admins |
| `nspanel_easy/profiles/save` | Rename a profile and/or change `settings` | admins |
| `nspanel_easy/profiles/delete` | Delete a profile; `move_to` is required when panels use it | admins |
| `nspanel_easy/panel/get` | A panel's profile settings, overrides and effective settings | everyone (admins only when limited) |
| `nspanel_easy/panel/overrides` | Set own settings (`set`) or go back to the profile (`reset`) | admins |
| `nspanel_easy/roomcontrol` | What RoomControl fills in for an `entry_id` or `profile_id`, optionally with unsaved `settings`: per part its pages, buttons and lines (ADR 0041) | everyone (admins only when limited) |
| `nspanel_easy/panel/set_profile` | Give `entry_ids` a profile; `clear_overrides` removes their own settings | admins |
| `nspanel_easy/import/blueprints` | The NSPanel Easy blueprint automations with panel and what can be taken over | admins |
| `nspanel_easy/import/blueprints/apply` | Make profiles of `automation_ids`, or use the one an earlier take-over made; `assign` gives the panels their profile, `disable` turns the automations off | admins |
| `nspanel_easy/panel/diagnostics` | Versions, status and the recent happenings of an `entry_id` | everyone (admins only when limited) |
| `nspanel_easy/panel/live` | What a panel shows now (`page` draws another page) | everyone (admins only when limited) |
| `nspanel_easy/panel/tap` | A tap (`hold`) on a drawn part (`page`, `name`), carried out as on the panel | everyone (admins only when limited) |
| `nspanel_easy/panel/esphome` | The ESPHome configuration of an `entry_id` (file, versions, add-ons, substitutions) | admins |
| `nspanel_easy/panel/esphome/addons` | Switch `addons` and set climate relay `substitutions` in the panel's YAML (keeps a copy) | admins |
| `nspanel_easy/panel/esphome/restore` | Put the last kept copy of the panel's YAML back | admins |
| `nspanel_easy/panel/esphome/create` | Write a new YAML (`language`, `addons`, `substitutions`) for a panel the dashboard has none for | admins |
| `nspanel_easy/release/check` | Look up the newest NSPanel Easy release now | admins |
| `nspanel_easy/builds` | The last firmware build of every panel (phase, progress, last output lines) | everyone (admins only when limited) |
| `nspanel_easy/panel/build/start` | Build and install the firmware of `entry_ids`; result per panel | admins |
| `nspanel_easy/panel/build/cancel` | Stop the build of an `entry_id` | admins |
| `nspanel_easy/preview/render` | The screen of a `page` for an `entry_id` or `profile_id`, optionally with unsaved `settings` | everyone (admins only when limited) |

Settings are validated by the integration (entity ids, at most 4 values, 7 chips, 4 button pages of 8 buttons).

## Panels with the custom firmware

The [NSPanel custom firmware](https://github.com/wizzard722/nspanel-custom-firmware) is an own ESPHome firmware and
Nextion display for the NSPanel EU, made to be driven by this integration (ADR 0023). The panel only draws; the
integration fills it from the same profiles as NSPanel Easy panels. The device model `nspanel-custom-firmware`
picks this driver. Design: see the [mockups](docs/mockups/README.md).

What the integration does for it:

- **Pages**: home (room name, 7 chips, clock, weather, 4 values, 7 buttons, hardware button bars), button pages,
  entity pages, weather (5 days), details with controls, QR code, utilities (energy, water, waste) and a 24-hour
  graph behind each home value.
- **Custom firmware card** in the editor: theme by name (`graphite`, the default, `default-dark`, and for the white
  panel `linen`, `frost`, `sage`, `light`, `light-blue`, `sand`), with a background picture (`canal-houses`, `polder`,
  `horizon`, `contours`, and `dunes` for the white panel; older firmware shows only their colours) or own colours,
  language, brightness by day and night,
  screen off, clock screensaver, back to home, kitchen timer, stopwatch, alarm clocks, thermostat relay and
  temperature offset, media player, alarm entity with exit and entry delay.
- **Dimming**: slide up or down over the button of a lamp that can dim (ADR 0039). Except on a curtain or screen, a slide
  over any other button works as
  everywhere on the page. A button that asks for a confirmation does not dim. It needs firmware 0.13.11.
- **Dimming with the hardware buttons** (ADR 0046): hold the left or right button on its lamp and the lamp's page opens;
  there the left button dims and the right one brightens. After 10 seconds without use the panel goes back to home. It
  needs firmware 1.0.1.
- **Curtains, screens and awnings** (ADR 0044): the button shows how far they are closed and a slide over it moves them; a
  long press opens a page to drag them to a position, and to open, stop and close. It needs firmware 0.13.15.
- **Fans** (ADR 0042): a long press opens the details with a slider for the speed (firmware 0.13.17) and buttons to swing,
  to reverse and for the presets, as far as the fan has them.
- **Alarm**: the panel's keypad arms and disarms the chosen alarm; the code goes straight to the alarm and is never
  stored or logged. Arming and entry show a countdown. From firmware 0.13.16 the page says when a code is refused
  (ADR 0043). A button with this alarm opens the page.
- **Messages**: `nspanel_easy.notify` (below) with priority, sound, an action button and the
  `nspanel_easy_message_closed` event.
- **RoomControl alarm clocks** of the panel's room: a ringing clock shows a message; Stop or a long press stops it.
  With firmware 0.13.0 and a RoomControl that has the action `save_alarm_clock`, the *Alarm clocks page* switch in the
  *Custom firmware* card adds pages to see, change, add and switch them, with their light, music and curtains
  (ADR 0036).
- **RoomControl on the panel** (ADR 0037): choose in the *General* tab what every panel shows, or differ per profile or
  panel in the *Custom firmware* card. The room of the panel (lamps, curtains, fan, schedule, Dim), the modes of the
  house, the room's thermostat and air conditioners, energy and a message when there is smoke fill the pages you left free. *Coming up* and
  *Everything in order?* appear once RoomControl offers them. Vacation, *Devices off* (not the lights) and *Lock all* ask first; nothing on
  these pages unlocks a door.
- **Display file**: Home Assistant serves the display file of the pinned firmware release (now v1.0.7) itself;
  **Upload display** on the NSPanels page updates one panel or the selected ones over the local network (ADR 0028).
  It refuses a panel whose firmware is not that same version, because its screen could stay dark: update the
  firmware first. From v0.11.0 a panel also fetches its own display file about a minute after a firmware update.
  Firmware updates go through the ESPHome Device Builder, as for NSPanel Easy.
- **HMI editor** (General tab): move and resize the components of each screen and change their font on a
  480 x 320 canvas, with the strip behind the EU bezel marked. Problems (outside the screen, overlapping touch
  areas) show at once and block saving. **Download overrides.json**, put it in `layout/` of the firmware
  repository, and its CI builds your display file (ADR 0029).

## Entities

| Entity | Kind | Description |
| --- | --- | --- |
| Profile | Sensor | The panel's profile. |
| Compatibility | Sensor (diagnostic) | `compatible`, `firmware_outdated`, `firmware_unknown` or `integration_outdated`. |
| Settings last sent | Sensor (diagnostic, disabled by default) | When the panel last fetched its settings. |
| Resend settings | Button (configuration) | Makes the panel fetch all settings again. |

## Actions

### `nspanel_easy.resync`

Makes a panel fetch all its settings again.

| Field | Required | Description |
| --- | --- | --- |
| `config_entry_id` | Yes | The panel's NSPanel Control entry. |

```yaml
action: nspanel_easy.resync
data:
  config_entry_id: 01JXYZ...
```

### `nspanel_easy.notify`

Shows a message on one, several or all panels. On the custom firmware, messages wait in a queue by priority and can
have an action button; NSPanel Easy shows the title and message only.

| Field | Required | Description |
| --- | --- | --- |
| `config_entry_id` | No | The panels; empty sends to all panels. |
| `title` | Yes | The title. |
| `message` | No | The text. |
| `level` | No | `info` (default), `warning`, `doorbell` or `alarm`: colour and sound. |
| `priority` | No | 0-100, higher is shown first. Default by level: 10, 50, 70, 90. |
| `timeout` | No | Seconds after it is shown before it closes; 0 (default) waits for a button. |
| `beep` | No | Play the level's sound; default on for `doorbell` and `alarm`. |
| `action` | No | Label of a second button, e.g. *Open door*. |
| `id` | No | Replaces an earlier message with the same id; comes back in the event below. |

When a message closes, the integration fires `nspanel_easy_message_closed` with `device_id`, `panel`, `id` and
`reason` (`ok`, `action`, `timeout` or `cleared`):

```yaml
triggers:
  - trigger: event
    event_type: nspanel_easy_message_closed
    event_data:
      id: doorbell
      reason: action
actions:
  - action: lock.open
    target:
      entity_id: lock.front_door
```

## Examples

Resync all panels after Home Assistant starts:

```yaml
automation:
  - alias: Resync NSPanels after start
    triggers:
      - trigger: homeassistant
        event: start
    actions:
      - action: button.press
        target:
          entity_id:
            - button.nspanel_living_room_resend_settings
            - button.nspanel_kitchen_resend_settings
```

Notify when a panel needs new firmware:

```yaml
automation:
  - alias: NSPanel firmware outdated
    triggers:
      - trigger: state
        entity_id: sensor.nspanel_living_room_compatibility
        to: firmware_outdated
    actions:
      - action: notify.notify
        data:
          message: "NSPanel living room: update the firmware in ESPHome."
```

## How data is updated

Nothing is polled. The panel sends events through ESPHome and the integration reacts to them. The panel follows
the state of the entities on its screen itself, through ESPHome's API subscriptions. After a settings change the
integration sets `settings_stale`; the panel then fetches the new settings in its own time slot, so many panels
don't ask at the same moment.

## Known limitations

- Own actions run as a script of the integration, with the panel event as `nspanel_event`; they are not shown
  in the automation traces.
- NSPanel Easy panels: the alarm page (code, arm and disarm) is handled by the panel firmware itself; the
  integration only sends the page's snapshot.
- Custom firmware panels: the live preview and *Now on the panel* draw the home, button, climate, media,
  kitchen timer, stopwatch, alarm, details, curtain and screensaver pages and the list of alarm clocks only, from the
  layout of the firmware release the integration follows; the HMI editor exports a file for the firmware repository instead of building the display file
  itself.
- Taking over from the blueprint reads `automations.yaml`; blueprint automations kept in YAML packages are not
  found.
- The live preview does not draw the select lists, the notification page and the settings page.
- The panel settings can't be changed in the integration's options any more: use the NSPanels page.
- Only the landscape layout has been tested.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| The panel is not in the list during setup | Check that it is in ESPHome with model `NSPanel-Easy` and online. |
| *Firmware is too old* | Install the latest NSPanel Easy firmware from the ESPHome dashboard. |
| Repair *Integration outdated* | The firmware is newer than the integration supports. Update the integration and hold firmware updates until then. |
| Repair *NSPanel offline* | The panel has been unavailable in ESPHome for 15 minutes. Check power and Wi-Fi; the repair clears itself when the panel is back. |
| Repair *New NSPanel Easy firmware* | Build and install with the orange update icon on the NSPanels page; the repair clears itself once the panel runs the newest release. |
| The screen shows old settings | Press **Resend settings**, or use **Send settings again** on the NSPanels page. |
| An orange house icon next to the clock | The panel has not had all its start settings. Press **Resend settings** (v0.7.0 and later send all of them). |
| The panel does things twice | Turn off the old blueprint automation (taking over can do that for you). |
| The preview misses values that the panel shows | The panel still shows what the blueprint sent. Take over from the blueprint, or add them to the profile. |
| NSPanels is missing from the sidebar | An administrator limited the page to administrators (NSPanels → General). |

The **Diagnostics** tab on the NSPanels page shows what each panel did recently and which actions failed.
Download diagnostics there, or with **⋮ → Download diagnostics** on the panel.

## Removal

1. **Settings → Devices & services → NSPanel Control → ⋮ → Delete** for each panel.
2. Remove the folder `custom_components/nspanel_easy` and restart Home Assistant.
3. Profiles are in `.storage/nspanel_easy.profiles` and the page settings in `.storage/nspanel_easy.page`;
   delete those files if you no longer need them.
4. To go back to the blueprint, turn the blueprint automation on again.

## Development

```bash
pip install -r requirements_test.txt
scripts/check
# after following a new NSPanel Easy release (needs a checkout of NSPanel-Easy):
python scripts/build_preview_data.py ../NSPanel-Easy v2026.12.0
```

Architecture and decisions: [docs/architecture.md](docs/architecture.md) and [docs/adr](docs/adr/README.md).

## License

MIT, see [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md).

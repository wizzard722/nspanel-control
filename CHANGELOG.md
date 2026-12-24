# Changelog

## Unreleased

## v0.34.0b5 – Settings on the panel's own screen, curtains, alarm and fan, test version for firmware 0.13.22

This is a pre-release to try with custom firmware 0.13.22. The Marketplace offers it only with the *Pre-release* switch
of this repository on. Make a backup of Home Assistant first: going back to v0.33.0 is restoring it.
*Upload display* works once firmware 0.13.22 is released; until then the panel updates its display by itself.

**New**
- Panels on the custom firmware get a settings screen of their own (ADR 0045). It starts from the panel's screen: tap an
  empty place and choose what goes there from the entities of the room, or drag a button to another place. You add, name
  and remove the pages yourself; the alarm clocks, kitchen timer, stopwatch and media player are pages of their own. The
  thermostat, the QR code and the alarm have their fixed place. A change can be saved for the panel or for its whole
  profile. Existing settings stay as they are, and panels on NSPanel Easy keep the screen they had.
- Buttons RoomControl fills in can be hidden and moved in that screen, per profile or panel, and stay so when RoomControl
  adds, removes or renames something (ADR 0041).
- Custom firmware: a place on a page of buttons can stay empty, and a button's own action for a long press now runs. It
  was stored but the details page opened instead.
- Custom firmware: curtains, screens and awnings. Their button shows how far they are closed, a slide over it moves
  them, and a long press opens a page with a window to drag and the buttons open, stop and close (ADR 0044). This needs
  firmware 0.13.15; older firmware keeps the details page. The preview and *Now on the panel* draw the button and the page.
- Custom firmware: the details page of a fan has a slider for its speed, and buttons to swing, to reverse and for its
  presets (ADR 0042). The slider needs firmware 0.13.17; older firmware keeps *Slower* and *Faster*.
- Custom firmware: the alarm page says when a code is refused and picks up a running countdown after a reconnect
  (ADR 0043). This needs firmware 0.13.16. From firmware 0.13.22 it shows all modes in one bar with the current one lit,
  and home can have a button that opens it.
- Custom firmware: a button with the panel's alarm opens the alarm page. It opened a page without controls.
- The alarm page offers *Bypass* when the alarm supports it and one of the 4 places is free.
- Custom firmware: the preview and *Now on the panel* also draw the alarm page and its button (firmware
  0.13.22), the details page and the screensaver (firmware 0.13.18), with the picture or the weather that is chosen on
  the panel.

**Changed**
- Custom firmware: a screensaver time that is not shorter than the time after which the screen goes off is refused when
  saving, because the screensaver would never show.
- The alarm page shows no keypad while the alarm is off and can be armed without a code, and no modes while the alarm is
  unavailable.
- Custom firmware panels get the display file of firmware release v0.13.22.

## v0.34.0b4 – A bar for the brightness of a lamp, test version for firmware 0.13.14

This is a pre-release to try with custom firmware 0.13.14. The Marketplace offers it only with the *Pre-release* switch
of this repository on. Make a backup of Home Assistant first: going back to v0.33.0 is restoring it.
*Upload display* works once firmware 0.13.14 is released; until then the panel updates its display by itself.

**New**
- Custom firmware: the button of a dimmable lamp that is on shows its brightness as a yellow bar from the bottom edge.
  The panel draws it from firmware 0.13.14, the preview and *Now on the panel* draw the same (ADR 0040). A button that
  asks for a confirmation has no bar.

**Changed**
- The preview and *Now on the panel* draw the Bluetooth icon as small as the Wi-Fi icon, as firmware 0.13.14 does.
- Custom firmware panels get the display file of firmware release v0.13.14.

## v0.34.0b3 – Slide to dim and the panel's area, test version for firmware 0.13.12

This is a pre-release to try with custom firmware 0.13.12. The Marketplace offers it only with the *Pre-release* switch
of this repository on. Make a backup of Home Assistant first: going back to v0.33.0 is restoring it.
*Upload display* works once firmware 0.13.12 is released; until then the panel updates its display by itself.

**New**
- Custom firmware: slide up over the button of a lamp to make it brighter, down to dim it (ADR 0039). It works for every
  light that can dim, light groups and RoomControl's room lights too, on the home buttons and the button pages. A button
  that asks for a confirmation does not dim. It needs firmware 0.13.11; older firmware ignores it.
- The preview and *Now on the panel* show the Bluetooth icon of firmware 0.13.7 beside the Wi-Fi icon when Home Assistant
  uses the panel as a Bluetooth proxy. The chips then move one place to the left, as on the panel.
- Choose the area of a panel on its *Overview* tab. It is the area of the device in Home Assistant, so RoomControl's
  pages follow it. When the panel gets another profile with it, the page asks first.
- The *Custom firmware* card says when the chosen parts of RoomControl need an area and the panel has none, and when it
  follows the *General* tab.

**Changed**
- With the QR code button on the home page, the QR code is no longer one of the pages you swipe through. It needs
  firmware 0.13.9.
- The preview and *Now on the panel* draw the stopwatch of firmware 0.13.12, with room for the hundredths. The panel does
  not send them, so the drawing only shows them at zero.
- Custom firmware panels get the display file of firmware release v0.13.12.

**Fixed**
- Saving a panel's own *Custom firmware* card, for example after choosing a theme, no longer fails with *value must be
  one of [0, 1, 2]* when the profile has no choice for the thermostat's relay.
- Changes on a card that was already the panel's own are saved again when the card got that setting later, such as the
  parts of *RoomControl on the panel*: their ticks were gone after saving. A panel's choice also stays when it equals the
  one in the *General* tab while its profile has another.
- Home Assistant no longer logs *Invalid hardware platform* for this integration when it starts.

## v0.34.0b2 – QR button and swiping, test version for firmware 0.13.6

This is a pre-release to try with custom firmware 0.13.6. The Marketplace offers it only with the *Pre-release* switch
of this repository on. Make a backup of Home Assistant first: going back to v0.33.0 is restoring it.
*Upload display* works once firmware 0.13.6 is released; until then the panel updates its display by itself.

**New**
- Custom firmware: a button on the home page that opens the QR code, with a QR icon and the title of the code. Switch it
  on in the *QR code* card. It needs firmware 0.13.6; older firmware ignores it.

**Changed**
- The preview and *Now on the panel* follow firmware 0.13.6: swiping sideways no longer passes the thermostat. Swipe
  down for it, and up or sideways to go back. Panels on older firmware keep it between the other pages.
- Custom firmware panels get the display file of firmware release v0.13.6.

## v0.34.0b1 – Test version for firmware 0.13.2

This is a pre-release to try with custom firmware 0.13.2. The Marketplace offers it only with the *Pre-release* switch
of this repository on. Make a backup of Home Assistant first: going back to v0.33.0 is restoring it.
*Upload display* works once firmware 0.13.2 is released; until then the panel updates its display by itself.

**New**
- **The screens of the mockups** on panels with custom firmware 0.12.0 (ADR 0035): tiles with a second line
  (*On · 80%*), home values with their name, today's range under the outdoor temperature, and a climate and a media
  page. A tap on a climate or media tile opens that page. The main climate entity, and the media player chosen in the
  *Custom firmware* card, also get a page of their own to swipe to. Panels on older firmware keep their screens.
- The preview and *Now on the panel* draw those screens: home, the home buttons, the button pages, climate and media,
  with the cross that goes back to home.
- A home value and a climate page value can have a name of their own (custom firmware).
- Custom firmware panels get the display file of firmware release v0.13.2; the HMI editor follows its layout.
- The mockups are in `docs/mockups/`, and the preview and *Now on the panel* draw the housing like them: the real
  sizes, with the two flat buttons (ADR 0033).
- Custom firmware: a switch in the *Custom firmware* card puts the stopwatch page on the panel. It needs firmware
  0.13.0; older firmware ignores it.
- Custom firmware: a switch in the *Custom firmware* card puts the RoomControl alarm clocks of the panel's room on the
  panel (ADR 0036): switch them on or off, change time, days, light, music and curtains, or add one. It needs firmware
  0.13.0 and RoomControl 5.14.0.
- **RoomControl fills free pages by itself** on panels with the custom firmware (ADR 0037): the panel's room, the modes
  of the house, the room's thermostat, and air conditioners, energy and a message when there is smoke. Choose it once for all panels in the
  *General* tab; a profile or panel can differ. Your own pages stay as they are. *Coming up*, *Everything in order?*,
  taking over a room, the air conditioners and *All safe* need RoomControl 5.14.0.
- Five themes with a background picture for the custom firmware (ADR 0038): canal houses at night, polder at sunset,
  horizon, contour lines, and dunes for the white panel. The picture is on home and the button pages. It needs
  firmware 0.13.2; older firmware shows only the colours.
- A closed door or locked lock on home gets a darker green on light themes, where the old one was hard to read.
- Custom firmware: a tap on a select shows its options.
- With custom firmware 0.13.1, buttons for the panel's own relays keep working without Home
  Assistant, and an open details or graph page gets its values again after a restart of Home Assistant.
- The preview and *Now on the panel* draw the kitchen timer of firmware 0.13.0, with wheels for hours, minutes and
  seconds, the stopwatch and the list of alarm clocks. A tap there on *On* or *Off* switches a clock.

**Changed**
- Custom firmware: the default theme is `graphite`, the dark colours of the mockups, instead of dark blue. A panel
  without a theme of its own changes colour; *Dark blue* can still be picked.
- Custom firmware: from firmware 0.12.4, dimming with the alarm uses the panel's own entity
  *Display brightness dimmed* instead of the night brightness of the profile, and leaves *Display brightness* alone.
  Older firmware still dims to the night brightness. The night times use the night brightness on all firmware.
- *Upload display* says so when the display file cannot be downloaded, for example because that firmware is not
  released yet.

**Fixed**
- Custom firmware: the climate chip works, with the setting *Climate chip* of the *Climate* card, in the preview too. It
  takes a place in the top bar that no chip of your own uses at that moment.
- An air conditioner that dries, only blows or heats and cools by itself now counts as on, on tiles and chips.
- Custom firmware: a tap on a climate entity on an entity page opens its climate page.
- A custom firmware panel that was offline, or that connects after Home Assistant started, gets its current states again,
  and while Home Assistant starts it is no longer sent half-filled pages. The NSPanels page now also notices that such
  a panel goes offline.
- A ringing RoomControl alarm clock now also shows its message when Home Assistant has no area for the room's
  RoomControl device, and when the clock was added after the panel got its configuration.
- *Now on the panel* follows a kitchen timer whose time is set on the panel, with firmware 0.13.0.

## v0.33.0 – Dim with the alarm

**New**
- Custom firmware: the screen can also take its night brightness while the alarm is *Armed home* or *Armed
  night*, whatever the time. The switch is in the *Custom firmware* card, below the night times, and uses the alarm
  chosen in that card.

**Changed**
- Custom firmware: a panel goes back to the home page by itself after 60 seconds without a touch, instead of never. The
  time is in the *Custom firmware* card; a time that was set before stays, also 0 (never).

## v0.32.0 – NSPanel Control

**New**
- Custom firmware panels get the display file of firmware release v0.11.0, about 2 MB smaller; the HMI editor follows
  its layout and no longer offers the 48 px icon font.
- *Upload display* refuses a panel whose firmware is not the version of the display file, also when several panels are
  selected, and says why: firmware before v0.11.0 cannot talk to the new display file, so its screen would stay dark.
  Each panel shows its own result.
- Chips and the values on the home page can be dragged into another order with a handle.
- Custom firmware: the live preview and *Now on the panel* also draw the kitchen timer page, with the time that is left.

**Changed**
- The integration is now called **NSPanel Control**. *NSPanel Easy* only means Edward Firmo's firmware and blueprint.
  The domain stays `nspanel_easy`: panels, profiles, entities, actions and automations are unchanged (ADR 0034).
- The GitHub repository is now `wizzard722/nspanel-control`.

**Fixed**
- Custom firmware: a chip, button or home value without an icon of its own showed "!", "?" or "i", on the panel and in
  the preview. Items without an icon of their own, also on the entity pages, now get the icon Home
  Assistant itself shows for the entity.

## v0.31.0 – Preview of the custom firmware

**New**
- The live preview and *Now on the panel* draw the custom firmware's own screen (home and button pages), from the
  firmware's layout file and in the panel's theme. A profile shared by both firmwares gets a choice in its preview
  (ADR 0032).
- Custom firmware panels get the display file of firmware release v0.10.0, about 3 MB smaller; the HMI editor and the
  preview use its layout, so the editor now shows the theme roles and icons. Update a panel's firmware to v0.10.0
  before its display file: v0.9.0 can fail to receive the file at its default upload speed.

**Fixed**
- *Now on the panel* showed no picture for a panel with the custom firmware once it had reported a page change.

## v0.30.0 – Rooms and panels with a hyphen

**New**
- **Rooms**: a profile can belong to rooms (Home Assistant areas), set under its name in the editor. Setting up a
  panel suggests its room's profile, or builds a new one for the room; a panel with a room profile that moves to
  another room takes that room's profile (ADR 0031).
- Custom firmware panels get the display file of the first firmware release, v0.9.0, instead of `main`.
- README: a section on panels with the custom firmware.
- Custom firmware: a button marked *confirm* asks "Are you sure?" on the panel first; *Yes* runs it.
- HMI editor: also the theme roles (background, text colour) and the icon of a component (firmware ADR 0038
  amendment); *Download overrides.json* saves first, and an icon goes in as its glyph. Shown once the pinned
  firmware release has a `layout.json` with roles.

**Fixed**
- Panels with a `-` in their ESPHome name (such as `nspanel-dev`) got no configuration: ESPHome names their actions
  with `_` (`esphome.nspanel_dev_...`).
- Panels with the custom firmware no longer get the update button for a newer NSPanel Easy release.

## v0.29.1 – 2026-12-08

**New**
- The live preview also draws the timer, vacuum (and lawn mower) and water heater (or humidifier) details pages,
  with the water heater's page values.

## v0.29.0 – 2026-12-08

**New**
- **Live preview of the details pages**: light, cover, fan, switch, climate, media player and alarm, drawn from
  the entity's state (name, icon, value and slider, the supported buttons and the active one). *Now on the panel*
  shows them for the entity the panel has open; the preview has a Climate tab for the main climate entity, with
  its page values (ADR 0030).

## v0.28.0 – 2026-12-08

**New**
- **Live preview of more pages**: Weather (today and, by swiping, the next four days), Utilities, QR code and
  Screensaver, in the preview and in *Now on the panel*. Weather and utilities are drawn from the same actions
  the integration sends to the panel (ADR 0030). The QR code page shows only a sign of the code, not its text.
- In *Now on the panel*, tapping the weather, utilities or QR code icon on the home page opens that page.
- Also in this release (pull request #1): a driver for the NSPanel custom firmware with its own home, entity,
  weather, details, QR code, utilities, alarm and screensaver pages, themes and housing colour, one notify action
  for all panels, RoomControl alarm clocks, the display file served by Home Assistant and an HMI editor
  (ADR 0023 to 0029).

**Fixed**
- The page bundle is ASCII again (two characters from pull request #1 are now escapes).

## v0.27.0 – 2026-12-07

**New**
- **Write a missing ESPHome configuration**: when the ESPHome dashboard has no YAML for a panel, the ESPHome tab
  offers to write one like the upstream install guide (NSPanel Easy package, chosen add-ons and climate relays,
  panel language). Wi-Fi and the API encryption key are only `!secret` references; the key Home Assistant
  already uses for the panel is stored in `secrets.yaml` (or a new one). Needs the ESPHome Device Builder.
  See ADR 0022.

## v0.26.3 – 2026-12-07

**Fixed**
- The live preview and *Now on panel* draw the climate chip, like the panel does (always, or while the climate is
  active, per *Climate chip*); tapping it opens the Climate card.
- *Own setting for this panel* on a card whose settings the profile only partly fills (such as Climate without
  climate page buttons) fell back to *From profile* after saving. A card now counts as the panel's own when any of
  its settings is, and saving stores the values the card shows.

## v0.26.2 – 2026-12-07

**Fixed**
- Diagnostics no longer contain the QR code text: it often holds a WiFi password (`WIFI:...;P:...`) and is now
  replaced by `**REDACTED**`.

## v0.26.1 – 2026-12-07

**Changed**
- The message after saving says that the panels fetch the new settings by themselves within 20 seconds (the
  firmware spreads the panels over that window); *Send settings again* is not needed after saving.

## v0.26.0 – 2026-12-07

**New**
- **Backup and restore**: General → *Download backup* saves profiles and per-panel settings as JSON; *Restore
  backup* puts them back (merge, or replace).
- **Back to the blueprint**: *Export as blueprint automations* writes one NSPanel Easy blueprint automation per
  panel as YAML, the exact reverse of taking over from the blueprint (checked by a round-trip test), keeping the
  inputs and automation id from the original automation (ADR 0021).

## v0.25.3 – 2026-12-07

**Fixed**
- Climate chip setting had no effect on a panel whose main climate is its own thermostat (Climate add-on): the
  firmware draws that chip itself and was never told *Always* / *Never* (`mem.climate_chip_visibility`, as the
  blueprint sends at boot). It is now sent with the other boot settings.
- Live preview: *Unsaved* and *Compare* sit together, aligned, in the header instead of overlapping the screen.

## v0.25.2 – 2026-12-07

**Changed**
- ESPHome tab: every add-on has an info button that unfolds what it does (with the points to watch, such as
  the 2 A relay limit or memory use) and a link to its page in the NSPanel Easy documentation. The climate
  row explains the chosen mode.

## v0.25.1 – 2026-12-07

**Changed**
- Ready-made profiles: after picking an area, the page lists the devices found there and what the profile will
  get (buttons, chips, climate, temperature, wake-up sensor). Without a chosen room type, one is picked that
  fits the area's name or devices (new websocket command `templates/preview`).

## v0.25.0 – 2026-12-07

**New**
- **Ready-made profiles**: **+ New profile** offers templates (living room, bedroom, kitchen, hallway,
  bathroom, office) and an area. The profile is filled with the area's entities: button pages, chips,
  climate, temperature sensor, weather, and a wake-up motion sensor for hallway and bathroom (ADR 0020).

## v0.24.0 – 2026-12-07

**New**
- **Panel health in Repairs**: a warning when a panel has been offline for 15 minutes, and one when its
  firmware is older than the newest NSPanel Easy release (with a link to the release). Both clear themselves
  when the panel is back or updated, and are removed with the panel.
- The newest-release check now also runs in the background after Home Assistant starts and every six hours,
  not only when the NSPanels page is open.

## v0.23.0 – 2026-12-07

**Quality scale**
- Reviewed every Integration Quality Scale rule (Bronze to Platinum) against the code. `brands` is now done
  (brand images ship in the integration, HA 2026.3+), `inject-websession` is done (the release check uses
  HA's shared session). All rules are done or exempt.
- `manifest.json` lists its categories (`buttons_remotes`, `diy_makers`).
- The HACS Action in CI runs without ignores and must pass, as the HACS default list requires.
- New `docs/hacs-default.md`: what the repository meets and the steps to get into the HACS default list.

## v0.22.4 – 2026-12-07

**Fixed**
- Panels that set up at the same time (e.g. when Home Assistant starts) could each load their own copy of
  the profiles. A profile made later, for example by **Take over all** from the blueprint, was then unknown
  to some panels: they showed *No profile* on the NSPanels page and got empty settings. All panels now share
  one profile store.

## v0.22.3 – 2026-12-07

**Changed**
- The profile choice when adding or reconfiguring a panel is always a list of radio buttons, also with six
  or more profiles (Home Assistant switches to a dropdown by default).

## v0.22.2 – 2026-12-07

**Changed**
- Adding a panel: *New profile* is now selected by default, so the prefilled panel name is used unless an
  existing profile is picked.

## v0.22.1 – 2026-12-07

**Changed**
- Adding a panel: the name of a new profile is filled in with the panel's name.
- **Configure** on the integration now renames the panel's profile (the name applies to every panel with
  that profile). Renaming also stays possible on the NSPanels page, via the pencil next to a profile.
  Reconfigure suggests the panel's name for a new profile.

## v0.22.0 – 2026-12-07

**New**
- **New NSPanel Easy release check**: the integration looks up the newest NSPanel Easy release on GitHub (at
  most every six hours, one anonymous request). A panel with older firmware gets an orange update icon left
  of *Send settings again*; for administrators it builds and installs the firmware. **General → NSPanel Easy
  release** shows the newest release, when it was checked, how many panels are behind, and **Check now**.


## v0.21.2 – 2026-12-07

**Fixed**
- Links with an icon (such as *New profile*) have the icon and the text on one line.


## v0.21.1 – 2026-12-07

**Fixed**
- **Swiping on the panel** to the button pages works again after taking over from the blueprint: the
  integration now sends which buttons of each button page are in use (`is_buttonpage01`-`04`, blueprint
  "Disable empty buttons pages"). Without it the panel treats all button pages as empty. Send the settings
  again (or restart the panel) to apply.
- The drawn button pages show the chips only when the panel's firmware is built with `chips_page_buttons`
  (read from its ESPHome configuration); the page title then goes under the chips, as on the panel, instead
  of over them.


## v0.21.0 – 2026-12-07

**New**
- **Build and install the firmware with a progress bar** (ESPHome tab, admins, ESPHome Device Builder): the
  integration starts the install in the Device Builder and follows it: waiting in the queue, compiling with a
  percentage, installing on the panel, done. The last lines of output and a stop button are shown. Select
  several panels in the overview and use **Build and install (n)**; each row shows its own bar. An offline
  panel is built and installed by the Device Builder when it is back.


## v0.20.0 – 2026-12-07

**New**
- **Use "Now on the panel" like the panel**: tap a button, a home page button or a hardware button label/bar
  and the integration does what that tap on the panel does (switch, own actions, automation). A hold, or a
  tap that would open a details page, shows Home Assistant's more-info dialog; a chip or value shows its
  entity. Swipe left and right for the other pages; the real panel stays on its page (*Follow the panel*
  goes back). The back button goes to the home page.


## v0.19.0 – 2026-12-07

**New**
- **Switch NSPanel Easy add-ons** on the ESPHome tab (admins, ESPHome Device Builder): one climate add-on
  (heating, cooling, both, PID one or two relays) with its relays, the climate backup with its relays, cover,
  display as a light, Bluetooth proxy, ESPectre and upload TFT. Only the add-on lines and those relays
  change in the YAML. The old YAML is kept (last five) and can be put back with one click; the write is
  refused when the file changed in the meantime. Build and install the firmware afterwards.


## v0.18.0 – 2026-12-07

**New**
- **ESPHome** tab per panel (admins): the panel's ESPHome configuration, read through the ESPHome dashboard
  that Home Assistant already knows. It shows the YAML file, address, ESPHome version on the panel and in
  the dashboard (with a note when the dashboard is newer), framework, the NSPanel Easy package and its ref,
  which NSPanel Easy add-ons are in the configuration, and the harmless substitutions. Passwords, keys and
  Wi-Fi names stay in ESPHome. Switching add-ons and building with a progress bar follow.


## v0.17.3 – 2026-12-07

**Changed**
- *Take over from the blueprint* is a card you fold open: opening it finds the blueprint automations, no
  separate button.


## v0.17.2 – 2026-12-07

**Changed**
- *Find blueprint automations* now sits in the header of the *Take over from the blueprint* card.


## v0.17.1 – 2026-12-07

**Fixed**
- The texts of *Take over from the blueprint* no longer say that some pages stay in the automation.


## v0.17.0 – 2026-12-07

**New**
- **Climate and water heater page values**: up to four values on the climate page, the water heater page and,
  for humidifiers, the same page (entity, icon, icon and text colour). Sent when the page opens and again when
  a value changes; zero values hide and missing values show as unavailable, as with the blueprint.
- **System** card: the zone for sunrise and sunset (day and night weather pictures), what a button with an
  automation does (switch it or run it), the fallback icon colours for on and off, and the timings of the
  details pages and the media player page.
- Icon and icon colour of the indoor temperature on the home page.
- Taking over from the blueprint now covers every blueprint input; inputs that only matter to the blueprint
  itself (delays, version checks, device name override) are recognised and left out.


## v0.16.0 – 2026-12-07

**New**
- **Own actions** (blueprint "custom action"): per button on the button pages (on a tap, in addition), for the
  hardware buttons (click in addition, double click, and hold when set to *custom*) and for the climate page
  buttons (hold). They run as a script, with the panel event as `nspanel_event`; the actions are checked when
  saved.
- Everything that could only come from the blueprint can now also be edited on the NSPanels page: the buttons of
  the button pages with all their options (name, icon, colour, confirm, state entity, actions), the home page
  buttons, the hardware buttons and relays, and a *Colours, units and fonts* card (date and time colour,
  temperature unit, decimal separator, icon and button sizes, entity pages icon).
- Taking over from the blueprint also takes the own actions and the hold choice of the hardware buttons.


## v0.15.0 – 2026-12-07

**New**
- **Graph page**: a home value with *Graph* on opens a graph of the last 24 hours when you tap it (5-minute means
  from the recorder; sensors with a state class). Optional fixed minimum and maximum. The panel asks for the
  newest periods every 5 minutes, and the current value follows the entity while the page is open.
- **Home value cards** (Home value 1–4): icon, icon colour, text colour and the graph options per value.
- Text colour of the outdoor and indoor temperature on the home page.
- The panel now gets the decimals of the home values (also when it asks again for a value that had no number
  at boot), as with the blueprint.
- Taking over from the blueprint also takes all of these.


## v0.14.0 – 2026-12-07

**New**
- **Utilities page** (energy dashboard): the icon on the home page, page title and icon, and the groups grid,
  home and 1–6 (label, icon, two values, colour, flow direction from a reference sensor, reversed or not). The
  integration fills the page when the panel opens it and sends a group again when one of its values changes,
  as the blueprint does. New cards on the NSPanels page; taking over from the blueprint also takes all of these.


## v0.13.0 – 2026-12-07

**New**
- **Temperature calibration**: a room sensor or climate entity as reference; the panel calibrates its own
  temperature sensor against it, and optionally its own thermostat regulates on the reference.
- **Climate page buttons**: the two own buttons of the climate page (entity, icon, colour); a tap switches.
- **Renamed panel entities**: relay 1, relay 2 and the panel's own thermostat can be named when their entity ids
  were renamed.
- New card *Panel sensor, relays and thermostat*; taking over from the blueprint also takes all of these.


## v0.12.0 – 2026-12-07

**New**
- **Now on the panel**: the middle icon of a panel on the NSPanels page no longer opens the device. It shows
  what the panel shows right now: the page it last reported, drawn from its settings and the current states,
  refreshed every 2 seconds. The device link moved into that window (and stays on the panel's settings page).

**Removed**
- The daily check for new NSPanel Easy releases (`upstream-check.yml`, `scripts/check_upstream.py`), including
  the job that let Claude open a pull request. New releases are followed by hand.


## v0.11.0 – 2026-12-07

**New**
- **Screensaver** card: show the time while the panel sleeps (font size and colour), background colour, and
  wake-up sensors (binary sensors that wake the panel and keep it on while one is on).
- **Notification icon** card: icon and colours (read, unread) of the notification icon on the home page.
- **Home page: display** card: chip icon size, outdoor temperature font size, how unavailable buttons look
  (off, grey, hidden), hiding values that are zero and the lead time of calendar chips.
- The panel now also gets the names of the simple home page tiles and whether the indoor temperature is its own
  sensor, as with the blueprint.
- Taking over from the blueprint also takes all of these.


## v0.10.0 – 2026-12-07

**New**
- **Weather pages** (weather01–05, today and the next four days): when the panel opens one, the integration gets
  the forecast of the weather entity (daily, else twice daily, else hourly) and sends the day's picture (night
  pictures where the whole day part is at night), the minimum and maximum temperature and up to five values
  (sun hours, thunderstorm, rain amount and chance, UV, wind, humidity, pressure), as the blueprint does.
  Option *Weather pages: maximum first* on the Home page card.
- Light settings changed on the panel's light page (brightness, colour temperature, colour) are carried out.
- Releasing the climate chip on the home page opens the climate page of the main climate entity.

**Fixed**
- Taking over from the blueprint now takes home button 7, whose entity the blueprint keeps in the input
  `alarm`, and the weather page order.


## v0.9.0 – 2026-12-07

**New**
- **Details pages**: a long press on a button (button pages, home page buttons, hardware buttons) opens the
  entity's details page on the panel: light (brightness, colour temperature, colour, effects), cover (position,
  tilt, battery), fan, media player, climate, water heater/humidifier, select, timer, switch, button, vacuum and
  lawn mower. The integration sends the entity's snapshot when the page opens and again when the entity
  changes (after it is quiet for a second; media players are polled every 5 seconds), and carries out what you
  do on the page. Only actions of the entity's own domain are carried out, never alarm actions (ADR 0015).
- **Tapping a button**: *Switch* (default) or *Open the details page when there is something to adjust*.
  Entities that can't be switched (climate, media player, select, vacuum, ...) always open their details page.
- **Climate**: main climate entity with the climate chip on the home page (only while active, always or never)
  and the climate page; the panel's own thermostat (Climate add-on) is recognised and left to the panel.
- The panel now also gets the decimal separator, the temperature unit and the back button font at boot.
- Taking over from the blueprint also takes the tap behaviour, the climate settings, the decimal separator and
  the font sizes of the climate page and the back button.


## v0.8.0 – 2026-12-07

**New**
- **Entity pages** (entitypage01–04): page title and up to 8 entities per page (name, icon), filled when the
  panel opens a page and kept up to date while it is open, with the blueprint's value rounding and translated
  states. The entities icon on the home page shows when a page has entities. Display options: value alignment
  and icons on or off. New cards on the NSPanels page and in the live preview (Entities 1–4).
- **QR code**: title, fixed value or entity (its value goes first, and is sent again when it changes), icon and
  colour on the home page. New card on the NSPanels page.
- Taking over from the blueprint also takes the entity pages, their display options and the QR code.


## v0.7.0 – 2026-12-07

**New**
- **Hardware buttons and relays**: the integration now sends the hardware button and relay settings at boot
  (entity, label as text or icon, label colour, bar colours, the pages with bars and labels, local relay control
  and fallback, relay chip icons and colours), keeps the bars in step with their entities and acts on clicks.
  A button that is the panel's own relay is switched by the panel itself.
- **Home page buttons** (button01–07 under the date): shown, followed and clicked.
- Taking over from the blueprint also takes these settings, and which home page icons (utilities, QR code,
  entities) the blueprint shows.
- **Swipe** over the live preview to go to the next or previous page.

**Fixed**
- The panel showed an orange house icon next to the clock (not ready) because the home page and hardware button
  settings were never sent at boot.
- The live preview now matches the panel better: weekday and month names in the panel language, temperatures
  with one decimal (`17.0°C`), chip and value icon colours, relay chip icons, the hardware button labels and
  bars, and the home page icons only where the blueprint shows them.
- The preview note showed no NSPanel Easy release.


## v0.6.3 – 2026-12-07

**New**
- Own icon: a wall panel with a screen and two buttons. Shipped as brand images in
  `custom_components/nspanel_easy/brand/` (shown by Home Assistant 2026.3 and later), and in the README.
  Source: `docs/images/icon.svg`.


## v0.6.2 – 2026-12-07

**Changed**
- Taking over from the blueprint also takes the temperature unit and the button icon size, shows per
  automation which settings are not taken over yet, and keeps all inputs of the automations with the profile,
  so later versions can take over more without importing again.


## v0.6.1 – 2026-12-07

**Fixed**
- The live preview draws the panel's background picture, and the buttons on the button pages with the panel's
  own button pictures (off and on), as the TFT does (dark theme). The pictures moved to `frontend/pictures/`.


## v0.6.0 – 2026-12-07

**New**
- **Take over from the blueprint** (NSPanels → General): makes profiles of your NSPanel Easy blueprint
  automations (date/time, weather, temperatures, home values, chips, button pages); identical settings share a
  profile; optionally gives the panels their profile and turns the automations off. Websocket
  `nspanel_easy/import/blueprints` and `.../apply`. ADR 0013.

**Fixed**
- The live preview now shows what the panel shows by itself: the weather picture of the panel (by day or
  night) instead of a small icon, the panel's own temperature when no indoor temperature entity is set,
  the relay chips while a relay is on, and the Wi-Fi icon. The indoor temperature icon is `mdi:thermometer`,
  as on the panel.


## v0.5.0 – 2026-12-07

**New**
- **Duplicate** and **delete** profiles on the NSPanels page. Deleting a profile in use moves its panels to a
  profile you choose (websocket `nspanel_easy/profiles/delete`).
- **Apply profile** to the selected panels at once, optionally removing their own settings
  (`clear_overrides` on `nspanel_easy/panel/set_profile`).
- **Diagnostics** tab on the page (all panels: firmware, API, compatibility, last message, last settings sent,
  errors) and per panel (versions, ESPHome name and the last 30 happenings), with a diagnostics download.
  Websocket `nspanel_easy/panel/diagnostics`; the panel list has `last_event`, `api_version` and `errors`.
- The diagnostics download includes the same runtime information.

**Changed**
- `nspanel_easy/profiles/create` refuses an unknown `copy_from` instead of creating an empty profile.


## v0.4.0 – 2026-12-07

**New**
- **Live preview** of the panel screen next to the settings of a profile or panel: the screen as it is now
  (saved settings, live states and clock) and, while you edit, the screen with your unsaved change, with a
  **Compare** view side by side. Pages Home and Buttons 1–4; opening a card jumps to its page; tapping a button,
  chip or value opens its setting.
- The layout comes from the NSPanel Easy TFT sources and the icons from the firmware's icon rules
  (`data/preview.json`, built by `scripts/build_preview_data.py` for v2026.12.0).
- Websocket `nspanel_easy/preview/render`.
- ADR 0012: how the preview is drawn.


## v0.3.0 – 2026-12-07

Panels and profiles are now set up on the **NSPanels** page.

**New**
- Profile screen: name, search field and collapsible cards with a summary (Date and time, Home page, Chips,
  Button page 1–4), a Panels tab, and a save bar ("Not saved") with Save and Cancel.
- Panel screen: Overview tab (status, area, floor, firmware, change profile, send settings again) and a Settings
  tab where each card is *From profile* or *Own setting*, with "Own setting for this panel" to override a card
  or go back to the profile.
- **New profile** on the overview; a pencil on each profile card opens it; a panel opens by its name or the cog.
- Websocket: `profiles`, `profiles/create`, `profiles/save`, `panel/get`, `panel/overrides`,
  `panel/set_profile`, with validation of all settings and administrator checks on every write.
- ADR 0011: the options flow points to the NSPanels page.

**Changed**
- **Configure** on the integration entry no longer edits settings; it points to the NSPanels page. Existing
  profiles and own settings stay as they are.


## v0.2.1 – 2026-12-07

**New**
- NSPanels page: group panels **per floor** (lowest floor first, sorted by area) or per profile, like RoomControl.
  Each panel shows its area and floor; the choice is remembered in the browser.
- NSPanels page: **General** tab for administrators with **Only administrators see this page**. Off (default):
  everyone sees the overview and only administrators change things. On: the page leaves other users' sidebar and
  the read commands refuse them.
- Websocket: `floor` and `floor_level` per panel; `nspanel_easy/page/settings` and `nspanel_easy/page/settings/update`.

**Changed**
- All documentation on GitHub is now in English: README, architecture principles, ADRs (renamed to English file
  names) and this changelog.

## v0.2.0 – 2026-12-07

New **NSPanels** page in the sidebar, with an overview of all panels.

**New**
- Overview of all panels, grouped by profile, with online/offline, area, firmware, compatibility, settings last
  sent and own settings
- Search field and a "Needs attention" tab (offline, not loaded or not compatible)
- Send settings again to one panel or to a selection (administrators)
- Websocket API `nspanel_easy/panels`, `nspanel_easy/subscribe` (live) and `nspanel_easy/panel/resync`
- ADR 0009 (own sidebar page) and ADR 0010 (frontend as one bundle)

**Next**: v0.3.0 editing profiles and panel settings on the page, v0.4.0 live preview.

## v0.1.0 – 2026-12-06

First release: phase 1 of the NSPanel Easy integration, replacing the blueprint.

**Works**
- Setup wizard with automatic discovery of NSPanels and a choice of profile
- Profiles shared by several panels, with overrides per panel
- Settings per part: date/time, home page (weather, temperatures, 4 values), 7 chips, 4 button pages
- Settings and icon names on the panel's request, API subscriptions, short press on buttons
- Version check with Repairs issues, diagnostics, action `nspanel_easy.resync`
- Entities: Profile, Compatibility, Settings last sent, Resend settings

**Requires** NSPanel Easy firmware ≥ 2026.11.18 (API 4.0), Home Assistant ≥ 2026.11.

**Not yet**: entity pages, utilities, climate/alarm/media/weather/QR pages, hardware buttons, screensaver, long
press, import from the blueprint, live preview.

Installation: unzip `nspanel_easy.zip` into `config/custom_components/nspanel_easy/` and restart Home Assistant.

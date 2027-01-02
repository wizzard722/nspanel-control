# Changelog

## v1.0.15 – Custom firmware 1.0.8

- The display file and the drawings now come from custom firmware v1.0.8. Update the firmware of a panel first;
  **Upload display** refuses a panel with another version.
- That firmware no longer shows the panel's own thermostat as a climate entity in Home Assistant. The thermostat keeps
  working with *Thermostat on the panel switches*, also when a profile still names the old entity as its climate entity.
- The light "Display" of a panel is now an ordinary light: turning off all lights of the room turns the screen off too,
  until a touch.

## v1.0.14 – New look for messages, timer again

- The display file and the drawings now come from custom firmware v1.0.7. Update the firmware of a panel first (it needs
  ESPHome 2026.11 or newer); **Upload display** refuses a panel with another version.
- New with that firmware: messages with a ring, an icon and a countdown, a kitchen timer that can start again with the
  same time, and the display as a light entity, for example to estimate the power use with Powercalc.

## v1.0.13 – Kitchen timer on your phone

- **A message on your phone when the kitchen timer ends.** Choose the phones on the *Kitchen timer* page in the settings
  of the panel or profile. The list has the devices with the Home Assistant app. Without a choice only Home Assistant
  itself shows the notification. For panels with the custom firmware; no new firmware needed.

## v1.0.12 – Notification when the kitchen timer ends

- **A notification in Home Assistant when the kitchen timer ends**, with the name of the panel. For panels with the custom
  firmware; no new firmware needed.

## v1.0.11 – Bar only for a chosen button

- The settings of a panel with the custom firmware always open on the home page.
- **No bar at the bottom of the screen for a button without a relay or light.** On panels with the custom firmware the
  bar above a hardware button now only shows when something is chosen for that button, both on the panel and in the
  drawing. To keep the bar of a relay, choose that relay for the button. No new firmware needed.

## v1.0.10 – Versions on the page

- The version of NSPanel Control is at the top of the General tab.
- The settings of a panel with the custom firmware start with its firmware version. When the display file is
  of another version, that one is named too, also in the list of panels. An offline panel keeps showing its firmware version.

## v1.0.9 – Dark at night, weather with a tap

- **The weather page is no longer between the pages you swipe through** on panels with the custom firmware v1.0.3 or
  newer: a tap on the weather on home opens it. The drawings and their page dots follow the firmware of the panel.
- **No light on motion while the alarm is on for the night.** Panels with the custom firmware can leave the screen off on
  motion while the alarm is *Armed home* or *Armed night*. The switch is below the motion sensor in the settings and is
  off by default. A tap still turns the screen on. No new firmware needed (ADR 0053).
- The display file and the drawings now come from custom firmware v1.0.3.

## v1.0.8 – Steady list to choose from

- The list to choose what goes on a place stays where you scrolled to when a state changes
- A long state in that list no longer squeezes the name to one letter per line
- RoomControl is at the top of that list

## v1.0.7 – Tidy up double profiles

- **Taking over from the blueprint again no longer makes the same profile twice.** The list shows which automations were
  taken over before and no longer ticks them. When nothing changed, the profile of the first time is used; when something
  did, the new profile gets a number behind its name (ADR 0052).
- **Tidy up unused profiles**, in the General tab: the profiles no panel uses, with what makes each one different. Only
  those that another profile fully replaces are ticked. A profile that a panel uses is never deleted.

## v1.0.6 – Weather page as the weather card

- **The weather page looks like the weather card of Home Assistant** on panels with the custom firmware v1.0.2: the
  weather now with the name of the weather entity you chose, its temperature and today's high and low, and below it five
  days with icons in colour and the rain of each day (ADR 0051). Older firmware keeps the page it has.
- The settings and "Now on the panel" draw that page, and a tap on the weather of the drawn home page opens it, as on
  the panel.
- The display file and the drawings now come from custom firmware v1.0.2. Update the firmware of a panel first; not yet
  tested on a real panel.

## v1.0.5 – Reset a panel and see every chip

- **Reset a panel** with one button, at the bottom of its settings, on both firmwares. It asks first. All settings of that
  panel go except the language, also from its screen: it then only shows the time and the date. The panel leaves its
  profile, which can be picked again in the Overview tab. That profile and other panels do not change (ADR 0050).
- An alarm that is taken off a panel with the custom firmware now also leaves its screen.
- Weather page off and outdoor temperature off, without a weather entity chosen: home no longer shows the weather of the
  first weather entity in the house.
- **A chip you choose is always there** on panels with the custom firmware, on the panel and in the drawing of the
  settings: in colour while its entity is on, grey while it is not. Until now it was left out while the entity was off,
  so it seemed not to be saved. Panels on NSPanel Easy keep hiding it.
- In the drawing of the settings the place for the chips no longer covers the Bluetooth icon.

## v1.0.4 – See which panels a profile has

- **A closed group on the NSPanels page names its panels.** After you deleted a profile, its panels moved to the profile
  you chose, but in a closed group they seemed to be gone.
- Deleting a profile names the panels that move, says afterwards which profile they have, and opens that group.

## v1.0.3 – Tidy up the old profile after a move

For panels with the [custom firmware](https://github.com/wizzard722/nspanel-custom-firmware); the firmware stays 1.0.1.
Tested with automatic tests and in a real Home Assistant with simulated panels, not yet on a real panel.

- **Moved a panel from NSPanel Easy to the custom firmware?** Its settings now ask whether the old profile may go. A new
  profile takes over what works on the custom firmware, such as buttons, chips, values and names; the question says what
  is lost. A profile that another panel still uses is never deleted, and *No, keep it* is remembered (ADR 0049).

## v1.0.2 – Every setting on one place

For panels with the [custom firmware](https://github.com/wizzard722/nspanel-custom-firmware); the firmware stays 1.0.1.
Panels on NSPanel Easy keep their cards. No stored setting is lost. Is the NSPanels page open in a browser while you
update, refresh it once by hand (Ctrl+F5); from this version on it does that itself.

- **Tap a button under the screen** in the drawing of the panel to set it, on any page: its entity, name, icon, own
  actions, and whether it switches its relay itself while Home Assistant is away.
- *State from another entity* and *Own actions on a double click* of such a button are gone, unless you had filled them
  in. That firmware has no double press.
- The choice *On hold* is gone too: fill in own actions on a hold and they run, leave them out and the details page
  opens. A stored choice that says something else keeps working and stays in sight.
- The cards *Date and time* and *Units, language and controls* are gone. The temperature offset is with the indoor
  temperature on home, the panel's colour and the motion sensor with *Whole panel*, and the rest in one short section.
  The relay of the panel's own thermostat and the panel's own entities, shown only when filled in, are with the
  thermostat page and the buttons.
- The page notices that NSPanel Control was updated and loads itself again. With unsaved changes it asks you to.

## v1.0.1 – Fixed places on home and dimming with the hardware buttons

For panels with the [custom firmware](https://github.com/wizzard722/nspanel-custom-firmware). **Update the panel to
custom firmware 1.0.1 as well**: the parts that need it say so. Tested with automatic tests and in a real Home Assistant
with simulated panels, **not yet on a real panel**, so start with one panel.

- Choose per panel or profile not to show the weather page: open it in the settings screen and choose *Remove page*. The
  weather stays on home. The kitchen timer, stopwatch and alarm clocks pages already worked this way. Needs the custom
  firmware.
- **A value on home stays where you put it**, with empty places in between if you like, and home can show five values:
  the indoor temperature and four values, or five values without it. Needs custom firmware 1.0.1; older firmware keeps
  filling the places in order. All free places show a plus in the settings screen, not only the next one.
- **Relays without Home Assistant**: with *switch locally when Home Assistant is away* a button under the screen that
  controls an entity switches its relay itself while Home Assistant is away. Needs custom firmware 1.0.1.
- The list to choose from in the settings screen has everything of the room: also sensors for a button, other kinds of
  entities, and last the settings and status of the devices. Locks are still not offered.
- The **ESPHome** tab of a panel on the custom firmware shows only what that firmware has: the Bluetooth proxy. The
  add-ons of NSPanel Easy, which would break its build, are gone there, and so is the offer to write a YAML of NSPanel
  Easy for such a panel (ADR 0047).
- The chips are drawn as small as the Wi-Fi icon, as custom firmware 1.0.1 shows them.
- The chips are now set on the home page of the settings screen: tap their place at the top right of the screen, or
  *Chips* in the list beside it. The separate card is gone.
- The settings screen for the custom firmware no longer shows the cards *Climate and water heater page values*,
  *Utilities page* and *Hardware buttons and relays*. The values for the thermostat page are now with the thermostat, and
  the hardware buttons and the local switching of the relays with *Whole panel*. A utilities page that is in use stays,
  as a page you can remove. Gone too: the zone for the sun and the calibration reference, which that firmware does not
  use, and, unless you had filled them in, the relay of the panel's own thermostat and the entities of the panel's own
  relays and thermostat. Stored settings are kept, and panels on NSPanel Easy keep all their cards.
- Hold a hardware button to dim its lamp (ADR 0046): the lamp's page opens while you hold the button. There the left
  button dims and the right one brightens, by a short press or by holding it, from 1% to 100%. After 10 seconds without
  use the panel goes back to home. This needs custom firmware 1.0.1. A button with own actions on a hold keeps those.
- The page of a lamp that can dim has a slider for its brightness (custom firmware 0.13.17 and newer).
- The panel's own temperature, relays and thermostat are found by their unique ID, so they are also found after you
  renamed them.

## v1.0.0 – A settings screen and RoomControl for the custom firmware

This release is mostly for panels with the [custom firmware](https://github.com/wizzard722/nspanel-custom-firmware).
**The new parts need custom firmware 1.0.0**: update the panel's firmware too. They were tested with automatic tests and
in a real Home Assistant with simulated panels, **not yet on a real panel**, so start with one panel. Panels on NSPanel
Easy keep their screens and their settings page. Make a backup of Home Assistant first: going back to v0.33.0 is
restoring it.

**New: settings**
- Panels on the custom firmware get a settings screen of their own (ADR 0045). It starts from the panel's screen: tap an
  empty place and choose what goes there from the entities of the room, or drag a button to another place. You add, name
  and remove the pages yourself; the alarm clocks, kitchen timer, stopwatch and media player are pages of their own. The
  thermostat, the QR code and the alarm have their fixed place. A change can be saved for the panel or for its whole
  profile. Existing settings stay as they are.
- A place on a page of buttons can stay empty, and a home value and a climate page value can have a name of their own.
- Choose the area of a panel on its *Overview* tab. It is the area of the device in Home Assistant, so RoomControl's
  pages follow it. When the panel gets another profile with it, the page asks first.

**New: RoomControl on the panel**
- RoomControl fills free pages by itself (ADR 0037): the panel's room, the modes of the house, the room's thermostat and
  air conditioners, energy and a message when there is smoke. Choose it once for all panels in the *General* tab; a
  profile or panel can differ. Your own pages stay as they are. *Coming up*, *Everything in order?*, taking over a room,
  the air conditioners and *All safe* need RoomControl 5.14.0.
- Buttons RoomControl fills in can be hidden and moved, and stay so when RoomControl adds, removes or renames something
  (ADR 0041).
- The RoomControl alarm clocks of the panel's room on the panel (ADR 0036): switch them on or off, change time, days,
  light, music and curtains, or add one. It needs RoomControl 5.14.0.

**New: on the panel**
- The screens of the mockups (ADR 0035): tiles with a second line (*On · 80%*), home values with their name, today's
  range under the outdoor temperature, and a climate and a media page.
- Lamps: slide up or down over the button to dim (ADR 0039); a yellow bar in the button shows the brightness (ADR 0040).
  A button that asks for a confirmation does neither.
- Curtains, screens and awnings: the button shows how far they are closed, a slide over it moves them, and a long press
  opens a page with a window to drag and the buttons open, stop and close (ADR 0044).
- Fans: the details page has a slider for the speed, and buttons to swing, to reverse and for the presets (ADR 0042).
- Alarm: all modes in one bar with the current one lit, a message when a code is refused, and a running countdown is
  picked up after a reconnect (ADR 0043). A button on home can open the page.
- A button on home that opens the QR code, and a stopwatch page.
- Five themes with a background picture (ADR 0038): canal houses at night, polder at sunset, horizon, contour lines, and
  dunes for the white panel.
- A tap on a select shows its options. Buttons for the panel's own relays keep working without Home Assistant, and an
  open details or graph page gets its values again after a restart of Home Assistant.
- The preview and *Now on the panel* draw all these screens, the screensaver included, in the housing of the mockups
  (ADR 0033).

**Changed**
- All panels: a button's own action for a long press now runs. It was stored but the details page opened instead.
- All panels: an air conditioner that dries, only blows or heats and cools by itself now counts as on.
- Custom firmware: the default theme is `graphite`, the dark colours of the mockups, instead of dark blue. A panel
  without a theme of its own changes colour; *Dark blue* can still be picked.
- Custom firmware: dimming with the alarm uses the panel's own entity *Display brightness dimmed* instead of the night
  brightness of the profile. The night times still use the night brightness.
- Custom firmware: swiping sideways no longer passes the thermostat: swipe down for it, and up or sideways to go back.
  With their button on home, the QR code and the alarm are not among those pages either.
- Custom firmware: a screensaver time that is not shorter than the time after which the screen goes off is refused when
  saving, because the screensaver would never show.
- Custom firmware: the alarm page shows no keypad while the alarm is off and can be armed without a code.
- Custom firmware 1.0.0 subtracts the heat of the panel itself from its temperature (the entity *Self-heating*). Did you
  set *Temperature sensor offset* to correct that heat? Then set it back to 0 once *Self-heating* has a value, or it
  counts twice. Your offset is not changed for you.
- *Upload display* says so when the display file cannot be downloaded. Custom firmware panels get the display file of
  firmware release v1.0.0, and the HMI editor follows its layout.

**Fixed**
- Changes on a card that was already the panel's own are saved again when the card got that setting later, and a panel's
  choice stays when it equals the general one while its profile has another.
- Home Assistant no longer logs *Invalid hardware platform* for this integration when it starts.
- Custom firmware: the climate chip works, with the setting *Climate chip* of the *Climate* card, in the preview too.
- Custom firmware: a tap on a climate entity on an entity page opens its climate page, and a button with the panel's
  alarm opens the alarm page.
- Custom firmware: a panel that was offline, or that connects after Home Assistant started, gets its current states
  again, and while Home Assistant starts it is no longer sent half-filled pages. The NSPanels page now also notices that
  such a panel goes offline.
- A ringing RoomControl alarm clock also shows its message when Home Assistant has no area for the room's RoomControl
  device, and when the clock was added after the panel got its configuration.
- *Now on the panel* follows a kitchen timer whose time is set on the panel.
- A closed door or locked lock on home gets a darker green on light themes, where the old one was hard to read.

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

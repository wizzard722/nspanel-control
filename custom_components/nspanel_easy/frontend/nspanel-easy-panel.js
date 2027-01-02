/*
 * NSPanels sidebar page of the NSPanel Control integration.
 *
 * One bundle, edited directly (no build step), see docs/adr/0010. Checked in CI
 * with `node --check`. Data comes from the websocket commands in websocket.py:
 *   nspanel_easy/subscribe     all panels, again after every change
 *   nspanel_easy/panel/resync  send the settings again (admin)
 * and the profile, panel, preview and diagnostics commands listed in the README.
 */

const VERSION = "1.0.15";
// What a panel with the custom firmware can show of RoomControl (custom_roompages.py), and the general choice.
const ROOMCONTROL_PARTS = ["room", "house", "climate", "energy", "upcoming", "departure", "smoke"];
let roomControlDefault = [];
// Whether "nothing chosen" means the general choice: not on a panel whose profile has a choice of its own.
let roomControlFollows = true;
// NSPanel Easy documentation of each add-on (upstream docs site).
const UPSTREAM_DOCS = "https://edwardtfn.github.io/NSPanel-Easy/";
const ADDON_DOCS = {
  upload_tft: "addon_upload_tft.html",
  climate: "addon_climate.html",
  climate_heat: "addon_climate.html",
  climate_cool: "addon_climate.html",
  climate_dual: "addon_climate.html",
  climate_pid_single: "addon_climate.html#pid-mode-pipwm-control-for-slow-systems",
  climate_pid_dual: "addon_climate.html#pid-mode-pipwm-control-for-slow-systems",
  climate_backup: "addon_climate.html",
  cover: "addon_cover.html",
  display_light: "addon_display_light.html",
  bluetooth_proxy: "addon_bluetooth_proxy.html",
  espectre: "addon_espectre.html",
};
// Ready-made profiles (templates.py TEMPLATES), in this order in the list.
const TEMPLATES = ["living_room", "bedroom", "kitchen", "hallway", "bathroom", "office"];
const ESP_CLIMATE = ["climate_heat", "climate_cool", "climate_dual", "climate_pid_single", "climate_pid_dual"];
const ESP_RELAYS = ["heater_relay", "cooler_relay", "backup_heater_relay", "backup_cooler_relay"];
const PV_PAGES = ["home", "buttonpage01", "buttonpage02", "buttonpage03", "buttonpage04", "entitypage01", "entitypage02", "entitypage03", "entitypage04"];
const WEATHER_PAGES = ["weather01", "weather02", "weather03", "weather04", "weather05"];
// The preview's page buttons: the swipe pages, then the pages opened from the home page.
const PV_TABS = [...PV_PAGES, "weather01", "climate", "utilities", "qrcode", "screensaver"];
/** The page a swipe goes to: weather pages swipe among themselves, the others like the panel's main pages. */
const swipeTarget = (current, step, all, pull) => {
  const pages = all?.filter((page) => page !== pull); // a swipe down opens that one
  // "pages": the pages drawn for a panel with the custom firmware; from another page a swipe goes home.
  if (pages && !pages.includes(current)) return pages[0];
  const ring = pages || (WEATHER_PAGES.includes(current) ? WEATHER_PAGES : PV_PAGES);
  const index = Math.max(ring.indexOf(current), 0);
  return ring.includes(current) ? ring[(index + step + ring.length) % ring.length] : current;
};
/** The page after a swipe up or down on the custom firmware, or null: down opens "pull", up or sideways goes back. */
const pullTarget = (current, down, pull, from) => (!pull || down === (current === pull) ? null : down ? pull : from || "home");
const SWIPE_MIN = 40; // px
const HOLD_MS = 600; // a press this long is a hold (long click), as on the panel

const TEXTS = {
  en: {
    title: "NSPanels",
    tab_overview: "Overview",
    tab_attention: "Needs attention",
    search: "Search a panel, area or profile",
    panels_one: "{n} panel",
    panels: "{n} panels",
    online: "{n} online",
    attention_one: "{n} needs attention",
    attention: "{n} need attention",
    all_ok: "Everything is fine",
    no_panels: "No panels set up yet. Add an NSPanel under Settings \u2192 Devices & services \u2192 NSPanel Control.",
    no_match: "No panel matches your search.",
    no_attention: "All panels are online and compatible.",
    no_profile: "No profile",
    no_floor: "No floor",
    tab_general: "General",
    rc_title: "RoomControl on the panels",
    rc_hint: "For every panel with the custom firmware: pages that fill themselves with the panel's room, after the pages you made. A profile or panel can differ in its Custom firmware card.",
    admin_only: "Only administrators see this page",
    admin_only_hint: "Off: every user sees the overview; only administrators can change settings. On: the page disappears from the sidebar of other users.",
    saved: "Saved",
    version: "Version {v}",
    no_area: "No area",
    by_profile: "Per profile",
    by_floor: "Per floor",
    select_all: "Select all",
    select_none: "Select none",
    resync: "Send settings again",
    resync_n: "Send settings again ({n})",
    resync_done: "Settings sent again to {ok} of {n} panels.",
    resync_failed: "Could not send the settings: {error}",
    device: "Device",
    live_title: "Now on {name}",
    live_page: "Page on the panel: {page}. Drawn from its settings and the current states; refreshed every 2 seconds.",
    live_unknown: "The panel has not reported a page change since Home Assistant started; showing the home page.",
    live_unsupported: "The panel shows the page \"{page}\", which this view can't draw yet.",
    live_layout: "The screen layout of the custom firmware could not be downloaded from GitHub; trying again every minute.",
    live_sleeping: "The panel is asleep (screensaver).",
    live_offline: "The panel is offline.",
    live_error: "Could not read the panel: {error}",
    live_hint: "Fonts and button pictures are close, not exact.",
    live_browsing: "You are looking at {page}; the panel itself shows {page_panel}. Drawn from its settings and the current states.",
    live_controls: "Tap a button to switch it, as on the panel; hold for its details. Swipe for the other pages. Tap a chip or value for its entity.",
    live_follow: "Follow the panel",
    update_title: "NSPanel Easy {tag} is available (panel: {fw}). Build and install",
    update_title_ro: "NSPanel Easy {tag} is available (panel: {fw})",
    release_title: "NSPanel Easy release",
    release_summary: "Newest: {tag} (checked {when}); {n} panel(s) run an older version",
    release_unknown: "Not checked yet",
    release_failed: "Checking failed: {error}",
    release_check: "Check now",
    release_checked: "Newest release: {tag}; {n} panel(s) can be updated.",
    release_notes: "release notes",
    hmi_title: "HMI editor (custom firmware)",
    hmi_summary: "Move and resize components of the custom firmware's screens, pick fonts, and export overrides.json",
    hmi_failed: "The layout could not be loaded: {error}",
    hmi_pick: "Tap a component to select it. Drag it to move it, drag its corner to resize it.",
    hmi_touch: "touch area",
    hmi_font: "Font",
    hmi_bg: "Background",
    hmi_fg: "Text colour",
    hmi_icon: "Icon",
    hmi_reset: "Back to the firmware's",
    hmi_changed: "{n} component(s) changed",
    hmi_bezel: "Behind the bezel of the EU panel",
    hmi_hint: "Saving keeps the changes in Home Assistant. Put the downloaded overrides.json in layout/ of the firmware repository; CI then builds the display file, which you install with Upload display.",
    hmi_save: "Save",
    hmi_download: "Download overrides.json",
    hmi_saved: "Layout changes saved.",
    hmi_p_unknown: "{c}: no such component",
    hmi_p_x: "{c}: must stay between x 0 and {max}",
    hmi_p_y: "{c}: must stay between y 0 and {max}",
    hmi_p_small: "{c}: smaller than 4 x 4",
    hmi_p_overlap: "{c}: overlaps the touch area {o}",
    bk_title: "Backup and back to the blueprint",
    bk_summary: "Save or restore profiles and panel settings, or write blueprint automations",
    bk_download: "Download backup",
    bk_restore: "Restore backup",
    bk_replace: "Remove profiles that are not in the backup",
    bk_restore_hint: "The backup (JSON) holds all profiles and, per panel, its profile and own settings. Restoring adds or overwrites profiles and gives panels that are set up here their settings back; they then fetch them again.",
    bk_blueprint: "Export as blueprint automations",
    bk_blueprint_hint: "Writes one NSPanel Easy blueprint automation per panel (the selected panels, or all), with everything the integration knows, plus the inputs it kept from the automation it was taken over from. Paste them into automations.yaml and turn them on only after removing the panel from the integration, or the panel gets its settings twice.",
    bk_blueprint_none: "There are no panels to export.",
    bk_blueprint_done: "{n} automation(s) exported for blueprint {path}.",
    bk_bad_file: "This file is not an NSPanel Control backup.",
    bk_restored: "Backup restored: {p} profile(s), {n} panel(s).",
    build: "Build and install",
    build_n: "Build and install ({n})",
    display: "Upload display",
    display_n: "Upload display ({n})",
    display_hint: "Custom firmware: put the display file on the panels, served by Home Assistant.",
    display_started: "Display upload started on {ok} of {n} panel(s) (NSPanel Easy panels use their own button).",
    display_mismatch: "{n} refused: the display file is for firmware {tag}, and with other firmware the screen can stay dark. Install firmware {tag} first; if the panel's firmware is newer, update this integration.",
    display_download: "{n} not started: the display file of firmware {tag} could not be downloaded from GitHub. It may not be released yet, or Home Assistant has no internet.",
    build_title: "Firmware",
    build_hint: "Builds the firmware in the ESPHome Device Builder and installs it on the panel over Wi-Fi, with progress. The panel restarts afterwards.",
    build_log: "Last lines of output",
    build_cancel: "Stop",
    build_started: "Building started for {n} panel(s).",
    build_some_failed: "Started {ok} of {n}: {error}",
    build_starting: "Starting",
    build_queued: "Waiting in the Device Builder queue",
    build_compiling: "Compiling",
    build_compiled: "Compiled",
    build_uploading: "Installing on the panel",
    build_done: "Installed",
    build_deferred: "Built; installs when the panel is online",
    build_failed: "Failed",
    build_cancelled: "Stopped",
    build_err_already_running: "already building",
    build_err_no_dashboard: "no ESPHome dashboard",
    build_err_not_found: "no configuration in ESPHome",
    build_err_unreachable: "ESPHome does not answer",
    live_tap_done: "{entity} switched.",
    live_tap_actions: "Actions run.",
    live_tap_failed: "Did not work: {error}",
    live_tap_unavailable: "{entity} is unavailable.",
    close: "Close",
    live_p_home: "Home",
    live_p_buttons: "Button page {n}",
    live_p_entities: "Entity page {n}",
    live_p_weather: "Weather page {n}",
    live_p_weather_page: "Weather page",
    live_p_utilities: "Utilities",
    live_p_qrcode: "QR code",
    live_p_screensaver: "Screensaver",
    live_p_climate: "Climate",
    live_p_media: "Media",
    live_p_homebuttons: "Home buttons",
    live_p_light: "Light details",
    live_p_cover: "Cover details",
    live_p_fan: "Fan details",
    live_p_switch: "Switch details",
    live_p_media_player: "Media player",
    live_p_alarm: "Alarm",
    live_p_boot: "Start-up screen",
    live_p_notification: "Message",
    live_p_details: "Details",
    live_p_graph: "Graph",
    live_p_timer: "Kitchen timer",
    live_p_stopwatch: "Stopwatch",
    live_p_wakeups: "Alarm clocks",
    live_p_wakeup: "Set an alarm clock",
    live_p_wakeup_opt: "Light, music or curtains",
    live_p_settings: "Settings of the panel",
    live_p_countdown: "Countdown",
    live_p_thermostat: "Thermostat",
    live_p_diagnostics: "Diagnostics",
    settings: "Settings",
    online_state: "Online",
    offline_state: "Offline",
    not_loaded: "Not loaded",
    firmware: "Firmware",
    tft: "Display file",
    last_sent: "Settings sent",
    never: "not yet",
    overrides_one: "{n} own setting",
    overrides: "{n} own settings",
    just_now: "just now",
    minutes_ago: "{n} min ago",
    hours_ago: "{n} h ago",
    days_ago: "{n} d ago",
    loading: "Loading\u2026",
    result_ok: "sent",
    result_not_connected: "not connected",
    result_not_loaded: "not loaded",
    result_not_found: "not found",
    result_started: "display upload started",
    result_firmware_mismatch: "firmware does not fit the display file",
    result_not_supported: "use the panel's own button",
    result_offline: "offline",
    result_no_url: "Home Assistant has no local URL",
    result_download_failed: "display file not downloaded",
    compat_unknown: "Waiting for panel",
    compat_compatible: "Compatible",
    compat_firmware_unknown: "Firmware unknown",
    compat_firmware_outdated: "Firmware outdated",
    compat_integration_outdated: "Integration outdated",
  },
  nl: {
    title: "NSPanels",
    tab_overview: "Overzicht",
    tab_attention: "Aandacht nodig",
    search: "Zoek een paneel, ruimte of profiel",
    panels_one: "{n} paneel",
    panels: "{n} panelen",
    online: "{n} online",
    attention_one: "{n} vraagt aandacht",
    attention: "{n} vragen aandacht",
    all_ok: "Alles in orde",
    no_panels: "Nog geen panelen ingesteld. Voeg een NSPanel toe via Instellingen \u2192 Apparaten & diensten \u2192 NSPanel Control.",
    no_match: "Geen paneel gevonden voor je zoekopdracht.",
    no_attention: "Alle panelen zijn online en compatibel.",
    no_profile: "Geen profiel",
    no_floor: "Geen etage",
    tab_general: "Algemeen",
    rc_title: "RoomControl op de panelen",
    rc_hint: "Voor elk paneel met de eigen firmware: pagina's die zich vullen met de kamer van het paneel, na de pagina's die je zelf maakte. Een profiel of paneel kan hiervan afwijken in de kaart Eigen firmware.",
    admin_only: "Alleen beheerders zien deze pagina",
    admin_only_hint: "Uit: iedere gebruiker ziet het overzicht; alleen beheerders kunnen instellingen wijzigen. Aan: de pagina verdwijnt uit de zijbalk van andere gebruikers.",
    saved: "Opgeslagen",
    version: "Versie {v}",
    no_area: "Geen ruimte",
    by_profile: "Per profiel",
    by_floor: "Per etage",
    select_all: "Alles selecteren",
    select_none: "Niets selecteren",
    resync: "Instellingen opnieuw sturen",
    resync_n: "Instellingen opnieuw sturen ({n})",
    resync_done: "Instellingen opnieuw gestuurd naar {ok} van {n} panelen.",
    resync_failed: "Instellingen sturen mislukt: {error}",
    device: "Apparaat",
    live_title: "Nu op {name}",
    live_page: "Pagina op het paneel: {page}. Getekend uit de instellingen en de huidige standen; elke 2 seconden ververst.",
    live_unknown: "Het paneel heeft sinds de start van Home Assistant nog geen paginawissel gemeld; de startpagina wordt getoond.",
    live_unsupported: "Het paneel toont de pagina \"{page}\"; die kan deze weergave nog niet tekenen.",
    live_layout: "De schermindeling van de eigen firmware kon niet van GitHub gehaald worden; elke minuut opnieuw geprobeerd.",
    live_sleeping: "Het paneel slaapt (screensaver).",
    live_offline: "Het paneel is offline.",
    live_error: "Paneel uitlezen mislukt: {error}",
    live_hint: "Lettertypen en knopafbeeldingen lijken, maar zijn niet exact.",
    live_browsing: "Je bekijkt {page}; het paneel zelf toont {page_panel}. Getekend uit de instellingen en de huidige standen.",
    live_controls: "Tik op een knop om hem te schakelen, net als op het paneel; houd vast voor de details. Swipe voor de andere pagina's. Tik op een chip of waarde voor de entiteit.",
    live_follow: "Paneel volgen",
    update_title: "NSPanel Easy {tag} is beschikbaar (paneel: {fw}). Bouwen en installeren",
    update_title_ro: "NSPanel Easy {tag} is beschikbaar (paneel: {fw})",
    release_title: "NSPanel Easy-release",
    release_summary: "Nieuwste: {tag} (gecontroleerd {when}); {n} paneel/panelen hebben een oudere versie",
    release_unknown: "Nog niet gecontroleerd",
    release_failed: "Controleren mislukt: {error}",
    release_check: "Nu controleren",
    release_checked: "Nieuwste release: {tag}; {n} paneel/panelen kunnen bijgewerkt worden.",
    release_notes: "releasenotes",
    hmi_title: "HMI-editor (eigen firmware)",
    hmi_summary: "Onderdelen van de schermen van de eigen firmware verplaatsen en vergroten, lettertypes kiezen en overrides.json exporteren",
    hmi_failed: "De lay-out kon niet geladen worden: {error}",
    hmi_pick: "Tik op een onderdeel om het te kiezen. Sleep het om het te verplaatsen, sleep de hoek om het groter of kleiner te maken.",
    hmi_touch: "aanraakvlak",
    hmi_font: "Lettertype",
    hmi_bg: "Achtergrond",
    hmi_fg: "Tekstkleur",
    hmi_icon: "Icoon",
    hmi_reset: "Terug naar de firmware",
    hmi_changed: "{n} onderdeel/onderdelen gewijzigd",
    hmi_bezel: "Achter de rand van het EU-paneel",
    hmi_hint: "Opslaan bewaart de wijzigingen in Home Assistant. Zet het gedownloade overrides.json in layout/ van de firmware-repository; CI bouwt dan het displaybestand, dat je installeert met Scherm uploaden.",
    hmi_save: "Opslaan",
    hmi_download: "overrides.json downloaden",
    hmi_saved: "Lay-outwijzigingen opgeslagen.",
    hmi_p_unknown: "{c}: dit onderdeel bestaat niet",
    hmi_p_x: "{c}: moet tussen x 0 en {max} blijven",
    hmi_p_y: "{c}: moet tussen y 0 en {max} blijven",
    hmi_p_small: "{c}: kleiner dan 4 x 4",
    hmi_p_overlap: "{c}: overlapt het aanraakvlak {o}",
    bk_title: "Back-up en terug naar de blueprint",
    bk_summary: "Profielen en paneelinstellingen bewaren of terugzetten, of blueprint-automatiseringen maken",
    bk_download: "Back-up downloaden",
    bk_restore: "Back-up terugzetten",
    bk_replace: "Profielen die niet in de back-up staan verwijderen",
    bk_restore_hint: "De back-up (JSON) bevat alle profielen en per paneel het profiel en de eigen instellingen. Terugzetten voegt profielen toe of overschrijft ze, en geeft panelen die hier zijn ingesteld hun instellingen terug; die halen ze daarna opnieuw op.",
    bk_blueprint: "Exporteren als blueprint-automatiseringen",
    bk_blueprint_hint: "Maakt per paneel (de geselecteerde panelen, of alle) een NSPanel Easy-blueprintautomatisering met alles wat de integratie weet, plus de inputs die bewaard zijn van de automatisering waaruit het profiel is overgenomen. Plak ze in automations.yaml en zet ze pas aan nadat het paneel uit de integratie is verwijderd, anders krijgt het paneel zijn instellingen dubbel.",
    bk_blueprint_none: "Er zijn geen panelen om te exporteren.",
    bk_blueprint_done: "{n} automatisering(en) geexporteerd voor blueprint {path}.",
    bk_bad_file: "Dit bestand is geen NSPanel Control-back-up.",
    bk_restored: "Back-up teruggezet: {p} profiel(en), {n} paneel/panelen.",
    build: "Bouwen en installeren",
    build_n: "Bouwen en installeren ({n})",
    display: "Scherm uploaden",
    display_n: "Scherm uploaden ({n})",
    display_hint: "Eigen firmware: zet het schermbestand op de panelen, geleverd door Home Assistant.",
    display_started: "Scherm-upload gestart op {ok} van {n} paneel/panelen (NSPanel Easy-panelen hebben een eigen knop).",
    display_mismatch: "{n} geweigerd: het schermbestand hoort bij firmware {tag}, en met andere firmware kan het scherm donker blijven. Installeer eerst firmware {tag}; is de firmware van het paneel nieuwer, werk dan deze integratie bij.",
    display_download: "{n} niet gestart: het schermbestand van firmware {tag} kon niet van GitHub gehaald worden. Misschien is het nog niet uitgebracht, of heeft Home Assistant geen internet.",
    build_title: "Firmware",
    build_hint: "Bouwt de firmware in de ESPHome Device Builder en installeert die via wifi op het paneel, met voortgang. Het paneel herstart daarna.",
    build_log: "Laatste regels van de uitvoer",
    build_cancel: "Stoppen",
    build_started: "Bouwen gestart voor {n} paneel/panelen.",
    build_some_failed: "{ok} van {n} gestart: {error}",
    build_starting: "Starten",
    build_queued: "In de wachtrij van de Device Builder",
    build_compiling: "Compileren",
    build_compiled: "Gecompileerd",
    build_uploading: "Installeren op het paneel",
    build_done: "Ge\u00efnstalleerd",
    build_deferred: "Gebouwd; wordt ge\u00efnstalleerd zodra het paneel online is",
    build_failed: "Mislukt",
    build_cancelled: "Gestopt",
    build_err_already_running: "wordt al gebouwd",
    build_err_no_dashboard: "geen ESPHome-dashboard",
    build_err_not_found: "geen configuratie in ESPHome",
    build_err_unreachable: "ESPHome antwoordt niet",
    live_tap_done: "{entity} geschakeld.",
    live_tap_actions: "Acties uitgevoerd.",
    live_tap_failed: "Lukte niet: {error}",
    live_tap_unavailable: "{entity} is niet beschikbaar.",
    close: "Sluiten",
    live_p_home: "Startpagina",
    live_p_buttons: "Knoppenpagina {n}",
    live_p_entities: "Entiteitpagina {n}",
    live_p_weather: "Weerpagina {n}",
    live_p_weather_page: "Weerpagina",
    live_p_utilities: "Hulpprogramma's",
    live_p_qrcode: "QR-code",
    live_p_screensaver: "Screensaver",
    live_p_climate: "Klimaat",
    live_p_media: "Media",
    live_p_homebuttons: "Knoppen van home",
    live_p_light: "Lichtdetails",
    live_p_cover: "Zonweringdetails",
    live_p_fan: "Ventilatordetails",
    live_p_switch: "Schakelaardetails",
    live_p_media_player: "Mediaspeler",
    live_p_alarm: "Alarm",
    live_p_boot: "Opstartscherm",
    live_p_notification: "Melding",
    live_p_details: "Details",
    live_p_graph: "Grafiek",
    live_p_timer: "Kookwekker",
    live_p_stopwatch: "Stopwatch",
    live_p_wakeups: "Wekkers",
    live_p_wakeup: "Wekker instellen",
    live_p_wakeup_opt: "Licht, muziek of gordijnen",
    live_p_settings: "Instellingen van het paneel",
    live_p_countdown: "Aftellen",
    live_p_thermostat: "Thermostaat",
    live_p_diagnostics: "Diagnose",
    settings: "Instellingen",
    online_state: "Online",
    offline_state: "Offline",
    not_loaded: "Niet geladen",
    firmware: "Firmware",
    tft: "Schermbestand",
    last_sent: "Instellingen gestuurd",
    never: "nog niet",
    overrides_one: "{n} eigen instelling",
    overrides: "{n} eigen instellingen",
    just_now: "zojuist",
    minutes_ago: "{n} min geleden",
    hours_ago: "{n} uur geleden",
    days_ago: "{n} d geleden",
    loading: "Laden\u2026",
    result_ok: "gestuurd",
    result_not_connected: "niet verbonden",
    result_not_loaded: "niet geladen",
    result_not_found: "niet gevonden",
    result_started: "scherm-upload gestart",
    result_firmware_mismatch: "firmware past niet bij het schermbestand",
    result_not_supported: "gebruik de knop van het paneel zelf",
    result_offline: "offline",
    result_no_url: "Home Assistant heeft geen lokale URL",
    result_download_failed: "schermbestand niet gedownload",
    compat_unknown: "Wacht op paneel",
    compat_compatible: "Compatibel",
    compat_firmware_unknown: "Firmware onbekend",
    compat_firmware_outdated: "Firmware verouderd",
    compat_integration_outdated: "Integratie verouderd",
  },
};

const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/** A panel needs attention when it is not loaded, offline or not compatible. */
const needsAttention = (p) => !p.loaded || !p.available || !["compatible", "unknown"].includes(p.compatibility);

const tone = (panels) => {
  if (panels.some((p) => p.loaded && !["compatible", "unknown"].includes(p.compatibility))) return "alarm";
  if (panels.some(needsAttention)) return "on";
  return "green";
};

const rect = (it, fill, more = "") =>
  `<rect x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" rx="${it.radius || 0}" fill="${esc(fill)}" ${more} />`;

/** What to cut off a tile (top, right, bottom, left) to keep its bar: from the bottom, the top or both sides. */
const barClips = ({ bar, bar_from: from, w, h }) =>
  from === "sides" ? [`0 ${w - bar}px 0 0`, `0 0 0 ${w - bar}px`] : [from === "top" ? `0 0 ${h - bar}px 0` : `${h - bar}px 0 0 0`];

/** One 480x320 screen; it scales with its container (SVG viewBox). */
const screenSvg = (r, live = false, over = "", keys = "<span></span><span></span>") => {
  const parts = r.items.map((it) => {
    const card = live
      ? ` data-live="${esc(it.name || "")}"${it.entity ? ` data-live-entity="${esc(it.entity)}"` : ""} class="pv-hit"`
      : it.card
        ? ` data-pv-card="${esc(it.card)}" class="pv-hit"`
        : "";
    // A crop shows the part of a full-screen picture at the component's place (Nextion "picc").
    const box = it.crop
      ? `<svg x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" viewBox="${it.x} ${it.y} ${it.w} ${it.h}"><image href="${esc(it.crop)}" width="${r.width}" height="${r.height}" /></svg>`
      : it.box
        ? `${rect(it, it.box)}${
            // The bar of a dimmed lamp, or what a curtain or screen covers: the same rounded shape, cut off at the bar
            it.bar ? barClips(it).map((clip) => rect(it, it.bar_color, `style="clip-path:inset(${clip})"`)).join("") : ""
          }${it.border ? rect(it, "none", `stroke="${esc(it.border)}"`) : ""}`
        : "";
    let content = "";
    if (it.arc !== undefined) {
      // The dial of the climate page: 270 degrees, from the bottom left; "arc" is the part up to the target
      const r2 = it.w / 2 - 7;
      const cx = it.x + it.w / 2;
      const cy = it.y + it.h / 2;
      const at = (part) => {
        const a = ((135 + 270 * part) * Math.PI) / 180;
        return `${cx + r2 * Math.cos(a)} ${cy + r2 * Math.sin(a)}`;
      };
      const line = (part, color) => `<path d="M ${at(0)} A ${r2} ${r2} 0 ${part > 2 / 3 ? 1 : 0} 1 ${at(part)}" fill="none" stroke="${esc(color)}" stroke-width="14" stroke-linecap="round" />`;
      content = line(1, it.track) + (it.arc < 0 ? "" : line(Math.max(it.arc, 0.001), it.color));
    } else if (it.qr) {
      // Only a sign of the code: its text stays on the server
      const size = Math.min(it.w, it.h) * 0.7;
      content = `<rect x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" fill="#ffffff" />
        <foreignObject x="${it.x + (it.w - size) / 2}" y="${it.y + (it.h - size) / 2}" width="${size}" height="${size}">
          <ha-icon xmlns="http://www.w3.org/1999/xhtml" icon="mdi:qrcode" style="--mdc-icon-size:${size}px;color:#000000"></ha-icon>
        </foreignObject>`;
    } else if (it.level !== undefined) {
      // A slider: the track, and the part up to the value (from the bottom, or from the left)
      const v = Math.max(0, Math.min(100, Number(it.level) || 0)) / 100;
      const part = it.vertical
        ? `<rect x="${it.x}" y="${it.y + it.h * (1 - v)}" width="${it.w}" height="${it.h * v}" rx="6" fill="${esc(it.color)}" />`
        : `<rect x="${it.x}" y="${it.y}" width="${it.w * v}" height="${it.h}" rx="4" fill="${esc(it.color)}" />`;
      content = `<rect x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" rx="${it.vertical ? 6 : 4}" fill="#3a3a3a" />${part}`;
    } else if (it.fill) {
      content = `<rect x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" rx="1" fill="${esc(it.fill)}" />`;
    } else if (it.picture) {
      content = `<image href="${esc(it.picture)}" x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" />`;
    } else if (it.layers) {
      // A weather icon: one shape on top of the other, in a box of 24 x 24
      const part = (l) => `<path d="${esc(l.path)}" fill="${esc(l.color)}" transform="translate(${l.at[0]} ${l.at[1]}) scale(${l.at[2]})" />`;
      content = `<svg x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" viewBox="0 0 24 24">${it.layers.map(part).join("")}</svg>`;
    } else if (it.icon) {
      const size = Math.min(it.w, it.h, Math.max(it.size || 24, 20));
      const x = it.align === "left" ? it.x : it.align === "right" ? it.x + it.w - size : it.x + (it.w - size) / 2;
      content = `<foreignObject x="${x}" y="${it.y + (it.h - size) / 2}" width="${size}" height="${size}">
          <ha-icon xmlns="http://www.w3.org/1999/xhtml" icon="${esc(it.icon)}" style="--mdc-icon-size:${size}px;color:${esc(it.color)}"></ha-icon>
        </foreignObject>`;
    } else if (it.text !== undefined) {
      const anchor = it.align === "left" ? "start" : it.align === "right" ? "end" : "middle";
      const x = it.align === "left" ? it.x + 2 : it.align === "right" ? it.x + it.w - 2 : it.x + it.w / 2;
      const size = Math.min(it.size || 24, it.h) * 0.8;
      content = `<text x="${x}" y="${it.y + it.h / 2}" font-size="${size}"${it.bold ? ' font-weight="600"' : ""} fill="${esc(it.color)}" text-anchor="${anchor}"
          dominant-baseline="central" textLength="${it.w - 4}" lengthAdjust="spacingAndGlyphs" data-max="${it.w - 4}">${esc(String(it.text))}</text>`;
    }
    return `<g${card}>${box}${content}${it.card || live ? `<rect x="${it.x}" y="${it.y}" width="${it.w}" height="${it.h}" fill="transparent" />` : ""}</g>`;
  });
  const svg = `<svg class="pv-screen" viewBox="0 0 ${r.width} ${r.height}" xmlns="http://www.w3.org/2000/svg" font-family="${r.font ? `${esc(r.font)}, ` : ""}Sarasa Gothic, Noto Sans, Roboto, sans-serif">
      <rect width="${r.width}" height="${r.height}" fill="${esc(r.background)}" />${
        r.background_picture ? `<image href="${esc(r.background_picture)}" width="${r.width}" height="${r.height}" />` : ""
      }${parts.join("")}${over}</svg>`;
  // The screen in the panel's housing, black or white as the user chose; the two hardware buttons below it.
  const housing = r.housing === "white" ? "white" : "black";
  return `<div class="pv-housing pv-housing-${housing}">${svg}<div class="pv-keys">${keys}</div></div>`;
};

/** Only shrink texts that are too wide; SVG textLength would also stretch short ones. */
const fitTexts = (root) => {
  for (const el of root.querySelectorAll(".pv-screen text")) {
    el.removeAttribute("textLength");
    try {
      const max = Number(el.closest("svg") && el.getAttribute("data-max"));
      if (max && el.getComputedTextLength() > max) el.setAttribute("textLength", max);
    } catch (_err) {
      // not rendered yet
    }
  }
};

class NSPanelEasyPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._panels = null;
    this._tab = "overview";
    this._search = "";
    this._open = new Set();
    this._groupBy = localStorage.getItem("nspanel_easy.group_by") === "floor" ? "floor" : "profile";
    this._selected = new Set();
    this._busy = false;
    this._results = {};
    this._unsub = null;
    this._built = false;
    this._page = null;
    this._view = null;
    this._editor = null;
    this._creating = false;
    this._tpl = { name: "", template: "", area: "", info: null };
    this._applying = false;
    this._profiles = null;
    this._import = null;
    this._unused = null; // the profiles without a panel, while that card is open (ADR 0052)
    this._builds = {};
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (this._menu) {
      this._menu.hass = hass;
    }
    if (this._editor) this._editor.hass = hass;
    if (first) {
      this._build();
      this._subscribe();
      this._loadBuilds();
    }
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    if (this._menu) {
      this._menu.narrow = narrow;
      this._menu.style.display = narrow ? "" : "none";
    }
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    if (this._hass && !this._unsub) this._subscribe();
    this._timer = setInterval(() => this._renderBody(), 60000);
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    clearInterval(this._liveTimer);
    if (this._unsub) {
      this._unsub.then((unsub) => unsub()).catch(() => {});
      this._unsub = null;
    }
  }

  // ----- texts ----------------------------------------------------------

  _t(key, vars = {}) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").startsWith("nl") ? "nl" : "en";
    let text = TEXTS[lang][key] ?? TEXTS.en[key] ?? key;
    for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, v);
    return text;
  }

  _count(key, n) {
    return this._t(n === 1 && TEXTS.en[`${key}_one`] ? `${key}_one` : key, { n });
  }

  _ago(iso) {
    if (!iso) return this._t("never");
    const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    if (minutes < 1) return this._t("just_now");
    if (minutes < 60) return this._t("minutes_ago", { n: minutes });
    if (minutes < 60 * 24) return this._t("hours_ago", { n: Math.round(minutes / 60) });
    return this._t("days_ago", { n: Math.round(minutes / 1440) });
  }

  // ----- data -----------------------------------------------------------

  _subscribe() {
    if (!this._hass?.connection || this._unsub) return;
    this._unsub = this._hass.connection.subscribeMessage(
      (msg) => {
        this._panels = msg.panels;
        this._release = msg.release || this._release;
        if (msg.version && msg.version !== VERSION) this._outdated(msg.version);
        const ids = new Set(this._panels.map((p) => p.entry_id));
        for (const id of [...this._selected]) if (!ids.has(id)) this._selected.delete(id);
        if (this._view) this._editor.panelsChanged();
        else this._render();
      },
      { type: "nspanel_easy/subscribe" },
    );
  }

  /** After an update an open page still runs the old code: load it again, once, and not over work that is not saved. */
  _outdated(version) {
    if (!this._hmi && !this._creating && !this._editor?.dirty && sessionStorage.getItem("nspanel_easy.reloaded") !== version) {
      sessionStorage.setItem("nspanel_easy.reloaded", version);
      location.reload();
    } else this.shadowRoot.getElementById("outdated").style.display = "";
  }

  // ----- firmware builds ------------------------------------------------

  async _loadBuilds() {
    clearTimeout(this._buildTimer);
    try {
      this._builds = (await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/builds" })) || {};
    } catch (_err) {
      this._builds = this._builds || {};
    }
    if (!this._view) this._renderBody();
    this._editor?.buildsChanged?.();
    if (Object.values(this._builds).some((b) => b.active)) this._buildTimer = setTimeout(() => this._loadBuilds(), 1500);
  }

  async _startBuild(entryIds) {
    if (!entryIds.length) return;
    try {
      const { results } = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/panel/build/start", entry_ids: entryIds });
      const started = Object.values(results).filter((r) => r === "started").length;
      const failed = Object.entries(results).filter(([, r]) => r !== "started");
      this._toast(
        failed.length
          ? this._t("build_some_failed", { ok: started, n: entryIds.length, error: this._t(`build_err_${failed[0][1]}`) })
          : this._t("build_started", { n: started }),
      );
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._loadBuilds();
  }

  /** Upload the display file (custom firmware only) to the chosen panels. */
  async _uploadDisplay(entryIds) {
    if (!entryIds.length) return;
    try {
      const { results, release } = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/panel/display/upload", entry_ids: entryIds });
      this._results = results;
      const count = (result) => Object.values(results).filter((r) => r === result).length;
      const lines = [this._t("display_started", { ok: count("started"), n: entryIds.length })];
      for (const [result, key] of [["firmware_mismatch", "display_mismatch"], ["download_failed", "display_download"]]) {
        if (count(result)) lines.push(this._t(key, { n: count(result), tag: release }));
      }
      this._toast(lines.join(" "));
      this._renderBody();
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  async _checkRelease() {
    this._releaseBusy = true;
    this._renderBody();
    try {
      this._release = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/release/check" });
      const behind = (this._panels || []).filter((p) => p.update_available).length;
      this._toast(this._release.error ? this._t("release_failed", { error: this._release.error }) : this._t("release_checked", { tag: this._release.tag || "-", n: behind }));
    } catch (err) {
      this._toast(this._t("release_failed", { error: err?.message || err?.code || err }));
    }
    this._releaseBusy = false;
    this._renderBody();
  }

  async _cancelBuild(entryId) {
    try {
      await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/panel/build/cancel", entry_id: entryId });
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._loadBuilds();
  }

  /** Progress of a build: phase, percentage and a bar (moving while the tools give no percentage yet). */
  _buildBar(b, small = false) {
    if (!b) return "";
    const pct = b.progress;
    const label = `${this._t(`build_${b.phase}`)}${b.active && pct != null ? ` \u00b7 ${pct}%` : ""}`;
    const tone = b.phase === "done" ? "ok" : b.phase === "failed" || b.phase === "cancelled" ? "bad" : b.phase === "deferred" ? "warn" : "";
    const width = b.active ? (pct == null ? 100 : pct) : b.phase === "done" ? 100 : pct || 0;
    return `<div class="build ${small ? "small" : ""} ${tone}">
        <div class="build-label">${esc(label)}${b.error && !b.active ? ` <span class="build-err">${esc(b.error)}</span>` : ""}</div>
        <div class="bar ${b.active && pct == null ? "indet" : ""}"><span style="width:${width}%"></span></div>
      </div>`;
  }

  async _resync(entryIds) {
    if (!entryIds.length || this._busy) return;
    this._busy = true;
    this._renderBody();
    try {
      const { results } = await this._hass.connection.sendMessagePromise({
        type: "nspanel_easy/panel/resync",
        entry_ids: entryIds,
      });
      this._results = results;
      const ok = Object.values(results).filter((r) => r === "ok").length;
      this._toast(this._t("resync_done", { ok, n: entryIds.length }));
    } catch (err) {
      this._toast(this._t("resync_failed", { error: err?.message || err?.code || err }));
    } finally {
      this._busy = false;
      this._renderBody();
    }
  }

  /** Ask what the chosen area holds and what the template would fill; an area picks a fitting room type. */
  async _previewTemplate() {
    const { template, area } = this._tpl;
    if (!template && !area) {
      this._tpl.info = null;
      this._renderBody();
      return;
    }
    try {
      const info = await this._hass.connection.sendMessagePromise({
        type: "nspanel_easy/templates/preview",
        template: template || null,
        area_id: area || null,
      });
      if (!template && info.suggested) this._tpl.template = info.suggested;
      this._tpl.info = info;
    } catch (err) {
      this._tpl.info = null;
    }
    this._renderBody();
  }

  _renderTemplateInfo() {
    const info = this._tpl.info;
    if (!info || !this._tpl.area) return "";
    const devices = info.devices.length
      ? this._t("template_devices", { n: info.devices.length, list: info.devices.join(", ") })
      : this._t("template_no_devices");
    const fills = [
      info.buttons ? this._t(info.pages === 1 ? "template_buttons_one" : "template_buttons", { n: info.buttons, pages: info.pages }) : null,
      info.chips ? this._t(info.chips === 1 ? "template_chip" : "template_chips", { n: info.chips }) : null,
      info.climate ? this._t("template_climate") : null,
      info.temperature ? this._t("template_temperature") : null,
      info.wake_up ? this._t("template_wake") : null,
    ].filter(Boolean);
    const suggested = info.suggested && info.suggested === this._tpl.template ? ` ${this._t("template_suggested")}` : "";
    return `<div class="tplinfo"><ha-icon icon="mdi:home-search-outline"></ha-icon><span>${esc(devices)}<br />${esc(
      fills.length ? this._t("template_fills", { list: fills.join(", ") }) : this._t("template_nothing")
    )}${esc(suggested)}</span></div>`;
  }

  async _createProfile() {
    const root = this.shadowRoot;
    const template = this._tpl.template;
    const areaId = this._tpl.area;
    let name = root.getElementById("newname")?.value.trim();
    if (!name && template) {
      // A template without a name: call it after the area, else after the room type.
      name = (areaId && this._hass?.areas?.[areaId]?.name) || this._t(`template_${template}`);
    }
    if (!name) return;
    const msg = { type: "nspanel_easy/profiles/create", name: name.slice(0, 64) };
    if (template) {
      msg.template = template;
      if (areaId) msg.area_id = areaId;
    }
    try {
      const { profile_id } = await this._hass.connection.sendMessagePromise(msg);
      this._creating = false;
      this._openView("profile", profile_id);
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  // ----- live view of a panel --------------------------------------------

  /** Show what a panel shows right now, refreshed every two seconds while open. */
  _openLive(entryId) {
    const panel = (this._panels || []).find((p) => p.entry_id === entryId);
    if (!panel) return;
    this._live = { entryId, name: panel.name, deviceId: panel.device_id, data: null, error: null, page: null, note: "" };
    clearInterval(this._liveTimer);
    this._liveTimer = setInterval(() => this._loadLive(), 2000);
    this._renderLive();
    this._loadLive();
  }

  _closeLive() {
    clearInterval(this._liveTimer);
    this._liveTimer = null;
    this._live = null;
    this._renderLive();
  }

  async _loadLive() {
    const live = this._live;
    if (!live || !this._hass) return;
    try {
      const msg = { type: "nspanel_easy/panel/live", entry_id: live.entryId };
      if (live.page) msg.page = live.page;
      const data = await this._hass.connection.sendMessagePromise(msg);
      if (this._live !== live) return;
      live.data = data;
      live.error = null;
    } catch (err) {
      if (this._live !== live) return;
      live.error = err?.message || err?.code || String(err);
    }
    this._renderLive();
  }

  /** Swipe on the drawn screen: another page in the window; the real panel stays on its page. */
  _liveSwipe(step) {
    const live = this._live;
    if (!live?.data?.online) return;
    const current = live.page || live.data.render?.page || live.data.page || "home";
    live.page = pullTarget(current, false, live.data.pull, live.from) || swipeTarget(current, step, live.data.pages, live.data.pull);
    live.note = "";
    this._loadLive();
  }

  /** Swipe up or down on the drawn screen: the climate page. */
  _livePull(down) {
    const live = this._live;
    if (!live?.data?.online) return;
    const current = live.page || live.data.render?.page || live.data.page || "home";
    const page = pullTarget(current, down, live.data.pull, live.from);
    if (!page) return;
    live.from = current;
    live.page = page;
    live.note = "";
    this._loadLive();
  }

  /** A tap on the drawn screen does what the same tap on the panel does. */
  async _liveTap(name, entity, hold) {
    const live = this._live;
    const page = live?.data?.render?.page;
    if (!live || !page) return;
    let result = { kind: "none" };
    if (name) {
      try {
        result = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/panel/tap", entry_id: live.entryId, page, name, hold });
      } catch (err) {
        result = { kind: "failed", error: err?.message || err?.code || String(err) };
      }
    }
    if (this._live !== live) return;
    if (result.kind === "page") {
      live.page = result.page;
    } else if (result.kind === "more_info" || (result.kind === "none" && entity)) {
      this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: result.entity || entity }, bubbles: true, composed: true }));
    }
    live.note = result.kind === "done" || result.kind === "actions" || result.kind === "failed" || result.kind === "unavailable"
      ? this._t(`live_tap_${result.kind}`, { entity: this._name(result.entity || ""), error: result.error || "" })
      : "";
    this._loadLive();
    setTimeout(() => this._live === live && this._loadLive(), 800);
  }

  _name(entityId) {
    return this._hass?.states?.[entityId]?.attributes?.friendly_name || entityId;
  }

  _pageName(page) {
    const n = Number(page.slice(-2));
    if (page === "home") return this._t("live_p_home");
    if (page.startsWith("homebuttons")) return this._t("live_p_homebuttons");
    if (page.startsWith("buttonpage")) return this._t("live_p_buttons", { n: Number(page.slice(10, 12)) }) + (page.endsWith("-2") ? " (7-8)" : "");
    if (page.startsWith("entitypage")) return this._t("live_p_entities", { n });
    if (page === "weather") return this._t("live_p_weather_page");
    if (page.startsWith("weather")) return this._t("live_p_weather", { n });
    if (page.startsWith("wakeups")) return this._t("live_p_wakeups");
    if (["utilities", "qrcode", "screensaver", "climate", "media", "light", "cover", "fan", "switch", "media_player", "alarm", "boot", "notification", "details", "graph", "timer", "stopwatch", "wakeup", "wakeup_opt", "settings", "countdown", "thermostat", "diagnostics"].includes(page)) {
      return this._t(`live_p_${page}`);
    }
    return page;
  }

  _renderLive() {
    const host = this.shadowRoot?.getElementById("live");
    if (!host) return;
    const live = this._live;
    host.classList.toggle("hidden", !live);
    if (!live) {
      host.innerHTML = "";
      return;
    }
    const d = live.data;
    let screen = `<div class="pv-screen loading"></div>`;
    let note = "";
    if (live.error) {
      note = this._t("live_error", { error: live.error });
    } else if (d && !d.online) {
      screen = `<div class="pv-screen live-off"><ha-icon icon="mdi:lan-disconnect"></ha-icon></div>`;
      note = this._t("live_offline");
    } else if (d && !d.render) {
      screen = `<div class="pv-screen live-off"><ha-icon icon="mdi:monitor-off"></ha-icon></div>`;
      note = d.error === "layout"
        ? this._t("live_layout")
        : this._t(!live.page && d.page === "screensaver" ? "live_sleeping" : "live_unsupported", { page: this._pageName(live.page || d.page || "") });
    } else if (d) {
      screen = screenSvg(d.render, true);
      note = live.page
        ? this._t("live_browsing", { page: this._pageName(live.page), page_panel: d.page ? this._pageName(d.page) : "-" })
        : d.page
          ? this._t("live_page", { page: this._pageName(d.page) })
          : this._t("live_unknown");
    }
    host.innerHTML = `
      <div class="live-box">
        <div class="live-head">
          <b>${esc(this._t("live_title", { name: live.name }))}</b>
          <button class="icon" data-act="live-close" title="${esc(this._t("close"))}"><ha-icon icon="mdi:close"></ha-icon></button>
        </div>
        <div class="live-screen">${screen}</div>
        ${live.note ? `<p class="live-tap">${esc(live.note)}</p>` : ""}
        <p class="note">${esc(note)}</p>
        <p class="note">${esc(this._t("live_controls"))}</p>
        <p class="note">${esc(this._t("live_hint"))}</p>
        <div class="live-actions">
          ${live.page ? `<button class="link" data-act="live-follow"><ha-icon icon="mdi:target"></ha-icon> ${esc(this._t("live_follow"))}</button>` : ""}
          <button class="link" data-nav="/config/devices/device/${esc(live.deviceId)}"><ha-icon icon="mdi:devices"></ha-icon> ${esc(this._t("device"))}</button>
        </div>
      </div>`;
    fitTexts(host);
  }

  _toast(message) {
    this.dispatchEvent(new CustomEvent("hass-notification", { detail: { message }, bubbles: true, composed: true }));
  }

  _navigate(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _visible() {
    const query = this._search.trim().toLowerCase();
    return (this._panels || []).filter((p) => {
      if (this._tab === "attention" && !needsAttention(p)) return false;
      if (!query) return true;
      return [p.name, p.area, p.profile_name, p.firmware].some((v) => String(v ?? "").toLowerCase().includes(query));
    });
  }

  // ----- render ---------------------------------------------------------

  _build() {
    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <div class="head">
        <span class="menu"></span>
        <button class="icon back" id="back" title="${esc(this._t("back"))}"><ha-icon icon="mdi:arrow-left"></ha-icon></button>
        <h1 id="title">${esc(this._t("title"))}</h1>
        <span class="status" id="status"></span>
      </div>
      <div class="page">
        <p id="outdated" class="note warn" style="display:none">${esc(this._t("outdated"))} <button class="link">${esc(this._t("outdated_do"))}</button></p>
        <div id="main">
          <div class="tabs" id="tabs"></div>
          <input class="search" id="search" type="search" placeholder="${esc(this._t("search"))}" />
          <div id="body"><p class="empty">${esc(this._t("loading"))}</p></div>
        </div>
        <div id="view"></div>
      </div>
      <div id="live" class="live hidden" role="dialog" aria-modal="true"></div>`;
    this.shadowRoot.querySelector("#outdated button").addEventListener("click", () => location.reload());
    const menu = document.createElement("ha-menu-button");
    menu.hass = this._hass;
    menu.narrow = this._narrow;
    menu.style.display = this._narrow ? "" : "none";
    this.shadowRoot.querySelector(".menu").appendChild(menu);
    this._menu = menu;
    this.shadowRoot.getElementById("search").addEventListener("input", (ev) => {
      this._search = ev.target.value;
      this._renderBody();
    });
    this.shadowRoot.addEventListener("click", (ev) => this._onClick(ev));
    this.shadowRoot.addEventListener("change", (ev) => this._onChange(ev));
    // The drawn screen in "Now on the panel": tap, hold and swipe as on the panel.
    this.shadowRoot.addEventListener("pointerdown", (ev) => this._hmiPointerDown(ev));
    this.shadowRoot.addEventListener("pointermove", (ev) => this._hmiPointerMove(ev));
    this.shadowRoot.addEventListener("pointerup", () => this._hmiPointerUp());
    this.shadowRoot.addEventListener("pointerdown", (ev) => {
      const screen = ev.target.closest?.(".live-screen");
      this._livePress = screen ? { x: ev.clientX, y: ev.clientY, t: Date.now(), hit: ev.target.closest("[data-live]") } : null;
      if (screen) ev.preventDefault();
    });
    this.shadowRoot.addEventListener("pointerup", (ev) => {
      const press = this._livePress;
      this._livePress = null;
      if (!press) return;
      const dx = ev.clientX - press.x;
      const dy = ev.clientY - press.y;
      if (Math.abs(dx) >= SWIPE_MIN && Math.abs(dx) > Math.abs(dy)) {
        this._liveSwipe(dx < 0 ? 1 : -1);
        return;
      }
      if (Math.abs(dy) >= SWIPE_MIN) {
        this._livePull(dy > 0);
        return;
      }
      if (Math.abs(dx) > 10 || Math.abs(dy) > 10) return;
      const hit = press.hit;
      this._liveTap(hit?.dataset.live || "", hit?.dataset.liveEntity || "", Date.now() - press.t >= HOLD_MS);
    });
    this._built = true;
  }

  _panelById(entryId) {
    return (this._panels || []).find((p) => p.entry_id === entryId);
  }

  _openView(mode, id, tab) {
    if (this._editor?.dirty) {
      this._toast(this._t("unsaved_first"));
      return;
    }
    this._view = { mode, id };
    const host = this.shadowRoot.getElementById("view");
    host.innerHTML = "";
    this._editor = document.createElement("nspanel-easy-editor");
    this._editor.hass = this._hass;
    host.appendChild(this._editor);
    this._editor.setup(this, mode, id, tab);
    this._render();
    window.scrollTo(0, 0);
  }

  _closeView(force = false) {
    if (!force && this._editor?.dirty) {
      this._toast(this._t("unsaved_first"));
      return;
    }
    this._view = null;
    this._editor = null;
    this.shadowRoot.getElementById("view").innerHTML = "";
    this._render();
  }

  _renderHead() {
    if (!this._built) return;
    const view = Boolean(this._view);
    this.shadowRoot.getElementById("back").style.display = view ? "" : "none";
    this.shadowRoot.getElementById("main").style.display = view ? "none" : "";
    this.shadowRoot.getElementById("title").textContent = view ? this._editor.title() || this._t("title") : this._t("title");
    const panels = this._panels || [];
    const online = panels.filter((p) => p.available).length;
    this.shadowRoot.getElementById("status").textContent = view
      ? this._editor.dirty
        ? this._t("unsaved")
        : ""
      : panels.length
        ? `${this._count("panels", panels.length)} \u00b7 ${this._t("online", { n: online })}`
        : "";
  }

  _render() {
    if (!this._built) return;
    this._renderHead();
    if (this._view) return;
    const panels = this._panels || [];
    const attention = panels.filter(needsAttention).length;
    this.shadowRoot.getElementById("tabs").innerHTML = `
      <button class="tab ${this._tab === "overview" ? "active" : ""}" data-tab="overview">${esc(this._t("tab_overview"))}</button>
      <button class="tab ${this._tab === "attention" ? "active" : ""}" data-tab="attention">${esc(this._t("tab_attention"))}${
        attention ? ` <span class="badge">${attention}</span>` : ""
      }</button>
      <button class="tab ${this._tab === "diagnostics" ? "active" : ""}" data-tab="diagnostics">${esc(this._t("tab_diagnostics"))}</button>
      ${this._hass?.user?.is_admin ? `<button class="tab ${this._tab === "general" ? "active" : ""}" data-tab="general">${esc(this._t("tab_general"))}</button>` : ""}
      <span class="seg">
        <button class="${this._groupBy === "profile" ? "on" : ""}" data-groupby="profile">${esc(this._t("by_profile"))}</button>
        <button class="${this._groupBy === "floor" ? "on" : ""}" data-groupby="floor">${esc(this._t("by_floor"))}</button>
      </span>
      <span class="chip ${attention ? "warn" : "ok"}">${esc(attention ? this._count("attention", attention) : this._t("all_ok"))}</span>`;
    this._renderBody();
  }

  _renderBody() {
    if (!this._built || this._panels === null) return;
    const body = this.shadowRoot.getElementById("body");
    this.shadowRoot.getElementById("search").style.display = this._tab === "general" ? "none" : "";
    if (this._tab === "general") {
      body.innerHTML = this._renderGeneral();
      return;
    }
    if (!this._panels.length) {
      body.innerHTML = `<p class="empty">${esc(this._t("no_panels"))}</p>`;
      return;
    }
    const visible = this._visible();
    if (!visible.length) {
      body.innerHTML = `<p class="empty">${esc(this._t(this._search ? "no_match" : "no_attention"))}</p>`;
      return;
    }
    if (this._tab === "diagnostics") {
      body.innerHTML = this._renderDiagnostics(visible);
      return;
    }
    const admin = this._hass?.user?.is_admin;
    const byFloor = this._groupBy === "floor";
    const groups = new Map();
    for (const p of visible) {
      const key = byFloor ? `floor:${p.floor ?? ""}` : p.profile_id || "";
      if (!groups.has(key)) {
        groups.set(key, {
          name: byFloor ? p.floor || this._t("no_floor") : p.profile_name || this._t("no_profile"),
          // Floors by level (lowest first), "no floor" last; profiles by name.
          order: byFloor ? (p.floor ? (p.floor_level ?? 0) : Infinity) : 0,
          panels: [],
        });
      }
      groups.get(key).panels.push(p);
    }
    if (byFloor) {
      for (const g of groups.values()) {
        g.panels.sort((a, b) => (a.area || "\uffff").localeCompare(b.area || "\uffff") || a.name.localeCompare(b.name));
      }
    }
    const searching = Boolean(this._search.trim()) || this._tab === "attention";
    const selected = [...this._selected].filter((id) => visible.some((p) => p.entry_id === id));
    const create = this._creating
      ? `<span class="newprof"><input id="newname" type="text" maxlength="64" placeholder="${esc(this._t("new_profile_name"))}" value="${esc(this._tpl.name)}" />
           <select id="newtemplate" title="${esc(this._t("template"))}">
             <option value="">${esc(this._t("template_empty"))}</option>
             ${TEMPLATES.map((id) => `<option value="${id}" ${this._tpl.template === id ? "selected" : ""}>${esc(this._t(`template_${id}`))}</option>`).join("")}
           </select>
           <select id="newarea" title="${esc(this._t("template_area"))}">
             <option value="">${esc(this._t("template_no_area"))}</option>
             ${Object.values(this._hass?.areas || {})
               .sort((x, y) => String(x.name).localeCompare(String(y.name)))
               .map((ar) => `<option value="${esc(ar.area_id)}" ${this._tpl.area === ar.area_id ? "selected" : ""}>${esc(ar.name)}</option>`)
               .join("")}
           </select>
           <button class="link" data-act="create-profile">${esc(this._t("create"))}</button>
           <button class="link" data-act="new-profile">${esc(this._t("cancel"))}</button></span>`
      : `<button class="link" data-act="new-profile"><ha-icon icon="mdi:plus"></ha-icon>${esc(this._t("new_profile"))}</button>`;
    const apply =
      this._applying && selected.length
        ? `<div class="applybar">
            <span>${esc(this._count("apply_to", selected.length))}</span>
            <select id="applyprofile">${(this._profiles || [])
              .map((pr) => `<option value="${esc(pr.profile_id)}">${esc(pr.name)}</option>`)
              .join("")}</select>
            <label><input type="checkbox" id="applyclear" /> ${esc(this._t("clear_overrides"))}</label>
            <span class="grow"></span>
            <button class="link" data-act="apply-cancel">${esc(this._t("cancel"))}</button>
            <button class="primary" data-act="apply-profile" ${this._profiles?.length && !this._busy ? "" : "disabled"}>${esc(this._t("apply"))}</button>
          </div>`
        : "";
    const bulk = admin
      ? `<div class="bulk">
          <button class="link" data-act="select-all">${esc(this._t(selected.length === visible.length ? "select_none" : "select_all"))}</button>
          ${create}
          <span class="grow"></span>
          <button class="primary ghost" data-act="apply-open" ${selected.length && !this._busy ? "" : "disabled"}>
            <ha-icon icon="mdi:file-replace-outline"></ha-icon>${esc(selected.length ? this._t("apply_profile_n", { n: selected.length }) : this._t("apply_profile"))}
          </button>
          <button class="primary ghost" data-act="build-selected" ${selected.length && !this._busy ? "" : "disabled"} title="${esc(this._t("build_hint"))}">
            <ha-icon icon="mdi:chip"></ha-icon>${esc(selected.length ? this._t("build_n", { n: selected.length }) : this._t("build"))}
          </button>
          <button class="primary ghost" data-act="display-selected" ${selected.length && !this._busy ? "" : "disabled"} title="${esc(this._t("display_hint"))}">
            <ha-icon icon="mdi:monitor-arrow-down"></ha-icon>${esc(selected.length ? this._t("display_n", { n: selected.length }) : this._t("display"))}
          </button>
          <button class="primary" data-act="resync-selected" ${selected.length && !this._busy ? "" : "disabled"}>
            <ha-icon icon="mdi:sync"></ha-icon>${esc(selected.length ? this._t("resync_n", { n: selected.length }) : this._t("resync"))}
          </button>
        </div>${apply}${this._creating ? this._renderTemplateInfo() : ""}`
      : "";
    body.innerHTML =
      bulk +
      [...groups.entries()]
        .sort((a, b) => a[1].order - b[1].order || a[1].name.localeCompare(b[1].name))
        .map(([key, group]) => this._renderGroup(key, group, searching || this._open.has(key), admin))
        .join("");
  }

  _renderDiagnostics(visible) {
    const rows = [...visible]
      .sort((a, b) => b.errors - a.errors || Number(needsAttention(b)) - Number(needsAttention(a)) || a.name.localeCompare(b.name))
      .map((p) => {
        const dot = !p.loaded ? "off" : p.available ? "ok" : "warn";
        const compatOk = ["compatible", "unknown"].includes(p.compatibility);
        return `
          <tr data-open-diag="${esc(p.entry_id)}">
            <td><span class="dot ${dot}"></span> ${esc(p.name)}</td>
            <td>${esc(p.firmware ? p.firmware.split(" ")[0] : "-")}</td>
            <td>${esc(p.api_version || "-")}</td>
            <td><span class="chip ${compatOk ? "ok" : "bad"}">${esc(this._t(`compat_${p.compatibility}`))}</span></td>
            <td>${esc(p.last_event ? this._ago(p.last_event) : this._t("never"))}</td>
            <td>${esc(this._ago(p.last_settings_sent))}</td>
            <td class="${p.errors ? "bad" : ""}">${p.errors}</td>
          </tr>`;
      })
      .join("");
    const head = ["d_panel", "firmware", "d_api", "panel_compat", "d_last_event", "last_sent", "d_errors"];
    return `
      <div class="grp open"><div class="tablewrap"><table class="diag">
        <thead><tr>${head.map((k) => `<th>${esc(this._t(k))}</th>`).join("")}</tr></thead>
        <tbody>${rows}</tbody>
      </table></div></div>
      <p class="note">${esc(this._t("d_hint"))}</p>`;
  }

  async _openApply() {
    this._applying = true;
    try {
      const { profiles } = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/profiles" });
      this._profiles = profiles;
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
      this._applying = false;
    }
    this._renderBody();
  }

  async _applyProfile() {
    const entryIds = this._visible().map((p) => p.entry_id).filter((id) => this._selected.has(id));
    const profileId = this.shadowRoot.getElementById("applyprofile")?.value;
    if (!entryIds.length || !profileId || this._busy) return;
    this._busy = true;
    try {
      const { results } = await this._hass.connection.sendMessagePromise({
        type: "nspanel_easy/panel/set_profile",
        entry_ids: entryIds,
        profile_id: profileId,
        clear_overrides: Boolean(this.shadowRoot.getElementById("applyclear")?.checked),
      });
      const ok = Object.values(results).filter((r) => r === "ok").length;
      this._toast(this._t("applied", { ok, n: entryIds.length }));
      this._applying = false;
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    } finally {
      this._busy = false;
      this._renderBody();
    }
  }

  _renderGeneral() {
    if (!this._page) {
      this._loadPage();
      return `<p class="empty">${esc(this._t("loading"))}</p>`;
    }
    return `
      <div class="grp open">
        <div class="grp-head">
          <span class="tile plain"><ha-icon icon="mdi:information-outline"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">NSPanel Control</span>
            <span class="grp-sum">${esc(this._t("version", { v: VERSION }))}</span></span>
        </div>
      </div>
      <div class="grp open">
        <div class="grp-head">
          <span class="tile plain"><ha-icon icon="mdi:shield-account"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("admin_only"))}</span>
            <span class="grp-sum">${esc(this._t("admin_only_hint"))}</span></span>
          <input type="checkbox" class="switch" data-setting="admin_only" ${this._page.admin_only ? "checked" : ""} />
        </div>
      </div>
      ${this._renderRoomControl()}
      ${this._renderRelease()}
      ${this._renderImport()}
      ${this._renderUnused()}
      ${this._renderHmiEditor()}
      ${this._renderBackup()}`;
  }

  /** The general choice of RoomControl's parts, for every panel with the custom firmware (ADR 0037). */
  _renderRoomControl() {
    const chosen = this._page.custom_roomcontrol || [];
    return `
      <div class="grp open">
        <div class="grp-head">
          <span class="tile plain"><ha-icon icon="mdi:home-automation"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("rc_title"))}</span>
            <span class="grp-sum">${esc(this._t("rc_hint"))}</span></span>
        </div>
        <div class="grp-body pinfo">
          ${ROOMCONTROL_PARTS.map((part) => `<label class="opt"><input type="checkbox" data-rcpart="${part}" ${chosen.includes(part) ? "checked" : ""} ${this._hass?.user?.is_admin ? "" : "disabled"} /> ${esc(this._t(`o_rc_${part}`))}</label>`).join("")}
        </div>
      </div>`;
  }

  _renderBackup() {
    return `
      <div class="grp open">
        <div class="grp-head">
          <span class="tile plain"><ha-icon icon="mdi:backup-restore"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("bk_title"))}</span>
            <span class="grp-sum">${esc(this._t("bk_summary"))}</span></span>
        </div>
        <div class="grp-body pinfo">
          <div class="actions">
            <button class="primary ghost" data-act="bk-download" ${this._busy ? "disabled" : ""}><ha-icon icon="mdi:download"></ha-icon>${esc(this._t("bk_download"))}</button>
            <label class="primary ghost filebtn ${this._busy ? "disabled" : ""}"><ha-icon icon="mdi:upload"></ha-icon>${esc(this._t("bk_restore"))}
              <input type="file" id="bk-file" accept=".json,application/json" hidden /></label>
            <label class="opt"><input type="checkbox" id="bk-replace" ${this._bkReplace ? "checked" : ""} /> ${esc(this._t("bk_replace"))}</label>
          </div>
          <p class="note">${esc(this._t("bk_restore_hint"))}</p>
          <div class="actions">
            <button class="primary ghost" data-act="bk-blueprint" ${this._busy ? "disabled" : ""}><ha-icon icon="mdi:file-export-outline"></ha-icon>${esc(this._t("bk_blueprint"))}</button>
          </div>
          <p class="note">${esc(this._t("bk_blueprint_hint"))}</p>
        </div>
      </div>`;
  }

  _saveFile(name, text, type) {
    const url = URL.createObjectURL(new Blob([text], { type }));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    this.shadowRoot.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  _stamp() {
    return new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "");
  }

  async _backupDownload() {
    try {
      const data = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/backup" });
      this._saveFile(`nspanel_easy_backup_${this._stamp()}.json`, JSON.stringify(data, null, 2), "application/json");
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  async _backupRestore(file) {
    let data;
    try {
      data = JSON.parse(await file.text());
    } catch (err) {
      this._toast(this._t("bk_bad_file"));
      return;
    }
    this._busy = true;
    this._renderBody();
    try {
      const result = await this._hass.connection.sendMessagePromise({
        type: "nspanel_easy/backup/restore",
        backup: data,
        replace: Boolean(this._bkReplace),
      });
      this._toast(this._t("bk_restored", { p: result.profiles, n: result.panels.length }));
    } catch (err) {
      this._toast(err?.code === "invalid_backup" ? this._t("bk_bad_file") : this._t("save_failed", { error: err?.message || err?.code || err }));
    } finally {
      this._busy = false;
      this._renderBody();
    }
  }

  async _blueprintExport() {
    const selected = [...this._selected];
    const msg = { type: "nspanel_easy/export/blueprint" };
    if (selected.length) msg.entry_ids = selected;
    try {
      const result = await this._hass.connection.sendMessagePromise(msg);
      if (!result.count) {
        this._toast(this._t("bk_blueprint_none"));
        return;
      }
      this._saveFile(`nspanel_easy_automations_${this._stamp()}.yaml`, result.yaml, "text/yaml");
      this._toast(this._t("bk_blueprint_done", { n: result.count, path: result.path }));
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  _renderRelease() {
    const r = this._release || {};
    const behind = (this._panels || []).filter((p) => p.update_available);
    const summary = r.tag
      ? this._t("release_summary", { tag: r.tag, when: r.checked ? this._ago(r.checked) : "-", n: behind.length })
      : this._t(r.error ? "release_failed" : "release_unknown", { error: r.error || "" });
    return `
      <div class="grp open">
        <div class="grp-head">
          <span class="tile plain"><ha-icon icon="mdi:tag-arrow-up-outline"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("release_title"))}</span>
            <span class="grp-sum">${esc(summary)}${r.url ? ` \u00b7 <a href="${esc(r.url)}" target="_blank" rel="noreferrer">${esc(this._t("release_notes"))}</a>` : ""}</span></span>
          <button class="primary ghost" data-act="release-check" ${this._releaseBusy ? "disabled" : ""}>${esc(this._t("release_check"))}</button>
        </div>
      </div>`;
  }

  _renderImport() {
    const imp = this._import;
    let body = "";
    if (imp?.loading) body = `<p class="note">${esc(this._t("loading"))}</p>`;
    else if (imp?.list && !imp.list.length) body = `<p class="note">${esc(this._t("imp_none"))}</p>`;
    else if (imp?.list) {
      const rows = imp.list
        .map((a) => {
          const meta = [
            a.panel || this._t("imp_no_panel"),
            this._t("imp_counts", { v: a.summary.values, c: a.summary.chips, b: a.summary.buttons }),
            a.enabled ? null : this._t("imp_off"),
            a.profile ? this._t("imp_taken", { name: a.profile }) : null,
          ]
            .filter(Boolean)
            .join(" \u00b7 ");
          return `<div class="row imp">
            <input type="checkbox" data-imp="${esc(a.automation_id)}" ${imp.selected.has(a.automation_id) ? "checked" : ""} />
            <span class="row-text"><span class="row-title">${esc(a.name)}</span><span class="row-meta">${esc(meta)}</span>
              ${
                a.not_taken?.length
                  ? `<details class="row-meta"><summary>${esc(this._count("imp_not_taken", a.not_taken.length))}</summary>
                      <code>${a.not_taken.map(esc).join(", ")}</code></details>`
                  : ""
              }</span>
          </div>`;
        })
        .join("");
      body = `${rows}
        <label class="opt"><input type="checkbox" id="imp-assign" ${imp.assign ? "checked" : ""} /> ${esc(this._t("imp_assign"))}</label>
        <label class="opt"><input type="checkbox" id="imp-disable" ${imp.disable ? "checked" : ""} /> ${esc(this._t("imp_disable"))}</label>
        <p class="note">${esc(this._t("imp_rest"))}</p>
        <div class="actions"><button class="primary" data-act="imp-apply" ${imp.selected.size && !this._busy ? "" : "disabled"}>${esc(this._t("imp_go", { n: imp.selected.size }))}</button></div>`;
    }
    const open = Boolean(imp);
    return `
      <div class="grp ${open ? "open" : ""}">
        <button class="grp-head" data-act="imp-toggle">
          <span class="tile plain"><ha-icon icon="mdi:file-import-outline"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("imp_title"))}</span>
            <span class="grp-sum">${esc(this._t("imp_hint"))}</span></span>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${open && body ? `<div class="grp-body pinfo">${body}</div>` : ""}
      </div>`;
  }

  /** Profiles no panel uses: ticked when another profile that stays has the same settings (ADR 0052). */
  _renderUnused() {
    const un = this._unused;
    let body = "";
    if (un && !un.list) body = `<p class="note">${esc(this._t("loading"))}</p>`;
    else if (un && !un.list.length) body = `<p class="note">${esc(this._t("un_none"))}</p>`;
    else if (un) {
      const rows = un.list
        .map((p) => `<div class="row imp">
            <input type="checkbox" data-unused="${esc(p.profile_id)}" aria-label="${esc(p.name)}" ${un.selected.has(p.profile_id) ? "checked" : ""} ${this._busy ? "disabled" : ""} />
            <span class="row-text"><span class="row-title">${esc(p.name)}</span><span class="row-meta">${esc(this._unusedWhy(p))}</span></span>
          </div>`)
        .join("");
      const n = un.selected.size;
      body = `<p class="note">${esc(this._t("un_note"))}</p>
        ${rows}
        ${un.confirm
          ? `<div class="confirm"><b>${esc(this._count("un_confirm", n))}</b><p>${esc(this._t("un_undo"))}</p>
              <div class="actions">
                <button class="link" data-act="un-cancel">${esc(this._t("cancel"))}</button>
                <button class="primary danger" data-act="un-delete" ${this._busy ? "disabled" : ""}>${esc(this._t("delete"))}</button>
              </div></div>`
          : `<div class="actions">
              <button class="primary ghost" data-act="bk-download"><ha-icon icon="mdi:download"></ha-icon>${esc(this._t("bk_download"))}</button>
              <button class="primary danger" data-act="un-ask" ${n ? "" : "disabled"}>${esc(this._t("un_go", { n }))}</button>
            </div>`}`;
    }
    return `
      <div class="grp ${un ? "open" : ""}">
        <button class="grp-head" data-act="un-toggle">
          <span class="tile plain"><ha-icon icon="mdi:broom"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("un_title"))}</span>
            <span class="grp-sum">${esc(this._t("un_hint"))}</span></span>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${body ? `<div class="grp-body pinfo">${body}</div>` : ""}
      </div>`;
  }

  _unusedWhy(p) {
    const other = p.same_as || p.like;
    const panels = (this._panels || []).filter((x) => other && x.profile_id === other).map((x) => x.name).join(", ");
    const known = this._unused.names[other];
    const name = panels ? this._t("un_used", { name: known, panels }) : known;
    const rooms = p.areas.map((id) => this._hass.areas?.[id]?.name || id).join(", ");
    const cards = cardsOf(p.differs).map((c) => partTitle(this, c));
    let why = this._t("un_only");
    if (p.same_as) why = this._t("un_same", { name });
    else if (p.differs.length) why = this._t("un_differs", { name, cards: cards.join(", ") || this._t("un_other") });
    else if (other) why = this._t("un_inputs", { name });
    return rooms ? `${this._t("un_rooms", { rooms })} \u00b7 ${why}` : why;
  }

  async _loadUnused() {
    this._unused = { list: null, selected: new Set(), names: {}, confirm: false };
    this._renderBody();
    try {
      const [{ profiles }, all] = await Promise.all([
        this._hass.connection.sendMessagePromise({ type: "nspanel_easy/profiles/unused" }),
        this._hass.connection.sendMessagePromise({ type: "nspanel_easy/profiles" }),
      ]);
      this._unused = {
        list: profiles,
        selected: new Set(profiles.filter((p) => p.same_as).map((p) => p.profile_id)),
        names: Object.fromEntries(all.profiles.map((p) => [p.profile_id, p.name])),
        confirm: false,
      };
    } catch (err) {
      this._unused = null;
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._renderBody();
  }

  async _deleteUnused() {
    if (this._busy) return;
    this._busy = true;
    this._renderBody();
    let deleted = 0;
    let kept = 0;
    let failed = "";
    for (const profile_id of this._unused.selected) {
      try {
        // Without "move_to" Home Assistant refuses a profile that a panel uses by now
        await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/profiles/delete", profile_id });
        deleted += 1;
      } catch (err) {
        if (err?.code === "in_use") kept += 1;
        else failed = this._t("save_failed", { error: err?.message || err?.code || err });
      }
    }
    this._busy = false;
    this._toast([this._count("un_done", deleted), kept && this._t("un_kept", { n: kept }), failed].filter(Boolean).join(" "));
    await this._loadUnused();
  }

  // The HMI editor for the custom firmware (ADR 0029): move, resize and pick fonts on a 480 x 320 canvas.
  _renderHmiEditor() {
    const hmi = this._hmi;
    let body = "";
    if (hmi?.loading) body = `<p class="note">${esc(this._t("loading"))}</p>`;
    else if (hmi?.error) body = `<p class="note">${esc(this._t("hmi_failed", { error: hmi.error }))}</p>`;
    else if (hmi?.layout) {
      const layout = hmi.layout;
      const page = layout.pages.find((p) => p.name === hmi.page) || layout.pages[0];
      const usable = layout.screen.usable_w;
      const boxes = page.components
        .filter((c) => c.w && c.h)
        .map((c) => {
          const b = this._hmiBox(page.name, c);
          const key = `${page.name}.${c.name}`;
          const cls = ["hmi-box", c.touch ? "touch" : "", key === hmi.sel ? "sel" : "", hmi.overrides[key] ? "changed" : ""].join(" ");
          return `<div class="${cls}" data-hmi="${esc(key)}" title="${esc(c.name)}" style="left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px">
            <span>${esc(c.name)}</span>${key === hmi.sel ? `<i class="hmi-grip" data-grip="1"></i>` : ""}</div>`;
        })
        .join("");
      const problems = this._hmiCheck();
      const sel = hmi.sel && hmi.sel.startsWith(`${page.name}.`) ? hmi.sel : null;
      let inspector = `<p class="note">${esc(this._t("hmi_pick"))}</p>`;
      if (sel) {
        const comp = page.components.find((c) => `${page.name}.${c.name}` === sel);
        const b = this._hmiBox(page.name, comp);
        const num = (k) => `<label>${k}<input type="number" class="hmi-num" data-hmi-key="${k}" value="${b[k]}" step="1" /></label>`;
        inspector = `
          <div class="hmi-insp">
            <b>${esc(sel)}</b> <span class="note">${esc(comp.type)}${comp.touch ? ` \u00b7 ${esc(this._t("hmi_touch"))}` : ""}</span>
            <div class="hmi-fields">${["x", "y", "w", "h"].map(num).join("")}
              ${b.font ? `<label>${esc(this._t("hmi_font"))}<select class="hmi-font">${layout.fonts.map((f) => `<option ${f === b.font ? "selected" : ""}>${esc(f)}</option>`).join("")}</select></label>` : ""}
              ${[["bg", ["bg", "tile", "nav", "accent"]], ["fg", ["text", "muted"]]]
                .filter(([k]) => comp[k])
                .map(([k, roles]) => `<label>${esc(this._t(`hmi_${k}`))}<select class="hmi-role" data-hmi-key="${k}">${roles.map((r) => `<option ${r === b[k] ? "selected" : ""}>${r}</option>`).join("")}</select></label>`)
                .join("")}
              ${String(b.font || "").startsWith("Icons") ? `<label>${esc(this._t("hmi_icon"))}<input class="hmi-icon" placeholder="mdi:home" value="${esc(b.icon || "")}" /></label>` : ""}
              <button class="primary ghost" data-act="hmi-reset" ${hmi.overrides[sel] ? "" : "disabled"}>${esc(this._t("hmi_reset"))}</button>
            </div>
          </div>`;
      }
      const changed = Object.keys(hmi.overrides).length;
      body = `
        <div class="actions">
          <select id="hmi-page">${layout.pages.map((p) => `<option value="${esc(p.name)}" ${p.name === page.name ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
          <span class="note">${esc(this._t("hmi_changed", { n: changed }))}</span>
        </div>
        <div class="hmi-canvas" style="width:${layout.screen.w}px;height:${layout.screen.h}px">
          ${boxes}
          <div class="hmi-bezel" style="left:${usable}px;width:${layout.screen.w - usable}px" title="${esc(this._t("hmi_bezel"))}"></div>
        </div>
        ${inspector}
        ${problems.length ? `<ul class="hmi-problems">${problems.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
        <p class="note">${esc(this._t("hmi_hint"))}</p>
        <div class="actions">
          <button class="primary" data-act="hmi-save" ${problems.length || this._busy ? "disabled" : ""}><ha-icon icon="mdi:content-save"></ha-icon>${esc(this._t("hmi_save"))}</button>
          <button class="primary ghost" data-act="hmi-download" ${problems.length ? "disabled" : ""}><ha-icon icon="mdi:download"></ha-icon>${esc(this._t("hmi_download"))}</button>
        </div>`;
    }
    const open = Boolean(hmi);
    return `
      <div class="grp ${open ? "open" : ""}">
        <button class="grp-head" data-act="hmi-toggle">
          <span class="tile plain"><ha-icon icon="mdi:view-dashboard-edit-outline"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._t("hmi_title"))}</span>
            <span class="grp-sum">${esc(this._t("hmi_summary"))}</span></span>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${open && body ? `<div class="grp-body pinfo">${body}</div>` : ""}
      </div>`;
  }

  async _loadHmi() {
    this._hmi = { loading: true };
    this._renderBody();
    try {
      const r = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/custom/layout" });
      this._hmi = { layout: r.layout, overrides: r.overrides || {}, page: r.layout.pages[0]?.name, sel: null };
    } catch (err) {
      this._hmi = { error: err?.message || err?.code || String(err) };
    }
    this._renderBody();
  }

  _hmiComponent(key) {
    const [page, name] = key.split(".");
    return this._hmi.layout.pages.find((p) => p.name === page)?.components.find((c) => c.name === name);
  }

  _hmiBox(page, comp) {
    return { ...comp, ...(this._hmi.overrides[`${page}.${comp.name}`] || {}) };
  }

  // Sets one value of a component; a value equal to the firmware's is no change.
  _hmiSet(key, field, value) {
    const base = this._hmiComponent(key);
    const change = { ...(this._hmi.overrides[key] || {}) };
    if (base[field] === value) delete change[field];
    else change[field] = value;
    if (Object.keys(change).length) this._hmi.overrides[key] = change;
    else delete this._hmi.overrides[key];
  }

  // The same rules as the firmware's generator and the integration (ADR 0038 of the firmware).
  _hmiCheck() {
    const { layout, overrides } = this._hmi;
    const width = layout.screen.usable_w;
    const height = layout.screen.h;
    const problems = [];
    for (const key of Object.keys(overrides)) {
      const comp = this._hmiComponent(key);
      if (!comp) {
        problems.push(this._t("hmi_p_unknown", { c: key }));
        continue;
      }
      const page = key.split(".")[0];
      const b = this._hmiBox(page, comp);
      if (b.x < 0 || b.x + b.w > width) problems.push(this._t("hmi_p_x", { c: key, max: width }));
      if (b.y < 0 || b.y + b.h > height) problems.push(this._t("hmi_p_y", { c: key, max: height }));
      if (b.w < 4 || b.h < 4) problems.push(this._t("hmi_p_small", { c: key }));
      if (!comp.touch) continue;
      for (const other of layout.pages.find((p) => p.name === page).components) {
        if (other === comp || !other.touch) continue;
        const o = this._hmiBox(page, other);
        if (!(b.x + b.w <= o.x || o.x + o.w <= b.x || b.y + b.h <= o.y || o.y + o.h <= b.y)) {
          problems.push(this._t("hmi_p_overlap", { c: key, o: other.name }));
        }
      }
    }
    return problems;
  }

  async _hmiSave() {
    this._busy = true;
    try {
      const r = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/custom/layout/save", overrides: this._hmi.overrides });
      this._hmi.overrides = r.overrides;
      this._hmi.file = r.file;
      this._toast(this._t("hmi_saved"));
    } catch (err) {
      this._hmi.file = null;
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._busy = false;
    this._renderBody();
  }

  // Saved first: Home Assistant writes the file (an icon's name becomes its glyph).
  async _hmiDownload() {
    await this._hmiSave();
    if (this._hmi?.file) this._saveFile("overrides.json", `${JSON.stringify(this._hmi.file, null, 1)}\n`, "application/json");
  }

  // Dragging a box moves it; dragging its corner resizes it. Steps of 2 pixels keep alignment easy.
  _hmiPointerDown(ev) {
    const box = ev.target.closest?.(".hmi-box");
    if (!box || !this._hmi?.layout) return false;
    ev.preventDefault();
    const key = box.dataset.hmi;
    if (this._hmi.sel !== key) {
      this._hmi.sel = key;
      this._renderBody();
      return true;
    }
    const comp = this._hmiComponent(key);
    const b = this._hmiBox(key.split(".")[0], comp);
    this._hmiDrag = { key, resize: Boolean(ev.target.dataset.grip), x: ev.clientX, y: ev.clientY, b, el: box };
    return true;
  }

  _hmiPointerMove(ev) {
    const d = this._hmiDrag;
    if (!d) return;
    const step = (v) => Math.round(v / 2) * 2;
    const dx = step(ev.clientX - d.x);
    const dy = step(ev.clientY - d.y);
    d.now = d.resize ? { x: d.b.x, y: d.b.y, w: Math.max(4, d.b.w + dx), h: Math.max(4, d.b.h + dy) } : { x: d.b.x + dx, y: d.b.y + dy, w: d.b.w, h: d.b.h };
    Object.assign(d.el.style, { left: `${d.now.x}px`, top: `${d.now.y}px`, width: `${d.now.w}px`, height: `${d.now.h}px` });
  }

  _hmiPointerUp() {
    const d = this._hmiDrag;
    this._hmiDrag = null;
    if (!d?.now) return;
    for (const k of ["x", "y", "w", "h"]) this._hmiSet(d.key, k, d.now[k]);
    this._renderBody();
  }

  async _loadImport() {
    this._import = { loading: true };
    this._renderBody();
    try {
      const { automations } = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/import/blueprints" });
      this._import = {
        list: automations,
        selected: new Set(automations.filter((a) => a.entry_id && a.enabled && !a.profile).map((a) => a.automation_id)),
        assign: true,
        disable: true,
      };
    } catch (err) {
      this._import = null;
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._renderBody();
  }

  async _applyImport() {
    const imp = this._import;
    if (!imp?.selected?.size || this._busy) return;
    this._busy = true;
    this._renderBody();
    try {
      const { profiles } = await this._hass.connection.sendMessagePromise({
        type: "nspanel_easy/import/blueprints/apply",
        automation_ids: [...imp.selected],
        assign: imp.assign,
        disable: imp.disable,
      });
      this._toast(this._t(profiles.length === 1 ? "imp_done_one" : "imp_done", { p: profiles.length, n: imp.selected.size }));
      this._import = null;
      this._tab = "overview";
      this._groupBy = "profile";
    } catch (err) {
      this._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    } finally {
      this._busy = false;
      this._render();
    }
  }

  async _loadPage() {
    if (this._pageLoading) return;
    this._pageLoading = true;
    try {
      this._page = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/page/settings" });
    } finally {
      this._pageLoading = false;
    }
    this._renderBody();
  }

  async _savePage(changes) {
    try {
      this._page = await this._hass.connection.sendMessagePromise({ type: "nspanel_easy/page/settings/update", ...changes });
      this._toast(this._t("saved"));
    } catch (err) {
      this._toast(this._t("resync_failed", { error: err?.message || err?.code || err }));
    }
    this._renderBody();
  }

  _renderGroup(key, group, open, admin) {
    const panels = group.panels;
    const online = panels.filter((p) => p.available).length;
    const attention = panels.filter(needsAttention).length;
    const latest = panels.map((p) => p.last_settings_sent).filter(Boolean).sort().pop();
    const summary = [
      this._count("panels", panels.length),
      this._t("online", { n: online }),
      attention ? this._count("attention", attention) : null,
      `${this._t("last_sent")} ${this._ago(latest)}`,
    ]
      .filter(Boolean)
      .join(" \u00b7 ");
    return `
      <div class="grp ${open ? "open" : ""}">
        <button class="grp-head" data-group="${esc(key)}">
          <span class="tile ${tone(panels)}"><ha-icon icon="mdi:tablet-dashboard"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(group.name)}</span><span class="grp-sum">${esc(summary)}</span>
            ${open ? "" : `<span class="grp-names">${esc(panels.map((p) => p.name).join(", "))}</span>`}</span>
          ${
            this._groupBy === "profile" && key
              ? `<span class="icon" role="button" data-open-profile="${esc(key)}" title="${esc(this._t("edit_profile"))}"><ha-icon icon="mdi:pencil"></ha-icon></span>`
              : ""
          }
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${open ? `<div class="grp-body">${panels.map((p) => this._renderPanel(p, admin)).join("")}</div>` : ""}
      </div>`;
  }

  /** A build that is running or ended less than ten minutes ago. */
  _recentBuild(entryId) {
    const b = this._builds?.[entryId];
    return Boolean(b && (b.active || (b.finished && Date.now() - new Date(b.finished).getTime() < 600000)));
  }

  /** The firmware of a panel; the display file has the same number, so it is only named when it differs. */
  _versions(p) {
    const firmware = p.firmware?.split(" ")[0];
    return [firmware && `${this._t("firmware")} ${firmware}`, p.tft_version && p.tft_version !== firmware && `${this._t("tft")} ${p.tft_version}`]
      .filter(Boolean)
      .join(" \u00b7 ");
  }

  _renderPanel(p, admin) {
    const state = !p.loaded ? "not_loaded" : p.available ? "online_state" : "offline_state";
    const dot = !p.loaded ? "off" : p.available ? "ok" : "warn";
    const compatOk = ["compatible", "unknown"].includes(p.compatibility);
    const result = this._results[p.entry_id];
    const meta = [
      this._groupBy === "floor" ? p.area || this._t("no_area") : p.area,
      this._groupBy === "floor" ? p.profile_name || this._t("no_profile") : null,
      this._versions(p),
      `${this._t("last_sent")} ${this._ago(p.last_settings_sent)}`,
      p.overrides.length ? this._count("overrides", p.overrides.length) : null,
    ]
      .filter(Boolean)
      .join(" \u00b7 ");
    return `
      <div class="row">
        ${admin ? `<input type="checkbox" data-select="${esc(p.entry_id)}" ${this._selected.has(p.entry_id) ? "checked" : ""} />` : ""}
        <span class="dot ${dot}" title="${esc(this._t(state))}"></span>
        <div class="row-text">
          <div class="row-title"><button class="link name" data-open-panel="${esc(p.entry_id)}">${esc(p.name)}</button>
            <span class="chip ${compatOk ? "ok" : "bad"}">${esc(this._t(`compat_${p.compatibility}`))}</span>
            ${result ? `<span class="chip ${["ok", "started"].includes(result) ? "ok" : "warn"}">${esc(this._t(`result_${result}`))}</span>` : ""}
          </div>
          <div class="row-meta">${esc(this._t(state))} \u00b7 ${esc(meta)}</div>
          ${this._recentBuild(p.entry_id) ? this._buildBar(this._builds[p.entry_id], true) : ""}
        </div>
        <div class="row-actions">
          ${
            p.update_available
              ? `<button class="icon update" data-act="update" data-entry="${esc(p.entry_id)}" ${admin && !this._builds?.[p.entry_id]?.active ? "" : "disabled"}
                  title="${esc(this._t(admin ? "update_title" : "update_title_ro", { tag: this._release?.tag || "", fw: (p.firmware || "").split(" ")[0] }))}"><ha-icon icon="mdi:arrow-up-circle"></ha-icon></button>`
              : ""
          }
          ${admin ? `<button class="icon" data-act="resync" data-entry="${esc(p.entry_id)}" title="${esc(this._t("resync"))}" ${p.loaded && !this._busy ? "" : "disabled"}><ha-icon icon="mdi:sync"></ha-icon></button>` : ""}
          <button class="icon" data-act="live" data-entry="${esc(p.entry_id)}" title="${esc(this._t("live_title", { name: p.name }))}"><ha-icon icon="mdi:monitor-eye"></ha-icon></button>
          <button class="icon" data-open-panel="${esc(p.entry_id)}" title="${esc(this._t("settings"))}"><ha-icon icon="mdi:cog"></ha-icon></button>
        </div>
      </div>`;
  }

  // ----- events ---------------------------------------------------------

  _onClick(ev) {
    const opener = ev.target.closest("[data-open-profile],[data-open-panel],[data-open-diag]");
    if (opener) {
      ev.stopPropagation();
      if (opener.dataset.openProfile) this._openView("profile", opener.dataset.openProfile);
      else if (opener.dataset.openDiag) this._openView("panel", opener.dataset.openDiag, "diagnostics");
      else this._openView("panel", opener.dataset.openPanel);
      return;
    }
    if (ev.target.id === "live") {
      this._closeLive();
      return;
    }
    const el = ev.target.closest("button");
    if (!el || el.disabled) return;
    if (el.id === "back") {
      this._closeView();
    } else if (el.dataset.act === "new-profile") {
      this._creating = !this._creating;
      this._tpl = { name: "", template: "", area: "", info: null };
      this._renderBody();
      this.shadowRoot.getElementById("newname")?.focus();
    } else if (el.dataset.act === "create-profile") {
      this._createProfile();
    } else if (el.dataset.act === "imp-toggle") {
      if (this._import) {
        this._import = null;
        this._renderBody();
      } else this._loadImport();
    } else if (el.dataset.act === "un-toggle") {
      if (this._unused) {
        this._unused = null;
        this._renderBody();
      } else this._loadUnused();
    } else if (el.dataset.act === "un-ask" || el.dataset.act === "un-cancel") {
      this._unused.confirm = el.dataset.act === "un-ask";
      this._renderBody();
    } else if (el.dataset.act === "un-delete") {
      this._deleteUnused();
    } else if (el.dataset.act === "hmi-toggle") {
      if (this._hmi) {
        this._hmi = null;
        this._renderBody();
      } else this._loadHmi();
    } else if (el.dataset.act === "hmi-save") {
      this._hmiSave();
    } else if (el.dataset.act === "hmi-download") {
      this._hmiDownload();
    } else if (el.dataset.act === "hmi-reset") {
      delete this._hmi.overrides[this._hmi.sel];
      this._renderBody();
    } else if (el.dataset.act === "imp-apply") {
      this._applyImport();
    } else if (el.dataset.act === "apply-open") {
      this._openApply();
    } else if (el.dataset.act === "apply-cancel") {
      this._applying = false;
      this._renderBody();
    } else if (el.dataset.act === "apply-profile") {
      this._applyProfile();
    } else if (el.dataset.groupby) {
      this._groupBy = el.dataset.groupby;
      localStorage.setItem("nspanel_easy.group_by", this._groupBy);
      this._open.clear();
      this._render();
    } else if (el.dataset.tab) {
      this._tab = el.dataset.tab;
      this._render();
    } else if (el.dataset.group !== undefined) {
      const key = el.dataset.group;
      if (this._open.has(key)) this._open.delete(key);
      else this._open.add(key);
      this._renderBody();
    } else if (el.dataset.nav) {
      this._closeLive();
      this._navigate(el.dataset.nav);
    } else if (el.dataset.act === "live") {
      this._openLive(el.dataset.entry);
    } else if (el.dataset.act === "live-close") {
      this._closeLive();
    } else if (el.dataset.act === "live-follow") {
      if (this._live) {
        this._live.page = null;
        this._live.note = "";
        this._loadLive();
      }
    } else if (el.dataset.act === "resync") {
      this._resync([el.dataset.entry]);
    } else if (el.dataset.act === "update") {
      this._startBuild([el.dataset.entry]);
    } else if (el.dataset.act === "bk-download") {
      this._backupDownload();
    } else if (el.dataset.act === "bk-blueprint") {
      this._blueprintExport();
    } else if (el.dataset.act === "release-check") {
      this._checkRelease();
    } else if (el.dataset.act === "build-selected") {
      this._startBuild(this._visible().map((p) => p.entry_id).filter((id) => this._selected.has(id)));
    } else if (el.dataset.act === "display-selected") {
      this._uploadDisplay(this._visible().map((p) => p.entry_id).filter((id) => this._selected.has(id)));
    } else if (el.dataset.act === "resync-selected") {
      this._resync(this._visible().map((p) => p.entry_id).filter((id) => this._selected.has(id)));
    } else if (el.dataset.act === "select-all") {
      const visible = this._visible().map((p) => p.entry_id);
      const all = visible.every((id) => this._selected.has(id));
      for (const id of visible) all ? this._selected.delete(id) : this._selected.add(id);
      this._renderBody();
    }
  }

  _onChange(ev) {
    if (ev.target.id === "hmi-page") {
      this._hmi.page = ev.target.value;
      this._hmi.sel = null;
      this._renderBody();
      return;
    }
    if (ev.target.classList?.contains("hmi-role") || ev.target.classList?.contains("hmi-icon")) {
      const field = ev.target.dataset.hmiKey || "icon";
      const value = ev.target.value.trim();
      if (field === "icon" && !value) {
        const change = { ...(this._hmi.overrides[this._hmi.sel] || {}) };
        delete change.icon;
        if (Object.keys(change).length) this._hmi.overrides[this._hmi.sel] = change;
        else delete this._hmi.overrides[this._hmi.sel];
      } else this._hmiSet(this._hmi.sel, field, value);
      this._renderBody();
      return;
    }
    if (ev.target.classList?.contains("hmi-num") || ev.target.classList?.contains("hmi-font")) {
      const field = ev.target.dataset.hmiKey || "font";
      const value = field === "font" ? ev.target.value : Number.parseInt(ev.target.value, 10);
      if (field === "font" || Number.isFinite(value)) this._hmiSet(this._hmi.sel, field, value);
      this._renderBody();
      return;
    }
    if (ev.target.id === "bk-replace") {
      this._bkReplace = ev.target.checked;
      return;
    }
    if (ev.target.id === "bk-file") {
      const file = ev.target.files?.[0];
      ev.target.value = "";
      if (file) this._backupRestore(file);
      return;
    }
    if (ev.target.id === "newtemplate" || ev.target.id === "newarea") {
      this._tpl.name = this.shadowRoot.getElementById("newname")?.value || "";
      if (ev.target.id === "newtemplate") {
        this._tpl.template = ev.target.value;
        this._tpl.picked = Boolean(ev.target.value);
      } else {
        this._tpl.area = ev.target.value;
        // A room type the user didn't pick follows the area.
        if (!this._tpl.picked) this._tpl.template = "";
      }
      this._previewTemplate();
      return;
    }
    const unused = ev.target.dataset?.unused;
    if (unused) {
      if (ev.target.checked) this._unused.selected.add(unused);
      else this._unused.selected.delete(unused);
      this._unused.confirm = false; // the question names a number
      this._renderBody();
      return;
    }
    if (this._import?.list) {
      const imp = ev.target.dataset?.imp;
      if (imp) {
        if (ev.target.checked) this._import.selected.add(imp);
        else this._import.selected.delete(imp);
        this._renderBody();
        return;
      }
      if (ev.target.id === "imp-assign" || ev.target.id === "imp-disable") {
        this._import[ev.target.id.slice(4)] = ev.target.checked;
        return;
      }
    }
    const setting = ev.target.dataset?.setting;
    if (setting) {
      this._savePage({ [setting]: ev.target.checked });
      return;
    }
    if (ev.target.dataset?.rcpart) {
      const boxes = [...this.shadowRoot.querySelectorAll("[data-rcpart]")];
      this._savePage({ custom_roomcontrol: boxes.filter((b) => b.checked).map((b) => b.dataset.rcpart) });
      return;
    }
    const id = ev.target.dataset?.select;
    if (!id) return;
    if (ev.target.checked) this._selected.add(id);
    else this._selected.delete(id);
    this._renderBody();
  }
}

// ----- v0.5.0: managing profiles, applying them to panels, diagnostics -------

Object.assign(TEXTS.en, {
  tab_diagnostics: "Diagnostics",
  tab_esphome: "ESPHome",
  esp_loading: "Reading the ESPHome configuration...",
  esp_no_dashboard: "Home Assistant is not connected to an ESPHome dashboard. Install the ESPHome Device Builder add-on (or link a dashboard in the ESPHome integration) to see the panel's configuration here.",
  esp_unreachable: "The ESPHome dashboard does not answer right now.",
  esp_not_found: "The ESPHome dashboard has no configuration for this panel (other device name?).",
  esp_error: "Reading the ESPHome configuration failed.",
  esp_file: "Configuration file",
  esp_address: "Address",
  esp_version: "ESPHome version on the panel",
  esp_framework: "Framework",
  esp_package: "NSPanel Easy package",
  esp_package_custom: "Firmware package",
  esp_local: "local files",
  esp_update: "The dashboard has a newer ESPHome version than the panel runs.",
  esp_addons: "Add-ons in the configuration",
  esp_read_only: "This dashboard cannot change the configuration from here (update the ESPHome add-on to the Device Builder).",
  esp_climate: "Climate (thermostat on the panel)",
  esp_climate_none: "none",
  esp_heater_relay: "Heating relay",
  esp_cooler_relay: "Cooling relay",
  esp_backup_heater_relay: "Backup heating relay",
  esp_backup_cooler_relay: "Backup cooling relay",
  esp_relay_0: "none (dummy)",
  esp_relay_1: "Relay 1",
  esp_relay_2: "Relay 2",
  esp_addons_hint: "Saving changes only the add-on lines and these relays in the YAML; a copy of the old YAML is kept. The panel gets the change after the firmware is built and installed again.",
  esp_save: "Save in ESPHome",
  esp_undo: "Undo",
  esp_restore: "Put back the copy from {when}",
  esp_saved: "Saved in ESPHome. Build and install the firmware to apply it.",
  esp_restored: "The previous YAML is back.",
  esp_new_title: "Write an ESPHome configuration",
  esp_new_hint: "The integration writes {file} in ESPHome, like the NSPanel Easy install guide: the NSPanel Easy package with the add-ons below. Wi-Fi and the encryption key are only referenced from secrets.yaml. Then use Build and install.",
  esp_new_name: "Device name",
  esp_new_language: "Panel language",
  esp_new_create: "Write configuration",
  esp_new_key_exists: "The encryption key {secret} is already in secrets.yaml and is used.",
  esp_new_key_reuse: "The encryption key Home Assistant already uses for this panel is stored in secrets.yaml as {secret}.",
  esp_new_key_new: "The panel has no encryption key yet: a new one is stored in secrets.yaml as {secret}. After installing, Home Assistant fetches it from ESPHome.",
  esp_new_no_wifi: "secrets.yaml has no wifi_ssid and wifi_password. Add them in ESPHome (Secrets) first.",
  esp_creating: "Writing the configuration; ESPHome checks it, this can take a minute.",
  esp_created: "Configuration written in ESPHome.",
  esp_err_exists: "ESPHome already has a configuration for this panel; refresh.",
  esp_err_no_wifi_secrets: "secrets.yaml has no wifi_ssid and wifi_password.",
  esp_err_cannot_create: "This ESPHome version cannot write configurations; update the ESPHome add-on.",
  esp_err_climate_one: "Choose one climate add-on.",
  esp_err_backup_needs_climate: "The backup needs climate heating, cooling or both.",
  esp_custom_hint: "The display file and the thermostat on a relay are part of this firmware and need no add-on. Saving changes only the line of the Bluetooth proxy in the YAML; a copy of the old YAML is kept. The panel gets the change after the firmware is built and installed again.",
  addon_info_bluetooth_custom: "Makes the panel an ESPHome Bluetooth proxy: more Bluetooth range for Home Assistant and room presence of BLE tags or phones. It uses the panel's external memory and pauses while the display file is uploaded.",
  esp_err_no_custom_line: "The line of the firmware package was not found in the YAML; change it in ESPHome.",
  esp_err_no_files_list: "The YAML has no files list of the NSPanel Easy package; change it in ESPHome.",
  esp_err_precondition_failed: "The YAML changed in the meantime; refresh and try again.",
  esp_on: "on",
  esp_off: "off",
  esp_subs: "Substitutions",
  esp_subs_hint: "Only harmless substitutions are shown; passwords, keys and Wi-Fi names stay in ESPHome.",
  addon_upload_tft: "Upload TFT",
  addon_climate_heat: "Climate: heating",
  addon_climate_cool: "Climate: cooling",
  addon_climate_dual: "Climate: heating and cooling",
  addon_climate_pid_single: "Climate: PID, one relay",
  addon_climate_pid_dual: "Climate: PID, two relays",
  addon_climate_backup: "Climate: backup when HA is away",
  addon_cover: "Cover",
  addon_display_light: "Display as a light",
  addon_bluetooth_proxy: "Bluetooth proxy",
  addon_espectre: "ESPectre (Wi-Fi motion)",
  esp_info: "What does this add-on do?",
  esp_info_more: "More in the NSPanel Easy documentation",
  addon_climate: "Climate",
  addon_info_upload_tft: "Puts the display's own firmware (the TFT file) on the Nextion screen, automatically after boot when it doesn't match the firmware, or with the Update TFT display button. Included by default; only turn it off when you upload TFT files another way.",
  addon_info_climate: "Uses the panel's relays as a thermostat with its own temperature sensor, also without network. Choose heating, cooling, both, or PID (PI/PWM) for slow systems such as underfloor heating. Each relay can switch at most 2 A.",
  addon_info_climate_heat: "Thermostat that heats with one relay (heater_relay), using the panel's temperature sensor; it keeps working without network. Each relay switches at most 2 A.",
  addon_info_climate_cool: "Thermostat that cools with one relay (cooler_relay), using the panel's temperature sensor; it keeps working without network. Each relay switches at most 2 A.",
  addon_info_climate_dual: "Thermostat with a heating and a cooling relay and two setpoints (heat_cool). Each relay switches at most 2 A.",
  addon_info_climate_pid_single: "PI/PWM control for slow systems such as underfloor heating: one valve relay that pulses, for heating or cooling chosen centrally in Home Assistant (for example together with the heat pump).",
  addon_info_climate_pid_dual: "PI/PWM control for slow systems with separate heating and cooling relays; the panel's thermostat mode (heat, cool, heat_cool) decides.",
  addon_info_climate_backup: "Home Assistant stays the main climate controller; when it has been away for longer than climate_backup_delay, the backup relays follow the panel's own thermostat until HA is back. Needs heating, cooling or both, and backup relays that differ from the other relays.",
  addon_info_cover: "Drives a cover (blind, curtain) motor with the two relays. Experimental, and Home Assistant still handles the open/close commands. Each relay switches at most 2 A.",
  addon_info_display_light: "Shows the display as a light in Home Assistant: brightness and on/off, so it can follow your lighting automations or a schedule.",
  addon_info_bluetooth_proxy: "Makes the panel an ESPHome Bluetooth proxy: more Bluetooth range for HA and room presence of BLE tags or phones. Uses a lot of memory and makes the firmware much bigger.",
  addon_info_espectre: "Detects motion from Wi-Fi signals (ESPectre, ESPHome 2026.11+) and wakes the display. Calibrate it with nobody in the room. It takes over relay 2's chip on the display, and is not recommended together with the Bluetooth proxy.",
  apply_profile: "Apply profile",
  apply_profile_n: "Apply profile ({n})",
  apply_to: "Profile for {n} panels",
  apply_to_one: "Profile for {n} panel",
  clear_overrides: "Remove their own settings",
  apply: "Apply",
  applied: "Profile applied to {ok} of {n} panels.",
  duplicate: "Duplicate",
  copy_name: "{name} (copy)",
  duplicated: "Profile duplicated.",
  delete: "Delete",
  deleted_moved: "Profile deleted. {panels}: now with the profile {profile}.",
  delete_title: "Delete this profile?",
  delete_unused: "No panel uses it. This cannot be undone.",
  delete_move: "Its {n} panels get this profile instead:",
  delete_move_one: "Its {n} panel gets this profile instead:",
  delete_need_other: "Create another profile first: the panels that use this one need a profile.",
  deleted: "Profile deleted.",
  d_panel: "Panel",
  d_api: "API",
  d_last_event: "Last message",
  d_errors: "Errors",
  d_model: "Model",
  d_api_seen: "API of the panel",
  d_api_expected: "API of the integration",
  d_min_esphome: "Minimum firmware",
  d_prefix: "ESPHome name",
  d_log: "Recent happenings",
  d_log_empty: "Nothing yet since Home Assistant started.",
  d_refresh: "Refresh",
  d_download: "Download diagnostics",
  d_not_loaded: "The panel is not loaded, so there is no runtime information.",
  d_hint: "Kept in memory: the last 30 happenings per panel since Home Assistant started.",
  k_event: "Message from panel",
  k_settings_sent: "Settings sent",
  k_compatibility: "Compatibility",
  k_action_failed: "Action failed",
  k_button: "Button",
  k_online: "Online",
  k_offline: "Offline",
});
Object.assign(TEXTS.nl, {
  tab_diagnostics: "Diagnose",
  tab_esphome: "ESPHome",
  esp_loading: "ESPHome-configuratie lezen...",
  esp_no_dashboard: "Home Assistant is niet gekoppeld aan een ESPHome-dashboard. Installeer de add-on ESPHome Device Builder (of koppel een dashboard in de ESPHome-integratie) om de configuratie van het paneel hier te zien.",
  esp_unreachable: "Het ESPHome-dashboard antwoordt nu niet.",
  esp_not_found: "Het ESPHome-dashboard heeft geen configuratie voor dit paneel (andere apparaatnaam?).",
  esp_error: "Het lezen van de ESPHome-configuratie is mislukt.",
  esp_file: "Configuratiebestand",
  esp_address: "Adres",
  esp_version: "ESPHome-versie op het paneel",
  esp_framework: "Framework",
  esp_package: "NSPanel Easy-pakket",
  esp_package_custom: "Firmwarepakket",
  esp_local: "lokale bestanden",
  esp_update: "Het dashboard heeft een nieuwere ESPHome-versie dan op het paneel staat.",
  esp_addons: "Add-ons in de configuratie",
  esp_read_only: "Dit dashboard kan de configuratie niet vanaf hier wijzigen (werk de ESPHome-add-on bij naar de Device Builder).",
  esp_climate: "Klimaat (thermostaat op het paneel)",
  esp_climate_none: "geen",
  esp_heater_relay: "Relais verwarmen",
  esp_cooler_relay: "Relais koelen",
  esp_backup_heater_relay: "Relais noodbediening verwarmen",
  esp_backup_cooler_relay: "Relais noodbediening koelen",
  esp_relay_0: "geen (dummy)",
  esp_relay_1: "Relais 1",
  esp_relay_2: "Relais 2",
  esp_addons_hint: "Opslaan verandert alleen de add-on-regels en deze relais in de yaml; er wordt een kopie van de oude yaml bewaard. Het paneel krijgt de wijziging nadat de firmware opnieuw is gebouwd en ge\u00efnstalleerd.",
  esp_save: "Opslaan in ESPHome",
  esp_undo: "Ongedaan maken",
  esp_restore: "Kopie van {when} terugzetten",
  esp_saved: "Opgeslagen in ESPHome. Bouw en installeer de firmware om het toe te passen.",
  esp_restored: "De vorige yaml staat er weer.",
  esp_new_title: "ESPHome-configuratie schrijven",
  esp_new_hint: "De integratie schrijft {file} in ESPHome, zoals de installatiegids van NSPanel Easy: het NSPanel Easy-pakket met de add-ons hieronder. Wifi en de versleutelingssleutel staan alleen als verwijzing naar secrets.yaml in het bestand. Daarna Bouwen en installeren.",
  esp_new_name: "Apparaatnaam",
  esp_new_language: "Paneeltaal",
  esp_new_create: "Configuratie schrijven",
  esp_new_key_exists: "De versleutelingssleutel {secret} staat al in secrets.yaml en wordt gebruikt.",
  esp_new_key_reuse: "De versleutelingssleutel die Home Assistant al voor dit paneel gebruikt, komt in secrets.yaml als {secret}.",
  esp_new_key_new: "Het paneel heeft nog geen versleutelingssleutel: een nieuwe komt in secrets.yaml als {secret}. Na installeren haalt Home Assistant hem op uit ESPHome.",
  esp_new_no_wifi: "secrets.yaml heeft geen wifi_ssid en wifi_password. Zet ze eerst in ESPHome (Secrets).",
  esp_creating: "Configuratie wordt geschreven; ESPHome controleert hem, dat kan een minuut duren.",
  esp_created: "Configuratie geschreven in ESPHome.",
  esp_err_exists: "ESPHome heeft al een configuratie voor dit paneel; vernieuw.",
  esp_err_no_wifi_secrets: "secrets.yaml heeft geen wifi_ssid en wifi_password.",
  esp_err_cannot_create: "Deze ESPHome-versie kan geen configuraties schrijven; werk de ESPHome-add-on bij.",
  esp_err_climate_one: "Kies een klimaat-add-on.",
  esp_err_backup_needs_climate: "De noodbediening heeft klimaat verwarmen, koelen of beide nodig.",
  esp_custom_hint: "Het schermbestand en de thermostaat op een relais horen bij deze firmware en hebben geen add-on nodig. Opslaan verandert alleen de regel van de Bluetooth-proxy in de yaml; er wordt een kopie van de oude yaml bewaard. Het paneel krijgt de wijziging nadat de firmware opnieuw is gebouwd en ge\u00efnstalleerd.",
  addon_info_bluetooth_custom: "Maakt het paneel een ESPHome Bluetooth-proxy: meer Bluetooth-bereik voor Home Assistant en aanwezigheid per kamer van BLE-tags of telefoons. Gebruikt het externe geheugen van het paneel en pauzeert terwijl het schermbestand wordt geladen.",
  esp_err_no_custom_line: "De regel van het firmwarepakket staat niet in de yaml; pas het aan in ESPHome.",
  esp_err_no_files_list: "De yaml heeft geen files-lijst van het NSPanel Easy-pakket; pas het aan in ESPHome.",
  esp_err_precondition_failed: "De yaml is intussen gewijzigd; vernieuw en probeer opnieuw.",
  esp_on: "aan",
  esp_off: "uit",
  esp_subs: "Substitutions",
  esp_subs_hint: "Alleen onschuldige substitutions worden getoond; wachtwoorden, sleutels en wifi-namen blijven in ESPHome.",
  addon_upload_tft: "TFT uploaden",
  addon_climate_heat: "Klimaat: verwarmen",
  addon_climate_cool: "Klimaat: koelen",
  addon_climate_dual: "Klimaat: verwarmen en koelen",
  addon_climate_pid_single: "Klimaat: PID, een relais",
  addon_climate_pid_dual: "Klimaat: PID, twee relais",
  addon_climate_backup: "Klimaat: noodbediening zonder HA",
  addon_cover: "Zonwering/rolluik",
  addon_display_light: "Scherm als lamp",
  addon_bluetooth_proxy: "Bluetooth-proxy",
  addon_espectre: "ESPectre (beweging via wifi)",
  esp_info: "Wat doet deze add-on?",
  esp_info_more: "Meer in de NSPanel Easy-documentatie",
  addon_climate: "Klimaat",
  addon_info_upload_tft: "Zet de eigen firmware van het scherm (het TFT-bestand) op het Nextion-scherm: automatisch na het opstarten als die niet bij de firmware past, of met de knop Update TFT display. Staat standaard aan; zet hem alleen uit als je TFT-bestanden op een andere manier uploadt.",
  addon_info_climate: "Gebruikt de relais van het paneel als thermostaat met de eigen temperatuursensor, ook zonder netwerk. Kies verwarmen, koelen, beide, of PID (PI/PWM) voor trage systemen zoals vloerverwarming. Elk relais schakelt maximaal 2 A.",
  addon_info_climate_heat: "Thermostaat die verwarmt met een relais (heater_relay), op de temperatuursensor van het paneel; werkt ook zonder netwerk. Elk relais schakelt maximaal 2 A.",
  addon_info_climate_cool: "Thermostaat die koelt met een relais (cooler_relay), op de temperatuursensor van het paneel; werkt ook zonder netwerk. Elk relais schakelt maximaal 2 A.",
  addon_info_climate_dual: "Thermostaat met een relais voor verwarmen en een voor koelen, en twee instelpunten (heat_cool). Elk relais schakelt maximaal 2 A.",
  addon_info_climate_pid_single: "PI/PWM-regeling voor trage systemen zoals vloerverwarming: een kleprelais dat pulseert, voor verwarmen of koelen zoals centraal in Home Assistant gekozen (bijvoorbeeld samen met de warmtepomp).",
  addon_info_climate_pid_dual: "PI/PWM-regeling voor trage systemen met aparte relais voor verwarmen en koelen; de thermostaatstand van het paneel (heat, cool, heat_cool) bepaalt.",
  addon_info_climate_backup: "Home Assistant blijft de hoofdregeling; is HA langer dan climate_backup_delay weg, dan volgen de noodrelais de eigen thermostaat van het paneel tot HA terug is. Vraagt verwarmen, koelen of beide, en noodrelais die verschillen van de andere relais.",
  addon_info_cover: "Stuurt de motor van zonwering of een rolluik aan met de twee relais. Experimenteel, en Home Assistant verwerkt de open/dicht-commando's nog. Elk relais schakelt maximaal 2 A.",
  addon_info_display_light: "Toont het scherm als lamp in Home Assistant: helderheid en aan/uit, zodat het je verlichtingsautomatiseringen of een schema kan volgen.",
  addon_info_bluetooth_proxy: "Maakt het paneel een ESPHome Bluetooth-proxy: meer Bluetooth-bereik voor HA en aanwezigheid per kamer van BLE-tags of telefoons. Gebruikt veel geheugen en maakt de firmware flink groter.",
  addon_info_espectre: "Ziet beweging aan de hand van wifi-signalen (ESPectre, ESPHome 2026.11+) en maakt het scherm wakker. Kalibreer met niemand in de kamer. Neemt de chip van relais 2 op het scherm over, en wordt afgeraden samen met de Bluetooth-proxy.",
  apply_profile: "Profiel toepassen",
  apply_profile_n: "Profiel toepassen ({n})",
  apply_to: "Profiel voor {n} panelen",
  apply_to_one: "Profiel voor {n} paneel",
  clear_overrides: "Hun eigen instellingen verwijderen",
  apply: "Toepassen",
  applied: "Profiel toegepast op {ok} van {n} panelen.",
  duplicate: "Dupliceren",
  copy_name: "{name} (kopie)",
  duplicated: "Profiel gedupliceerd.",
  delete: "Verwijderen",
  deleted_moved: "Profiel verwijderd. {panels}: nu met het profiel {profile}.",
  delete_title: "Dit profiel verwijderen?",
  delete_unused: "Geen paneel gebruikt het. Dit kan niet ongedaan worden gemaakt.",
  delete_move: "De {n} panelen krijgen in plaats daarvan dit profiel:",
  delete_move_one: "Het {n} paneel krijgt in plaats daarvan dit profiel:",
  delete_need_other: "Maak eerst een ander profiel: de panelen met dit profiel hebben een profiel nodig.",
  deleted: "Profiel verwijderd.",
  d_panel: "Paneel",
  d_api: "API",
  d_last_event: "Laatste bericht",
  d_errors: "Fouten",
  d_model: "Model",
  d_api_seen: "API van het paneel",
  d_api_expected: "API van de integratie",
  d_min_esphome: "Minimale firmware",
  d_prefix: "ESPHome-naam",
  d_log: "Recente gebeurtenissen",
  d_log_empty: "Nog niets sinds Home Assistant is gestart.",
  d_refresh: "Vernieuwen",
  d_download: "Diagnose downloaden",
  d_not_loaded: "Het paneel is niet geladen, dus er is geen informatie over de werking.",
  d_hint: "In het geheugen: de laatste 30 gebeurtenissen per paneel sinds Home Assistant is gestart.",
  k_event: "Bericht van paneel",
  k_settings_sent: "Instellingen gestuurd",
  k_compatibility: "Compatibiliteit",
  k_action_failed: "Actie mislukt",
  k_button: "Knop",
  k_online: "Online",
  k_offline: "Offline",
});

// ----- v0.6.0: taking over blueprint automations ----------------------------

Object.assign(TEXTS.en, {
  imp_title: "Take over from the blueprint",
  imp_hint: "Makes profiles from your NSPanel Easy blueprint automations, with all their settings. Automations with the same settings share one profile.",
  imp_load: "Find blueprint automations",
  imp_none: "No NSPanel Easy blueprint automations found in automations.yaml.",
  imp_no_panel: "panel not set up in the integration",
  imp_off: "off",
  imp_taken: "already taken over: {name}",
  imp_assign: "Give the panels their new profile (their own settings are removed)",
  imp_disable: "Turn off the blueprint automations, so they don't act on the panels as well",
  imp_go: "Take over ({n})",
  imp_done: "{n} automations taken over in {p} profiles.",
  imp_done_one: "{n} automations taken over in {p} profile.",
  imp_counts: "{v} values \u00b7 {c} chips \u00b7 {b} buttons",
  imp_rest: "All blueprint inputs are taken over, except a few that only matter to the blueprint itself (delays, version checks). All inputs are also kept with the profile.",
  imp_not_taken: "{n} settings not taken over yet",
  imp_not_taken_one: "{n} setting not taken over yet",
  un_title: "Tidy up unused profiles",
  un_hint: "Shows the profiles no panel uses. You choose which ones go; a profile a panel uses is never deleted.",
  un_none: "Every profile is used by a panel.",
  un_same: "Same as {name}, which stays",
  un_differs: "Differs from {name}: {cards}",
  un_inputs: "Same settings as {name}, but with other kept blueprint inputs",
  un_only: "The only one left with these settings",
  un_rooms: "Meant for {rooms}",
  un_used: "{name} (used by {panels})",
  un_other: "other settings",
  un_note: "Ticked: profiles that another profile fully replaces. The others have something of their own; tick those only if you no longer need them.",
  un_go: "Delete ({n})",
  un_confirm: "Delete {n} profiles?",
  un_confirm_one: "Delete {n} profile?",
  un_undo: "Only a backup brings them back.",
  un_done: "{n} profiles deleted.",
  un_done_one: "{n} profile deleted.",
  un_kept: "{n} not deleted: a panel uses it by now.",
});
Object.assign(TEXTS.nl, {
  imp_title: "Overnemen uit de blueprint",
  imp_hint: "Maakt profielen van je NSPanel Easy blueprint-automatiseringen, met al hun instellingen. Automatiseringen met dezelfde instellingen delen \u00e9\u00e9n profiel.",
  imp_load: "Blueprint-automatiseringen zoeken",
  imp_none: "Geen NSPanel Easy blueprint-automatiseringen gevonden in automations.yaml.",
  imp_no_panel: "paneel niet ingesteld in de integratie",
  imp_off: "uit",
  imp_taken: "al overgenomen: {name}",
  imp_assign: "De panelen hun nieuwe profiel geven (hun eigen instellingen vervallen)",
  imp_disable: "De blueprint-automatiseringen uitzetten, zodat ze niet ook de panelen aansturen",
  imp_go: "Overnemen ({n})",
  imp_done: "{n} automatiseringen overgenomen in {p} profielen.",
  imp_done_one: "{n} automatiseringen overgenomen in {p} profiel.",
  imp_counts: "{v} waarden \u00b7 {c} chips \u00b7 {b} knoppen",
  imp_rest: "Alle blueprint-instellingen worden overgenomen, behalve een paar die alleen voor de blueprint zelf zijn (vertragingen, versiecontrole). Alle instellingen worden ook bij het profiel bewaard.",
  imp_not_taken: "{n} instellingen nog niet overgenomen",
  imp_not_taken_one: "{n} instelling nog niet overgenomen",
  un_title: "Ongebruikte profielen opruimen",
  un_hint: "Toont de profielen die geen paneel gebruikt. Je kiest zelf welke weg mogen; een profiel dat een paneel gebruikt, wordt nooit verwijderd.",
  un_none: "Elk profiel wordt door een paneel gebruikt.",
  un_same: "Gelijk aan {name}, dat blijft",
  un_differs: "Wijkt af van {name}: {cards}",
  un_inputs: "Zelfde instellingen als {name}, maar met andere bewaarde blueprint-invoer",
  un_only: "Blijft als enige over met deze instellingen",
  un_rooms: "Bedoeld voor {rooms}",
  un_used: "{name} (in gebruik door {panels})",
  un_other: "andere instellingen",
  un_note: "Aangevinkt: profielen die een ander profiel volledig vervangt. De andere hebben iets eigens; vink die alleen aan als je ze niet meer nodig hebt.",
  un_go: "Verwijderen ({n})",
  un_confirm: "{n} profielen verwijderen?",
  un_confirm_one: "{n} profiel verwijderen?",
  un_undo: "Alleen een back-up brengt ze terug.",
  un_done: "{n} profielen verwijderd.",
  un_done_one: "{n} profiel verwijderd.",
  un_kept: "{n} niet verwijderd: een paneel gebruikt het inmiddels.",
});

// ----- editor: profile and panel screens (v0.3.0) --------------------------

Object.assign(TEXTS.en, {
  pv_title: "Live preview",
  pv_page_home: "Home",
  pv_page_buttons: "Buttons {n}",
  pv_compare: "Compare",
  pv_now: "Now",
  pv_change: "With your change",
  pv_hint: "Tap a button, chip or value to open its setting. Swipe to go to another page.",
  pv_note: "Layout of NSPanel Easy {release}; fonts and button pictures are close, not exact.",
  pv_note_custom: "Layout of the custom firmware {release}; fonts are close, not exact. The entity, utilities, QR code, graph and message pages are not drawn yet.",
  pv_no_layout: "The screen layout of the custom firmware could not be downloaded from GitHub.",
  pv_fw_easy: "NSPanel Easy",
  pv_fw_custom: "Custom firmware",
  back: "Back",
  unsaved: "Not saved",
  save: "Save",
  cancel: "Cancel",
  saved_profile: "Profile saved. Its panels fetch the new settings by themselves, each within 20 seconds.",
  x_home_buttons: "Home buttons",
  x_home: "Home page",
  x_list: "List {n}",
  x_offset_note: "From firmware 1.0.0 the panel subtracts its own heat (Self-heating). Was the temperature offset meant for that? Set it back to 0 once Self-heating has a value.",
  x_theme: "Theme, pages and times",
  x_climate: "Thermostat",
  x_pull: "Thermostat: swipe down",
  x_page: "Page",
  x_add_buttons: "Page of buttons",
  x_add_list: "List",
  x_page_name: "Name of the page",
  x_page_empty: "This page comes on the panel once it has a button.",
  x_drop: "Remove page",
  x_first: "Places 1 to 6",
  x_second: "Places 7 and 8",
  x_seventh: "Place 7",
  x_key_left: "Left button under the screen",
  x_key_right: "Right button under the screen",
  x_key_relay: "Relay {n}",
  x_key_about: "Press: switch. Hold: its page, where both buttons dim a lamp that can dim. Own actions on a hold replace that.",
  outdated: "This page is of another version than NSPanel Control. Refresh it. If this stays, restart Home Assistant.",
  outdated_do: "Refresh",
  x_hint_tap: "Tap an empty place and choose what goes there.",
  x_hint_drag: "Drag a button to move it, or off the screen to remove it.",
  x_hint_rc: "RoomControl fills this page. You can move and hide its buttons.",
  x_hint_list: "Up to 8 lines on this page.",
  x_what: "What goes on place {n}?",
  x_search: "Search all of Home Assistant",
  x_no_hit: "Nothing found. Try another name.",
  x_no_room: "This has no room yet. Search for what you want to put here, or choose a room on the Overview tab.",
  x_room_empty: "Nothing for this place in the room. Search in all of Home Assistant.",
  x_on_place: "on place {n}",
  x_place: "place {n}",
  x_place_up: "Place {n}",
  x_empty_place: "Empty place {n}",
  x_place_label: "Place",
  x_swaps: "swaps with {name}",
  x_to_page: "To the page {page}",
  x_tap: "Tap a place",
  x_tap_more: "On an empty place you choose what goes there. On a button you change it.",
  x_other_item: "Choose something else",
  x_clear: "Empty this place",
  x_hide: "Hide",
  x_show: "Show",
  x_up: "Up",
  x_down: "Down",
  x_extra: "More options",
  x_from_rc: "From RoomControl",
  x_from_ha: "From Home Assistant",
  x_g_hidden: "Hidden buttons of RoomControl",
  x_g_values: "Measurements and sensors",
  x_g_other: "Other",
  x_g_device: "Settings and status of devices",
  x_g_lights: "Lights",
  x_g_climate: "Climate",
  x_g_covers: "Curtains and blinds",
  x_g_switches: "Sockets and switches",
  x_g_media: "Media",
  x_g_scenes: "Scenes and scripts",
  x_g_roomcontrol: "RoomControl",
  x_values: "Values under the clock",
  x_add_value: "Add a value",
  x_home_order: "This panel has firmware older than 1.0.1. Until it is updated, it fills the places in order, without gaps, and shows at most four values.",
  x_fixed: "Fixed places",
  x_weather: "Weather",
  x_on: "On",
  x_off: "Off",
  x_slot_in: "Indoor temperature",
  x_slot_qr: "QR code",
  x_slot_alarm: "Alarm",
  x_short_qr: "QR",
  x_slot_chips: "Chips",
  x_short_chips: "Chips",
  x_about_chips: "Small icons at the top right. Each one is in colour while its entity is on, and grey while it is not. Drag to change the order: the first is on the far right.",
  x_short_alarm: "Alarm",
  x_about_qr: "A button on the home page that opens the QR code, for example for the guest Wi-Fi.",
  x_about_alarm: "The alarm this panel arms and disarms.",
  x_about_climate: "A swipe down on the panel opens the thermostat. Without a choice here it is the one of RoomControl, when that part is on.",
  x_climate_values: "Values with the thermostat (max. 3)",
  x_climate_note: "Only for a thermostat you choose here.",
  x_about_utilities: "The values of this page are in the cards at the bottom. Once removed, the page can not be added here again.",
  x_about_weather: "The weather now, today and the next four days, from the weather entity you choose on the home page. A tap on the weather on the home page opens it; from firmware 1.0.3 it is no longer between the pages you swipe through. Remove this page and the weather stays on the home page.",
  x_about_timer: "The kitchen timer has a page of its own. You set the time on the panel. When the time is up, Home Assistant shows a notification.",
  x_timer_note: "The list has the phones and tablets with the Home Assistant app.",
  x_about_stopwatch: "The stopwatch has a page of its own. You start and stop it on the panel.",
  x_about_wakeups: "The RoomControl alarm clocks of this panel's room. You set them on the panel. Remove this page and an alarm clock still rings on the panel.",
  x_about_media: "Shows what is playing, with previous, pause, next and the volume. The page is on the panel once you choose a player.",
  x_about_list: "A page with lines: the name and the state of each entity.",
  x_rc_own: "Make this page my own",
  x_rc_own_done: "This page is yours now and no longer fills itself.",
  x_rc_rooms: "This profile serves several rooms, and each room fills this page with its own buttons. Add a page of your own instead.",
  x_auto: "Pages that fill themselves",
  x_auto_hint: "RoomControl fills these. Tap to show or hide a part on the panel.",
  x_hidden: "Hidden buttons",
  x_left_out: "{n} buttons of RoomControl have no place: the panel has 4 pages of buttons.",
  x_arrange: "Arrange: {part}",
  x_rc_room: "Room",
  x_rc_house: "House",
  x_rc_climate: "Climate",
  x_rc_energy: "Energy",
  x_rc_upcoming: "Coming up",
  x_rc_departure: "Everything in order?",
  x_rc_smoke: "Smoke alarm",
  x_whole: "Whole panel",
  x_times: "First the screensaver comes, then the screen goes off. The screensaver time is the shorter one.",
  x_too_late: "The screensaver must come before the screen goes off: choose a shorter time.",
  x_hw_bars: "Show on the home page which button is on",
  x_relay_note: "Without an entity this button always switches its relay itself, also without Home Assistant. With an entity it switches the relay only while Home Assistant is away, and only when that is on here (firmware 1.0.1 and newer).",
  x_other: "Tapping, date and units",
  x_wake_up_sensors: "Motion sensor",
  x_wake_note: "The screen turns on when the sensor sees motion. It turns off again after its usual time, also when someone is still there. You choose the alarm on the home page, at Alarm. A tap on the screen always turns it on.",
  x_offline: "The panel is offline. Changes are sent when it is back.",
  x_differs: "Differs from profile {profile}:",
  x_follow: "Follow profile {profile} again",
  x_button_pages: "Pages of buttons",
  x_lists: "Lists",
  x_scope: "Applies to",
  x_scope_panel: "only {name}",
  x_scope_profile: "profile {profile} ({n} panels)",
  x_scope_profile_one: "profile {profile} ({n} panel)",
  saved_panel: "Panel saved. It fetches the new settings by itself within 20 seconds.",
  save_failed: "Could not save: {error}",
  unsaved_first: "Save or cancel your changes first.",
  tab_settings: "Settings",
  tab_panels: "Panels",
  tab_panel_overview: "Overview",
  profile_name: "Name",
  rooms: "Rooms",
  rooms_none: "No room",
  rooms_add: "Add a room",
  rooms_hint: "A panel in one of these rooms gets this profile: when it is set up, and when it moves here from a room with another room profile. A room belongs to one profile.",
  remove: "Remove",
  search_settings: "Search a setting, e.g. chips or weather",
  card_datetime: "Date and time",
  card_home: "Home page",
  card_chips: "Chips",
  card_buttons: "Button page {n}",
  card_entities: "Entity page {n}",
  card_entity_options: "Entity pages: display",
  card_qrcode: "QR code",
  card_page_values: "Climate and water heater page values",
  card_custom: "Custom firmware",
  f_custom_theme: "Theme (custom firmware)",
  f_custom_language: "Day and month names",
  f_custom_brightness: "Screen brightness",
  f_custom_sleep_s: "Screen off after (0 = never)",
  f_custom_idle_s: "Screensaver after (0 = off)",
  f_custom_night_brightness: "Brightness at night",
  f_custom_night_from: "Night from (same as until = no night)",
  f_custom_night_to: "Night until",
  f_custom_night_alarm: "Dim while the chosen alarm is Armed home or Armed night. Firmware 0.12.4 and later: to the panel's own \"Display brightness dimmed\"; older: to the brightness at night",
  f_custom_no_wake_alarm: "Stay dark on motion while the alarm is Armed home or Armed night",
  f_custom_weather: "Weather page",
  f_custom_timer: "Kitchen timer page",
  f_custom_timer_phones: "Time is up: message on these phones",
  f_custom_stopwatch: "Stopwatch page (firmware 0.13.0)",
  f_custom_wakeups: "Alarm clocks page: the RoomControl alarm clocks of the panel's room (firmware 0.13.0)",
  f_custom_roomcontrol: "RoomControl on the panel (not changed: as in the General tab)",
  o_rc_room: "Room: lights, curtains, fan, schedule, Dim and take over",
  o_rc_house: "House: all dim, leave, vacation and late home",
  o_rc_climate: "Climate: the room's thermostat (when no main climate entity is chosen) and air conditioners",
  o_rc_energy: "Energy, when the utilities page is off",
  o_rc_upcoming: "Coming up: what RoomControl is going to do",
  o_rc_departure: "Everything in order?: what is still open or on",
  o_rc_smoke: "A message when there is smoke",
  f_custom_thermostat_relay: "Thermostat on the panel switches",
  o_thermo_none: "Nothing (no thermostat)",
  o_thermo_relay1: "Relay 1",
  o_thermo_relay2: "Relay 2",
  f_custom_temp_offset: "Temperature sensor offset",
  f_custom_alarm_entity: "Alarm",
  f_custom_alarm_button: "Button on the home page that opens the alarm page (firmware 0.13.22); needs a chosen alarm. With the QR button on too, the panel shows two small icons without names",
  f_custom_alarm_button_name: "Name on the button (empty: Alarm)",
  f_custom_media_entity: "Media page: media player (firmware 0.12.0)",
  f_custom_alarm_exit_s: "Alarm exit delay (countdown)",
  f_custom_alarm_entry_s: "Alarm entry delay (countdown)",
  f_custom_home_after_s: "Go back to the home page by itself after (0 = never)",
  o_lang_en: "English",
  o_lang_nl: "Dutch",
  o_theme_default_dark: "Dark blue",
  o_theme_graphite: "Graphite (default, dark)",
  o_theme_linen: "Linen (white panel)",
  o_theme_frost: "Frost (white panel)",
  o_theme_sage: "Sage (white panel)",
  o_theme_light: "Light (white panel)",
  o_theme_light_blue: "Light blue (white panel)",
  o_theme_sand: "Sand (white panel)",
  o_theme_canal_houses: "Canal houses at night (background)",
  o_theme_polder: "Polder at sunset (background)",
  o_theme_horizon: "Horizon (background)",
  o_theme_contours: "Contour lines (background)",
  o_theme_dunes: "Dunes (background, white panel)",
  card_system: "System",
  f_climate_values: "Climate page values (max. 4)",
  f_water_heater_values: "Water heater page values (max. 4)",
  f_humidifier_values: "Humidifier page values (max. 4)",
  f_indoor_temp_icon: "Indoor temperature icon",
  f_indoor_temp_icon_color: "Indoor temperature icon colour",
  f_sun_zone: "Zone for sunrise and sunset (empty = home)",
  f_automation_button_action: "A button with an automation",
  f_icon_color_on: "Icon colour when on (when nothing else sets it)",
  f_icon_color_off: "Icon colour when off",
  f_details_debounce_ms: "Details pages: minimum time between redraws",
  f_details_interval_s: "Details pages: redraw anyway after",
  f_media_interval_ms: "Media player page: poll every",
  f_media_delay_ms: "Media player page: wait after a poll",
  o_f_label_color: "Text colour",
  o_auto_toggle: "Switches the automation on or off",
  o_auto_trigger: "Runs the automation",
  s_home_zone: "home zone",
  card_home_buttons: "Home page buttons",
  card_hardware: "Hardware buttons and relays",
  card_display: "Colours, units and fonts",
  f_home_buttons: "Buttons (max. 7, in order)",
  f_home_buttons_font: "Icon size",
  f_hw_left: "Left button",
  f_hw_right: "Right button",
  f_hw_bars_pages: "Pages with the button bars",
  f_hw_labels_pages: "Pages with the button labels",
  f_hw_bar_color_on: "Bar colour on",
  f_hw_bar_color_off: "Bar colour off",
  f_hw_relay1_fallback: "Relay 1: switch locally when Home Assistant is away",
  f_hw_relay2_fallback: "Relay 2: switch locally when Home Assistant is away",
  f_hw_relay1_icon: "Relay 1 chip icon",
  f_hw_relay2_icon: "Relay 2 chip icon",
  f_hw_relay1_icon_color: "Relay 1 chip colour",
  f_hw_relay2_icon_color: "Relay 2 chip colour",
  f_date_color: "Date colour",
  f_time_color: "Time colour",
  f_temperature_unit: "Temperature unit",
  f_decimal_separator: "Decimal separator",
  f_housing_color: "Panel colour (housing)",
  o_black: "Black",
  o_white: "White",
  f_button_icon_size: "Icon size on button pages",
  f_button_back_font: "Back button size",
  f_climate_button_font: "Climate page button size",
  f_entities_icon: "Entity pages icon on the home page",
  f_entities_icon_color: "Its colour",
  o_f_entity: "Entity",
  o_f_name: "Name",
  o_f_icon: "Icon",
  o_f_icon_color: "Icon colour",
  o_f_confirm: "Ask to confirm",
  o_f_state_entity: "State from another entity",
  o_f_action: "Own actions on a tap (in addition)",
  o_f_hold_action: "Own actions on hold",
  o_f_label_type: "Label",
  o_f_color: "Label colour",
  o_f_bar_always_visible: "Always show the bar",
  o_f_hold_select: "On hold (default: details page; custom: own actions)",
  o_f_click_action: "Own actions on a click (in addition)",
  o_f_double_click_action: "Own actions on a double click",
  s_left: "left",
  s_right: "right",
  card_home_value: "Home value {n}",
  f_hv_name: "Name (custom firmware)",
  f_hv_icon: "Icon",
  f_hv_icon_color: "Icon colour",
  f_hv_label_color: "Text colour",
  f_hv_graph: "Graph of the last 24 hours on tap (sensors with a state class)",
  f_hv_graph_min: "Graph minimum (empty = automatic)",
  f_hv_graph_max: "Graph maximum (empty = automatic)",
  f_outdoor_temp_color: "Outdoor temperature colour",
  f_indoor_temp_color: "Indoor temperature colour",
  s_graph: "graph",
  s_hv_empty: "choose the value on the Home page card first",
  card_utilities: "Utilities page",
  card_utilities_grid: "Utilities: grid",
  card_utilities_home: "Utilities: home",
  card_ut_group: "Utilities: group {n}",
  f_ut_enabled: "Show the utilities icon on the home page",
  f_ut_title: "Page title",
  f_ut_page_icon: "Page icon",
  f_ut_home_icon: "Icon on the home page",
  f_ut_home_icon_color: "Colour of the icon on the home page",
  f_ut_cursor_width: "Width of the flow cursor (255 = panel default)",
  f_ut_label: "Label",
  f_ut_icon: "Icon",
  f_ut_value1: "Value 1",
  f_ut_value2: "Value 2",
  f_ut_color: "Colour",
  f_ut_line_ref: "Flow direction from (positive or negative)",
  f_ut_line_inverted: "Reverse the flow direction",
  s_ut_on: "icon on the home page",
  s_ut_off: "off",
  s_ut_groups: "{n} groups with values",
  s_ut_groups_one: "{n} group with values",
  s_no_values: "no values",
  card_panel_parts: "Panel sensor, relays and thermostat",
  f_temp_calibration_entity: "Calibration reference for the panel's temperature sensor",
  f_thermostat_use_temp_reference: "Own thermostat regulates on the reference",
  f_relay1_entity: "Relay 1 entity (only when renamed)",
  f_relay2_entity: "Relay 2 entity (only when renamed)",
  f_thermostat_entity: "Own thermostat entity (only when renamed)",
  f_climate_buttons: "Climate page buttons (max. 2)",
  s_calibrated: "calibrated on",
  s_not_calibrated: "no calibration",
  s_overrides: "own entities set",
  card_screensaver: "Screensaver",
  card_notification: "Notification icon",
  card_home_display: "Home page: display",
  f_ss_show_time: "Show the time while sleeping",
  f_ss_time_font: "Time font size",
  f_ss_time_color: "Time colour",
  f_ss_background: "Background colour",
  f_wake_up_sensors: "Wake-up sensors (the panel stays on while one is on)",
  f_nt_icon: "Icon",
  f_nt_color_read: "Colour when read",
  f_nt_color_unread: "Colour when unread",
  f_chip_font: "Chip icon size",
  f_outdoor_temp_font: "Outdoor temperature font size",
  f_unavailable_behavior: "Unavailable buttons",
  f_values_hide_zero: "Hide values that are zero",
  f_chip_calendar_lead: "Calendar chips: lead time (minutes)",
  o_unav_off: "Show as off",
  o_unav_grey: "Grey out",
  o_unav_hide: "Hide",
  s_ss_time: "time while sleeping",
  s_ss_dark: "dark while sleeping",
  s_wake_up: "{n} wake-up sensors",
  s_wake_up_one: "{n} wake-up sensor",
  s_hide_zero: "zeros hidden",
  o_px16: "16 px",
  o_px18: "18 px",
  o_px22: "22 px",
  o_px24: "24 px",
  o_px26: "26 px",
  o_px32: "32 px",
  o_px36: "36 px",
  o_px48: "48 px",
  o_px72: "72 px",
  o_px112: "112 px",
  o_px188: "188 px",
  card_tap: "Tapping a button",
  card_climate: "Climate",
  f_climate_entity: "Main climate entity (chip and climate page)",
  f_climate_chip_visibility: "Climate chip",
  o_chip_active: "Only while heating, cooling, ...",
  o_chip_always: "Always",
  o_chip_never: "Never",
  s_no_climate: "No climate",
  f_button_tap_behavior: "A tap (long press always opens the details page)",
  s_tap_toggle: "tap switches, long press opens details",
  o_tap_toggle: "Switch (on/off, open/close)",
  o_tap_details: "Open the details page when there is something to adjust",
  s_tap_details: "tap opens details when adjustable",
  f_entities: "Entities (max. 8)",
  f_entity_pages_alignment: "Value alignment (0 right, 1 centre, 2 left)",
  f_entity_pages_show_icons: "Show icons",
  f_qr_title: "Title",
  f_qr_value: "Fixed value (text or URL)",
  f_qr_entity: "Entity (its value goes first)",
  f_qr_home_button: "Button on the home page, with the title (custom firmware 0.13.6). From 0.13.9 the QR code is then no longer one of the swipe pages",
  s_entities: "{n} entities",
  s_entities_one: "{n} entity",
  s_no_entities: "No entities",
  s_no_icons: "no icons",
  s_qrcode_on: "QR code on",
  s_qrcode_off: "No QR code",
  own_entity_pages_hint: "The four entity pages are one setting: an own setting covers all four.",
  pv_page_entities: "Entities {n}",
  pv_page_weather: "Weather",
  pv_page_utilities: "Utilities",
  pv_page_qrcode: "QR code",
  pv_page_timer: "Kitchen timer",
  pv_page_stopwatch: "Stopwatch",
  pv_page_wakeups: "Alarm clocks",
  pv_page_screensaver: "Screensaver",
  pv_page_climate: "Climate",
  pv_page_media: "Media",
  pv_page_alarm: "Alarm",
  pv_page_details: "Details",
  pv_page_cover: "Curtains and screens",
  pv_page_homebuttons: "Home buttons",
  f_date_format: "Date format",
  f_time_format: "Time format",
  f_compact_unit_display: "Compact units (21\u00b0C)",
  f_weather_entity: "Weather",
  f_outdoor_temp_entity: "Outdoor temperature",
  f_indoor_temp_entity: "Indoor temperature",
  f_show_outdoor_temp: "Show outdoor temperature",
  f_show_indoor_temp: "Show indoor temperature",
  f_weather_forecast_max_first: "Weather pages: maximum temperature first",
  f_home_values: "Values (max. 4)",
  f_chips: "Chips (max. 7)",
  f_label: "Page title",
  f_buttons: "Buttons (max. 8)",
  too_many: "Too many: at most {n}.",
  s_compact: "compact units",
  s_weather_auto: "weather: first one found",
  s_values: "{n} values",
  s_values_one: "{n} value",
  s_chips: "{n} chips",
  s_chips_one: "{n} chip",
  s_no_chips: "No chips",
  s_buttons: "{n} buttons",
  s_buttons_one: "{n} button",
  s_no_buttons: "No buttons",
  s_outdoor_off: "outdoor temperature hidden",
  s_indoor_off: "indoor temperature hidden",
  own: "Own setting for this panel",
  own_hint: "Off: this card follows the profile.",
  from_profile: "From profile",
  own_chip: "Own setting",
  own_pages_hint: "The four button pages are one setting: an own setting covers all four.",
  profile_panels_none: "No panel uses this profile yet.",
  panel_profile: "Profile",
  panel_area: "Area",
  area_choose: "Choose an area",
  area_saved: "Area changed in Home Assistant.",
  area_switch_title: "The panel gets the profile {profile}",
  area_switch: "{area} is a room of the profile {profile}. With this area the panel gets that profile, with its buttons and other settings. The panel keeps its own settings.",
  area_confirm: "Change area and profile",
  reset_open: "Reset panel (empty everything)",
  reset_title: "Reset {name}?",
  reset_what: "All settings of this panel are cleared: buttons, chips, values, pages, lists, thermostat, alarm, QR code, theme and screen times. Only the language stays. The panel then only shows the time and the date.",
  reset_profile: "The panel leaves the profile {profile}. That profile and other panels do not change. You can pick the profile again in the Overview tab.",
  reset_undo: "The panel's own settings cannot be brought back.",
  reset_yes: "Yes, clear everything",
  reset_done: "{name} is empty.",
  old_title: "Delete the profile {name} of NSPanel Easy?",
  old_new: "This panel now runs the custom firmware. A new profile replaces the old one, with everything that works on this firmware: buttons, chips, values, lists and names.",
  old_other: "This panel now runs the custom firmware. It gets the profile {profile}, with its buttons and other settings, instead of those of {name}.",
  old_lost: "This is lost: {what}.",
  old_lost_utilities: "the empty utilities page",
  old_lost_looks: "colours, letter sizes and icons of NSPanel Easy",
  old_lost_climate: "settings of the climate page of NSPanel Easy",
  old_lost_behavior: "waiting times and other fine-tuning of NSPanel Easy",
  old_lost_blueprint: "the kept copy of the blueprint automation",
  old_move: "These panels get the new profile too: {panels}.",
  old_stays: "The profile {name} is not deleted, because it is still used by: {panels}.",
  old_undo: "Deleting cannot be undone.",
  old_to: "Profile for this panel",
  old_to_new: "New profile, with what still works",
  old_keep: "No, keep it",
  old_delete: "Yes, delete the old profile",
  old_switch: "Change the profile",
  old_done: "Old profile deleted.",
  old_kept: "The profile stays. You will not be asked again.",
  rc_follows: "RoomControl: follows the choice in the General tab.",
  rc_needs_area: "{parts}: these need an area, and this panel has none.",
  panel_floor: "Floor",
  panel_state: "Status",
  panel_compat: "Compatibility",
  edit_profile: "Edit profile",
  new_profile: "New profile",
  new_profile_name: "Name of the new profile",
  template: "Template",
  template_empty: "Empty profile",
  template_area: "Fill from area",
  template_no_area: "No area",
  template_living_room: "Living room",
  template_bedroom: "Bedroom",
  template_kitchen: "Kitchen",
  template_hallway: "Hallway",
  template_bathroom: "Bathroom",
  template_office: "Office",
  template_devices: "Found {n} devices: {list}.",
  template_no_devices: "No devices found in this area.",
  template_buttons: "{n} buttons on {pages} pages",
  template_buttons_one: "{n} buttons on 1 page",
  template_chips: "{n} chips",
  template_chip: "1 chip",
  template_climate: "climate",
  template_temperature: "temperature sensor",
  template_wake: "motion sensor to wake up",
  template_fills: "The profile gets: {list}.",
  template_nothing: "The template finds nothing to fill in this area.",
  template_suggested: "Room type chosen to fit the area.",
  create: "Create",
  profile_changed: "Profile changed. The panel fetches its new settings.",
  read_only: "Only administrators can change settings.",
  not_found: "Not found. It may have been removed.",
});
Object.assign(TEXTS.nl, {
  pv_title: "Live voorbeeld",
  pv_page_home: "Home",
  pv_page_buttons: "Knoppen {n}",
  pv_compare: "Vergelijk",
  pv_now: "Nu",
  pv_change: "Met je wijziging",
  pv_hint: "Tik op een knop, chip of waarde om de instelling te openen. Swipe om naar een andere pagina te gaan.",
  pv_note: "Indeling van NSPanel Easy {release}; lettertypen en knopafbeeldingen lijken, maar zijn niet exact.",
  pv_note_custom: "Indeling van de eigen firmware {release}; lettertypen lijken, maar zijn niet exact. De pagina's met entiteiten, de hulpprogramma's, de QR-code, een grafiek of een melding worden nog niet getekend.",
  pv_no_layout: "De schermindeling van de eigen firmware kon niet van GitHub gehaald worden.",
  pv_fw_easy: "NSPanel Easy",
  pv_fw_custom: "Eigen firmware",
  back: "Terug",
  unsaved: "Niet opgeslagen",
  save: "Opslaan",
  cancel: "Annuleren",
  saved_profile: "Profiel opgeslagen. De panelen halen de nieuwe instellingen zelf op, elk binnen 20 seconden.",
  x_home_buttons: "Startknoppen",
  x_home: "Startpagina",
  x_list: "Lijst {n}",
  x_offset_note: "Vanaf firmware 1.0.0 trekt het paneel zijn eigen warmte er zelf af (Self-heating). Was de correctie van de temperatuursensor daarvoor? Zet die dan weer op 0 zodra Self-heating een waarde heeft.",
  x_theme: "Thema, pagina's en tijden",
  x_climate: "Thermostaat",
  x_pull: "Thermostaat: van boven omlaag vegen",
  x_page: "Pagina",
  x_add_buttons: "Pagina met knoppen",
  x_add_list: "Lijst",
  x_page_name: "Naam van de pagina",
  x_page_empty: "Deze pagina komt op het paneel zodra er een knop op staat.",
  x_drop: "Pagina weghalen",
  x_first: "Plek 1 tot 6",
  x_second: "Plek 7 en 8",
  x_seventh: "Plek 7",
  x_key_left: "Linkerknop onder het scherm",
  x_key_right: "Rechterknop onder het scherm",
  x_key_relay: "Relais {n}",
  x_key_about: "Drukken: schakelen. Vasthouden: de pagina ervan, waar je een dimbare lamp met beide knoppen dimt. Eigen acties bij vasthouden komen daarvoor in de plaats.",
  outdated: "Deze pagina is van een andere versie dan NSPanel Control. Ververs de pagina. Blijft dit staan, herstart dan Home Assistant.",
  outdated_do: "Verversen",
  x_hint_tap: "Tik op een lege plek en kies wat daar komt.",
  x_hint_drag: "Sleep een knop om hem te verplaatsen, of van het scherm af om hem weg te halen.",
  x_hint_rc: "RoomControl vult deze pagina. Je kunt de knoppen verplaatsen en verbergen.",
  x_hint_list: "Maximaal 8 regels op deze pagina.",
  x_what: "Wat komt op plek {n}?",
  x_search: "Zoek in heel Home Assistant",
  x_no_hit: "Niets gevonden. Probeer een andere naam.",
  x_no_room: "Er is nog geen ruimte. Zoek wat je hier wilt zetten, of kies een ruimte op het tabblad Overzicht.",
  x_room_empty: "In deze ruimte is niets voor deze plek. Zoek in heel Home Assistant.",
  x_on_place: "op plek {n}",
  x_place: "plek {n}",
  x_place_up: "Plek {n}",
  x_empty_place: "Lege plek {n}",
  x_place_label: "Plek",
  x_swaps: "wisselt met {name}",
  x_to_page: "Naar de pagina {page}",
  x_tap: "Tik op een plek",
  x_tap_more: "Op een lege plek kies je wat er komt. Op een knop pas je hem aan.",
  x_other_item: "Iets anders kiezen",
  x_clear: "Plek leegmaken",
  x_hide: "Verbergen",
  x_show: "Tonen",
  x_up: "Omhoog",
  x_down: "Omlaag",
  x_extra: "Meer opties",
  x_from_rc: "Uit RoomControl",
  x_from_ha: "Uit Home Assistant",
  x_g_hidden: "Verborgen knoppen van RoomControl",
  x_g_values: "Metingen en sensoren",
  x_g_other: "Overig",
  x_g_device: "Instellingen en status van apparaten",
  x_g_lights: "Lampen",
  x_g_climate: "Klimaat",
  x_g_covers: "Zonwering en gordijnen",
  x_g_switches: "Stopcontacten en schakelaars",
  x_g_media: "Media",
  x_g_scenes: "Scènes en scripts",
  x_g_roomcontrol: "RoomControl",
  x_values: "Waarden onder de klok",
  x_add_value: "Waarde toevoegen",
  x_home_order: "Dit paneel heeft firmware ouder dan 1.0.1. Tot de update vult het de plekken op volgorde, zonder lege plek ertussen, en toont het hoogstens vier waarden.",
  x_fixed: "Vaste plekken",
  x_weather: "Weer",
  x_on: "Aan",
  x_off: "Uit",
  x_slot_in: "Binnentemperatuur",
  x_slot_qr: "QR-code",
  x_slot_alarm: "Alarm",
  x_short_qr: "QR",
  x_slot_chips: "Chips",
  x_short_chips: "Chips",
  x_about_chips: "Kleine icoontjes rechtsboven. Elk icoon heeft kleur zolang de entiteit aan is, en is anders grijs. Sleep om de volgorde te wijzigen: de eerste staat helemaal rechts.",
  x_short_alarm: "Alarm",
  x_about_qr: "Een knop op de startpagina die de QR-code opent, bijvoorbeeld voor de gasten-wifi.",
  x_about_alarm: "Het alarm dat je met dit paneel in- en uitschakelt.",
  x_about_climate: "Op het paneel open je de thermostaat door van boven omlaag te vegen. Kies je hier niets, dan is het die van RoomControl, als dat onderdeel aan staat.",
  x_climate_values: "Waarden bij de thermostaat (max. 3)",
  x_climate_note: "Alleen bij een thermostaat die je hier zelf kiest.",
  x_about_utilities: "De waarden van deze pagina staan in de kaarten onderaan. Na het weghalen kun je de pagina hier niet opnieuw toevoegen.",
  x_about_weather: "Het weer van nu, vandaag en de vier dagen erna, van de weerbron die je op de startpagina kiest. Je opent hem met een tik op het weer op de startpagina; vanaf firmware 1.0.3 zit hij niet meer tussen de pagina's waar je doorheen veegt. Haal je deze pagina weg, dan blijft het weer op de startpagina staan.",
  x_about_timer: "De kookwekker heeft een eigen pagina. De tijd stel je in op het paneel. Als de tijd om is, toont Home Assistant een melding.",
  x_timer_note: "In de lijst staan de telefoons en tablets met de app van Home Assistant.",
  x_about_stopwatch: "De stopwatch heeft een eigen pagina. Je start en stopt hem op het paneel.",
  x_about_wakeups: "De RoomControl-wekkers van de kamer van dit paneel. Je stelt ze in op het paneel. Haal je deze pagina weg, dan gaat een wekker nog steeds af op het paneel.",
  x_about_media: "Laat zien wat er speelt, met vorige, pauze, volgende en het volume. De pagina staat op het paneel zodra je een speler kiest.",
  x_about_list: "Een pagina met regels: van elke entiteit de naam en de stand.",
  x_rc_own: "Zelf indelen",
  x_rc_own_done: "Deze pagina is nu van jezelf en vult zich niet meer vanzelf.",
  x_rc_rooms: "Dit profiel is voor meer ruimtes, en elke ruimte vult deze pagina met eigen knoppen. Voeg een eigen pagina toe.",
  x_auto: "Pagina's die zichzelf vullen",
  x_auto_hint: "RoomControl vult deze. Tik om een onderdeel op het paneel te tonen of te verbergen.",
  x_hidden: "Verborgen knoppen",
  x_left_out: "{n} knoppen van RoomControl hebben geen plek: het paneel heeft 4 knoppenpagina's.",
  x_arrange: "Indelen: {part}",
  x_rc_room: "Kamer",
  x_rc_house: "Huis",
  x_rc_climate: "Klimaat",
  x_rc_energy: "Energie",
  x_rc_upcoming: "Straks",
  x_rc_departure: "Alles in orde?",
  x_rc_smoke: "Rookmelding",
  x_whole: "Hele paneel",
  x_times: "Eerst komt de screensaver, daarna gaat het scherm uit. De tijd van de screensaver is de kortste.",
  x_too_late: "De screensaver moet komen voordat het scherm uitgaat: kies een kortere tijd.",
  x_hw_bars: "Toon op de startpagina welke knop aan is",
  x_relay_note: "Zonder entiteit schakelt deze knop altijd zelf zijn relais, ook zonder Home Assistant. Met een entiteit schakelt hij het relais alleen als Home Assistant weg is, en alleen als dat hier aan staat (vanaf firmware 1.0.1).",
  x_other: "Tikken, datum en eenheden",
  x_wake_up_sensors: "Bewegingssensor",
  x_wake_note: "Het scherm gaat aan zodra de sensor beweging ziet. Na de gewone tijd gaat het weer uit, ook als er nog iemand is. Het alarm kies je op de startpagina, bij Alarm. Tikken op het scherm zet het altijd aan.",
  x_offline: "Het paneel is offline. Wijzigingen worden gestuurd als het terug is.",
  x_differs: "Wijkt af van profiel {profile}:",
  x_follow: "Profiel {profile} weer volgen",
  x_button_pages: "Knoppenpagina's",
  x_lists: "Lijsten",
  x_scope: "Geldt voor",
  x_scope_panel: "alleen {name}",
  x_scope_profile: "profiel {profile} ({n} panelen)",
  x_scope_profile_one: "profiel {profile} ({n} paneel)",
  saved_panel: "Paneel opgeslagen. Het haalt de nieuwe instellingen zelf op, binnen 20 seconden.",
  save_failed: "Opslaan mislukt: {error}",
  unsaved_first: "Sla je wijzigingen eerst op of annuleer ze.",
  tab_settings: "Instellingen",
  tab_panels: "Panelen",
  tab_panel_overview: "Overzicht",
  profile_name: "Naam",
  rooms: "Ruimtes",
  rooms_none: "Geen ruimte",
  rooms_add: "Ruimte toevoegen",
  rooms_hint: "Een paneel in een van deze ruimtes krijgt dit profiel: bij het instellen, en als het hierheen verhuist uit een ruimte met een ander ruimteprofiel. Een ruimte hoort bij \u00e9\u00e9n profiel.",
  remove: "Verwijderen",
  search_settings: "Zoek een instelling, bijv. chips of weer",
  card_datetime: "Datum en tijd",
  card_home: "Home-pagina",
  card_chips: "Chips",
  card_buttons: "Knoppenpagina {n}",
  card_entities: "Entiteitpagina {n}",
  card_entity_options: "Entiteitpagina's: weergave",
  card_qrcode: "QR-code",
  card_page_values: "Waarden klimaat- en boilerpagina",
  card_custom: "Eigen firmware",
  f_custom_theme: "Thema (eigen firmware)",
  f_custom_language: "Namen van dagen en maanden",
  f_custom_brightness: "Helderheid scherm",
  f_custom_sleep_s: "Scherm uit na (0 = nooit)",
  f_custom_idle_s: "Screensaver na (0 = uit)",
  f_custom_night_brightness: "Helderheid 's nachts",
  f_custom_night_from: "Nacht vanaf (gelijk aan tot = geen nacht)",
  f_custom_night_to: "Nacht tot",
  f_custom_night_alarm: "Dimmen als het gekozen alarm op Armed Home of Armed Night staat. Firmware vanaf 0.12.4: naar \"Display brightness dimmed\" van het paneel zelf; ouder: naar de helderheid 's nachts",
  f_custom_no_wake_alarm: "Niet aangaan bij beweging als het alarm op Armed Home of Armed Night staat",
  f_custom_weather: "Weerpagina",
  f_custom_timer: "Kookwekkerpagina",
  f_custom_timer_phones: "Tijd is om: melding op deze telefoons",
  f_custom_stopwatch: "Stopwatchpagina (firmware 0.13.0)",
  f_custom_wakeups: "Wekkerpagina: de RoomControl-wekkers van de kamer van het paneel (firmware 0.13.0)",
  f_custom_roomcontrol: "RoomControl op het paneel (niet gewijzigd: zoals op het tabblad Algemeen)",
  o_rc_room: "Kamer: lampen, gordijnen, ventilator, schema, Dim en overnemen",
  o_rc_house: "Huis: alles dim, verlof, vakantie en later thuis",
  o_rc_climate: "Klimaat: de thermostaat van de kamer (als er geen hoofdklimaat is gekozen) en de airco's",
  o_rc_energy: "Energie, als de pagina hulpprogramma's uit staat",
  o_rc_upcoming: "Straks: wat RoomControl gaat doen",
  o_rc_departure: "Alles in orde?: wat nog open of aan staat",
  o_rc_smoke: "Een melding bij rook",
  f_custom_thermostat_relay: "Thermostaat op het paneel schakelt",
  o_thermo_none: "Niets (geen thermostaat)",
  o_thermo_relay1: "Relais 1",
  o_thermo_relay2: "Relais 2",
  f_custom_temp_offset: "Correctie temperatuursensor",
  f_custom_alarm_entity: "Alarm",
  f_custom_alarm_button: "Knop op de startpagina die de alarmpagina opent (firmware 0.13.22); werkt met een gekozen alarm. Staat de QR-knop ook aan, dan toont het paneel twee kleine iconen zonder naam",
  f_custom_alarm_button_name: "Naam op de knop (leeg: Alarm)",
  f_custom_media_entity: "Mediapagina: mediaspeler (firmware 0.12.0)",
  f_custom_alarm_exit_s: "Vertraging bij inschakelen (aftellen)",
  f_custom_alarm_entry_s: "Vertraging bij binnenkomst (aftellen)",
  f_custom_home_after_s: "Vanzelf terug naar de startpagina na (0 = nooit)",
  o_lang_en: "Engels",
  o_lang_nl: "Nederlands",
  o_theme_default_dark: "Donkerblauw",
  o_theme_graphite: "Grafiet (standaard, donker)",
  o_theme_linen: "Linnen (wit paneel)",
  o_theme_frost: "Frost (wit paneel)",
  o_theme_sage: "Salie (wit paneel)",
  o_theme_light: "Licht (wit paneel)",
  o_theme_light_blue: "Lichtblauw (wit paneel)",
  o_theme_sand: "Zand (wit paneel)",
  o_theme_canal_houses: "Straat in de avond (achtergrond)",
  o_theme_polder: "Polder bij zonsondergang (achtergrond)",
  o_theme_horizon: "Horizon (achtergrond)",
  o_theme_contours: "Hoogtelijnen (achtergrond)",
  o_theme_dunes: "Duinen (achtergrond, wit paneel)",
  card_system: "Systeem",
  f_climate_values: "Waarden klimaatpagina (max. 4)",
  f_water_heater_values: "Waarden boilerpagina (max. 4)",
  f_humidifier_values: "Waarden luchtbevochtigerpagina (max. 4)",
  f_indoor_temp_icon: "Icoon binnentemperatuur",
  f_indoor_temp_icon_color: "Kleur icoon binnentemperatuur",
  f_sun_zone: "Zone voor zonsopgang en -ondergang (leeg = thuis)",
  f_automation_button_action: "Een knop met een automatisering",
  f_icon_color_on: "Icoonkleur bij aan (als niets anders die bepaalt)",
  f_icon_color_off: "Icoonkleur bij uit",
  f_details_debounce_ms: "Detailpagina's: minimale tijd tussen hertekenen",
  f_details_interval_s: "Detailpagina's: toch hertekenen na",
  f_media_interval_ms: "Mediaspelerpagina: bevragen elke",
  f_media_delay_ms: "Mediaspelerpagina: wachten na bevragen",
  o_f_label_color: "Tekstkleur",
  o_auto_toggle: "Zet de automatisering aan of uit",
  o_auto_trigger: "Voert de automatisering uit",
  s_home_zone: "thuiszone",
  card_home_buttons: "Knoppen startpagina",
  card_hardware: "Hardwareknoppen en relais",
  card_display: "Kleuren, eenheden en lettergroottes",
  f_home_buttons: "Knoppen (max. 7, op volgorde)",
  f_home_buttons_font: "Icoongrootte",
  f_hw_left: "Linkerknop",
  f_hw_right: "Rechterknop",
  f_hw_bars_pages: "Pagina's met de knopbalken",
  f_hw_labels_pages: "Pagina's met de knoplabels",
  f_hw_bar_color_on: "Balkkleur aan",
  f_hw_bar_color_off: "Balkkleur uit",
  f_hw_relay1_fallback: "Relais 1: lokaal schakelen als Home Assistant weg is",
  f_hw_relay2_fallback: "Relais 2: lokaal schakelen als Home Assistant weg is",
  f_hw_relay1_icon: "Chip-icoon relais 1",
  f_hw_relay2_icon: "Chip-icoon relais 2",
  f_hw_relay1_icon_color: "Chipkleur relais 1",
  f_hw_relay2_icon_color: "Chipkleur relais 2",
  f_date_color: "Kleur datum",
  f_time_color: "Kleur tijd",
  f_temperature_unit: "Temperatuureenheid",
  f_decimal_separator: "Decimaalteken",
  f_housing_color: "Kleur paneel (behuizing)",
  o_black: "Zwart",
  o_white: "Wit",
  f_button_icon_size: "Icoongrootte op knoppenpagina's",
  f_button_back_font: "Grootte terugknop",
  f_climate_button_font: "Grootte knoppen klimaatpagina",
  f_entities_icon: "Icoon entiteitpagina's op de startpagina",
  f_entities_icon_color: "Kleur daarvan",
  o_f_entity: "Entiteit",
  o_f_name: "Naam",
  o_f_icon: "Icoon",
  o_f_icon_color: "Icoonkleur",
  o_f_confirm: "Om bevestiging vragen",
  o_f_state_entity: "Stand van een andere entiteit",
  o_f_action: "Eigen acties bij tikken (extra)",
  o_f_hold_action: "Eigen acties bij vasthouden",
  o_f_label_type: "Label",
  o_f_color: "Labelkleur",
  o_f_bar_always_visible: "Balk altijd tonen",
  o_f_hold_select: "Bij vasthouden (default: detailpagina; custom: eigen acties)",
  o_f_click_action: "Eigen acties bij klikken (extra)",
  o_f_double_click_action: "Eigen acties bij dubbelklikken",
  s_left: "links",
  s_right: "rechts",
  card_home_value: "Startwaarde {n}",
  f_hv_name: "Naam (custom firmware)",
  f_hv_icon: "Icoon",
  f_hv_icon_color: "Icoonkleur",
  f_hv_label_color: "Tekstkleur",
  f_hv_graph: "Grafiek van de laatste 24 uur bij tikken (sensoren met een state class)",
  f_hv_graph_min: "Minimum grafiek (leeg = automatisch)",
  f_hv_graph_max: "Maximum grafiek (leeg = automatisch)",
  f_outdoor_temp_color: "Kleur buitentemperatuur",
  f_indoor_temp_color: "Kleur binnentemperatuur",
  s_graph: "grafiek",
  s_hv_empty: "kies eerst de waarde op de kaart Home-pagina",
  card_utilities: "Hulpmiddelenpagina",
  card_utilities_grid: "Hulpmiddelen: net",
  card_utilities_home: "Hulpmiddelen: huis",
  card_ut_group: "Hulpmiddelen: groep {n}",
  f_ut_enabled: "Hulpmiddelenicoon op de startpagina tonen",
  f_ut_title: "Paginatitel",
  f_ut_page_icon: "Paginaicoon",
  f_ut_home_icon: "Icoon op de startpagina",
  f_ut_home_icon_color: "Kleur van het icoon op de startpagina",
  f_ut_cursor_width: "Breedte van de stroomcursor (255 = standaard paneel)",
  f_ut_label: "Label",
  f_ut_icon: "Icoon",
  f_ut_value1: "Waarde 1",
  f_ut_value2: "Waarde 2",
  f_ut_color: "Kleur",
  f_ut_line_ref: "Stroomrichting volgens (positief of negatief)",
  f_ut_line_inverted: "Stroomrichting omdraaien",
  s_ut_on: "icoon op de startpagina",
  s_ut_off: "uit",
  s_ut_groups: "{n} groepen met waarden",
  s_ut_groups_one: "{n} groep met waarden",
  s_no_values: "geen waarden",
  card_panel_parts: "Paneelsensor, relais en thermostaat",
  f_temp_calibration_entity: "Kalibratiereferentie voor de temperatuursensor van het paneel",
  f_thermostat_use_temp_reference: "Eigen thermostaat regelt op de referentie",
  f_relay1_entity: "Entiteit relais 1 (alleen als hernoemd)",
  f_relay2_entity: "Entiteit relais 2 (alleen als hernoemd)",
  f_thermostat_entity: "Entiteit eigen thermostaat (alleen als hernoemd)",
  f_climate_buttons: "Knoppen klimaatpagina (max. 2)",
  s_calibrated: "gekalibreerd op",
  s_not_calibrated: "geen kalibratie",
  s_overrides: "eigen entiteiten ingesteld",
  card_screensaver: "Screensaver",
  card_notification: "Meldingsicoon",
  card_home_display: "Startpagina: weergave",
  f_ss_show_time: "Tijd tonen tijdens slapen",
  f_ss_time_font: "Lettergrootte tijd",
  f_ss_time_color: "Kleur tijd",
  f_ss_background: "Achtergrondkleur",
  f_wake_up_sensors: "Wek-sensoren (paneel blijft aan zolang er een aan is)",
  f_nt_icon: "Icoon",
  f_nt_color_read: "Kleur gelezen",
  f_nt_color_unread: "Kleur ongelezen",
  f_chip_font: "Grootte chip-iconen",
  f_outdoor_temp_font: "Lettergrootte buitentemperatuur",
  f_unavailable_behavior: "Onbeschikbare knoppen",
  f_values_hide_zero: "Waarden van nul verbergen",
  f_chip_calendar_lead: "Agendachips: vooraf tonen (minuten)",
  o_unav_off: "Als uit tonen",
  o_unav_grey: "Grijs",
  o_unav_hide: "Verbergen",
  s_ss_time: "tijd tijdens slapen",
  s_ss_dark: "donker tijdens slapen",
  s_wake_up: "{n} wek-sensoren",
  s_wake_up_one: "{n} wek-sensor",
  s_hide_zero: "nullen verborgen",
  o_px16: "16 px",
  o_px18: "18 px",
  o_px22: "22 px",
  o_px24: "24 px",
  o_px26: "26 px",
  o_px32: "32 px",
  o_px36: "36 px",
  o_px48: "48 px",
  o_px72: "72 px",
  o_px112: "112 px",
  o_px188: "188 px",
  card_tap: "Tikken op een knop",
  card_climate: "Klimaat",
  f_climate_entity: "Hoofdklimaat (chip en klimaatpagina)",
  f_climate_chip_visibility: "Klimaatchip",
  o_chip_active: "Alleen tijdens verwarmen, koelen, ...",
  o_chip_always: "Altijd",
  o_chip_never: "Nooit",
  s_no_climate: "Geen klimaat",
  f_button_tap_behavior: "Een tik (lang drukken opent altijd de detailpagina)",
  s_tap_toggle: "tik schakelt, lang drukken opent details",
  o_tap_toggle: "Schakelen (aan/uit, open/dicht)",
  o_tap_details: "Detailpagina openen als er iets in te stellen is",
  s_tap_details: "tik opent details als er iets in te stellen is",
  f_entities: "Entiteiten (max. 8)",
  f_entity_pages_alignment: "Uitlijning waarde (0 rechts, 1 midden, 2 links)",
  f_entity_pages_show_icons: "Iconen tonen",
  f_qr_title: "Titel",
  f_qr_value: "Vaste waarde (tekst of URL)",
  f_qr_entity: "Entiteit (de waarde daarvan gaat voor)",
  f_qr_home_button: "Knop op de startpagina, met de titel (eigen firmware 0.13.6). Vanaf 0.13.9 zit de QR-code dan niet meer tussen de swipepagina's",
  s_entities: "{n} entiteiten",
  s_entities_one: "{n} entiteit",
  s_no_entities: "Geen entiteiten",
  s_no_icons: "geen iconen",
  s_qrcode_on: "QR-code aan",
  s_qrcode_off: "Geen QR-code",
  own_entity_pages_hint: "De vier entiteitpagina's zijn samen \u00e9\u00e9n instelling: een eigen instelling geldt voor alle vier.",
  pv_page_entities: "Entiteiten {n}",
  pv_page_weather: "Weer",
  pv_page_utilities: "Hulpprogramma's",
  pv_page_qrcode: "QR-code",
  pv_page_timer: "Kookwekker",
  pv_page_stopwatch: "Stopwatch",
  pv_page_wakeups: "Wekkers",
  pv_page_screensaver: "Screensaver",
  pv_page_climate: "Klimaat",
  pv_page_media: "Media",
  pv_page_alarm: "Alarm",
  pv_page_details: "Details",
  pv_page_cover: "Gordijnen en screens",
  pv_page_homebuttons: "Knoppen van home",
  f_date_format: "Datumnotatie",
  f_time_format: "Tijdnotatie",
  f_compact_unit_display: "Compacte eenheden (21\u00b0C)",
  f_weather_entity: "Weer",
  f_outdoor_temp_entity: "Buitentemperatuur",
  f_indoor_temp_entity: "Binnentemperatuur",
  f_show_outdoor_temp: "Buitentemperatuur tonen",
  f_show_indoor_temp: "Binnentemperatuur tonen",
  f_weather_forecast_max_first: "Weerpagina's: hoogste temperatuur eerst",
  f_home_values: "Waarden (max. 4)",
  f_chips: "Chips (max. 7)",
  f_label: "Paginatitel",
  f_buttons: "Knoppen (max. 8)",
  too_many: "Te veel: maximaal {n}.",
  s_compact: "compacte eenheden",
  s_weather_auto: "weer: de eerste die er is",
  s_values: "{n} waarden",
  s_values_one: "{n} waarde",
  s_chips: "{n} chips",
  s_chips_one: "{n} chip",
  s_no_chips: "Geen chips",
  s_buttons: "{n} knoppen",
  s_buttons_one: "{n} knop",
  s_no_buttons: "Geen knoppen",
  s_outdoor_off: "buitentemperatuur verborgen",
  s_indoor_off: "binnentemperatuur verborgen",
  own: "Eigen instelling voor dit paneel",
  own_hint: "Uit: deze kaart volgt het profiel.",
  from_profile: "Van profiel",
  own_chip: "Eigen instelling",
  own_pages_hint: "De vier knoppenpagina's zijn samen \u00e9\u00e9n instelling: een eigen instelling geldt voor alle vier.",
  profile_panels_none: "Nog geen paneel gebruikt dit profiel.",
  panel_profile: "Profiel",
  panel_area: "Ruimte",
  area_choose: "Ruimte kiezen",
  area_saved: "Ruimte gewijzigd in Home Assistant.",
  area_switch_title: "Het paneel krijgt het profiel {profile}",
  area_switch: "{area} is een ruimte van het profiel {profile}. Met deze ruimte krijgt het paneel dat profiel, met de knoppen en andere instellingen ervan. De eigen instellingen van het paneel blijven.",
  area_confirm: "Ruimte en profiel wijzigen",
  reset_open: "Paneel resetten (alles leeg)",
  reset_title: "{name} resetten?",
  reset_what: "Alle instellingen van dit paneel worden gewist: knoppen, chips, waarden, pagina's, lijsten, thermostaat, alarm, QR-code, thema en schermtijden. Alleen de taal blijft. Het paneel toont daarna alleen de tijd en de datum.",
  reset_profile: "Het paneel gaat uit het profiel {profile}. Dat profiel en andere panelen veranderen niet. Je kunt het profiel weer kiezen op het tabblad Overzicht.",
  reset_undo: "De eigen instellingen van het paneel kun je niet terughalen.",
  reset_yes: "Ja, alles wissen",
  reset_done: "{name} is leeg.",
  old_title: "Profiel {name} van NSPanel Easy verwijderen?",
  old_new: "Dit paneel draait nu op de eigen firmware. Er komt een nieuw profiel voor in de plaats, met alles wat op deze firmware werkt: knoppen, chips, waarden, lijsten en namen.",
  old_other: "Dit paneel draait nu op de eigen firmware. Het krijgt het profiel {profile}, met de knoppen en andere instellingen daarvan, in plaats van die van {name}.",
  old_lost: "Dit vervalt: {what}.",
  old_lost_utilities: "de lege hulpmiddelenpagina",
  old_lost_looks: "kleuren, lettergroottes en iconen van NSPanel Easy",
  old_lost_climate: "instellingen van de klimaatpagina van NSPanel Easy",
  old_lost_behavior: "wachttijden en andere fijnafstelling van NSPanel Easy",
  old_lost_blueprint: "de bewaarde kopie van de blueprint-automatisering",
  old_move: "Deze panelen krijgen het nieuwe profiel ook: {panels}.",
  old_stays: "Het profiel {name} wordt niet verwijderd, want het is nog in gebruik bij: {panels}.",
  old_undo: "Verwijderen kan niet ongedaan worden gemaakt.",
  old_to: "Profiel voor dit paneel",
  old_to_new: "Nieuw profiel, met wat nog werkt",
  old_keep: "Nee, zo laten",
  old_delete: "Ja, oud profiel verwijderen",
  old_switch: "Profiel wijzigen",
  old_done: "Oud profiel verwijderd.",
  old_kept: "Het profiel blijft. Deze vraag komt niet terug.",
  rc_follows: "RoomControl: volgt de keuze op het tabblad Algemeen.",
  rc_needs_area: "{parts}: hiervoor is een ruimte nodig, en dit paneel heeft er geen.",
  panel_floor: "Etage",
  panel_state: "Status",
  panel_compat: "Compatibiliteit",
  edit_profile: "Profiel bewerken",
  new_profile: "Nieuw profiel",
  new_profile_name: "Naam van het nieuwe profiel",
  template: "Sjabloon",
  template_empty: "Leeg profiel",
  template_area: "Vullen uit ruimte",
  template_no_area: "Geen ruimte",
  template_living_room: "Woonkamer",
  template_bedroom: "Slaapkamer",
  template_kitchen: "Keuken",
  template_hallway: "Hal",
  template_bathroom: "Badkamer",
  template_office: "Werkkamer",
  template_devices: "{n} apparaten gevonden: {list}.",
  template_no_devices: "Geen apparaten gevonden in deze ruimte.",
  template_buttons: "{n} knoppen op {pages} pagina's",
  template_buttons_one: "{n} knoppen op 1 pagina",
  template_chips: "{n} chips",
  template_chip: "1 chip",
  template_climate: "klimaat",
  template_temperature: "temperatuursensor",
  template_wake: "bewegingssensor om te wekken",
  template_fills: "Het profiel krijgt: {list}.",
  template_nothing: "Het sjabloon vindt niets om in te vullen in deze ruimte.",
  template_suggested: "Ruimtetype gekozen dat bij de ruimte past.",
  create: "Maken",
  profile_changed: "Profiel gewijzigd. Het paneel haalt zijn nieuwe instellingen op.",
  read_only: "Alleen beheerders kunnen instellingen wijzigen.",
  not_found: "Niet gevonden. Misschien is het verwijderd.",
});

const DATE_FORMATS = ["%A, %d.%m", "%A, %d %B", "%a, %d %b", "%A, %d/%m", "%a, %d.%m.%Y"];
const TIME_FORMATS = ["%H:%M", "%-I:%M %p"];
const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

/** Entity ids of a list of {entity} items. */
const ids = (items) => (items || []).map((i) => i.entity).filter(Boolean);
/** Back to {entity} items, keeping the extra fields of items that stay. */
const items = (old, entities) => (entities || []).map((e) => (old || []).find((o) => o.entity === e) || { entity: e });
const page = (s, n) => {
  s.button_pages = s.button_pages || [];
  while (s.button_pages.length < n) s.button_pages.push({ label: "", buttons: [] });
  return s.button_pages[n - 1];
};

const epage = (s, n) => {
  s.entity_pages = s.entity_pages || [];
  while (s.entity_pages.length < n) s.entity_pages.push({ label: "", entities: [] });
  return s.entity_pages[n - 1];
};
const qr = (s) => (s.qrcode = s.qrcode || {});
const sub = (s, key) => (s[key] = s[key] || {});
/** An RGB colour from the colour selector, or from "r, g, b" typed in a plain input. */
const rgb = (v) => {
  const parts = Array.isArray(v) ? v : String(v ?? "").split(",");
  const nums = parts.map((x) => Number(String(x).trim()));
  return nums.length === 3 && nums.every((n) => Number.isFinite(n) && n >= 0 && n <= 255) ? nums.map(Math.round) : undefined;
};
const nested = (key, sub_key, field_key, selector, fallback) => ({
  key: field_key,
  selector,
  get: (s) => s[key]?.[sub_key] ?? fallback,
  set: (s, v) => {
    const value = selector.color_rgb ? rgb(v) : selector.boolean ? Boolean(v) : v;
    if (value === undefined || value === "" || value === null) delete sub(s, key)[sub_key];
    else sub(s, key)[sub_key] = value;
  },
});
const UTILITY_GROUPS = ["grid", "home", "group01", "group02", "group03", "group04", "group05", "group06"];
const UTILITY_DEFAULTS = { grid: { label: "Grid", icon: "mdi:transmission-tower" }, home: { label: "Home", icon: "mdi:home-lightning-bolt-outline" } };
/** A field of one utilities group (settings.utilities.groups.<name>.<key>). */
const utilityField = (name, key, selector) => ({
  key: `ut_${key}`,
  selector,
  get: (s) => s.utilities?.groups?.[name]?.[key] ?? (key === "color" ? [192, 192, 192] : UTILITY_DEFAULTS[name]?.[key] ?? (selector.boolean ? false : selector.entity ? null : "")),
  set: (s, v) => {
    const groups = (sub(s, "utilities").groups = s.utilities.groups || {});
    const group = (groups[name] = groups[name] || {});
    const value = selector.color_rgb ? rgb(v) : selector.boolean ? Boolean(v) : v;
    if (value === undefined || value === null || (value === "" && key !== "label") || value === false) delete group[key];
    else group[key] = value;
    if (!Object.keys(group).length) delete groups[name];
  },
});
/** A field of home value n (settings.home_values[n - 1].<key>); only when that value has an entity. */
const homeValueField = (n, key, selector, fallback) => ({
  key: `hv_${key}`,
  selector,
  get: (s) => s.home_values?.[n - 1]?.[key] ?? fallback,
  set: (s, v) => {
    const item = s.home_values?.[n - 1];
    if (!item) return;
    const value = selector.color_rgb ? rgb(v) : selector.boolean ? Boolean(v) : v;
    if (value === undefined || value === null || value === "" || value === false) delete item[key];
    else item[key] = value;
  },
});
const ACTION = { action: {} };
const COLOR = { color_rgb: {} };
const BUTTON_FIELDS = [
  ["entity", { entity: {} }, true],
  ["name", { text: {} }],
  ["icon", { icon: {} }],
  ["icon_color", COLOR],
  ["confirm", { boolean: {} }],
  ["state_entity", { entity: {} }],
  ["action", ACTION],
];
// Whether "on hold" says something else than its own actions do: only then the custom firmware's screen shows the choice
const holdDiffers = (button) => (button?.hold_select === "custom") !== Boolean(button?.hold_action?.length);
const HARDWARE_FIELDS = [
  ["entity", { entity: {} }],
  ["state_entity", { entity: {} }],
  ["label_type", { select: { options: ["Text", "Icon"], mode: "dropdown" } }],
  ["name", { text: {} }],
  ["icon", { icon: {} }],
  ["color", COLOR],
  ["bar_always_visible", { boolean: {} }],
  ["hold_select", { select: { options: ["default", "custom"], mode: "dropdown" } }],
  ["click_action", ACTION],
  ["double_click_action", ACTION],
  ["hold_action", ACTION],
];
const PAGE_OPTIONS = [
  "home",
  "buttonpage01,buttonpage02,buttonpage03,buttonpage04",
  "entitypage01,entitypage02,entitypage03,entitypage04",
  "notification",
  "qrcode",
  "screensaver",
  "settings",
  "utilities",
  "weather01,weather02,weather03,weather04,weather05",
  "alarm",
  "climate",
  "cover",
  "fan",
  "light",
  "media_player",
  "confirm",
  "keyb_num",
];
/** Drop empty values from an object item, so the settings stay small. */
const clean = (item) => Object.fromEntries(Object.entries(item || {}).filter(([, v]) => v !== "" && v !== null && v !== undefined && v !== false && !(Array.isArray(v) && !v.length)));
const hw = (s) => (s.hardware = s.hardware || {});
/** A select of whole numbers stored as numbers; labels name each option. */
const numberSelect = (key, options, fallback, labels) => ({
  key,
  selector: { select: { options: options.map(String), mode: "dropdown" } },
  labels,
  get: (s) => String(s[key] ?? fallback),
  set: (s, v) => (s[key] = Number(v ?? fallback)),
});
const nestedSelect = (key, sub_key, field_key, options, fallback, labels) => ({
  key: field_key,
  selector: { select: { options: options.map(String), mode: "dropdown" } },
  labels,
  get: (s) => String(s[key]?.[sub_key] ?? fallback),
  set: (s, v) => (sub(s, key)[sub_key] = Number(v ?? fallback)),
});

const plain = (key, selector) => ({ key, selector, get: (s) => s[key], set: (s, v) => (s[key] = v) });
const entity = (key, domain) => ({
  key,
  selector: { entity: domain ? { domain } : {} },
  get: (s) => s[key] || null,
  set: (s, v) => (s[key] = v || ""),
});
const entityList = (key, max) => ({
  key,
  max,
  selector: { entity: { multiple: true, reorder: true } },
  get: (s) => ids(s[key]),
  set: (s, v) => (s[key] = items(s[key], v)),
});

/** The group cards of the settings, with the setting keys they own. */
// Ready-made themes of the custom firmware (custom_firmware.THEMES); the light ones suit the white panel.
const CUSTOM_THEMES = ["graphite", "default-dark", "linen", "frost", "sage", "light", "light-blue", "sand", "canal-houses", "polder", "horizon", "contours", "dunes"];

const cardTitle = (t, card) => (card.n ? t._t(card.title || "card_buttons", { n: card.n }) : t._t(`card_${card.id}`));
// Where settings differ: one card per setting, all button pages together
const PART_TITLES = { button_pages: "x_button_pages", entity_pages: "x_lists" };
const partTitle = (t, card) => {
  const key = PART_TITLES[card.keys[0]] || { custom: "x_theme", home: "x_home" }[card.id];
  return key ? t._t(key) : cardTitle(t, card);
};
const cardsOf = (keys) => [...new Set([...keys].map((k) => CARDS.find((c) => c.keys.includes(k))).filter(Boolean))];

const CARDS = [
  {
    id: "datetime",
    icon: "mdi:clock-outline",
    tone: "info",
    keys: ["date_format", "time_format", "compact_unit_display"],
    fields: [
      plain("date_format", { select: { options: DATE_FORMATS, custom_value: true, mode: "dropdown" } }),
      plain("time_format", { select: { options: TIME_FORMATS, custom_value: true, mode: "dropdown" } }),
      plain("compact_unit_display", { boolean: {} }),
    ],
    summary: (s, t) => [s.date_format, s.time_format, s.compact_unit_display ? t._t("s_compact") : null],
  },
  {
    id: "home",
    icon: "mdi:home-outline",
    tone: "green",
    keys: ["weather_entity", "outdoor_temp_entity", "indoor_temp_entity", "show_outdoor_temp", "show_indoor_temp", "home_values", "custom_home_places", "weather_forecast_max_first", "outdoor_temp_color", "indoor_temp_color"],
    fields: [
      entity("weather_entity", "weather"),
      entity("outdoor_temp_entity", ["sensor", "weather"]),
      entity("indoor_temp_entity", ["sensor", "climate"]),
      plain("show_outdoor_temp", { boolean: {} }),
      plain("show_indoor_temp", { boolean: {} }),
      entityList("home_values", 4),
      plain("weather_forecast_max_first", { boolean: {} }),
      { ...plain("outdoor_temp_color", { color_rgb: {} }), get: (s) => s.outdoor_temp_color ?? [255, 255, 255], set: (s, v) => (s.outdoor_temp_color = rgb(v)) },
      { ...plain("indoor_temp_color", { color_rgb: {} }), get: (s) => s.indoor_temp_color ?? [255, 255, 255], set: (s, v) => (s.indoor_temp_color = rgb(v)) },
    ],
    summary: (s, t) => [
      s.weather_entity ? t._name(s.weather_entity) : t._t("s_weather_auto"),
      s.show_outdoor_temp === false ? t._t("s_outdoor_off") : null,
      s.show_indoor_temp === false ? t._t("s_indoor_off") : null,
      t._count("s_values", ids(s.home_values).length),
    ],
  },
  {
    id: "chips",
    icon: "mdi:dots-horizontal-circle-outline",
    tone: "purple",
    keys: ["chips"],
    fields: [entityList("chips", 7)],
    summary: (s, t) => {
      const chips = ids(s.chips);
      return chips.length ? [t._count("s_chips", chips.length), chips.slice(0, 3).map((e) => t._name(e)).join(", ")] : [t._t("s_no_chips")];
    },
  },
  ...[1, 2, 3, 4].map((n) => ({
    id: `buttons_${n}`,
    n,
    icon: "mdi:gesture-tap-button",
    tone: "on",
    keys: ["button_pages"],
    fields: [
      { key: "label", selector: { text: {} }, get: (s) => (s.button_pages?.[n - 1]?.label ?? ""), set: (s, v) => (page(s, n).label = v || "") },
      {
        key: "buttons",
        max: 8,
        object: { multiple: true, fields: BUTTON_FIELDS },
        selector: {},
        get: (s) => s.button_pages?.[n - 1]?.buttons || [],
        set: (s, v) => {
          const buttons = (Array.isArray(v) ? v : []).map((b) => (b?.entity ? clean(b) : {})).slice(0, 8);
          while (buttons.length && !buttons[buttons.length - 1].entity) buttons.pop(); // {} keeps a place empty (ADR 0045)
          page(s, n).buttons = buttons;
        },
      },
    ],
    summary: (s, t) => {
      const p = s.button_pages?.[n - 1];
      const count = ids(p?.buttons).length;
      return [p?.label || null, count ? t._count("s_buttons", count) : t._t("s_no_buttons")];
    },
  })),
  ...[1, 2, 3, 4].map((n) => ({
    id: `entities_${n}`,
    n,
    title: "card_entities",
    hint: "own_entity_pages_hint",
    icon: "mdi:format-list-bulleted-square",
    tone: "info",
    keys: ["entity_pages"],
    fields: [
      { key: "label", selector: { text: {} }, get: (s) => (s.entity_pages?.[n - 1]?.label ?? ""), set: (s, v) => (epage(s, n).label = v || "") },
      {
        key: "entities",
        max: 8,
        selector: { entity: { multiple: true } },
        get: (s) => ids(s.entity_pages?.[n - 1]?.entities),
        set: (s, v) => {
          const p = epage(s, n);
          p.entities = items(p.entities, v);
        },
      },
    ],
    summary: (s, t) => {
      const p = s.entity_pages?.[n - 1];
      const count = ids(p?.entities).length;
      return [p?.label || null, count ? t._count("s_entities", count) : t._t("s_no_entities")];
    },
  })),
  {
    id: "climate",
    icon: "mdi:thermostat",
    tone: "on",
    keys: ["climate_entity", "climate_chip_visibility", "climate_buttons"],
    fields: [
      entity("climate_entity", "climate"),
      {
        key: "climate_chip_visibility",
        selector: { select: { options: ["active_only", "always", "never"], mode: "dropdown" } },
        labels: { active_only: "o_chip_active", always: "o_chip_always", never: "o_chip_never" },
        get: (s) => s.climate_chip_visibility || "active_only",
        set: (s, v) => (s.climate_chip_visibility = v || "active_only"),
      },
      {
        key: "climate_buttons",
        object: { multiple: true, fields: [["entity", { entity: {} }, true], ["icon", { icon: {} }], ["icon_color", COLOR], ["hold_action", ACTION]] },
        selector: {},
        get: (s) => s.climate_buttons || [],
        set: (s, v) => (s.climate_buttons = (Array.isArray(v) ? v : []).map(clean).slice(0, 2)),
      },
    ],
    summary: (s, t) => [s.climate_entity ? t._name(s.climate_entity) : t._t("s_no_climate")],
  },
  {
    id: "tap",
    icon: "mdi:gesture-tap",
    tone: "on",
    keys: ["button_tap_behavior"],
    fields: [
      {
        key: "button_tap_behavior",
        selector: { select: { options: ["toggle", "details_when_adjustable"], mode: "dropdown" } },
        labels: { toggle: "o_tap_toggle", details_when_adjustable: "o_tap_details" },
        get: (s) => s.button_tap_behavior || "toggle",
        set: (s, v) => (s.button_tap_behavior = v || "toggle"),
      },
    ],
    summary: (s, t) => [t._t(s.button_tap_behavior === "details_when_adjustable" ? "s_tap_details" : "s_tap_toggle")],
  },
  {
    id: "entity_options",
    icon: "mdi:format-align-right",
    tone: "info",
    keys: ["entity_pages_alignment", "entity_pages_show_icons"],
    fields: [
      {
        key: "entity_pages_alignment",
        selector: { select: { options: ["0", "1", "2"], mode: "dropdown" } },
        get: (s) => String(s.entity_pages_alignment ?? 0),
        set: (s, v) => (s.entity_pages_alignment = Number(v) || 0),
      },
      plain("entity_pages_show_icons", { boolean: {} }),
    ],
    summary: (s, t) => [s.entity_pages_show_icons === false ? t._t("s_no_icons") : null],
  },
  {
    id: "qrcode",
    icon: "mdi:qrcode",
    tone: "purple",
    keys: ["qrcode"],
    fields: [
      { key: "qr_title", selector: { text: {} }, get: (s) => s.qrcode?.title ?? "", set: (s, v) => (qr(s).title = v || "") },
      { key: "qr_value", selector: { text: {} }, get: (s) => s.qrcode?.value ?? "", set: (s, v) => (qr(s).value = v || "") },
      { key: "qr_entity", selector: { entity: {} }, get: (s) => s.qrcode?.entity ?? "", set: (s, v) => (qr(s).entity = v || "") },
      { key: "qr_home_button", selector: { boolean: {} }, get: (s) => !!s.qrcode?.home_button, set: (s, v) => (qr(s).home_button = !!v) },
    ],
    summary: (s, t) => [s.qrcode?.value || s.qrcode?.entity ? s.qrcode.title || t._t("s_qrcode_on") : t._t("s_qrcode_off")],
  },
  {
    id: "panel_parts",
    icon: "mdi:thermometer-check",
    tone: "on",
    keys: ["temp_calibration_entity", "thermostat_use_temp_reference", "relay1_entity", "relay2_entity", "thermostat_entity"],
    fields: [
      entity("temp_calibration_entity", ["sensor", "climate"]),
      plain("thermostat_use_temp_reference", { boolean: {} }),
      entity("relay1_entity", "switch"),
      entity("relay2_entity", "switch"),
      entity("thermostat_entity", "climate"),
    ],
    summary: (s, t) => [
      s.temp_calibration_entity ? `${t._t("s_calibrated")} ${t._name(s.temp_calibration_entity)}` : t._t("s_not_calibrated"),
      s.relay1_entity || s.relay2_entity || s.thermostat_entity ? t._t("s_overrides") : null,
    ],
  },
  ...[1, 2, 3, 4, 5].map((n) => ({
    id: `home_value_${n}`,
    n,
    title: "card_home_value",
    icon: "mdi:numeric",
    tone: "green",
    keys: ["home_values"],
    fields: [
      homeValueField(n, "name", { text: {} }, ""),
      homeValueField(n, "icon", { icon: {} }, ""),
      homeValueField(n, "icon_color", { color_rgb: {} }, [200, 204, 200]),
      homeValueField(n, "label_color", { color_rgb: {} }, [200, 204, 200]),
      homeValueField(n, "graph", { boolean: {} }, false),
      homeValueField(n, "graph_min", { text: {} }, ""),
      homeValueField(n, "graph_max", { text: {} }, ""),
    ],
    summary: (s, t) => {
      const v = s.home_values?.[n - 1];
      return v ? [t._name(v.entity), v.graph ? t._t("s_graph") : null] : [t._t("s_hv_empty")];
    },
  })),
  {
    id: "home_buttons",
    icon: "mdi:gesture-tap-box",
    tone: "on",
    keys: ["home_buttons", "home_buttons_font"],
    fields: [
      {
        key: "home_buttons",
        object: { multiple: true, fields: [["entity", { entity: {} }], ["name", { text: {} }], ["icon", { icon: {} }], ["confirm", { boolean: {} }]] },
        selector: {},
        get: (s) => s.home_buttons || [],
        set: (s, v) => (s.home_buttons = (Array.isArray(v) ? v : []).map(clean).slice(0, 7)),
      },
      numberSelect("home_buttons_font", [7, 8], 8, { 7: "o_px24", 8: "o_px32" }),
    ],
    summary: (s, t) => [t._count("s_buttons", (s.home_buttons || []).filter((b) => b.entity).length)],
  },
  {
    id: "hardware",
    icon: "mdi:gesture-double-tap",
    tone: "on",
    keys: ["hardware"],
    fields: [
      { key: "hw_left", object: { fields: HARDWARE_FIELDS }, selector: {}, get: (s) => s.hardware?.left || {}, set: (s, v) => (hw(s).left = clean(v)) },
      { key: "hw_right", object: { fields: HARDWARE_FIELDS }, selector: {}, get: (s) => s.hardware?.right || {}, set: (s, v) => (hw(s).right = clean(v)) },
      {
        key: "hw_bars_pages",
        selector: { select: { options: PAGE_OPTIONS, multiple: true, mode: "list" } },
        get: (s) => s.hardware?.bars_pages ?? ["home"],
        set: (s, v) => (hw(s).bars_pages = Array.isArray(v) ? v : String(v || "").split(",").map((x) => x.trim()).filter(Boolean)),
      },
      {
        key: "hw_labels_pages",
        selector: { select: { options: PAGE_OPTIONS, multiple: true, mode: "list" } },
        get: (s) => s.hardware?.labels_pages ?? ["home"],
        set: (s, v) => (hw(s).labels_pages = Array.isArray(v) ? v : String(v || "").split(",").map((x) => x.trim()).filter(Boolean)),
      },
      nested("hardware", "bar_color_on", "hw_bar_color_on", COLOR, [31, 169, 255]),
      nested("hardware", "bar_color_off", "hw_bar_color_off", COLOR, [44, 44, 44]),
      nested("hardware", "relay1_fallback", "hw_relay1_fallback", { boolean: {} }, false),
      nested("hardware", "relay2_fallback", "hw_relay2_fallback", { boolean: {} }, false),
      nested("hardware", "relay1_icon", "hw_relay1_icon", { icon: {} }, "mdi:numeric-1-box-outline"),
      nested("hardware", "relay2_icon", "hw_relay2_icon", { icon: {} }, "mdi:numeric-2-box-outline"),
      nested("hardware", "relay1_icon_color", "hw_relay1_icon_color", COLOR, null),
      nested("hardware", "relay2_icon_color", "hw_relay2_icon_color", COLOR, null),
    ],
    summary: (s, t) => [
      s.hardware?.left?.entity ? `${t._t("s_left")} ${t._name(s.hardware.left.entity)}` : null,
      s.hardware?.right?.entity ? `${t._t("s_right")} ${t._name(s.hardware.right.entity)}` : null,
    ],
  },
  {
    id: "display",
    icon: "mdi:palette-outline",
    tone: "info",
    keys: ["date_color", "time_color", "temperature_unit", "decimal_separator", "housing_color", "button_icon_size", "button_back_font", "climate_button_font", "entities_icon", "entities_icon_color", "indoor_temp_icon", "indoor_temp_icon_color"],
    fields: [
      { ...plain("date_color", COLOR), get: (s) => s.date_color ?? [255, 255, 255], set: (s, v) => (s.date_color = rgb(v)) },
      { ...plain("time_color", COLOR), get: (s) => s.time_color ?? [255, 255, 255], set: (s, v) => (s.time_color = rgb(v)) },
      { key: "temperature_unit", selector: { select: { options: ["\u00b0C", "\u00b0F"], mode: "dropdown" } }, get: (s) => s.temperature_unit || "\u00b0C", set: (s, v) => (s.temperature_unit = v || "\u00b0C") },
      { key: "decimal_separator", selector: { select: { options: [".", ","], mode: "dropdown" } }, get: (s) => s.decimal_separator || ".", set: (s, v) => (s.decimal_separator = v || ".") },
      { key: "housing_color", selector: { select: { options: ["black", "white"], mode: "dropdown" } }, labels: { black: "o_black", white: "o_white" }, get: (s) => s.housing_color || "black", set: (s, v) => (s.housing_color = v || "black") },
      numberSelect("button_icon_size", [7, 8, 10], 8, { 7: "o_px24", 8: "o_px32", 10: "o_px48" }),
      numberSelect("button_back_font", [7, 8, 10], 8, { 7: "o_px24", 8: "o_px32", 10: "o_px48" }),
      numberSelect("climate_button_font", [7, 8, 10], 8, { 7: "o_px24", 8: "o_px32", 10: "o_px48" }),
      plain("indoor_temp_icon", { icon: {} }),
      { ...plain("indoor_temp_icon_color", COLOR), set: (s, v) => (s.indoor_temp_icon_color = rgb(v)) },
      plain("entities_icon", { icon: {} }),
      { ...plain("entities_icon_color", COLOR), set: (s, v) => (s.entities_icon_color = rgb(v)) },
    ],
    summary: (s) => [s.temperature_unit || "\u00b0C", `${s.decimal_separator || "."}`],
  },
  {
    id: "page_values",
    icon: "mdi:water-boiler",
    tone: "on",
    keys: ["climate_values", "water_heater_values", "humidifier_values"],
    fields: ["climate_values", "water_heater_values", "humidifier_values"].map((key) => ({
      key,
      object: { multiple: true, fields: [["entity", { entity: {} }], ["name", { text: {} }], ["icon", { icon: {} }], ["icon_color", COLOR], ["label_color", COLOR]] },
      selector: {},
      get: (s) => s[key] || [],
      set: (s, v) => (s[key] = (Array.isArray(v) ? v : []).map(clean).slice(0, 4)),
    })),
    summary: (s, t) => [t._count("s_values", ["climate_values", "water_heater_values", "humidifier_values"].reduce((n, k) => n + (s[k] || []).filter((v) => v.entity).length, 0))],
  },
  {
    // Only for panels with the NSPanel custom firmware (github.com/wizzard722/nspanel-custom-firmware).
    id: "custom",
    icon: "mdi:palette-swatch-outline",
    tone: "info",
    keys: ["custom_theme", "custom_language", "custom_sleep_s", "custom_brightness", "custom_home_after_s", "custom_idle_s", "custom_night_brightness", "custom_night_from", "custom_night_to", "custom_night_alarm", "custom_no_wake_alarm", "custom_weather", "custom_timer", "custom_timer_phones", "custom_stopwatch", "custom_wakeups", "custom_roomcontrol", "custom_roomcontrol_layout", "custom_thermostat_relay", "custom_temp_offset", "custom_media_entity", "custom_alarm_entity", "custom_alarm_button", "custom_alarm_button_name", "custom_alarm_exit_s", "custom_alarm_entry_s"],
    fields: [
      {
        key: "custom_theme",
        selector: { select: { options: CUSTOM_THEMES, mode: "dropdown" } },
        labels: Object.fromEntries(CUSTOM_THEMES.map((t) => [t, `o_theme_${t.replace("-", "_")}`])),
        get: (s) => (typeof s.custom_theme === "string" ? s.custom_theme : s.custom_theme?.base || "graphite"),
        set: (s, v) => (s.custom_theme = v || "graphite"),
      },
      {
        key: "custom_language",
        selector: { select: { options: ["en", "nl"], mode: "dropdown" } },
        labels: { en: "o_lang_en", nl: "o_lang_nl" },
        get: (s) => s.custom_language || "en",
        set: (s, v) => (s.custom_language = v || "en"),
      },
      { ...plain("custom_brightness", { number: { min: 1, max: 100, mode: "slider", unit_of_measurement: "%" } }), get: (s) => s.custom_brightness ?? 100 },
      { ...plain("custom_sleep_s", { number: { min: 0, max: 86400, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.custom_sleep_s ?? 60 },
      { ...plain("custom_idle_s", { number: { min: 0, max: 86400, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.custom_idle_s ?? 0 },
      { ...plain("custom_home_after_s", { number: { min: 0, max: 86400, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.custom_home_after_s ?? 60 },
      { ...plain("custom_night_brightness", { number: { min: 1, max: 100, mode: "slider", unit_of_measurement: "%" } }), get: (s) => s.custom_night_brightness ?? 20 },
      { ...plain("custom_night_from", { time: {} }), get: (s) => s.custom_night_from || "00:00" },
      { ...plain("custom_night_to", { time: {} }), get: (s) => s.custom_night_to || "00:00" },
      { ...plain("custom_night_alarm", { boolean: {} }), get: (s) => !!s.custom_night_alarm },
      { ...plain("custom_no_wake_alarm", { boolean: {} }), get: (s) => !!s.custom_no_wake_alarm },
      { ...plain("custom_weather", { boolean: {} }), get: (s) => s.custom_weather !== false },
      { ...plain("custom_timer", { boolean: {} }), get: (s) => !!s.custom_timer },
      {
        key: "custom_timer_phones",
        selector: { device: { multiple: true, filter: { integration: "mobile_app" } } },
        get: (s) => s.custom_timer_phones || [],
        set: (s, v) => (s.custom_timer_phones = (Array.isArray(v) ? v : []).filter(Boolean)),
      },
      { ...plain("custom_stopwatch", { boolean: {} }), get: (s) => !!s.custom_stopwatch },
      { ...plain("custom_wakeups", { boolean: {} }), get: (s) => !!s.custom_wakeups },
      {
        key: "custom_roomcontrol",
        selector: { select: { options: ROOMCONTROL_PARTS, multiple: true, mode: "list" } },
        labels: Object.fromEntries(ROOMCONTROL_PARTS.map((part) => [part, `o_rc_${part}`])),
        get: (s) => s.custom_roomcontrol ?? roomControlDefault,
        set: (s, v) => {
          const chosen = Array.isArray(v) ? v : String(v || "").split(",").map((x) => x.trim()).filter(Boolean);
          const parts = ROOMCONTROL_PARTS.filter((part) => chosen.includes(part));
          // The same as the general choice: keep following it
          s.custom_roomcontrol = roomControlFollows && same(parts, ROOMCONTROL_PARTS.filter((part) => roomControlDefault.includes(part))) ? null : parts;
        },
        note: (s, t) => {
          const panel = t._mode === "panel" && t._main._panelById(t._id);
          const needs = ["room", "climate", "upcoming"].filter((part) => (s.custom_roomcontrol ?? roomControlDefault).includes(part));
          return [
            roomControlFollows && (s.custom_roomcontrol ?? null) === null ? `<p class="note">${esc(t._t("rc_follows"))}</p>` : "",
            panel && !panel.area_id && needs.length
              ? `<p class="note warn">${esc(t._t("rc_needs_area", { parts: needs.map((part) => t._t(`o_rc_${part}`).split(":")[0]).join(", ") }))}
                   <button class="link" data-etab="overview">${esc(t._t("area_choose"))}</button></p>`
              : "",
          ].join("");
        },
      },
      {
        key: "custom_thermostat_relay",
        selector: { select: { options: ["0", "1", "2"], mode: "dropdown" } },
        labels: { 0: "o_thermo_none", 1: "o_thermo_relay1", 2: "o_thermo_relay2" },
        get: (s) => String(s.custom_thermostat_relay ?? 0),
        set: (s, v) => (s.custom_thermostat_relay = Number(v) || 0),
      },
      { ...plain("custom_temp_offset", { number: { min: -10, max: 10, step: 0.1, mode: "box", unit_of_measurement: "\u00b0C" } }), get: (s) => s.custom_temp_offset ?? 0 },
      entity("custom_media_entity", "media_player"),
      entity("custom_alarm_entity", "alarm_control_panel"),
      { ...plain("custom_alarm_button", { boolean: {} }), get: (s) => !!s.custom_alarm_button },
      plain("custom_alarm_button_name", { text: {} }),
      { ...plain("custom_alarm_exit_s", { number: { min: 1, max: 3600, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.custom_alarm_exit_s ?? 30 },
      { ...plain("custom_alarm_entry_s", { number: { min: 1, max: 3600, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.custom_alarm_entry_s ?? 30 },
    ],
    summary: (s, t) => [t._t(`o_theme_${String(typeof s.custom_theme === "string" ? s.custom_theme : s.custom_theme?.base || "graphite").replace("-", "_")}`)],
  },
  {
    id: "system",
    icon: "mdi:cog-outline",
    tone: "info",
    keys: ["sun_zone", "automation_button_action", "icon_color_on", "icon_color_off", "details_debounce_ms", "details_interval_s", "media_interval_ms", "media_delay_ms"],
    fields: [
      entity("sun_zone", "zone"),
      {
        key: "automation_button_action",
        selector: { select: { options: ["toggle", "trigger"], mode: "dropdown" } },
        labels: { toggle: "o_auto_toggle", trigger: "o_auto_trigger" },
        get: (s) => s.automation_button_action || "toggle",
        set: (s, v) => (s.automation_button_action = v || "toggle"),
      },
      { ...plain("icon_color_on", COLOR), get: (s) => s.icon_color_on ?? [200, 204, 200], set: (s, v) => (s.icon_color_on = rgb(v)) },
      { ...plain("icon_color_off", COLOR), get: (s) => s.icon_color_off ?? [92, 92, 92], set: (s, v) => (s.icon_color_off = rgb(v)) },
      { ...plain("details_debounce_ms", { number: { min: 250, max: 10000, step: 50, mode: "box", unit_of_measurement: "ms" } }), get: (s) => s.details_debounce_ms ?? 1000 },
      { ...plain("details_interval_s", { number: { min: 5, max: 900, mode: "box", unit_of_measurement: "s" } }), get: (s) => s.details_interval_s ?? 60 },
      { ...plain("media_interval_ms", { number: { min: 500, max: 60000, step: 100, mode: "box", unit_of_measurement: "ms" } }), get: (s) => s.media_interval_ms ?? 5000 },
      { ...plain("media_delay_ms", { number: { min: 0, max: 5000, step: 50, mode: "box", unit_of_measurement: "ms" } }), get: (s) => s.media_delay_ms ?? 500 },
    ],
    summary: (s, t) => [s.sun_zone ? t._name(s.sun_zone) : t._t("s_home_zone"), t._t(s.automation_button_action === "trigger" ? "o_auto_trigger" : "o_auto_toggle")],
  },
  {
    id: "utilities",
    icon: "mdi:gauge",
    tone: "green",
    keys: ["utilities"],
    fields: [
      nested("utilities", "enabled", "ut_enabled", { boolean: {} }, false),
      nested("utilities", "title", "ut_title", { text: {} }, "Utilities Dashboard"),
      nested("utilities", "icon", "ut_page_icon", { icon: {} }, "mdi:gauge"),
      nested("utilities", "home_icon", "ut_home_icon", { icon: {} }, "mdi:gauge"),
      nested("utilities", "home_icon_color", "ut_home_icon_color", { color_rgb: {} }, [200, 204, 200]),
      nested("utilities", "cursor_width", "ut_cursor_width", { number: { min: 0, max: 255, mode: "box" } }, 255),
    ],
    summary: (s, t) => [
      t._t(s.utilities?.enabled ? "s_ut_on" : "s_ut_off"),
      t._count("s_ut_groups", Object.values(s.utilities?.groups || {}).filter((g) => g.value1 || g.value2).length),
    ],
  },
  ...UTILITY_GROUPS.map((name) => ({
    id: `utilities_${name}`,
    ...(name.startsWith("group") ? { n: Number(name.slice(-2)), title: "card_ut_group" } : {}),
    icon: name === "grid" ? "mdi:transmission-tower" : name === "home" ? "mdi:home-lightning-bolt-outline" : "mdi:flash-outline",
    tone: "green",
    keys: ["utilities"],
    fields: [
      utilityField(name, "label", { text: {} }),
      utilityField(name, "icon", { icon: {} }),
      utilityField(name, "value1", { entity: {} }),
      utilityField(name, "value2", { entity: {} }),
      utilityField(name, "color", { color_rgb: {} }),
      ...(name === "grid" ? [] : [utilityField(name, "line_ref", { entity: { domain: "sensor" } }), utilityField(name, "line_inverted", { boolean: {} })]),
    ],
    summary: (s, t) => {
      const g = s.utilities?.groups?.[name] || {};
      return [g.label ?? UTILITY_DEFAULTS[name]?.label ?? null, g.value1 ? t._name(g.value1) : t._t("s_no_values")];
    },
  })),
  {
    id: "screensaver",
    icon: "mdi:sleep",
    tone: "info",
    keys: ["screensaver", "wake_up_sensors"],
    fields: [
      nested("screensaver", "show_time", "ss_show_time", { boolean: {} }, false),
      nestedSelect("screensaver", "time_font", "ss_time_font", [6, 11, 12], 6, { 6: "o_px72", 11: "o_px112", 12: "o_px188" }),
      nested("screensaver", "time_color", "ss_time_color", { color_rgb: {} }, [64, 64, 64]),
      nested("screensaver", "background", "ss_background", { color_rgb: {} }, [0, 0, 0]),
      {
        key: "wake_up_sensors",
        selector: { entity: { multiple: true, domain: "binary_sensor" } },
        get: (s) => s.wake_up_sensors || [],
        set: (s, v) => (s.wake_up_sensors = (Array.isArray(v) ? v : []).filter(Boolean)),
      },
    ],
    summary: (s, t) => [
      t._t(s.screensaver?.show_time ? "s_ss_time" : "s_ss_dark"),
      (s.wake_up_sensors || []).length ? t._count("s_wake_up", s.wake_up_sensors.length) : null,
    ],
  },
  {
    id: "notification",
    icon: "mdi:email-outline",
    tone: "purple",
    keys: ["notification"],
    fields: [
      nested("notification", "icon", "nt_icon", { icon: {} }, "mdi:email"),
      nested("notification", "color_read", "nt_color_read", { color_rgb: {} }, [200, 204, 200]),
      nested("notification", "color_unread", "nt_color_unread", { color_rgb: {} }, [248, 0, 0]),
    ],
    summary: (s) => [s.notification?.icon || "mdi:email"],
  },
  {
    id: "home_display",
    icon: "mdi:format-size",
    tone: "green",
    keys: ["chip_font", "chip_calendar_lead", "unavailable_behavior", "outdoor_temp_font", "values_hide_zero"],
    fields: [
      numberSelect("chip_font", [7, 8], 7, { 7: "o_px24", 8: "o_px32" }),
      numberSelect("outdoor_temp_font", [0, 1, 2, 3, 4, 5, 6], 4, {
        0: "o_px16", 1: "o_px18", 2: "o_px22", 3: "o_px26", 4: "o_px36", 5: "o_px48", 6: "o_px72",
      }),
      numberSelect("unavailable_behavior", [0, 1, 2], 1, { 0: "o_unav_off", 1: "o_unav_grey", 2: "o_unav_hide" }),
      plain("values_hide_zero", { boolean: {} }),
      {
        key: "chip_calendar_lead",
        selector: { number: { min: 0, max: 10080, step: 5, mode: "box", unit_of_measurement: "min" } },
        get: (s) => s.chip_calendar_lead ?? 0,
        set: (s, v) => (s.chip_calendar_lead = Math.max(0, Math.round(Number(v) || 0))),
      },
    ],
    summary: (s, t) => [
      t._t(["o_unav_off", "o_unav_grey", "o_unav_hide"][s.unavailable_behavior ?? 1]),
      s.values_hide_zero ? t._t("s_hide_zero") : null,
    ],
  },
];

// The screen of the custom firmware (ADR 0045): the group of a kind of entity in the list to choose from, in order.
const X_DOMAINS = {
  light: "x_g_lights", climate: "x_g_climate", fan: "x_g_climate", humidifier: "x_g_climate", water_heater: "x_g_climate",
  cover: "x_g_covers", switch: "x_g_switches", input_boolean: "x_g_switches", media_player: "x_g_media", vacuum: "x_g_switches",
  select: "x_g_switches", scene: "x_g_scenes", script: "x_g_scenes", button: "x_g_scenes", input_button: "x_g_scenes", automation: "x_g_scenes",
  sensor: "x_g_values", binary_sensor: "x_g_values",
};
const X_GROUPS = [...new Set(Object.values(X_DOMAINS))];
const HOME_PLACES = 5;
const X_MAX = 300; // entities in the list; a search finds the rest
const X_BUTTON = { name: { text: {} }, icon: { icon: {} }, icon_color: COLOR, confirm: { boolean: {} }, state_entity: { entity: {} }, action: ACTION, hold_action: ACTION };
// Fields that do something else, or have another limit, on the custom firmware
const X_LABELS = ["wake_up_sensors", "climate_values"];
// The line above a hardware button that is on; the custom firmware has it on the home page only
const X_HARDWARE = {
  bars: {
    key: "bars",
    selector: { boolean: {} },
    get: (s) => (s.hardware?.bars_pages ?? ["home"]).includes("home"),
    set: (s, v) => (hw(s).bars_pages = [...(v ? ["home"] : []), ...(s.hardware?.bars_pages ?? []).filter((p) => p !== "home")]),
  },
};

const SIDES = ["left", "right"]; // of the buttons under the screen; the left one has relay 1
/** One field of such a button. */
const keyField = (side, key) => ({
  ...plain(key, HARDWARE_FIELDS.find(([name]) => name === key)[1]),
  get: (s) => s.hardware?.[side]?.[key],
  set: (s, v) => {
    const old = s.hardware?.[side];
    const button = { ...old, [key]: v };
    // Without the choice on screen, own actions on a hold are what makes them run
    if (key === "hold_action" && !holdDiffers(old)) button.hold_select = v?.length ? "custom" : undefined;
    hw(s)[side] = clean(button);
  },
});

let selectorsLoading = null;
/** Home Assistant loads ha-selector lazily; load it through a card editor, like other custom panels do. */
const loadSelectors = () => {
  if (customElements.get("ha-selector")) return Promise.resolve();
  selectorsLoading =
    selectorsLoading ||
    (async () => {
      try {
        const helpers = await window.loadCardHelpers?.();
        const card = await helpers?.createCardElement({ type: "tile", entity: "sun.sun" });
        await card?.constructor?.getConfigElement?.();
      } catch (_err) {
        // Fall back to plain inputs below.
      }
      await Promise.race([customElements.whenDefined("ha-selector"), new Promise((r) => setTimeout(r, 3000))]);
    })();
  return selectorsLoading;
};

class NSPanelEasyEditor extends HTMLElement {
  _kept = {}; // pages of the custom firmware's screen that stay in sight while they are still empty
  _follow = new Set(); // settings put back to the profile's

  /** mode "profile" (id = profile id) or "panel" (id = config entry id). */
  setup(main, mode, id, tab) {
    this._main = main;
    this._mode = mode;
    this._id = id;
    this._tab = tab || "settings";
    this._deleting = false;
    this._resetting = false;
    this._old = null; // the question about the profile of NSPanel Easy (ADR 0049)
    this._oldTo = "";
    this._area = null; // an area that waits for a yes, because the panel's profile changes with it
    this._diag = null;
    this._open = new Set();
    this._search = "";
    this._data = null;
    this._error = null;
    this._pvPage = "home";
    this._pvCompare = false;
    this._pv = {};
    // The screen of the custom firmware (ADR 0045): the page and place in sight
    this._page = null;
    this._part = 0;
    this._slot = null;
    this._query = "";
    this._scope = "panel";
    this._load();
    loadSelectors().then(() => this._render());
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    for (const el of this.querySelectorAll("ha-selector")) el.hass = hass;
    this._showStates();
    const watched = this._pv?.now?.entities || [];
    if (old && watched.some((e) => old.states[e] !== hass.states[e])) this._schedulePreview(1500);
  }

  disconnectedCallback() {
    clearTimeout(this._pvTimer);
    clearInterval(this._pvClock);
    this._pvClock = null;
  }

  _t(key, vars) {
    return this._main._t(key, vars);
  }

  _count(key, n) {
    return this._main._count(key, n);
  }

  _name(entityId) {
    return this._hass?.states?.[entityId]?.attributes?.friendly_name || entityId;
  }

  get admin() {
    return Boolean(this._hass?.user?.is_admin);
  }

  get dirty() {
    if (!this._data) return false;
    if (this._mode === "profile") {
      return this._name_ !== this._data.name || !same(this._draft, this._base) || !same(this._areas_, this._data.areas || []);
    }
    return !same(this._draft, this._base) || !same([...this._own].sort(), [...this._baseOwn].sort());
  }

  _ws(msg) {
    return this._hass.connection.sendMessagePromise(msg);
  }

  async _load() {
    try {
      const [{ profiles }, page] = await Promise.all([
        this._ws({ type: "nspanel_easy/profiles" }),
        this._ws({ type: "nspanel_easy/page/settings" }),
      ]);
      roomControlDefault = page.custom_roomcontrol || [];
      this._profiles = profiles;
      if (this._mode === "profile") {
        const profile = profiles.find((p) => p.profile_id === this._id);
        if (!profile) throw new Error(this._t("not_found"));
        this._data = profile;
        this._base = clone(profile.settings);
        roomControlFollows = true;
        this._name_ = profile.name;
        this._areas_ = [...(profile.areas || [])];
        const user = (this._main._panels || []).find((p) => p.custom && p.loaded && p.profile_id === this._id);
        this._old = user ? { entry: user.entry_id, ...(await this._ws({ type: "nspanel_easy/panel/get", entry_id: user.entry_id })).old_profile } : null;
      } else {
        const data = await this._ws({ type: "nspanel_easy/panel/get", entry_id: this._id });
        this._data = data;
        this._old = { entry: this._id, ...data.old_profile };
        this._base = clone(data.effective);
        roomControlFollows = (data.profile.custom_roomcontrol ?? null) === null;
        this._baseOwn = new Set(Object.keys(data.overrides));
        this._own = new Set(this._baseOwn);
      }
      this._draft = clone(this._base);
      this._follow.clear();
      this._error = null;
      this._schedulePreview(0);
      if (!this._pvClock) this._pvClock = setInterval(() => this._schedulePreview(0), 30000);
    } catch (err) {
      this._error = err?.message || err?.code || String(err);
    }
    this._render();
  }

  /** Title for the page head. */
  title() {
    if (this._mode === "profile") return this._name_ ?? "";
    return this._main._panelById(this._id)?.name ?? "";
  }

  buildsChanged() {
    if (this._mode === "panel" && this._tab === "esphome") this._render();
  }

  panelsChanged() {
    const profile = this._mode === "panel" && this._main._panelById(this._id)?.profile_id;
    if (profile && this._data && profile !== this._data.profile_id && !this.dirty) this._load(); // moved to another room
    if (this._tab === "diagnostics") this._loadDiagnostics();
    else if (this._tab !== "settings") this._render();
    const versions = this.querySelector("#versions"); // the settings are not drawn again while someone types
    const panel = this._main._panelById(this._id);
    if (versions && panel) versions.textContent = this._main._versions(panel);
    this._main._renderHead();
  }

  // ----- render ---------------------------------------------------------

  _render() {
    this._main._renderHead();
    if (this._error) {
      this.innerHTML = `<p class="empty">${esc(this._error)}</p>`;
      return;
    }
    if (!this._data) {
      this.innerHTML = `<p class="empty">${esc(this._t("loading"))}</p>`;
      return;
    }
    const tabs =
      this._mode === "profile"
        ? [["settings", "tab_settings"], ["panels", "tab_panels"]]
        : [
            ["overview", "tab_panel_overview"],
            ["settings", "tab_settings"],
            ...(this.admin ? [["esphome", "tab_esphome"]] : []),
            ["diagnostics", "tab_diagnostics"],
          ];
    if (!tabs.some(([id]) => id === this._tab)) this._tab = "settings";
    let body = "";
    if (this._tab === "settings") body = this._renderSettings();
    else if (this._tab === "panels") body = this._renderProfilePanels();
    else if (this._tab === "diagnostics") body = this._renderDiagnostics();
    else if (this._tab === "esphome") body = this._renderEsphome();
    else body = this._renderPanelOverview();
    this.innerHTML = `
      <div class="tabs">
        ${tabs.map(([id, key]) => `<button class="tab ${this._tab === id ? "active" : ""}" data-etab="${id}">${esc(this._t(key))}</button>`).join("")}
      </div>
      ${this.admin ? "" : `<p class="note">${esc(this._t("read_only"))}</p>`}
      ${["settings", "overview", "panels"].includes(this._tab) ? this._renderOld() : ""}${body}${this._tab === "settings" ? this._renderReset() : ""}
      <div class="savebar ${this.dirty ? "show" : ""}">
        <span>${esc(this._t("unsaved"))}</span>${this._xScope()}
        <button class="link" data-eact="cancel">${esc(this._t("cancel"))}</button>
        <button class="primary" data-eact="save" ${this._invalid() || this._saving ? "disabled" : ""}>${esc(this._t("save"))}</button>
      </div>`;
    this._paint();
    this._mountFields();
    this._fitTexts();
    const search = this.querySelector("#esearch");
    if (search) {
      search.addEventListener("input", (ev) => {
        this._search = ev.target.value;
        const pos = ev.target.selectionStart;
        this._render();
        const again = this.querySelector("#esearch");
        again.focus();
        again.setSelectionRange(pos, pos);
      });
    }
    const name = this.querySelector("#ename");
    if (name) name.addEventListener("input", (ev) => ((this._name_ = ev.target.value), this._refresh()));
    if (!this._wired) {
      this._wired = true;
      this.addEventListener("click", (ev) => this._onClick(ev));
      this.addEventListener("change", (ev) => this._onChange(ev));
      this.addEventListener("input", (ev) => ev.target.dataset?.xc && this._xInput(ev.target, true));
      this.addEventListener("toggle", (ev) => {
        const id = ev.target.dataset?.xopen;
        if (id) this._open[ev.target.open ? "add" : "delete"](`rc_${id}`);
      }, true);
      this.addEventListener("keydown", (ev) => {
        const place = ev.target.closest?.(".x-place");
        if (!place || (ev.key !== "Enter" && ev.key !== " ")) return;
        ev.preventDefault();
        this._xClick(place);
      });
      this.addEventListener("pointerdown", (ev) => this._dragStart(ev));
      this.addEventListener("pointermove", (ev) => this._dragMove(ev));
      this.addEventListener("pointerup", () => this._dragEnd(false));
      // A finger on a button drags instead of scrolling; touch-action does nothing on parts of an SVG
      this.addEventListener("touchmove", (ev) => this._drag && ev.cancelable && ev.preventDefault(), { passive: false });
      this.addEventListener("pointercancel", () => this._dragEnd(true));
      // Swipe over the preview to go to the next or previous page, as on the panel.
      this.addEventListener("pointerdown", (ev) => {
        this._swipe = ev.target.closest(".pv-screens") ? { x: ev.clientX, y: ev.clientY } : null;
      });
      this.addEventListener("pointerup", (ev) => {
        const start = this._swipe;
        this._swipe = null;
        if (!start) return;
        const dx = ev.clientX - start.x;
        const dy = ev.clientY - start.y;
        if (Math.abs(dy) >= SWIPE_MIN && Math.abs(dy) > Math.abs(dx)) {
          const page = pullTarget(this._pvPage, dy > 0, this._pv.now?.pull, this._pvFrom);
          if (!page) return;
          this._swiped = true;
          this._pvFrom = this._pvPage;
          this._setPvPage(page);
          return;
        }
        if (Math.abs(dx) < SWIPE_MIN || Math.abs(dx) < Math.abs(dy)) return;
        this._swiped = true; // not a tap: the click that follows opens nothing
        this._swipePage(dx < 0 ? 1 : -1);
      });
    }
  }

  /** Next (+1) or previous (-1) page, wrapping around like the panel. */
  _swipePage(step) {
    const { pages, pull } = this._pv.now || {};
    this._setPvPage(pullTarget(this._pvPage, false, pull, this._pvFrom) || swipeTarget(this._pvPage, step, pages, pull));
  }

  _setPvPage(page) {
    this._pvPage = page;
    const tab = WEATHER_PAGES.includes(page) ? "weather01" : page;
    for (const b of this.querySelectorAll("[data-pv-page]")) b.classList.toggle("on", b.dataset.pvPage === tab);
    this._schedulePreview(0);
  }

  /** Update the summaries and the save bar without rebuilding the fields (keeps focus). */
  _refresh() {
    this._touch();
    this._paint(true);
    for (const card of CARDS) {
      const el = this.querySelector(`[data-sum="${card.id}"]`);
      if (el) el.textContent = this._summary(card);
      const err = this.querySelector(`[data-err="${card.id}"]`);
      if (err) err.textContent = this._cardError(card) || "";
      const note = this.querySelector(`[data-note="${card.id}"]`);
      if (note) note.innerHTML = card.fields.find((f) => f.note).note(this._draft, this);
    }
    const bar = this.querySelector(".savebar");
    if (bar) {
      bar.classList.toggle("show", this.dirty);
      bar.querySelector("[data-eact=save]").disabled = Boolean(this._invalid() || this._saving);
    }
    this._main._renderHead();
    this._schedulePreview(400);
  }

  _summary(card) {
    return card
      .summary(this._draft, this)
      .filter((v) => v !== null && v !== undefined && v !== "")
      .join(" \u00b7 ");
  }

  _cardError(card) {
    for (const f of card.fields) {
      if (f.max && (f.get(this._draft) || []).length > f.max) return this._t("too_many", { n: f.max });
    }
    return null;
  }

  _invalid() {
    return CARDS.some((c) => this._cardError(c)) || (this._mode === "profile" && !String(this._name_ || "").trim());
  }

  _cardTitle(card) {
    return cardTitle(this, card);
  }

  // The rooms this profile is for: a panel in such a room gets this profile (ADR 0031).
  _renderRooms() {
    const areas = this._hass?.areas || {};
    const linked = this._areas_ || [];
    const owner = (id) => (this._profiles || []).find((p) => p.profile_id !== this._id && (p.areas || []).includes(id));
    const chips = linked
      .map((id) => `<span class="room-chip">${esc(areas[id]?.name || id)}${
        this.admin ? `<button class="icon" data-eact="room-remove" data-area="${esc(id)}" title="${esc(this._t("remove"))}"><ha-icon icon="mdi:close"></ha-icon></button>` : ""
      }</span>`)
      .join("");
    const free = Object.values(areas)
      .filter((a) => !linked.includes(a.area_id))
      .sort((x, y) => String(x.name).localeCompare(String(y.name)));
    const add = this.admin
      ? `<select id="eroom"><option value="">${esc(this._t("rooms_add"))}</option>${free
          .map((a) => {
            const other = owner(a.area_id);
            return `<option value="${esc(a.area_id)}">${esc(a.name)}${other ? ` (${esc(other.name)})` : ""}</option>`;
          })
          .join("")}</select>`
      : "";
    return `<div class="rooms"><span class="rooms-label">${esc(this._t("rooms"))}</span>${chips || `<span class="note">${esc(this._t("rooms_none"))}</span>`}${add}
      <p class="note">${esc(this._t("rooms_hint"))}</p></div>`;
  }

  _renderSettings() {
    const query = this._search.trim().toLowerCase();
    const cards = CARDS.filter((card) => {
      if (!query) return true;
      const words = [this._cardTitle(card), this._summary(card), ...card.fields.map((f) => this._t(`f_${f.key}`))];
      return words.join(" ").toLowerCase().includes(query);
    });
    const name =
      this._mode === "profile"
        ? `<div class="namerow"><label class="namefield">${esc(this._t("profile_name"))}
             <input id="ename" type="text" maxlength="64" value="${esc(this._name_)}" ${this.admin ? "" : "disabled"} /></label>
             ${
               this.admin
                 ? `<button class="icon" data-eact="duplicate" title="${esc(this._t("duplicate"))}"><ha-icon icon="mdi:content-copy"></ha-icon></button>
                    <button class="icon" data-eact="delete" title="${esc(this._t("delete"))}"><ha-icon icon="mdi:delete-outline"></ha-icon></button>`
                 : ""
             }</div>${this._renderRooms()}${this._deleting ? this._renderDelete() : ""}`
        : "";
    if (this._custom) return this._renderCustom(name);
    return `
      <div class="split">
        <div class="split-main">
          ${name}
          <input class="search" id="esearch" type="search" placeholder="${esc(this._t("search_settings"))}" value="${esc(this._search)}" />
          ${cards.map((card) => this._renderCard(card, Boolean(query) || this._open.has(card.id))).join("") || `<p class="empty">${esc(this._t("no_match"))}</p>`}
        </div>
        <div class="split-side">${this._renderPreview()}</div>
      </div>`;
  }

  // ----- the screen of the custom firmware: tap a place, choose what goes there (ADR 0045) -----

  /** The firmwares of the panels with these settings; a profile without panels can be meant for any in the house. */
  get _kinds() {
    const all = this._main._panels || [];
    const users = all.filter((p) => (this._mode === "panel" ? p.entry_id === this._id : p.profile_id === this._id));
    return new Set((users.length ? users : all).map((p) => (p.custom ? "custom" : "easy")));
  }

  get _custom() {
    const kinds = this._kinds;
    return kinds.size > 1 ? this._pvFirmware !== "easy" : kinds.has("custom");
  }

  _rcPart(part) {
    return (this._rc?.parts || []).find((p) => p.part === part);
  }

  /** How many pages of buttons (or lists) are the person's own: up to the last one in use, or one just added. */
  _ownPages(kind) {
    const [key, inside] = kind === "b" ? ["button_pages", "buttons"] : ["entity_pages", "entities"];
    const pages = this._draft[key] || [];
    let count = pages.length;
    while (count && !ids(pages[count - 1][inside]).length) count--;
    return Math.max(count, this._kept[kind] || 0);
  }

  /** The panel has a weather page by itself when there is a weather entity. */
  _hasWeather() {
    return !!this._draft.weather_entity || Object.keys(this._hass.states).some((e) => e.startsWith("weather."));
  }

  /** The pages in the row above the screen, in the order of the panel. */
  _pageList() {
    const s = this._draft;
    const list = [{ id: "home", label: this._t("x_home"), draw: "home" }];
    if (ids(s.home_buttons).length) list.push({ id: "b0", kind: "b", n: 0, places: 7, label: this._t("x_home_buttons"), draw: "homebuttons" });
    const own = this._ownPages("b");
    for (let n = 1; n <= own; n++) {
      list.push({ id: `b${n}`, kind: "b", n, places: 8, label: s.button_pages?.[n - 1]?.label || this._t("card_buttons", { n }), draw: `buttonpage0${n}` });
    }
    const filled = ["room", "house"].flatMap((part) => {
      const found = this._rcPart(part);
      return (found?.pages || []).map((n, i) => ({
        id: `${part}${i}`, kind: "rc", part, i, n, places: 8, label: i ? `${found.title} ${i + 1}` : found.title, draw: `buttonpage0${n}`,
      }));
    });
    list.push(...filled.sort((a, b) => a.n - b.n));
    for (let n = 1; n <= this._ownPages("e"); n++) {
      list.push({ id: `e${n}`, kind: "e", n, label: s.entity_pages?.[n - 1]?.label || this._t("x_list", { n }) });
    }
    if (s.custom_weather !== false && this._hasWeather()) list.push({ id: "weather", kind: "own", key: "custom_weather", label: this._t("pv_page_weather"), draw: "weather" });
    if (s.utilities?.enabled) list.push({ id: "utilities", kind: "own", key: "utilities", label: this._t("pv_page_utilities") });
    for (const id of ["timer", "stopwatch", "wakeups"]) {
      if (s[`custom_${id}`]) list.push({ id, kind: "own", key: `custom_${id}`, label: this._t(`pv_page_${id}`), draw: id });
    }
    if (s.custom_media_entity || this._kept.media) {
      list.push({ id: "media", kind: "own", key: "custom_media_entity", label: this._t("pv_page_media"), draw: s.custom_media_entity ? "media" : null });
    }
    return list;
  }

  /** The page in sight. The thermostat is not in the row: on the panel a swipe down opens it. */
  _pageNow() {
    if (this._page === "climate") {
      const on = this._draft.climate_entity || this._rcPart("climate")?.items.some((i) => !i.hidden && !i.away);
      return { id: "climate", kind: "climate", label: this._t("x_climate"), draw: on ? "climate" : null };
    }
    const pages = this._pageList();
    return pages.find((p) => p.id === this._page) || pages[0];
  }

  /** Per place on home: -1 nothing, 0 the indoor temperature, 1-5 a value; the same as home_places() in custom_firmware.py. */
  _homePlaces() {
    const s = this._draft;
    const used = [...(s.show_indoor_temp === false ? [] : [0]), ...(s.home_values || []).flatMap((v, i) => (v?.entity && i < HOME_PLACES ? [i + 1] : []))];
    const places = Array.from({ length: HOME_PLACES }, (_, i) => s.custom_home_places?.[i] ?? -1);
    places.forEach((n, i) => {
      if (!used.includes(n) || places.indexOf(n) < i) places[i] = -1;
    });
    for (const n of used) if (!places.includes(n) && places.includes(-1)) places[places.indexOf(-1)] = n;
    return places;
  }

  /** What is on the places of a page: one entry per place, null when empty. */
  _items(pg = this._pageNow()) {
    if (pg.id === "home") {
      const indoor = { indoor: true, name: this._t("x_slot_in") };
      return this._homePlaces().map((n) => (n > 0 ? this._draft.home_values[n - 1] : n ? null : indoor));
    }
    let list = [];
    if (pg.kind === "rc") {
      list = this._rcShown(pg.part).slice(pg.i * 8).map((i) => ({ ...i.tile, name: i.tile.name || "", key: i.key }));
    } else if (pg.kind === "b") list = (pg.n ? this._draft.button_pages?.[pg.n - 1]?.buttons : this._draft.home_buttons) || [];
    return Array.from({ length: pg.places || 0 }, (_, i) => (list[i]?.entity ? list[i] : null));
  }

  _rcShown(part) {
    return (this._rcPart(part)?.items || []).filter((i) => !i.hidden && i.tile);
  }

  _setItems(pg, list) {
    if (pg.id === "home") {
      this._draft.home_values = list.filter((b) => b?.entity);
      this._draft.custom_home_places = list.map((b) => (b?.indoor ? 0 : b?.entity ? this._draft.home_values.indexOf(b) + 1 : -1));
      return;
    }
    const kept = Array.from(list, (b) => (b?.entity ? b : {}));
    while (kept.length && !kept[kept.length - 1].entity) kept.pop();
    if (!pg.n) this._draft.home_buttons = kept;
    else {
      page(this._draft, pg.n).buttons = kept;
      this._kept.b = Math.max(this._kept.b || 0, pg.n); // a page that is emptied stays in sight
    }
  }

  /** What a person hides or moves of RoomControl: by key, with all keys of the parts it touches (ADR 0041). */
  _rcArrange(parts, change) {
    const layout = clone(this._draft.custom_roomcontrol_layout) || {};
    const hidden = new Set(layout.hidden || []);
    const order = { ...(layout.order || {}) };
    for (const part of parts) order[part] = (this._rcPart(part)?.items || []).map((i) => i.key);
    change(order, hidden);
    this._draft.custom_roomcontrol_layout = { hidden: [...hidden], order };
  }

  /** A page RoomControl fills becomes the person's own, with the same buttons, so that anything can go on it. */
  _rcOwn(pg) {
    if (this._rc.rooms > 1) {
      this._main._toast(this._t("x_rc_rooms"));
      return null;
    }
    const n = this._ownPages("b") + 1;
    const tiles = this._items(pg).filter(Boolean);
    const own = page(this._draft, n);
    own.label = pg.label.slice(0, 32);
    own.buttons = tiles.map(({ key: _key, ...tile }) => clean(tile));
    this._rcArrange([], (_order, hidden) => tiles.forEach((tile) => hidden.add(tile.key)));
    this._page = `b${n}`;
    this._main._toast(this._t("x_rc_own_done"));
    return this._pageNow();
  }

  /** A new button or value. A button RoomControl knows keeps its name and its question. */
  _newItem(pg, entity) {
    if (pg.id === "home") return { entity };
    const known = (this._rc?.parts || []).flatMap((p) => p.items).find((i) => i.tile?.entity === entity);
    if (known) return clean(known.tile);
    // Vacation, everything off and everything locked ask first, also when their part of RoomControl is off
    const asks = this._hass.entities?.[entity]?.platform === "roomcontrol" && /vaca|vakantie|all_off|alles_uit|lock_all|alles_op_slot/.test(entity);
    return asks ? { entity, confirm: true } : { entity };
  }

  _putItem(entity) {
    let pg = this._pageNow();
    const at = this._slot;
    if (pg.kind === "rc") {
      const hidden = this._rcPart(pg.part).items.find((i) => i.hidden && i.tile?.entity === entity);
      if (hidden && !this._items(pg)[at]) {
        this._rcArrange([pg.part], (order, hide) => {
          hide.delete(hidden.key);
          order[pg.part] = [...order[pg.part].filter((k) => k !== hidden.key), hidden.key];
        });
        this._slot = null;
        return this._changed();
      }
      pg = this._rcOwn(pg);
      if (!pg) return undefined;
    }
    const list = [...this._items(pg)];
    const from = list.findIndex((b) => b?.entity === entity);
    const replaced = Boolean(list[at]);
    if (from >= 0) [list[from], list[at]] = [list[at] || null, list[from]];
    else list[at] = this._newItem(pg, entity);
    this._setItems(pg, list);
    this._pick = false;
    if (!replaced) this._slot = this._nextEmpty(pg, at);
    return this._changed();
  }

  /** The next place to fill, from "after" on, else the first one; null when the page is full. */
  _nextEmpty(pg, after = -1) {
    const list = this._items(pg);
    const empty = list.flatMap((b, i) => (b ? [] : [i]));
    const next = empty.find((i) => i > after) ?? empty[0] ?? null;
    if (next !== null) this._part = next >= 6 ? 1 : 0;
    return next;
  }

  _moveItem(from, to) {
    const pg = this._pageNow();
    const list = [...this._items(pg)];
    if (from === to || !list[from]) return;
    if (pg.kind === "rc") {
      this._rcArrange([pg.part], (order) => {
        const keys = order[pg.part];
        const [a, b] = [list[from].key, list[to]?.key];
        if (b) order[pg.part] = keys.map((k) => (k === a ? b : k === b ? a : k));
        else keys.push(...keys.splice(keys.indexOf(a), 1)); // these pages have no gaps: it goes last
      });
      this._slot = list[to] ? to : list.filter(Boolean).length - 1;
    } else {
      [list[from], list[to]] = [list[to] || null, list[from]];
      this._setItems(pg, list);
      this._slot = to;
    }
    this._part = pg.id !== "home" && this._slot >= 6 ? 1 : 0;
    this._changed();
  }

  _removeItem(at) {
    const pg = this._pageNow();
    const list = [...this._items(pg)];
    if (!list[at]) return;
    if (pg.kind === "rc") this._rcArrange([], (_order, hidden) => hidden.add(list[at].key));
    else {
      if (list[at].indoor) this._draft.show_indoor_temp = false;
      list[at] = null;
      this._setItems(pg, list);
    }
    this._slot = pg.kind === "rc" ? null : at;
    this._changed();
  }

  _addPage(what) {
    if (what === "b" || what === "e") {
      const n = this._ownPages(what) + 1;
      this._kept[what] = n;
      this._page = `${what}${n}`;
    } else {
      if (what === "media") this._kept.media = true;
      else this._draft[`custom_${what}`] = true;
      this._page = what;
    }
    this._part = 0;
    this._slot = what === "b" ? 0 : null;
    this._changed();
  }

  _dropPage() {
    const pg = this._pageNow();
    if (pg.kind === "own") {
      this._draft[pg.key] = pg.id === "utilities" ? { ...this._draft.utilities, enabled: false } : pg.id === "media" ? "" : false;
      this._kept.media = false;
    } else if (pg.n) {
      this._kept[pg.kind] = this._ownPages(pg.kind) - 1;
      this._draft[pg.kind === "b" ? "button_pages" : "entity_pages"]?.splice(pg.n - 1, 1);
    } else this._draft.home_buttons = [];
    this._openPage("home");
    this._changed();
  }

  _openPage(id) {
    this._page = id;
    this._part = 0;
    this._pick = false;
    this._query = "";
    const pg = this._pageNow();
    this._slot = pg.kind === "b" ? this._nextEmpty(pg) : null;
    if (this._slot >= 6) this._part = 1;
  }

  /** A change on the screen: what differs from the profile is the panel's own, what is the same again is not. */
  _touch() {
    if (this._mode !== "panel" || !this._custom) return;
    for (const key of new Set(CARDS.flatMap((c) => c.keys))) {
      const follows = this._follow.has(key) && same(this._draft[key], this._data.profile[key]);
      const unset = (this._draft[key] ?? null) === null && (this._data.profile[key] ?? null) === null;
      if (follows || unset) this._own.delete(key);
      else if (!same(this._draft[key], this._base[key])) this._own.add(key);
      else if (!this._baseOwn.has(key)) this._own.delete(key);
    }
  }

  _changed() {
    this._refresh();
    this._paint();
    this._schedulePreview(0);
  }

  // The entities to choose from: those of the room, or a search in the whole of Home Assistant.

  _areaOf(entity) {
    const entry = this._hass.entities?.[entity];
    return entry?.area_id || this._hass.devices?.[entry?.device_id]?.area_id || null;
  }

  get _rooms() {
    const panels = (this._main._panels || []).filter((p) => (this._mode === "panel" ? p.entry_id === this._id : p.profile_id === this._id && p.custom));
    return [...new Set([...panels.map((p) => p.area_id), ...(this._mode === "profile" ? this._areas_ || [] : [])].filter(Boolean))];
  }

  _choices(pg) {
    const states = this._hass.states;
    const words = this._query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const rooms = this._rooms;
    const used = this._items(pg).map((b) => b?.entity);
    const groups = new Map();
    const add = (title, entity) => groups.set(title, [...(groups.get(title) || []), entity]);
    const areaName = (id) => this._hass.areas?.[id]?.name || this._t("no_area");
    for (const item of pg.kind === "rc" ? this._rcPart(pg.part).items : []) {
      if (item.hidden && item.tile && !words.length) add(this._t("x_g_hidden"), item.tile.entity);
    }
    for (const entity of Object.keys(states)) {
      const entry = this._hass.entities?.[entity];
      const domain = entity.split(".")[0];
      if (domain === "lock" || entry?.hidden || entry?.platform === "nspanel_easy") continue; // no button that opens a door
      const area = this._areaOf(entity);
      if (words.length) {
        const text = `${this._name(entity)} ${entity} ${areaName(area)}`.toLowerCase();
        if (words.every((w) => text.includes(w))) add(areaName(area), entity);
        continue;
      }
      if (!rooms.includes(area)) continue;
      add(this._t(entry?.entity_category ? "x_g_device" : entry?.platform === "roomcontrol" ? "x_g_roomcontrol" : X_DOMAINS[domain] || "x_g_other"), entity);
    }
    const order = ["x_g_roomcontrol", "x_g_hidden", ...(pg.id === "home" ? ["x_g_values"] : []), ...X_GROUPS, "x_g_other", "x_g_device"].map((g) => this._t(g));
    let left = X_MAX;
    return [...groups]
      .sort(([a], [b]) => (words.length ? a.localeCompare(b) : order.indexOf(a) - order.indexOf(b)))
      .map(([title, found]) => {
        const shown = found.sort((a, b) => this._name(a).localeCompare(this._name(b))).slice(0, left);
        left -= shown.length;
        return { title, items: shown.map((entity) => ({ entity, place: used.indexOf(entity) + 1 })) };
      })
      .filter((g) => g.items.length);
  }

  _stateText(entity) {
    const state = this._hass.states[entity];
    if (!state) return "";
    return this._hass.formatEntityState?.(state) ?? state.state;
  }

  /** The states in the lists are filled in here and not in the HTML: a list that is drawn again loses its scroll position. */
  _showStates() {
    for (const el of this.querySelectorAll("[data-xicon]")) Object.assign(el, { hass: this._hass, stateObj: this._hass.states[el.dataset.xicon] });
    for (const el of this.querySelectorAll("[data-xstate]")) {
      const text = this._stateText(el.dataset.xstate);
      if (el.textContent !== text) el.textContent = text;
    }
  }

  _icon(entity, own) {
    const state = this._hass.states[entity];
    if (own || !state) return `<ha-icon icon="${esc(own || "mdi:help-circle-outline")}"></ha-icon>`;
    return `<ha-state-icon data-xicon="${esc(entity)}"></ha-state-icon>`;
  }

  _choiceList(pg) {
    const groups = this._choices(pg);
    if (!groups.length) return `<p class="note">${esc(this._t(this._query ? "x_no_hit" : this._rooms.length ? "x_room_empty" : "x_no_room"))}</p>`;
    return groups
      .map(
        (g) => `<h3>${esc(g.title)}</h3>${g.items
          .map(
            ({ entity, place }) => `<button class="x-row ${place ? "used" : ""}" data-x="put" data-v="${esc(entity)}">${this._icon(entity)}
              <span class="grow">${esc(this._name(entity))}</span>${place ? `<small>${esc(this._t("x_on_place", { n: place }))}</small>` : `<small data-xstate="${esc(entity)}"></small>`}</button>`,
          )
          .join("")}`,
      )
      .join("");
  }

  // The parts of the screen.

  /** Fields of the settings cards, to put anywhere: "card:key key". */
  _fields(cardId, keys) {
    const card = CARDS.find((c) => c.id === cardId);
    return keys
      .map((key) => {
        const i = card.fields.findIndex((f) => f.key === key);
        return `<div class="field" data-field="${cardId}:${i}" data-editable="${this.admin ? 1 : 0}"></div>`;
      })
      .join("");
  }

  _renderCustom(name) {
    const panel = this._mode === "panel" && this._main._panelById(this._id);
    const kinds = this._kinds.size > 1 ? `<div class="pv-pages pv-firmware">${["easy", "custom"].map((fw) => `<button class="${fw === "custom" ? "on" : ""}" data-pv-fw="${fw}">${esc(this._t(`pv_fw_${fw}`))}</button>`).join("")}</div>` : "";
    const card = (id) => this._renderCard(CARDS.find((c) => c.id === id), this._open.has(id));
    return `${name}${kinds}
      ${panel ? `<p class="note" id="versions">${esc(this._main._versions(panel))}</p>` : ""}
      ${panel && !panel.available ? `<p class="note warn">${esc(this._t("x_offline"))}</p>` : ""}
      <div data-xpart="own"></div>
      <div class="x ${this.admin ? "" : "x-ro"}">
        <section class="x-main"><div data-xpart="pages"></div><div data-xpart="stage"></div><div data-xpart="under"></div></section>
        <aside class="grp x-side" data-xpart="side"></aside>
      </div>
      <section class="grp x-card" data-xpart="auto"></section>
      <section class="grp x-card"><h2>${esc(this._t("x_whole"))}</h2><div class="x-fields">
        ${this._fields("custom", ["custom_theme", "custom_brightness"])}${this._fields("display", ["housing_color"])}</div>
        <div class="x-fields">${this._fields("custom", ["custom_idle_s", "custom_sleep_s", "custom_home_after_s"])}</div>
        <p class="note" data-xpart="times"></p>
        <div class="x-fields">${this._fields("custom", ["custom_night_brightness", "custom_night_from", "custom_night_to"])}</div>
        <div class="x-fields">${this._fields("screensaver", ["wake_up_sensors"])}${this._fields("custom", ["custom_no_wake_alarm"])}</div><p class="note">${esc(this._t("x_wake_note"))}</p></section>
      <section class="grp x-card"><h2>${esc(this._t("x_other"))}</h2>
        <div class="x-fields">${this._fields("tap", ["button_tap_behavior"])}${this._fields("system", ["automation_button_action"])}</div>
        <div class="x-fields">${this._fields("datetime", ["date_format", "time_format"])}${this._fields("custom", ["custom_language"])}</div>
        <div class="x-fields">${this._fields("display", ["temperature_unit", "decimal_separator"])}${this._fields("datetime", ["compact_unit_display"])}</div></section>
      ${this._draft.utilities?.enabled ? UTILITY_GROUPS.map((g) => card(`utilities_${g}`)).join("") : ""}`;
  }

  /** Draw the changing parts again; "keepSide" leaves the fields a person is typing in. */
  _paint(keepSide = false) {
    if (!this.querySelector(".x")) return;
    const place = this.getRootNode().activeElement?.closest?.(".x-place, .x-key")?.dataset.v;
    const parts = { own: this._xOwn(), pages: this._xPages(), stage: this._xStage(), under: this._xUnder(), auto: this._xAuto(), times: this._xTimes() };
    const side = this.querySelector('[data-xpart="side"]');
    if (!keepSide || !side.contains(this.getRootNode().activeElement)) parts.side = this._xSide();
    for (const [part, html] of Object.entries(parts)) {
      const host = this.querySelector(`[data-xpart="${part}"]`);
      if (host.xhtml === html) continue;
      const top = host.scrollTop;
      host.xhtml = html;
      host.innerHTML = html;
      host.scrollTop = top;
    }
    this._showStates();
    this._mountFields();
    this._fitTexts();
    if (place !== undefined) this.querySelector(`:is(.x-place, .x-key)[data-v="${place}"]`)?.focus();
  }

  _xOwn() {
    if (this._mode !== "panel" || !this._own.size || !this._profileName()) return "";
    return `<div class="x-own"><span>${esc(this._t("x_differs", { profile: this._profileName() }))}</span>${cardsOf(this._own)
      .map((c) => `<button data-x="follow" data-v="${c.id}" ${this.admin ? "" : "disabled"} title="${esc(this._t("x_follow", { profile: this._profileName() }))}">${esc(partTitle(this, c))}<ha-icon icon="mdi:undo-variant"></ha-icon></button>`)
      .join("")}</div>`;
  }

  _profileName() {
    return (this._profiles || []).find((p) => p.profile_id === this._data.profile_id)?.name || "";
  }

  _xPages() {
    const now = this._pageNow();
    const pages = this._pageList();
    const s = this._draft;
    const adds = [
      ["b", "mdi:view-grid-plus-outline", "x_add_buttons", this._ownPages("b") < 4],
      ["e", "mdi:format-list-bulleted-square", "x_add_list", this._ownPages("e") < 4],
      ["weather", "mdi:weather-partly-cloudy", "pv_page_weather", s.custom_weather === false && this._hasWeather()],
      ["wakeups", "mdi:alarm", "pv_page_wakeups", !s.custom_wakeups],
      ["timer", "mdi:timer-sand", "pv_page_timer", !s.custom_timer],
      ["stopwatch", "mdi:timer-outline", "pv_page_stopwatch", !s.custom_stopwatch],
      ["media", "mdi:speaker", "pv_page_media", !pages.some((p) => p.id === "media")],
    ].filter((a) => a[3]);
    return `<div class="x-pages">${pages
      .map((p) => `<button class="${p.id === now.id ? "on" : ""}" aria-pressed="${p.id === now.id}" data-x="page" data-v="${p.id}">${p.kind === "rc" ? `<ha-icon icon="mdi:auto-fix"></ha-icon>` : ""}${esc(p.label)}</button>`)
      .join("")}${
      this.admin && adds.length
        ? `<button class="add" data-x="menu" aria-expanded="${Boolean(this._menu)}"><ha-icon icon="mdi:plus"></ha-icon>${esc(this._t("x_page"))}</button>`
        : ""
    }</div>${
      this._menu
        ? `<div class="x-menu">${adds.map(([id, icon, key]) => `<button class="x-row" data-x="add" data-v="${id}"><ha-icon icon="${icon}"></ha-icon><span>${esc(this._t(key))}</span></button>`).join("")}</div>`
        : ""
    }<button class="x-pull ${now.id === "climate" ? "on" : ""}" aria-pressed="${now.id === "climate"}" data-x="page" data-v="climate"><ha-icon icon="mdi:chevron-down"></ha-icon>${esc(this._t("x_pull"))}</button>`;
  }

  /** A plain drawing: for a page that is not drawn, and while the layout of the firmware is not there. */
  _sketch(pg) {
    const grid = Array.from({ length: 6 }, (_, i) => [12 + 147 * (i % 3), 33 + 142 * Math.floor(i / 3), 138, 131]);
    const items = [{ name: "t_top", x: 14, y: 5, w: 300, h: 20, size: 18, align: "left", color: "#e8ecf2", text: pg.label }];
    const places = {};
    const box = ([x, y, w, h], name, text) => {
      places[name] = [x, y, w, h];
      if (text) items.push({ name, x, y, w, h, box: "#181c28", radius: 9 }, { name, x: x + 8, y: y + h / 2 - 12, w: w - 16, h: 24, size: 20, align: "left", color: "#e8ecf2", text });
    };
    if (pg.places) this._items(pg).slice(this._part * 6, this._part * 6 + 6).forEach((b, i) => box(grid[i], `g${i + 1}`, b && (b.name || this._name(b.entity))));
    else if (pg.id === "home") this._items(pg).forEach((b, i) => box([14 + 142 * (i % 3), i < 3 ? 246 : 179, 134, 59], `v${i + 1}`, b && (b.name || this._name(b.entity))));
    else if (pg.kind === "e") {
      ids(this._draft.entity_pages?.[pg.n - 1]?.entities).slice(0, 8).forEach((e, i) => box([12 + 220 * (i % 2), 33 + 70 * Math.floor(i / 2), 212, 62], `r${i}`, this._name(e)));
    }
    return { width: 480, height: 320, background: "#080c10", housing: this._draft.housing_color, items, places, sketch: true };
  }

  _xStage() {
    const pg = this._pageNow();
    const key = `${pg.id}:${this._part}`;
    const r = (this._drawn?.key === key && this._drawn.r) || this._sketch(pg);
    const list = this._items(pg);
    const shapes = Object.entries(r.places || {}).flatMap(([name, place]) => {
      let id = null;
      let empty = false;
      if (pg.id === "home") {
        if (name === "qr" || name === "alarm") {
          id = name;
          empty = !r.items.some((i) => i.name === name);
        } else if (name === "chips") {
          id = name;
          empty = !r.items.some((i) => /^c\d$/.test(i.name));
        } else {
          id = Number(name.slice(1)) - 1;
          empty = !list[id];
        }
      } else if (pg.places) {
        id = this._part * 6 + Number(name.slice(1)) - 1;
        empty = !list[id];
        if (id >= pg.places) id = null;
      }
      if (id === null) return [];
      const [x, y, w, h] = place;
      const on = this._slot === id;
      const number = typeof id === "number";
      const label = number ? (empty ? this._t("x_empty_place", { n: id + 1 }) : `${list[id]?.name || this._name(list[id]?.entity)}, ${this._t("x_place", { n: id + 1 })}`) : this._t(`x_slot_${id}`);
      const half = w < 100; // the alarm and the QR code share one place
      const word = empty && !number ? `<text x="${x + w / 2 + (half ? 0 : 12)}" y="${y + h / 2 + (half ? 14 : 0)}" font-size="${half ? 13 : 15}" text-anchor="middle" dominant-baseline="central">${esc(this._t(`x_short_${id}`))}</text>` : "";
      // Without a value to show yet the panel leaves the place blank: say what is there
      const unseen = pg.id === "home" && number && !empty && !r.items.some((i) => i.name === name) ? `<text class="unseen" x="${x + 10}" y="${y + h / 2}" font-size="14" dominant-baseline="central">${esc((list[id].name || this._name(list[id].entity)).slice(0, 17))}</text>` : "";
      const cx = word && !half ? x + 24 : x + w / 2;
      const cy = y + h / 2 - (word && half ? 9 : 0);
      return `<g class="x-place ${empty ? "empty" : "full"} ${on ? "on" : ""}" role="button" tabindex="0" aria-label="${esc(label)}" aria-pressed="${on}" data-x="slot" data-v="${id}">
        <rect x="${x + 1}" y="${y + 1}" width="${w - 2}" height="${h - 2}" rx="9" />${empty ? `<path d="M${cx - 9} ${cy}h18M${cx} ${cy - 9}v18" />${word}` : unseen}</g>`;
    });
    const cover = pg.places || pg.id === "home" ? "" : `<rect width="${r.width}" height="${r.height}" fill="transparent" />`;
    return screenSvg({ ...r, items: r.items.map((i) => (pg.id === "home" ? i : { ...i, card: undefined })) }, false, shapes.join("") + cover, SIDES.map((side) => this._xKey(side)).join(""));
  }

  /** A button under the screen, in the drawing of the panel. */
  _xKey(side) {
    const { entity, name } = this._draft.hardware?.[side] || {};
    const text = entity ? name || this._name(entity) : this._t("x_key_relay", { n: SIDES.indexOf(side) + 1 });
    const on = this._slot === side;
    return `<button class="x-key ${on ? "on" : ""}" data-x="slot" data-v="${side}" aria-pressed="${on}" aria-label="${esc(`${this._t(`x_key_${side}`)}, ${text}`)}"><b>${esc(text)}</b></button>`;
  }

  _xKeySide(side) {
    const button = this._draft.hardware?.[side] || {};
    const relay = `relay${SIDES.indexOf(side) + 1}`;
    const field = (key) => `<div data-xf="${side}:${key}"></div>`;
    // This firmware has no double press and shows no other state; what is stored there stays in sight
    const stored = ["state_entity", "double_click_action"].filter((key) => button[key]);
    return `<h2>${esc(this._t(`x_key_${side}`))}</h2><p>${esc(this._t("x_key_about"))}</p>
      <div class="x-stack">${["entity", "name", "icon"].map(field).join("")}
        ${this._fields("hardware", [`hw_${relay}_fallback`])}<p class="note">${esc(this._t("x_relay_note"))}</p>
        ${X_HARDWARE.bars.get(this._draft) ? "" : `<div data-xf="hw:bars"></div>` /* switched off before: a way back */}
        <details class="x-stack" ${this._open.has("rc_extra") ? "open" : ""} data-xopen="extra"><summary>${esc(this._t("x_extra"))}</summary>
        ${["click_action", ...(holdDiffers(button) ? ["hold_select"] : []), "hold_action", ...stored].map(field).join("")}
        ${this._stored("panel_parts", [`${relay}_entity`])}</details></div>`;
  }

  /** Fields that only matter to who filled them in before. */
  _stored(cardId, keys) {
    return this._fields(cardId, keys.filter((key) => this._draft[key]));
  }

  _xUnder() {
    const pg = this._pageNow();
    const admin = this.admin;
    const button = (x, v, icon, key, vars) => `<button class="link" data-x="${x}" data-v="${v}"><ha-icon icon="${icon}"></ha-icon>${esc(this._t(key, vars))}</button>`;
    const some = this._items(pg).some(Boolean);
    const hint = !admin ? "" : pg.kind === "rc" ? "x_hint_rc" : pg.places || pg.id === "home" ? (some ? "x_hint_drag" : "x_hint_tap") : pg.kind === "e" ? "x_hint_list" : "";
    const flip = pg.places ? button("part", this._part ? 0 : 1, "mdi:swap-horizontal", this._part ? "x_first" : pg.places > 7 ? "x_second" : "x_seventh") : "";
    const drop = admin && (pg.kind === "own" || ["b", "e"].includes(pg.kind)) ? button("drop", "", "mdi:delete-outline", "x_drop") : "";
    const own = admin && pg.kind === "rc" ? button("own", "", "mdi:pencil-outline", "x_rc_own") : "";
    const named = admin && pg.n && ["b", "e"].includes(pg.kind);
    const label = named ? this._draft[pg.kind === "b" ? "button_pages" : "entity_pages"]?.[pg.n - 1]?.label || "" : "";
    const packs = pg.id === "home" && this._drawn?.r?.packs ? `<p class="note">${esc(this._t("x_home_order"))}</p>` : "";
    return `${packs}<div class="x-under"><p>${hint ? esc(this._t(hint)) : ""}</p>${flip}${own}${drop}</div>
      ${named ? `<label class="namefield">${esc(this._t("x_page_name"))}<input type="text" maxlength="32" data-xc="label" value="${esc(label)}" placeholder="${esc(this._t(pg.kind === "b" ? "card_buttons" : "x_list", { n: pg.n }))}" /></label>` : ""}
      ${pg.kind === "b" && pg.n && !some ? `<p class="note">${esc(this._t("x_page_empty"))}</p>` : ""}`;
  }

  _xSide() {
    const pg = this._pageNow();
    if (!this.admin) return `<h2>${esc(pg.label)}</h2><p class="note">${esc(this._t("read_only"))}</p>`;
    const at = this._slot;
    if (SIDES.includes(at)) return this._xKeySide(at);
    if (typeof at === "number" && (pg.places || pg.id === "home")) {
      const item = this._items(pg)[at];
      if (item?.indoor) return this._xHome("in");
      return item && !this._pick ? this._xItem(pg, at, item) : this._xPicker(pg, at, item);
    }
    if (pg.id === "home") return this._xHome(at);
    if (pg.places) return `<h2>${esc(this._t("x_tap"))}</h2><p>${esc(this._t("x_tap_more"))}</p>`;
    const head = `<h2>${esc(pg.label)}</h2><p>${esc(this._t(`x_about_${pg.kind === "e" ? "list" : pg.id}`))}</p>`;
    if (pg.kind === "e") return `${head}<div class="x-stack">${this._fields(`entities_${pg.n}`, ["entities"])}</div>`;
    if (pg.id === "timer") return `${head}<div class="x-stack">${this._fields("custom", ["custom_timer_phones"])}</div><p class="note">${esc(this._t("x_timer_note"))}</p>`;
    if (pg.id === "media") return `${head}<div class="x-stack">${this._fields("custom", ["custom_media_entity"])}</div>`;
    if (pg.id === "utilities") return `${head}<div class="x-stack">${this._fields("utilities", ["ut_title"])}</div>`;
    if (pg.id === "climate") {
      const found = this._rcPart("climate")?.items.length ? `<h3>${esc(this._t("x_g_roomcontrol"))}</h3>${this._xRows("climate")}` : "";
      return `${head}${found}<div class="x-stack">${this._fields("climate", ["climate_entity", "climate_chip_visibility"])}${this._fields("page_values", ["climate_values"])}
        ${this._stored("custom", ["custom_thermostat_relay"])}${this._stored("panel_parts", ["thermostat_entity"])}</div><p class="note">${esc(this._t("x_climate_note"))}</p>`;
    }
    return head;
  }

  _xPicker(pg, at, item) {
    return `<h2>${esc(this._t("x_what", { n: at + 1 }))}</h2>
      <input class="search" type="search" data-xc="query" placeholder="${esc(this._t("x_search"))}" aria-label="${esc(this._t("x_search"))}" value="${esc(this._query)}" />
      ${item ? `<button class="link" data-x="keep"><ha-icon icon="mdi:arrow-left"></ha-icon>${esc(item.name || this._name(item.entity))}</button>` : ""}
      <div class="x-list" data-xlist>${this._choiceList(pg)}</div>`;
  }

  _xItem(pg, at, item) {
    const value = pg.id === "home" ? `home_value_${this._homePlaces()[at]}` : "";
    const list = this._items(pg);
    const rc = pg.kind === "rc" || this._hass.entities?.[item.entity]?.platform === "roomcontrol";
    const places = list
      .map((b, i) => (b || pg.kind !== "rc" ? `<option value="${i}" ${i === at ? "selected" : ""}>${esc(this._t("x_place_up", { n: i + 1 }))}${b && i !== at ? `, ${esc(this._t("x_swaps", { name: b.name || this._name(b.entity) }))}` : ""}</option>` : ""))
      .join("");
    const other = { room: "house", house: "room" }[pg.part];
    const away = other && this._rcPart(other)?.pages.length ? `<option value="part">${esc(this._t("x_to_page", { page: this._rcPart(other).title }))}</option>` : "";
    const fields =
      pg.id === "home"
        ? `${this._fields(value, ["hv_name", "hv_icon", "hv_graph"])}
           <details class="x-stack" ${this._open.has("rc_extra") ? "open" : ""} data-xopen="extra"><summary>${esc(this._t("x_extra"))}</summary>
           ${this._fields(value, ["hv_icon_color", "hv_label_color", "hv_graph_min", "hv_graph_max"])}</details>`
        : pg.kind === "rc"
          ? ""
          : `<div data-xf="b:name"></div><div data-xf="b:confirm"></div>
             <details class="x-stack" ${this._open.has("rc_extra") ? "open" : ""} data-xopen="extra"><summary>${esc(this._t("x_extra"))}</summary>
             ${["icon", "icon_color", "state_entity", "action", "hold_action"].map((k) => `<div data-xf="b:${k}"></div>`).join("")}</details>`;
    return `<h2 class="x-title">${this._icon(item.entity, item.icon)}<span>${esc(item.name || this._name(item.entity))}</span></h2>
      <p><span class="chip ${rc ? "ok" : "x-ha"}">${esc(this._t(rc ? "x_from_rc" : "x_from_ha"))}</span> <small>${esc(item.entity)}</small></p>
      <div class="x-stack">${fields}
        <label class="namefield">${esc(this._t("x_place_label"))}<select data-xc="place">${places}${away}</select></label></div>
      <p class="x-acts"><button class="link" data-x="other"><ha-icon icon="mdi:swap-horizontal"></ha-icon>${esc(this._t("x_other_item"))}</button>
      <button class="link" data-x="remove"><ha-icon icon="${pg.kind === "rc" ? "mdi:eye-off-outline" : "mdi:close"}"></ha-icon>${esc(this._t(pg.kind === "rc" ? "x_hide" : "x_clear"))}</button></p>`;
  }

  /** The home page: its values, the two fixed places, and what the time and the weather come from. */
  _xHome(at) {
    const s = this._draft;
    const back = `<button class="link" data-x="slot" data-v=""><ha-icon icon="mdi:arrow-left"></ha-icon>${esc(this._t("x_home"))}</button>`;
    if (at === "qr") return `${back}<h2>${esc(this._t("x_slot_qr"))}</h2><p>${esc(this._t("x_about_qr"))}</p><div class="x-stack">${this._fields("qrcode", ["qr_home_button", "qr_title", "qr_value", "qr_entity"])}</div>`;
    if (at === "alarm") return `${back}<h2>${esc(this._t("x_slot_alarm"))}</h2><p>${esc(this._t("x_about_alarm"))}</p><div class="x-stack">${this._fields("custom", ["custom_alarm_entity", "custom_alarm_button", "custom_alarm_button_name", "custom_alarm_exit_s", "custom_alarm_entry_s", "custom_night_alarm"])}</div>`;
    if (at === "chips") return `${back}<h2>${esc(this._t("x_slot_chips"))}</h2><p>${esc(this._t("x_about_chips"))}</p><div class="x-stack">${this._fields("chips", ["chips"])}</div>`;
    if (at === "in") return `${back}<h2>${esc(this._t("x_slot_in"))}</h2><div class="x-stack">${this._fields("home", ["show_indoor_temp", "indoor_temp_entity"])}
      ${this._fields("custom", ["custom_temp_offset"])}<p class="note">${esc(this._t("x_offset_note"))}</p></div>`;
    const row = (id, icon, name, text, entity) => `<button class="x-row" data-x="slot" data-v="${id}">${icon}<span class="grow">${esc(name)}</span><small${entity ? ` data-xstate="${esc(entity)}"` : ""}>${esc(text)}</small></button>`;
    const values = this._items();
    const free = values.indexOf(null);
    const qr = s.qrcode?.home_button && (s.qrcode.value || s.qrcode.entity);
    return `<h2>${esc(this._t("x_home"))}</h2><h3>${esc(this._t("x_values"))}</h3>
      ${row("in", `<ha-icon icon="mdi:thermometer"></ha-icon>`, this._t("x_slot_in"), this._t(s.show_indoor_temp === false ? "x_off" : "x_on"))}
      ${values.map((v, i) => !v?.entity ? "" : row(i, this._icon(v.entity, v.icon), v.name || this._name(v.entity), "", v.entity)).join("")}
      ${free >= 0 ? row(free, `<ha-icon icon="mdi:plus"></ha-icon>`, this._t("x_add_value"), "") : ""}
      <h3>${esc(this._t("x_fixed"))}</h3>
      ${row("chips", `<ha-icon icon="mdi:dots-horizontal-circle-outline"></ha-icon>`, this._t("x_slot_chips"), ids(s.chips).length || this._t("x_off"))}
      ${row("qr", `<ha-icon icon="mdi:qrcode"></ha-icon>`, this._t("x_slot_qr"), this._t(qr ? "x_on" : "x_off"))}
      ${row("alarm", `<ha-icon icon="mdi:shield-home-outline"></ha-icon>`, this._t("x_slot_alarm"), s.custom_alarm_entity ? this._name(s.custom_alarm_entity) : this._t("x_off"))}
      <h3>${esc(this._t("x_weather"))}</h3><div class="x-stack">${this._fields("home", ["weather_entity", "show_outdoor_temp", "outdoor_temp_entity", "weather_forecast_max_first"])}</div>`;
  }

  /** The buttons or blocks of a part of RoomControl, to hide and to put in order. */
  _xRows(part) {
    const items = (this._rcPart(part)?.items || []).filter((i) => !i.away);
    const moves = part !== "climate";
    return items
      .map((i, at) => {
        const step = (by, icon, key) => `<button class="icon" data-x="step" data-v="${esc(JSON.stringify([part, i.key, by]))}" ${items[at + by] ? "" : "disabled"} title="${esc(this._t(key))}" aria-label="${esc(`${i.name}: ${this._t(key)}`)}"><ha-icon icon="${icon}"></ha-icon></button>`;
        return `<div class="x-line ${i.hidden ? "off" : ""}"><ha-icon icon="${esc(i.icon || "mdi:circle-small")}"></ha-icon><span class="grow">${esc(i.name)}</span>
          ${this.admin ? `${moves ? step(-1, "mdi:arrow-up", "x_up") + step(1, "mdi:arrow-down", "x_down") : ""}
          <button class="icon" data-x="eye" data-v="${esc(i.key)}" aria-pressed="${!i.hidden}" title="${esc(this._t(i.hidden ? "x_show" : "x_hide"))}" aria-label="${esc(`${i.name}: ${this._t(i.hidden ? "x_show" : "x_hide")}`)}"><ha-icon icon="${i.hidden ? "mdi:eye-off-outline" : "mdi:eye-outline"}"></ha-icon></button>` : ""}</div>`;
      })
      .join("");
  }

  _xAuto() {
    const chosen = this._draft.custom_roomcontrol ?? roomControlDefault;
    const note = CARDS.find((c) => c.id === "custom").fields.find((f) => f.note).note(this._draft, this);
    const hidden = ["room", "house"].flatMap((part) => (this._rcPart(part)?.items || []).filter((i) => i.hidden && !i.away));
    const left = ["room", "house"].reduce((n, part) => n + Math.max(0, this._rcPart(part)?.left_out || 0), 0);
    const lists = ["energy", "departure"].filter((part) => this._rcPart(part)?.items.length);
    return `<h2>${esc(this._t("x_auto"))}</h2><p class="note">${esc(this._t("x_auto_hint"))}</p>
      <div class="x-pages x-chips">${ROOMCONTROL_PARTS.map((part) => {
        const on = chosen.includes(part);
        return `<button class="${on ? "on" : ""}" aria-pressed="${on}" data-x="rc" data-v="${part}" title="${esc(this._t(`o_rc_${part}`))}" ${this.admin ? "" : "disabled"}>${esc(this._t(`x_rc_${part}`))}<ha-icon icon="${on ? "mdi:eye-outline" : "mdi:eye-off-outline"}"></ha-icon></button>`;
      }).join("")}</div>${note}
      ${left ? `<p class="note warn">${esc(this._t("x_left_out", { n: left }))}</p>` : ""}
      ${hidden.length ? `<h3>${esc(this._t("x_hidden"))}</h3><div class="x-pages x-chips">${hidden.map((i) => `<button data-x="eye" data-v="${esc(i.key)}" title="${esc(this._t("x_show"))}" ${this.admin ? "" : "disabled"}><ha-icon icon="${esc(i.icon)}"></ha-icon>${esc(i.rooms ? `${i.name} (${i.rooms})` : i.name)}<ha-icon icon="mdi:eye-off-outline"></ha-icon></button>`).join("")}</div>` : ""}
      ${lists.map((part) => `<details data-xopen="${part}" ${this._open.has(`rc_${part}`) ? "open" : ""}><summary>${esc(this._t("x_arrange", { part: this._t(`x_rc_${part}`) }))}</summary>${this._xRows(part)}</details>`).join("")}`;
  }

  _tooLate() {
    const idle = Number(this._draft.custom_idle_s ?? 0);
    const sleep = Number(this._draft.custom_sleep_s ?? 60);
    return idle > 0 && sleep > 0 && idle >= sleep;
  }

  _xTimes() {
    return this._tooLate() ? `<span class="err">${esc(this._t("x_too_late"))}</span>` : esc(this._t("x_times"));
  }

  _xScope() {
    if (this._mode !== "panel" || !this._custom || !this._profileName()) return "";
    const n = (this._main._panels || []).filter((p) => p.profile_id === this._data.profile_id).length;
    return `<label class="x-scope">${esc(this._t("x_scope"))} <select data-xc="scope">
      <option value="panel">${esc(this._t("x_scope_panel", { name: this.title() }))}</option>
      <option value="profile" ${this._scope === "profile" ? "selected" : ""}>${esc(this._t(n === 1 ? "x_scope_profile_one" : "x_scope_profile", { profile: this._profileName(), n }))}</option></select></label>`;
  }

  /** Ask for the drawing of the page in sight and for what RoomControl fills in, with the unsaved changes. */
  async _loadStage() {
    if (!this._data || !this._hass) return;
    const pg = this._pageNow();
    const key = `${pg.id}:${this._part}`;
    const seq = (this._seq = (this._seq || 0) + 1);
    const source = this._mode === "profile" ? { profile_id: this._id } : { entry_id: this._id };
    const settings = Object.fromEntries(Object.entries(this._draft).filter(([, v]) => v !== null && v !== undefined));
    // An own page that is still empty: without RoomControl, which fills the first page that is free
    const alone = pg.kind === "b" && !this._items(pg).some(Boolean) ? { custom_roomcontrol: [] } : {};
    const draw = pg.draw && `${pg.draw}${this._part ? "-2" : ""}`;
    const asked = [
      draw ? this._ws({ type: "nspanel_easy/preview/render", page: draw, firmware: "custom", ...source, settings: { ...settings, ...alone } }) : null,
      this._ws({ type: "nspanel_easy/roomcontrol", ...source, settings }),
    ].map((p) => Promise.resolve(p).catch(() => undefined));
    const [r, rc] = await Promise.all(asked);
    if (seq !== this._seq) return;
    const before = this._rc;
    if (rc) this._rc = rc;
    if (r) this._pv = { now: r };
    // Not drawn on purpose (null), or the drawing asked for is not this page: the plain drawing
    this._drawn = { key, r: r && r.page === draw ? r : null };
    this._paint(true);
    // RoomControl's pages came or went: the page in sight can be another one now
    if (!same(before, this._rc) && this._pageNow().draw !== pg.draw) this._schedulePreview(0);
  }

  _xClick(el) {
    const { x, v } = el.dataset;
    if (x === "page") this._openPage(v);
    else if (x === "menu") this._menu = !this._menu;
    else if (x === "slot") {
      this._slot = v === "" ? null : /^\d+$/.test(v) ? Number(v) : v;
      this._pick = false;
      this._query = "";
    } else if (x === "part") {
      this._part = Number(v);
      this._slot = this._pageNow().kind === "b" ? this._part * 6 : null;
      this._pick = false;
    } else if (x === "keep") this._pick = false;
    else if (x === "other") this._pick = true;
    if (!["page", "menu", "slot", "part", "keep", "other"].includes(x)) {
      if (!this.admin) return;
      this._menu = false;
      if (x === "put") this._putItem(v);
      else if (x === "remove") this._removeItem(this._slot);
      else if (x === "add") this._addPage(v);
      else if (x === "drop") this._dropPage();
      else if (x === "own") {
        if (this._rcOwn(this._pageNow())) {
          this._openPage(this._page);
          this._changed();
        }
      } else if (x === "eye") {
        this._rcArrange([], (_order, hidden) => (hidden.has(v) ? hidden.delete(v) : hidden.add(v)));
        this._changed();
      } else if (x === "step") {
        const [part, key, by] = JSON.parse(v);
        const seen = this._rcPart(part).items.filter((i) => !i.away).map((i) => i.key);
        const other = seen[seen.indexOf(key) + by];
        this._rcArrange([part], (order) => {
          const keys = order[part];
          const [a, b] = [keys.indexOf(key), keys.indexOf(other)];
          [keys[a], keys[b]] = [other, key];
        });
        this._changed();
      } else if (x === "rc") {
        const field = CARDS.find((c) => c.id === "custom").fields.find((f) => f.key === "custom_roomcontrol");
        const chosen = field.get(this._draft);
        field.set(this._draft, chosen.includes(v) ? chosen.filter((p) => p !== v) : [...chosen, v]);
        this._changed();
      } else if (x === "follow") {
        for (const key of CARDS.find((c) => c.id === v).keys) {
          this._follow.add(key);
          this._draft[key] = clone(this._data.profile[key]);
        }
        this._kept = {};
        this._openPage("home");
        this._refresh();
        this._render();
        this._schedulePreview(0);
      }
      return;
    }
    if (x !== "menu") this._menu = false;
    this._paint();
    if (x === "page" || x === "part") this._schedulePreview(0);
    if (x === "slot" && v !== "" && matchMedia("(max-width: 999px)").matches) this.querySelector(".x-side").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  _xInput(el, live) {
    const pg = this._pageNow();
    const what = el.dataset.xc;
    if (what === "query") {
      this._query = el.value;
      const list = this.querySelector("[data-xlist]");
      list.innerHTML = this._choiceList(pg);
      this._showStates();
    } else if (what === "label") {
      (pg.kind === "b" ? page : epage)(this._draft, pg.n).label = el.value;
      this._refresh();
      if (!live) this._paint();
    } else if (live) return;
    else if (what === "scope") this._scope = el.value;
    else if (what === "place" && el.value === "part") {
      const other = pg.part === "room" ? "house" : "room";
      const { key } = this._items(pg)[this._slot];
      this._rcArrange(["room", "house"], (order) => {
        order[pg.part] = order[pg.part].filter((k) => k !== key);
        order[other] = [...order[other].filter((k) => k !== key), key];
      });
      this._slot = null;
      this._changed();
    } else if (what === "place") this._moveItem(this._slot, Number(el.value));
  }

  // Drag a filled place to another one to swap them, or off the screen to take it away; for a mouse and a finger.
  _dragStart(ev) {
    const el = ev.target.closest?.(".x-place.full");
    if (!el || ev.button || !this.admin || !/^\d+$/.test(el.dataset.v)) return;
    this._drag = { from: Number(el.dataset.v), x: ev.clientX, y: ev.clientY, name: this._items()[Number(el.dataset.v)], go: false };
    el.releasePointerCapture?.(ev.pointerId);
  }

  _dragMove(ev) {
    const d = this._drag;
    if (!d || (!d.go && Math.hypot(ev.clientX - d.x, ev.clientY - d.y) < 8)) return;
    if (!d.go) {
      d.go = true;
      d.ghost = document.createElement("div");
      d.ghost.className = "x-ghost";
      d.ghost.textContent = d.name.name || this._name(d.name.entity);
      this.appendChild(d.ghost);
    }
    ev.preventDefault();
    Object.assign(d.ghost.style, { left: `${ev.clientX}px`, top: `${ev.clientY}px` });
    const at = this.getRootNode().elementFromPoint(ev.clientX, ev.clientY);
    d.to = at?.closest?.(".x-place") || null;
    d.off = !at?.closest?.(".x-main svg.pv-screen");
    for (const el of this.querySelectorAll(".x-place")) el.classList.toggle("aim", el === d.to);
  }

  _dragEnd(cancelled) {
    const d = this._drag;
    this._drag = null;
    if (!d?.go) return;
    d.ghost.remove();
    for (const el of this.querySelectorAll(".x-place.aim")) el.classList.remove("aim");
    this._dragged = true; // the click that follows is not a tap
    setTimeout(() => (this._dragged = false), 60);
    if (cancelled) return;
    if (d.to && /^\d+$/.test(d.to.dataset.v)) this._moveItem(d.from, Number(d.to.dataset.v));
    else if (d.off) this._removeItem(d.from);
  }

  // ----- live preview ----------------------------------------------------

  _renderPreview() {
    return `
      <div class="pv">
        <div class="pv-head">
          <b>${esc(this._t("pv_title"))}</b>
          <span class="pv-tools ${this.dirty ? "" : "hidden"}">
            <span class="chip warn">${esc(this._t("unsaved"))}</span>
            <label class="pv-compare"><input type="checkbox" data-pv-compare ${this._pvCompare ? "checked" : ""} />${esc(this._t("pv_compare"))}</label>
          </span>
        </div>
        <div class="pv-pages pv-firmware">${this._pvFirmwares()}</div>
        <div class="pv-screens">${this._previewScreens()}</div>
        <div class="pv-pages pv-tabs">${this._pvTabs()}</div>
        <p class="note">${esc(this._t("pv_hint"))}</p>
        <p class="note pv-release">${esc(this._pvNote())}</p>
      </div>`;
  }

  /** The choice of firmware, for a profile that serves panels with both. */
  _pvFirmwares() {
    const { firmware, firmwares = [] } = this._pv.now || {};
    if (firmwares.length < 2) return "";
    return firmwares
      .map((fw) => `<button class="${fw === firmware ? "on" : ""}" data-pv-fw="${esc(fw)}">${esc(this._t(`pv_fw_${fw}`))}</button>`)
      .join("");
  }

  _pvNote() {
    const now = this._pv.now;
    return this._t(now?.firmware === "custom" ? "pv_note_custom" : "pv_note", { release: now?.release || "" });
  }

  _pvTabs() {
    const pages = this._pv.now?.pages || PV_TABS;
    const shown = WEATHER_PAGES.includes(this._pvPage) ? "weather01" : this._pvPage;
    // "-2": the second part of a page of buttons on the custom firmware, which shows 6 of the 8 at a time
    const label = (pg) =>
      pg.endsWith("-2")
        ? `${label(pg.slice(0, -2))} (${pg.startsWith("home") ? "7" : "7-8"})`
        : pg === "home"
        ? this._t("pv_page_home")
        : PV_PAGES.includes(pg)
          ? this._t(pg.startsWith("entity") ? "pv_page_entities" : "pv_page_buttons", { n: Number(pg.slice(-2)) })
          : this._t(`pv_page_${pg.replace(/0\d$/, "")}`);
    return pages
      .map((pg) => `<button class="${shown === pg ? "on" : ""}" data-pv-page="${pg}">${esc(label(pg))}</button>`)
      .join("");
  }

  _previewScreens() {
    if (!this._pv.now) return `<div class="pv-screen loading"></div>`;
    const dirty = this.dirty && this._pv.draft;
    if (dirty && this._pvCompare) {
      return `<div class="pv-pair">
          <figure>${this._screen(this._pv.now)}<figcaption>${esc(this._t("pv_now"))}</figcaption></figure>
          <figure>${this._screen(this._pv.draft)}<figcaption>${esc(this._t("pv_change"))}</figcaption></figure>
        </div>`;
    }
    const shown = dirty ? this._pv.draft : this._pv.now;
    return this._screen(shown);
  }

  _screen(r) {
    return screenSvg(r);
  }

  _schedulePreview(delay) {
    clearTimeout(this._pvTimer);
    this._pvTimer = setTimeout(() => this._loadPreview(), delay);
  }

  async _loadPreview() {
    if (!this._data || !this._hass) return;
    if (this._custom) {
      if (this._tab === "settings") await this._loadStage();
      return;
    }
    const source = this._mode === "profile" ? { profile_id: this._id } : { entry_id: this._id };
    const base = { type: "nspanel_easy/preview/render", page: this._pvPage, ...source };
    if (this._pvFirmware) base.firmware = this._pvFirmware;
    try {
      const now = await this._ws(base);
      const draft = this.dirty && !this._invalid() ? await this._ws({ ...base, settings: this._draft }) : null;
      this._pv = { now, draft };
      this._pvPage = now.page; // a page that is not drawn for this firmware: its home page
    } catch (err) {
      const note = this.querySelector(".pv-release");
      if (err?.code === "unavailable" && note) note.textContent = this._t("pv_no_layout");
      return; // keep the last preview; invalid unsaved settings are shown once they are valid
    }
    const host = this.querySelector(".pv-screens");
    if (host) host.innerHTML = this._previewScreens();
    const release = this.querySelector(".pv-release");
    if (release) release.textContent = this._pvNote();
    const firmwares = this.querySelector(".pv-firmware");
    if (firmwares) firmwares.innerHTML = this._pvFirmwares();
    const tabs = this.querySelector(".pv-tabs");
    if (tabs) tabs.innerHTML = this._pvTabs();
    const tools = this.querySelector(".pv-tools");
    if (tools) tools.classList.toggle("hidden", !this.dirty);
    this._fitTexts();
  }

  _fitTexts() {
    fitTexts(this);
  }

  _openCardFromPreview(cardId) {
    this._tab = "settings";
    if (this._custom && cardId === "climate") this._xClick({ dataset: { x: "page", v: "climate" } });
    if (this._custom && cardId === "home") this._xClick({ dataset: { x: "slot", v: "" } });
    if (this._custom && !this.querySelector(`[data-card="${cardId}"]`)) return;
    this._open.add(cardId);
    this._render();
    this.querySelector(`[data-card="${cardId}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  _renderCard(card, open) {
    const panel = this._mode === "panel" && !this._custom; // there a change itself makes it the panel's own
    const own = panel && card.keys.some((k) => this._own.has(k));
    const chip = panel ? `<span class="chip ${own ? "warn" : "ok"}">${esc(this._t(own ? "own_chip" : "from_profile"))}</span>` : "";
    const editable = this.admin && (!panel || own);
    return `
      <div class="grp ${open ? "open" : ""}">
        <button class="grp-head" data-card="${card.id}">
          <span class="tile ${card.tone}"><ha-icon icon="${card.icon}"></ha-icon></span>
          <span class="grp-text"><span class="grp-title">${esc(this._cardTitle(card))} ${chip}</span>
            <span class="grp-sum" data-sum="${card.id}">${esc(this._summary(card))}</span></span>
          <ha-icon class="chev" icon="mdi:chevron-down"></ha-icon>
        </button>
        ${
          open
            ? `<div class="grp-body fields">
                ${
                  panel
                    ? `<label class="ownrow"><input type="checkbox" data-own="${card.id}" ${own ? "checked" : ""} ${this.admin ? "" : "disabled"} />
                         <span><b>${esc(this._t("own"))}</b><br /><small>${esc(this._t(card.n ? card.hint || "own_pages_hint" : "own_hint"))}</small></span></label>`
                    : ""
                }
                ${card.fields.map((f, i) => `<div class="field" data-field="${card.id}:${i}" data-editable="${editable ? 1 : 0}"></div>${f.note ? `<div data-note="${card.id}">${f.note(this._draft, this)}</div>` : ""}`).join("")}
                <div class="err" data-err="${card.id}">${esc(this._cardError(card) || "")}</div>
              </div>`
            : ""
        }
      </div>`;
  }

  _mountFields() {
    for (const slot of this.querySelectorAll("[data-field]:empty")) {
      const [cardId, index] = slot.dataset.field.split(":");
      const field = CARDS.find((c) => c.id === cardId).fields[Number(index)];
      this._mountField(slot, field, this._t(`${this._custom && X_LABELS.includes(field.key) ? "x" : "f"}_${field.key}`), this._draft, slot.dataset.editable !== "1");
    }
    for (const slot of this.querySelectorAll("[data-xf]:empty")) {
      const [what, key] = slot.dataset.xf.split(":");
      if (what === "hw") this._mountField(slot, X_HARDWARE[key], this._t(`x_hw_${key}`), this._draft, !this.admin);
      else if (SIDES.includes(what)) this._mountField(slot, keyField(what, key), this._t(`o_f_${key}`), this._draft, !this.admin);
      else {
        // A field of the button on the chosen place, which stays the same object until another place is chosen
        const field = { ...plain(key, X_BUTTON[key]), key, set: (item, v) => (v === "" || v === null || v === undefined || v === false ? delete item[key] : (item[key] = v)) };
        this._mountField(slot, field, this._t(`o_f_${key}`), this._items()[this._slot], !this.admin);
      }
    }
  }

  /** One field of "target" (the settings, or a button in them). */
  _mountField(slot, field, label, target, disabled) {
    const value = field.get(target);
    const changed = (v) => {
      field.set(target, v);
      this._refresh();
    };
    if (!customElements.get("ha-selector")) {
      slot.appendChild(this._fallbackField(field, label, value, disabled, changed));
      return;
    }
    const el = document.createElement("ha-selector");
    el.hass = this._hass;
    el.selector = field.object
      ? this._objectSelector(field.object)
      : field.labels
        ? {
            select: {
              ...field.selector.select,
              options: field.selector.select.options.map((v) => ({ value: v, label: this._t(field.labels[v]) })),
            },
          }
        : field.selector;
    el.value = value;
    el.label = label;
    el.disabled = disabled;
    el.required = false;
    el.addEventListener("value-changed", (ev) => {
      ev.stopPropagation();
      el.value = ev.detail.value;
      changed(ev.detail.value);
    });
    slot.appendChild(el);
  }

  /** Plain inputs when Home Assistant's selectors are not available. */
  /** HA's object selector with a form per item; the field labels are translated here. */
  _objectSelector(spec) {
    const fields = {};
    for (const [name, selector, required] of spec.fields) {
      fields[name] = { label: this._t(`o_f_${name}`), selector, required: Boolean(required) };
    }
    return { object: { multiple: Boolean(spec.multiple), label_field: spec.fields[0][0], fields } };
  }

  _fallbackField(field, label, value, disabled, changed) {
    const wrap = document.createElement("label");
    wrap.className = "fallback";
    wrap.textContent = label;
    if (field.object) {
      // Without HA's selectors: the items as JSON.
      const area = document.createElement("textarea");
      area.disabled = disabled;
      area.rows = 4;
      area.value = JSON.stringify(value ?? (field.object.multiple ? [] : {}));
      area.addEventListener("change", () => {
        try {
          changed(JSON.parse(area.value));
        } catch (_err) {
          // keep the last valid value
        }
      });
      wrap.appendChild(area);
      return wrap;
    }
    const input = document.createElement("input");
    input.disabled = disabled;
    if (field.selector.boolean) {
      input.type = "checkbox";
      input.checked = Boolean(value);
      input.addEventListener("change", () => changed(input.checked));
    } else {
      input.type = "text";
      input.value = Array.isArray(value) ? value.join(", ") : value ?? "";
      input.addEventListener("input", () => {
        const v = input.value;
        changed(field.selector.entity?.multiple ? v.split(",").map((x) => x.trim()).filter(Boolean) : v.trim());
      });
    }
    wrap.appendChild(input);
    return wrap;
  }

  _renderDelete() {
    const users = (this._main._panels || []).filter((p) => p.profile_id === this._id);
    const others = (this._profiles || []).filter((pr) => pr.profile_id !== this._id);
    let body = `<p>${esc(this._t("delete_unused"))}</p>`;
    if (users.length && !others.length) body = `<p>${esc(this._t("delete_need_other"))}</p>`;
    else if (users.length) {
      body = `<p>${esc(users.map((p) => p.name).join(", "))}. ${esc(this._count("delete_move", users.length))}</p>
        <select id="emoveto">${others.map((pr) => `<option value="${esc(pr.profile_id)}">${esc(pr.name)}</option>`).join("")}</select>`;
    }
    return `
      <div class="confirm">
        <b>${esc(this._t("delete_title"))}</b>
        ${body}
        <div class="actions">
          <button class="link" data-eact="delete-cancel">${esc(this._t("cancel"))}</button>
          <button class="primary danger" data-eact="delete-confirm" ${users.length && !others.length ? "disabled" : ""}>${esc(this._t("delete"))}</button>
        </div>
      </div>`;
  }

  async _duplicate() {
    if (this.dirty) {
      this._main._toast(this._t("unsaved_first"));
      return;
    }
    try {
      const { profile_id } = await this._ws({
        type: "nspanel_easy/profiles/create",
        name: this._t("copy_name", { name: this._data.name }).slice(0, 64),
        copy_from: this._id,
      });
      this._main._toast(this._t("duplicated"));
      this._main._openView("profile", profile_id);
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  async _delete() {
    const msg = { type: "nspanel_easy/profiles/delete", profile_id: this._id };
    const moveTo = this.querySelector("#emoveto")?.value;
    if (moveTo) msg.move_to = moveTo;
    const moved = (this._main._panels || []).filter((p) => p.profile_id === this._id).map((p) => p.name).join(", ");
    const to = (this._profiles || []).find((pr) => pr.profile_id === moveTo)?.name;
    try {
      await this._ws(msg);
      this._main._open.add(moveTo); // the panels are there now
      this._main._toast(moved && to ? this._t("deleted_moved", { panels: moved, profile: to }) : this._t("deleted"));
      this._main._closeView(true);
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  // ----- diagnostics of one panel ------------------------------------------

  async _loadDiagnostics() {
    try {
      this._diag = await this._ws({ type: "nspanel_easy/panel/diagnostics", entry_id: this._id });
    } catch (err) {
      this._diag = { error: err?.message || err?.code || String(err) };
    }
    if (this._tab === "diagnostics") this._render();
  }

  _renderDiagnostics() {
    if (!this._diag) {
      this._loadDiagnostics();
      return `<p class="empty">${esc(this._t("loading"))}</p>`;
    }
    if (this._diag.error) return `<p class="empty">${esc(this._diag.error)}</p>`;
    const d = this._diag;
    const r = d.runtime;
    const p = this._main._panelById(this._id);
    const time = (iso) => (iso ? `${new Date(iso).toLocaleString(this._hass?.locale?.language)} (${this._main._ago(iso)})` : this._t("never"));
    const rows = [
      ["d_model", d.model || "-"],
      ["firmware", d.firmware || "-"],
      ["d_min_esphome", d.contract.min_esphome_version],
      ["d_api_seen", r?.api_version || "-"],
      ["d_api_expected", d.contract.api_version],
      ["panel_compat", this._t(`compat_${r?.compatibility || p?.compatibility || "unknown"}`)],
      ["panel_state", this._t(!r ? "not_loaded" : r.available ? "online_state" : "offline_state")],
      ["d_prefix", r?.prefix || "-"],
      ["d_last_event", time(r?.last_event)],
      ["last_sent", time(r?.last_settings_sent)],
      ["d_errors", String(r?.errors ?? 0)],
    ];
    const log = r
      ? r.log.length
        ? `<ul class="log">${r.log
            .map(
              (item) => `<li class="${item.level === "error" ? "bad" : ""}">
                <span class="when">${esc(new Date(item.time).toLocaleTimeString(this._hass?.locale?.language))}</span>
                <span class="what">${esc(this._t(`k_${item.kind}`))}</span>
                <span class="detail">${esc(item.detail)}</span></li>`,
            )
            .join("")}</ul>`
        : `<p class="note">${esc(this._t("d_log_empty"))}</p>`
      : `<p class="note">${esc(this._t("d_not_loaded"))}</p>`;
    return `
      <div class="grp open"><div class="grp-body pinfo">
        ${rows.map(([k, v]) => `<div class="kv"><span>${esc(this._t(k))}</span><span>${esc(v)}</span></div>`).join("")}
        <div class="actions">
          <button class="link" data-eact="diag-refresh"><ha-icon icon="mdi:refresh"></ha-icon>${esc(this._t("d_refresh"))}</button>
          ${this.admin && r ? `<button class="link" data-eact="diag-download"><ha-icon icon="mdi:download"></ha-icon>${esc(this._t("d_download"))}</button>` : ""}
        </div>
      </div></div>
      <div class="grp open"><div class="grp-body pinfo">
        <b>${esc(this._t("d_log"))}</b>
        ${log}
        <p class="note">${esc(this._t("d_hint"))}</p>
      </div></div>`;
  }

  // ----- ESPHome configuration of one panel -------------------------------

  async _loadEsphome() {
    this._esp = { loading: true };
    try {
      this._esp = await this._ws({ type: "nspanel_easy/panel/esphome", entry_id: this._id });
      this._espDraftFrom(this._esp);
    } catch (err) {
      this._esp = { status: "error", error: err?.message || err?.code || String(err) };
    }
    if (this._tab === "esphome") this._render();
  }

  _espDraftFrom(e) {
    const subs = {};
    for (const key of ESP_RELAYS) subs[key] = e?.substitutions?.[key] ?? "0";
    if (e?.status === "not_found" && e.new) {
      // A new configuration: the upstream defaults (TFT upload on, no climate)
      this._espDraft = { addons: { upload_tft: true }, subs, language: e.new.language };
      return;
    }
    this._espDraft = e?.status === "ok" ? { addons: { ...(e.addons || {}) }, subs } : null;
  }

  _espChanges() {
    const e = this._esp;
    const d = this._espDraft;
    if (!e || !d) return null;
    const addons = Object.fromEntries(Object.entries(d.addons).filter(([k, v]) => Boolean(e.addons?.[k]) !== v));
    const subs = Object.fromEntries(Object.entries(d.subs).filter(([k, v]) => (e.substitutions?.[k] ?? "0") !== v));
    return Object.keys(addons).length || Object.keys(subs).length ? { addons, subs } : null;
  }

  async _espSave(restore) {
    const changes = this._espChanges();
    if (!restore && !changes) return;
    if (restore === "create") this._main._toast(this._t("esp_creating"));
    this._espBusy = true;
    this._render();
    try {
      const d = this._espDraft;
      const msg = restore === "create"
        ? { type: "nspanel_easy/panel/esphome/create", entry_id: this._id, language: d.language, addons: d.addons, substitutions: d.subs }
        : restore
          ? { type: "nspanel_easy/panel/esphome/restore", entry_id: this._id }
          : { type: "nspanel_easy/panel/esphome/addons", entry_id: this._id, addons: changes.addons, substitutions: changes.subs };
      this._esp = await this._ws(msg);
      this._espDraftFrom(this._esp);
      this._main._toast(this._t(restore === "create" ? "esp_created" : restore ? "esp_restored" : "esp_saved"));
    } catch (err) {
      const code = String(err?.message || err?.code || err).split(":")[0];
      const known = `esp_err_${code}`;
      this._main._toast(this._t(TEXTS.en[known] ? known : "save_failed", { error: err?.message || err?.code || err }));
    }
    this._espBusy = false;
    this._render();
  }

  /** The add-on's name with an info button; its explanation shows below the row when opened. */
  _addonLabel(key, label) {
    const open = this._espInfo?.has(key);
    return `<span class="addon-name">${esc(label || this._t(`addon_${key}`))}
      <button class="icon small" data-eact="esp-info" data-key="${key}" title="${esc(this._t("esp_info"))}" aria-expanded="${open ? "true" : "false"}">
        <ha-icon icon="${open ? "mdi:information" : "mdi:information-outline"}"></ha-icon></button></span>`;
  }

  _addonInfo(key) {
    if (!this._espInfo?.has(key)) return "";
    const custom = this._esp?.custom;
    const doc = !custom && ADDON_DOCS[key];
    return `<div class="addon-info">${esc(this._t(custom ? "addon_info_bluetooth_custom" : `addon_info_${key}`))}${
      doc ? ` <a href="${UPSTREAM_DOCS}${doc}" target="_blank" rel="noreferrer">${esc(this._t("esp_info_more"))}</a>` : ""
    }</div>`;
  }

  _renderEspAddons(e, creating = false) {
    const d = this._espDraft;
    if (!creating && (!this.admin || !e.writable || !d)) {
      return Object.entries(e.addons || {})
        .map(
          ([key, on]) => `<div class="kv">${this._addonLabel(key)}
            <span class="chip ${on ? "ok" : ""}">${esc(this._t(on ? "esp_on" : "esp_off"))}</span></div>${this._addonInfo(key)}`,
        )
        .join("") + (this.admin && !e.writable ? `<p class="note">${esc(this._t("esp_read_only"))}</p>` : "");
    }
    const climate = ESP_CLIMATE.find((m) => d.addons[m]) || "";
    const relay = (key) => `<div class="kv"><span>${esc(this._t(`esp_${key}`))}</span><span>
        <select data-esp-sub="${key}">${["0", "1", "2"].map((v) => `<option value="${v}" ${d.subs[key] === v ? "selected" : ""}>${esc(this._t(`esp_relay_${v}`))}</option>`).join("")}</select></span></div>`;
    const toggle = (key, disabled) => `<div class="kv">${this._addonLabel(key)}
        <input type="checkbox" class="switch" data-esp-addon="${key}" ${d.addons[key] ? "checked" : ""} ${disabled ? "disabled" : ""} /></div>${this._addonInfo(key)}`;
    const changes = this._espChanges();
    const heats = ["climate_heat", "climate_dual", "climate_pid_single", "climate_pid_dual"].includes(climate);
    const cools = ["climate_cool", "climate_dual", "climate_pid_dual"].includes(climate);
    return `${e.custom ? toggle("bluetooth_proxy") : `
      ${toggle("upload_tft")}
      <div class="kv">${this._addonLabel(climate || "climate", this._t("esp_climate"))}<span><select data-esp-climate>
        <option value="" ${climate ? "" : "selected"}>${esc(this._t("esp_climate_none"))}</option>
        ${ESP_CLIMATE.map((m) => `<option value="${m}" ${m === climate ? "selected" : ""}>${esc(this._t(`addon_${m}`))}</option>`).join("")}
      </select></span></div>${this._addonInfo(climate || "climate")}
      ${heats ? relay("heater_relay") : ""}
      ${cools ? relay("cooler_relay") : ""}
      ${toggle("climate_backup", !["climate_heat", "climate_cool", "climate_dual"].includes(climate))}
      ${d.addons.climate_backup ? relay("backup_heater_relay") + relay("backup_cooler_relay") : ""}
      ${["cover", "display_light", "bluetooth_proxy", "espectre"].map((k) => toggle(k)).join("")}`}
      ${creating ? "" : `<p class="note">${esc(this._t(e.custom ? "esp_custom_hint" : "esp_addons_hint"))}</p>`}
      ${creating ? "" : `<div class="actions">
        <button class="primary" data-eact="esp-save" ${changes && !this._espBusy ? "" : "disabled"}>${esc(this._t("esp_save"))}</button>
        ${changes ? `<button class="link" data-eact="esp-undo">${esc(this._t("esp_undo"))}</button>` : ""}
        ${e.backup ? `<button class="link" data-eact="esp-restore" ${this._espBusy ? "disabled" : ""}><ha-icon icon="mdi:history"></ha-icon>${esc(this._t("esp_restore", { when: this._main._ago(e.backup) }))}</button>` : ""}
      </div>`}`;
  }

  /** No configuration in ESPHome yet: offer to write one like the upstream install guide. */
  _renderEspCreate(e) {
    const n = e.new;
    const d = this._espDraft;
    if (!this.admin || !n || !d) return "";
    const key = { exists: "esp_new_key_exists", reuse: "esp_new_key_reuse", new: "esp_new_key_new" }[n.key];
    return `<div class="grp open"><div class="grp-body pinfo"><b>${esc(this._t("esp_new_title"))}</b>
      <p class="note">${esc(this._t("esp_new_hint", { file: `${n.device_name}.yaml` }))}</p>
      <div class="kv"><span>${esc(this._t("esp_new_name"))}</span><span><code>${esc(n.device_name)}</code> (${esc(n.friendly_name)})</span></div>
      <div class="kv"><span>${esc(this._t("esp_new_language"))}</span><span><select data-esp-lang>
        ${(n.languages || []).map((l) => `<option value="${esc(l)}" ${l === d.language ? "selected" : ""}>${esc(l)}</option>`).join("")}
      </select></span></div>
      ${this._renderEspAddons(e, true)}
      <p class="note">${esc(this._t(key, { secret: n.key_secret }))}</p>
      ${n.wifi_secrets ? "" : `<p class="note warn">${esc(this._t("esp_new_no_wifi"))}</p>`}
      <div class="actions"><button class="primary" data-eact="esp-create" ${n.wifi_secrets && !this._espBusy ? "" : "disabled"}>
        <ha-icon icon="mdi:file-plus-outline"></ha-icon>${esc(this._t("esp_new_create"))}</button></div>
    </div></div>`;
  }

  _renderEsphome() {
    if (!this._esp) this._loadEsphome();
    const e = this._esp || { loading: true };
    if (e.loading) return `<p class="empty">${esc(this._t("esp_loading"))}</p>`;
    if (e.status !== "ok") {
      return `<div class="grp open"><div class="grp-body pinfo">
        <p>${esc(this._t(`esp_${e.status}`))}</p>${e.error ? `<p class="note">${esc(e.error)}</p>` : ""}
        <div class="actions"><button class="link" data-eact="esp-refresh"><ha-icon icon="mdi:refresh"></ha-icon>${esc(this._t("d_refresh"))}</button></div>
      </div></div>${e.status === "not_found" ? this._renderEspCreate(e) : ""}`;
    }
    const pkg = e.package || {};
    const versions = e.deployed_version
      ? `${e.deployed_version}${e.update_available ? ` \u2192 ${e.dashboard_version}` : ""}`
      : e.dashboard_version || "-";
    const rows = [
      ["esp_file", e.configuration],
      ["esp_address", e.address || "-"],
      ["esp_version", versions],
      ["esp_framework", e.framework || "-"],
      [e.custom ? "esp_package_custom" : "esp_package", pkg.source === "remote" ? `${e.custom ? "nspanel-custom-firmware" : "NSPanel-Easy"} @ ${pkg.ref || "main"}` : pkg.source === "local" ? this._t("esp_local") : "-"],
    ];
    const addons = this._renderEspAddons(e);
    const subs = Object.entries(e.substitutions || {})
      .map(([k, v]) => `<div class="kv"><span><code>${esc(k)}</code></span><span>${esc(v)}</span></div>`)
      .join("");
    const build = this._main._builds?.[this._id];
    const firmware = `
      <div class="grp open"><div class="grp-body pinfo"><b>${esc(this._t("build_title"))}</b>
        ${build ? this._main._buildBar(build) : `<p class="note">${esc(this._t("build_hint"))}</p>`}
        ${build?.log?.length ? `<details class="row-meta"><summary>${esc(this._t("build_log"))}</summary><pre class="build-log">${esc(build.log.join("\n"))}</pre></details>` : ""}
        ${
          this.admin && e.writable
            ? `<div class="actions">
                ${build?.active
                  ? `<button class="link" data-eact="build-cancel"><ha-icon icon="mdi:stop"></ha-icon>${esc(this._t("build_cancel"))}</button>`
                  : `<button class="primary" data-eact="build-start" ${this._espChanges() ? "disabled" : ""}><ha-icon icon="mdi:chip"></ha-icon>${esc(this._t("build"))}</button>`}
              </div>`
            : ""
        }
      </div></div>`;
    return `${firmware}
      <div class="grp open"><div class="grp-body pinfo">
        ${rows.map(([k, v]) => `<div class="kv"><span>${esc(this._t(k))}</span><span>${esc(v)}</span></div>`).join("")}
        ${e.update_available ? `<p class="note">${esc(this._t("esp_update"))}</p>` : ""}
        <div class="actions"><button class="link" data-eact="esp-refresh"><ha-icon icon="mdi:refresh"></ha-icon>${esc(this._t("d_refresh"))}</button></div>
      </div></div>
      <div class="grp open"><div class="grp-body pinfo"><b>${esc(this._t("esp_addons"))}</b>${addons}</div></div>
      ${subs ? `<div class="grp open"><div class="grp-body pinfo"><b>${esc(this._t("esp_subs"))}</b>${subs}<p class="note">${esc(this._t("esp_subs_hint"))}</p></div></div>` : ""}`;
  }

  async _downloadDiagnostics() {
    try {
      const resp = await this._hass.fetchWithAuth(`/api/diagnostics/config_entry/${this._id}`);
      if (!resp.ok) throw new Error(`${resp.status}`);
      const url = URL.createObjectURL(await resp.blob());
      const a = document.createElement("a");
      a.href = url;
      a.download = `nspanel_easy-${(this.title() || this._id).replace(/[^a-z0-9]+/gi, "_").toLowerCase()}.json`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  _renderProfilePanels() {
    const panels = (this._main._panels || []).filter((p) => p.profile_id === this._id);
    if (!panels.length) return `<p class="empty">${esc(this._t("profile_panels_none"))}</p>`;
    return `<div class="grp open"><div class="grp-body">${panels.map((p) => this._main._renderPanel(p, false)).join("")}</div></div>`;
  }

  _renderPanelOverview() {
    const p = this._main._panelById(this._id);
    if (!p) return `<p class="empty">${esc(this._t("not_found"))}</p>`;
    const state = !p.loaded ? "not_loaded" : p.available ? "online_state" : "offline_state";
    const none = p.profile_id ? "" : `<option value="" selected disabled>${esc(this._t("no_profile"))}</option>`; // else the first looks chosen
    const options = none + (this._profiles || [])
      .map((pr) => `<option value="${esc(pr.profile_id)}" ${pr.profile_id === p.profile_id ? "selected" : ""}>${esc(pr.name)}</option>`)
      .join("");
    const rows = [
      ["panel_state", this._t(state)],
      ["panel_compat", this._t(`compat_${p.compatibility}`)],
      ["panel_floor", p.floor || this._t("no_floor")],
      ["firmware", p.firmware || "-"],
      ...(p.custom ? [["tft", p.tft_version || "-"]] : []),
      ["last_sent", this._main._ago(p.last_settings_sent)],
    ];
    return `
      <div class="grp open"><div class="grp-body pinfo">
        ${rows.map(([k, v]) => `<div class="kv"><span>${esc(this._t(k))}</span><span>${esc(v)}</span></div>`).join("")}
        ${this._renderArea(p)}
        <div class="kv"><span>${esc(this._t("panel_profile"))}</span><span>
          <select id="eprofile" ${this.admin ? "" : "disabled"}>${options}</select>
          ${p.profile_id ? `<button class="link" data-open-profile="${esc(p.profile_id)}">${esc(this._t("edit_profile"))}</button>` : ""}
        </span></div>
        <div class="actions">
          ${this.admin ? `<button class="primary" data-act="resync" data-entry="${esc(p.entry_id)}" ${p.loaded ? "" : "disabled"}><ha-icon icon="mdi:sync"></ha-icon>${esc(this._t("resync"))}</button>` : ""}
          <button class="link" data-nav="/config/devices/device/${esc(p.device_id)}">${esc(this._t("device"))}</button>
        </div>
      </div></div>`;
  }

  /** Empty one panel, on both firmwares; asks first. */
  _renderReset() {
    if (this._mode !== "panel" || !this.admin) return "";
    if (!this._resetting) {
      return `<div class="actions reset"><button class="link" data-eact="reset"><ha-icon icon="mdi:eraser"></ha-icon>${esc(this._t("reset_open"))}</button></div>`;
    }
    const profile = this._profileName();
    const lines = [this._t("reset_what"), profile && this._t("reset_profile", { profile }), this._t("reset_undo")];
    return `
      <div class="confirm reset" role="alertdialog"><b>${esc(this._t("reset_title", { name: this.title() }))}</b>
        ${lines.filter(Boolean).map((line) => `<p>${esc(line)}</p>`).join("")}
        <div class="actions"><button class="link" data-eact="reset-cancel">${esc(this._t("cancel"))}</button>
          <button class="primary danger" data-eact="reset-confirm">${esc(this._t("reset_yes"))}</button></div></div>`;
  }

  async _reset() {
    try {
      await this._ws({ type: "nspanel_easy/panel/reset", entry_id: this._id });
      this._resetting = false;
      this._scope = "panel"; // there is no profile to save to any more
      this._kept = {};
      this._main._toast(this._t("reset_done", { name: this.title() }));
      await this._load();
      if (this._custom) this._openPage("home");
      this._render();
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  /** Moved from NSPanel Easy to the custom firmware: may the old profile go? */
  _renderOld() {
    const old = this._old;
    if (!old?.name || !this.admin) return "";
    const id = this._data.profile_id;
    const others = (this._profiles || []).filter((pr) => pr.profile_id !== id);
    const to = others.find((pr) => pr.profile_id === this._oldTo);
    const stays = to ? [...old.easy, ...old.custom] : old.easy; // with a new profile the others on this firmware move along
    const lines = [
      this._t(to ? "old_other" : "old_new", { profile: to?.name, name: old.name }),
      !to && old.lost.length ? this._t("old_lost", { what: old.lost.filter((k) => k !== "blueprint" || !stays.length).map((k) => this._t(`old_lost_${k}`)).join(", ") }) : "",
      !to && old.custom.length ? this._t("old_move", { panels: old.custom.join(", ") }) : "",
      stays.length ? this._t("old_stays", { name: old.name, panels: stays.join(", ") }) : this._t("old_undo"),
    ];
    return `
      <div class="confirm"><b>${esc(this._t("old_title", { name: old.name }))}</b>
        ${lines.filter(Boolean).map((line) => `<p>${esc(line)}</p>`).join("")}
        ${others.length ? `<label>${esc(this._t("old_to"))} <select id="eoldto"><option value="">${esc(this._t("old_to_new"))}</option>
          ${others.map((pr) => `<option value="${esc(pr.profile_id)}" ${pr === to ? "selected" : ""}>${esc(pr.name)}</option>`).join("")}</select></label>` : ""}
        <div class="actions"><button class="link" data-eact="old-keep">${esc(this._t("old_keep"))}</button>
          <button class="primary ${stays.length ? "" : "danger"}" data-eact="old-replace">${esc(this._t(stays.length ? "old_switch" : "old_delete"))}</button></div></div>`;
  }

  async _answerOld(action) {
    if (this.dirty) {
      this._main._toast(this._t("unsaved_first"));
      return;
    }
    const msg = { type: "nspanel_easy/panel/old_profile", entry_id: this._old.entry, profile_id: this._data.profile_id, action };
    if (action === "replace" && this._oldTo) msg.move_to = this._oldTo;
    try {
      const { profile_id, deleted } = await this._ws(msg);
      this._main._toast(this._t(action === "keep" ? "old_kept" : deleted ? "old_done" : "profile_changed"));
      if (this._mode === "profile" && profile_id !== this._id) {
        this._main._openView("profile", profile_id);
        return;
      }
      this._oldTo = "";
      await this._load();
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
  }

  /** The area of the panel's device in Home Assistant; RoomControl's pages and the room's profile follow it. */
  _renderArea(p) {
    const chosen = this._area ?? p.area_id ?? "";
    const areas = Object.values(this._hass?.areas || {}).sort((x, y) => String(x.name).localeCompare(String(y.name)));
    const profile = this._area && this._areaProfile(p, this._area);
    return `
      <div class="kv"><span>${esc(this._t("panel_area"))}</span><span>
        <select id="earea" aria-label="${esc(this._t("panel_area"))}" ${this.admin && !this._areaBusy ? "" : "disabled"}>
          <option value="">${esc(this._t("no_area"))}</option>
          ${areas.map((a) => `<option value="${esc(a.area_id)}" ${a.area_id === chosen ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
        </select></span></div>
      ${
        profile
          ? `<div class="confirm"><b>${esc(this._t("area_switch_title", { profile: profile.name }))}</b>
              <p>${esc(this._t("area_switch", { area: this._hass.areas[this._area]?.name || this._area, profile: profile.name }))}</p>
              <div class="actions"><button class="link" data-eact="area-cancel">${esc(this._t("cancel"))}</button>
              <button class="primary" data-eact="area-confirm">${esc(this._t("area_confirm"))}</button></div></div>`
          : ""
      }`;
  }

  /** The profile a panel gets by moving to this area, if it changes (rooms.py decides; ADR 0031). */
  _areaProfile(p, areaId) {
    const profiles = this._profiles || [];
    const next = profiles.find((pr) => (pr.areas || []).includes(areaId));
    const now = profiles.find((pr) => pr.profile_id === p.profile_id);
    return next && next !== now && !(now && !(now.areas || []).length) ? next : null;
  }

  async _saveArea(areaId) {
    const p = this._main._panelById(this._id);
    this._areaBusy = true;
    this._render();
    try {
      await this._ws({ type: "config/device_registry/update", device_id: p.device_id, area_id: areaId || null });
      p.area_id = areaId || null; // the list of panels follows in a moment
      this._main._toast(this._t("area_saved"));
    } catch (err) {
      this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
    }
    this._area = null;
    this._areaBusy = false;
    this._render();
  }

  // ----- events ---------------------------------------------------------

  _onClick(ev) {
    if (this._swiped) {
      this._swiped = false;
      return;
    }
    const hit = ev.target.closest("[data-pv-card]");
    if (hit) {
      this._openCardFromPreview(hit.dataset.pvCard);
      return;
    }
    const part = ev.target.closest("[data-x]");
    if (part) {
      if (!this._dragged && !part.disabled) this._xClick(part);
      return;
    }
    const el = ev.target.closest("button");
    if (!el || el.disabled) return;
    if (el.dataset.pvFw) {
      this._pvFirmware = el.dataset.pvFw;
      this._render();
      this._schedulePreview(0);
      return;
    }
    if (el.dataset.etab) {
      this._tab = el.dataset.etab;
      if (this._tab === "diagnostics") this._diag = null;
      if (this._tab === "esphome") this._esp = null;
      this._render();
      this._schedulePreview(0);
    } else if (el.dataset.pvPage) {
      this._setPvPage(el.dataset.pvPage);
    } else if (el.dataset.card) {
      const id = el.dataset.card;
      if (this._open.has(id)) this._open.delete(id);
      else {
        this._open.add(id);
        // The preview follows the card: button page N, or the home page.
        const page = id.startsWith("buttons_")
          ? `buttonpage0${id.slice(-1)}`
          : id.startsWith("entities_")
            ? `entitypage0${id.slice(-1)}`
            : id === "chips" || id === "entity_options"
              ? this._pvPage
              : id === "home_buttons" && this._pv.now?.pages?.includes("homebuttons")
                ? "homebuttons"
                : "home";
        if (page !== this._pvPage) {
          this._pvPage = page;
          this._schedulePreview(0);
        }
      }
      this._render();
    } else if (el.dataset.eact === "room-remove") {
      this._areas_ = (this._areas_ || []).filter((a) => a !== el.dataset.area);
      this._render();
    } else if (el.dataset.eact === "old-keep" || el.dataset.eact === "old-replace") {
      el.disabled = true; // one answer
      this._answerOld(el.dataset.eact.slice(4)).finally(() => (el.disabled = false));
    } else if (el.dataset.eact === "reset" || el.dataset.eact === "reset-cancel") {
      this._resetting = el.dataset.eact === "reset";
      this._render();
      this.querySelector(this._resetting ? '[data-eact="reset-cancel"]' : '[data-eact="reset"]')?.focus();
    } else if (el.dataset.eact === "reset-confirm") {
      el.disabled = true; // one answer
      this._reset().finally(() => (el.disabled = false));
    } else if (el.dataset.eact === "area-cancel") {
      this._area = null;
      this._render();
    } else if (el.dataset.eact === "area-confirm") {
      this._saveArea(this._area);
    } else if (el.dataset.eact === "cancel") {
      this._draft = clone(this._base);
      if (this._mode === "profile") {
        this._name_ = this._data.name;
        this._areas_ = [...(this._data.areas || [])];
      } else this._own = new Set(this._baseOwn);
      this._follow.clear();
      this._kept = {};
      this._openPage(this._page || "home");
      this._render();
      this._schedulePreview(0);
    } else if (el.dataset.eact === "save") {
      this._save();
    } else if (el.dataset.eact === "duplicate") {
      this._duplicate();
    } else if (el.dataset.eact === "delete") {
      this._deleting = !this._deleting;
      this._render();
    } else if (el.dataset.eact === "delete-cancel") {
      this._deleting = false;
      this._render();
    } else if (el.dataset.eact === "delete-confirm") {
      this._delete();
    } else if (el.dataset.eact === "diag-refresh") {
      this._loadDiagnostics();
    } else if (el.dataset.eact === "build-start") {
      this._main._startBuild([this._id]);
    } else if (el.dataset.eact === "build-cancel") {
      this._main._cancelBuild(this._id);
    } else if (el.dataset.eact === "esp-save") {
      this._espSave(false);
    } else if (el.dataset.eact === "esp-restore") {
      this._espSave(true);
    } else if (el.dataset.eact === "esp-create") {
      this._espSave("create");
    } else if (el.dataset.eact === "esp-undo") {
      this._espDraftFrom(this._esp);
      this._render();
    } else if (el.dataset.eact === "esp-info") {
      this._espInfo = this._espInfo || new Set();
      const key = el.dataset.key;
      if (this._espInfo.has(key)) this._espInfo.delete(key);
      else this._espInfo.add(key);
      this._render();
    } else if (el.dataset.eact === "esp-refresh") {
      this._esp = null;
      this._render();
    } else if (el.dataset.eact === "diag-download") {
      this._downloadDiagnostics();
    }
  }

  async _onChange(ev) {
    if (ev.target.dataset?.xc) {
      this._xInput(ev.target, false);
      return;
    }
    if (ev.target.id === "eoldto") {
      this._oldTo = ev.target.value;
      this._render();
      return;
    }
    if (ev.target.id === "eroom") {
      if (ev.target.value) this._areas_ = [...(this._areas_ || []), ev.target.value];
      this._render();
      return;
    }
    if (ev.target.dataset?.espLang !== undefined && this._espDraft) {
      this._espDraft.language = ev.target.value;
      return;
    }
    const espKey = ev.target.dataset?.espAddon || ev.target.dataset?.espSub || ev.target.dataset?.espClimate;
    if (espKey !== undefined && this._espDraft) {
      const d = this._espDraft;
      if (ev.target.dataset.espClimate !== undefined) {
        for (const mode of ESP_CLIMATE) d.addons[mode] = mode === ev.target.value;
        if (!["climate_heat", "climate_cool", "climate_dual"].includes(ev.target.value)) d.addons.climate_backup = false;
      } else if (ev.target.dataset.espAddon) d.addons[espKey] = ev.target.checked;
      else d.subs[espKey] = ev.target.value;
      this._render();
      return;
    }
    if (ev.target.dataset?.pvCompare !== undefined) {
      this._pvCompare = ev.target.checked;
      const host = this.querySelector(".pv-screens");
      if (host) host.innerHTML = this._previewScreens();
      this._fitTexts();
      return;
    }
    const own = ev.target.dataset?.own;
    if (own) {
      const card = CARDS.find((c) => c.id === own);
      for (const key of card.keys) {
        if (ev.target.checked) this._own.add(key);
        else {
          this._own.delete(key);
          this._draft[key] = clone(this._data.profile[key]);
        }
      }
      this._render();
      this._schedulePreview(0);
      return;
    }
    if (ev.target.id === "earea") {
      const p = this._main._panelById(this._id);
      if (!this._areaProfile(p, ev.target.value)) {
        await this._saveArea(ev.target.value);
        return;
      }
      if (this.dirty) this._main._toast(this._t("unsaved_first")); // the settings load again with the other profile
      else this._area = ev.target.value;
      this._render();
      return;
    }
    if (ev.target.id === "eprofile") {
      try {
        await this._ws({ type: "nspanel_easy/panel/set_profile", entry_ids: [this._id], profile_id: ev.target.value });
        this._main._toast(this._t("profile_changed"));
        this._data = null;
        await this._load();
      } catch (err) {
        this._main._toast(this._t("save_failed", { error: err?.message || err?.code || err }));
      }
    }
  }

  _panelSaved(result) {
    this._data = result;
    this._base = clone(result.effective);
    this._draft = clone(result.effective);
    this._baseOwn = new Set(Object.keys(result.overrides));
    this._own = new Set(this._baseOwn);
    this._follow.clear();
  }

  async _save() {
    this._saving = true;
    this._refresh();
    try {
      if (this._mode === "profile") {
        const settings = {};
        for (const key of new Set(CARDS.flatMap((c) => c.keys))) {
          if (!same(this._draft[key], this._base[key])) settings[key] = this._draft[key];
        }
        const msg = { type: "nspanel_easy/profiles/save", profile_id: this._id };
        if (Object.keys(settings).length) msg.settings = settings;
        if (this._name_.trim() !== this._data.name) msg.name = this._name_.trim();
        if (!same(this._areas_, this._data.areas || [])) msg.areas = this._areas_;
        const result = await this._ws(msg);
        this._data = { ...this._data, name: msg.name ?? this._data.name, settings: result.settings, areas: msg.areas ?? this._data.areas };
        this._name_ = this._data.name;
        this._base = clone(result.settings);
        this._draft = clone(result.settings);
        this._main._toast(this._t("saved_profile"));
      } else if (this._custom && this._scope === "profile") {
        // What changed goes to the profile, for all its panels; this panel follows it there again
        const changed = [...new Set(CARDS.flatMap((c) => c.keys))].filter((k) => !same(this._draft[k], this._base[k]) && !this._follow.has(k));
        const settings = Object.fromEntries(changed.map((k) => [k, this._draft[k] ?? null]));
        if (changed.length) await this._ws({ type: "nspanel_easy/profiles/save", profile_id: this._data.profile_id, settings });
        const reset = [...this._baseOwn].filter((k) => changed.includes(k) || !this._own.has(k));
        this._panelSaved(await this._ws({ type: "nspanel_easy/panel/overrides", entry_id: this._id, set: {}, reset }));
        this._main._toast(this._t("saved_profile"));
      } else {
        const set = {};
        // A card can be the panel's own without each of its settings stored: a setting changed on it joins them
        const changed = CARDS.filter((c) => c.keys.some((k) => this._own.has(k)))
          .flatMap((c) => c.keys)
          .filter((k) => !same(this._draft[k], this._base[k]));
        for (const key of new Set([...this._own, ...changed])) {
          let value = this._draft[key];
          if (value === undefined) {
            // Not set in the profile either: store the value the card shows, so the card stays the panel's own
            const field = CARDS.flatMap((c) => c.fields || []).find((f) => f.key === key);
            if (field) {
              // Through set: get gives the form's value ("0"), set makes the setting of it (0)
              const shown = clone(this._draft);
              field.set(shown, field.get(shown));
              value = shown[key];
            }
            if (value === "" || value === null || (Array.isArray(value) && !value.length)) value = undefined;
          }
          if (value !== undefined && (!this._baseOwn.has(key) || !same(value, this._base[key]))) set[key] = value;
        }
        const reset = [...this._baseOwn].filter((k) => !this._own.has(k));
        const result = await this._ws({ type: "nspanel_easy/panel/overrides", entry_id: this._id, set, reset });
        this._panelSaved(result);
        this._main._toast(this._t("saved_panel"));
      }
    } catch (err) {
      const late = err?.code === "screensaver_too_late";
      this._main._toast(late ? this._t("x_too_late") : this._t("save_failed", { error: err?.message || err?.code || err }));
    } finally {
      this._saving = false;
      this._render();
      this._schedulePreview(0);
    }
  }
}

if (!customElements.get("nspanel-easy-editor")) customElements.define("nspanel-easy-editor", NSPanelEasyEditor);

const STYLE = `
  .live { position: fixed; inset: 0; z-index: 10; background: rgba(0, 0, 0, 0.5); display: flex; align-items: center; justify-content: center; padding: 16px; }
  .live.hidden { display: none; }
  .live-box { background: var(--card-background-color, #fff); color: var(--primary-text-color); border-radius: 12px; padding: 16px; width: min(560px, 100%); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.3); }
  .live-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
  .live-actions { display: flex; justify-content: flex-end; gap: 8px; }
  .live-screen { touch-action: none; user-select: none; cursor: pointer; }
  .build { margin: 8px 0; }
  .build.small { margin: 4px 0 0; max-width: 320px; }
  .build-label { font-size: 13px; margin-bottom: 4px; }
  .build.small .build-label { font-size: 12px; color: var(--secondary-text-color); }
  .build-err { color: var(--tone-alarm); }
  .bar { height: 8px; border-radius: 4px; background: var(--secondary-background-color, #eee); overflow: hidden; }
  .build.small .bar { height: 4px; }
  .bar span { display: block; height: 100%; background: var(--primary-color); transition: width 0.4s; }
  .build.ok .bar span { background: var(--tone-green); }
  .build.bad .bar span { background: var(--tone-alarm); }
  .build.warn .bar span { background: var(--tone-on); }
  .bar.indet span { width: 30% !important; animation: indet 1.4s infinite ease-in-out; }
  @keyframes indet { from { transform: translateX(-100%); } to { transform: translateX(340%); } }
  .build-log { max-height: 240px; overflow: auto; font-size: 11px; white-space: pre-wrap; background: var(--secondary-background-color); padding: 8px; border-radius: 6px; }
  .live-tap { margin: 8px 0 0; font-size: 13px; color: var(--primary-color); }
  .live-off { display: flex; align-items: center; justify-content: center; color: #888; --mdc-icon-size: 64px; }
  :host { display: block; min-height: 100vh; background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, inherit); --tone-on: #f59e0b; --tone-alarm: #ef4444; --tone-green: #22c55e; }
  .head { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 16px; background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, #fff); position: sticky; top: 0; z-index: 2; }
  .head h1 { font-size: 20px; font-weight: 400; margin: 0; flex: 1; }
  .status { font-size: 14px; opacity: 0.9; }
  .page { max-width: 960px; margin: 0 auto; padding: 16px; container-type: inline-size; }
  .tabs { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; border-bottom: 1px solid var(--divider-color); margin-bottom: 12px; }
  .tab { background: none; border: none; border-bottom: 2px solid transparent; padding: 10px 14px; font: inherit; color: var(--secondary-text-color); cursor: pointer; }
  .tab.active { color: var(--primary-color); border-bottom-color: var(--primary-color); }
  .back { color: inherit; }
  .link.name { color: inherit; font: inherit; padding: 0; text-align: left; display: inline; }
  .link.name:hover { text-decoration: underline; }
  .icon.update { color: var(--tone-on, #ff9800); }
  .link ha-icon { --mdc-icon-size: 18px; flex: none; }
  .addon-name { display: inline-flex; align-items: center; gap: 2px; }
  .icon.small { --mdc-icon-size: 18px; padding: 2px; }
  .addon-info { margin: -4px 0 8px; padding: 8px 12px; border-radius: 8px; background: var(--secondary-background-color);
    color: var(--secondary-text-color); font-size: 13px; line-height: 1.5; }
  .addon-info a { color: var(--primary-color); }
  .filebtn { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .filebtn.disabled { pointer-events: none; opacity: 0.5; }
  .tplinfo { display: flex; gap: 10px; align-items: flex-start; padding: 10px 16px; margin-bottom: 12px; border-radius: 12px;
    background: var(--secondary-background-color); color: var(--secondary-text-color); font-size: 13px; line-height: 1.5; }
  .tplinfo ha-icon { color: var(--primary-color); flex: none; }
  .newprof { display: inline-flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .newprof input, .namefield input, select { padding: 6px 8px; border-radius: 6px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: inherit; font: inherit; }
  .namefield { display: flex; flex-direction: column; gap: 4px; margin-bottom: 12px; font-size: 13px; color: var(--secondary-text-color); }
  .namefield input { font-size: 16px; color: var(--primary-text-color); }
  .note { color: var(--secondary-text-color); font-size: 13px; }
  .fields { padding: 12px 16px; display: flex; flex-direction: column; gap: 12px; }
  .ownrow { display: flex; gap: 10px; align-items: flex-start; padding-bottom: 8px; border-bottom: 1px solid var(--divider-color); }
  .ownrow small { color: var(--secondary-text-color); }
  .fallback { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--secondary-text-color); }
  .fallback input[type=checkbox] { align-self: flex-start; }
  .fallback input[type=text] { padding: 8px; border-radius: 6px; border: 1px solid var(--divider-color); font: inherit; }
  .err { color: var(--tone-alarm); font-size: 13px; }
  .grow { flex: 1; }
  .row.imp { padding: 10px 0; }
  .row.imp .row-text { display: flex; flex-direction: column; }
  .row.imp details code { font-size: 12px; word-break: break-word; }
  .opt { display: flex; gap: 8px; align-items: flex-start; padding: 6px 0; }
  .primary.ghost { background: none; color: var(--primary-color); border: 1px solid var(--primary-color); }
  .primary.danger { background: var(--tone-alarm); }
  .applybar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 16px; margin-bottom: 12px;
    background: var(--card-background-color); border: 1px solid var(--primary-color); border-radius: 12px; }
  .namerow { display: flex; align-items: flex-end; gap: 4px; }
  .rooms { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 8px 0; }
  .rooms .note { flex-basis: 100%; margin: 0; }
  .rooms-label { font-weight: 500; margin-right: 4px; }
  .room-chip { display: inline-flex; align-items: center; gap: 2px; padding: 2px 4px 2px 10px; border-radius: 14px; background: var(--secondary-background-color); }
  .room-chip .icon { --mdc-icon-size: 16px; padding: 2px; }
  .namerow .namefield { flex: 1; }
  .confirm { padding: 12px 16px; margin-bottom: 12px; border: 1px solid var(--tone-alarm); border-radius: 12px; background: var(--card-background-color); }
  .reset { margin-top: 16px; }
  .confirm p { margin: 8px 0; color: var(--secondary-text-color); }
  .tablewrap { overflow-x: auto; }
  table.diag { width: 100%; border-collapse: collapse; font-size: 14px; }
  table.diag th { text-align: left; font-weight: 500; color: var(--secondary-text-color); padding: 10px 12px; border-bottom: 1px solid var(--divider-color); white-space: nowrap; }
  table.diag td { padding: 10px 12px; border-bottom: 1px solid var(--divider-color); white-space: nowrap; }
  table.diag tbody tr { cursor: pointer; }
  table.diag tbody tr:hover { background: var(--secondary-background-color); }
  table.diag tbody tr:last-child td { border-bottom: none; }
  table.diag .dot { display: inline-block; margin-right: 6px; }
  td.bad, .log li.bad { color: var(--tone-alarm); }
  .log { list-style: none; margin: 8px 0; padding: 0; font-size: 13px; }
  .log li { display: grid; grid-template-columns: 80px 160px 1fr; gap: 8px; padding: 6px 0; border-bottom: 1px solid var(--divider-color); }
  .log .when { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  .log .detail { word-break: break-word; }
  @media (max-width: 600px) { .log li { grid-template-columns: 70px 1fr; } .log .detail { grid-column: 1 / -1; } }
  .err:empty { display: none; }
  .pinfo { padding: 8px 16px; }
  .hmi-canvas { position: relative; background: #0b1a2e; border: 1px solid var(--divider-color); overflow: hidden; touch-action: none; user-select: none; max-width: 100%; }
  .hmi-box { position: absolute; box-sizing: border-box; border: 1px dashed rgba(255,255,255,.35); color: rgba(255,255,255,.7); font-size: 10px; overflow: hidden; cursor: move; }
  .hmi-box.touch { border-color: rgba(3,169,244,.7); background: rgba(3,169,244,.08); }
  .hmi-box.changed { border-style: solid; }
  .hmi-box.sel { border: 2px solid var(--accent-color, #ff9800); z-index: 2; }
  .hmi-box span { padding: 1px 2px; white-space: nowrap; pointer-events: none; }
  .hmi-grip { position: absolute; right: 0; bottom: 0; width: 10px; height: 10px; background: var(--accent-color, #ff9800); cursor: nwse-resize; }
  .hmi-bezel { position: absolute; top: 0; bottom: 0; background: repeating-linear-gradient(45deg, rgba(255,255,255,.12) 0 6px, transparent 6px 12px); pointer-events: none; z-index: 3; }
  .hmi-insp { padding: 8px 0; }
  .hmi-fields { display: flex; flex-wrap: wrap; gap: 8px; align-items: end; padding-top: 6px; }
  .hmi-fields label { display: flex; flex-direction: column; font-size: 12px; }
  .hmi-fields input { width: 64px; }
  .hmi-problems { color: var(--error-color, #db4437); margin: 4px 0; }
  .kv { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--divider-color); }
  .kv > span:first-child { color: var(--secondary-text-color); }
  .actions { display: flex; gap: 12px; align-items: center; padding: 12px 0 4px; }
  .savebar { position: sticky; bottom: 0; display: none; align-items: center; gap: 12px; justify-content: flex-end; padding: 12px 16px;
    margin-top: 12px; background: var(--card-background-color); border: 1px solid var(--divider-color); border-radius: 12px; }
  .savebar.show { display: flex; }
  .savebar span { margin-right: auto; color: var(--tone-on); font-weight: 500; }
  .tile.info { background: color-mix(in srgb, #3b82f6 20%, transparent); color: #3b82f6; }
  .tile.purple { background: color-mix(in srgb, #8b5cf6 20%, transparent); color: #8b5cf6; }
  .page:has(.x) { max-width: 1280px; }
  .page:has(.x) h2 { font-size: 18px; font-weight: 500; margin: 0 0 8px; }
  .page:has(.x) h3 { font-size: 14px; font-weight: 500; margin: 14px 0 2px; color: var(--secondary-text-color); }
  .x { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; margin-bottom: 16px; }
  .x p { margin: 0 0 8px; }
  .x-card, .x-side { padding: 16px; }
  .x-main .pv-housing { max-width: 580px; margin: 0 auto; padding-top: 4%; }
  .x-main .pv-keys { aspect-ratio: 550 / 60; margin-top: 4%; }
  [data-xpart="pages"] { position: relative; }
  .x-pages { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin-bottom: 8px; }
  .x-chips { justify-content: flex-start; margin: 8px 0; }
  .x-pages button, .x-pull { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 0 16px; border-radius: 22px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color); --mdc-icon-size: 20px; }
  .x-pages button.on, .x-pull.on { border-color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 16%, var(--card-background-color)); font-weight: 500; }
  .x-pages button.add, .x-chips button:not(.on) { border-style: dashed; color: var(--secondary-text-color); }
  .x-pull { display: flex; margin: 0 auto 8px; border-color: transparent; background: none; font-size: 14px; color: var(--secondary-text-color); }
  .x-menu { position: absolute; z-index: 5; left: 0; right: 0; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25); max-width: 320px; margin: 0 auto; padding: 4px 16px; border: 1px solid var(--divider-color); border-radius: 12px; background: var(--card-background-color); }
  .x-row { display: flex; align-items: center; gap: 12px; width: calc(100% + 16px); min-height: 48px; margin: 0 -8px; padding: 4px 8px; border: 0; border-radius: 10px;
    background: none; color: var(--primary-text-color); text-align: left; }
  .x-row:hover { background: color-mix(in srgb, var(--primary-color) 10%, transparent); }
  .x-row ha-icon, .x-row ha-state-icon, .x-line > ha-icon { color: var(--secondary-text-color); flex: none; }
  .x-row .grow, .x-line .grow { min-width: 0; overflow-wrap: anywhere; line-height: 1.25; }
  .x-row small, .x-side small { color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .x-row small { flex: none; max-width: 50%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .x-row.used { color: var(--secondary-text-color); }
  .x-line { display: flex; align-items: center; gap: 8px; min-height: 48px; }
  .x-line .icon { width: 44px; height: 44px; }
  .x-line.off .grow { color: var(--secondary-text-color); text-decoration: line-through; }
  .x-title { display: flex; align-items: center; gap: 10px; overflow-wrap: anywhere; }
  .x-ha { background: var(--secondary-background-color); }
  .x-stack { display: flex; flex-direction: column; gap: 12px; margin-top: 12px; }
  .x-stack .namefield { margin: 0; }
  .x-side select, .x-scope select, .x-under + .namefield input { min-height: 44px; max-width: 100%; }
  details summary { cursor: pointer; min-height: 44px; display: list-item; line-height: 44px; }
  .x-acts { display: flex; flex-wrap: wrap; gap: 0 20px; }
  .x .link { min-height: 44px; }
  .x-list { max-height: 520px; overflow-y: auto; padding: 0 8px; margin: 0 -8px; }
  .x-side .search { margin-bottom: 4px; }
  .x-under { display: flex; flex-wrap: wrap; align-items: center; gap: 0 20px; padding-top: 8px; }
  .x-under p { flex: 1 1 220px; margin: 8px 0; }
  .x-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr)); gap: 12px 16px; margin-bottom: 12px; align-items: end; }
  .x-place { cursor: pointer; outline: none; }
  .x-place rect { fill: transparent; }
  .x-place.empty rect { stroke: #8e98a8; stroke-width: 1.5; stroke-dasharray: 6 5; }
  .x-place.empty path { stroke: #8e98a8; stroke-width: 2.5; stroke-linecap: round; }
  .x-place.empty text, .x-place .unseen { fill: #8e98a8; }
  .x-place.full { cursor: grab; user-select: none; }
  .x-place:hover rect { stroke: var(--primary-color); stroke-width: 2; }
  .x-place.on rect, .x-place.aim rect, .x-place:focus-visible rect { stroke: #35b9ea; stroke-width: 3; stroke-dasharray: none; }
  .x-place.on.empty path { stroke: #35b9ea; }
  .x-place.aim rect { fill: #35b9ea55; }
  .x-key { min-width: 0; min-height: 44px; padding: 0 8px; border: 0; background: none; color: var(--pv-key); font: inherit; font-size: 14px; cursor: pointer; }
  .x-key + .x-key { border-left: 1px solid var(--pv-seam); }
  .x-key b { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 500; }
  .x-key:hover { box-shadow: inset 0 0 0 2px var(--primary-color); }
  .x-key.on { box-shadow: inset 0 0 0 3px #35b9ea; }
  .x-ghost { position: fixed; z-index: 20; transform: translate(-50%, -50%); pointer-events: none; padding: 12px 16px; border-radius: 10px; font-weight: 500;
    background: var(--primary-color); color: var(--text-primary-color, #fff); box-shadow: 0 8px 24px rgba(0, 0, 0, 0.4); }
  .x-own { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 12px; font-size: 14px; }
  .x-own button { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 12px; border: 0; border-radius: 18px; color: inherit; --mdc-icon-size: 18px;
    background: color-mix(in srgb, var(--tone-on) 22%, transparent); }
  .x-scope { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .savebar:has(.x-scope) { flex-wrap: wrap; }
  .page button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  @media (min-width: 1000px) { .x { grid-template-columns: minmax(0, 1fr) 400px; align-items: start; } .x-side { min-height: 440px; } }
  .page:has(.split) { max-width: 1280px; }
  .split { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .split-side { order: -1; }
  @media (min-width: 1000px) {
    .split { grid-template-columns: minmax(0, 1fr) 480px; align-items: start; }
    .split-side { order: 0; position: sticky; top: 72px; }
  }
  .pv { background: var(--card-background-color); border: 1px solid var(--divider-color); border-radius: 12px; padding: 12px; }
  .pv-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .pv-tools { display: inline-flex; align-items: center; gap: 10px; }
  .pv-tools.hidden { display: none; }
  .pv-compare { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
  .pv-compare input { margin: 0; }
  .pv-screens { position: relative; touch-action: pan-y; user-select: none; }
  .pv-screen { width: 100%; height: auto; display: block; border-radius: 8px; background: #000; aspect-ratio: 3 / 2; }
  /* Sizes in % of the 590 px wide front in the mockups (docs/mockups): screen 480 x 320, button strip 550 x 140. */
  .pv-housing { border-radius: 8px; padding: 8.8% 3.4% 3.4%; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25); }
  .pv-housing .pv-screen { width: 87.3%; margin: 0 auto; border-radius: 0; }
  .pv-housing-black { --pv-plate: #101113; --pv-seam: #23262b; --pv-key: #a9b2c0; background: #0a0a0b; border: 1px solid #1e2024; }
  .pv-housing-white { --pv-plate: #e9e9e5; --pv-seam: #c8c8c2; --pv-key: #4a4d52; background: #f1f1ee; border: 1px solid #d3d3ce; }
  .pv-keys { display: grid; grid-template-columns: 1fr 1fr; margin-top: 9.1%; aspect-ratio: 550 / 140; box-sizing: border-box;
    background: var(--pv-plate); border: 1px solid var(--pv-seam); }
  .pv-keys span + span { border-left: 1px solid var(--pv-seam); }
  .pv-pair { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .pv-pair figure { margin: 0; }
  .pv-pair figcaption { text-align: center; font-size: 12px; color: var(--secondary-text-color); }
  .pv-hit { cursor: pointer; }
  .pv-hit:hover > rect:last-child { stroke: var(--primary-color); stroke-width: 2; }
  .pv-pages { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; }
  .pv-firmware { margin: 0 0 8px; }
  .pv-firmware:empty { display: none; }
  .pv-pages button { background: none; border: 1px solid var(--divider-color); border-radius: 14px; padding: 3px 10px; font-size: 13px; color: var(--secondary-text-color); }
  .pv-pages button.on { background: var(--primary-color); color: var(--text-primary-color, #fff); border-color: var(--primary-color); }
  .seg { margin-left: auto; display: inline-flex; border: 1px solid var(--divider-color); border-radius: 16px; overflow: hidden; }
  .seg button { background: none; border: none; padding: 4px 12px; font-size: 13px; color: var(--secondary-text-color); }
  .seg button.on { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .badge { background: var(--tone-on); color: #000; border-radius: 10px; padding: 0 6px; font-size: 12px; }
  .search { width: 100%; box-sizing: border-box; padding: 10px 12px; margin-bottom: 12px; border-radius: 8px; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: inherit; font: inherit; }
  .bulk { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }
  button { font: inherit; cursor: pointer; }
  button:disabled { opacity: 0.5; cursor: default; }
  .link { background: none; border: none; color: var(--primary-color); padding: 6px 0; display: inline-flex; align-items: center; gap: 4px; line-height: 1.2; }
  .primary { display: inline-flex; align-items: center; gap: 6px; background: var(--primary-color); color: var(--text-primary-color, #fff);
    border: none; border-radius: 8px; padding: 8px 14px; }
  .primary ha-icon { --mdc-icon-size: 18px; }
  .grp { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px); box-shadow: var(--ha-card-box-shadow, none);
    border: 1px solid var(--divider-color); margin-bottom: 12px; overflow: hidden; }
  .grp-head { display: flex; align-items: center; gap: 12px; width: 100%; box-sizing: border-box; padding: 12px 16px; background: none; border: none; color: inherit; text-align: left; }
  .tile { width: 36px; height: 36px; flex: none; border-radius: 10px; display: grid; place-items: center; }
  .tile.plain { background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .switch { width: 20px; height: 20px; flex: none; }
  .tile.green { background: color-mix(in srgb, var(--tone-green) 20%, transparent); color: var(--tone-green); }
  .tile.on { background: color-mix(in srgb, var(--tone-on) 20%, transparent); color: var(--tone-on); }
  .tile.alarm { background: color-mix(in srgb, var(--tone-alarm) 20%, transparent); color: var(--tone-alarm); }
  .grp-text { flex: 1; display: flex; flex-direction: column; min-width: 0; }
  .grp-title { font-weight: 500; }
  .grp-sum { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .grp.open .grp-sum { white-space: normal; }
  .grp-names { font-size: 13px; overflow-wrap: anywhere; }
  .chev { transition: transform 0.2s; color: var(--secondary-text-color); }
  .grp.open .chev { transform: rotate(180deg); }
  .grp-body { border-top: 1px solid var(--divider-color); }
  .row { display: flex; align-items: center; gap: 12px; padding: 10px 16px; border-bottom: 1px solid var(--divider-color); }
  .row:last-child { border-bottom: none; }
  .row input { width: 18px; height: 18px; flex: none; }
  .dot { width: 10px; height: 10px; border-radius: 50%; flex: none; }
  .dot.ok { background: var(--tone-green); }
  .dot.warn { background: var(--tone-on); }
  .note.warn { color: var(--error-color, #db4437); }
  .dot.off { background: var(--disabled-text-color, #888); }
  .row-text { flex: 1; min-width: 0; }
  .row-title { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .row-meta { font-size: 13px; color: var(--secondary-text-color); }
  .row-actions { display: flex; gap: 2px; flex: none; }
  .icon { background: none; border: none; color: var(--secondary-text-color); border-radius: 50%; width: 36px; height: 36px; display: grid; place-items: center; }
  .icon:hover:not(:disabled) { background: var(--secondary-background-color); color: var(--primary-text-color); }
  .chip { font-size: 12px; border-radius: 10px; padding: 1px 8px; }
  .chip.ok { background: color-mix(in srgb, var(--tone-green) 18%, transparent); }
  .chip.warn { background: color-mix(in srgb, var(--tone-on) 22%, transparent); }
  .chip.bad { background: color-mix(in srgb, var(--tone-alarm) 22%, transparent); }
  .empty { color: var(--secondary-text-color); text-align: center; padding: 32px 16px; }
  @container (max-width: 520px) { .row-actions .icon[data-nav^="/config/integrations"] { display: none; } }
`;

if (!customElements.get("nspanel-easy-panel")) {
  customElements.define("nspanel-easy-panel", NSPanelEasyPanel);
  console.info(`%c NSPANEL-EASY-PANEL %c ${VERSION} `, "background:#22c55e;color:#000", "");
}

# Release 1.0.0 checklist

v1.0.0 is released only after the owner has tested on all panels and agreed. Start with the test panel (a new
NSPanel without a blueprint automation), then move the other panels one by one.

## 1. Test panel: from nothing to a working panel

- [ ] Flash NSPanel Easy and add the panel to the ESPHome integration.
- [ ] ESPHome tab: the dashboard has no configuration yet, *Write configuration* creates it (language, add-ons);
      `secrets.yaml` gets `api_encryption_key_<name>`, the YAML only `!secret` references (ADR 0022).
- [ ] *Build and install* with the progress bar; the panel comes back online with the same name.
- [ ] Add the panel to NSPanel Control with a ready-made profile from its area (ADR 0020); the panel asks for its
      settings by itself within 20 seconds (*Wait for panel* goes away, *Settings sent* shows a time).

## 2. What the panel shows, next to the live preview

For each page, compare the panel with the preview and with *Now on the panel* (ADR 0012, 0030):

- [ ] Home: time, date, weather picture, temperatures, values, chips (also the climate chip), home buttons,
      hardware button labels and bars, Wi-Fi icon.
- [ ] Button pages 1-4 and entity pages 1-4, swiping in both directions.
- [ ] Weather pages 1-5 (tap the weather on the home page, swipe), utilities, QR code (the preview shows only a
      sign of the code), screensaver with and without the time.
- [ ] Details pages: hold a button of a light, cover, fan, switch, media player, alarm, timer, vacuum and water
      heater; the climate page from the climate chip. *Now on the panel* draws the same entity.
- [ ] Taps in *Now on the panel* do the same as on the panel; the real panel stays on its page.

## 3. Settings and safety nets

- [ ] Profile changes reach the panels by themselves; a card with *Own setting* stays the panel's own after
      saving; *Send settings again* works for one panel and a selection.
- [ ] Hardware buttons (click, double click, hold) and relays.
- [ ] Notification icon, wake-up sensors.
- [ ] Backup download and restore; export to blueprint and back (round trip).
- [ ] ESPHome tab on an existing panel: add-ons saved and put back, build and install one and several panels.
- [ ] Repairs: panel offline for 15 minutes, firmware older than the newest release; both clear by themselves.
- [ ] Diagnostics download: no Wi-Fi password, location or keys in it.

## 4. All panels

- [ ] All panels moved with [migration.md](migration.md), blueprint automations off.
- [ ] CI green (lint, mypy, tests, Hassfest, HACS Action without ignores).
- [ ] Then: version 1.0.0 in `manifest.json` and the bundle, CHANGELOG section, push; afterwards the HACS
      default list ([hacs-default.md](hacs-default.md)).

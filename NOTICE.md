# Origin

This integration replaces the blueprint of [NSPanel Easy](https://github.com/edwardtfn/NSPanel-Easy)
(MIT, Copyright (c) 2026 Edward Firmo) and talks to the same ESPHome firmware.

Taken over or derived from NSPanel Easy:

- `custom_components/nspanel_easy/data/icon_names.txt`: the icon names in codepoint order, from `all_icon_names` in the blueprint.
- `custom_components/nspanel_easy/frontend/pictures/picture-*.png`: the background, button and weather pictures of the TFT (dark theme), and the
  layout data in `data/preview.json`, from the HMI sources.
- The mapping of blueprint inputs to settings in `blueprint_import.py`.
- The logic for settings, API subscriptions and button actions, converted from the blueprint to Python.

The Material Design Icons are licensed under the Apache License 2.0 (Pictogrammers).

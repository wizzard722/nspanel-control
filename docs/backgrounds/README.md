# Background pictures for the custom firmware

Five pictures Paul chose on 2026-12-24, for the project that makes the firmware and its TFT. The pictures are in
`custom_components/nspanel_easy/frontend/pictures/background-<name>.png`; the theme colours that go with each are in
`custom_firmware.THEMES` under the same name.

| Name | Picture |
| --- | --- |
| `canal-houses` | Canal houses at night, lit windows |
| `polder` | Windmill and pollard willows at sunset |
| `horizon` | One glowing arc on near black |
| `dunes` | Light: sand, marram grass and sea, for the white panel |
| `contours` | Contour lines of a walking map |

- 480 x 320, already in 16-bit colour (RGB565), dithered. The right 30 px fall behind the bezel; the drawing runs
  through there but nothing in it matters. The quiet part is y 0-168 (clock, date, weather); the drawing is between
  y 168 and 246, above the home tiles.
- The firmware has them since 0.13.2 (its ADR 0048), on home and the button pages. How fast a real panel draws a full
  picture on a page change is not measured yet.

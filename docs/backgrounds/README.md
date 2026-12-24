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
- `firmware-trial.diff` is a trial, not a finished change: it applies to `wizzard722/nspanel-custom-firmware` commit
  `12f239b` (branch `wizzard722/project-thread-33fzbp`). The pictures themselves are left out of the diff, and it adds
  a sixth picture, `blauwdruk`, that is not wanted.
- What the trial showed, in the simulator (nxwright `a37bc32`): pages `home` and `grid` with `sta=2` + `pic`, texts on
  the background `sta=0` + `picc` (a crop of the picture), `picq` instead of `fill` where the firmware wipes to the
  background. Tiles stay one colour. A global `wall` sets `pic`/`picc` when the page loads.
- The TFT compiles; six pictures took it from 2.53 to 4.17 MB, so about 0.27 MB each.
- Not solved in the trial: texts of empty tiles must be hidden (`vis`), since their `bco` would paint a block over the
  picture; the lines of the hardware buttons (`t_hwl`, `t_hwr`) are hidden; the other pages have no picture.
- Not tested: how fast a real panel draws a full picture on a page change.

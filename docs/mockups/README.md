# Mockups

The design reference for panels with the custom firmware (ADR 0033): the housing, the colours and the screens. The
same pictures are in the firmware repository (`docs/mockups/`); change both together.

They are a design, not a picture of the panel. What the panel shows today is what the live preview draws; the
differences are listed in [ADR 0033](../adr/0033-mockups-as-design-reference.md).

## Boot (11 is the one the firmware has)

|   |   |   |
| --- | --- | --- |
| <img src="11-boot-classic.png" width="280" alt="11-boot-classic"><br>11-boot-classic | <img src="white-11-boot-classic.png" width="280" alt="white-11-boot-classic"><br>white-11-boot-classic | <img src="12-boot-modern.png" width="280" alt="12-boot-modern"><br>12-boot-modern |

## Flat dark

|   |   |   |
| --- | --- | --- |
| <img src="01-home-clock-weather.png" width="280" alt="01-home-clock-weather"><br>01-home-clock-weather | <img src="02-lights.png" width="280" alt="02-lights"><br>02-lights | <img src="03-climate.png" width="280" alt="03-climate"><br>03-climate |
| <img src="04-scenes.png" width="280" alt="04-scenes"><br>04-scenes | <img src="05-media.png" width="280" alt="05-media"><br>05-media | <img src="white-01-home.png" width="280" alt="white-01-home"><br>white-01-home |
| <img src="white-02-lights.png" width="280" alt="white-02-lights"><br>white-02-lights |    |    |

## Modern

|   |   |   |
| --- | --- | --- |
| <img src="06-modern-home-light.png" width="280" alt="06-modern-home-light"><br>06-modern-home-light | <img src="07-modern-bento.png" width="280" alt="07-modern-bento"><br>07-modern-bento | <img src="08-modern-thermostat.png" width="280" alt="08-modern-thermostat"><br>08-modern-thermostat |
| <img src="09-modern-scenes.png" width="280" alt="09-modern-scenes"><br>09-modern-scenes | <img src="10-modern-alarm.png" width="280" alt="10-modern-alarm"><br>10-modern-alarm | <img src="white-06-modern-home.png" width="280" alt="white-06-modern-home"><br>white-06-modern-home |

## Light themes for the white panel

|   |   |   |
| --- | --- | --- |
| <img src="theme-linen-home.png" width="280" alt="theme-linen-home"><br>theme-linen-home | <img src="theme-frost-home.png" width="280" alt="theme-frost-home"><br>theme-frost-home | <img src="theme-sage-home.png" width="280" alt="theme-sage-home"><br>theme-sage-home |
| <img src="theme-linen-lights.png" width="280" alt="theme-linen-lights"><br>theme-linen-lights | <img src="theme-frost-lights.png" width="280" alt="theme-frost-lights"><br>theme-frost-lights | <img src="theme-sage-lights.png" width="280" alt="theme-sage-lights"><br>theme-sage-lights |

## Colours

Same layouts as the dark default theme; only colours change.

| Token | Role | Linen | Frost | Sage | Dark default (reference) |
|---|---|---|---|---|---|
| background | screen background | #f6f3ee | #f4f7fa | #f2f4ef | #0d1015 |
| text | primary text | #2a2622 | #16202b | #1f2620 | #e8ecf2 |
| text_muted | labels, header | #6e655c | #5a6676 | #5c665d | #8e98a8 |
| text_secondary | date, sub-lines | #5b534b | #4a5565 | #4b544c | #aab3c2 |
| surface | cards/chips, tile off | #ebe5dc | #e6ecf2 | #e3e8df | #1a1f27 |
| border | tile-off border | #e1d9cd | #d6dee8 | #d4dccf | #232a35 |
| accent | active page dot, icons, tile-on border | #c2572f | #2f6fd6 | #4f7d5b | #f5a524 |
| surface_on | tile background when on | #f6dfd2 | #dde8fb | #dce9df | #2e2615 |
| text_on | status text on an "on" tile | #8a3a1c | #1d4fa3 | #2f5a3b | #d9c39a |
| icon_off | icon of an "off" tile | #9a9086 | #8a95a3 | #8b968c | #6b7586 |
| dot_off | inactive page dot | #d4ccc0 | #c9d3de | #c8d0c4 | #3a4250 |
| ok | good state (e.g. door closed) | #2f7a52 | #1f7a52 | #2d6e45 | #6fd39a |

Housing (front plate, not screen) for reference: white #f1f1ee, edge #d3d3ce, button plates #e9e9e5, seams #c8c8c2.
Black housing: #0a0a0b, edge #1e2024, plates #101113, seams #23262b.

### Mapped to the firmware's 7 theme roles (RGB)

nav = navigation/border tone, tile_pressed = tile when on/pressed. The dark default is the theme `graphite`.

| Role | Linen | Frost | Sage |
|---|---|---|---|
| background | 246,243,238 | 244,247,250 | 242,244,239 |
| tile | 235,229,220 | 230,236,242 | 227,232,223 |
| nav | 225,217,205 | 214,222,232 | 212,220,207 |
| text_color | 42,38,34 | 22,32,43 | 31,38,32 |
| muted | 110,101,92 | 90,102,118 | 92,102,93 |
| accent | 194,87,47 | 47,111,214 | 79,125,91 |
| tile_pressed | 246,223,210 | 221,232,251 | 220,233,223 |

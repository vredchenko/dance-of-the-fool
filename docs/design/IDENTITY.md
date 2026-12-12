# Visual identity

Working spec for [issue 32](https://github.com/vredchenko/dance-of-the-fool/issues/32).
**Status:** pilot approved on 2026-12-12; all twelve plates drawn. Not yet wired into the site.

## Palette

Taken from the publisher's cover: the helmet's charcoal, the visor's ember, the
bone of the title.

### Inks (plates)

| Ink | Hex | Use |
|-----|-----|-----|
| Charcoal | `#393836` | plate ground; matches the cover |
| Shadow | `#232220` | silhouettes, scan lines |
| Ember | `#DE8556` | heat, light, the one warm note |
| Bone | `#ECE4D6` | linework, highlights |

### Theme tokens (site)

| Token | Dark | Light |
|-------|------|-------|
| `--bg` | `#262523` | `#F2ECE1` |
| `--surface` | `#33312E` | `#FAF6EF` |
| `--text` | `#ECE4D6` (12.1:1) | `#2A2826` (12.5:1) |
| `--muted` | `#ADA393` (6.2:1) | `#6A6157` (5.2:1) |
| `--accent` | `#DE8556` (5.5:1) | `#A3461B` (5.2:1) |
| `--rule` | `#4A4744` | `#DDD3C3` |

Ratios are against `--bg`; all text roles also pass AA on `--surface`. Raw ember on
the light theme is 2.35:1, so there it is for plates and rules only, never text.

## Type

| Role | Face | Notes |
|------|------|-------|
| Display: titles, chapter numbers, drop caps | Cormorant (Christian Thalmann) | Light, caps, tracked about 0.12em, like the cover title |
| Labels: kickers, buttons, navigation | Arsenal (Andrij Shevchenko, Kyiv) | Bold, caps, tracked about 0.16em |
| Body, English | Lora | unchanged |
| Body, Ukrainian | Literata | unchanged |

All four are SIL Open Font License 1.1 (checked against the `OFL.txt` and
`METADATA.pb` files in google/fonts) and cover Ukrainian in full: Ґ Є І Ї, the
apostrophe, guillemets.

KyivType was the first candidate. It is free to download, but its licence is
CC BY-ND 4.0 with a no-decompile clause, which rules out the subset, self-hosted
WOFF2 files that [issue 31](https://github.com/vredchenko/dance-of-the-fool/issues/31)
calls for.

## Plates

**Style.** Flat shapes in the four inks; tints only by opacity. Ember areas read as
seen through a visor: scan lines over everything, a light grain on top. Linework in
bone with a slight hand tremor. No lettering inside a plate.

**Format.** SVG, `viewBox="0 0 1200 800"` (the social card is `1200 630`), one
`<title>`, target under 6 KB. Every plate carries the same three defs: a scan-line
pattern, a grain filter and a tremor filter. The tremor filter goes on linework
groups wherever they sit; the scan-line fill and then the grain are the last two
full-frame layers. Ids are prefixed per plate (`rn-s`, `ts-g`, and so on) so two
plates inlined on one page cannot collide. Files live in `webui/public/plates/`.

**Rule.** Nothing past Part 2 is depicted literally. Part 3 and Part 4 openers are
emblems, not scenes.

### The twelve

| # | Use | File | Scene |
|---|-----|------|-------|
| 1 | Landing hero | `poppy-seeds.svg` | Djokhar's toothpick mark: a sun the size of a poppy seed, the next one twenty-eight kilometres off (ch. 4) |
| 2 | Part 1 opener | `room-nineteen.svg` | Room nineteen: blinds, heat, the wheezing air conditioner (ch. 1) |
| 3 | Chapter 2 | `the-call.svg` | Eight oh one: the speaker asks about a call from an unknown number |
| 4 | Chapter 4 | `tsunami.svg` | A gravicycle in the glass tube, Gil below |
| 5 | Chapter 5 | `dnipro.svg` | The boundless Dnipro over the drowned left bank, a seagull |
| 6 | Chapter 6 | `the-search.svg` | Ten at night: the tablet unfolded, a search for Ix-Chel |
| 7 | Chapter 7 | `the-bridge.svg` | The reception hall built like a liner's bridge in the films |
| 8 | Part 2 opener | `airlock.svg` | *The Girl with the Rabbit on Her Lap*: the hatch slides aside on white sun |
| 9 | Part 2, ch. 28 | `dead-city.svg` | Cold rain, a dead city cut into rock |
| 10 | Part 3 opener | `jaguar-eyes.svg` | *Woman with Jaguar Eyes*: emblem only |
| 11 | Part 4 opener | `time-to-be-born.svg` | *Time to Be Born*: emblem only |
| 12 | Social card | `card.svg` | 1200×630 art; the title is set over the left side when it is rendered to PNG |

Chapter 5 shows the Dnipro rather than the café tale of God-without-skin, which is
better told than drawn. Five of the six chapter openers fall in Part 1 because of
the spoiler rule.

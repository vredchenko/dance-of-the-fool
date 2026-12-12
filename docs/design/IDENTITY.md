# Visual identity

Working spec for [issue 32](https://github.com/vredchenko/dance-of-the-fool/issues/32).
**Status:** pilot approved on 2026-12-12; all twelve plates drawn and wired into the site.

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
| Display: titles, chapter numbers, drop caps | Cormorant (Christian Thalmann) | Medium (500), sentence case; light tracked caps for headings on review sheets |
| Labels and interface: kickers, buttons, navigation | Arsenal (Andrij Shevchenko, Kyiv) | Kickers bold, caps, tracked about 0.24em; replaces Inter |
| Reading text | Noto Serif, or PT Serif or Merriweather by the reader's choice | unchanged |

Cormorant and Arsenal are SIL Open Font License 1.1 (checked against the `OFL.txt`
and `METADATA.pb` files in google/fonts) and cover Ukrainian in full: Ґ Є І Ї, the
apostrophe, guillemets. Both are self-hosted from `@fontsource` packages, split
into Latin and Cyrillic subsets by `unicode-range` (`webui/src/styles/fonts.css`).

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
| 12 | Social card | `card.svg` | 1200×630 art; the title is set over the left side when it is rendered to `og-card.jpg` |

Chapter 5 shows the Dnipro rather than the café tale of God-without-skin, which is
better told than drawn. Five of the six chapter openers fall in Part 1 because of
the spoiler rule.

## On the site

- **Tokens.** CSS variables in `webui/src/styles/global.css`, switched by the
  `dark` class. Tailwind's `gray` and `blue` scales are remapped in
  `tailwind.config.mjs` (gray runs bone to charcoal, blue is ember), so the
  utility classes across the components follow the palette without renaming.
- **Landing page.** The poppy-seed plate beside the title, set in Cormorant.
- **Chapter openers.** `webui/src/lib/plates.ts` maps parts and chapters to plates
  and holds each plate's alt text. A plate sits above the part or chapter heading
  with its title as a caption. In English mode the first paragraph of every
  chapter opens with a three-line ember drop cap.
- **Social card.** `webui/public/og-card.jpg`, rendered from `card.svg` with the
  title by `webui/scripts/render-og-card.mjs` (run by hand; needs Playwright).
- **Favicon.** An ember seed and a far bone point on charcoal.
- **404.** `webui/src/pages/404.astro`, over *The search*.
- **The cover.** No longer the page backdrop or the share image. `book-cover.png`
  stays in `webui/public/` for the PDF and EPUB tools and the credited thumbnail on
  the About page.
- **Contrast.** axe-core (WCAG 2 A and AA) passes on the landing page, the 404,
  the opening pages, the disclaimer and chapter pages in English and side-by-side
  modes, with the settings panel and search results open, in both themes. The
  margin page numbers in English mode are generated content, which axe does not
  check, and are faint on purpose (28% of the text colour), so they fall short of AA.

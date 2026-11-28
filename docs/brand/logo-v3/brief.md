# Pyxis logo v3: brief, process, construction, recommendation

Licence: CC BY-SA 4.0. Status: **decided, 28 Nov 2026: the owner chose F1 · Copper compass.** It is applied on the
web (`web/components/brand/logo.tsx`, `web/app/icon.svg`), in the PDF reports, on iOS (`Theme.swift`, the app
icon) and in `docs/brand/logo.svg` / `logo-dark.svg`. It replaces E2 "ingot compass". F2 and F3 are kept below for the record.

Look first: [`finalists.png`](finalists.png) (or open `finalists.html`), then [`contact-sheet.png`](contact-sheet.png).

**Recommendation: F1 · Copper compass.** Runner-up: F2 · Ingot north. Reasons in section 6.

## 1. Brief and criteria

**What is wrong with E2.** The 1.8 : 1 ingot outline reads as a bone, a bow tie or a scroll; the cut-out rose is
tiny and is a generic sparkle; nothing says "compass for your money" without a caption; the
wordmark is the plain product sans.

**What the mark must say, in this order:** (1) this helps me find my way (a compass, guidance); (2) it is about
money; (3) it is solid and calm enough to trust with a bank account; (4) it is from here (Cypriot copper, the sea).
The reader is a bakery owner who barely uses a computer, a Bank of Cyprus manager, and a hackathon jury. So: a
financial product, not a toy and not a museum piece.

**Where it lives:** favicon 16 px · web nav 28 px · iOS app icon 1024 px (and 60/40/29 pt) · iOS tab bar 24 pt ·
pitch slide hero · PDF header (weekly brief, reports) · partner portal header · one-colour stamp or emboss.

**Tests each candidate has to pass**

| # | Test | Pass means |
| --- | --- | --- |
| 1 | 3-second read | A stranger says "compass" or "direction", and ideally "money", with no caption |
| 2 | 16 px | Still the same shape in a browser tab, light and dark |
| 3 | Silhouette | Recognisable filled in one flat colour |
| 4 | One colour | Works in ink, in white on a colour, and in copper alone |
| 5 | Distinct | Not confusable with BoC, Jinius, JCC, Revolut, Wise, Qonto, Cleo, Safari, Compass, Mastercard, NATO |
| 6 | Scales | Same drawing from 20 px to a slide; only fine detail is dropped |
| 7 | One sentence | The story fits in one line and is true (checked against `narrative.md`) |
| 8 | Bilingual | No Latin-only letter trick: P is rho (Ρ) to a Greek reader and Πυξίς starts with Π |

## 2. Twenty directions

[`contact-sheet.png`](contact-sheet.png) shows all twenty at 132, 28 and 16 px with a one-line verdict each.
Summary:

| # | Direction | Verdict |
| --- | --- | --- |
| 01 | Star needle through β, α, γ Pyxidis | True, but a pencil at 16 px (D2 again) |
| 02 | Bearing coin, off-centre needle | Right idea; the needle reads sail or clock hand → 19 |
| 03 | P needle (ring + needle stem) | P is rho in Greek; Pinterest's pin-stem P; Patreon's disc + bar |
| 04 | P with a star counter | Same, plus the "AI sparkle" cliché |
| 05 | Ingot, compact, one needle | Fixes E2's bone and tiny rose → **F2** |
| 06 | The πυξίς box, lidded | Jar, ink pot, chess rook: a museum piece |
| 07 | Ingot rose (horns as diagonals) | Eight points blur under 20 px; a cross pattée in one colour |
| 08 | Four coins, star between | Clover POS, luck, app grid |
| 09 | Lodestone (faceted kite) | Kite or gem before compass; close to Zerodha Kite |
| 10 | Argo's sail | A sailing club |
| 11 | Constellation line in a ring | A node graph; no warmth |
| 12 | Portolan rose | Everybody's compass: NATO, scouts, travel |
| 13 | Needle through coin | Saturn |
| 14 | Compass box from above | A washing machine at 28 px |
| 15 | Two coins, needle in the overlap | Mastercard |
| 16 | Coin rising on the horizon | Savings or sunrise, not guidance |
| 17 | Copper over sea, needle across | Four regions fight; dies in one colour |
| 18 | Lodestar (star stretched into a needle) | Guidance at a glance, no money → **F3** |
| 19 | Copper compass (02 corrected) | Money + direction, holds at 16 px → **F1** |
| 20 | Needle through a ring | The empty-set / no-entry sign |

## 3. What the three finalists share

**The needle.** One lozenge, 8 : 3, white north blade over a sea-ink south blade. It lies on **compass bearing
016.5°**, which is the position angle of the line from β to γ Pyxidis (Hipparcos positions; computed on the sphere
it is 17.0°, the gnomonic chart value used since logo E is 16.5°). Read as a compass, that bearing leans right of
north, which is also the direction a rising chart moves. (Correction to `logo-sources.md`: it says the line leans
"16.5° west of north". γ has the larger right ascension, so it is **east** of north; on a sky chart, with east on the
left, it is drawn leaning left, which is how D2 and E1 drew it.)

**The wordmark.** Still Commissioner (Kostas Bartsokas, SIL OFL 1.1, full Greek), so the product and the logo stay
one family, but at weight 600 with the flare axis fully on (`FLAR 100`, `VOLM 0`): flared terminals, cut like an
inscription, warmer and more bank-like than the plain sans at 650. Spaced by hand (in font units of 2000/em:
P–y −44, y–x −6, x–i +4, i–s −4). The dot of the i is replaced by a small needle: a lozenge 1.36 × 0.88 of the
dot's width, on the same 016.5° bearing, in copper. It is outlined (`wordmark.svg`), so it renders identically
without the font. Greek: the name stays "Pyxis" in running text ("η Pyxis", per `narrative.md`); for Greek-only
contexts `wordmark-el.svg` sets Πυξίς the same way, with the tonos (already a needle) in copper.

**Colour.** No change to the brand palette; two additions used by the mark only.

| Use | Colour | Contrast |
| --- | --- | --- |
| Coin / ingot on light | copper `#A95A26` | 5.03 on white, 4.55 on limestone |
| North blade | white `#FFFFFF` | 5.03 on copper, 3.96 on copper-bright |
| South blade | sea-ink `#0B2A30` | 3.01 on copper, 3.82 on copper-bright |
| Coin / ingot on sea-ink (**new**: copper-bright) | `#C0692D` | 3.82 on sea-ink (copper is 3.01; copper-light is 6.59 but white on it is only 2.2, so the needle vanished) |
| Coin rim on light (**new**: copper-shade) | `#763B16` | Decorative (1.74 on copper), only from 28 px |
| Lodestar on dark | copper-light `#E39B67`, sea `#86D8C7` | 6.59 and 9.12 on sea-ink |

All mark colours are non-text graphics; every pairing that carries the shape is at or above 3 : 1 (WCAG 1.4.11).

**Lockups** (same for all three): horizontal, mark 64 units high, cap height 27 (0.42 of the mark), gap 13, cap
band centred on the mark's centre (baseline at 45.5). Stacked: mark above, gap 12, cap height 21, centred.

**Rules.** Clear space: a quarter of the mark's height on every side. Minimum: lockup 20 px high on screen (8 mm
in print); mark alone 16 px. Three drawings by size: the favicon drawing below 20 px (`fN-favicon.svg`, drawn on
a 16-unit grid with a heavier needle), the simplified mark from 20 to 27 px (`fN-mark-small.svg`, `detail={false}`),
full detail from 28 px. On copper or on a photograph use the one-colour reversed version (over a photo, on a 45%
sea-ink scrim). Do not rotate the mark, recolour the needle, add a second copper element beside it, or set the
wordmark in another weight.

## 4. Construction (64-unit box, origin top left, all paths absolute M/L/C/Q/Z)

Centre C = (32, 32). Bearing b = 16.5° clockwise from up. A point at distance r on bearing θ is
(32 + r·sin θ, 32 − r·cos θ). Circles are four cubic arcs with k = 0.5523. The generator is in [`src/`](src/)
(`marks.mjs` holds every number below).

### F1 · Copper compass

- Disc: r = 29 (3 units of air in the box; the app icon and favicon need no tile).
- Needle: tip at r = 24 on b, tail at r = 24 on b + 180°, shoulders at r = 9 on b ± 90°. A 48 × 18 lozenge; the
  tips stop 5 units short of the edge, so the disc keeps an unbroken rim at every size.
- Detail (from 28 px): coin rim, an annulus r 26.1–27 in copper-shade (copper-deep on dark); pivot, a disc r = 2
  in the coin's colour.
- One colour: both blades cut out; the south cut is inset by 2.6 units along the axis, which leaves a bar between
  the blades so the needle still reads as two halves.
- Optical notes: the white blade looks larger than the ink blade (irradiation), which is wanted: north should lead.
  The needle is centred on the pivot, not on its optical centre, because a centred needle is what says "compass"
  (the off-centre version, sketch 02, read as a sail).
- Favicon (16 grid): disc r = 8, needle 13.4 × 5.8 (r 6.7 / 2.9): 12% longer and 29% wider than a straight
  reduction, no rim, no pivot.
- App icon: 1024 full-bleed sea-ink, mark scaled 10.6× (disc 615 px, inside the 640 px keyline circle and the
  824 px safe square). RGB, no alpha.

### F2 · Ingot north

- Body: an oxhide ingot in a 56 × 45 rectangle (x 4–60, y 9.5–54.5), 5 : 4 instead of E2's 1.8 : 1. Each side
  is a cubic that leaves the corners 5 units in and bows inward: long sides by 4.2 units (control depth 5.6), short
  sides by 4.05 (control depth 5.4), controls at 34% of the side. Each corner is a quadratic lobe whose control
  point is 62% of the way from the rectangle's corner to where the two side tangents meet, which gives the blunt
  "handles" of the Uluburun and Met ingots (sources 4 and 5 in `logo-sources.md`).
- Needle: same lozenge at r = 17.5 / 6.6 (35 × 13.2).
- Detail (from 28 px): the east half of each blade is shaded (`#F1E2D6`, ink-raised `#163C43`), lit from the
  north-west.
- One colour: blades cut out, 2.2-unit bar.
- Favicon: body 15.6 × 11.6, needle r 4.9 / 2.4. App icon: 10.9×.

### F3 · Lodestar

- A four-point star on the needle's axes: long points at r = 30 on b and b + 180°, short points at r = 17 on
  b ± 90°, inner corners at r = 7.6 on b + 45°, 135°, 225°, 315°. 60 × 34.
- North half (west point, north point, east point) copper; south half sea-ink (sea `#86D8C7` on dark).
- Detail (from 28 px): four facets lit from the north-west: copper / copper-deep / verdigris-deep / sea-ink on
  light; copper-light / `#C9804C` / sea / verdigris on dark.
- One colour: the silhouette.
- Favicon: r 8 / 5.2 / 2.7, copper over verdigris `#2A8A7D` (visible on light and dark tab bars). App icon: 11.3×.

## 5. Tests (see `finalists.png` for every render)

| Test | F1 · Copper compass | F2 · Ingot north | F3 · Lodestar |
| --- | --- | --- | --- |
| 3-second read (my estimate; not yet tested on people) | "A compass", "a coin with a needle" | "A cushion?", "a label with a needle"; needs its sentence | "A star", "a compass point"; no money |
| 16 px | Disc and two-tone needle hold | Outline softens to a blob with a spot | Thin; reads as a spark |
| Silhouette | A disc (shared with many); the needle carries it | Unique, but not self-explaining | A star (generic family) |
| One colour | Yes (cut-out needle with bar) | Yes | Yes (plain silhouette) |
| On white / limestone / ink / copper / photo | All pass; reversed on copper and photo | Same | Same; weakest on photo |
| App icon, tab bar, favicon, nav, PDF, portal, slide | Strong everywhere | Fine from 28 px up | Best on the dark slide, weak in the tab |
| One sentence | "A copper coin that is a compass." | "The Cypriot copper ingot, pointing north." | "A star stretched into a compass needle." |
| Bilingual | No letters | No letters | No letters |

**Similarity notes** (other marks described from memory, none reproduced; check BoC's and Jinius's current
guidelines before the pitch):

- **Safari**: blue disc, tick ring, red/white needle at 45°. F1 is a flat copper coin, no ticks, white-over-ink
  needle at 16.5°, with a coin rim. Same object (a compass), different drawing, colour and sector.
- **Compass (real estate)**: a wordmark with no symbol. **Lucide / SF Symbols compass**: outlined ring, hollow needle.
- **Bank of Cyprus**: blue and a circular device; no copper, no needle. We use no blue anywhere.
- **Jinius, JCC, Revolut (R), Wise (flag), Qonto (Q), Cleo (wordmark)**: no disc-and-needle, no oxhide, no star.
- **Mastercard** (two discs), **Clover** (quatrefoil), **Patreon/Pinterest** (P): the sketches that came near
  these (15, 08, 03) were dropped for that reason.
- **F3** sits in the most crowded family (NATO's star, AI "sparkle" glyphs, Polestar). It differs by its straight
  edges, 60 × 34 proportion, two colours and lean, but it is the least ownable of the three.
- **Pyxis Tankers** (Greek shipping, noted in `narrative.md`): none of the three uses a ship.

## 6. Recommendation

**F1 · Copper compass.**

1. It is the only one that passes the 3-second test for both words: copper coin = money, needle = direction.
2. It is the most robust: the same drawing from a 16 px tab to a slide, one colour works, and the round coin fills
   an app icon or a favicon with no tile around it.
3. It carries the whole story without a museum label: the coin (money), the compass (*Pyxis Nautica*), the round
   lid of the πυξίς seen from above, Cypriot copper, and a needle on the constellation's own bearing.
4. It is calm and solid: a disc, one diagonal, three flat colours from the existing palette.

Its weakness, stated plainly: a disc with a needle is a familiar object. What makes it ours is the copper, the
bearing, the white-over-ink needle, the rim, and the wordmark's matching needle. That is enough to own it in this
market (no bank or fintech in Cyprus uses it), not enough to register it worldwide without a search.

**Runner-up: F2 · Ingot north**, if the owner wants the smallest change from today's mark and is happy to keep
telling the ingot story. **F3 · Lodestar** is the most elegant on a dark slide and is worth keeping as a secondary
graphic (section dividers, loading state) whichever mark wins.

## 7. If a finalist is chosen: web and iOS

**Web.** `web/components/brand/logo-v3.tsx` (unwired) exports `CoinMark`, `IngotNorthMark`, `LodestarMark`
(props `className`, `tone: "light" | "dark"`, `detail`: pass `false` below 28 px), `WordmarkV3`, and `CoinLogo`,
`IngotNorthLogo`, `LodestarLogo` (props `tone`, `className`, as `Logo` today). To adopt: re-export the chosen pair
as `IngotMark`/`Logo` from `logo.tsx` (`stars` → `detail`), replace the favicon and app icons from
`fN-favicon.svg` / `fN-icon-1024.png`, and add `--copper-bright: #c0692d` and `--copper-shade: #763b16`.

**iOS** (`ios/Pyxis/Support/Theme.swift`; not touched here). `brandSVGPath(_:in:)` takes these strings verbatim
(absolute M, L, C, Q, Z, 64-unit box). Every cut-out is wound against its body, so the default non-zero fill works
and no blend mode or mask is needed. Colours: copper `#A95A26` (light) / `#C0692D` (on sea-ink), white, sea-ink.

F1 · Copper compass, drawn in this order:

```
coin    M32 3 C48.02 3 61 15.98 61 32 C61 48.02 48.02 61 32 61 C15.98 61 3 48.02 3 32 C3 15.98 15.98 3 32 3Z
rim*    M32 5 C46.91 5 59 17.09 59 32 C59 46.91 46.91 59 32 59 C17.09 59 5 46.91 5 32 C5 17.09 17.09 5 32 5Z M32 5.9 C17.59 5.9 5.9 17.59 5.9 32 C5.9 46.41 17.59 58.1 32 58.1 C46.41 58.1 58.1 46.41 58.1 32 C58.1 17.59 46.41 5.9 32 5.9Z
north   M38.82 8.99 L40.63 34.56 L23.37 29.44Z
south   M25.18 55.01 L23.37 29.44 L40.63 34.56Z
pivot*  M32 30 C33.1 30 34 30.9 34 32 C34 33.1 33.1 34 32 34 C30.9 34 30 33.1 30 32 C30 30.9 30.9 30 32 30Z
mono    M32 3 C48.02 3 61 15.98 61 32 C61 48.02 48.02 61 32 61 C15.98 61 3 48.02 3 32 C3 15.98 15.98 3 32 3Z M38.82 8.99 L23.37 29.44 L40.63 34.56Z M25.18 55.01 L38.96 36.77 L23.57 32.21Z
```

`*` only when the side is 28 pt or more (as `CompassRoseShape(diagonals:)` does today). Fills: coin = copper,
rim = `#763B16` (light) or `#8C4A1E` (dark), north = white, south = sea-ink, pivot = the coin's colour. `mono` is
the single-path version for a template image or tab-bar glyph.

F2 · Ingot north:

```
ingot   M9 9.5 C24.64 15.1 39.36 15.1 55 9.5 Q62.28 7.57 60 14.5 C54.6 26.4 54.6 37.6 60 49.5 Q62.28 56.43 55 54.5 C39.36 48.9 24.64 48.9 9 54.5 Q1.72 56.43 4 49.5 C9.4 37.6 9.4 26.4 4 14.5 Q1.72 7.57 9 9.5Z
north   M36.97 15.22 L38.33 33.87 L25.67 30.13Z
south   M27.03 48.78 L25.67 30.13 L38.33 33.87Z
northE* M36.97 15.22 L38.33 33.87 L32 32Z            (#F1E2D6)
southE* M27.03 48.78 L32 32 L38.33 33.87Z            (#163C43)
mono    <ingot> M36.97 15.22 L25.67 30.13 L38.33 33.87Z M27.03 48.78 L36.91 35.75 L25.84 32.47Z
```

Unlike E2, the ingot needs no stroke: the rounded lobes are in the path.

F3 · Lodestar:

```
north   M15.7 27.17 L28.37 25.32 L40.52 3.24 L38.68 28.37 L48.3 36.83Z     (copper; copper-light on dark)
south   M48.3 36.83 L35.63 38.68 L23.48 60.76 L25.32 35.63 L15.7 27.17Z    (sea-ink; sea on dark)
NW*     M32 32 L15.7 27.17 L28.37 25.32 L40.52 3.24Z                       (#A95A26 / #E39B67)
NE*     M32 32 L40.52 3.24 L38.68 28.37 L48.3 36.83Z                       (#8C4A1E / #C9804C)
SW*     M32 32 L23.48 60.76 L25.32 35.63 L15.7 27.17Z                      (#1B6A60 / #86D8C7)
SE*     M32 32 L48.3 36.83 L35.63 38.68 L23.48 60.76Z                      (#0B2A30 / #2A8A7D)
mono    M40.52 3.24 L38.68 28.37 L48.3 36.83 L35.63 38.68 L23.48 60.76 L25.32 35.63 L15.7 27.17 L28.37 25.32Z
```

At 28 pt and up draw the four facets instead of north/south.

Wordmark on iOS: the outline in `wordmark.svg` uses M, L, Q, Z only, but in its own box (93.08 × 64 in lockup
coordinates, baseline 45.5), so `brandSVGPath` needs a width parameter, or ship `fN-lockup.svg` as a PDF/SVG asset.
App icon: `fN-icon-1024.png` (1024 × 1024, RGB, no alpha, full-bleed; iOS applies the mask).

## 8. Files

| File | What |
| --- | --- |
| `finalists.html`, `finalists.png` | Every version, size, lockup and test context for F1–F3 (rendered with Playwright/Chromium) |
| `contact-sheet.png` | The twenty sketches |
| `fN-mark.svg`, `fN-mark-dark.svg`, `fN-mark-small.svg` | Primary mark, on dark, and simplified (20–27 px) |
| `fN-mono.svg`, `fN-mono-reverse.svg` | One colour, ink and white |
| `fN-favicon.svg` | The 16-grid drawing |
| `fN-icon.svg`, `fN-icon-1024.png` | App icon (PNG is RGB, no alpha) |
| `fN-lockup.svg`, `fN-lockup-dark.svg`, `fN-lockup-stacked.svg`, `fN-lockup-stacked-dark.svg` | Lockups, outlined |
| `wordmark.svg`, `wordmark-el.svg` | The wordmark alone, Latin and Greek |
| `test-photo.jpg` | Background for the photo test |
| `src/` | The generator: `marks.mjs` (geometry), `wordmark.mjs` + `glyphs.json` (outlines), `build.mjs` (SVGs, icons), `page.mjs` (finalists.html), `sketches.mjs` + `sheet.mjs` (contact sheet), `gen-tsx.mjs` (the React file), `render.mjs` (screenshots), `font.py` (instances Commissioner and extracts the glyphs) |
| `web/components/brand/logo-v3.tsx` | React marks and lockups; F1 is wired in through `logo.tsx` |

To regenerate (needs `rsvg-convert` and Python with Pillow): `cd docs/brand/logo-v3/src && node build.mjs &&
node page.mjs && node render.mjs "$PWD/../finalists.html" "$PWD/../finalists.png" 1400 1`.

## 9. Sources and credits

- Star positions: α, β, γ Pyxidis, Hipparcos (van Leeuwen 2007), as listed in `../logo-sources.md`.
- Ingot shape: the Uluburun oxhide ingot (photo Zunkir, CC BY-SA 4.0) and the Met's Cypriot ingot GR753 (CC0),
  sources 4 and 5 in `../logo-sources.md`; redrawn, not traced, at 5 : 4.
- Typeface: Commissioner, © The Commissioner Project Authors, SIL Open Font License 1.1
  (https://github.com/kosbarts/Commissioner; file from https://github.com/google/fonts/tree/main/ofl/commissioner).
  The outlines in the wordmark are a modified instance (wght 600, FLAR 100) and are not sold on their own.
- Test photo: "Artisan Loaves of Bread", Drew Coffman, CC0, via Wikimedia Commons
  (https://commons.wikimedia.org/wiki/File:Artisan_Loaves_of_Bread_(Unsplash).jpg), resized to 960 px.
- No auto-tracer, no paid software, no other company's artwork. Other brands are named only to describe differences.

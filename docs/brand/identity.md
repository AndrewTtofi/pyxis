# Brand identity

Licence: CC BY-SA 4.0. Status: applied. The name is **Pyxis** and the logo is **F1 · Copper compass** (chosen
28 Nov 2026): a copper coin that is a compass, its white-over-ink needle on the bearing from β to γ Pyxidis
(016.5°), with an outlined Commissioner 600 wordmark whose i carries a small copper needle. Construction, colours,
clear space and minimum sizes: [`logo-v3/brief.md`](logo-v3/brief.md); master files: `logo.svg`, `logo-dark.svg`,
`logo-v3/f1-*.svg`; code: `web/components/brand/logo.tsx` and `ios/Pyxis/Support/Theme.swift`. It replaces E2
(ingot compass) and, before that, D1 (ingot + needle). The working name while this was drafted was "Tameio"; every rule
below works for the final name. `brand-board.html` (and its render, `brand-board.png`) shows the three logo directions with the
placeholder and with two example names, Ormos and Chalkos. Those two only show that the system adapts. They are
not naming proposals.

## Narrative

The story behind the name lives in [`narrative.md`](narrative.md): Pyxis is the constellation of the mariner's
compass, drawn beside the ship Argo. The business is the voyage, the owner is the captain, and Pyxis is the compass
on board, made from the business's own data; it shows the way, and the owner decides. It sits on top of the brand
idea below: copper is what the ship carries, the compass is how it finds its way. Use the metaphor sparingly
(rules in `narrative.md` §5), and keep product copy plain. The mark that carries it is F1 · Copper compass
(`logo-v3/brief.md`).

## 1. Brand idea

Cyprus was named for its copper, and for 3,000 years the island's money has been something solid you could
hold. This product is the modern version: a calm, exact keeper of a business's (and a household's) money that
sees trouble weeks ahead and never moves a cent without the owner's say. The look is a private bank's: deep
sea-ink, quiet limestone, and copper used once, on purpose.

## 2. Personality

| We are | So we are not |
| --- | --- |
| Calm and exact: numbers first, adjectives last | Hype, "AI magic", exclamation marks |
| Protective: we warn early and say what to do | Alarmist: red only where money is actually short |
| Deferential: the owner decides, the agents propose | Presumptuous: we never say "we've paid it" before approval |
| Local: Cypriot dates, VAT, JCC, Greek as a first language | Touristy: no sun, waves, olives, columns or lace |
| Plain: short sentences a bakery owner reads in one go | Banker-speak: "facility", "liquidity event" |

## 3. Voice and tone

Rules for both languages:

- Lead with the number and the date. Then the reason. Then the action.
- Use "you" in English and the polite plural (εσείς) in Greek. Write it as one person would speak to another.
- Agents propose. Only the owner approves. Write "Approve" and "Not now", never "Confirm" and "Cancel".
- Errors say what happened, whether money moved, and what to do next. No blame, and no "Oops".
- Use sentence case everywhere, including buttons and section labels. Use capitals only for acronyms
  (VAT, JCC, ΦΠΑ).
- Greek is written by a Greek speaker, not translated word for word. Use Cypriot business terms where they
  differ (e.g. "τιμολόγια", "ΦΠΑ", "προμηθευτές").
- Formats: EN uses €4,200 and 14 Feb. EL uses €4.200 and 14 Φεβ. Never use a currency code in UI copy.

| Moment | English | Ελληνικά |
| --- | --- | --- |
| Nudge | You'll be €4,200 short on 14 Feb. Chasing two overdue invoices covers €3,150 of it. | Θα σας λείπουν €4.200 στις 14 Φεβ. Αν ζητήσουμε τα δύο ληξιπρόθεσμα τιμολόγια, καλύπτονται τα €3.150. |
| Nudge (personal) | You've spent €140 on eating out this week, €40 more than usual. | Αυτή την εβδομάδα ξοδέψατε €140 σε φαγητό έξω, €40 περισσότερα από συνήθως. |
| Error | We couldn't reach Bank of Cyprus, so no payment was sent. Your run is saved. Try again in a minute. | Δεν μπορέσαμε να συνδεθούμε με την Τράπεζα Κύπρου, οπότε δεν στάλθηκε καμία πληρωμή. Η λίστα σας αποθηκεύτηκε. Δοκιμάστε ξανά σε ένα λεπτό. |
| Approval confirmation | Approved. 3 supplier payments (€5,480) go out on 12 Feb. You can undo this until 11 Feb, 18:00. | Εγκρίθηκε. 3 πληρωμές προμηθευτών (€5.480) φεύγουν στις 12 Φεβ. Μπορείτε να το αναιρέσετε μέχρι τις 11 Φεβ, 18:00. |
| Empty state | Nothing needs you today. We'll tell you when something does. | Δεν χρειάζεται κάτι από εσάς σήμερα. Θα σας ειδοποιήσουμε όταν χρειαστεί. |

## 4. Palette

Same family as today's tokens, tuned for a bank feel and to stay clear of Bank of Cyprus. Sea-ink moves from
navy to a green-black petrol, and copper becomes the single brand colour. BoC's own identity is built on blue.
We do not use a mid or bright blue anywhere, and the logo is never blue. (Check this against BoC's current
brand guidelines before the pitch.)

| Token | Hex | Role |
| --- | --- | --- |
| `ink` (sea-ink) | `#0B2A30` | Text, sidebar, the forecast card, app-icon tile |
| `ink-raised` | `#163C43` | Active/hover rows and raised surfaces on sea-ink |
| `ink-muted` | `#9FB2B5` | Secondary text on sea-ink |
| `limestone` | `#F2F4F3` | Page background (cool, not cream) |
| `limestone-deep` | `#E4EAE8` | Muted/secondary surfaces |
| `card` | `#FFFFFF` | Cards, sheets, inputs |
| `slate` | `#4B6166` | Secondary text on light |
| `hairline` | `#D5DEDC` | Dividers, card borders (decorative) |
| `input-border` | `#768E92` | Form field outlines (needs 3:1) |
| `verdigris-deep` | `#1B6A60` | Primary buttons, positive amounts, links |
| `verdigris` | `#2A8A7D` | Charts, focus ring, icons (non-text) |
| `verdigris-soft` | `#E3F0EC` | Selected rows, success banners |
| `patina` | `#86D8C7` | Accent on sea-ink (active nav bar, forecast line) |
| `copper` | `#A95A26` | Brand mark; one brand moment per screen at most |
| `copper-light` | `#E39B67` | Copper on sea-ink (logo on dark, icon) |
| `copper-soft` | `#F7E9DF` | Personal-workspace tint |
| `copper-deep` | `#8C4A1E` | Copper text on light or on copper-soft |
| `copper-bright` | `#C0692D` | The mark only: the coin on sea-ink (3.82 on ink; white needle on it 3.96) |
| `copper-shade` | `#763B16` | The mark only: the coin's rim on light, from 28px (decorative) |
| `carob` | `#C98A1B` | Caution fills, chart series (non-text) |
| `carob-soft` | `#FBF1DE` | Caution banners (VAT due) |
| `carob-deep` | `#7A520C` | Caution text |
| `shortfall` | `#C93A3A` | The cash gap, destructive actions |
| `shortfall-soft` | `#FBE9E8` | Gap band on the chart, error banners |
| `shortfall-deep` | `#A62F2F` | Text on shortfall-soft |
| `shortfall-night` | `#FF8F86` | The gap on sea-ink |

Copper is the brand. Carob means caution. The two never sit next to each other, and caution always comes with
an icon and words, never colour alone.

### Contrast (computed, WCAG 2.x relative luminance)

| Foreground | Background | Ratio | Use |
| --- | --- | --- | --- |
| ink `#0B2A30` | white | 15.13 | Body text on cards (AAA) |
| ink | limestone `#F2F4F3` | 13.69 | Body text on page (AAA) |
| ink | limestone-deep `#E4EAE8` | 12.41 | Text on muted surfaces (AAA) |
| ink | verdigris-soft `#E3F0EC` | 12.93 | Selected rows (AAA) |
| ink | carob-soft `#FBF1DE` | 13.50 | Caution banner body (AAA) |
| ink | shortfall-soft `#FBE9E8` | 12.91 | Error banner body (AAA) |
| slate `#4B6166` | white | 6.56 | Secondary text (AA) |
| slate | limestone | 5.94 | Secondary text (AA) |
| slate | limestone-deep | 5.38 | Secondary text (AA) |
| white | verdigris-deep `#1B6A60` | 6.41 | Primary button label (AA) |
| verdigris-deep | limestone | 5.80 | Links, positive amounts (AA) |
| verdigris-deep | verdigris-soft | 5.47 | Success banner text (AA) |
| verdigris `#2A8A7D` | white | 4.17 | Non-text only: focus ring, icons, chart (≥ 3) |
| copper `#A95A26` | white | 5.03 | Brand text (AA) |
| copper | limestone | 4.55 | Brand text (AA, just) |
| copper-deep `#8C4A1E` | copper-soft `#F7E9DF` | 5.68 | Personal-workspace labels (AA) |
| carob-deep `#7A520C` | carob-soft | 6.16 | Caution text (AA) |
| carob `#C98A1B` | white | 2.94 | **Not for text.** Fills and chart series only |
| shortfall `#C93A3A` | white | 5.06 | Gap amounts, destructive buttons (white on it: 5.06) |
| shortfall | limestone | 4.58 | Gap amounts on page (AA, just) |
| shortfall-deep `#A62F2F` | shortfall-soft | 5.84 | Error banner text (AA) |
| white | ink | 15.13 | Text in sidebar and forecast card (AAA) |
| white | ink-raised `#163C43` | 11.92 | Active nav label (AAA) |
| ink-muted `#9FB2B5` | ink | 6.85 | Secondary text on dark (AA) |
| ink-muted | ink-raised | 5.40 | Secondary text on raised dark (AA) |
| patina `#86D8C7` | ink | 9.12 | Accent text on dark (AAA) |
| copper-light `#E39B67` | ink | 6.59 | Copper on dark (AA) |
| copper-bright `#C0692D` | ink | 3.82 | The coin on dark (non-text, ≥ 3) |
| shortfall-night `#FF8F86` | ink | 6.86 | Gap on dark (AA) |
| input-border `#768E92` | white / limestone | 3.47 / 3.14 | Field outlines (1.4.11, ≥ 3) |

## 5. Typography

Both families are on Google Fonts under the SIL Open Font License. The Google Fonts CSS API serves a `greek`
subset for both (checked 27 Nov 2026), and Literata also serves `greek-ext` (polytonic).

- **Commissioner** (variable 100–900, Kostas Bartsokas, a Greek type designer) is the product typeface for UI,
  numbers and headlines. It is already loaded in the app. Use `font-feature-settings: "tnum"` for every amount.
  Weights: 400 for body, 500 for labels, 600–650 for headings and amounts. Use the `FLAR` axis only for the one
  headline sentence per page, as today.
- **Literata** (variable, opsz 7–72) is used only for long-form reading (the weekly brief, report summaries, the
  pitch) and for the Kamara wordmark if direction C is chosen.
- Scale (px): 12 / 13 / 14 / 16 (body) / 18 / 22 / 28 / 36 / 44. Display sizes get −0.02 to −0.025em tracking;
  body gets none.
- Greek runs about 10–15% longer than English. Never set fixed widths on buttons or tabs, and test every label
  in EL (the phone mock's tab "Περισσότερα" is the stress case).
- Don't add a monospace face or all-caps eyebrow labels. Section labels are sentence case, 12–13px, slate.

## 6. Iconography and illustration

- UI icons: Lucide (already in the app; ISC licence). Use a 1.8px stroke at 18–20px, round caps and joins, and
  `currentColor`. Never mix in filled icon sets.
- Icons always sit next to a word in navigation. Icon-only buttons need an `aria-label`.
- Status pairs a colour with a shape: a gap dot plus "short", a caution dot plus "due", a tick plus "approved".
- Illustration: none in the product. Data is the picture. The forecast line, the red gap band and the copper
  "today" point are the visual signature. Empty states are a sentence, not a drawing.
- Photography (pitch and marketing only): real Cypriot small businesses at work, in daylight and unstaged. No
  beaches, flags, coins piled high or people pointing at laptops.

## 7. Logo usage

**Applied: F1 · Copper compass** (28 Nov 2026). Its rules (clear space a quarter of the mark's height, lockup
20px high minimum, mark 16px; the favicon drawing below 20px, no rim or pivot from 20 to 27px, full detail from
28px; copper coin on light, copper-bright on sea-ink; never rotate the mark or recolour the needle) are in
[`logo-v3/brief.md`](logo-v3/brief.md) §3 and override the general rules below. The rest of this section is the
original three-direction study, kept for the record.

Three directions (files in this folder, symbol plus wordmark in `logo-*.svg`, app icon in `icon-*.svg`):

- **A · Ingot**: the Bronze Age oxhide copper ingot as one solid copper silhouette. Commissioner 650 wordmark.
- **B · Horizon**: the forecast line that dips, recovers and ends on a copper point. It reads as a chart and as
  a tick. Lower-case Commissioner 600 wordmark.
- **C · Kamara**: the stone arch of Cypriot arcades and the old teller window, with a copper keystone.
  Literata 600 wordmark.

Rules for whichever is chosen:

- Clear space is half the symbol's height on every side. Minimum sizes: 20px for the symbol, 96px wide for the
  lockup.
- On light backgrounds: sea-ink wordmark, copper (A, C) or verdigris-deep plus copper (B) symbol. On sea-ink:
  white wordmark, copper-light or patina symbol. Never place the logo on a photo, on copper or on any blue.
- The app icon is always the sea-ink tile. Don't add gradients, shadows, outlines or rotation, and don't
  recolour the symbol in the brand palette's alert colours.
- The wordmark is set from the font. Once the name is final, convert the outlines for the master files (the
  SVGs here use a font-family stack so the name can still change).
- Co-branding with Bank of Cyprus: put our lockup first and use "with Bank of Cyprus" in text, or their supplied
  partner mark per their rules. Never merge their logo or colours into ours.

## 8. Motion

- Motion explains a change in money and is never decoration. Durations are 120ms for controls, 200ms for cards
  and 400ms for the forecast redraw. Easing is `cubic-bezier(0.2, 0, 0, 1)` (fast out, gentle settle).
- The signature move: after "Approve", the forecast line redraws from today to the right, and the red band
  shrinks in place. Show the money moving, then confirm in words.
- Amounts count over at most 300ms, and only when they change because of something the user did.
- No bouncing, confetti or looping animation. Respect `prefers-reduced-motion` (already in `globals.css`), and
  make every state change also visible without motion.

## 9. Do and don't

| Do | Don't |
| --- | --- |
| Use sea-ink for the frame (sidebar, forecast card, icon) and keep content on limestone and white | Use cream or beige backgrounds with terracotta, or acid green on black |
| Use copper once per screen: the logo, or one brand moment | Use copper for warnings, buttons or chart series |
| Use red only for money that is actually short | Use red for overdue badges, deletes and the gap all at once on one screen |
| Write the number and the date first | Write "AI-powered insights" |
| Write labels in sentence case (EN and EL) | Use ALL-CAPS eyebrow labels over every section |
| Test every screen in Greek | Truncate Greek labels or set the Greek copy smaller |
| Stay visibly separate from BoC: petrol and copper, our own mark | Use blue logos, BoC's wording, or anything that looks like a BoC screen |
| Use one radius family (0.5rem base, 14–22px for cards and the phone) | Mix sharp and pill shapes on one screen |

## 10. Recommendation

Go with **A · Ingot**. It is the most ownable mark: no other finance app uses it, it is Cypriot without being a
postcard, and it is literally money. It is a single solid shape, so it is the clearest of the three at 32px and
in the favicon, and it does not depend on the name, whatever it turns out to be. B is the best storyteller (it is
the product's chart), but on its own it reads close to a generic tick. C feels the most like a bank, and it is
the strongest fallback if the owner wants a heritage tone, but the arch is less distinctive at small sizes.

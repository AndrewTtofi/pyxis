# UI / UX audit

Done on 27 Nov 2026 in repeated passes: automated checks on every screen state at six widths
(320, 390, 768, 1024, 1440, 1920 px) in English and Greek, plus a visual review of screenshots.
The automated part is now permanent: `web/e2e/quality.spec.ts` runs axe (WCAG 2.1 AA) and an overflow
check on the landing page, the dashboard, the financing state with the table open, and every pitch slide.

## Method

- **States:** landing → connected with proposals → all approved (financing offer) → financed;
  plus expanded forecast table and message previews.
- **Automated per state × width × language:** page-level horizontal scroll; elements whose content
  spills out of their box; elements past the viewport edge; tap targets < 24 px; axe violations; console errors.
- **Visual:** headline wrapping, chart legibility, label collisions, Greek text length, hierarchy.

## Findings and fixes

| # | Pass | Finding | Fix |
| --- | --- | --- | --- |
| 1 | Visual | Pink band above zero across the whole chart: the SVG gradient used the padded axis domain, not the shape's bounding box | Split offsets computed from the data range (fill and stroke separately) |
| 2 | Visual | Odd y-axis ticks (€23k, €15k, €6k…) | "Nice" scale: 1/2/2.5/5 × 10ⁿ steps, always including 0 |
| 3 | Visual | Lowest-point label clipped at the right edge on mobile and colliding with the x-axis | Label placed left of the dot |
| 4 | Visual | After approving the plan, the sub-headline still said "Tameio has found ways…" | New copy: "Your plan cut the gap from €8,897. Bank of Cyprus can cover the rest." |
| 5 | Visual | Financing card repeated the loan terms twice | Terms only in the dedicated line |
| 6 | Visual | Greek money formatted two ways ("€2.000" from the API, "2.000 €" in the UI) and "6.9%" | Server-side Greek formatting matches `Intl` el-CY ("2.000 €", "6,9%") |
| 7 | Visual | VAT estimate jumped when a reminder was approved (receipts counted as new sales) | Receipts for already-issued invoices excluded from the VAT base |
| 8 | Visual | Audit rows read "You Granted access…" | Actor shown as a small label above the sentence |
| 9 | Visual | Smart Nicosia pills became multi-line blobs at 320 px | Rounded rectangles instead of pills |
| 10 | Product | Deck and docs promise "disconnect in one click", but there was no button | "Disconnect bank" in the Accounts section, with confirmation |
| 11 | Product | Presenters had no quick way to restart the demo | Footer "Reset demo" (demo data only), plus links to the deck and licence |
| 12 | axe | Activity list is scrollable but not keyboard-focusable (`scrollable-region-focusable`) | `tabIndex=0`, label, visible focus ring |
| 13 | axe | Forecast table scroll region not focusable | Same treatment |
| 14 | Auto | Text-link buttons ("Show as table", "Preview message", history) were 20 px tall | Min 32 px hit area, same look |
| 15 | Auto | Forecast table scrolled sideways at 320 px in Greek; "Ημερομηνία" overflowed its column | Fixed column widths, wrapping labels, smaller type on mobile, "Ημ/νία" |
| 16 | Copy | Middle-dot meta strings ("12 months · 6.9% APR · …") | Written as a sentence |
| 17 | Copy | Consent described as "read-only" although payments are part of the scope | "Reads balances and transactions, and can only send a payment after you approve it" (EN/EL) |
| 18 | Perf | Plan took ~3 s to appear: every agent simulation refitted the revenue model | Model fit cached; an agent run takes ~0.1 s |

**Result:** 0 automated issues across 4 states × 6 widths × 2 languages (and the expanded views),
and the e2e quality suite is green.

## Design decisions worth keeping

- One bold element: the headline sentence and the chart. Everything else stays quiet.
- Red only ever means "short of cash". Deadlines use carob; actions and positive money use verdigris.
- Every agent card states its effect in euros on the lowest point, so the owner can compare moves.
- Copy names things the way the owner would ("Chase Plátanos Café for €1,465"), never the system's terms.

## Known gaps (next passes)

- Dark mode is not implemented (the projector and daylight use cases favoured light).
- The chart's tooltip is mouse/touch only; keyboard users get the table view instead.
- Long Greek business names in the header truncate rather than wrap on very small screens.

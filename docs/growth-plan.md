# Growth plan: from "close the gap" to "grow out of it"

Why: the demo shows a February squeeze (VAT + quarterly flour order + late payers) on a healthy, seasonal
bakery. The bridge loan only papers over it. Judges should see the bank help Maria **grow**, with numbers
that show it pays for itself and why it is good for the bank too.

## The plan (business workspace, on the Financing page as a second section "Grow", and in the assistant)

Three levers, each with editable assumptions, each tied to a Bank of Cyprus or Jinius product:

| Lever | What | Product | Default assumption (editable) |
| --- | --- | --- | --- |
| New oven | Energy-efficient deck oven, €6,500 | BoC equipment loan, 48 months, 6.9% APR (indicative) | +8% sales on Fri/Sat and in December (peak days are capacity-bound), −€85/month electricity, no more oven-service bills (Kition Oven Services, €640/quarter in the scenario) |
| Sell on Jinius Marketplace | Office catering trays and Christmas boxes for offices and hotels | Jinius Marketplace shop, paid through Jinius/JCC | +€900/month from month 2 (her B2B customers already buy: office, school, hotel, café, mini market, nursery, deli) |
| Buy smarter | Same-quality cheaper suppliers through Jinius Tenders | Jinius Tenders | The yearly saving from `/offers/savings?workspace=business` (0 if that endpoint isn't there yet) |

The bridge (existing working-capital offer) stays exactly as it is and still closes the February gap.

## API (`api/app/growth/`, routes in a new router `app/routers/growth.py`, prefix `/financing/growth`)

- `GET /financing/growth?oven_uplift_pct=8&marketplace_month_cents=90000&include_oven=true&include_marketplace=true&include_suppliers=true`
  → 409 without a bank connection, like the other routes.
  ```jsonc
  {
    "baseline_month_cents": [ ... 12 values ... ],   // operating cash generated per month, next 12 months, from her own history × seasonality
    "months": ["2026-12", ...],
    "levers": [ { "id": "oven", "title", "title_el", "detail", "detail_el", "product", "product_el",
                  "investment_cents": 650000, "gain_year_cents": ..., "assumptions": {...}, "source": "estimate" } , ...],
    "loan": { "product": "BoC equipment loan", "product_el": "...", "amount_cents": 650000, "apr": 0.069, "term_months": 48,
              "monthly_cents": ..., "total_interest_cents": ... },
    "with_plan_month_cents": [ ... 12 values: baseline + gains − loan repayments ... ],
    "summary": {
      "gain_year_cents": ...,          // extra cash generated in year 1 by all included levers
      "repayments_year_cents": ...,
      "net_year_cents": ...,           // gain − repayments
      "coverage": 2.4,                 // gain / repayments (debt-service coverage), 1 decimal
      "payback_months": 19
    },
    "win_win": {
      "business": [ { "label", "label_el", "value_cents" } ],   // e.g. net extra cash year 1, no February shortfall, owns the oven
      "bank":     [ { "label", "label_el", "value_cents" } ]    // e.g. interest income over the term (bridge + equipment), new Jinius merchant, deposits retained
    },
    "headline": "...", "headline_el": "...",   // "The oven pays for itself: €X a year more after repayments."
    "disclaimer": "...", "disclaimer_el": "..." // estimates from her own data; indicative terms; lending decision by the bank
  }
  ```
  Baseline: average monthly net operating cash from the last 6 months of transactions, scaled by the
  scenario's seasonality (`SEASON` in `app/demo/scenario.py`; reuse, don't change it). Peak share for the oven
  uplift: the share of sales on Fri/Sat (from the weekday pattern) plus all of December.
- `POST /financing/growth/apply` body `{ "levers": ["oven","marketplace","suppliers"] }` → records an
  **application** (status `submitted`, "a Bank of Cyprus business banker will call within 2 working days"),
  writes `audit_log` (`actor=user`, `action=growth.apply`), stored in a single JSON-row state table (migration;
  the string "pyxis" must not appear in migrations), cleared by `/demo/reset`. It must **not** change the 90-day
  forecast, proposals or the bridge offer: `api/tests/test_forecast.py`, `web/e2e/demo.spec.ts` stay green.
- `GET /financing/growth/application` → the stored application or `null`.

Money is integer cents; all text EN + EL (natural Greek; Pyxis is feminine: "η Pyxis").

## UI (Financing page, `web/components/financing/`)

Below the existing bridge offer, a section "Grow out of it" / "Ανάπτυξη, όχι μόνο μπάλωμα":
headline with the yearly net figure; three lever toggles with their assumption inputs (slider for oven uplift,
amount for marketplace); a 12-month bar/line chart "cash generated per month: today vs with the plan"
(Recharts, `accessibilityLayer={false}`, with a table alternative, palette from the existing chart tokens);
a two-column "Win-win" panel (For Maria / For Bank of Cyprus); loan terms; disclaimer; button
"Apply for the growth plan" → inline confirm → POST apply → "Application sent" state.
The overview's financing card may link to it ("…and a plan to grow").

## Deviations (as built)

- **Extra sales count as cash only at the margin.** The oven uplift and the marketplace €900/month are
  *sales*; the plan converts them to cash at the business's own margin measured from its history (1 − supplier
  spend ÷ sales − card fees ÷ card sales, ≈71% in the demo). Electricity and service savings count in full.
- **Baseline seasonality** scales only the *sales* part of the average month by `SEASON` (costs stay fixed), and
  December carries the 13th salary (one month of payroll from the history).
- **Timing.** The oven is delivered and the equipment loan paid out on the 15th of month 1 (December uplift
  pro-rated); first repayment a month later, so year 1 has 11 repayments. The Kition service already booked for
  18 December is still paid; the next three (Mar, Jun, Sep) are saved. Marketplace and Tenders count from month 2.
- **Payback** is the oven's own: months until the *oven's* extra cash reaches €6,500 (other levers don't need the
  loan). Coverage is the plan's year-1 gain ÷ year-1 repayments, as specified.
- **No double counting:** with the oven included, any oven-service saving returned by `/offers/savings` is left
  out of the Tenders lever (reported as `excluded_oven_service_cents`). `/offers/savings` is called in-process
  through the ASGI app; if `app.routers.offers` is missing or the call fails, the lever is €0 with a note.
- The response also carries `repayments_month_cents`, `baseline` (how it was counted) and per-lever
  `month_cents`/`included`; `apply` accepts optional `oven_uplift_pct` / `marketplace_month_cents` so the
  application records what the owner saw. A second apply replaces the stored application (audited again).
- **On the overview (the demo's last beat).** After the bridge is applied, the dashboard shows a "Now grow" card
  (all three levers, one confirmed tap → `POST /financing/growth/apply`) and the hero chart gets a
  "Next 12 months" view from `GET /financing/growth/path` (`app/growth/path.py`): month-end balances as it is,
  with Pyxis's plan, and with the growth package, from the daily forecast up to its horizon and then month by
  month with this plan's baseline, bookings beyond the horizon (bridge repayments, what-ifs) and the package's
  net extra cash. The same response carries the "why the dip" facts and the win-win; each win-win item has an
  `id` so the overview can split Bank of Cyprus and Jinius.
- Win-win column headings are "For you" / "For Bank of Cyprus" (the UI addresses the owner directly) rather
  than "For Maria". The overview card does not link to the section (that component is outside this feature).

## Optional fourth lever: a second counter (city data)

"Second counter at a high-footfall spot" (`include_counter=true`, `counter_location=eleftheria-kiosk |
ochi-market-stall | agios-antonios-stall`). Off by default and listed in `optional_levers`, so the numbers above
never change unless the owner switches it on. Where and when each spot trades comes from Nicosia Municipality
open data; the rest are sample assumptions. The fit-out joins the oven's equipment loan (or gets its own with the
same terms); payback stays the oven's own when the oven is included. `apply` accepts `"counter"` in `levers` and
stores `counter_location`. Details and numbers: `docs/smart-nicosia.md`.

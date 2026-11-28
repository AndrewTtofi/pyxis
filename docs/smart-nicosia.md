# Smart Nicosia

Pyxis's entry for the **Best Smart Cities idea** prize (Nicosia Municipality). The city signal used to live
only inside the forecast. This feature makes it visible twice:

1. **For the shop** (`/city`, "Smart Nicosia"): what the city calendar does to Maria's sales on Onasagorou Street.
2. **For Nicosia Municipality** (same page, second section): an anonymised view of cash pressure by old-town
   street, so the Municipality can time roadworks, target support and promote events.

## Data (sample, clearly labelled)

| File | What | Used by |
| --- | --- | --- |
| `api/data/nicosia_footfall.json` | Footfall index per city event (100 = normal week) and sector elasticity | the forecast (`app/signals/smart_nicosia.py`) **and** `/city` |
| `api/data/nicosia_city.json` | Shop street, event metadata (kind, place, source, per-street footfall), notices (parking), the sample business cohort | `/city` only |

All of it is made up for the hackathon and every response says so (`sample: true`, `source_label:
"Nicosia Municipality (sample)"`). **Live version:** the Municipality's events calendar, roadworks and parking
notices and pedestrian counters, through Nicosia Municipality open data / data.gov.cy; the cohort comes from
Pyxis businesses that opt in to sharing aggregates.

Adding fields to `nicosia_city.json` never changes the forecast. Changing an event in `nicosia_footfall.json`
does (and `api/tests/test_forecast.py` would catch a broken demo story).

## API

Both routes need an active bank connection (409 otherwise, like the other business routes) and take
`?lang=en|el` (default `en`; anything else is 422). Money is integer cents (EUR).

### `GET /city/overview?lang=`

```jsonc
{
  "today": "2026-11-27", "horizon_end": "2027-02-24", "lang": "en",
  "sample": true, "source_label": "Nicosia Municipality (sample)", "source_note": "…",
  "shop": { "street": "Onasagorou Street", "area": "Old town, inside the Venetian walls", "sector": "bakery" },
  "signal_enabled": true,
  "weeks": [ // 13 seven-day buckets from today (the last is 6 days)
    { "start": "2026-12-04", "end": "2026-12-10", "footfall_index": 130,
      "expected_sales_cents": 690362, "normal_sales_cents": 600387, "effect_cents": 89975 }
  ],
  "events": [
    { "id": "xmas-market-2026", "kind": "market", "name": "Christmas market in Eleftheria Square",
      "place": "Eleftheria Square", "start": "2026-12-04", "end": "2026-12-24",
      "source": "Municipality events calendar (sample)", "in_forecast": true,
      "footfall_index": 130, "uplift": 0.18, "effect_cents": 324192 },
    { "id": "parking-tripoli-2027", "kind": "parking", "in_forecast": false,
      "footfall_index": null, "uplift": null, "effect_cents": null }
  ],
  "expected_sales_cents": 6434087, "normal_sales_cents": 6046835, "total_effect_cents": 387252,
  "suggestions": [ { "id": "city-up", "partner": "boc", "title": "…", "body": "…", "href": "/cashflow", "cta": "…" } ]
}
```

How the numbers are made, so they match the forecast exactly:

- `uplift` is the signal module's own value: `(footfall_index / 100 − 1) × sector elasticity` (bakery 0.6, so the
  Christmas market at 130 is +18%).
- **Expected sales** = the forecast's card settlements + cash deposits (with the owner's plan and what-ifs, as on
  `/forecast`). **Normal sales** = the same forecast run with the city uplift removed.
- An event's `effect_cents` = expected sales − the forecast run without that one event. Weekly sums are by
  the date money lands (card sales settle the next day; cash is banked on Mondays), so a sale on the last
  day of the horizon is outside it, the same as in the forecast.
- `kind`: `market | festival | sales | roadworks | parking`. Notices (`in_forecast: false`) have no measured
  footfall effect and never get a number.
- `suggestions`: 2–3, tied to the partners: stock up for the biggest positive event (Bank of Cyprus payments via
  the Payments agent → `/cashflow`), a Jinius Marketplace pre-order page (`/offers`), and for the biggest
  negative event, delivery / Jinius pick-up with Bank of Cyprus financing as the safety net (`/financing`).

### `GET /city/municipality?lang=`

```jsonc
{
  "today": "2026-11-27", "lang": "en", "sample": true, "source_label": "Nicosia Municipality (sample)",
  "cohort_note": "…", "k_min": 5, "businesses": 90, "streets_shown": 7, "groups_hidden": 1,
  "week_starts": ["2026-11-27", "…"],
  "streets": [ // ranked: worst week first
    { "id": "onasagorou", "name": "Onasagorou Street", "district": "Old town", "businesses": 14,
      "is_your_street": true, "worst_week": "2027-01-22", "worst_tight_pct": 28, "squeezed_weeks": 1,
      "weeks": [ { "start": "2027-01-22", "footfall_index": 88, "tight_pct": 28, "tight_count": 4, "level": "squeezed" } ] }
  ],
  "events": [ { "id": "roadworks-onasagorou-2027", "kind": "roadworks", "name": "…", "start": "…", "end": "…",
                "streets": 3, "businesses": 56, "street_ids": ["onasagorou", "faneromenis", "ledra"], "direction": "down" } ],
  "insights": [ { "id": "move-roadworks-onasagorou-2027", "text": "…" } ]
}
```

- `tight_pct` = share of a street's businesses expected to be below their cash buffer that week:
  street base rate + calendar pressure (January low season, the VAT due week, the 13th-salary week) − the
  street's footfall change × its sensitivity, clamped to 2–90%. `level`: `squeezed` ≥ 25%, `watch` ≥ 18%.
- **Privacy.** Only aggregates by street. **k-anonymity: a street with fewer than 5 businesses is not shown**, and
  no total or event count includes it, so it can't be worked out by subtraction (`groups_hidden` says how many
  were left out). No name, IBAN or figure of any single business is ever returned.
- `insights`: move roadworks away from squeezed weeks, the best event to promote, where to target support.

## Web

`/city` (`web/app/city/page.tsx`, `web/components/city/`, `web/lib/city-api.ts`, messages in
`web/lib/messages/pages/city.ts`): footfall chart with event markers (table alternative), event list with € effect,
suggestions, and "For Nicosia Municipality" (street × week heat table, event reach, insights).
Tests: `api/tests/test_city.py`, `web/e2e/city.spec.ts`, and `/city` in `web/e2e/pages.spec.ts`.

## Real Nicosia open data (2026-11-27)

data.gov.cy's CKAN API is gone (404), so Pyxis reads the feeds behind the datasets directly
(`api/app/signals/nicosia_open_data.py`). Everything is saved in `api/data/nicosia_open_data.json` with its
dataset page, feed URL, licence and fetch date; the demo always works from that snapshot. Set `CITY_LIVE=true`
to refresh from the feeds (4-second timeout, cached for an hour, falls back to the snapshot on any error).

| Dataset | Feed | Licence | Used for |
| --- | --- | --- | --- |
| Nicosia Municipality commercial streets, car parks, markets, squares ([data.gov.cy publisher 74](https://www.data.gov.cy/el/search?f%5B0%5D=publisher%3A74)) | `nicosia.org.cy/rss/general/?path=/discover/{shopping,parking,markets,squares}/` | CC BY 4.0 | car parks near works and in parking pricing; the second-counter spots |
| Nicosia Municipality events | `https://www.nicosia.org.cy/el-GR/rss/events/` (14 real events, 26 Nov–10 Dec) | CC BY 4.0 | "Live from Nicosia open data" panel; events near car parks in parking pricing |
| Waze alerts, DATEX II ([NAP](https://traffic4cyprus.org.cy/dataset/waze_alerts)) | `https://fixcyprus.cy/gnosis/open/api/nap/datasets/waze_alerts/` (34 road closures in Nicosia) | CC BY 4.0 | closures near the shop and near planned works; parking pricing |
| Met Department 5-day point forecast, Lefkosia ([dataset](https://www.data.gov.cy/el/dataset/trehoyses-problepseis-kairoy-point-values)) | `https://dom.org.cy/WRF4/00Z/02/Point_Values/Point_Values_LEFKOSIA.txt` | CC BY 4.0 | weather risk note |
| nextbike Nicosia stations ([NAP](https://traffic4cyprus.org.cy/dataset/nextbike)) | `https://api.nextbike.net/maps/nextbike-live.json?city=206` | CC BY 4.0 (NAP copy) | household bus/bike nudge |
| Bus stops ([motionbuscard open data](https://www.motionbuscard.org.cy/opendata)) | `stops.csv` (kept: stops within 1.5 km of the demo home and the bakery) | CC BY 4.0 | household bus nudge |

Not used: the live parking-availability feed (frozen since 5 Dec 2022) and the events feed listed on
data.gov.cy (empty). Still samples, clearly labelled: the footfall indexes and events inside the forecast
(`nicosia_footfall.json`), the business cohort, the works programme, tariffs and fee amounts.

## What you owe the city (`GET /city/fees`, `POST /city/fees/{id}/pay`)

Nicosia Municipality's yearly charges for a business are the refuse collection fee, the business operating
licence and the professional (trade) fee; in 2025 the deadline was extended to 30 December 2025 (Sigmalive).
**Immovable property tax:** the state tax was abolished from 2017, but municipalities still levy their own
(Nicosia 2025: 0.035% of estimated value, due 30 April, +10% late; Cyprus Mail, March 2025). It is billed to the
owner; Maria rents the shop and her home, so the page says she doesn't owe it. Households pay the refuse fee.
Amounts (€840 for the bakery, €185 at home) are **estimates**; due dates are indicative until the 2027 bill.

- `?payer=business|household&lang=`; 409 without a connection. Items carry `estimate`, `due`, `status`
  (`due | scheduled | link`) and `in_forecast: false`; `facts` cite the sources.
- `POST /city/fees/{id}/pay {method: "boc" | "jcc"}` after the owner's approval tap: `boc` sends a Bank of Cyprus
  B2B payment scheduled for the due date (`submit_bulk_payment`, execution date = due date); `jcc` opens the
  Municipality's real JCCsmart biller page. Both write `audit_log` (`city.fee.pay`); payment status is read back
  from the audit log, so a demo reset clears it.
- **Why the fees are not in the forecast:** the 2027 bills fall due on 30 September 2027, after the 90-day horizon
  (the 2026 bills are settled in the demo story). So the forecast, `test_forecast.py` and the demo numbers are
  unchanged. Pyxis would add a city bill to the forecast once it falls inside the window.
- Assistant: "What do I owe the municipality?" / "Τι χρωστάω στον δήμο;" (intent `city_fees`, both workspaces)
  answers with the amount and due date and offers the scheduled payment as a confirm-first action.

## Roadworks policy simulator (`GET /city/roadworks`, `POST /city/roadworks/bridge`)

`?works_id=&shift_weeks=0..16&lang=` (works can be postponed, not brought forward). For each visible street the
works touch, the same street model as the Municipality view runs week by week with and without the works:

- **below buffer** = businesses below their cash buffer in the worst week of the works; **pushed below** = of
  those, only because of the works;
- **sales at risk** = businesses × typical weekly takings (sample) × footfall drop × seasonality (`SEASON`);
- **bridge needed** = businesses below buffer × their lost takings, rounded up to €500.

Demo numbers (Onasagorou resurfacing, planned 18–31 Jan): 13 businesses below buffer, €30,552 of sales at risk,
€10,500 bridge. Moved +4 weeks (15–28 Feb, the least harmful): 8 and €7,000; +6 weeks (1–14 Mar): 8, €34,460, €7,000.
k = 5: Arsinois Street (4 businesses) is never shown or counted. The response also lists the three nearest real
municipal car parks and the real Waze closures near the works. `shop_offer`: a Bank of Cyprus roadworks bridge for
the shop sized to what the works take off its forecast sales (€563 → €1,000 over 6 months). The `POST` is
proposal-only (shop request, or the Municipality proposing the bridge to the affected street), audited
(`city.roadworks_bridge.request|propose`), and changes no forecast, proposal or offer.

## Also on `/city`

- **Live from Nicosia open data** (`GET /city/live`): the next real events and today's Waze closures near the shop.
  Context only; the forecast keeps the sample events.
- **Weather risk** (`GET /city/weather`): the Met forecast's rain per day × a sample sensitivity (−6% light, −15%
  heavy, ×1.5 on market days) on that day's expected takings. `in_forecast: false`: a separate note, never in the
  base forecast. Assistant intent `city_weather` ("Will the weather hit my sales?" / "Θα βρέξει;").
- **Parking pricing** (`GET /city/parking-pricing`, the published sub-theme "automated parking pricing based on
  traffic data"): for each real municipal car park within 700 m of a visible old-town street, a price per week
  = base €1.00/h + €0.20 per 8 points of demand index (street footfall from the city calendar, +5 per real event
  nearby, +3 per Waze closure nearby this week), clamped to €0.50–€2.00. Settings in `nicosia_parking_pricing.json`
  (sample tariffs).
- **Economic pulse of Nicosia** (`GET /city/pulse.pdf`): a weekly anonymised PDF (k ≥ 5) with street pressure, event
  reach, insights, roadworks planned vs best dates and this week's parking prices (`app/reports_pdf/pulse.py`,
  reusing the business report's fonts and tables). Audited (`city.pulse.export`).
- **Bus and bike nudge** (`GET /city/mobility`, shown on `/personal/save`): from the household's own fuel and parking
  spending, leaving the car 2 of 6 days a week, minus fares at an assumed €1.50 a trip; with the real nearest bus
  stops and nextbike station. Home location (Strovolos) and fare are samples.

## Smart Nicosia everywhere (inside the business and for residents)

The city is not only a page: it shows up where people already look (`app/signals/city_life.py`, sample settings,
tariffs, route and shops in `api/data/nicosia_city_life.json`; web: `web/components/city/city-prep.tsx`,
`web/components/city/resident.tsx`, messages in `web/lib/messages/pages/city-life.ts`).

**Business** (`GET /city/prep?lang=`, 409 without a connection, read only, never changes the forecast). The city
events already in the forecast become:

- **Home**: one line under the greeting, e.g. "Nicosia: Christmas market in Eleftheria Square, 4–24 December.
  Expect about 18% more customers: order 20% more flour and butter, add one shift on Saturdays." → `/city`.
- **Cash flow**: a faint band on the chart over each event's dates (green busier, carob quieter), the event in the
  tooltip, and a note under the chart naming the next two events (`forecast.signals`, no extra call).
- **Inventory**: "Get ready for the city's busy days" (stock change = uplift rounded to the nearest 5%, plus the
  roadworks delivery window). **Staff**: one extra shift when the uplift is ≥ 10% (on Saturdays, or on the days
  of a short event).

**Resident** (`GET /city/resident?lang=`, needs the personal connection). Cards, each one sentence:
the household refuse fee (schedule it with Bank of Cyprus: the existing `POST /city/fees/{id}/pay`), street
parking from the household's own spending vs Tripoli Bastion at half the price (sample tariffs), real Waze
closures and planned works on the usual drive (sample route Strovolos → old town), this weekend's events from the
Municipality's real feed (free first; prices are samples), the bus/bike saving (`/city/mobility`), and a local
Nicosia shop on Jinius. `POST /city/resident/local/{shop_id}/order` (after "Do this now?") sends the order
(mocked: the marketplace has no order API) and writes `audit_log` (`city.local.order`); 409 when already ordered.

Web: the personal home has a **Your city** tab; `/personal/city` (nav: "Your city") has For you · This weekend ·
Your drive · Local shops · What you owe. A personal-only user who opens `/city` lands on `/personal/city`.
Tests: `api/tests/test_city_life.py`, `web/e2e/city-life.spec.ts`, `/personal/city` in `web/e2e/pages.spec.ts`.

## Location in the growth plan (optional fourth lever)

`GET /financing/growth?include_counter=true&counter_location=` adds "Second counter at a high-footfall spot"
(`app/growth/counter.py`, `api/data/nicosia_locations.json`): Eleftheria Square kiosk (weekends), the OXI
open-air market (Wednesdays) or the Agios Antonios Municipal Market (Mon–Sat). Place and trading days come from
the Municipality's open data; footfall on event days uses the city footfall index; passers-by, capture rate,
ticket, pitch fee, staffing and fit-out are samples. Extra sales count at the margin, after pitch fee and staffing,
from month 2. The fit-out goes on the same BoC equipment loan as the oven (or its own loan with the same terms).
**Off by default** (it appears in `optional_levers`), so the demo stays at +€19,087, 12.2×, 9 months; with the
Eleftheria kiosk: +€5,583 cash in year 1, net +€23,486, coverage 9.1×, the oven's payback still 9 months.

Tests: `api/tests/test_city_fees.py`, `test_city_roadworks.py`, `test_city_counter.py`, `test_city_extras.py`;
`web/e2e/city.spec.ts`, `web/e2e/growth.spec.ts`.

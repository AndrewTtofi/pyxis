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

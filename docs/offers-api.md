# Offers, cost cuts and account type

Two features, one contract. Money is integer cents (EUR). Every user-facing string has `_el` twin fields or
is returned in the requested `lang`.

## 1. Offers: compare prices, find cheaper suppliers of the same quality

### Where prices come from (be honest about it)

There is no public live price API for wholesale goods in Cyprus (checked 2026-11-27). e-kalathi (Ministry of
Energy, Commerce and Industry) publishes supermarket prices but has no API; the Jinius marketplace (Bank of
Cyprus) has no public supplier API yet. So:

- `api/app/integrations/offers/base.py`: `OffersProvider` protocol with
  `search(query: str, category: str | None, workspace: str) -> list[Offer]` and `catalogue() -> list[Offer]`.
- `JiniusMarketplaceOffers`: stub with the same shape (returns `[]` and logs), wired the same way as
  `JiniusApiClient`. This is the real connection once the organisers share the Jinius API.
- `DemoCatalogueOffers` (used when `MOCK_MODE=true`, the default): a JSON catalogue in
  `api/data/offers_catalogue.json`. **Supplier names are fictional** (never a real Cypriot company with an
  invented price). Each supplier has `"source": "demo"`. The UI always shows a "Demo catalogue" label.
- Factory in `app/integrations/factory.py` like the bank/Jinius ones.

Catalogue content (≈ 60–80 offers): bakery ingredients matching the scenario's suppliers (flour type 55 and
semolina in 25 kg sacks, sugar, butter 82%, eggs, yeast, sesame), packaging (cake boxes, paper bags),
services (oven deck service, card terminal fees), equipment (deck/convection ovens €2,000–6,500, mixers),
and personal items (laptops, phones, mobile plans, home/car insurance, a groceries basket, electricity-free).
Each offer:

```jsonc
{
  "id": "flour-t55-25kg-kyrenia",           // stable
  "supplier": "Akamas Mills",                // fictional
  "supplier_city": "Paphos",
  "category": "flour",                       // flour|semolina|sugar|butter|eggs|yeast|packaging|oven|mixer|card_fees|oven_service|laptop|phone|mobile_plan|insurance_home|insurance_car|groceries
  "product": "Wheat flour type 55, 25 kg", "product_el": "Αλεύρι τύπου 55, 25 κιλά",
  "unit": "sack", "unit_el": "σακί",
  "unit_price_cents": 1890,
  "quality": { "grade": "T55", "protein_pct": 11.5, "certs": ["ISO 22000"], "origin": "CY" },
  "delivery_days": 2, "min_order_units": 10, "rating": 4.6,
  "workspace": "business" | "personal" | "both",
  "source": "demo" | "jinius"
}
```

### Same quality

`same_quality(current, candidate)`: same `category`, same `quality.grade` (when present), candidate
certifications ⊇ current certifications, numeric specs within 5% (e.g. protein, fat), rating ≥ current − 0.3.
Return `{ "same_quality": bool, "reasons": [...], "reasons_el": [...] }` (e.g. "Same grade T55",
"Also ISO 22000", "Protein 11.4% vs 11.5%").

### What Maria buys today

Map the scenario's supplier bills to "current offers": add `current` entries to the catalogue for
Pentadaktylos Flour Mills Ltd (flour T55, semolina, sugar), Troodos Dairy Co-op (butter, eggs), Lemesos
Packaging Ltd (boxes), Kition Oven Services (oven service) with the price/volume that reproduces the bills
(e.g. bi-weekly flour €1,920 = N sacks × price). Do not change `scenario.py` numbers or the forecast.

### Endpoints (`app/routers/offers.py`, prefix `/offers`, 409 without a bank connection like the others)

- `GET /offers/search?q=oven&workspace=business&max_cents=&lang=` →
  `{ "query", "category", "results": [ Offer + { "total_cents", "same_quality": null, "best": bool } ],
  "source_note", "source_note_el" }`, sorted by price; `best` on the cheapest acceptable one. Query
  understanding: EN + EL keywords ("φούρνος", "αλεύρι", "λάπτοπ", "ασφάλεια αυτοκινήτου"…).
- `GET /offers/savings?workspace=business|personal` → cost-cut opportunities:
  ```jsonc
  { "total_year_cents": 312000, "items": [ {
      "id": "sw-flour-t55", "category": "flour",
      "current": Offer, "candidate": Offer, "same_quality": true, "reasons": [], "reasons_el": [],
      "units_per_year": 520, "saving_year_cents": 98800, "saving_pct": 8.4,
      "status": "open" | "switched" | "dismissed",
      "title": "Switch flour T55 to Akamas Mills", "title_el": "…" } ] }
  ```
  Business: from the supplier bills/history. Personal: from personal recurring costs (mobile plan,
  insurance, groceries basket; read from the personal state). Only `same_quality == true` candidates that save
  ≥ 3%.
- `POST /offers/savings/{id}/switch` → marks it `switched`, writes `audit_log` (`actor=user`,
  `action=offers.switch`, details: supplier from/to, saving). It is a **request to the new supplier**
  ("we've asked Akamas Mills for a quote at €18.90/sack"), not a payment. Does not change the 90-day forecast
  (keeps `test_forecast.py` and the demo numbers intact); show savings as yearly figures only.
- `POST /offers/savings/{id}/dismiss` → `dismissed`, audited.
- State: one JSON row like `PersonalState` (`OffersState`, Alembic migration, never the string "pyxis" in a
  migration), cleared by `/demo/reset`.

### Agent

A **Procurement agent** (`app/agents/procurement.py`) visible on the Agents page list (watches / never does:
"never orders or pays; asks for a quote only after you approve"). It does **not** add proposals to
`/agents/run` or the dashboard plan (that would change the demo numbers). Its output is `/offers/savings`.

### Assistant

New intents (EN + EL), business and personal:
- "find cheaper flour" / "βρες φθηνότερο αλεύρι" / "where can I cut costs" / "πού μπορώ να μειώσω κόστη" →
  savings list card + "Ask for a quote" call actions (`POST /offers/savings/{id}/switch`, confirm) +
  nav `/offers` (business) or `/personal/offers` (personal).
- "best price for an oven" / "πού θα βρω φθηνότερο φούρνο" / "compare laptops" → list card of top 3 offers +
  nav.
- When answering "can I afford X" for a known category, add a one-line hint with the cheapest comparable
  offer if it is cheaper than X ("Akamas Ovens has a comparable deck oven for €2,450").
- Claude engine: add `offers_search` and `cost_savings` tools.

## 2. Account type: business only, personal only, or both

- `BusinessProfile` gets `account_type: "business" | "personal" | "both"` (default `"both"` for the demo),
  migration, exposed in `GET/PUT /profile` (`ProfileIn/Out.account_type`).
- `GET /assistant/suggestions` and `POST /assistant/chat` coerce `workspace` to the allowed one
  (personal-only → personal) and never suggest the other side. "Switch to business" when business is not
  enabled → honest answer ("You only have a personal account here; you can add a business in Settings").
- Frontend:
  - Connect screen (first run, before/at Connect Bank of Cyprus): "What do you want to manage?" three choices
    (My business / My personal money / Both). Saves `account_type`.
  - App shell: show the Business ⇄ Personal switch only for `both`; show only that side's nav otherwise;
    `/` for personal-only redirects to `/personal`; business pages for a personal-only user show a short "Add
    your business in Settings" empty state (and the reverse for business-only).
  - Settings: a section to change it.
  - The demo default stays `both`, so `demo.spec.ts` and `pages.spec.ts` keep passing unchanged.

## Deviations / clarifications (backend, as built)

1. **Jinius Tenders.** A switch is a quote request sent through Jinius Tenders. `POST /offers/savings/{id}/switch`
   returns the saving item with `status: "switched"` plus `message` / `message_el`
   ("Quote request sent to Akamas Mills through Jinius Tenders, at €22.40/sack." /
   "Το αίτημα προσφοράς στάλθηκε στην Akamas Mills μέσω Jinius Tenders, στα 22,40 €/σακί."). The audit entry
   (`actor=user`, `action=offers.switch`) has `details.channel = "jinius_tenders"`, `from_supplier`, `to_supplier`,
   `from_unit_price_cents`, `to_unit_price_cents`, `saving_year_cents`, `category`. Dismiss is `action=offers.dismiss`
   (no channel) and also returns `message` / `message_el`. A second decision on the same item is `409`; an unknown id
   is `404`. In mock mode nothing is sent anywhere.
2. **Marketplace flag.** Every `Offer` has `marketplace: "jinius" | null`; it is `"jinius"` on all business offers
   (`source` stays `"demo"` in mock mode). `source_note` says the catalogue is fictional suppliers presented as the
   Jinius marketplace.
3. **Current purchases live in the same file, apart from the market.** `api/data/offers_catalogue.json` has
   `offers` (63 market offers, all fictional) and `current` (11 "what you buy today" entries with `units_per_year`,
   `label`/`label_el`, `basis`/`basis_el`). Search and `catalogue()` never return current entries. Business:
   flour T55 about 52 sacks × €24.00 = the €1,260 bi-weekly bill; the €8,400 quarterly bulk order = 75 flour + 120 semolina
   × €27.50 + 150 sugar × €22.00; dairy ≈ €485/week = 30 kg butter × €9.00 + 50 trays eggs × €4.30; boxes
   10 × €35.00/month; oven service €640 × 4/year.
   Personal: the mobile plan (Epic, price from the personal statement) and the weekly groceries basket (average of
   the last 3 full months, supplier = the top supermarkets on the statement) are read from the personal data;
   home and car insurance are not in the personal scenario, so they are fixed `current` entries with a fictional
   insurer (Kerynia Shield Insurance).
4. **Extra fields.** Saving items also carry `label`, `label_el`, `basis`, `basis_el`. `GET /offers/savings` also
   returns `workspace`, `open_year_cents`, `switched_year_cents`, `source_note`, `source_note_el`.
   `total_year_cents` = every item not dismissed (open + switched).
5. **Search details.** `workspace` is optional (omitted = both sides). `max_cents` filters on `unit_price_cents`.
   `total_cents` = `unit_price_cents × min_order_units`. `best` = the cheapest offer rated ≥ 4.0 (so a cheaper but
   poorly rated one is not "best"). Without a recognised category the query is matched as free text over product,
   Greek product and supplier. `lang` is accepted but not needed (all text has `_el` twins). Extra category `sesame`.
6. **Same quality.** When the current offer has a numeric spec the candidate does not state, it is not the same
   quality. Reasons list both the matches and the misses (e.g. "No ISO 22000", "Protein 10.2% vs 11.5%: too
   different", "Rated 3.9 vs 4.5: lower").
7. **Procurement agent.** Added to `orchestrator.AGENTS`, so `GET /agents/summary` lists `procurement` (always zero
   counts) and `/agents/history?agent=procurement` is accepted. `/agents/run` never asks it for proposals. Suggested UI
   copy (the Agents page reads `plan.agent.*` / `agents.role|watches|can|never.*` keys from the web messages):
   role "Finds cheaper suppliers of the same quality" / "Βρίσκει φθηνότερους προμηθευτές ίδιας ποιότητας";
   watches "Supplier bills and recurring costs against marketplace offers" / "Λογαριασμούς προμηθευτών και σταθερά
   έξοδα σε σύγκριση με τις προσφορές της αγοράς"; never "Never orders or pays; asks for a quote only after you
   approve" / "Δεν παραγγέλνει και δεν πληρώνει ποτέ· ζητά προσφορά μόνο αφού εγκρίνετε" (also in
   `app/agents/procurement.py`).
8. **Assistant.** New intents `offers_savings` and `offers_search` (both sides). "Cheaper" + something bought today
   (flour, semolina, sugar, butter, eggs, boxes, oven service; mobile plan, groceries, car/home insurance) is a cost
   cut for that item; "best price / compare / where can I buy / πού θα βρω" or anything not bought today is a search.
   "Where can I cut costs?" now answers with supplier cost cuts on both sides ("How can I save money?" still gives
   the personal savings suggestions). Call action: "Request a quote via Jinius: <supplier>" / "Αίτημα προσφοράς μέσω
   Jinius: <supplier>" → `POST /offers/savings/{id}/switch` (`confirm: true`), plus nav `/offers` or `/personal/offers`.
   The afford hint (business and personal) covers ovens, mixers, laptops and phones: the cheapest offer rated ≥ 4.0
   that costs less than asked, plus a "Compare offers" nav action.
9. **Account type in the assistant.** `/assistant/chat` and `/assistant/suggestions` coerce `workspace` to the only
   side a `business` / `personal` account has. Questions about the missing side (its intents, or "switch to …") get
   "You only have a personal account here; you can add a business in Settings." (or the business-only twin) with a
   nav action to `/settings`. The Claude engine only gets the tools for the side(s) the user has.
   `PUT /profile` without `account_type` resets it to `"both"` (it is a full replace, like every other field).

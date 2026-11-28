# Personal finance API (`/personal`)

Pyxis is also a personal finance app: the same Bank of Cyprus connection shows the owner's
personal accounts next to the business. The demo person is **Maria Georgiou**, owner of Maria's
Bakery. Her data is deterministic, pinned to `DEMO_TODAY` (2026-11-27), and lives in
`api/app/personal/scenario.py`.

Money is integer cents in EUR. Every text a user reads comes in English and Greek (`*_el`).
Every action is a suggestion the user approves; approving writes an `audit_log` entry
(`actor` = `savings_agent` / `invest_agent`, then `user` for the decision). `POST /demo/reset`
also resets personal state. All endpoints answer `409` when no bank is connected (same rule as
the business pages).

Suggestions are guidance, not regulated investment advice; the invest response carries a disclaimer.

## `GET /personal/overview`

```jsonc
{
  "person": { "name": "Maria Georgiou", "first_name": "Maria" },
  "as_of": "2026-11-27",
  "net_worth_cents": 0,              // sum of accounts (card balance is negative)
  "accounts": [
    { "id": "cur", "kind": "current", "name": "Current account", "name_el": "Τρεχούμενος",
      "iban_masked": "CY•• •••• 4821", "balance_cents": 0 }
    // kinds: current | savings | card | investment
  ],
  "month": { "label": "2026-11", "income_cents": 0, "spent_cents": 0, "saved_cents": 0,
             "savings_rate_pct": 0, "days_left": 3 },
  "categories": [   // this month, biggest first; budget_cents 0 = no budget set
    { "key": "groceries", "label": "Groceries", "label_el": "Σούπερ μάρκετ",
      "spent_cents": 0, "budget_cents": 0, "last_month_cents": 0 }
  ],
  "history": [ { "month": "2026-06", "income_cents": 0, "spent_cents": 0 } ],   // last 6 months
  "upcoming": [ { "date": "2026-12-01", "label": "Rent", "label_el": "Ενοίκιο", "amount_cents": -85000 } ],
  "insights": [     // top 3 suggestions from /personal/savings, status "proposed"
    { "id": "sub-netflix-dup", "title": "...", "title_el": "...", "yearly_saving_cents": 0, "href": "/personal/save" }
  ]
}
```

## `GET /personal/transactions?limit=50&category=groceries`

`[{ "id": "t1", "date": "2026-11-26", "merchant": "Alphamega", "category": "groceries", "amount_cents": -4280 }]`
newest first. Income is positive. Categories: `income`, `housing`, `groceries`, `eating_out`,
`transport`, `bills`, `subscriptions`, `health`, `shopping`, `leisure`, `transfers` (money moved
to savings/investments or the card repayment; not counted as spending). `limit` 1–500;
an unknown `category` is `422`.

## `GET /personal/savings`

```jsonc
{
  "emergency_fund": { "target_cents": 0, "current_cents": 0, "months_covered": 2.1, "target_months": 6 },
  "goals": [
    { "id": 1, "name": "Summer in Crete", "target_cents": 0, "saved_cents": 0,
      "target_date": "2027-07-01", "monthly_needed_cents": 0, "on_track": true }
  ],
  "subscriptions": [
    { "merchant": "Netflix", "monthly_cents": 1599, "last_used_days_ago": 41, "flag": "unused" }  // flag: unused | duplicate | price_rise | null
  ],
  "suggestions": [
    { "id": "sub-netflix-dup", "kind": "cancel_subscription",   // cancel_subscription | move_idle_cash | round_up | budget | switch_plan
      "title": "...", "title_el": "...", "body": "...", "body_el": "...",
      "yearly_saving_cents": 0, "action_label": "Cancel it", "action_label_el": "...",
      "status": "proposed" }  // proposed | approved | dismissed
  ],
  "round_up": { "enabled": false, "monthly_estimate_cents": 0 }
}
```

Suggestions are listed open first (biggest `yearly_saving_cents` first), then decided ones.
Demo ids: `sub-netflix-dup`, `sub-gym-unused`, `sub-disney-plan` (switch_plan), `move-idle-cash`,
`round-up`, `budget-eating-out`.

- `POST /personal/suggestions/{id}/approve` → the updated suggestion. Effects: `move_idle_cash`
  moves money current → savings; `round_up` enables round-ups; `cancel_subscription` removes the
  subscription from future spending; `budget` sets the category budget; `switch_plan` changes the
  subscription's monthly price. `404` unknown id, `409` already decided, `400` not enough cash.
- `POST /personal/suggestions/{id}/dismiss` → the updated suggestion (`404`/`409` as above).
- `POST /personal/goals` `{ "name": str (1–60), "target_cents": int (1,000–100,000,000),
  "target_date": date (after today) }` → goal (201). `422` on bad input; max 20 goals (`409`).
- `POST /personal/goals/{id}/contribute` `{ "amount_cents": int (> 0) }` → goal; moves money
  current → savings. `400` if the current account can't cover it, `404` unknown goal.
- `DELETE /personal/goals/{id}` → `{ "ok": true }`. The goal's saved money stays in savings.

### Big goals: a home or a car (`app/routers/big_goals.py`, `app/personal/big_goals.py`)

- `GET /personal/goals/templates` → `{ big: [home, car templates with an example plan from this
  household's numbers], simple: [...], rules_en, rules_el, capacity_cents, start_cents }`.
  `capacity_cents` is what the household usually keeps a month after its other goals;
  `start_cents` is idle cash in the current account that could be a head start. Read only.
- `GET /personal/goals/big` → `{ goals: [goal + readiness], today, ...templates }`.
- `POST /personal/goals/big` `{ "template": "home" | "car", "price_cents" (€1,000–€5m),
  "place"?: str, "monthly_cents"?: int, "start_cents"?: int }` → the big goal with its readiness
  (201). The deposit target and the monthly saving come from the template and capacity. A
  `start_cents` head start moves money current → savings now (opt-in). Audited
  (`personal.goal.created`); a guided plan is created ([guided-plans.md](guided-plans.md)).
- `GET /personal/goals/{id}/readiness` → readiness for a Bank of Cyprus mortgage or car-loan
  pre-approval: score, grade, `ready`, a sentence (EN/EL) and what to improve. `404` if not a big goal.
- `POST /personal/goals/{id}/check` → "Check now": the same readiness worked out again from
  today's numbers, audited (`personal.goal.readiness_checked`).

The standing order and the pre-approval reuse `POST /personal/goals/{id}/standing-order` and the
loans flow (`POST /loans/quote` + `/loans/applications`, [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md)).
Pre-approval is indicative; nothing is signed.

## Household bills (B2)

- `GET /personal/bills` → electricity, phone and broadband bills due in the next 30 days.
- `POST /personal/bills/{id}/pay` → pays the bill with Bank of Cyprus on its due date (biller code
  and bill number). **Moves money**: a funds check runs first, one payment at a time (a double tap
  waits, then sees "already paid"), audited.

Emergency fund: `target_cents` = 6 × essential monthly costs (average rent, bills, groceries,
transport and health over the last 3 full months); `current_cents` = savings balance not
earmarked for a goal.

## `GET /personal/invest`

```jsonc
{
  "investable_cents": 0,     // current account minus the next 30 days of bills and spending,
                             // minus what tops the emergency fund up to 3 months (rounded down to €100)
  "investable_breakdown": { "current_cents": 0, "next_30_days_cents": 0, "emergency_topup_cents": 0 },
  "profile": { "risk": "balanced", "horizon_years": 10, "monthly_cents": 20000 },  // risk: cautious | balanced | growth
  "allocation": [ { "key": "bonds", "label": "Bonds", "label_el": "Ομόλογα", "pct": 40 } ],
  "expected_return_pct": 4.6,
  "projection": [ { "year": 0, "cash_cents": 0, "invested_cents": 0 } ],  // year 0..horizon, monthly saving, cash at 0.5%
  "products": [
    { "id": "boc-fd-12", "name": "12-month fixed deposit", "name_el": "...", "provider": "Bank of Cyprus",
      "kind": "deposit", "risk": 1, "expected_return_pct": 2.5, "min_cents": 100000,
      "liquidity": "12 months", "liquidity_el": "12 μήνες", "description": "...", "description_el": "...",
      "fits": true }  // fits the chosen risk profile
  ],
  "holdings": [ { "product_id": "boc-fd-12", "amount_cents": 0, "since": "2026-11-27" } ],
  "disclaimer": "...", "disclaimer_el": "..."
}
```

- `PUT /personal/invest/profile` `{ "risk", "horizon_years" (1–40), "monthly_cents" (0–1,000,000) }` → the invest response.
- `POST /personal/invest/orders` `{ "product_id": str, "amount_cents": int }` → the invest response.
  Checks `min_cents` (`422`) and that the current account can pay (`400`); unknown product `404`;
  amount ≤ 100,000,000. Moves money into an investment holding (same product: amounts merge);
  an `investment` account then appears in the overview. Audited.

Allocations: cautious 30/50/20, balanced 10/40/50, growth 5/15/80 (deposits/bonds/equities);
`expected_return_pct` is the allocation-weighted illustrative return (2.0 / 3.2 / 6.5%).
`fits`: product risk 1–2 for cautious, 2–4 balanced, 3–5 growth; horizons under 3 years fit only
risk 1–2. The projection starts from `investable_cents` plus current holdings.

## The path to a goal (`/personal/goals/{id}/path`)

Any goal (a simple one from `POST /personal/goals`, or a home/car big goal) gets a step-by-step
path with Bank of Cyprus and Jinius (`app/personal/goal_path.py`, `app/routers/goal_path.py`; UI at
`/personal/goals/path?goal=<id>`).

`GET /personal/goals/{id}/path` → `left_cents`, `monthly_needed_cents`, `planned_cents` (the
standing order, or the plan), `capacity_cents` (what the household usually keeps after its other
goals), `affordable` / `affordable_with_path` with a sentence, `reach.without` / `reach.with` (the
month it's reached with the planned saving only / plus the money step 2 frees up),
`months_sooner`, `done` / `total` (required steps) and `steps`:

| # | id | Who | What | Button | Done when |
| --- | --- | --- | --- | --- | --- |
| 1 | `save` | Bank of Cyprus | Savings pocket + monthly standing order | POST `/personal/goals/{id}/standing-order` | the goal has a standing order |
| 2 | `free_up` | Pyxis + Jinius | Monthly cuts (subscriptions, budgets, round-ups) and Jinius cheaper deals | POST `/personal/goals/{id}/path/free-up` | nothing (≥ €10) left to free up |
| 3 | `jinius` | Jinius | Buy it / furnish the home on Jinius Marketplace in instalments; a car: cheaper insurance via Jinius | the marketplace flow / POST `/offers/savings/{id}/switch` | an order in that category / the quote request |
| 4 | `boc` | Bank of Cyprus | Mortgage or car-loan pre-approval (big goals); optional personal loan (simple goals), indicative | the loans flow (`/personal/loans?...&goal={id}`) | the bank decided (big) / an application exists |

Steps have `status` `done | next | todo`, `optional`, `brings` (what the partner brings, EN/EL)
and at most one `action` (`post` with a confirm sentence, `link`, or `jinius`).

`POST /personal/goals/{id}/path/free-up` `{ "suggestion_ids"?: [], "offer_ids"?: [] }` (both left
out = every open cut) approves the suggestions and asks Jinius for prices through their own audited
endpoints, then sets up a second Bank of Cyprus standing order for the money freed up (stored on the
goal as `path.extra_orders`; big-goal readiness counts it), audited as
`personal.goal_path.free_up_proposed` (savings_agent) and `personal.goal_path.freed_up` (user).
`409` when nothing is left to free up or the goal is reached. Money freed up goes to one goal only.

## `GET /personal/picks?limit=24` — picked for you on the Jinius Marketplace

Interests from what the person already pays for (`app/personal/interests.py`): a running
subscription that matches (a gym, Spotify, Netflix) counts straight away; otherwise at least 3
matching payments in the last 90 days (cafés, petrol stations, supermarkets, a vet, a school, a
bike shop). A cancelled subscription stops counting. Interests, most useful first: `fitness`,
`coffee`, `car`, `cooking`, `music`, `movies`, `kids`, `pets`, `cycling`. The demo person has the
first six. The listings are the mock Jinius Marketplace catalogue (`api/data/jinius_marketplace.json`).

```jsonc
{
  "interests": [
    { "key": "fitness", "label": "Fitness", "label_el": "Γυμναστική", "source": "subscription",  // | payments
      "merchant": "Olympia Fitness Strovolos", "monthly_cents": 4500, "times": null,
      "why": "You pay Olympia Fitness Strovolos every month: €45.", "why_el": "...",
      "note": "You haven't been for 74 days. ...", "note_el": "...",   // unused subscription, else null
      "listing_ids": ["jm-fit-towel", "jm-fit-protein", "jm-fit-shaker", "jm-fit-shoes"] }
  ],
  "items": [   // a marketplace listing (as in /marketplace/search) plus:
    { "id": "jm-fit-towel", "...": "...", "cash_ok": true, "interest": "fitness",
      "interest_label": "Fitness", "interest_label_el": "...", "why": "...", "why_el": "...",
      "reason": "Light, quick-dry and fits in your gym bag", "reason_el": "..." }
  ],
  "balance_cents": 584000, "source_note": "...", "source_note_el": "..."
}
```

Items are interleaved two per interest (the demo starts with gym towels and protein). Listings
with an order on its way are left out. Picks are read only: buying one is `POST /marketplace/orders`
or `/marketplace/checkout` (audited there).

## `GET /personal/tips` — spending tips (one decision card per category)

`[{ "id", "category", "partner": "jinius|boc|pyxis", "title", "title_el", "why", "why_el",
"figure_cents", "figure": "year|now|price", "hint", "hint_el",
"action": { "type": "link", "href", "label", "label_el" } | { "type": "do", "label", "label_el", "confirm", "confirm_el" },
"status": "proposed|approved|dismissed", "done"?, "done_el"? }]`, open first (biggest figure
first), then decided ones. Demo ids: `tip-subs-unused` (opens Save), `tip-swap-groceries`,
`tip-swap-mobile_plan`, `tip-swap-insurance_car` (open the Jinius swap on /personal/offers),
`tip-coffee-picks` (opens the coffee picks), `tip-eating-goal` (do: moves the rise in eating out
into the first goal, or savings), `tip-fuel-card` (do: a request to Bank of Cyprus for a card with
cashback on fuel; the 3% rate is an example, nothing is signed or paid).

- `POST /personal/tips/{id}/approve` → the tip; only for `do` tips (`400` for a link tip).
  Audited as `spending_agent` `personal.tip.proposed`, then `user` `personal.tip.approved`.
- `POST /personal/tips/{id}/dismiss` → the tip ("Not now"), audited. `404` unknown, `409` decided.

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

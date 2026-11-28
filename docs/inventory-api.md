# Inventory API (`/inventory`)

The business's equipment and stock, the upcoming needs they create, and how to pay for each one.
Code: `api/app/routers/inventory.py`, engine `api/app/inventory/engine.py` (pure functions over
the inventory, the account history, the bills and the live forecast). Demo data:
`api/app/inventory/seed.py` (the bakery's deck oven, mixers, flour and butter stock).

Reads change nothing. Every write is audited (`actor=user`, actions `inventory.*`). `409` without
a bank connection.

## Reads

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/inventory` | `{today, assets, stock, totals}`. Assets carry book value, yearly service cost, condition, warranty, next service; stock carries level, usage per day, days left, reorder status and value. `totals`: `{assets, book_value_cents, service_year_cents, stock_items, stock_value_cents, stock_to_reorder}` |
| GET | `/inventory/needs` | Upcoming needs, each with a date, a cost, a cash check against the 90-day forecast, and the ways to pay. Need kinds: `service`, `replace` (equipment near end of life), `warranty` (a fault still under warranty), `reorder` (stock running out before the next delivery) |

Each need lists its options in this order: `free_fix` (warranty claim, or a cheaper same-quality
supplier via Jinius Tenders), `cash` (pay from cash when the balance stays above the safety
buffer, moving the date a little if that keeps it there), `loan` (only when no date keeps the
buffer: a BoC equipment or working-capital loan, through `POST /loans/quote`), `jinius_buy`
(a Jinius Marketplace listing, same quality or better), `jinius_tender` (quotes for services and
stock). Each option has a `path` to act on it.

## Edit equipment and stock

| Method | Path | Body |
| --- | --- | --- |
| POST | `/inventory/assets` | `{name, name_el?, kind, category?, purchase_date, purchase_price_cents, expected_life_years, condition, next_service?, service_interval_months?, service_cost_cents?, service_provider?, warranty_until?, energy_kwh_day?, issue?, issue_el?}` → `201` |
| PUT | `/inventory/assets/{asset_id}` | Any of the fields above |
| DELETE | `/inventory/assets/{asset_id}` | |
| POST | `/inventory/stock` | `{name, name_el?, category?, unit, unit_el?, level, lead_days, safety_days, supplier?, unit_price_cents, usage_per_day?, reorder_point?}` → `201` |
| PUT | `/inventory/stock/{stock_id}` | Any of the fields above |
| DELETE | `/inventory/stock/{stock_id}` | |

## Act on a need (the owner's tap)

| Method | Path | What it does | Changes the forecast? |
| --- | --- | --- | --- |
| POST | `/inventory/needs/{need_id}/pay` | "Pay from cash": a payment in the plan on the day the Payments agent picked (or body `{date}`), only if the balance stays above the safety buffer. Stored as a plan adjustment; the money moves on that date with the other payments | **yes** |
| POST | `/inventory/needs/{need_id}/claim` | Claim the repair under warranty (a free fix) | no |
| POST | `/inventory/needs/{need_id}/order` | An order request to the Jinius Marketplace seller. Not a payment: the forecast changes only when the owner pays (cash or loan) | no |
| POST | `/inventory/needs/{need_id}/tender` | Ask same-quality Marketplace suppliers for a quote through Jinius Tenders (when the cost cut has no switch on `/offers/savings`). The tender shows on the Jinius page | no |

`409` when the need is already handled or the option doesn't apply; `503` when Jinius can't be
reached. Tenders and the Marketplace are mock features (`JINIUS_MOCK_FEATURES`): the Jinius API
has no endpoint for them yet ([jinius-api-reference.md](jinius-api-reference.md)).

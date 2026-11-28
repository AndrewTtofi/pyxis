# Partner API (Bank of Cyprus, Jinius)

A separate, authenticated API at `/partner/v1` so Bank of Cyprus's and Jinius's systems receive what a customer
consented to share, and send their decisions back. Spec: `docs/smart-loans-and-partner-apis.md` §3.

## Foundation interface (`api/app/partner/`) — for anyone adding partner routes

| Import | What it is |
| --- | --- |
| `from app.partner import partner_router` | `partner_router("boc" \| "jinius") -> APIRouter` at `/partner/v1/<partner>`, tagged **"Partner API"** in `/docs`, with key auth + audit on every route. Include it in `app/main.py` with `app.include_router(...)`. |
| `from app.partner import require_partner, PartnerContext` | `ctx: Annotated[PartnerContext, Depends(require_partner("jinius"))]` gives `ctx.partner` and `ctx.actor` (`"partner:jinius"`). Cached per partner, so FastAPI runs it once per request (no double audit). 401 missing/unknown key, 403 another partner's key. Audits `partner.request` (method, path, query) and commits. |
| `from app.partner import partner_key, identify, DEV_KEYS, HEADER` | `partner_key("boc")` = the configured key (`PARTNER_BOC_KEY`; dev default `dev-boc-partner-key` / `dev-jinius-partner-key` only while `MOCK_MODE=true`). `HEADER = "X-Partner-Key"`. |
| `from app.partner import store` → `app.partner.store` | The shared queue, table `partner_item` (model `app.models.PartnerItem`: `id, partner, kind, ref, workspace, status, data (JSON), decision (JSON), created_at, updated_at`). |
| `store.create_item(db, partner=, kind=, data=, workspace="business", status="submitted", actor="user", summary=, summary_el=)` | Adds an item, sets a public `ref` like `JINIUS-OPP-0003`, audits `partner.item.created`. Caller commits. |
| `store.get_item(db, partner, kind, id)` | One item, 404 if missing or belonging to another partner/kind. |
| `store.list_items(db, partner, kind, status=None, workspace=None)` | Newest first; `status` may be comma-separated. |
| `store.set_status(db, item, status, actor=, decision=None, summary=, summary_el=)` | Changes status, optionally stores `decision` (+ `decided_at`, `by`), audits `partner.item.<status>`. Caller commits. |
| `store.SUBMITTED / IN_REVIEW / DECIDED` | Shared statuses. Convention: mark `in_review` when the partner opens the detail in its portal, so the demo auto-decision stands back. |
| `store.auto_decision_due(item)` | Demo data only: True when the item is still `submitted` and `PARTNER_AUTO_DECISION_S` (default 4 s, `-1` = never) has passed. Check it lazily on reads (customer GET and partner list) and run your rules decision. |
| `from app.partner import webhooks` | `webhooks.schedule(background_tasks, partner, event, payload)` queues a POST to `PARTNER_<X>_WEBHOOK_URL` (if set) after the response; `webhooks.deliver(...)` sends now. Body = `webhooks.encode(event, payload)` = `{"data":..,"event":..,"id":..,"sent_at":..}` (compact, sorted keys; `id` unique per delivery, `sent_at` UTC, both signed so a receiver can reject replays); headers `X-Pyxis-Event`, `X-Pyxis-Delivery: <id>`, `X-Pyxis-Signature: sha256=<hex HMAC-SHA256(body, partner key)>`. Nothing is sent without a partner key. `webhooks.sign(body, key)` / `webhooks.verify(body, key, sig)`. Audited as `partner.webhook`. |

Settings (`app/config.py`, `.env.example`): `PARTNER_BOC_KEY`, `PARTNER_JINIUS_KEY`, `PARTNER_BOC_WEBHOOK_URL`,
`PARTNER_JINIUS_WEBHOOK_URL`, `PARTNER_AUTO_DECISION_S`.

Migration: `a2c6e8f4b1d3` (partner_item + loan_quote), after `e9a3c7f2b6d4`. Chain new migrations after it (one
alembic head). The Jinius queue can live in `partner_item` (`kind="opportunity"` / `"order"`) without a migration.

Minimal router:

```python
from typing import Annotated
from fastapi import Depends
from sqlalchemy.orm import Session
from app.db import get_db
from app.partner import PartnerContext, partner_router, require_partner, store

router = partner_router("jinius")
Ctx = Annotated[PartnerContext, Depends(require_partner("jinius"))]

@router.get("/opportunities")
def opportunities(ctx: Ctx, db: Annotated[Session, Depends(get_db)], status: str | None = None):
    return {"items": [i.data | {"id": i.id, "ref": i.ref, "status": i.status}
                      for i in store.list_items(db, ctx.partner, "opportunity", status)]}
```

## Rules

- **Only what the customer consented to.** Summaries and the pack only: no ID numbers, no full statements.
  Personal applications carry the name only.
- **Every read and write is audited** with `actor=partner:boc` / `partner:jinius` (see Agents → audit log).
- **Each key sees only its own partner's queue.** Wrong or missing key: 401. The other partner's key: 403.
- **Demo mode:** a mock decision engine answers within a few seconds (rules on the risk grade) unless an officer
  opened the item in the portal first. The portals at `/partner/boc` and `/partner/jinius` decide by hand.

## Bank of Cyprus (`/partner/v1/boc`)

Set a key once: `K=dev-boc-partner-key; API=http://localhost:8000`.

```bash
# Queue (status: submitted, in_review, decided, accepted; comma-separated)
curl -s -H "X-Partner-Key: $K" "$API/partner/v1/boc/applications?status=submitted,in_review"

# One application: consent, purpose, amount, risk grade and factors, projections, the pack link.
# Opening it marks it in_review (the demo auto-decision then waits for you).
curl -s -H "X-Partner-Key: $K" "$API/partner/v1/boc/applications/1"

# The application pack (PDF, in the customer's language; ?lang=en|el to choose)
curl -s -H "X-Partner-Key: $K" -o pack.pdf "$API/partner/v1/boc/applications/1/pack.pdf"

# Decide: preapproved | conditional | declined
curl -s -X POST -H "X-Partner-Key: $K" -H "Content-Type: application/json" \
  "$API/partner/v1/boc/applications/1/decision" \
  -d '{"decision":"preapproved","amount_cents":250000,"term_months":24,"apr":7.9,
       "conditions":[],"expires_at":"2026-12-27","reason":"Regular salary, low commitments"}'
```

The customer sees the decision at once (an alert, the purchase card, the assistant) and may accept it. Only an
accepted offer adds the payout and the repayments to the customer's forecast.

### Webhook (optional)

With `PARTNER_BOC_WEBHOOK_URL` set, Pyxis POSTs `{"event":"application.submitted","data":{"id":..,"ref":..,
"workspace":..,"purpose":..,"amount_cents":..,"risk_grade":..}}` when an application arrives, and
`application.accepted` when the customer accepts. Verify it:

```python
import hashlib, hmac
expected = "sha256=" + hmac.new(PARTNER_BOC_KEY.encode(), raw_body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(expected, request.headers["X-Pyxis-Signature"])
```

The signed body also has `id` (unique per delivery, repeated in `X-Pyxis-Delivery`) and `sent_at` (UTC,
ISO 8601). To stop replays, drop a delivery whose `id` you have already processed or whose `sent_at` is more
than a few minutes old.

## Jinius (`/partner/v1/jinius`)

Router: `api/app/routers/partner_jinius.py`; domain: `api/app/opportunities/` (spec §2). Items live in
`partner_item` with `partner="jinius"`: `kind="opportunity"` (ref `JINIUS-OPP-0001`) for sales opportunities a
business sent with consent, `kind="order"` (ref `JINIUS-ORD-0002`) for Jinius Marketplace purchases a personal
customer placed. Paths take the numeric `id`; the `ref` is for people.

Set a key once: `K=dev-jinius-partner-key; API=http://localhost:8000`.

```bash
# Opportunities queue, newest first (status: submitted, in_review, approved, needs_info, declined)
curl -s -H "X-Partner-Key: $K" "$API/partner/v1/jinius/opportunities?status=submitted"

# One submission: the order and buyer, the business's verified data (invoice history, delivery record),
# a 90-day forecast snippet with and without the order, capacity, the risk grade and its reasons, and
# the consent (when, and exactly what was shared). Opening it marks it in_review, so the demo
# auto-assessment leaves it to you.
curl -s -H "X-Partner-Key: $K" "$API/partner/v1/jinius/opportunities/1"

# Assess: approved (optional terms) | needs_info | declined. The owner sees it at once (an alert, the card on
# /jinius and Home, the assistant). needs_info can be assessed again later.
curl -s -X POST -H "X-Partner-Key: $K" -H "Content-Type: application/json" \
  "$API/partner/v1/jinius/opportunities/1/assessment" \
  -d '{"decision":"approved","terms":{"payment_days":21,"credit_limit_cents":288000},
       "reason":"Repeat buyer with a good record"}'

# Marketplace orders (status: placed, confirmed, shipped, delivered, cancelled)
curl -s -H "X-Partner-Key: $K" "$API/partner/v1/jinius/orders"

# Move an order on: placed -> confirmed -> shipped -> delivered, or cancelled (before shipping).
# Cancelling a cash order refunds the customer's current account in Pyxis (audited).
curl -s -X POST -H "X-Partner-Key: $K" -H "Content-Type: application/json" \
  "$API/partner/v1/jinius/orders/2/status" -d '{"status":"confirmed","note":"Ships tomorrow"}'
```

- **Consent first.** Nothing reaches this queue until the owner taps "Send to Jinius" and confirms the list of
  what is shared (`POST /opportunities/{id}/accept {"consent": true}`; without consent it is a 400). Orders carry
  the item, the amount, the payment method (cash or a Bank of Cyprus loan ref), a first name and the delivery
  city; never ID numbers or statements.
- **Forecast.** An assessment never changes the business's forecast. Only when the owner takes an approved
  order (`POST /opportunities/{id}/confirm`) do its cash flows (ingredients out, the buyer's payment in, with the
  approved `payment_days`) become audited `PlanAdjustment` rows (`kind="opportunity"`). The portal list shows
  `owner_confirmed: true` afterwards.
- **Demo auto-assessment.** Opportunities the feed marks `review: "auto"` (marketplace orders) are decided by
  the mock Jinius rules `PARTNER_AUTO_DECISION_S` seconds after submission (approved with escrow terms when the
  grade is A-C and capacity fits, otherwise needs_info), unless someone opened them first. Tenders and credit
  terms wait for the portal.
- **Webhooks.** With `PARTNER_JINIUS_WEBHOOK_URL` set: `opportunity.submitted` (the list summary) and
  `order.placed` (the order), signed as above with the Jinius key.
- **Audit.** Every call is `partner.request` by `partner:jinius`; assessments are `jinius.opportunity.assessed`,
  order moves `jinius.order.status`. Customer side: `opportunity.submitted`, `opportunity.dismissed`,
  `opportunity.confirmed`, `marketplace.order.placed`.

Customer side (no partner key): `GET /opportunities`, `GET /opportunities/{id}`, `POST /opportunities/{id}/accept |
dismiss | confirm`, `GET /marketplace/search?q=laptop&workspace=personal`, `POST /marketplace/orders
{"listing_id", "pay_with": "cash" | "loan", "application_id"?}` (a loan needs a pre-approved or accepted Bank of
Cyprus application from `/loans`, one purchase per loan), `GET /marketplace/orders`.

Portal: `/partner/jinius` (sign in with the key; kept in sessionStorage for the tab): the opportunities queue
with filters, the detail with the verified summary and the decision bar, and the orders list with status
buttons.

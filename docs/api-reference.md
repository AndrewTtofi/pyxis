# API reference (index)

Every endpoint of the Pyxis API, grouped as in the live OpenAPI schema, with a link to the doc
that explains it. 173 endpoints in 32 groups.

- **Live docs:** with the API running, Swagger UI is at http://localhost:8000/docs, ReDoc at
  http://localhost:8000/redoc and the raw schema at http://localhost:8000/openapi.json. They
  are always current; this page is a map.
- **Not in OpenAPI:** `GET /metrics` (Prometheus) is served by middleware, not a router. Set
  `METRICS_TOKEN` to require a bearer token; production Caddy doesn't forward it. See
  [monitoring.md](monitoring.md).
- **Partner API:** `/partner/v1/*` is for Bank of Cyprus's and Jinius's systems, not the app. It
  needs the header `X-Partner-Key` (one key per partner, `PARTNER_BOC_KEY` / `PARTNER_JINIUS_KEY`;
  dev defaults only while `MOCK_MODE=true`) and can send signed webhooks. See
  [partner-api.md](partner-api.md).
- **Conventions:** money is integer cents in EUR; texts come in English and Greek (`*_el`);
  business endpoints answer `409` without a bank connection; anything that moves money or
  contacts someone is a proposal the owner approves, and every step is in `audit_log`. See
  [core-api.md](core-api.md).
- **Real vs mock:** with `MOCK_MODE=true` (default) every integration is a local fixture. What is
  live with `MOCK_MODE=false`: [boc-api-reference.md](boc-api-reference.md),
  [jinius-api-reference.md](jinius-api-reference.md), [jcc-api.md](jcc-api.md),
  [api-notes.md](api-notes.md).

## How this page was made

Generated from FastAPI's `app.openapi()` on 28 Nov 2026 (summaries are FastAPI's defaults from the
function names). To list the endpoints again and compare:

```bash
cd api && MOCK_MODE=true uv run python -c "
from app.main import app
for path, ops in sorted(app.openapi()['paths'].items()):
    for method, op in ops.items():
        print(op.get('tags', ['-'])[0], method.upper(), path, op.get('summary', ''), sep='\t')
"
```

When you add a router, add it here and explain its endpoints in the doc for that feature.

## Endpoints

### Health and mode

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/health` | Health | [core-api.md](core-api.md) |
| GET | `/integrations` | Integrations | [core-api.md](core-api.md) |

### `actions`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/actions/next` | Next Actions | [core-api.md](core-api.md) |

### `afford`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| POST | `/afford/check` | Check | [core-api.md](core-api.md) |

### `agents`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/agents/history` | Agents History | [core-api.md](core-api.md) |
| GET | `/agents/messages` | Agents Messages | [core-api.md](core-api.md) |
| POST | `/agents/run` | Run Agents | [core-api.md](core-api.md) |
| GET | `/agents/summary` | Agents Summary | [core-api.md](core-api.md) |
| POST | `/demo/reset` | Reset Demo | [core-api.md](core-api.md) |
| GET | `/proposals` | List Proposals | [core-api.md](core-api.md) |
| POST | `/proposals/{proposal_id}/approve` | Approve | [core-api.md](core-api.md) |
| POST | `/proposals/{proposal_id}/reject` | Reject | [core-api.md](core-api.md) |

### `alerts`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/alerts` | Get Alerts | [core-api.md](core-api.md) |

### `assistant`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| POST | `/assistant/chat` | Chat | [assistant-api.md](assistant-api.md) |
| GET | `/assistant/suggestions` | Suggestions | [assistant-api.md](assistant-api.md) |

### `audit`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/audit` | List Audit | [core-api.md](core-api.md) |

### `bank`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/bank/accounts` | Accounts | [core-api.md](core-api.md) |
| POST | `/bank/callback` | Callback | [core-api.md](core-api.md) |
| POST | `/bank/connect` | Connect | [core-api.md](core-api.md) |
| DELETE | `/bank/connection` | Revoke | [core-api.md](core-api.md) |
| GET | `/bank/return` | Return Address | [core-api.md](core-api.md) |
| GET | `/bank/status` | Status | [core-api.md](core-api.md) |
| GET | `/bank/transactions` | Transactions | [transactions-api.md](transactions-api.md) |

### `banking`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/banking/billers` | Billers | [banking-api.md](banking-api.md) |
| POST | `/banking/einvoice/{invoice_id}` | Send Einvoice | [banking-api.md](banking-api.md) |
| POST | `/banking/funds-check` | Funds Check | [banking-api.md](banking-api.md) |
| POST | `/banking/hold/{batch_proposal_id}` | Hold Batch | [banking-api.md](banking-api.md) |
| GET | `/banking/loans` | Loans | [banking-api.md](banking-api.md) |
| POST | `/banking/payroll/{on_date}` | Pay Payroll | [banking-api.md](banking-api.md) |
| GET | `/banking/suggestions` | Suggestions | [banking-api.md](banking-api.md) |
| POST | `/banking/utilities/{bill_id}/pay` | Pay Utility | [banking-api.md](banking-api.md) |

### `brief`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/brief` | Get Brief | [core-api.md](core-api.md) |
| GET | `/brief/email.txt` | Get Brief Text | [core-api.md](core-api.md) |

### `cashflow`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/cashflow` | Get Cashflow | [core-api.md](core-api.md) |
| POST | `/cashflow/what-ifs` | Add What If | [core-api.md](core-api.md) |
| DELETE | `/cashflow/what-ifs/{adjustment_id}` | Remove What If | [core-api.md](core-api.md) |

### `city`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/city/fees` | Fees | [smart-nicosia.md](smart-nicosia.md) |
| POST | `/city/fees/{fee_id}/pay` | Pay Fee | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/live` | Live | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/mobility` | Mobility | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/municipality` | Municipality | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/overview` | Overview | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/parking-pricing` | Parking Pricing | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/prep` | Prep | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/pulse.pdf` | Pulse Pdf | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/resident` | Resident | [smart-nicosia.md](smart-nicosia.md) |
| POST | `/city/resident/local/{shop_id}/order` | Order Local | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/roadworks` | Roadworks Sim | [smart-nicosia.md](smart-nicosia.md) |
| POST | `/city/roadworks/bridge` | Roadworks Bridge | [smart-nicosia.md](smart-nicosia.md) |
| GET | `/city/weather` | Weather | [smart-nicosia.md](smart-nicosia.md) |

### `financing`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/financing` | Get Financing | [core-api.md](core-api.md) |
| GET | `/financing/growth` | Get Growth | [growth-plan.md](growth-plan.md) |
| GET | `/financing/growth/application` | Get Application | [growth-plan.md](growth-plan.md) |
| POST | `/financing/growth/apply` | Apply | [growth-plan.md](growth-plan.md) |
| GET | `/financing/growth/path` | Get Path | [growth-plan.md](growth-plan.md) |

### `forecast`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/forecast` | Get Forecast | [core-api.md](core-api.md) |

### `funding`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| POST | `/funding/accept` | Accept | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |
| GET | `/funding/agent` | Agent | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |
| GET | `/funding/check-in` | Check In | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |
| GET | `/funding/compare` | Compare | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |
| GET | `/funding/hire` | Hire | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |
| GET | `/funding/nudge` | Nudge | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire) |

### `import`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| DELETE | `/import` | Delete Import | [own-data.md](own-data.md) |
| POST | `/import/commit` | Commit | [own-data.md](own-data.md) |
| POST | `/import/preview` | Preview | [own-data.md](own-data.md) |
| GET | `/import/status` | Status | [own-data.md](own-data.md) |

### `inventory`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/inventory` | Get Inventory | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/assets` | Add Asset | [inventory-api.md](inventory-api.md) |
| DELETE | `/inventory/assets/{asset_id}` | Remove Asset | [inventory-api.md](inventory-api.md) |
| PUT | `/inventory/assets/{asset_id}` | Edit Asset | [inventory-api.md](inventory-api.md) |
| GET | `/inventory/needs` | Get Needs | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/needs/{need_id}/claim` | Claim Warranty | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/needs/{need_id}/order` | Order On Jinius | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/needs/{need_id}/pay` | Pay From Cash | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/needs/{need_id}/tender` | Tender On Jinius | [inventory-api.md](inventory-api.md) |
| POST | `/inventory/stock` | Add Stock | [inventory-api.md](inventory-api.md) |
| DELETE | `/inventory/stock/{stock_id}` | Remove Stock | [inventory-api.md](inventory-api.md) |
| PUT | `/inventory/stock/{stock_id}` | Edit Stock | [inventory-api.md](inventory-api.md) |

### `jcc`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/jcc/callback` | Callback | [jcc-api.md](jcc-api.md) |
| GET | `/jcc/counter` | Counter | [jcc-api.md](jcc-api.md) |
| POST | `/jcc/mock/decline/{order_id}` | Mock Decline | [jcc-api.md](jcc-api.md) |
| POST | `/jcc/mock/pay/{order_id}` | Mock Pay | [jcc-api.md](jcc-api.md) |
| GET | `/jcc/orders` | List Orders | [jcc-api.md](jcc-api.md) |
| POST | `/jcc/orders/{order_id}/refund` | Refund | [jcc-api.md](jcc-api.md) |
| GET | `/jcc/pay/{order_id}` | Pay Page | [jcc-api.md](jcc-api.md) |

### `jinius`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/jinius/activity` | Get Activity | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| GET | `/jinius/shop` | Get Shop | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| POST | `/jinius/shop` | Create Shop | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| GET | `/jinius/suppliers` | Suppliers | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| POST | `/jinius/suppliers/{supplier_id}/dismiss` | Dismiss | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| POST | `/jinius/suppliers/{supplier_id}/invite` | Invite | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| GET | `/jinius/tenders` | List Tenders | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| POST | `/jinius/tenders/{tender_id}/award` | Award | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |
| POST | `/jinius/tenders/{tender_id}/simulate-replies` | Simulate Replies | [jinius-api-reference.md](jinius-api-reference.md#7a-pyxiss-own-jinius-endpoints-the-through-jinius-page) |

### `ledger`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/ledger` | Get Ledger | [core-api.md](core-api.md) |

### `loans`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/loans/applications` | List Applications | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |
| POST | `/loans/applications` | Create Application | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |
| GET | `/loans/applications/{app_id}` | Get Application | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |
| POST | `/loans/applications/{app_id}/accept` | Accept | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |
| GET | `/loans/applications/{app_id}/pack.pdf` | Application Pack | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |
| POST | `/loans/quote` | Quote | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#1-smart-loans-personal-and-business) |

### `marketplace`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| POST | `/marketplace/checkout` | Checkout | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| GET | `/marketplace/listings/{listing_id}/instalments` | Listing Instalments | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| GET | `/marketplace/orders` | List Orders | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| POST | `/marketplace/orders` | Place Order | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| GET | `/marketplace/search` | Search | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |

### `offers`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/offers/savings` | Savings | [offers-api.md](offers-api.md) |
| POST | `/offers/savings/{item_id}/dismiss` | Dismiss | [offers-api.md](offers-api.md) |
| POST | `/offers/savings/{item_id}/switch` | Switch | [offers-api.md](offers-api.md) |
| GET | `/offers/search` | Search | [offers-api.md](offers-api.md) |

### `opportunities`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/opportunities` | List Opportunities | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| GET | `/opportunities/{opp_id}` | Get Opportunity | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| POST | `/opportunities/{opp_id}/accept` | Accept | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| POST | `/opportunities/{opp_id}/confirm` | Confirm | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |
| POST | `/opportunities/{opp_id}/dismiss` | Dismiss | [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#2-jinius-opportunities-sales-and-marketplace-purchases) |

### `personal`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/personal/bills` | Household Bills | [personal-api.md](personal-api.md) |
| POST | `/personal/bills/{bill_id}/pay` | Pay Household Bill | [personal-api.md](personal-api.md) |
| POST | `/personal/goals` | Create Goal | [personal-api.md](personal-api.md) |
| GET | `/personal/goals/big` | List Big | [personal-api.md](personal-api.md) |
| POST | `/personal/goals/big` | Create Big | [personal-api.md](personal-api.md) |
| GET | `/personal/goals/templates` | Templates | [personal-api.md](personal-api.md) |
| DELETE | `/personal/goals/{goal_id}` | Delete Goal | [personal-api.md](personal-api.md) |
| POST | `/personal/goals/{goal_id}/check` | Check Now | [personal-api.md](personal-api.md) |
| POST | `/personal/goals/{goal_id}/contribute` | Contribute | [personal-api.md](personal-api.md) |
| GET | `/personal/goals/{goal_id}/path` | Get Path | [personal-api.md](personal-api.md#the-path-to-a-goal-personalgoalsidpath) |
| POST | `/personal/goals/{goal_id}/path/free-up` | Free Up | [personal-api.md](personal-api.md#the-path-to-a-goal-personalgoalsidpath) |
| GET | `/personal/goals/{goal_id}/readiness` | Readiness | [personal-api.md](personal-api.md) |
| POST | `/personal/goals/{goal_id}/standing-order` | Standing Order | [personal-api.md](personal-api.md) |
| GET | `/personal/invest` | Invest | [personal-api.md](personal-api.md) |
| POST | `/personal/invest/orders` | Place Order | [personal-api.md](personal-api.md) |
| PUT | `/personal/invest/profile` | Set Profile | [personal-api.md](personal-api.md) |
| GET | `/personal/overview` | Overview | [personal-api.md](personal-api.md) |
| GET | `/personal/picks` | Picks | [personal-api.md](personal-api.md) |
| GET | `/personal/savings` | Savings | [personal-api.md](personal-api.md) |
| POST | `/personal/suggestions/{sid}/approve` | Approve | [personal-api.md](personal-api.md) |
| POST | `/personal/suggestions/{sid}/dismiss` | Dismiss | [personal-api.md](personal-api.md) |
| GET | `/personal/tips` | Spending Tips | [personal-api.md](personal-api.md) |
| POST | `/personal/tips/{tid}/approve` | Approve Tip | [personal-api.md](personal-api.md) |
| POST | `/personal/tips/{tid}/dismiss` | Dismiss Tip | [personal-api.md](personal-api.md) |
| GET | `/personal/transactions` | Transactions | [personal-api.md](personal-api.md) |

### `plans`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/plans` | List Plans | [guided-plans.md](guided-plans.md) |
| GET | `/plans/next` | Next Step | [guided-plans.md](guided-plans.md) |
| GET | `/plans/{plan_id}` | Get Plan | [guided-plans.md](guided-plans.md) |
| POST | `/plans/{plan_id}/cancel` | Cancel | [guided-plans.md](guided-plans.md) |
| POST | `/plans/{plan_id}/steps/{step_id}/complete` | Complete | [guided-plans.md](guided-plans.md) |

### `profile`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/profile` | Get Profile | [core-api.md](core-api.md) |
| PUT | `/profile` | Put Profile | [core-api.md](core-api.md) |
| GET | `/profile/consent` | Consent | [core-api.md](core-api.md) |
| POST | `/profile/export` | Export | [core-api.md](core-api.md) |

### `reports`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/reports` | Get Reports | [core-api.md](core-api.md) |
| GET | `/reports/pdf` | Get Reports Pdf | [core-api.md](core-api.md) |

### `staff`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/staff` | Overview | [staff-api.md](staff-api.md) |
| POST | `/staff/demo-joins` | Demo Joins | [staff-api.md](staff-api.md) |
| POST | `/staff/invitations` | Invite | [staff-api.md](staff-api.md) |
| GET | `/staff/join/{code}` | Join View | [staff-api.md](staff-api.md) |
| POST | `/staff/join/{code}` | Join | [staff-api.md](staff-api.md) |
| POST | `/staff/join/{code}/account` | Open Account | [staff-api.md](staff-api.md) |

### `transactions`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/transactions` | List Transactions | [transactions-api.md](transactions-api.md) |
| GET | `/transactions/export.csv` | Export Csv | [transactions-api.md](transactions-api.md) |
| GET | `/transactions/rules` | Rules | [transactions-api.md](transactions-api.md) |
| DELETE | `/transactions/rules/{rule_id}` | Delete Rule | [transactions-api.md](transactions-api.md) |
| DELETE | `/transactions/{tx_id}/category` | Reset Category | [transactions-api.md](transactions-api.md) |
| PUT | `/transactions/{tx_id}/category` | Change Category | [transactions-api.md](transactions-api.md) |

### `value`

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/value` | Get Value | [value-api.md](value-api.md) |

### Partner API (Bank of Cyprus and Jinius systems, `X-Partner-Key`)

| Method | Path | Summary | Explained in |
| --- | --- | --- | --- |
| GET | `/partner/v1/boc/applications` | List Applications | [partner-api.md](partner-api.md) |
| GET | `/partner/v1/boc/applications/{app_id}` | Get Application | [partner-api.md](partner-api.md) |
| POST | `/partner/v1/boc/applications/{app_id}/decision` | Decide | [partner-api.md](partner-api.md) |
| GET | `/partner/v1/boc/applications/{app_id}/pack.pdf` | Application Pack | [partner-api.md](partner-api.md) |
| GET | `/partner/v1/jinius/opportunities` | List Opportunities | [partner-api.md](partner-api.md) |
| GET | `/partner/v1/jinius/opportunities/{item_id}` | Get Opportunity | [partner-api.md](partner-api.md) |
| POST | `/partner/v1/jinius/opportunities/{item_id}/assessment` | Assess | [partner-api.md](partner-api.md) |
| GET | `/partner/v1/jinius/orders` | List Orders | [partner-api.md](partner-api.md) |
| POST | `/partner/v1/jinius/orders/{item_id}/status` | Order Status | [partner-api.md](partner-api.md) |


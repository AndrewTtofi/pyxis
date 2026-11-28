# Core business API (connect, forecast, plan, approvals)

The endpoints behind the 3-minute demo and the business pages: connect the bank, read the
forecast, run the agents, approve or dismiss their proposals, and the page reads (cash flow,
invoices and bills, reports, financing, brief, alerts, settings). The live schema is at
`http://localhost:8000/docs`; the full endpoint list is in [api-reference.md](api-reference.md).

Common rules:

- Money is integer cents in EUR. Every text the owner reads comes in English and Greek (`*_el`).
- Business endpoints answer `409` when no bank is connected (or no statement was uploaded,
  see [own-data.md](own-data.md)).
- Reads change nothing. Anything that moves money or contacts someone is a **proposal** the owner
  approves; each step (proposed, approved, executed, rejected, failed) is written to `audit_log`.
- In `MOCK_MODE=true` (and in the `BOC_STORY=overlay` sandbox mode) the numbers are the demo
  scenario's, pinned to `DEMO_TODAY` (2026-11-27).

## Health and mode

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/health` | Liveness plus a database check: `{status, database: "up"\|"down", mock_mode}`. Always `200`, so the UI can show partial status |
| GET | `/integrations` | Which integrations are live: `{mock_mode, bank: "demo"\|"boc_sandbox", story: "demo"\|"overlay"\|"sandbox", jinius: "demo"\|"overlay"\|"live"\|"missing", smart_city_signal}`. Drives the mode badge |

`GET /metrics` (Prometheus) is served by middleware, not a router, so it is not in OpenAPI. See
[monitoring.md](monitoring.md).

## Bank connection (`/bank`, `app/routers/bank.py`)

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/bank/connect` | Starts Open Banking consent. Body `{return_to?}` (a native app callback, must be on `BOC_APP_RETURN_URLS`). Returns `{authorize_url, subscription_id}`. Mock mode returns a local callback URL |
| POST | `/bank/callback` | The bank's redirect comes back with `code` and `state` (checked against the consent we started, CSRF protection). Activates the subscription; returns the connection |
| GET | `/bank/return?state=` | Where the web callback page should hand the code back to (the iOS app), from the OAuth `state` |
| GET | `/bank/status` | `{connected, status, subscription_id, account_count, mock_mode, source: "bank"\|"import"\|null, ...}` |
| DELETE | `/bank/connection` | Revokes the consent (audited). Pages go back to "connect" |
| GET | `/bank/accounts` | Accounts with balances |
| GET | `/bank/transactions?days=180&limit=` | Statement lines (days 1–730). Categorised view: [transactions-api.md](transactions-api.md) |

No bank tokens are stored: only the subscription (consent) id and account ids. Sandbox details:
[boc-api-reference.md](boc-api-reference.md), [api-notes.md](api-notes.md).

## Forecast and plan

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/forecast` | The 90-day forecast under the current plan: `{summary, signals, points, events}`. `summary` has the lowest balance and its date, the first day below zero and below the owner's cash safety buffer, and the "without the plan" comparison |
| GET | `/cashflow` | The Cash flow page: week-by-week view, every expected payment with its source, active what-ifs |
| POST | `/cashflow/what-ifs` | Adds a what-if (`source=user` plan adjustment). Body `{kind, on_date, ref_id?, amount_cents?, label?, note?}`; `kind` = `collection` (this invoice is paid on…), `bill_date` (this bill moves to…), `one_off` (money in or out). Audited. `201` |
| DELETE | `/cashflow/what-ifs/{adjustment_id}` | Removes a what-if (audited) |
| GET | `/ledger` | Invoices and bills (from Jinius): late-payment ageing, how each customer usually pays, each item's status in the plan and any pending proposal |
| POST | `/afford/check` | "Can I afford it?" against the live forecast. Body `{label, amount_cents, start_date, instalments: 1–12}`. Returns a verdict (yes / tight / not yet), the worst balance, why, and what would make it fit. Stateless: nothing is saved |
| GET | `/actions/next?workspace=business\|personal&lang=&limit=10` | The next few things worth doing, across features, for the Home cards and the assistant |

## Agents and approvals (`app/routers/proposals.py`, `app/routers/inbox.py`)

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/agents/run` | Runs Collections, Payments, Compliance and Financing over the forecast. Returns the proposals (status `proposed`), each with `impact_cents` (simulated effect on the lowest balance). Never duplicates a proposal (`dedupe_key`) and never re-proposes a dismissed one |
| GET | `/proposals` | Every current proposal |
| POST | `/proposals/{id}/approve` | The owner's tap. Approves and executes: a reminder with a JCC pay link, a bill moved within terms, the signed B2B supplier batch (`POST /v1/massPayments`), VAT set aside, or the bridge loan. A funds check runs first. Approving twice is `409`. **Moves money** for payment and loan proposals |
| POST | `/proposals/{id}/reject` | Dismisses a proposal (status `rejected`, audited). Only a `proposed` one can be dismissed (`409` otherwise); it is not proposed again |
| GET | `/agents/summary` | Per agent: counts by status, `added_cents` (what approved actions added to the lowest balance), `waiting_cents`, last activity |
| GET | `/agents/history?status=&agent=` | Every proposal, newest first, optionally filtered |
| GET | `/agents/messages` | The payment reminders the Collections agent wrote, newest first, as the customer receives them: `{proposal_id, status, delivery: "draft"\|"outbox"\|"not_sent", customer, to, language, subject, body, pay_link, invoice_number, amount_cents, due_date, days_overdue, created_at, sent_at}`. `outbox` means approved and queued: there is no email provider in this build, so nothing is actually emailed |
| GET | `/audit?limit=100` | The append-only audit log, newest first (1–500). The database refuses updates and deletes |
| POST | `/demo/reset` | Wipes connections, proposals, plan, profile, personal, offers, growth, inventory, plans, staff, JCC and Jinius state and the audit log. Allowed only while the numbers are the demo story (`MOCK_MODE=true` or `BOC_STORY=overlay`), otherwise `403` |

More agent actions outside `/agents/run` (e-invoices, utilities, payroll, holding a batch):
[banking-api.md](banking-api.md). The Funding agent: [smart-loans-and-partner-apis.md](smart-loans-and-partner-apis.md#4-funding-cash-or-loan-and-can-i-hire).

## Pages

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/reports` | Six months month by month, where the money goes, best sales days, top customers and suppliers, key figures |
| GET | `/reports/pdf?lang=en\|el&kind=report\|lender` | The same report as an A4 PDF with the 90-day outlook; `kind=lender` is the pack a lender reads |
| GET | `/financing` | The bridge-loan offer with its repayment schedule and effect, indicative BoC products, overdraft cost. Growth: [growth-plan.md](growth-plan.md) |
| GET | `/brief?week=&lang=` | The weekly brief (decisions, this week's money, late payers, what's coming). `week` 0 = this week; omitted = the next brief |
| GET | `/brief/email.txt` | The same brief as plain text, ready to send |
| GET | `/alerts` | Every alert, most urgent first: shortfall, safety buffer, overdue invoices, VAT, bills due, decisions waiting, consent expiring |
| GET | `/value?workspace=` | Money Pyxis found: [value-api.md](value-api.md) |

## Settings (`/profile`)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/profile` | Business profile: name, owner, sector, city, VAT number, email, language, `cash_buffer_cents`, brief and alert preferences, `account_type` (business / personal / both) |
| PUT | `/profile` | Saves it (validated; VAT number normalised). Audited |
| GET | `/profile/consent` | What the bank connection was granted, for the Settings page: `{connected, provider, status, subscription_id_masked, account_ids, granted_at, expires_at, days_left, valid_days, max_payments, max_amount_cents, mock_mode}`. Read only |
| POST | `/profile/export` | Everything Pyxis stores about the business as one JSON download (audited). No bank tokens exist to export |

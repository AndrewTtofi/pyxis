# JCC card payments (`/jcc`)

"Pay this invoice" links in the Collections agent's reminders, a permanent counter QR, the
customer's pay page and the gateway callback. Code: `api/app/routers/jcc.py`,
`api/app/integrations/jcc/` (`service.py`, `mock.py`, `test_gateway.py`). Web pay page: `/pay/...`.

## Modes (`JCC_MODE`)

| Mode | What happens | Needs |
| --- | --- | --- |
| `mock` (default) | Pyxis's own test pay page and a simulated gateway. No account, no network | nothing |
| `test` | JCC's test gateway (`JCC_TEST_BASE_URL`, `register.do`, `getOrderStatusExtended.do`). The customer pays on JCC's page (`form_url`) | `JCC_USERNAME` / `JCC_PASSWORD` from the free JCC sandbox sign-up, and public URLs JCC can reach (`PUBLIC_WEB_URL`, `PUBLIC_API_URL`) |

The demo uses `mock`. No real card is ever charged.

## Flow

1. When the owner approves a reminder, the Collections agent registers one order per open invoice
   (a `JccOrder`, status `registered`) and puts its pay link in the reminder.
2. The customer opens the link and pays.
3. JCC calls `GET /jcc/callback?mdOrder=...`. Pyxis never trusts the callback's parameters: it
   re-reads the order from the gateway, and only then marks it paid (audited as
   `actor=customer, action=jcc.paid`).
4. A paid invoice shows as paid on every page, and its money joins today's balance in the forecast
   until the bank statement shows the settlement.

## Public endpoints (the customer and JCC; no Pyxis session)

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/jcc/pay/{order_id}` | What the pay page shows: `{order_id, merchant, invoice_number, customer, description, amount_cents, max_amount_cents, currency, status, method, paid_on, language, gateway, form_url}`. `amount_cents` is null for the counter QR (the payer types it). `form_url` only in `test` mode |
| POST | `/jcc/mock/pay/{order_id}` | Mock gateway only: the customer pays on the test page. Body `{method: "card"\|"apple_pay"\|"google_pay", amount_cents?, language}`. The mock then "calls back" as JCC would. `403` in `test` mode |
| POST | `/jcc/mock/decline/{order_id}` | Mock gateway only: the test page's Decline button |
| GET | `/jcc/callback?mdOrder=&orderNumber=&operation=&status=` | JCC's payment notification (`dynamicCallbackUrl`). Re-checked with the gateway before anything changes |

## Owner endpoints

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/jcc/orders` | Card payments and open pay links: `{gateway, received_cents, orders: [{order_id, order_number, kind, invoice_id, invoice_number, customer, amount_cents, refunded_cents, status, method, paid_on, form_url, created_at}]}` |
| GET | `/jcc/counter` | The permanent counter QR: `{link_id, url, svg, gateway}` |
| POST | `/jcc/orders/{order_id}/refund` | Refunds what is left of a paid order (one refund at a time per order, audited as `jcc.refunded`). **Moves money** (back to the card) |

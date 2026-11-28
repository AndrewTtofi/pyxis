# Smart loans, pre-approval and partner APIs (Bank of Cyprus, Jinius)

Goal: when a customer wants to buy something, or a business sees a sale or growth opportunity, Pyxis prepares
everything (documents, projections, risk) and hands it to Bank of Cyprus or Jinius **automatically**, so they can
decide in minutes. The customer always sees it first and consents.

## 1. Smart loans (personal and business)

**Trigger:** "Can I afford X?" (the page, the assistant, or a purchase in Better deals / the Jinius marketplace),
or a growth lever on the business side.

**Flow (both sides):**
1. **Affordability first.** If paying cash keeps the safety buffer, Pyxis says so and recommends cash. Free
   fixes always come first.
2. **Loan options.** Otherwise, or if the customer prefers to spread it: 2–3 Bank of Cyprus options
   (personal: consumer loan or 0% instalments where applicable; business: equipment loan, working-capital line).
   Each shows the term, monthly payment, total interest and APR (indicative, from `app/routers/financing.py`
   constants), plus the effect on the forecast (lowest point with the repayments).
3. **Risk, before proceeding.** A cash-flow risk assessment the customer sees first:
   - Business: debt-service coverage, buffer after repayments, forecast lowest point, income volatility,
     days to get paid, on-time history from Jinius invoices, existing loans.
   - Personal: income regularity, free cash after repayment, safety-net months, existing commitments,
     overdraft days.

   The result is a grade (A–E) with plain reasons in English and Greek. Pyxis won't submit an application it
   grades E; it explains why and what would change that.
4. **Documents generated from the profile.** An application pack (PDF, EN/EL), built from data already on the
   platform:
   - Personal: identity summary (name only, no ID numbers), income and spending summary, commitments, the
     purchase, the risk grade.
   - Business: profile, 90-day forecast, 12-month projection with the loan, the plan already approved, Jinius
     invoice history, the risk grade. Reuse the business lender pack (`/reports/pdf?kind=lender`).
5. **Consent and submit.** "Send to Bank of Cyprus for pre-approval" goes behind a confirm tap that lists exactly
   what is shared. The application is sent through the partner API (§3) and audited.
6. **Decision.** The bank decides through its portal or API (in mock mode an automatic rules decision):
   pre-approved, conditional or declined, with an amount, term, rate and expiry. The customer sees it in Pyxis
   (an alert, the purchase card, the assistant) and can **accept**: an audited proposal, with the payout shown in
   the forecast after acceptance.

**API** (customer side, `app/routers/loans.py`, prefix `/loans`):
- `POST /loans/quote` `{workspace, purpose, amount_cents, merchant?, offer_id?}` returns the affordability
  verdict, options and risk.
- `POST /loans/applications` `{workspace, quote_id, option_id, consent: true}` creates the application, builds
  the pack and submits it to Bank of Cyprus.
- `GET /loans/applications`, `GET /loans/applications/{id}` give the status, decision and pack link.
- `POST /loans/applications/{id}/accept` accepts the offer (audited; adds the payout and repayments to the forecast).
- `GET /loans/applications/{id}/pack.pdf`

**Demo numbers must not move** until a loan is accepted. `test_forecast.py`, `demo.spec.ts` and `growth.spec.ts`
stay green.

## 2. Jinius opportunities (sales) and marketplace purchases

- **Sales opportunities (business):** when an opportunity appears (for example a large catering order request
  on the Jinius Marketplace, a public-sector tender Maria could win, or a repeat B2B customer asking for credit
  terms), Pyxis shows it to the owner first: the order, the margin, the cash effect, and whether the business can
  fulfil it (cash for ingredients, capacity). It also says whether it needs financing, which leads to a smart
  loan.
- **Fast assessment by Jinius:** once the owner accepts and consents, the opportunity, the buyer, and the
  business's verified data (invoice history, delivery record, forecast) go to Jinius through the partner API.
  Jinius assesses it in its portal or API: onboarding, trade-credit or marketplace verification, and payment
  terms. The decision comes back to Pyxis.
- **Personal purchases from the Jinius Marketplace:** when a personal customer wants to buy something (the
  assistant, Better deals, or "Can I afford it?"), matching **Jinius Marketplace offers** appear first ("Sold by
  <merchant> on Jinius"), with the price, delivery and seller rating, and can be paid in cash or with a Bank of
  Cyprus smart loan (§1). The purchase is placed through the partner API and audited. The marketplace is a mock
  until the Jinius API is shared.

**API** (customer side, `app/routers/opportunities.py`, prefix `/opportunities`):
- `GET /opportunities` lists open opportunities for this business; `GET /opportunities/{id}` one of them.
- `POST /opportunities/{id}/accept` (consent) sends it to Jinius.
- `POST /opportunities/{id}/confirm` takes an order Jinius approved: its cash flows join the forecast (audited).
- `POST /opportunities/{id}/dismiss`
- `GET /marketplace/search?q=&workspace=personal|business&max_cents=` returns Jinius Marketplace listings.
- `GET /marketplace/listings/{id}/instalments` is the read-only "Pyxis suggests" line on a listing ("Spread it
  over 6 months for €133 a month: you can afford it"): a quote worked out and not saved, `available: false`
  when instalments don't fit.
- `POST /marketplace/orders` `{listing_id, pay_with: "cash" | "loan" | "instalments", application_id?}` places
  the order (cash moves from the personal account; a loan needs an accepted application). Webhook `order.placed`.
- `POST /marketplace/checkout` `{listing_id, quote_id, option_id, consent: true, lang}`: "Pay in 3, 6 or 12
  instalments with Bank of Cyprus" in one tap after the quote. The application goes to the BoC queue (instant
  decision on demo data), the offer is accepted (instalments join the upcoming payments) and the order is
  placed; the merchant is paid in full upfront by the bank. Audited.
- `GET /marketplace/orders` lists the person's orders.

## 3. Partner APIs and portals (what Bank of Cyprus and Jinius connect to)

A separate, authenticated API so the bank's and Jinius's systems receive everything automatically:

- **Prefix** `/partner/v1`. **Auth:** header `X-Partner-Key`, one key per partner (`PARTNER_BOC_KEY`,
  `PARTNER_JINIUS_KEY` in `.env`; dev defaults in `.env.example`, never real secrets). Each key only sees its own
  partner's queue. Every partner read and write is audited (`actor=partner:boc` / `partner:jinius`).
- **Bank of Cyprus:**
  - `GET /partner/v1/boc/applications?status=` lists applications.
  - `GET /partner/v1/boc/applications/{id}` returns the full application: customer consent, purpose, amount,
    risk grade and factors, projections, the pack.
  - `GET /partner/v1/boc/applications/{id}/pack.pdf`
  - `POST /partner/v1/boc/applications/{id}/decision` `{decision: "preapproved"|"conditional"|"declined",
    amount_cents, term_months, apr, conditions[], expires_at, reason}`
  - **Webhooks (optional):** `POST` to a configured `PARTNER_BOC_WEBHOOK_URL` when an application arrives,
    signed with HMAC-SHA256 over the body using the partner key.
- **Jinius:**
  - `GET /partner/v1/jinius/opportunities`
  - `GET /partner/v1/jinius/opportunities/{id}`
  - `POST /partner/v1/jinius/opportunities/{id}/assessment` `{decision: "approved"|"needs_info"|"declined",
    terms?, reason}`
  - `GET /partner/v1/jinius/orders`
  - `POST /partner/v1/jinius/orders/{id}/status`
- **Only what the customer consented to:** no extra personal data, ID numbers or full statements; summaries and
  the pack only.
- **Mock decisions:** in demo mode an automatic decision engine answers within a few seconds (rules on the risk
  grade), so the demo flows end to end. The portals can also decide by hand.
- **OpenAPI:** the partner API is grouped under a "Partner API" tag in `/docs`, and a short
  `docs/partner-api.md` explains it with curl examples.

**Portals (web):** `/partner/boc` and `/partner/jinius`. These are separate from the customer app, with their own
minimal header and no customer sidebar, and you sign in by entering the partner key (kept in sessionStorage). Each
is a queue with filters, a detail view (risk grade, factors, projections chart, pack download), and decision
buttons. A clear label says "Partner portal (demo)". Designed for a credit officer or a Jinius operations person:
dense and fast.

## 4. Funding: cash or loan, and can I hire?

The Funding agent (`app/funding/`, `app/routers/funding.py`, web `/funding`) compares paying cash with
borrowing from Bank of Cyprus on the business's own 12-month cash path. GETs are read only and need the
business connection (`409` otherwise). `purchase` is `oven` (the demo's deck oven) or `custom` (with `label`,
`amount_cents` and optionally `date`).

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/funding/compare?purchase=&label=&amount_cents=&date=&salary_cents=&lang=` | Cash or loan side by side over 12 months: lowest point each way, cost of the loan, what the kept cash can do, and Pyxis's recommendation |
| GET | `/funding/hire?salary_cents=&with_oven=true` | Can I hire a baker? Cost with Cyprus employer contributions (indicative), extra sales, payback, cash needed |
| GET | `/funding/nudge?context=&label=&amount_cents=&date=` | One "Pyxis suggests" line for the oven (Inventory, growth plan) or a "Can I afford it?" of €1,000 and up: `{show, text, text_el, href}` |
| GET | `/funding/agent` | The Funding agent's current proposal for the oven (worked out now, not stored), or null |
| POST | `/funding/accept` | `{purchase, label?, amount_cents?, date?}`: the owner accepts the advice. Stored as the Funding agent's proposal and approved (audited), and a guided plan is created ([guided-plans.md](guided-plans.md)). The loan itself still needs pre-approval and consent (section 1) |
| GET | `/funding/check-in` | A month after the purchase: real card sales against the plan (`no_plan` / `waiting` / `ready` with `actual_month_cents`, `planned_month_cents`, `on_track`). Nothing changes |

## iOS

The app shows the customer side: the loan quote, risk, consent, application status, accept; opportunities;
Jinius Marketplace offers in personal purchases. There are no partner portals on iOS.

# What to build next, by client

The clients are the prize-givers: **Bank of Cyprus** (main prizes), **Jinius** (+€2,000), the **Nicosia
Municipality** (+€1,000), and **JCC** (a 3-year fee waiver for the winner). Facts and sources are in
`docs/api-landscape.md`. Effort assumes the code freeze on Sunday 29 November at 15:30.

Legend: **S** = under 2 hours · **M** = half a day · **L** = more than a day (pitch and roadmap only).

## What each client wants to see

| Client | What they want | What we already show |
| --- | --- | --- |
| Bank of Cyprus | Wide use of its API store, the paid B2B products, lending leads, deposits | PSD2 accounts live in the sandbox, a signed mass payment, a bridge loan, a growth loan, statement upload |
| Jinius | Businesses onboarded, invoices exchanged and paid through it, public-sector volume | Invoices, bills and sales, plus Tenders and Marketplace in the growth plan (all demo data: no public API) |
| Nicosia Municipality | Its own open data used, and a dashboard built for the Municipality | City events, footfall, a street-level view (sample data today) |
| JCC | New merchants and payment volume | A "Pay this invoice" link (stub) |

## Bank of Cyprus

Every one of these runs on sandbox operations we haven't called yet. The specs are public on the portal.

| # | Idea | Bank of Cyprus API | Why the bank cares | Effort |
| --- | --- | --- | --- | --- |
| B1 | **Standing orders for savings goals.** "Put €150 a month towards the safety net" creates a real standing order after a tap. | Standing orders (daily to annual) | Recurring deposits and sticky customers | S |
| B2 | **Pay bills from the calendar.** Electricity, water, phone and municipal bills become one-tap utility payments. | Utility bill payments (biller list, `billNumber`) | Payment volume through BoC instead of cash | S |
| B3 | **"Can I cover it?" before every payment.** Check the account can cover a payment before the agent proposes it. | Funds check ("can this account cover X") | Fewer bounced payments, so less risk | S |
| B4 | **Payroll run.** The 13th salary in December goes out as a group payment, timed by the Payments agent. | Group / payroll payments | The paid B2B product | M |
| B5 | **Cancel a scheduled batch.** If a customer pays late, the agent proposes delaying the supplier batch, and BoC cancels the pending one. | Cancel a pending B2B payment | Shows full control of B2B payments | S |
| B6 | **Act for several companies.** One owner, two businesses (the bakery and a kiosk), switched from the header. | B2B Customer API | Corporate clients with several entities | M |
| B7 | **Loan facts in the forecast.** Real interest rate, next instalment date and remaining instalments taken from the account. | Loan fields on accounts | A better lending view | S |
| B8 | **Sign in with Bank of Cyprus.** Replace "connect" with the bank's own login. | OpenID Connect (production only) | Trust: the bank's own login | Roadmap |
| B9 | **Lender pack.** One PDF with the forecast, the plan, the audit trail and Jinius invoice history, sent to a business banker with the loan application. | Reports PDF plus the growth application | Faster, better-documented loan decisions | S |

Pitch line: *"Pyxis uses eleven Bank of Cyprus operations, not two."*

## Jinius

There is no public API. An API is sold on Jinius's higher plans, from about €50 a month, so ask the
organisers for hackathon access on site. Everything below is built behind our existing `JiniusClient` interface, so it switches on the day
the API arrives.

| # | Idea | Why Jinius cares | Effort |
| --- | --- | --- | --- |
| J1 | **"Get paid by the government in 20 days."** Public-sector customers are paid within 20 days for invoices sent through Jinius, so Pyxis spots Maria's slow public customers (the school) and proposes sending their invoices through Jinius. The forecast shows the cash arriving sooner. | Public-sector e-invoicing volume, its flagship | S |
| J2 | **Onboard suppliers to Jinius.** When Maria pays a supplier who isn't on Jinius, the Procurement agent proposes inviting them, with a ready-made invitation. | New businesses on the network | S |
| J3 | **Tenders, end to end.** A quote request goes out through Jinius Tenders, replies come back, and Pyxis compares them on price and quality, then proposes the winner. | Tenders Management usage | M |
| J4 | **A Marketplace shop in one tap.** The growth plan's "sell on Jinius Marketplace" creates a draft shop with her products and Christmas boxes. | Merchants and Marketplace volume | M |
| J5 | **A Jinius activity panel.** One screen showing what flows through Jinius: invoices sent, paid and overdue, tenders and marketplace sales. | Visibility for the judges | S |

Pitch line: *"Jinius is how Maria gets paid, buys and grows."*

## Nicosia Municipality

Use the Municipality's **real** data. These sources are all free and live today:
- the events RSS (14 real events between 26 November and 10 December)
- Waze road closures through traffic4cyprus (34 closures in Nicosia today)
- bus timetables, live bus positions, bike-share stations, air quality and the weather forecast
- CYSTAT tourist arrivals and retail turnover

Two of the Municipality's IT people are mentors at the hackathon: ask them for the parking and footfall feeds.

| # | Idea | Why the Municipality cares | Effort |
| --- | --- | --- | --- |
| N1 | **Real events and closures move the forecast.** Replace the sample data with the live events RSS and Waze closures, saved locally with the source and date. | Its own open data, visibly used | S |
| N2 | **Roadworks simulator** (being built). Move the works and see how many businesses stay above their cash buffer. | A planning tool for the city | M |
| N3 | **Pay the city.** Municipal bills in the money calendar, paid through JCCsmart (the Municipality is already a biller) or e-Lefkosia. | Fewer late municipal payments | S |
| N4 | **"Economic pulse of Nicosia".** A weekly, anonymised report on business cash health by street, for businesses that opt in. Streets with fewer than 5 businesses are hidden. | Policy evidence it can't get today | M |
| N5 | **Footfall-based parking pricing.** Recommend parking prices per area from footfall, events and closures. This matches a published sub-theme word for word: "Automated parking pricing based on traffic data". | A published challenge, answered directly | M |
| N6 | **Weather-aware forecast.** Rain on a market weekend lowers expected sales, using the Met Department's 5-day forecast. | Its data plus national open data | S |
| N7 | **Bus and bike nudges for households.** "Taking the bus twice a week saves €40 a month", from bus timetables and bike-share stations. | Mobility goals | S |

Pitch line: *"City data that moves money: for the shop, the bank and the city."*

## JCC

| # | Idea | Why JCC cares | Effort |
| --- | --- | --- | --- |
| C1 | **Real pay links in reminders.** Collection reminders carry a real JCC test-gateway payment link, so the customer can pay by card, Apple Pay or Google Pay. Needs a free self-service sandbox sign-up, which you have to do. | New payment volume | S, once you sign up |
| C2 | **QR at the counter.** A permanent QR code for walk-in catering orders. | New merchants | S |

## Across all clients

| # | Idea | Effort |
| --- | --- | --- |
| X1 | **A language model as the default assistant on stage** (e.g. Claude or a local model), once it is set up. Open conversation in Greek, with the rules engine as the fallback. | S |
| X2 | **Re-record the backup demo video** with the new growth ending. | S |
| X3 | **iOS:** let the bank login return to the app (the API needs to accept a return address), and add the screens still missing. | M |
| X4 | **Multi-tenant accounts** (log in, one business per user) to move beyond the single shared demo. | Roadmap |

## Recommended order before the freeze

1. **N1:** real Nicosia events and closures. This makes the smart-city story true.
2. **J1:** the government-pays-in-20-days nudge. Strong for Jinius and quick to build.
3. **B1, B2 and B3:** standing orders, bill payments and funds checks. Three more real Bank of Cyprus operations.
4. **N3:** pay the city through JCCsmart. Touches three clients at once.
5. **N5:** parking pricing, which matches a published sub-theme word for word.
6. **B9:** the lender pack.
7. **X2:** re-record the backup video, last of all.

## Questions to ask on site

The full list of 17 is in `docs/api-landscape.md` §6. The ones that matter most:
- Where is the Jinius API, and can we get hackathon access?
- How do we approve a mass payment in the sandbox?
- Can the Municipality's IT mentors give us the Smart Parking and footfall feeds?
- Is a JCC sandbox account available for teams?

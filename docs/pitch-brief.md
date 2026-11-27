# Pyxis: the compass for your money

> **An AI finance team for Cypriot small businesses and their owners.**
> It sees a cash crunch two months early, closes it, and then helps the business grow,
> with Bank of Cyprus and Jinius.

*BoC Fintech Hackathon 7.0 · Nicosia, 27–29 November 2026 · open source (CC BY-SA 4.0)*

*Pyxis (πυξίς) was the ancient Greek box for valuables, and is the root of πυξίδα, "compass".*

---

## The problem

Most Cypriot businesses are micro businesses. **Nobody there is the finance team**: the owner does the books
after closing time.

Their cash problems rarely come from a bad business. They come from **timing**. A VAT payment, a big supplier
order and two customers who haven't paid land in the same week. The owner finds out when a payment bounces,
and by then the only options are expensive or embarrassing.

The bank finds out even later, when the account is already overdrawn.

## The solution

Pyxis connects to the owner's Bank of Cyprus account (Open Banking) and to Jinius, where the invoices,
supplier bills and sales live. Then it does five things:

| | What Pyxis does |
| --- | --- |
| **Sees ahead** | A 90-day cash forecast built from the owner's own history. The shortfall is marked in red and every euro is explained. |
| **Acts** | Agents propose the fix: chase late invoices, time supplier payments, set VAT aside. The owner approves with one tap. |
| **Bridges** | If a gap remains, Bank of Cyprus offers to cover it, sized to the gap and paid out before it hits. |
| **Grows** | A growth plan: new equipment on a loan that pays for itself, a shop on the Jinius Marketplace, and cheaper suppliers of the same quality through Jinius Tenders. |
| **Talks** | "Ask Pyxis" in Greek or English, typed or spoken. It answers from the owner's own numbers and prepares the next step. |

**The growth plan in numbers** (demo bakery; estimates from her own data, every assumption can be changed on
screen):

| Lever | Product | Extra cash in year 1 |
| --- | --- | --- |
| A new energy-efficient oven (€6,500) | Bank of Cyprus equipment loan: 48 months, €155 a month | €9,179 |
| A Jinius Marketplace shop (catering trays, Christmas boxes) | Jinius Marketplace | €7,021 |
| Same-quality cheaper suppliers | Jinius Tenders | €5,957 |
| **After loan repayments** | | **+€20,448 in year 1; the oven pays for itself in 9 months** |

For the bank, in the demo (after the plan and the €1,500 bridge): €8,000 of new lending (the €6,500
equipment loan plus the bridge), with repayments covered 13 times over by the extra cash, €1,013 of interest
income, the extra cash kept in deposits, and €9,900 of payments through the Jinius Marketplace. (Before the
agents' plan, the bridge would have to be €10,500: €17,000 of lending and €1,353 of interest. The free fixes
come first, so the bank lends less, at lower risk.)

**The same compass works at home.** One switch takes the owner to their personal money: spending, money
Pyxis found to save, a safety net, goals and an investing plan.

## The value proposition

| For | Value |
| --- | --- |
| **The business owner** | Know 60 days ahead, fix it in one tap, and grow. No finance degree needed, in Greek. |
| **The household** | Money found and saved without effort (€1,914 a year in the demo), a safety net and a simple investing plan. |
| **Bank of Cyprus** | Qualified lending leads at the moment of need, sized to the real gap. Lower risk because it sees the cash flow. Plus deposits, investment flows and clients who stay. |
| **Jinius** | A reason for every small business to run its invoices, tenders and online shop on Jinius. |
| **Customers and suppliers** | Get paid on time, through JCC pay links and scheduled Bank of Cyprus batch payments. |

> **Every feature ends in a Bank of Cyprus product, and each one is offered only when it helps the customer.**

## Why it's different

1. **It acts, not just reports.** Dashboards tell you that you're short. Pyxis closes the gap, and every
   action waits for the owner's approval and is written to an audit log.
2. **From survival to growth.** Free fixes come first, a bridge loan covers what's left, and then a growth plan
   shows how a loan pays for itself.
3. **Built for Cyprus.** Greek first, voice input, the Cyprus VAT calendar and the 13th salary. It runs on
   Bank of Cyprus's own APIs and on Jinius.

## How Jinius is used

| Step | Jinius service |
| --- | --- |
| Know | Invoices, supplier bills and sales feed the forecast |
| Get paid | Payment reminders link to an invoice the customer can pay online |
| Buy smarter | Same-quality cheaper suppliers, with quote requests sent through **Jinius Tenders** |
| Grow | A **Jinius Marketplace** shop as a new sales channel |
| Borrow | A verified invoice history behind the lending decision |

## The demo: Maria's bakery (3 minutes)

**The story: Pyxis turns a cash squeeze into growth the bank funds.**

1. Maria connects her Bank of Cyprus account.
2. Pyxis shows it in November: **"You'll be €8,897 short on 12 February."** And why: it's growth, not
   decline. December is her best month (+32%), Fridays and Saturdays bring 35% of the week's sales and are
   limited by her oven, and the quarterly flour order and VAT fall due before her customers pay.
3. Her agents propose a plan. She approves it in one tap, and the gap shrinks to under €1,000.
4. Bank of Cyprus covers the rest. Cash stays above zero.
5. **Now grow.** The chart switches to the next 12 months, and Pyxis offers the Bank of Cyprus growth package:
   a €6,500 equipment loan for a new oven, a Jinius Marketplace shop and Jinius Tenders suppliers.
   +€20,448 in year 1 after repayments; the oven pays for itself in 9 months; repayments covered 13×.
   She applies in one tap, the growth line turns solid and rises, and the win-win shows who gains:
   her, Bank of Cyprus and Jinius.
6. She asks out loud, in Greek: *"Πώς μπορώ να αναπτυχθώ;"* (or about the oven) and Pyxis answers from the
   same numbers.
7. The audit trail shows every action, by her or an agent.

> *"Maria found out in December, not February."*

## Trust and safety

- **Proposals, not actions:** nothing moves without the owner's tap.
- **An append-only audit log,** enforced by the database.
- **Revocable Open Banking consent;** no bank tokens stored.
- **Explainable numbers:** every forecast item shows its source.
- **The demo works offline:** everything falls back to demo data if the Wi-Fi fails.

## Business model

- A monthly fee per business, bundled free for Bank of Cyprus clients.
- Free for households.
- The real revenue is the bank's: loans, deposits and investment products offered at the right moment, at a
  low cost to win each customer.

## Answers to likely objections

**"Isn't this just a way to sell loans?"**
No. Pyxis tries everything that costs nothing first: chase invoices, time payments, set VAT aside, switch
suppliers. A loan is suggested only for the gap that remains, or for an investment that shows it can repay
itself.

**"Is the data safe?"**
Consent is through Bank of Cyprus Open Banking, it can be revoked in one click, and Pyxis never stores bank
tokens. Every action is audited.

**"Is the forecast accurate?"**
It's built from the business's own transactions and invoices, with seasonality and the Cyprus tax calendar,
and every number can be traced to its source.

## How it's built

- **Web:** Next.js (English and Greek, accessibility-tested).
- **API:** FastAPI and Postgres.
- **Bank:** Bank of Cyprus PSD2 and B2B payment APIs (sandbox).
- **AI:** Jinius integration, plus an assistant that works offline and can use Claude when a key is set.
- **Tests:** automated tests cover the whole demo.

## Roadmap

| When | What |
| --- | --- |
| Q1 2027 | Pilot with 20 Nicosia businesses on live Open Banking and the live Jinius API |
| Q2 2027 | Multiple users per business, mobile app, more sectors |
| Q3 2027 | Real lending decisions and an in-app loan journey |
| Q4 2027 onwards | Every Bank of Cyprus business client |

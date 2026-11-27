# Why Bank of Cyprus and Jinius need Pyxis

> **One line:** Pyxis turns every small business's cash flow into a reason to borrow, save, pay and invoice
> through Bank of Cyprus and Jinius, at the moment it matters and with lower risk.

Demo figures come from Maria's bakery and are labelled as such. Scale figures are illustrations, not forecasts.

---

## The problem the bank has (not the business)

1. **The bank finds out too late.** A small business's trouble shows up as an overdraft, a bounced payment or a
   missed instalment. By then the only products left are expensive, risky or both. Cyprus learned the
   cost of late warning in the last decade: preventing bad loans is worth more than collecting them.
2. **Micro businesses are too small for a relationship manager.** Most Cypriot firms have fewer than 10 people.
   A banker can't call each one every month, so the bank sees transactions but not intentions.
3. **Lending to them is hard to size.** Banks must assess the ability to repay from cash flow; the EBA's
   loan-origination guidelines ask for exactly that. For micro firms the evidence is thin, so either the
   bank says no or the business borrows the wrong amount.
4. **Customers are leaving for apps.** Neobanks and accounting tools sit between the bank and its customer. Whoever
   owns the daily view of cash owns the relationship.

## What Pyxis gives Bank of Cyprus

| Value | How Pyxis delivers it | In the demo |
| --- | --- | --- |
| **Lending at the right moment** | The forecast sees the gap 60–75 days ahead. The free fixes go first: chase invoices, time payments, set VAT aside. The bank then offers exactly what's left, before the shortfall happens | A €1,000 bridge, paid out before 17 February |
| **Growth lending, not rescue lending** | The growth plan shows a loan that pays for itself: an oven plus a Jinius Marketplace shop | A €6,500 equipment loan, 12.2× repayment cover, paid back in 9 months |
| **Lower risk** | Underwriting on a live 90-day forecast and a verified Jinius invoice history, not last year's accounts. Early warning on every connected business | A lender pack PDF with the forecast, plan, audit trail and on-time payment history |
| **Fewer bad loans** | The same early warning that finds the gap stops it becoming arrears. Agents keep customers paying and suppliers timed | The gap shrinks from €4,607 to €668 before any loan |
| **Payments volume through BoC APIs** | Supplier runs as B2B mass payments, payroll as group payments, utility bills, standing orders. The B2B APIs are paid products | Live sandbox: signed mass payment, €8,000 payroll to 6 people, water and CYTA bills |
| **Deposits and savings** | The extra cash the growth plan creates stays at the bank; the personal side moves idle cash to savings and goals by standing order | €19,087 more kept in year one; €1,914 a year found for the household |
| **Investment products at the right moment** | When a household has spare cash, Pyxis matches it to a risk profile and BoC products (labelled "not advice") | Cautious / balanced / growth plan on the Invest page |
| **A relationship manager for every micro business** | The assistant answers in Greek or English, by voice, from the customer's own numbers, and prepares the bank's next product when it fits | "Μπορώ να αγοράσω φούρνο 3.000 ευρώ;" answered with the growth package |
| **Digital engagement and primary-bank status** | A reason to open the bank's channel every day: decisions to approve, not statements to read | The CFO briefing on Home |
| **API store adoption** | Pyxis uses about a dozen BoC operations (accounts, balances, statements, funds check, mass and group payments, standing orders, utility bills, cancellations, loans, signing) | All recorded live in `docs/api-notes.md` |

**For the bank, in one sentence:** Pyxis is a lending, payments and deposits channel that sells only when it helps,
which is why customers trust it and risk falls.

*Illustration (not a forecast):* if 1,000 BoC business clients used Pyxis and one in ten took a
growth loan like Maria's, that's €650,000 of new, well-covered lending, plus a bridge line for the rest when
they need it. Every business also routes its supplier, payroll and bill payments through the bank's paid APIs.

## The problem Jinius has

1. **A network is only as valuable as its active members.** Jinius needs businesses to send invoices, run
   tenders and sell on the Marketplace, not just sign up.
2. **E-invoicing is becoming mandatory.** The EU's "VAT in the Digital Age" package makes structured
   e-invoicing the norm for cross-border B2B, with digital reporting from 2030. Small firms need a reason to
   move before they are forced to.
3. **Suppliers onboard one by one.** Each new business on Jinius usually needs a person to convince it.

## What Pyxis gives Jinius

| Value | How Pyxis delivers it | In the demo |
| --- | --- | --- |
| **A reason to send invoices through Jinius** | Pyxis shows the effect on cash: public bodies pay Jinius e-invoices within 20 days, so the forecast moves when you switch | The school's invoice is moved to Jinius e-invoicing and arrives sooner |
| **Network growth without a sales team** | The Procurement agent invites suppliers who aren't on Jinius, with the invitation already written | Troodos Dairy and Kition Oven Services invited |
| **Tenders volume** | Every same-quality cheaper supplier Pyxis finds becomes a Jinius tender; replies come back and Pyxis recommends the winner | Flour: Akamas Mills at €22.40 saves €2,664 a year |
| **Marketplace merchants and sales** | The growth plan includes a Jinius Marketplace shop and drafts it in one tap | €9,900 of marketplace payments in year one |
| **Payments on its rails** | Pay links in reminders and the counter QR route customer payments through Jinius and JCC | Ledra Avenue Hotel pays €1,920 by test card |
| **Data that makes Jinius sticky** | The forecast is better with Jinius invoices and bills, so businesses keep them there | Invoices, bills and sales feed every page |
| **Public-sector adoption** | Pyxis makes the government's 20-day promise visible to the businesses it benefits | The "Through Jinius" page shows the promise date per invoice |

**For Jinius, in one sentence:** Pyxis is the reason a small business runs its invoices, tenders and shop on
Jinius, because it can see what each one does to its cash.

## What the business gets (why it works for everyone)

The business gets a finance team it could never afford: it sees the squeeze 60 days early, fixes it in one
tap, buys smarter and grows with a loan that pays for itself. Because the free fixes always come first and every
action needs the owner's approval, the bank's and Jinius's products arrive as help, not as selling. That is
what makes the model last.

## Cash or loan? Keep your cash working

Small businesses pay cash for equipment because a loan feels like a risk. Often the cash was the more valuable
thing: it was what let them hire, take an order that needs ingredients up front, or get through a slow month.
Pyxis's Funding agent compares the two honestly, on the business's own 12-month cash path (`/funding`):

- **Pay cash:** the lowest point with the purchase, what it blocks ("you couldn't afford a second baker until
  March", "your safety net would be under one month of fixed costs") and the cash at year end.
- **Borrow from Bank of Cyprus:** the monthly payment and total interest, and the best thing the kept cash can do:
  hire an extra employee (cost with Cyprus employer contributions and the 13th salary, payback, cash needed), keep
  the buffer for the February squeeze, a Jinius order, or a BoC deposit.
- The engine recommends the loan **only when the kept cash earns more than the loan costs** (net of what is still
  owed); otherwise it says "pay cash". One line each says what the business gains and what the bank earns.
- Accepting creates a **guided plan** (`docs/guided-plans.md`): pre-approval, accept the offer, order the oven on
  Jinius, book installation, post the job ad Pyxis wrote, add the baker to the BoC payroll, invite them to Pyxis
  and a free BoC salary account, and a check-in a month later.

| | Maria's bakery | Bank of Cyprus |
| --- | --- | --- |
| The oven (after the plan and the bridge, demo figures worked out live) | Pays €155 a month, hires a second baker in January instead of March, and keeps **€534 more** by year end after interest | A €6,500 equipment loan, **€957 interest** over 48 months, a new salary account and a bigger payroll payment |

**For the bank, in one sentence:** Pyxis turns "I'll pay cash" into a well-covered equipment loan, a new hire on
the BoC payroll and a new salary account, and says "pay cash" when that is better, which is why owners trust it.

## The win-win in the demo

| | Maria's bakery | Bank of Cyprus | Jinius |
| --- | --- | --- | --- |
| February | No shortfall | A €1,000 bridge at the right moment, low risk | Faster collections through e-invoicing |
| Year one | +€19,087 after repayments, an oven of her own | €7,500 lending at 12.2× cover, €995 interest, deposits kept | A new merchant, €9,900 marketplace payments, tenders and invitations |
| Every day | Decisions, not spreadsheets | A trusted daily channel | Active use of the network |

## Lines for the pitch

- *"Banks find out when the payment bounces. With Pyxis, Bank of Cyprus finds out in December, and helps."*
- *"Every feature ends in a Bank of Cyprus product, and each one is offered only when it helps."*
- *"Jinius isn't a plug-in here: it's how Maria gets paid, buys and grows."*
- *"The cheapest bad loan is the one that never happens."*
- *"Pay cash for the oven and you can't hire until March. Borrow, and the baker starts in January: Maria keeps
  more, the bank earns the interest, and Pyxis says so in one line each."*

## Sources

- EBA Guidelines on loan origination and monitoring (EBA/GL/2020/06), in force since 30 June 2021: assessing the
  borrower's ability to repay from cash flow.
- EU "VAT in the Digital Age" (ViDA) package, adopted in 2025: e-invoicing and digital reporting for
  intra-EU B2B from 2030.
- Jinius public-sector e-invoicing and the 20-day payment priority: see `docs/api-landscape.md` §2.
- Bank of Cyprus API operations used: `docs/api-notes.md`, `docs/boc-api-reference.md`.

## Personal side: what it brings

The personal side turns each small business into a door to the people around it. Every item below is an action
the customer takes, worded as their benefit, behind one tap, audited, and tracked as a guided plan
(`docs/guided-plans.md`). The assistant suggests each one in both engines, and Pyxis surfaces it unprompted where it
fits (after payroll, on a Jinius listing, on the personal home).

| Feature | What the customer gets | What Bank of Cyprus gets | What Jinius gets |
| --- | --- | --- | --- |
| **Staff get Pyxis free** (`/staff`, `/join/<code>`) | The owner gives every employee a free personal Pyxis and a free BoC salary account (no fee for a year, salary a day earlier, €25 welcome bonus; illustrative figures in `api/app/staff/incentives.py`). Only names and a phone or email are shared, never salaries | New salary accounts with the salary already flowing in, through the owner's group payment; the next payroll pays each new account automatically. "Payroll fees waived at 4+ staff" (indicative) keeps the owner banking with BoC | Every employee becomes a Pyxis user who can buy on the Jinius Marketplace |
| **Buy now, pay with Bank of Cyprus** (any Jinius listing, the assistant) | 3, 6 or 12 instalments (3 and 6 interest-free), approved instantly from their own cash flow, with the grade in one sentence. Never offered at grade D or E: Pyxis suggests saving and paying cash later, or a smaller item | Short, well-sized consumer credit at the point of sale, in the partner queue automatically, decided on live cash-flow data | The merchant is paid in full upfront by BoC ("Paid in full by Bank of Cyprus" on the order), so bigger baskets with no credit risk |
| **Big goals → mortgage and car leads** (`/personal/goals`) | A home or car target: the deposit (20%, indicative), a monthly saving by BoC standing order, and a readiness score with a date ("Ready for a Bank of Cyprus mortgage pre-approval in about N months") | Standing-order deposits for years, then a pre-qualified mortgage or car-loan application with the savings history in the pack, at the moment the customer is ready | Car and home purchases later flow through Jinius sellers |

In the demo (numbers from the API): Maria's six staff are on the payroll, two already bank with BoC; a €799 phone
on Jinius fits in 6 interest-free instalments of €133 at grade A; a €220,000 flat in Strovolos needs a €44,000
deposit, saved at what the household can carry each month.

**Pitch lines**

- *"Every small business brings its staff."*
- *"Buy it on Jinius today: the shop is paid in full by Bank of Cyprus, you pay in instalments you can afford."*
- *"Pyxis tells you the month you'll be ready for your mortgage, and Bank of Cyprus is there that month."*

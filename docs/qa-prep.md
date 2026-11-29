# Q&A prep: the judges' questions

For the Q&A after the 4-minute pitch. The committee includes Bank of Cyprus, Microsoft, the University of Cyprus,
JCC, Cytabusiness, Jinius, Kyndryl, IBM and Crowdpolicy, plus the Jinius and Nicosia Municipality side prizes
(`docs/winning-plan.md`). Q&A length is still to be confirmed on site.

**How to answer:** say the answer first, in two or three sentences. Show the screen or the slide only if they want
proof. Name the limit before they find it: an honest "that part is mocked today" earns more trust than a
smooth answer that falls apart. Every demo figure below was read from the running app (`MOCK_MODE`, demo pinned
to 27 Nov 2026) on 28 Nov and is locked by `api/tests/test_forecast.py` and `api/tests/test_growth.py`.

**The one-line honesty statement** (use it when anyone asks "what's real?"): *"The bank side is real sandbox
calls. Maria's bakery is a made-up business, built so the story is the same every time. The loan decision is a
rules engine standing in for the bank, and the city data is a sample shaped like Nicosia's open data."*

---

## Bank of Cyprus: lending and risk

### 1. "Isn't this just a way to sell loans?"
No. The free fixes always come first: chase the late payers, move a payment within its terms, set VAT aside.
In the demo they shrink Maria's gap from €4,607 to €668, so the bridge is €1,000 instead of €5,500. "Cash or
loan?" recommends a loan only when the kept cash earns more than the loan costs, and it says "pay cash" when that
is better.
- **Show:** Cash flow → Pyxis's plan (the effect of each step), then `/funding` ("Cash or loan?"). Appendix slide
  "Unit economics" notes: €5,500 without the plan, €1,000 with it.
- **Honest limit:** our revenue share grows with lending, so the incentive is real. The guard is in the code
  (`test_recommends_cash_when_the_kept_cash_has_no_better_use`), not just in our intentions. The bank should audit
  that rule before a pilot.

### 2. "What if the forecast is wrong?"
It's built from the business's own transactions, invoices and bills, plus Cyprus rules (VAT on the 10th of the
second month, the 13th salary), and every euro on the chart shows where it came from. It runs again every day, so
a wrong guess is corrected weeks before it matters, and the bridge is sized with a margin (€1,000 for a €668 gap).
Pyxis never moves money on a forecast: it proposes, the owner decides and the bank applies its own credit rules.
- **Show:** Cash flow → the list of expected payments with their source; add a what-if and watch the lowest point
  move.
- **Honest limit:** we have no measured accuracy yet. Revenue is Holt-Winters on six months of demo history with a
  hand-set bakery seasonality prior (`api/app/forecast/engine.py`), there are no confidence bands, and there's no
  backtest on real SMEs. Measuring accuracy is the first job of the pilot.

### 3. "12× repayment cover sounds too good. How is it worked out?"
It's the growth plan's extra cash in year one (€20,795) divided by the oven loan's repayments in that year
(€1,709). The oven alone brings €9,190, about 5× its repayments. The rest comes from the Jinius shop and cheaper
flour, which don't need the loan.
- **Show:** Now grow → the growth card (each step's gain separately); `GET /financing/growth`.
- **Honest limit:** the gains are assumptions about this bakery: an 8% weekend uplift from the oven, about €825 a
  month of marketplace sales and the flour tender price. Only the 12.2× counts the extra cash from all three steps.
  Lead with "the oven pays for itself in 9 months", which is the oven on its own.

### 4. "Who makes the credit decision, and who carries the risk?"
The bank does. Pyxis grades the application A to E from the cash-flow forecast (it refuses to send an E). It sends
a lender pack with the forecast, the plan, the audit trail and the payment history to the bank's queue through the
partner API, and the bank decides in its own systems. Pyxis never lends and never holds money.
- **Show:** `/partner/boc` (the bank's queue and the decision buttons); the lender pack PDF from Financing.
- **Honest limit:** the decision in the demo is a **rules mock**. A submitted application is approved automatically
  after about 4 seconds unless someone decides it in the bank portal. The 6.9% APR and the terms are indicative, not
  BoC's pricing.

### 5. "Can a business game the numbers?"
The forecast prefers bank data that comes through Open Banking consent, which the owner can't edit. Invoices come
from Jinius, where a public body or a customer has to accept them. And the bank already holds the same account data
itself, so it can check the pack against its own records.
- **Show:** Settings (connections); the lender pack.
- **Honest limit:** no fraud detection, no KYC and no AML checks today. Uploaded statements (CSV/OFX) feed the
  forecast like bank data, and the pack doesn't yet flag which figures came from an upload. The bank's own
  onboarding stays the source of truth.

## Bank of Cyprus: digital and APIs

### 6. "What's real and what's mocked in the demo?"
On stage the demo runs on demo data (`MOCK_MODE`) so Wi-Fi can't break it. Separately, the whole flow has run live
against the BoC sandbox. That covers consent, accounts, balances, statements, signed mass payments with their status,
payroll, utility bills, standing orders, the funds check, cancelling a payment and loan facts: 18 endpoints, all
recorded in `docs/api-notes.md`.
- **Show:** `docs/api-notes.md` (the tables at the top); if there's time, the live-sandbox variant (`MOCK_MODE=false
  BOC_STORY=overlay`, test login 999999 / 112233, about 20 seconds).
- **Honest limit:**
  - **Mocked:** loan decisions (rules), Jinius invitations, Tenders and creating a Marketplace shop (no API endpoint
    for them), JCC (mock gateway by default, test mode available), the Nicosia footfall and the business cohort
    (sample data). Maria's bakery is synthetic, laid over the real sandbox account in overlay mode.
  - **Not done:** production PSD2 (eIDAS certificates, TPP onboarding), KYC, user accounts. It's a single-tenant
    demo behind basic auth.
  - **Sandbox caveats:** mass payments stay `PDNG` because a 1bank signatory approves them, and standing orders
    return `authCodeNeeded`.

### 7. "How would this go to production with real customers?"
There are two ways. BoC runs Pyxis as its own product inside its channels, or we register as a licensed third party
under PSD2 with eIDAS certificates. The first is faster, and the integration is the same either way. Before any real
data we'd add accounts and roles, a separate database role for the audit log, rate limits, a DPIA and a retention
policy.
- **Show:** `docs/security.md` → "Before going live with real bank data"; `docs/ROADMAP.md`.
- **Honest limit:** none of that production work is done. We sign mass payments with the sandbox signer, not with our
  own seal.

### 8. "Why would Bank of Cyprus pay you instead of building it?"
Speed and focus. This works end to end on BoC's own API store today. It's built around the bank's products: a
bridge sized to the gap, growth loans with a lender pack, payroll and bills on the paid B2B APIs, and salary accounts
for staff. The bank keeps the customer. And because the code is open source (CC BY-SA), BoC never has to build it
from scratch and isn't locked in: it can license it, partner, or run it itself.
- **Show:** `docs/why-boc-and-jinius.md` (the "What Pyxis gives Bank of Cyprus" table); `/partner/boc`.
- **Honest limit:** a bank this size can build anything. Our case rests on time to market and on proving uptake in a
  pilot, which we haven't run yet.

### 9. "Doesn't this compete with the 1bank app?"
No, it adds to it. 1bank shows today's balance and moves money. Pyxis says what's coming and prepares the next
decision, then every payment goes out through 1bank's APIs and waits for a signatory there. It could be a tab in
1bank as easily as a separate app.
- **Show:** appendix slide "Where Pyxis sits".
- **Honest limit:** we haven't designed the white-label version inside 1bank.

## Jinius

### 10. "How do you actually use the Jinius APIs?"
Jinius is where Maria's invoices, supplier bills and marketplace sales come from, and the forecast reads them. The
supplier payment run produces a Jinius remittance advice. A real client for the Jinius Integrations API (OAuth client
credentials, receivable and payable invoices, legal-entity checks, marketplace shops and orders, remittance advice)
ran live against the integration environment on 28 Nov, with the mock behind the same interface.
- **Show:** the "Through Jinius" page; Invoices & bills; `/partner/jinius`.
- **Honest limit:** our test legal entity has no documents yet, so every live list came back empty; on stage the
  invoices and bills are the demo story laid over real calls (`JINIUS_STORY=overlay`). The API has no endpoints for
  supplier invitations, Tenders or creating a Marketplace shop, so those stay mocked (`JINIUS_MOCK_FEATURES`). Every
  live call is in `docs/api-notes.md` ("Jinius integration environment").

### 11. "What does Jinius get out of this?"
It gets active users, not just sign-ups. The forecast shows that a public body pays Jinius e-invoices within 20
days, so owners move invoices there. The Procurement helper invites suppliers who aren't on Jinius yet, every cheaper
supplier becomes a tender, and the growth plan opens a Marketplace shop. For Maria that's €9,900 of marketplace sales
and €2,664 a year saved on flour.
- **Show:** `docs/why-boc-and-jinius.md` ("What Pyxis gives Jinius"); the growth card.
- **Honest limit:** the €9,900 is our assumption for one bakery's shop (about €825 a month), not Jinius data.
  The 20-day priority comes from the government announcement (Cyprus Mail, Oct 2025), not from a contract.

### 12. "Instalments 'paid in full by Bank of Cyprus': who carries that risk?"
The bank does. It's ordinary consumer credit, decided on the buyer's own cash flow. Pyxis offers it only at grade
A to C, and at D or E it suggests saving and paying cash later. The merchant gets paid in full, so Jinius sellers
take no credit risk.
- **Show:** any Jinius listing → "Pay with Bank of Cyprus"; `/partner/boc`.
- **Honest limit:** it's a mock approval with indicative terms. Real consumer credit needs the bank's affordability
  checks and the disclosures the Consumer Credit Directive requires.

## JCC

### 13. "Where does JCC fit?"
In getting paid. Collection reminders carry a JCC pay link, the counter has a QR code, and city fees are paid
through the Municipality's JCCsmart page. In the demo the Ledra Avenue Hotel pays its €1,920 by card, and the
invoice and the forecast update.
- **Show:** an invoice → reminder with pay link → `/pay/...` → the paid invoice; `docs/api-landscape.md` §5.
- **Honest limit:** the default is our own mock gateway, which uses the real API's shapes and a neutral test page.
  A JCC test-merchant mode exists (`JCC_MODE=test`) but needs merchant credentials. No real card money moves.

## Microsoft, IBM, Kyndryl: tech, AI and security

### 14. "How do you stop the AI assistant hallucinating numbers?"
By default the assistant is a deterministic rules engine: it calls the same forecast and finance functions the
screens use, so its numbers match the chart to the cent. When a language model is turned on, it gets read-only tools
and phrases the answer. The action buttons are built by the server from fixed paths, never from the model's text,
and every write still needs the owner's tap.
- **Show:** Ask Pyxis, "What's my lowest point?", then the same figure on Cash flow. `docs/security.md`, third
  review.
- **Honest limit:** with a model on, the wording can still be wrong even when the numbers come from tools.
  Prompt-injection risk is bounded but open (S7.5), and the client should allow-list action paths (S7.6, open).
  If the model takes longer than 8 seconds, the rules engine answers.

### 15. "An AI that moves money: what stops it?"
Agents can only create proposals. Execution happens on one endpoint after an explicit approval, and an atomic status
change stops a double payment. Paid bills are never proposed again, and a failed payment isn't retried
automatically. Every step goes into an audit log that the database itself refuses to update or delete.
- **Show:** Agents → Activity (the audit trail); appendix slide "Trust".
- **Honest limit:** the demo has no user accounts or roles (F1: basic auth in front of a single-tenant demo). There's
  no hash chain on the audit log yet.

### 16. "GDPR and PSD2: consent, and what you share with partners?"
Bank access is PSD2 consent: capped at 100 payments or €50,000, expiring after 180 days, and revocable in one
click. Pyxis stores no bank tokens. Partners only receive what the customer chose to send, such as a loan
application or a lender pack, through an authenticated partner API, and each send is audited. Staff invitations
share a name and a phone or email, never salaries. City views never show a street with fewer than 5 businesses.
- **Show:** Settings (consent scope and expiry, disconnect, download my data); `docs/partner-api.md`;
  `docs/security.md`.
- **Honest limit:** no DPIA, retention policy or processor agreements yet (F16). Personal data does appear in
  proposals and in the audit log. The legal basis for sharing aggregates with the Municipality still needs work.

### 17. "Does it scale? What's the architecture?"
It's a stateless FastAPI service and Next.js over Postgres, with each integration behind an interface (real, sandbox
or mock), running in Docker behind Caddy. The forecast takes milliseconds per business and is pure functions, so it
scales out horizontally. The same API serves the web app, the iOS app and the partner portals.
- **Show:** `docs/architecture.md`, `docs/system-map.md`, the OpenAPI docs at `/docs`.
- **Honest limit:** it's single-tenant today, with one small VM, no queue and no load test. Multi-tenancy is
  roadmap Phase 1.

### 18. "Which AI, where does the data go, and what does it cost?"
The default engine uses no AI provider at all, so it costs nothing and no data leaves the server. A language model
with tool use is optional and model-agnostic: one setting picks Claude, OpenAI, Gemini, Mistral, Groq, OpenRouter or
Azure OpenAI (which a bank can keep in an EU region), or a local model on its own servers (Ollama, LM Studio, vLLM,
llama.cpp), where no data leaves at all.
- **Show:** `docs/assistant-api.md` (the provider table); the `ASSISTANT_ENGINE` and `LLM_PROVIDER` settings.
- **Honest limit:** the providers are wired and tested against mocked APIs; we haven't measured answer quality or
  cost per conversation per model, or set up EU data residency for a hosted LLM. watsonx isn't wired in.

### 19. "How do you know it works?"
The repo has 794 API tests, 204 browser tests (Playwright, with axe accessibility checks in English and Greek on
every page) and 75 iOS tests (48 unit, 27 UI), counted on 28 Nov. The 3-minute demo itself runs as a browser test in
CI, and the live sandbox rehearsal (`web/e2e/live-sandbox.spec.ts`) runs on demand. The security reviews are written up
with fixes and regression tests.
- **Show:** `web/e2e/demo.spec.ts`, `api/tests/`, `docs/security.md`.
- **Honest limit:** all tests run against mocks and recorded sandbox replays. Nothing has been tested with real
  customer data.

## University of Cyprus: method

### 20. "Is this forecasting or just arithmetic?"
Both, on purpose. Known money (invoices, bills, VAT, payroll, the 13th salary) is arithmetic with dates. Sales use
Holt-Winters exponential smoothing with weekly seasonality and a monthly sector profile, and city events add a
footfall uplift. Each customer's payment delay is learned from their history.
- **Show:** `api/app/forecast/engine.py` (header comment); Reports (Saturdays 77% above Tuesdays).
- **Honest limit:** the history is synthetic and only six months long. There's no out-of-sample evaluation yet, and
  the monthly profile is an assumption. A good joint project with the university would be backtesting on real
  anonymised SME data.

### 21. "Where's the interdisciplinary part, and is there evidence it works?"
Statistics for the forecast, behavioural finance for the nudges (round-ups, goals, "pay cash" honesty), urban data
for footfall, regulation for VAT and employer contributions, and accessibility (voice, plain Greek). Nudges are
worded as the customer's benefit and need one tap.
- **Show:** appendix slide "The eleven criteria"; `docs/plain-words.md`.
- **Honest limit:** no user study yet. The behavioural design comes from the literature and our judgement, not from
  an A/B test.

### 22. "Will a 60-year-old bakery owner really use this?"
That's who we designed for. It speaks Greek or English, takes voice in and out, and uses plain words instead of
finance jargon ("You run short by €4,607 on 12 February", not "negative runway"). Each decision is one tap. Every page
passes automated accessibility checks in both languages.
- **Show:** switch to Ελληνικά, ask by voice "Πώς μπορώ να αναπτυχθώ;"; `docs/plain-words.md`.
- **Honest limit:** we haven't tested it with real older owners. Voice relies on the browser's speech features,
  which vary by device.

## Nicosia Municipality

### 23. "What does the city get, and is the data real?"
Two things. For the shop, the city calendar moves the forecast (the Christmas market adds 18% to expected sales).
For the Municipality, there's an anonymised view of cash pressure by old-town street and a roadworks simulator.
Moving the Onasagorou works to mid-February leaves 8 businesses short of their safety cushion instead of 13, and the
street's bridge financing drops from €10,500 to €7,000.
- **Show:** `/city` (both sections, the roadworks slider); appendix slide "Smart Nicosia".
- **Honest limit:**
  - **Sample data:** the footfall indexes, the business cohort and the works programme are labelled "sample" in
    every response.
  - **Real data:** a snapshot of the events RSS, car parks, Waze road closures, the Met forecast, nextbike and bus
    stops, all CC BY 4.0 (`docs/smart-nicosia.md`).

### 24. "Isn't street-level financial data a privacy problem?"
It's aggregate only and opt-in. A street with fewer than 5 businesses is never shown or counted, and individual
businesses are never named. The Municipality sees how many businesses would be under pressure, not who.
- **Show:** `/city` → the Municipality view (one group hidden by the k = 5 rule).
- **Honest limit:** k-anonymity with k = 5 is a floor, not a full privacy guarantee. A real deployment needs a DPIA
  and the Municipality's agreement on the legal basis.

### 25. "What would a pilot with the city look like?"
One old-town street, the Municipality's real works programme and event calendar through data.gov.cy, and the
businesses there that opt in. Success means the city times one set of works using the simulator, and fewer
businesses on that street hit a cash shortfall.
- **Show:** `docs/smart-nicosia.md` → "Live version".
- **Honest limit:** the pedestrian counters and the live parking feed aren't usable today (the parking feed has been
  frozen since Dec 2022).

## Investors: business model

### 26. "How do you make money if households and staff are free?"
The SME pays: about €29 a month. On top come a share of the bank's interest on loans Pyxis originates and a share of
Jinius fees on what flows through its network. Households and staff are free because they are the bank's next
customers (salary accounts, savings, mortgage leads) and that's what makes the partners push Pyxis.
- **Show:** slide 6 "Business model"; appendix "Unit economics".
- **Honest limit:** no partner has agreed a revenue share. All the percentages are assumptions to discuss.

### 27. "Walk me through the unit economics."
For an SME like Maria in its first year we assume €348 of subscription, about €100 as 10% of the bank's interest on
the loans we originated, and €99 as 1% of marketplace volume, so roughly €550. Acquisition goes through partner
channels rather than ads. A thousand BoC business clients would be about €0.55 million a year.
- **Show:** appendix slide "Unit economics".
- **Honest limit:**
  - **Lifetime interest:** the €995 is interest over the loans' whole terms. Year-one interest is about €410, so the
    year-one share is closer to €40 and the first-year total closer to €490.
  - **Untested:** the subscription price and the take rates are untested. We have no figures yet for churn,
    acquisition cost or serving cost.
  - **Not every SME borrows:** it's one bakery that takes both loans and opens a shop.

### 28. "Who's the competition?"
Accounting tools look back. Bank apps show today's balance and move money. Cash-flow forecasting tools stop at the
chart. Neobanks have the app but not Cyprus's lending book or Jinius's invoice network. Pyxis sees ahead, prepares
the fix, waits for a yes and is wired into the bank's lending and Jinius's network. That wiring is also the moat,
because the partners distribute it.
- **Show:** appendix slide "Where Pyxis sits".
- **Honest limit:** international forecasting and "AI CFO" products exist and some connect to banks. Our edge is
  the local integration and the partners, not a technology nobody else has.

### 29. "Does it scale beyond Cyprus?"
The rails are the same: every EU bank has to open payment accounts through PSD2, and EU e-invoicing (VAT in the
Digital Age) is coming. The playbook is one bank and one invoicing network per country, then swap the tax calendar.
Greece next (780,630 SMEs), and the EU has 25.8 million.
- **Show:** slide 8 "Market".
- **Honest limit:**
  - **New integration work:** each country means a new tax calendar, a new bank's API (PSD2 is a standard on paper
    only) and a new invoicing network.
  - **E-invoicing timing:** ViDA makes e-invoicing mandatory for cross-border B2B within the EU from 2030, not for
    every domestic invoice.

### 30. "Was this really built in the weekend? What's next?"
The repo's history starts on Thursday 26 November, and everything you've seen was built since then: the web app,
the iOS app, and the bank and Jinius portals. It's all open source under CC BY-SA 4.0. Next is a pilot with Nicosia
SMEs, then the live Jinius API, then every BoC business client.
- **Show:** `git log` (46 commits from 26 Nov); slide 9.
- **Honest limit:** say "this week" or "in three days", not "48 hours". The first commit is 26 Nov 14:11, a day
  before the event opened. If a judge asks about the rules, the honest answer is that the scaffold started the
  afternoon before.

### 31. "Why would Bank of Cyprus share 10% of its loan interest?"
Because we bring it the loan at the right moment, sized to the gap and with the application ready. Ten percent is
our opening position, not a condition: a per-loan referral fee or a flat licence per SME works just as well, and the
unit economics on appendix slide 12 still hold (the subscription is €348 of the ≈ €490).
- **Show:** appendix slide 12 (unit economics).

### 32. "Doesn't originating loans make you a regulated credit intermediary?"
Bank of Cyprus makes every lending decision and carries the risk. Pyxis prepares the application and refers it,
the way an accountant would. If the bank wants it run as its own service, it white-labels it and the question goes away.
- **Honest limit:** we haven't had legal advice on it yet; it's on the pilot checklist.

### 33. "1,000 tests in three days?"
Open the latest CI run on GitHub and show it green: API (pytest), browser (Playwright, desktop and mobile) and iOS.
- **Show:** the repo's Actions tab; `docs/CHANGELOG.md` for what was built each day.

### 34. "Where's the 64,586 / 82.7% from?"
European Commission, SME Performance Review 2024, the Cyprus country sheet (2023 estimates, non-financial business
economy).
- **Show:** appendix slide 16 (market).

### 35. "Slide 5 says Friday, but your git history starts on Thursday."
Thursday afternoon was an empty scaffold: a health check, CI and deploy config, and notes from reading the public BoC
API docs. The sandbox client, the forecast and the AI helpers are all Friday commits (from 00:45 on 27 Nov). See
question 30.

### 36. "Is that a real bank account on screen?"
The connection is real: the Bank of Cyprus sandbox login, consent, account, balance call and payments. The sandbox's
six test accounts each hold about €50,000 with only 9 to 11 small credits from 2020, so they can't show a business.
On top of the real account we lay Maria's history, invoices and bills, and the badge says "BoC sandbox · demo story".
- **Show:** `docs/api-notes.md` ("The six sandbox accounts, read on 29 Nov").

---

## Top 8 to rehearse out loud

1. **Just selling loans?** Free fixes first: they cut the bridge from €5,500 to €1,000, and "Cash or loan?" says
   "pay cash" when that's better.
2. **What's real?** 18 BoC sandbox endpoints ran live and are recorded. On stage it runs on demo data, the loan
   decision is a rules mock, the city data is partly sample, and Maria's bakery is synthetic.
3. **Forecast wrong?** It's rebuilt every day from her own data with every euro sourced. It only proposes, and the
   bank decides. We don't have measured accuracy yet: that's the pilot.
4. **Why would BoC pay you?** It works today on BoC's own APIs, it's built around BoC's products, and the bank keeps
   the customer. It's open source, so there's no lock-in.
5. **Hallucination?** The default engine is rules, not an LLM. A model, when on, only phrases answers from read-only tools,
   buttons come from the server, and every write needs a tap.
6. **GDPR / PSD2?** Capped, 180-day, revocable consent with no tokens stored. Partners get only what the customer
   chooses to send, and city views need at least 5 businesses. The DPIA is still to do.
7. **Money if households are free?** The SME subscription plus revenue shares from BoC and Jinius. Households are the
   bank's next customers, which is why partners distribute us.
8. **12× cover?** Year-one extra cash from all three growth steps divided by the oven loan's repayments. The oven
   alone covers its repayments about 5 times and pays for itself in 9 months.

**Scoring:** every evaluation question, with our answer and where to check it, is in `docs/evaluation.md`.

# Pyxis: the pitch, written down

**Sunday 29 November 2026, IDEA Innovation Center, Nicosia**, BoC Fintech Hackathon 7.0.

**The organisers' rules** (Pitching Template):

- **4 minutes in total, including the judges' questions.** The pitch fills the **4 minutes**: the scripts below come to about 3:55 at a calm pace, with the demo at 85 s (a 77 s video), which leaves about 5 s of slack for pauses or a first question. If the judges start asking questions early, skip to the close.
- Not PowerPoint-centric: a short intro (the idea and the business case), then the **live demo**.
- **Don't present the team.**
- Be in the room 10–15 minutes before your slot. Connect to the screen and test the demo before your turn.
- Upload the deck to the GitHub repo.

**Where the deck lives:**

- In the app at `/pitch`. Arrows move between slides, **N** shows these notes, **End** jumps to the close.
- As a PowerPoint (`docs/pitch/Pyxis-pitch.pptx`) and a PDF (`docs/pitch/Pyxis-pitch.pdf`).

**How it's judged:**

- Technology and integration: 40%.
- Impact and business model: 40%.
- Innovation: 20%.

The "How Pyxis meets the evaluation" appendix slide answers each one.

**Demo figures** come from Maria's bakery in the app. The demo's "today" is pinned to 27 Nov 2026, so the rehearsed numbers never move.

## Before your slot (10–15 minutes early)

1. Open the app on the stage laptop, with the live Bank of Cyprus sandbox and the demo story.
2. **Connect Bank of Cyprus now, not on stage:** 999999 / 112233, **tick every account**, any one-time code.
3. Leave the app on **Home**, and the deck at `/pitch` on slide 1, in another tab.
4. Check the screen, Wi-Fi and sound. Have the fallback command ready (`docs/demo-script.md`).

## 1. Title (0:00–0:15)

**On screen:** Every SME in Cyprus has a bank. *Almost none has a CFO.* On the right, the Pyxis constellation ("the mariner's compass") with the line *It keeps ships on course. Pyxis keeps cash on course.* IDEA Innovation Center, Nicosia · 29 November 2026.

- Every SME in Cyprus has a bank. *Almost none has a CFO.*
- Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius.
- BoC Fintech Hackathon 7.0, Sunday 29 November 2026.

**Say, word for word:**

> Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius, and it earns money for the business, the bank and Jinius.

## 2. The problem (0:15–0:45)

**On screen:**

- SMEs don't run out of profit. They run out of timing.
- The cash line dips below zero in mid-February, when VAT, a big supplier order and late payers collide.
- 64,586 SMEs in Cyprus employ 82.7% of the people in its business economy. Almost none has a finance team.

**Say, word for word:**

> SMEs don't run out of profit. They run out of timing. Take a profitable bakery. In February, VAT, the quarterly flour order and two late payers land in the same week. The owner finds out when a payment bounces. The bank finds out last, when only expensive options are left. Cyprus has 64,586 of these firms, and hardly any has a finance team.

## 3. Our solution, and the challenges it answers (0:45–1:15)

**On screen:**

- A CFO in your pocket. It sees cash problems 75 days ahead, fixes them with your yes, and turns them into growth.
- **Built for the SMEs and Open Banking challenge** (large). Also covers, smaller: AI, financial wellbeing, Smart Cities, RegTech.
- Two phone screens: Home, and "Cash or loan?".

**Say, word for word:**

> Pyxis is a finance director in your pocket. Through Open Banking it reads the company's bank account, plus its invoices on Jinius, and spots cash problems seventy-five days ahead. Its AI helpers prepare the fix: chase late payers, time supplier payments, set VAT aside. Nothing moves until the owner says yes. Built for the SMEs and Open Banking challenge, and it touches four more.

## 4. Goal, audience and business model (1:15–1:55)

**On screen:**

- **Goal:** a CFO for every Bank of Cyprus business client.
- **Audience:** 64,586 SMEs in Cyprus and their staff and households, then any EU bank and any sector.
- **Ready for Bank of Cyprus now:** only its published APIs, plus a partner API and portal for the bank and Jinius.

Each card: what they gain (big number) → what we earn.

| The SME | Bank of Cyprus | Jinius |
| --- | --- | --- |
| **+€19,087** more in year one, from one growth plan | **€1,000**: a well-timed bridge, not a €5,500 rescue loan | **€9,900** of marketplace sales from one bakery |
| We earn: €29 a month | We earn: 10% of the interest on loans we originate | We earn: 1% of those sales, from its fees |

Bottom line: **≈ €490 per SME a year.** Three parties gain; Pyxis earns from each.

**Say, word for word:**

> Our goal is a CFO for every business client of Bank of Cyprus. It runs only on the bank's published APIs, so the bank can switch it on now. Three winners, and we earn from each. Maria gains nineteen thousand euros in year one; she pays us twenty-nine euros a month. The bank doesn't have to turn down, or take a risk on, a five-and-a-half-thousand rescue loan. It lends a small, safe thousand-euro bridge at the right moment. Maria keeps her profit, grows, and comes back for a bigger loan to expand. The bank stops being just a lender and becomes a partner in something bigger. It shares ten percent of that interest with us. Jinius gains a merchant selling nearly ten thousand on its marketplace; it shares one percent of those sales. About four hundred and ninety euros a year per client.

## 5. Built during the hackathon (1:55–2:15)

**On screen:**

| When | Built |
| --- | --- |
| Friday | The idea, the Bank of Cyprus sandbox connected, the forecast and the AI helpers |
| Saturday | Jinius integration, approvals and payments, the web and iOS apps, the bank and Jinius portals |
| Sunday | Live payments on the sandbox, tests, monitoring, this pitch |

| Live Bank of Cyprus sandbox endpoints | Jinius integration API | Nicosia open-data feeds | Automated tests (API, browser, iOS) |
| --- | --- | --- | --- |
| **18** | **Jinius**: invoices, bills, shop | **6** | **about 1,000** |

The stack: Next.js 16 and React 19, FastAPI and PostgreSQL, SwiftUI, Claude with tool use, Prometheus, Grafana and Elastic, Terraform.

**Say, word for word:**

> All of this was built here, on live APIs: eighteen Bank of Cyprus sandbox endpoints, the Jinius API and Nicosia open data. They power a web app, an iPhone app and two partner portals, built with Next.js, FastAPI, SwiftUI and Claude. About a thousand automated tests. Let me show you.

## 6. Live demo (2:15–3:40)

**On screen** (shown before and after the demo):

| Short on 12 February | Gap left after the free fixes and a €1,000 bridge | In year one |
| --- | --- | --- |
| **−€4,607**, and Pyxis saw it in November | **€0** | **+€19,087**: an oven on a BoC loan, a Jinius shop, cheaper flour |

The oven pays for itself in 9 months.

**Do:** play the video (77 s) and say, word for word, starting each line when its step appears:

- **0:00, Home on both screens:** This is Maria's bakery, on the web and on her iPhone. Her cash looks fine until the eleventh of February.
- **0:09, Cash flow:** One day later, she's four thousand six hundred euros short. Her sales are growing. The problem is timing.
- **0:22, Approve all:** Pyxis has a plan: remind the hotel, pay the flour mill later but on time, and batch the supplier payments. One tap approves it all, and the gap falls to six hundred and sixty-eight.
- **0:37, the bridge:** To cover the rest, the bank offers a one-thousand-euro bridge loan. One more tap, and February is safe.
- **0:51, Now grow:** Because the business is growing, Pyxis suggests more: a new oven, a Jinius shop and cheaper flour.
- **0:58, applied on the iPhone:** Maria applies from her phone, and the laptop updates at once: nineteen thousand more in year one. The oven pays for itself in nine months.

If the video fails, click the same path in the live app (connected before your slot).

## 7. Close (3:40–4:00)

**On screen:** the Pyxis logo, *Every SME deserves a CFO.* and "Pyxis gives them one. Thank you.", beside the Pyxis constellation. Everything else is said aloud.

**Say, word for word:**

> Maria found out in November, not February. Every SME deserves a CFO. Pyxis gives them one, and their bank and Jinius grow with them. It works for any lender in Europe and any sector, and we're ready to pilot with Nicosia's small businesses. Thank you.

---

## Appendix (questions only)

| Backup slide | Use it when asked about |
| --- | --- |
| Technology and integration · Impact and business model · Innovation (one slide each; full matrix in `docs/evaluation.md`) | **Technology and integration (40%):** live BoC sandbox, the real Jinius API, web + iOS, agents with approvals, the audit log, monitoring, CI and Terraform. **Impact and business model (40%):** BoC and Jinius can switch it on now, 64,586 SMEs, three revenue lines. **Innovation (20%):** an AI CFO that acts only with a yes; bank, invoicing and city data in one forecast; Greek by voice; it transfers to any EU bank. |
| Unit economics | €348 subscription + €41 share of BoC interest + €99 Jinius fees ≈ €490 per SME a year. 1,000 BoC clients ≈ €0.49M. These are assumptions, not a forecast. |
| Sales strategy | Our partners sell for us: a Q1 2027 pilot with 20 Nicosia businesses through BoC relationship managers (free for 3 months); then bundled for every BoC business client (seeing ahead free, the helpers that act €29 a month) and offered to the Jinius network; then it spreads through staff and other EU banks. |
| Trust | A yes for every action; an append-only audit log the database enforces; revocable Open Banking consent with no bank tokens stored; partner APIs with keys. |
| Smart Nicosia | Roadworks priced: moving the Onasagorou works leaves 8 businesses short instead of 13. Footfall goes into the forecast. Residents see their fees, parking and weekend events. All from open city data. |
| Market | 64,586 SMEs in Cyprus, 780,630 in Greece, 25.8M in the EU, on the same rails (PSD2 and e-invoicing). The partners distribute us. |
| Positioning | Accounting software looks back, bank apps show today, and forecasting tools stop at the chart. Pyxis sees ahead, acts with a yes and funds growth through BoC and Jinius. |
| Roadmap | Dec 2026 follow-through, Q1 2027 pilot with 20 Nicosia businesses, Q2 product (lock-screen approvals, VAT returns), Q3 real BoC lending decisions, Q4 every BoC business client. |
| Done and next, on GitHub | The Pyxis roadmap project (GitHub Projects): 16 items built during the hackathon, 26 planned, one issue each. |

Full answers to 30 likely questions are in `docs/qa-prep.md`.

### What to say for each backup slide

**Technology and integration:** On technology: Pyxis is complete end to end, on the web and on the iPhone, with portals for the bank and for Jinius and about a thousand automated tests. It's integrated with eighteen live Bank of Cyprus sandbox endpoints, the Jinius integration API, Nicosia open data, JCC and Claude. And it's built on current technology: Next.js and React, FastAPI and PostgreSQL, SwiftUI, and Claude with tool use, with Prometheus, Grafana, Elastic and Terraform around it.

**Impact and business model:** Bank of Cyprus can apply it immediately: it uses only the bank's published APIs, and the bank and Jinius already have their own partner portal and API. The impact is earlier, smaller and safer lending. In our demo the bridge falls from five and a half thousand euros to one thousand, because the free fixes come first. It reaches 64,586 SMEs in Cyprus, their staff and their households, and then Greece and the rest of the EU.

**Innovation:** What's new is a CFO that acts. It doesn't stop at a chart: it prepares the payment, the reminder or the loan, and waits for a yes. It combines bank data, the e-invoicing network and city open data in one forecast. People keep using it because it shows, in euros, what it has found them. And it moves to any bank in the EU through Open Banking, and to any SME sector.

**Unit economics:** Per SME, about four hundred and ninety euros a year: a twenty-nine-euro monthly subscription, a ten per cent share of the bank's interest on the loans we originate, and one per cent of Jinius marketplace sales. Acquisition is cheap, because Bank of Cyprus and Jinius distribute us. These are illustrative assumptions, not a forecast.

**Sales strategy:** We don't buy ads; the partners sell for us. First, a pilot: Bank of Cyprus relationship managers bring twenty Nicosia businesses, free for three months, and we measure the euros collected and the days of warning. Then the bank switches it on for business clients: seeing ahead is free, and the helpers that act cost twenty-nine euros a month. Jinius offers it to its invoicing network. Finally, it spreads by itself: every SME brings its staff to the personal side, and other European banks can offer it on the same Open Banking rails.

**Trust:** An AI that moves money has to earn trust. Every action is a proposal that needs the owner's yes. Every action is written to an audit log that the database won't let anyone change. Open Banking consent can be revoked in one click, and we never store the bank's tokens.

**Smart Nicosia:** For Nicosia, city data moves money. Events, roadworks and car parks go into the forecast. The municipality can see what timing costs a street: moving the Onasagorou roadworks to mid-February leaves eight businesses short of their safety cushion instead of thirteen. It's all open data, and residents see their city fees, parking and weekend events too.

**Market:** We start in Cyprus, with 64,586 SMEs, then Greece, with seven hundred and eighty thousand, and the EU, with almost twenty-six million. The rails are the same everywhere: Open Banking and e-invoicing are EU-wide. That means one bank partner and one invoicing network per country.

**Positioning:** Accounting software looks back. Bank apps show today's balance. Forecasting tools stop at a chart. Pyxis sees seventy-five days ahead, acts with a yes, and is wired into the bank's lending and Jinius's network. That's also our moat: the partners distribute it.

# Pyxis: the pitch, written down

**Sunday 29 November 2026, IDEA Innovation Center, Nicosia**, BoC Fintech Hackathon 7.0.

**The organisers' rules** (Pitching Template):

- **4 minutes in total, including the judges' questions.** The pitch fills the **4 minutes**: the scripts below come to about 3:58 at a calm pace, with the demo at 85 s (an 80 s video). If the judges start asking questions early, skip to the close.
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

**On screen:** Every SME in Cyprus has a bank. *Almost none has a CFO.* Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius. BoC Fintech Hackathon 7.0, Sunday 29 November 2026. On the right: a star chart of the Pyxis constellation (α, β, γ Pyxidis) in a compass ring, the mariner's compass the brand is named after. Under it: *Why Pyxis? It is the constellation of the mariner's compass, the instrument that keeps a ship on course. Pyxis keeps an SME's cash on course.*

- Every SME in Cyprus has a bank. *Almost none has a CFO.*
- Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius.
- BoC Fintech Hackathon 7.0, Sunday 29 November 2026.

**Say, word for word:**

> Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius. And it earns for the business, its bank and its invoicing network alike.

## 2. The problem (0:15–0:45)

**On screen:**

- SMEs don't run out of profit. They run out of timing.
- The cash line dips below zero in mid-February, when VAT, a big supplier order and late payers collide.
- 64,586 SMEs in Cyprus employ 82.7% of the people in its business economy. Almost none has a finance team.

**Say, word for word:**

> SMEs don't run out of profit. They run out of timing. Take a profitable bakery. In February, VAT is due, the big quarterly flour order lands, and two customers pay late, all in one week. The owner learns about it when a payment bounces. The lender learns last, when only expensive options remain. Cyprus has 64,586 of these firms, and hardly any has a finance team.

## 3. Our solution, and the challenges it answers (0:45–1:15)

**On screen:**

- A CFO in your pocket. It sees cash problems 75 days ahead, fixes them with your yes, and turns them into growth.
- The challenges it answers: SMEs and Open Banking, AI, personal finance and financial wellbeing, Smart Cities, RegTech.
- Two phone screens: Home, and "Cash or loan?".

**Say, word for word:**

> Pyxis is a finance director in your pocket. Through Open Banking it reads the company's current account, plus its invoices and bills on Jinius, and it spots cash problems seventy-five days ahead. Its AI helpers then prepare the fix: chase late payers, time supplier payments, set VAT aside. Nothing moves until the owner says yes. And it shows, in euros, what it has found. One product, five of the hackathon's challenges.

## 4. Goal, audience and business model (1:15–1:55)

**On screen:**

- **Goal:** a CFO for every Bank of Cyprus business client.
- **Audience:** 64,586 SMEs in Cyprus and their staff and households, then any EU bank and any sector.
- **Ready for Bank of Cyprus now:** only its published APIs, plus a partner API and portal for the bank and Jinius.

| The SME pays a subscription | Bank of Cyprus shares revenue | Jinius shares fees |
| --- | --- | --- |
| **+€19,087** a year more, from one growth plan | **12×**: the oven loan's repayments covered | **€9,900** of marketplace sales from one bakery |
| €29 a month | On the loans and payments we originate | On invoices, tenders and the marketplace |

**Say, word for word:**

> Our goal is a CFO for every business client of Bank of Cyprus, and the bank can switch it on now: it runs only on its published APIs, with a partner portal for both the bank and Jinius. Three winners. Maria keeps nineteen thousand euros more in year one, and pays a monthly subscription. The bank lends at the right moment, with repayments covered twelve times, and shares that revenue. Jinius gains a merchant selling close to ten thousand on its marketplace, and shares its fees. Roughly four hundred and ninety a year per client.

## 5. Built during the hackathon (1:55–2:15)

**On screen:**

| When | Built |
| --- | --- |
| Thu–Fri | The idea, the Bank of Cyprus sandbox connected, the forecast and the AI helpers |
| Saturday | Jinius integration, approvals and payments, the web and iOS apps, the bank and Jinius portals |
| Sunday | Live payments on the sandbox, tests, monitoring, this pitch |

| Live Bank of Cyprus sandbox endpoints | Jinius integration API | Nicosia open-data feeds | Automated tests (API, browser, iOS) |
| --- | --- | --- | --- |
| **18** | **Jinius**: invoices, bills, shop | **6** | **about 1,000** |

The stack: Next.js 16 and React 19, FastAPI and PostgreSQL, SwiftUI, Claude with tool use, Prometheus, Grafana and Elastic, Terraform.

**Say, word for word:**

> All of this was built here, on live APIs: eighteen sandbox endpoints from the bank, the Jinius API and Nicosia open data, feeding a web app, an iPhone app and two partner portals, on a modern stack of Next.js, FastAPI, SwiftUI and Claude, with about a thousand automated tests. Let me show you.

## 6. Live demo (2:15–3:40)

**On screen** (shown before and after the demo):

| Short on 12 February | Gap left after the free fixes and a €1,000 bridge | In year one |
| --- | --- | --- |
| **−€4,607**, and Pyxis saw it in November | **€0** | **+€19,087**: an oven on a BoC loan, a Jinius shop, cheaper flour |

The oven pays for itself in 9 months.

**Do:** play the video (77 s) and say, word for word, starting each line when its step appears:

- **0:00, Home on both screens:** This is Maria's bakery, on the web and on her iPhone. Her cash looks fine until the eleventh.
- **0:09, Cash flow:** But look further: four thousand six hundred euros short, on the twelfth of February. This isn't decline. December is her busiest month and her oven is full. It's timing.
- **0:22, Approve all:** Pyxis already has a plan: chase the hotel, pay the flour mill later within its terms, and send the supplier payments as one batch. One tap approves it all. The gap shrinks to six hundred and sixty-eight, on both screens.
- **0:37, the bridge:** For the rest, the bank offers a one-thousand bridge, sized exactly to the gap. Another tap, and the month is safe.
- **0:51, Now grow:** And because the dip comes from growth, it goes further: a new oven on a loan, a Jinius shop and cheaper flour. Nineteen thousand more in year one.
- **0:58, applied on the iPhone:** Maria applies from her phone, and the laptop shows it straight away. The oven pays for itself in nine months.

If the video fails, click the same path in the live app (connected before your slot).

## 7. Close (3:40–4:00)

**On screen:** the Pyxis logo, *Every SME deserves a CFO.* and "Pyxis gives them one. Thank you.", beside the Pyxis constellation. Everything else is said aloud.

**Say, word for word:**

> Maria found out in November, not February. Every SME deserves a CFO. Pyxis gives them one, and their bank and Jinius grow alongside. It works with any lender in Europe and any sector, and we're ready for a pilot with Nicosia's small businesses. Thank you.

---

## Appendix (questions only)

| Backup slide | Use it when asked about |
| --- | --- |
| Technology and integration · Impact and business model · Innovation (one slide each; full matrix in `docs/evaluation.md`) | **Technology and integration (40%):** live BoC sandbox, the real Jinius API, web + iOS, agents with approvals, the audit log, monitoring, CI and Terraform. **Impact and business model (40%):** BoC and Jinius can switch it on now, 64,586 SMEs, three revenue lines. **Innovation (20%):** an AI CFO that acts only with a yes; bank, invoicing and city data in one forecast; Greek by voice; it transfers to any EU bank. |
| Unit economics | €348 subscription + €41 share of BoC interest + €99 Jinius fees ≈ €490 per SME a year. 1,000 BoC clients ≈ €0.49M. These are assumptions, not a forecast. |
| Trust | A yes for every action; an append-only audit log the database enforces; revocable Open Banking consent with no bank tokens stored; partner APIs with keys. |
| Smart Nicosia | Roadworks priced: moving the Onasagorou works leaves 8 businesses short instead of 13. Footfall goes into the forecast. Residents see their fees, parking and weekend events. All from open city data. |
| Market | 64,586 SMEs in Cyprus, 780,630 in Greece, 25.8M in the EU, on the same rails (PSD2 and e-invoicing). The partners distribute us. |
| Positioning | Accounting software looks back, bank apps show today, and forecasting tools stop at the chart. Pyxis sees ahead, acts with a yes and funds growth through BoC and Jinius. |

Full answers to 30 likely questions are in `docs/qa-prep.md`.

### What to say for each backup slide

**Technology and integration:** On technology: Pyxis is complete end to end, on the web and on the iPhone, with portals for the bank and for Jinius and about a thousand automated tests. It's integrated with eighteen live Bank of Cyprus sandbox endpoints, the Jinius integration API, Nicosia open data, JCC and Claude. And it's built on current technology: Next.js and React, FastAPI and PostgreSQL, SwiftUI, and Claude with tool use, with Prometheus, Grafana, Elastic and Terraform around it.

**Impact and business model:** Bank of Cyprus can apply it immediately: it uses only the bank's published APIs, and the bank and Jinius already have their own partner portal and API. The impact is earlier, smaller and safer lending. In our demo the bridge falls from five and a half thousand euros to one thousand, because the free fixes come first. It reaches 64,586 SMEs in Cyprus, their staff and their households, and then Greece and the rest of the EU.

**Innovation:** What's new is a CFO that acts. It doesn't stop at a chart: it prepares the payment, the reminder or the loan, and waits for a yes. It combines bank data, the e-invoicing network and city open data in one forecast. People keep using it because it shows, in euros, what it has found them. And it moves to any bank in the EU through Open Banking, and to any SME sector.

**Unit economics:** Per SME, about four hundred and ninety euros a year: a twenty-nine-euro monthly subscription, a ten per cent share of the bank's interest on the loans we originate, and one per cent of Jinius marketplace sales. Acquisition is cheap, because Bank of Cyprus and Jinius distribute us. These are illustrative assumptions, not a forecast.

**Trust:** An AI that moves money has to earn trust. Every action is a proposal that needs the owner's yes. Every action is written to an audit log that the database won't let anyone change. Open Banking consent can be revoked in one click, and we never store the bank's tokens.

**Smart Nicosia:** For Nicosia, city data moves money. Events, roadworks and car parks go into the forecast. The municipality can see what timing costs a street: moving the Onasagorou roadworks to mid-February leaves eight businesses short of their safety cushion instead of thirteen. It's all open data, and residents see their city fees, parking and weekend events too.

**Market:** We start in Cyprus, with 64,586 SMEs, then Greece, with seven hundred and eighty thousand, and the EU, with almost twenty-six million. The rails are the same everywhere: Open Banking and e-invoicing are EU-wide. That means one bank partner and one invoicing network per country.

**Positioning:** Accounting software looks back. Bank apps show today's balance. Forecasting tools stop at a chart. Pyxis sees seventy-five days ahead, acts with a yes, and is wired into the bank's lending and Jinius's network. That's also our moat: the partners distribute it.

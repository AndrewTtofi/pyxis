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

**On screen:**

- Every SME in Cyprus has a bank. *Almost none has a CFO.*
- Pyxis is that CFO, built on Bank of Cyprus Open Banking and Jinius.
- BoC Fintech Hackathon 7.0, Sunday 29 November 2026.

**Say:** Read the slide, slowly. Then: "It makes money for the SME, the bank and Jinius at the same time." (about 15 s; no team slide: the organisers' rule)

## 2. The problem (0:15–0:45)

**On screen:**

- SMEs don't run out of profit. They run out of timing.
- The cash line dips below zero in mid-February, when VAT, a big supplier order and late payers collide.
- 64,586 SMEs in Cyprus employ 82.7% of the people in its business economy. Almost none has a finance team.

**Say:** "A profitable bakery can still bounce a payment. In February VAT is due, the big quarterly supplier order lands and two customers pay late, all in the same week. The owner finds out when the payment bounces. The bank finds out last, when the account is already overdrawn and the only products left are expensive. There are 64,586 SMEs in Cyprus, they employ most of its people, and almost none has a finance team." (about 30 s)

## 3. Our solution, and the challenges it answers (0:45–1:15)

**On screen:**

- A CFO in your pocket. It sees cash problems 75 days ahead, fixes them with your yes, and turns them into growth.
- The challenges it answers: SMEs and Open Banking, AI, personal finance and financial wellbeing, Smart Cities, RegTech.
- Two phone screens: Home, and "Cash or loan?".

**Say:** "Pyxis is a CFO in your pocket. It reads the SME's Bank of Cyprus account through Open Banking and its invoices and bills on Jinius, and forecasts 75 days ahead. AI helpers then prepare the fix: chase late payers with a JCC pay link, time supplier payments, set VAT aside. Nothing moves until the owner taps yes, and every action is in an audit log. Pyxis shows, in euros, what it has found you. In Greek or English, by voice." (about 30 s)

## 4. Goal, audience and business model (1:15–1:55)

**On screen:**

- **Goal:** a CFO for every Bank of Cyprus business client.
- **Audience:** 64,586 SMEs in Cyprus and their staff and households, then any EU bank and any sector.
- **Ready for Bank of Cyprus now:** only its published APIs, plus a partner API and portal for the bank and Jinius.

| The SME pays a subscription | Bank of Cyprus shares revenue | Jinius shares fees |
| --- | --- | --- |
| **+€19,087** a year more, from one growth plan | **12×**: the oven loan's repayments covered | **€9,900** of marketplace sales from one bakery |
| €29 a month | On the loans and payments we originate | On invoices, tenders and the marketplace |

**Say:** "Our goal: a CFO for every Bank of Cyprus business client, and Bank of Cyprus can switch it on now. It uses only the bank's published APIs, and we built the bank and Jinius a partner API and portal for the leads. One CFO, three winners, three revenue lines. Maria keeps €19,087 more in year one and pays a subscription. Bank of Cyprus lends at the right moment, with the repayments covered 12 times by the new cash, and shares the revenue. Jinius gains a merchant with €9,900 of marketplace sales and shares its fees. About €490 a year per SME." (about 40 s)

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

**Say:** "Everything you'll see was built here, on the real APIs: eighteen Bank of Cyprus sandbox endpoints (consent, accounts, signed payments, payroll, bills, standing orders), the Jinius integration API, six Nicosia open-data feeds, a web app and an iOS app, monitoring and about a thousand automated tests. Let me show you." (about 20 s) Then start the video.

## 6. Live demo (2:15–3:40)

**On screen** (shown before and after the demo):

| Short on 12 February | Gap left after the free fixes and a €1,000 bridge | In year one |
| --- | --- | --- |
| **−€4,607**, and Pyxis saw it in November | **€0** | **+€19,087**: an oven on a BoC loan, a Jinius shop, cheaper flour |

The oven pays for itself in 9 months.

**Do** (85 seconds, already connected):

1. **Home:** "fine until 11 February, then €4,607 short."
2. **Cash flow:** the red dip. "This is growth, not decline."
3. **Approve all:** a signed Bank of Cyprus mass payment. The dip shrinks to €668.
4. **Apply in one tap:** the €1,000 bridge closes the gap.
5. **Now grow:** +€19,087 in year one, and the oven pays for itself in 9 months. **Apply.**
6. Only if there's time: ask Pyxis in Greek.

Then come back to the deck.

## 7. Close (3:40–4:00)

**On screen:** *Maria found out in November, not February.* Now imagine every SME in Cyprus with a CFO, and a bank and Jinius growing with them. Thank you.

**Say:** Say the slide, slowly. Then: "The same rails work for any EU bank and any SME sector. Thank you." Pause. (about 20 s)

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

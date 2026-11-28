# How we win: criteria → product → pitch

Source: organisers' Terms v2.0 (Oct 2026), Section 9, read 2026-11-27. Eleven criteria, no weights, scored
by an Evaluation Committee on an online form. Committee includes Bank of Cyprus, Microsoft, University of
Cyprus, JCC, Cytabusiness, Jinius, Kyndryl, IBM and Crowdpolicy. Prizes: €7k / €4k / €2k, plus **Best use
of the Jinius APIs (+€2k)** and **Best Smart Cities idea, by Nicosia Municipality (+€1k)**.

Confirmed: **the pitch is 4 minutes in total, judges' questions included** (demo included; the script is
`docs/pitch-deck.md`, the stage checklist `docs/demo-script.md`). Coding stops Sunday 29 Nov at 15:30 and pitches
start at 16:30; the final code goes to a new repo the organisers provide. On the day the jury scores with the
Pitching Template's three weighted groups (technology and integration 40%, impact and business model 40%,
innovation 20%): our answers are in `docs/evaluation.md`. The eleven Terms criteria below are the longer list behind
them.

## The eleven criteria

| # | Criterion | What we show | Gap → action |
| --- | --- | --- | --- |
| 1 | Alignment with goals and coverage of the specifications | SMEs, Open Banking, RegTech, Smart Cities, AI. B2C now hits "Personal Finance Management with Open Banking APIs" and "Inclusive Fintech & Financial Wellbeing" word for word | Name the themes on the first slide; fill the Section 8 solution table early |
| 2 | Value for the value chain | Business: avoids the shortfall, gets paid faster. Bank: lending leads sized to the gap, deposits and investment flows from the personal side. Suppliers: paid on time | One slide: "who earns what" (SME, household, BoC, Jinius, JCC) |
| 3 | Complementarity with other participants | Open REST API (OpenAPI at `/docs`); deck slide "Open to other teams" | Open API (`/docs` OpenAPI) + "plug your agent in" story; the assistant's tools are an extension point other teams' services can join |
| 4 | Social media and open public/private APIs | BoC PSD2 + B2B payments, Jinius, JCC, Nicosia data. Share to WhatsApp / Viber / email (done) | Share the weekly brief and collection reminders to WhatsApp / Viber / email (deep links, no paid API) |
| 5 | Innovation | Agents that propose and act with approval | **Conversational CFO**: talk or type in Greek or English, it answers from your own data and prepares actions you approve |
| 6 | Technical soundness | Real sandbox client (18 live endpoints), real Jinius client, 794 API, 204 browser and 75 iOS tests (28 Nov), security reviews | Keep everything green; assistant works offline (rules engine), Claude optional |
| 7 | Automated data visualisation | Forecast timeline, cash flow, reports, spending, investment projection; every chart has a table | The assistant answers with live charts and figures, not only text |
| 8 | Interdisciplinary | Deck slide "Six disciplines behind one answer" | Forecasting (statistics) + behavioural finance (nudges, round-ups) + urban data (footfall) + regulation (VAT) + accessibility (EN/EL, voice) |
| 9 | Feasibility / production | Built on BoC's API store, deploy config, audit log, approval on every action | Show the audit trail during the demo |
| 10 | Commercial potential | Lending leads, SaaS fee, Jinius adoption | Add personal-side revenue: deposits, investment products, card |
| 11 | Social impact | Keeps small businesses alive, Greek first-class | Voice + plain Greek for older owners; financial-wellbeing nudges for households |

## Build order (from now to code freeze)

1. ✅ Bank-app shell, full screen, Business ⇄ Personal switch.
2. ✅ Personal finance: overview, spending, save (suggestions, safety net, goals, subscriptions), invest.
3. ✅ **Assistant ("Ask")**: chat panel on every page, voice in and out (browser speech, free), EN/EL.
   Answers from live data, renders figures and charts, and prepares actions (approve a plan item, move money
   to savings, check a purchase, chase an invoice) that still need a tap to approve. Rules engine by default;
   a language model with tool use (any provider, hosted or local) when configured.
4. ✅ **Share to WhatsApp / Viber / email** for the weekly brief and collection reminders (criterion 4).
5. ✅ New name and identity (see `docs/brand/`), applied across UI, deck and README.
6. ✅ Deck: 7 slides in 4 minutes plus 9 appendix slides, one per criterion group (`docs/pitch-deck.md`).

## Demo (the full 3-minute walk-through; 85 s on stage): Pyxis turns a cash squeeze into growth the bank funds

Connect BoC → "You'll be €4,607 short on 12 February", **and why: a profitable bakery's timing squeeze, growth not
decline** (≈ €23k a year profit, 8%; best month December +32%, Fri/Sat 35% of sales and oven-bound; the 13th salary,
then the quarterly flour order + VAT before the hotel and the café pay) → approve the plan → the
bridge closes the gap → **Now grow**: the chart switches to 12 months, "Bank of Cyprus growth package"
(€6,500 oven loan + Jinius Marketplace + Jinius Tenders: +€19,087 in year 1, oven pays for itself in 9 months,
repayments covered 12.2×) → apply in one tap → the growth line turns solid and rises; win-win for her, the bank
and Jinius → **ask out loud, in Greek: "Πώς μπορώ να αναπτυχθώ;"** → audit trail →
"Maria found out in November, not February."

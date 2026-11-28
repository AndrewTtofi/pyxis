# Pyxis: pitch brief

> **Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, and it makes money for the SME,
> the bank and Jinius at the same time.**

A 4-minute pitch, judges' questions included, demo included. No ask, and the team is not presented. The
word-for-word script is **`docs/pitch-deck.md`** (the source of truth); this page is the one-page summary and the
sources behind the numbers.

The deck is `/pitch` in the app (`web/app/pitch/deck.tsx`): 7 slides, then 9 appendix slides for questions. Press
**n** for the speaker notes, **End** to jump to the close. The same deck is in `docs/pitch/Pyxis-pitch.pptx` and
`docs/pitch/Pyxis-pitch.pdf`, generated from `deck.tsx` (`docs/pitch/source/`). Open source under CC BY-SA 4.0.

## The seven slides

| Time | Slide | The point |
| --- | --- | --- |
| 0:00–0:15 | 1. Title | Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, on BoC Open Banking and Jinius |
| 0:15–0:45 | 2. The problem | SMEs don't run out of profit, they run out of timing. 64,586 SMEs, almost none with a finance team |
| 0:45–1:15 | 3. Solution and challenges | A CFO in your pocket: sees cash problems 75 days ahead, fixes them with your yes. Five hackathon challenges |
| 1:15–1:55 | 4. Goal, audience, business model | Ready for BoC now. Three winners: +€19,087 for Maria, 12× repayment cover for the bank, €9,900 of sales for Jinius. About €490 a year per SME |
| 1:55–2:15 | 5. Built during the hackathon | 18 live BoC sandbox endpoints, the Jinius API, 6 Nicosia open-data feeds, web + iOS + two partner portals, about 1,000 tests |
| 2:15–3:40 | 6. Live demo | The side-by-side web and iPhone video (about 77 s): −€4,607 on 12 Feb → €668 after the plan → €0 with a €1,000 bridge → +€19,087 in year one |
| 3:40–4:00 | 7. Close | "Maria found out in November, not February." Every SME deserves a CFO |

Appendix (questions only): technology and integration, impact and business model, innovation (one each, matching
the jury's 40/40/20 weights; full matrix in `docs/evaluation.md`), unit economics, trust, Smart Nicosia, market,
positioning. Full Q&A prep: `docs/qa-prep.md`. The stage checklist and fallback: `docs/demo-script.md`.

## The numbers and where they come from

**Demo (Maria's bakery, read from the running app, `MOCK_MODE` demo pinned to 27 Nov 2026):** cash fine until
11 February, then €4,607 short on 12 February; the agents' plan shrinks it to €668; a €1,000 Bank of Cyprus bridge
closes it; the growth package (a €6,500 equipment loan for an oven, a Jinius Marketplace shop, Jinius Tenders
suppliers) gives +€19,087 in year one after repayments, the oven pays for itself in 9 months, and the plan's
year-one extra cash (€20,795) covers the oven loan's year-one repayments (€1,709) 12.2× (the oven on its own: about 5×). "Cash or loan?" recommends financing the oven at €155 a month and hiring a second baker in January.
For the bank: €7,500 of lending, €995 interest over the loans' full terms (about €410 in year one). For Jinius: €9,900 of marketplace sales (our assumption for the shop, about €825 a month), €2,664 a year saved on
flour through Tenders, suppliers invited. Details: `docs/why-boc-and-jinius.md`. The story is locked by
`api/tests/test_forecast.py`; if it changes, update `FIG` at the top of `deck.tsx`.

**Market:** European Commission, *SME Performance Review 2024*, country fact sheets (2023 estimates by the JRC,
non-financial business economy): Cyprus 64,586 SMEs, 92.8% micro, 82.7% of employment, 76.9% of value added
(docsroom 60558); Greece 780,630 SMEs (60566); EU27 25.8 million SMEs (61039).

**Unit economics (illustrative assumptions, not a forecast):** €29 a month subscription (€348), 10% of BoC
interest on loans Pyxis originates in year one (€41 for Maria; €100 over the loans' full terms), 1% of Jinius
marketplace volume (€99): about €490 per SME a year, the figure on the slide, with partner channels instead of paid
acquisition.

## Answers to likely questions

- **"Isn't this a way to sell loans?"** The free fixes always come first (chase invoices, time payments, set VAT
  aside, cheaper suppliers). A loan is offered only for the gap that remains or for growth that repays itself,
  and "Cash or loan?" says "pay cash" when that is better.
- **"Is the data safe?"** Revocable Open Banking consent, no bank tokens stored, a yes for every action,
  an append-only audit log enforced by the database (`docs/security.md`).
- **"Is the forecast accurate?"** Built from the SME's own transactions and invoices, with seasonality and the
  Cyprus tax calendar; every number shows its source. No measured accuracy yet (synthetic six-month history, no
  backtest): measuring it is the pilot's first job.
- **"What's real?"** 18 Bank of Cyprus sandbox endpoints have run live (consent, accounts, balances,
  statements, signed mass payments and their status, payroll, utility bills, standing orders, funds check,
  cancelling a payment, loan facts): `docs/api-notes.md`. On stage the demo runs on demo data (`MOCK_MODE`), so the
  supplier batch only reaches the sandbox in the live-sandbox variant. Maria's bakery is synthetic; loan decisions
  are a rules mock; Smart Nicosia footfall and the business cohort are sample data. Jinius: the real Integrations API
  client ran live on 28 Nov (token, invoices, shops, orders, legal-entity checks, a validation-only remittance);
  our test entity has no documents yet, so the demo story is laid over the real calls (`JINIUS_STORY=overlay`), and
  invitations, Tenders and shop creation have no API endpoint, so they stay mocked. Full list: `docs/qa-prep.md`.

## Why the name

Pyxis is the mariner's compass among the stars. The business is the voyage, the owner is the captain, and Pyxis
is the compass: it shows the way, the captain decides. Use it in Q&A only (`docs/brand/narrative.md`).

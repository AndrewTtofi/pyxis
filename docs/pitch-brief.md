# Pyxis: pitch brief

> **Every SME in Cyprus has a bank. Almost none has a CFO. Pyxis is that CFO, and it makes money for the SME,
> the bank and Jinius at the same time.**

A 4-minute investor-style pitch, demo included. No ask. The deck is `/pitch` (`web/app/pitch/deck.tsx`):
ten slides, one idea each, then an appendix for Q&A. Press **n** for speaker notes with timings; Home jumps to
the hook, End to the close. Open source under CC BY-SA 4.0.

## The ten slides

| Time | Slide | On screen | The point |
| --- | --- | --- | --- |
| 0:00–0:20 | 1. Hook | The sentence above | The gap: a bank, but no CFO |
| 0:20–0:45 | 2. Problem | "SMEs don't run out of profit. They run out of timing." + a cash line dipping in February | VAT, a big supplier order and late payers collide; the owner finds out too late, the bank last |
| 0:45–1:10 | 3. Product | "A CFO in your pocket." Sees cash problems 75 days ahead, fixes them with your yes, turns them into growth. App screenshots (Home, Cash or loan?) | Greek or English, by voice, one tap per decision |
| 1:10–2:10 | 4. Live proof | Maria's bakery: −€4,607 on 12 February → €0 after free fixes and a €1,000 bridge → +€19,087 in year one from the growth package (oven loan, Jinius shop, cheaper flour) | 60-second live demo (`docs/demo-script.md`) |
| 2:10–2:45 | 5. Three winners | SME +€19,087 a year; Bank of Cyprus: the oven loan's repayments covered 12× by the plan's extra cash; Jinius €9,900 marketplace sales (assumed) | Every action is help first, product second |
| 2:45–3:05 | 6. Business model | SME subscription; revenue share on BoC loans and payments; Jinius transaction fees | Households and staff free: the funnel |
| 3:05–3:20 | 7. Distribution | "Our partners hand us our customers." | BoC business clients, the Jinius network, every SME brings its staff |
| 3:20–3:35 | 8. Market | 64,586 SMEs in Cyprus, 780,630 in Greece, 25.8M in the EU | Same rails everywhere: PSD2 and EU e-invoicing |
| 3:35–3:48 | 9. Why now | Open banking works; e-invoicing by law; AI can act. Built this week (first commit 26 Nov). Next: SME pilot → live Jinius API → every BoC business client | |
| 3:48–4:00 | 10. Close | "Maria found out in November, not February." + logo | Now imagine every SME in Cyprus with a CFO |

Full Q&A prep: `docs/qa-prep.md`.

Appendix (Q&A): unit economics (illustrative), security and trust, Smart Nicosia, the eleven hackathon criteria,
positioning. Team line: *[Team: names and roles]*, in the close slide's notes.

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
interest on loans Pyxis originates (€100 for Maria, on €995 of interest over the loans' full terms; on year-one
interest alone it would be about €40), 1% of Jinius marketplace volume (€99): about €550 per SME in its first year
(about €490 counting only year-one interest), with partner channels instead of paid acquisition.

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
  are a rules mock; Smart Nicosia footfall and the business cohort are sample data. Jinius: a client for the
  Integrations API is being wired; until it has run live, Jinius data is the mock, and invitations, Tenders and
  shop creation have no API endpoint yet. Full list: `docs/qa-prep.md`.

## Why the name

Pyxis is the mariner's compass among the stars. The business is the voyage, the owner is the captain, and Pyxis
is the compass: it shows the way, the captain decides. Use it in Q&A only (`docs/brand/narrative.md`).

# Pyxis — BoC Fintech Hackathon 7.0 Winning Concept

Nov 26, 2026 · @Andreas Ttofi

## The pitch

**"Every Cypriot small business gets an AI CFO that sees its cash crunch coming 60 days early, and fixes it with Bank of Cyprus before it happens."**

Pyxis, named after the constellation of the mariner's compass (Lacaille's *Pyxis Nautica*, drawn beside the ship Argo), is an agentic AI finance team for Cypriot small businesses. It goes for the €7,000 first prize, the €2,000 Best use of Jinius APIs prize and the €1,000 Smart Cities prize with one product.

**The name.** The business is the voyage, the owner is the captain, and Pyxis is the compass on board, made from
the business's own data. A compass shows the way; the captain decides, which is why every agent action needs the
owner's approval. Full story and sources: `docs/brand/narrative.md`.

Why it's the strongest bet:

- It follows the pattern of the 2025 winner, an agentic AI tool for SMEs built on Jinius.
- It's the most useful entry for Bank of Cyprus itself: every feature ends in a BoC product (payments, lending, Jinius).
- Judges from the bank will see a sales channel, not just a nice app.

## What it does

Five features tell one story: see the cash gap early, then close it.

1. **Connect in 60 seconds.** Links BoC accounts through the PSD2 API (with consent) and imports Jinius invoices and marketplace sales.
2. **Cash-flow crystal ball.** Forecasts 90 days of cash from transactions, open invoices, recurring bills and VAT dates. Shown as a timeline with the cash gap marked in red (covers the data visualisation criterion).
3. **Autopilot agents.** Each agent proposes an action; the owner approves with one tap.
   - *Collections agent:* chases overdue Jinius invoices with a polite Greek or English reminder and a JCC pay link.
   - *Payments agent:* schedules supplier payments as a B2B bulk payment run, timed so the account never goes negative. Runs live in the sandbox, signing step included.
   - *Compliance agent:* flags VAT return deadlines and estimates the amount due (RegTech theme).
4. **Just-in-time financing.** When a gap can't be avoided: "You'll be €668 short on 17 Feb. Bank of Cyprus can cover it: tap to apply." This is the slide that wins over the bank.
5. **Smart Nicosia signal.** For retail and hospitality, Nicosia footfall and parking data adjusts the revenue forecast, e.g. "Christmas market week means +18% expected sales." The hook for the €1,000 Smart Cities prize.

**Trust layer (runs through all five):** nothing moves without the owner's approval, every agent action goes into an audit log, tokens are stored safely, and consent can be revoked. Give security its own slide.

## How it scores on the judging criteria

Pyxis covers all 11 criteria in the organisers' Terms (Section 9), which carry no weights.

| Criterion | How Pyxis covers it |
| --- | --- |
| Alignment with themes | SMEs, open banking, RegTech, smart cities, AI |
| Open APIs | BoC PSD2 + B2B, Jinius, JCC, Nicosia data |
| Innovation | Agents that act, not a dashboard that only reports |
| Technical soundness | Real sandbox calls, live payment signing |
| Data visualisation | The cash-flow timeline |
| Production feasibility | Built on BoC's own live API Store |
| Commercial potential | Lending leads, Jinius growth, a SaaS fee |
| Social impact | Keeps small businesses alive; Greek-language support |

## The 3-minute demo

The persona is *Maria, who owns a bakery in Nicosia.* The bakery is profitable (about €23k a year before her
drawings on about €300k of sales, roughly 8%); its February problem is timing, not losses.

1. Maria connects her BoC account and Jinius. Her dashboard fills in live.
2. The forecast shows a red dip in February (€4,607 short on 12 February): the 13th salary has taken the top off
   December's peak, then the Q4 VAT and the quarterly flour order land together, while two customers haven't paid.
3. Pyxis's agents propose: chase the two invoices, move one supplier payment by 5 days, set aside VAT. Maria taps approve.
4. The red dip shrinks but doesn't disappear. The financing offer appears, and she applies in one tap.
5. Close with: *"Maria found out in December, not February. Multiply that by Cyprus's tens of thousands of SMEs."*

## What to build vs. fake

Judges forgive mocks; they don't forgive a demo that crashes. Record a backup video on Sunday morning.

| Part | Real or mocked |
| --- | --- |
| PSD2 account data | Real (BoC sandbox) |
| B2B payment run with signing | Real (BoC sandbox) |
| Jinius invoices | Real |
| Cash-flow forecast | Real |
| Agent loop and approval UI | Real |
| Loan decision | Mocked: canned approval |
| Nicosia footfall | Mocked: small real or sample dataset |
| VAT calendar | Mocked: hardcoded Cyprus dates |

## Stack and team split

**Stack:** Next.js with Tailwind/shadcn for the UI and Recharts for charts. A Python FastAPI backend runs the forecasting (statsmodels or Prophet) and the agents. Any LLM with tool calling works; use IBM watsonx for at least one step to earn IBM goodwill. Postgres, deployed to a public URL.

| Role | Owns |
| --- | --- |
| Andreas | Backend, BoC/Jinius integration, agents, infrastructure, security story |
| Developer 2 | Frontend and the demo flow |
| Designer / product | Maria persona, UI polish, slides |
| Business lead | Market numbers, BoC revenue model, the pitch |

## Two things that could still lose it

1. **Scope creep.** If it comes to it, drop the Smart Cities feature first and the Compliance agent second. Never drop the live payment run or the forecast chart.
2. **Unverified numbers.** Get one real figure for Cyprus SMEs (for example from CYSTAT or a Bank of Cyprus SME report) instead of a generic global statistic.

## Sources

- [BoC Fintech Hackathon 7.0: prizes and challenges](https://bochackathon.net/en/)
- [Agenda](https://bochackathon.net/en/agenda/)
- [Terms and conditions (judging criteria, CC BY-SA rule)](https://bochackathon.net/en/terms-and-conditions-of-participation/)
- [2025 winners (Cyprus Mail)](https://cyprus-mail.com/2025/10/22/boc-hackathon-attracts-over-100-participants-in-31-teams)
- [Bank of Cyprus API sandbox](https://developer.bankofcyprus.com/psd2-apis)

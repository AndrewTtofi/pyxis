# Pitch

The deck lives in the app at **`/pitch`** (arrow keys, `N` toggles speaker notes), so it shares the
product's design and works offline. This page is the narrative, the timing and the Q&A prep.

## Shape of the pitch (5 minutes)

| Min | Slide | Message |
| --- | --- | --- |
| 0:00 | Title | "Maria found out in December, not February." |
| 0:20 | Problem | Small businesses run Cyprus; they find out about cash problems when a payment bounces |
| 0:45 | Solution | See the gap early, then close it: five features, one story |
| 1:05 | **Live demo** | `docs/demo-script.md` (3 minutes) |
| 4:05 | Built on BoC APIs | Real PSD2 client, signed mass payments, Jinius, explainable forecast |
| 4:20 | Trust | Proposals not actions; audit log; revocable consent |
| 4:35 | Bank of Cyprus wins | Lending leads, payments, Jinius growth; business model |
| 4:50 | Close | "Multiply that by Cyprus's tens of thousands of SMEs." |

Keep the criteria and roadmap slides for Q&A.

## Numbers to confirm before Sunday (business lead)

| Claim | Source to check | Status |
| --- | --- | --- |
| ~84% of private-sector employment in Cyprus is in SMEs | [EC SBA Fact Sheet Cyprus 2018](https://ec.europa.eu/docsroom/documents/32581/attachments/6/translations/en/renditions/native) | Check the latest SME Performance Review country sheet |
| 95% of Cypriot enterprises are micro (0–9 employees) | [Cyprus PIO press release, 2021](https://pio.gov.cy/en/press-releases-article.html?id=24988) | Confirm reference year |
| "Tens of thousands of SMEs" | Same PIO release (≈109k enterprises in total) | OK as phrased |

Never use a global statistic where a Cypriot one exists (CONCEPT.md).

## Judging criteria (Terms, Section 9) and where we show them

| Criterion | Where |
| --- | --- |
| Alignment with themes | SMEs, open banking, RegTech (VAT agent), smart cities (footfall), AI agents |
| Open APIs | BoC PSD2 + B2B, Jinius, JCC links, Nicosia data |
| Innovation | Agents propose and act with approval, instead of a dashboard that only reports |
| Technical soundness | Real sandbox client (tokens, consent, statements, signed mass payments), 118 API tests, 18 browser tests covering the demo and every page |
| Data visualisation | The forecast timeline (red gap, lowest point, before/after the plan); week-by-week cash flow; Reports (monthly results, spending, weekday sales, customers); every chart has a table view |
| Production feasibility | Built on BoC's live API store; deploy config; security audit |
| Commercial potential | Lending leads sized to the gap, SaaS fee, Jinius adoption |
| Social impact | Keeps small businesses alive; Greek first-class |

## Q&A prep

**Is the forecast real or scripted?**
Real. The engine (`api/app/forecast/engine.py`) fits Holt-Winters on six months of daily card
sales, detects recurring costs, uses each customer's actual payment delay, applies the Cyprus VAT
calendar and the 13th salary. The demo data is fictional but generated; the numbers come out of the model.

**What is real in the sandbox and what is mocked?**
Real against the BoC sandbox: OAuth tokens, consent (subscription), accounts, balances, statements, the
signing simulation, and mass payments (`/v1/massPayments`). Mocked: the loan decision (canned approval),
the footfall dataset (sample), the VAT calendar (hardcoded), the JCC link (stub). Jinius has no public
API docs yet; the client is ready for the contract.

**What happens if the bank or Wi-Fi fails during the demo?**
`MOCK_MODE` runs everything on demo data behind the same interfaces. Same UI, same flow.

**Can the agent move money on its own?**
No. Every action is a proposal; it executes only after the owner taps Approve, and both the approval
and the result are written to an append-only audit log.

**Why would Bank of Cyprus pay for this?**
It turns every connected business into a stream of qualified, well-timed lending leads, moves supplier
payments onto BoC rails, and gives SMEs a reason to adopt Jinius.

**Why LLMs at all?**
The decisions are deterministic and explainable (forecast + rules), which is what you want with money.
An LLM is optional and only polishes customer-facing wording when configured. That keeps cost near zero
and behaviour auditable.

**Is it just a demo screen?**
No. Ten pages share one forecast: cash flow with what-ifs, invoices and bills, the agents' history,
"Can I afford it?", reports, financing, the weekly brief, settings and alerts. A what-if entered on one
page changes the numbers on all of them. All in English and Greek, tested in a browser and audited.

**How does it scale beyond bakeries?**
Sector only changes the seasonality prior and the footfall elasticity. Everything else is learned
from the business's own transactions.

**GDPR / PSD2?**
PSD2 consent with expiry (180 days), a capped payment scope (payments only after the owner approves)
and one-click revoke; no bank tokens stored; data minimisation (only the operating account is forecast). See `docs/security.md`.

# How Pyxis meets the evaluation criteria

This page answers every question in the organisers' evaluation (Pitching Template, "Evaluation"). For
each one it gives Pyxis's answer, where the 3-minute pitch shows it (slide numbers in
`docs/pitch-deck.md`), and where a judge or mentor can check it. The appendix slides "Technology and
integration", "Impact and business model" and "Innovation" carry the same answers, for questions.

## A. Technology and integration (40%)

| Question | Pyxis | In the pitch | Check it |
| --- | --- | --- | --- |
| **How complete is the application?** | Every flow in the demo works end to end: connect → forecast → approve → bank payment → loan → growth. Both workspaces (business and personal) and both apps (web, and iOS at feature parity) are built, plus portals for Bank of Cyprus and Jinius. It's in Greek and English and accessible (axe checks on every page). | Slide 5, and the live demo (web and iPhone side by side) | 762 API, 193 browser and 44 iOS tests (`api/tests`, `web/e2e`, `ios/PyxisTests`). `web/e2e/demo.spec.ts` runs the whole demo |
| **Integration with 3rd-party systems** | **Bank of Cyprus:** 18 sandbox endpoints live: OAuth consent, accounts, balances, statements, signed mass payments, payroll group payments, utility bills, standing orders, funds check, cancellations. **Jinius integration API:** OAuth client credentials, receivable and payable invoices, legal-entity checks, marketplace shops and orders, remittance advice, mark-as-paid. **Nicosia open data:** 6 feeds. **JCC:** a gateway that mirrors JCC's payment-page API. **Claude** (Anthropic): optional tool-using assistant | Slide 5 ("18 / Jinius / 6"), the live demo (a signed BoC mass payment) | `docs/api-notes.md` (every live request and response), `docs/jinius-api-reference.md`, `web/e2e/live-sandbox.spec.ts` (live rehearsal, about 11 s) |
| **How much of the functionality is implemented** | 90-day and 12-month forecast; 6 AI helpers (payments, collections, compliance, financing, funding, procurement) whose every action is a proposal you approve; supplier batch payments; payroll; VAT set-aside; invoice reminders with JCC pay links; bridge and growth loans with pre-approval; cash-or-loan advisor; cheaper suppliers and Jinius tenders; inventory; staff accounts; personal goals with a step-by-step path; Jinius picks; all transactions with sort, filter and recategorise; Smart Nicosia; reports as PDF; voice in Greek | Slide 3, the demo | `docs/system-map.md`, `README.md` |
| **Features with business value** | Each feature earns money for the SME, BoC or Jinius: loans sized to the gap (12× repayment cover), payments on BoC's paid APIs, BoC salary accounts for staff, mortgage and car pre-approvals from savings goals, Jinius marketplace sales and instalments, tenders. The SME keeps +€19,087 in year one | Slide 4 | `docs/why-boc-and-jinius.md`, `docs/growth-plan.md` |
| **Integrating different technologies** | One FastAPI backend serves a Next.js web app, a SwiftUI iOS app and two partner portals. Bank, e-invoicing and city data feed one forecast. Monitoring (Prometheus, Alertmanager, Grafana with app and AI dashboards), logs (Elasticsearch, Kibana, Filebeat) and deployment (Docker, Terraform for Azure Container Apps, GitHub Actions) all run from one `docker compose up -d` | Slide 5 | `docker-compose.yml`, `docs/monitoring.md`, `docs/logging.md`, `docs/deploy-azure.md` |
| **State-of-the-art technologies and frameworks** | Next.js 16 and React 19 (App Router), Tailwind v4; Python 3.12, FastAPI, SQLAlchemy 2, PostgreSQL; SwiftUI with Swift Charts (iOS 27); Claude with tool use; OpenID Connect; Prometheus 3, Grafana 13, Elastic 9; Terraform with the azurerm provider; Playwright with axe | Slide 5 (the stack line) | `web/package.json`, `api/pyproject.toml`, `ios/project.yml` |

## B. Impact and business model (40%)

| Question | Pyxis | In the pitch | Check it |
| --- | --- | --- | --- |
| **Can Bank of Cyprus or its partners use it immediately?** | Yes. It uses only Bank of Cyprus's published APIs (the same API store as production) and Jinius's integration API. BoC and Jinius each get a **partner API with HMAC webhooks and a portal** (`/partner/boc`, `/partner/jinius`) for the leads Pyxis sends them. Consent is revocable PSD2 consent, every action is in an append-only audit log, and it deploys with Docker or Terraform | Slide 4 ("Ready for Bank of Cyprus now") | `docs/partner-api.md`, `docs/smart-loans-and-partner-apis.md`, `docs/security.md` |
| **How big is the impact in fintech?** | Cash-flow timing, not profit, sinks SMEs. Pyxis warns 75 days ahead, fixes the gap for free first, then sizes a bank loan to what's left: the bridge needed falls from €5,500 to €1,000. Banks lend earlier, smaller and at lower risk. Owners get a CFO they couldn't afford | Slides 2–4 | `api/tests/test_forecast.py` (the demo story, locked) |
| **How many people does it affect, and who is it for?** | **64,586 SMEs in Cyprus**, which employ 82.7% of the people in its business economy, plus their staff and households (the personal side is free). Then Greece (780,630 SMEs) and the EU (25.8 million). Audience: owners of micro and small businesses (92.8% are micro), many not comfortable with computers, hence plain Greek and voice | Slides 2 and 4 | European Commission SME Performance Review 2024 (appendix "Market") |
| **How well does it fit the themes?** | SMEs and Open Banking (the core); AI (helpers that act with a yes; Claude); personal finance and financial wellbeing (goals, picks, spending tips); inclusive fintech (plain Greek, voice, large text); Smart Cities (Nicosia events, roadworks, fees, parking); RegTech (VAT set-aside, audit trail) | Slide 3 (the challenges line) | `CONCEPT.md`, `docs/smart-nicosia.md` |
| **Is the proposal complete and well implemented?** | It covers problem, product, business model with unit economics (about €490 per SME a year), distribution through partners, market, trust and security, a roadmap (pilot, the live Jinius API, every BoC business client) and a working build with tests, monitoring and deployment | The whole pitch; appendix | `docs/pitch-deck.md`, `docs/qa-prep.md` |

## C. Innovation (20%)

| Question | Pyxis | In the pitch | Check it |
| --- | --- | --- | --- |
| **How does it make people want to use it?** | It shows its value in euros: "Pyxis has found you €X a year", counted from what you approved, plus what's still waiting. Every idea states its yearly saving up front. Staff and households use it free, with a BoC salary-account welcome. Jinius purchases can be spread in BoC instalments. The partners also have a reason to push it: every Pyxis action is a loan, a payment or an invoice for them | Slide 3, the demo (Home) | `GET /value`; `docs/personal-api.md` |
| **How does it solve the problem in a new way?** | Banking apps and accounting tools look back; forecasting tools stop at a chart. Pyxis is a CFO that **acts**: AI helpers prepare the fix (a payment run, a reminder, a loan sized to the gap), and nothing moves without the owner's yes | Slides 3 and 6 | `api/app/agents/` (proposal → approve → execute → audit) |
| **Innovation from combining technologies** | It's the first time bank data (PSD2), the e-invoicing network (Jinius), city open data (footfall, events, roadworks) and AI meet in one forecast that can also pay, borrow and sell. The same API serves web, iOS and the partner portals | Slides 3 and 5 | `docs/system-map.md` (diagram) |
| **Use of open data, APIs and web services** | BoC PSD2 and B2B APIs; the Jinius API; 6 Nicosia open-data feeds (municipality streets and events, Waze closures through the National Access Point, the Met Department forecast, nextbike, Motion bus stops), all CC BY 4.0; JCC; EC statistics; Pyxis's own open REST API and partner webhooks | Slide 5 | `docs/smart-nicosia.md`, `api/data/nicosia_open_data.json` |
| **Can it move to other sectors?** | It works for any SME sector, because it runs on the business's own bank and invoice data. The city signal is already tuned by sector: bakery, café, retail, restaurant and hospitality. It also works for households (the personal side), and for municipalities: the roadworks simulator shows a council what timing costs a street. It works for any EU bank, because PSD2 is EU-wide, and any e-invoicing network, as VAT in the Digital Age makes them standard | Slide 4 ("then Greece and the EU"); appendix | `docs/ideas.md`, `docs/api-landscape.md` |

## Five sentences to say if a judge asks "why should we score you high?"

1. It works today, end to end, on Bank of Cyprus's own sandbox and Jinius's real API, on web and iPhone.
2. Bank of Cyprus can switch it on now: its own APIs, plus a portal and API we built for it.
3. It turns a cash-flow problem into right-sized lending, so the SME, the bank and Jinius all earn.
4. It's a CFO that acts, not a dashboard: every fix is ready, waiting for a yes.
5. The same rails work for any EU bank and any SME sector.

# What was built

Progress during BoC Fintech Hackathon 7.0, from the git history (111 commits up to the evening of 28 Nov 2026).
Everything here is in the repo, licensed CC BY-SA 4.0. Numbers measured on 28 Nov: 173 API endpoints, 794 API
tests, 204 browser tests, 75 iOS tests.

## 26 Nov: set-up

- **Repo:** CC BY-SA 4.0 licence, `.gitignore`, `.env.example`, `docker-compose.yml` (db, api, web).
- **API:** FastAPI skeleton with settings, database engine, Alembic and `/health`; Dockerfile.
- **Web:** Next.js scaffold with shadcn/ui and Recharts.
- **CI:** lint, typecheck, build and test `web/` and `api/` on every push.
- **Deploy:** single-VM production stack (Caddy HTTPS, web, api, Postgres).
- **Integrations:** bank and Jinius interfaces with mocks; summary of the BoC PSD2 and B2B portal docs.

## 27 Nov: the demo path, then the full app

**Core demo (night of 26–27 Nov)**
- Real BoC sandbox client: consent, accounts, balances, statements, single and mass payments.
- Maria's bakery: a deterministic demo scenario pinned to `DEMO_TODAY`.
- 90-day cash-flow forecast (Holt-Winters, recurring costs, 13th salary, VAT) and the chart with the gap in red.
- Agent loop: proposal → approve → execute → audit. Payments agent on the B2B API; Collections, Compliance,
  Financing; the Smart Nicosia footfall signal.
- Web shell in English and Greek with the Bank of Cyprus connect flow.
- Pitch deck at `/pitch`, architecture, demo script, roadmap.
- Security and UX audit: append-only audit log (database trigger), OAuth state, UI fixes. CI runs the demo end to
  end in a browser.

**Full business app (morning)**
- App shell with navigation; pages for cash flow and what-ifs, invoices and bills, agents, weekly brief, settings,
  reports, financing, can-I-afford-it, alerts and the cash safety buffer.
- Second security review (S1–S6).

**Bank app, iOS and partners (afternoon and evening)**
- Personal side (spending, saving, goals, investing, better deals), Ask Pyxis assistant, the growth story and
  partner features.
- Native iOS app (SwiftUI) on the same API, then cash flow, agents, brief, alerts, afford, statement upload and
  activity; the bank login returns to the app.
- Home as a CFO briefing; live BoC sandbox with the demo story on top (`BOC_STORY=overlay`); JCC and Jinius mock
  gateways; real Nicosia open data.
- Landing page, cash-flow tabs, next best moves, smart loans, the partner API, inventory.
- The working title was replaced by the name Pyxis everywhere.

## 28 Nov: depth, real Jinius, operations and the pitch

**Product**
- Profitable demo bakery (about 8% margin; the gap is timing only), funding advisor (cash or loan, can I hire?),
  guided plans, staff accounts, Jinius instalments, big goals.
- Simplicity and accessibility pass for non-technical owners, on web and iOS (plain words, status words, paging).
- Personal: picks from your interests on Jinius Marketplace, spending tips, a step-by-step path to every goal.
- Smart Nicosia inside the business and for residents: parking pricing, city fees, roadworks simulator, city pulse
  PDF.
- All transactions (business and personal): filter, sort, totals, change a category, rules, CSV export.
- Money Pyxis found you (`GET /value`), on web and iOS Home.
- Greek questions get Greek answers; readable actors in the activity log.

**Integrations**
- Real Jinius Integrations API client (integration environment): invoices, mark as paid, shops, orders,
  legal-entity checks, remittance advice; features without an endpoint stay on the mock gateway.
- Live rehearsal of the stage path on the real BoC sandbox (`web/e2e/live-sandbox.spec.ts`).
- Fix: a proposal removed mid-approval returns 409, not 500.

**iOS**
- Parity with the web app: goal paths, picks and tips, Smart Nicosia, all transactions, the reconnect prompt,
  Money Pyxis found you; plain HTTP to local-network hosts for testing on a real iPhone.

**Operations**
- Prometheus metrics on `/metrics`; Prometheus, Alertmanager and Grafana with the *Pyxis* and *Pyxis · AI*
  dashboards and alerts.
- Structured JSON logs with `X-Request-ID`; Elasticsearch, Kibana and Filebeat. One `docker compose up -d` starts
  the app, monitoring and logs.
- Azure Container Apps deploy: GitHub Actions with OIDC, first in Bicep, then Terraform (with `terraform test` and
  tflint in CI). Off until enabled; not deployed.
- Security audit: a lock against double payments, CSV formula guard, security headers on every response, assistant
  and webhook hardening (replay protection), iOS assistant allow-list; `docs/security.md` (findings A1–A24).

**Brand and pitch**
- Logo directions traced from public-domain historical images; adopted F1, the copper compass.
- The 4-minute investor pitch: 7 slides + 9 appendix slides, word-for-word scripts, Q&A prep, evaluation criteria
  mapped; PowerPoint and PDF export; slide 3 shows the web app and the iPhone app side by side.
- Side-by-side web + iPhone demo video, re-recordable in one command (`scripts/demo-video/run.sh`).

**Docs**
- Full documentation pass: README, system map, architecture, an API reference for every endpoint, this changelog.

**Ask Pyxis on any model**
- The optional model engine is provider-agnostic (`ASSISTANT_ENGINE=llm`, `LLM_PROVIDER`): Anthropic Claude through
  its SDK, and OpenAI, Gemini, Mistral, Groq, OpenRouter, Azure OpenAI, local Ollama / LM Studio / vLLM / llama.cpp
  or any OpenAI-compatible server through Chat Completions. Metrics and dashboards carry a `provider` label.

## 29 Nov: pitch day

Coding stops at 15:30; pitches start at 16:30.

## By area (what exists now)

| Area | What | Docs |
| --- | --- | --- |
| Forecast | 90 days daily + 12-month growth path, explainable events, scenarios | [architecture.md](architecture.md) |
| Helpers | Collections, Payments, Compliance, Financing, Procurement, Funding, banking actions; approval + audit | [core-api.md](core-api.md), [banking-api.md](banking-api.md) |
| Assistant | Rules engine, optional language model (any provider, hosted or local), voice, EN/EL | [assistant-api.md](assistant-api.md) |
| Business | Cash flow, transactions, invoices, offers, loans, growth, guided plans, inventory, staff, reports, brief, afford | [api-reference.md](api-reference.md) |
| Personal | Overview, spending, save, goals and paths, deals and picks, invest, loans | [personal-api.md](personal-api.md) |
| Partners | BoC sandbox (PSD2 + payments + B2B), Jinius API, JCC, partner API + portals + webhooks | [partner-api.md](partner-api.md) |
| Smart Nicosia | Open data, events, parking, fees, roadworks, pulse PDF | [smart-nicosia.md](smart-nicosia.md) |
| Clients | Web (Next.js), iOS (SwiftUI), partner portals, pitch deck | [ios.md](ios.md) |
| Operations | Monitoring, logging, CI, Terraform, security | [monitoring.md](monitoring.md), [logging.md](logging.md), [security.md](security.md) |

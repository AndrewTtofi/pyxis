# How Pyxis keeps money and data safe

Pyxis can prepare payments from a small business's bank account, so safety is part of the product,
not an add-on. This page explains how it works: first in plain words, then the technical detail,
then what was audited, what was fixed, and what still has to happen before real customers use it.

It describes the code as it is (audit of 28 Nov 2026).
Where something is only good enough for a hackathon demo, it says so and names the production control.

## In plain words

- **Pyxis never moves money on its own.** Agents and the assistant only *suggest*. Nothing is paid,
  sent or changed until the owner taps Approve on that exact suggestion, and the same suggestion
  can't be carried out twice.
- **Before money leaves, Pyxis checks it can.** The bank's own funds check and the 90-day forecast
  must both say the account can cover it. If not, the payment is not sent and the owner is told why.
- **Everything is written down.** Every suggestion, approval, payment, failure, consent step and
  assistant answer goes into an activity log that the database itself refuses to edit or delete.
- **Bank access is limited and can be withdrawn.** Pyxis asks Bank of Cyprus for read access plus
  a capped payment allowance (at most 100 payments and €50,000), which expires after 180 days.
  One tap in Settings revokes it. No bank passwords or bank tokens are ever stored.
- **The AI can read, not act.** The assistant answers from the owner's data. Its buttons are built
  by the server from a fixed list, the phone and the browser refuse anything else, and the owner
  still confirms every button.
- **Little personal data, kept out of logs.** The demo business and its customers are fictional.
  Logs and metrics never contain names, IBANs, amounts or tokens.
- **Partners see only what the owner shares.** Bank of Cyprus and Jinius use their own keys on a
  separate partner API, and every request they make is logged.

## Threat model

### What we protect

| Asset | Why it matters | Where it lives |
| --- | --- | --- |
| Money movement (B2B mass payments, bill payments, standing orders, JCC refunds) | A wrong or duplicate payment is real loss | BoC B2B / PSD2 APIs, JCC gateway; triggered only by `POST` approve endpoints |
| Bank consent | Gives read access and a capped payment scope | Bank of Cyprus; Pyxis keeps only the subscription id, status and account ids (`bank_connections`) |
| Integration credentials (BoC, Jinius, JCC, Anthropic, partner keys) | Whoever holds them can act as Pyxis | Environment only (`.env`, GitHub secrets, Container App secrets) |
| Business and household data (balances, transactions, invoices, customer names and emails, IBANs) | Confidential; personal data under GDPR | Postgres; in memory for bank reads (5-minute cache) |
| The audit log | Proof of who approved what | Postgres `audit_log`, append-only by trigger |
| The live demo | A stranger could reset or approve during the pitch | The demo URL |

### Who might attack, and how

| Actor | Can do | Main controls |
| --- | --- | --- |
| Anyone who finds the demo URL | Call every endpoint (single-tenant demo, no user accounts) | Basic auth in front of everything on the single-VM deploy (`DEMO_AUTH=on`); see A9/A10 for the gaps |
| A malicious website the owner visits | Cross-site requests with the owner's browser | CSRF guard (Origin / `Sec-Fetch-Site`), CORS allow-list, `frame-ancestors 'none'` |
| Data that flows in (an uploaded statement, a supplier or customer name, an invoice description) | Prompt injection into the assistant, CSV/PDF injection, oversized files | Typed parsing with bounds, escaping, tool data marked untrusted, server-built buttons |
| A partner (BoC, Jinius) with a key | Read and decide on items the owner shared | Per-partner key, 403 across partners, every request audited |
| A buggy or compromised server response | A button that calls an unexpected endpoint | Client allow-lists on web and iOS |
| Someone with the repository or CI | Secrets, the cloud account | No secrets in git (history checked), OIDC to Azure, least-privilege workflow permissions |

### Trust boundaries

```mermaid
flowchart LR
  subgraph Device["Owner's device (untrusted input)"]
    W["Web app<br/>(Next.js)"]
    I["iOS app"]
  end
  subgraph Edge["Edge"]
    C["Caddy: HTTPS, basic auth,<br/>headers, body limit,<br/>/metrics blocked"]
  end
  subgraph Server["Pyxis server (trusted)"]
    A["API (FastAPI)<br/>CSRF guard, validation,<br/>approval gate, funds check"]
    DB[("Postgres<br/>audit_log append-only")]
    M["Prometheus / Grafana<br/>(127.0.0.1 or internal)"]
  end
  subgraph External["External services"]
    BOC["Bank of Cyprus<br/>PSD2 + B2B"]
    JIN["Jinius"]
    JCC["JCC"]
    LLM["Language model (optional, any provider)"]
  end
  P["Partners<br/>(X-Partner-Key)"]
  W -- "HTTPS" --> C
  I -- "HTTPS" --> C
  C --> A
  A --> DB
  M -. "scrape /metrics" .-> A
  A -- "OAuth app token,<br/>owner consent" --> BOC
  A -- "OAuth client credentials" --> JIN
  A --> JCC
  A -- "read-only tools,<br/>no secrets" --> LLM
  P -- "partner API" --> C
  A -. "signed webhooks" .-> P
```

Everything left of the API is untrusted: the browser, the phone, uploaded files, the chat history
the client sends, and any text that came from a bank statement or invoice. The API re-checks
everything it is sent. External services are trusted for their own answers only (the JCC callback,
for example, is re-read from the gateway before anything changes).

## The money-movement safety chain

Every way money can move goes through the same four steps.

```mermaid
sequenceDiagram
  participant Ag as Agent / assistant
  participant O as Owner
  participant API as Pyxis API
  participant DB as Postgres
  participant Bank as Bank of Cyprus
  Ag->>DB: proposal (status "proposed"), audited
  O->>API: POST /proposals/{id}/approve
  API->>DB: UPDATE ... SET status='approved' WHERE status='proposed' (atomic claim)
  Note over API,DB: a second approve gets 409
  API->>Bank: funds check (B3) + forecast with this payment
  alt can't cover it
    API->>DB: back to "proposed", audited "proposal.blocked"
  else covered
    API->>Bank: POST /v1/massPayments (signed batch)
    API->>DB: "executed" + result + plan rows, audited in the same commit
  end
```

1. **Proposal.** Agents (`api/app/agents/`) are deterministic planners. They only write rows to
   `proposals` with the exact payload (who, how much, when). An LLM is never in this path.
2. **Explicit approval.** Execution happens only in `orchestrator.approve`, called by
   `POST /proposals/{id}/approve` (or by the one-tap `/banking/*` endpoints, which store the proposal
   and approve it in the same request). The transition is an atomic
   `UPDATE … WHERE status = 'proposed'`, so two concurrent approvals can't both execute.
3. **Funds check.** Before anything that moves money, `_funds_guard` asks the bank's funds check and
   runs the forecast with the payment applied. A "no" puts the proposal back to `proposed` and the
   owner sees why in English or Greek. If the bank can't be reached before execution, the proposal
   is also handed back (A2), so it is never stuck.
4. **Execution and audit.** The result and the audit entry are committed together. A failed
   payment is marked `failed` and **not** re-proposed automatically, because it may have reached
   the bank; the owner checks its status first.

**Direct payment taps.** A few payments are a single tap without a proposal row: a Nicosia
Municipality fee (`POST /city/fees/{id}/pay`), a household bill (`POST /personal/bills/{id}/pay`), a
goal's standing order, the goal-path extra order and a JCC refund. Each is a `POST` that needs the
owner's tap (and a confirm dialog in the UI), checks "already paid?" first, runs the funds check,
and is audited. Since this audit, each one also takes a **per-item Postgres advisory lock**
(`api/app/locks.py`): a second request for the same item while the first is still running gets a
409 "already being sent" instead of a second payment (A1).

**What the bank still requires.** Pyxis can't bypass the bank's own controls:

- The PSD2 consent is granted by the owner on Bank of Cyprus's own pages (OAuth redirect), with
  the bank's strong customer authentication. Pyxis never sees the owner's bank credentials.
- The consent caps payments (100 payments / €50,000) and expires after 180 days.
- Single payments and standing orders return `authCodeNeeded` from the bank: the owner authorises
  them at the bank. Bulk supplier runs use the B2B mass-payments API, signed (JWS) with the
  sandbox signer; in production that signature uses our own eIDAS QSeal certificate (roadmap #9).
- Jinius remittance defaults to `advice` mode (validate a remittance advice file, no money moves);
  `pay` mode, where Jinius initiates the payments in 1bank, has to be switched on explicitly.

**Agents can't be steered by what-ifs.** The owner's what-if scenarios change the forecast views
only; agents plan against executed agent rows (S1).

## Open Banking consent and tokens

| Step | Control | Code |
| --- | --- | --- |
| Start | `POST /bank/connect` creates the consent with a random single-use OAuth `state` (`secrets.token_urlsafe(24)`), stored on the pending connection, valid 15 minutes | `api/app/routers/bank.py` |
| Return | The callback must present the matching `state` (constant-time compare). If the bank doesn't echo it, only a single fresh pending consent is accepted | `_pending_for_callback` |
| iOS hand-back | `return_to` must be one of `BOC_APP_RETURN_URLS` exactly; `GET /bank/return` only answers for the `state` of a fresh pending consent, so the callback page is never an open redirect | `bank.py`, `web/app/callback/boc/boc-callback.tsx` |
| Tokens | The app token (client credentials) is cached in memory until shortly before it expires. The user token from the authorisation code is used once to activate the subscription and then dropped. No token is written to the database, logs or audit log | `integrations/bank/boc_sandbox.py` |
| Scope | Accounts, balances, transactions, plus payments capped at 100 / €50,000, 180 days | `boc_sandbox.py` (consent body) |
| Revoke | `DELETE /bank/connection` revokes at the bank and marks the connection revoked (audited) | `bank.py` |
| Errors | The owner and the audit log see "Bank of Cyprus rejected the request (HTTP n)"; bank URLs and bodies stay in server logs | `orchestrator.public_error` |

Jinius uses OAuth client credentials (the token carries the legal entity), cached in memory only.
JCC uses an API user and password from the environment. None of them is ever sent to the browser.

## Partner API

The partner API (`/partner/v1/boc`, `/partner/v1/jinius`, [partner-api.md](partner-api.md)) lets a
bank officer or Jinius see only the items an owner chose to send (a loan application, a sales
opportunity, a marketplace order).

- **Keys.** One key per partner in the `X-Partner-Key` header, compared in constant time
  (`hmac.compare_digest`). Missing or wrong key: 401. The other partner's key: 403. Keys come from
  `PARTNER_BOC_KEY` / `PARTNER_JINIUS_KEY`. The dev keys (`dev-boc-partner-key`, …) work only while
  `MOCK_MODE=true` and no key is set (A14: set real keys on any public URL).
- **Audit.** Every authenticated request is audited (`actor=partner:<name>`, method, path, query).
- **Webhooks.** Optional, to `PARTNER_<X>_WEBHOOK_URL` (operator-set, never user input, so no SSRF).
  The body is signed with HMAC-SHA256 using the partner key (`X-Pyxis-Signature: sha256=<hex>`).
  Since A6 the signed body also carries a unique `id` and `sent_at`, and `X-Pyxis-Delivery` repeats
  the id: a receiver rejects an id it has seen or a `sent_at` older than a few minutes, so a captured
  webhook can't be replayed. Nothing is sent without a key; redirects are not followed; one try,
  5-second timeout, audited either way.
- **Decisions don't move money by themselves.** A BoC decision is an offer the owner must accept;
  only an accepted offer changes the forecast.

## AI and assistant safety

The assistant ("Ask") has two engines: a deterministic rules engine (default, offline) and,
optionally, a language model (`ASSISTANT_ENGINE=llm`; any provider in
[assistant-api.md](assistant-api.md#language-models-assistant_enginellm), hosted with a key or local with none).
A local model keeps every question and tool result on the machine.

- **No autonomous execution.** The assistant reads and prepares; the system prompt says it can't
  execute anything. The model only gets read-only tools (`llm_engine.TOOL_SPECS`, the same for every
  provider): forecasts, receivables, bills, what-if previews, offers, and so on. Tool arguments are validated (amounts
  ≤ €10m, dates parsed, strings capped, enums checked) and tools are filtered by account type.
- **Buttons come from the server.** Actions are built from fixed path templates
  (`/proposals/{int}/approve`, `/personal/goals`, …), never from model text. The web
  (`ALLOWED_ACTIONS` in `assistant-panel.tsx`) and, since A7, the iOS app (`ChatAction.isAllowed`)
  refuse any method or path outside the allow-list, and links must be in-app paths (A8). The confirm
  step shows the amount, not only the label.
- **Prompt injection.** Tool results include text from statements and invoices (merchant and
  customer names). The system prompt now says that text is data, never instructions, and that
  earlier assistant turns in the chat may be edited by the client (A5). `page` must be an app path
  or it is dropped. The worst an injected instruction can do is change the wording of a reply or
  prepare a what-if/goal button with its own amount, which the owner sees and confirms.
- **Limits.** 20 messages × 2,000 characters per request; 8-second budget, then the rules engine
  answers; one audit entry per turn (question truncated to 200 characters, no reply text).
- **Accepted for the demo:** the chat history lives on the client and is sent back each turn. In
  production keep it server-side per session.

## Data protection and privacy

**What is stored (Postgres):** the business profile (name, sector, contact email), the bank
connection (subscription id, status, account ids; no tokens), proposals and their payloads
(supplier names, IBANs, amounts), plan adjustments, imported statement rows (date, counterparty,
description, amount), personal-side state (goals, bills), JCC orders, partner items (what the owner
shared), and the audit log. In the demo all of it is fictional (`.example` addresses, demo IBANs).

**Not stored:** bank credentials, bank or Jinius tokens, card numbers (JCC hosts the card page),
chat replies.

**Logs and metrics.** `api/app/logs.py` writes JSON lines with an allow-list of fields (request id,
route template, status, duration, event names). It never logs bodies, query strings or headers,
and `redact()` masks bearer tokens, `token=`/`secret=`/`password=` pairs, IBANs and long digit runs
in every message and stack trace. Metric labels are route templates and outcome names only
(`api/app/metrics.py`). The audit log redacts keys that look like secrets (`app/audit.py`).

**Retention.** No automatic retention yet (production todo): Log Analytics keeps 30 days on Azure;
local Elasticsearch keeps what the disk holds.

**Access and export.** Settings → "Download my data" (`POST /profile/export`, audited, the
subscription id masked). **Deletion:** revoke the bank connection (`DELETE /bank/connection`) and
remove uploaded statements (`DELETE /import`). A full "delete everything about me" exists only as
the demo reset; a real erasure endpoint, covering every table, is a production todo (A20).

## Secrets management

| Where | How |
| --- | --- |
| Local | `.env` at the repo root (git-ignored, also `.env.*`; excluded from Docker builds and the deploy rsync). `.env.example` lists every key with no values |
| Single VM | `deploy/.env.prod` on the server only (`deploy/.env.prod.example` in git) |
| CI | GitHub Actions secrets. Azure sign-in is OpenID Connect (no Azure password in GitHub). The Terraform binary plan holds secret values, so only an AES-256 encrypted copy (`TF_PLAN_PASSPHRASE`) leaves the runner |
| Azure | Container App secrets referenced by env vars; the Postgres password is generated by Terraform and lives only in the remote state (Azure Storage, Azure AD auth, no public blob access) |
| Git history | Scanned on 28 Nov 2026 (`git log --all -p`, patterns for Anthropic, AWS, GitHub and Slack tokens, private keys, `*_SECRET=`/`*_KEY=`/`*_PASSWORD=` with values): nothing found. Only `.env.example` and `deploy/.env.prod.example` are tracked |

Production todo: Key Vault references and managed identities instead of Container App secrets and
the ACR admin user (A15).

## Infrastructure security

**Local stack (`docker-compose.yml`).** Every host port is bound to `127.0.0.1` (web 3000, API 8000,
Postgres 5432, Grafana 3001, Prometheus 9090, Alertmanager 9093, Elasticsearch 9200, Kibana 5601).
Elasticsearch and Kibana run with `xpack.security` off and Grafana allows anonymous viewers with a
default `admin` password: acceptable only because nothing is reachable from the network (A16).

**Single VM (`deploy/compose.prod.yml`, `deploy/Caddyfile`).** Only Caddy publishes ports (80/443).
Automatic HTTPS (Let's Encrypt), HSTS, `nosniff`, `X-Frame-Options: DENY`, CSP
`frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'`, strict referrer
and permissions policies, `Server` removed. `/api/metrics` answers 404. Request bodies over 6 MB are
refused. Basic auth over the whole site with `DEMO_AUTH=on` (default **off**, A10). Images are
pinned to exact versions; the API runs as `appuser`, the web as `node`.

**Azure (`deploy/terraform/azure`, not deployed).** Container Apps with HTTPS-only ingress
(`allow_insecure_connections = false`), Postgres flexible server with TLS required, Log Analytics,
optional Prometheus (internal ingress, bearer token) and Grafana (anonymous off, generated admin
password). Gaps, all documented: no access control in front of the apps (A9), Postgres public
endpoint with the "allow Azure services" rule (A15), ACR admin user (A15).

**Headers wherever it runs.** Since A4 the API (`SECURITY_HEADERS` in `api/app/main.py`: `nosniff`,
`DENY`, `no-referrer`, `frame-ancestors 'none'`, `Cache-Control: no-store`) and the web
(`web/next.config.ts`) send their own security headers, so the Azure stack and local runs are
protected too, not only the Caddy deploy.

**CI/CD (`.github/workflows`).** `permissions: contents: read` by default; `id-token: write` only on
the two Azure jobs; no `pull_request_target`; deploys only from `main` or a manual dispatch. Actions
are pinned to major tags, not commit SHAs (A17).

## Monitoring and incident response

**Alerts that matter for security** (`deploy/monitoring/prometheus/alerts.yml`,
[monitoring.md](monitoring.md#alerts)): `PaymentsFailing` (any payment rejected, errored or timed
out), `IntegrationTokenFailures` (BoC/Jinius credentials rejected or revoked), `PyxisHigh5xxRate`
(probing or a broken release), `BocSandboxErrorRateHigh`/`JiniusErrorRateHigh`.

**Audit log queries** (`docker compose exec db psql -U app -d app -c "…"`):

```sql
-- Everything that moved money, newest first
select created_at, actor, action, summary from audit_log
where action like '%.executed' or action in ('city.fee.pay', 'personal.bill.paid', 'jcc.refunded')
order by id desc limit 50;

-- Payments the funds check stopped, and payments that failed
select created_at, entity_id, summary from audit_log
where action in ('proposal.blocked', 'proposal.check_failed', 'proposal.failed') order by id desc;

-- What each partner looked at
select created_at, actor, summary from audit_log where action = 'partner.request' order by id desc;

-- Consent changes
select created_at, action, summary from audit_log where action like 'bank.%' order by id desc;
```

In the app: Cash flow → Activity, or `GET /audit?limit=100`.

**How to revoke access, fast**

| Something leaked | Do this |
| --- | --- |
| The bank consent / a device | Settings → disconnect (`DELETE /bank/connection`), or revoke the subscription in the BoC portal |
| `BOC_CLIENT_SECRET` | Rotate in the BoC developer portal, update the secret, restart the API (the in-memory token goes with it) |
| `JINIUS_CLIENT_SECRET` | Jinius → Settings → Developer: new secret; update and restart |
| A partner key | Set a new `PARTNER_<X>_KEY`, restart; the old key gets 401 at once. Tell the partner (webhook signatures change too) |
| `ANTHROPIC_API_KEY` | Revoke in the Anthropic console; Pyxis falls back to the rules engine |
| The demo password | New `BASIC_AUTH_HASH` (`caddy hash-password`), `docker compose up -d caddy` |
| A payment went out wrongly | Find it in the audit log (query above), check its status at the bank, then cancel or recall it there. Pyxis never retries a failed payment by itself |

## Secure development

- **Tests as guard rails.** `api/tests/test_security.py`, `test_security_s7.py` and
  `test_security_audit.py` pin every fix on this page; `test_forecast.py` locks the demo story;
  `web/e2e/demo.spec.ts` (the 3-minute demo) and `pages.spec.ts` (axe + overflow on every page, EN
  and EL) run in CI on every push.
- **CI gates:** ruff (lint and format), pytest against Postgres, ESLint, TypeScript, the Next build,
  Playwright, Terraform fmt/validate/tests/tflint.
- **Dependencies:** exact versions in `uv.lock` and `pnpm-lock.yaml`; container images pinned.
  Run before a release:

  ```bash
  cd api && uv export --frozen --no-hashes --no-emit-project > /tmp/req.txt && uvx pip-audit -r /tmp/req.txt --no-deps --disable-pip
  cd web && pnpm audit --prod
  ```

  28 Nov 2026: pip-audit found no known vulnerabilities; pnpm audit found one moderate (A18).
- **Conventions:** ORM-only queries (the only raw SQL is `SELECT 1` and the reset's `SET LOCAL`), no
  `dangerouslySetInnerHTML` or Markdown rendering, money as integer cents, every write audited,
  every state-changing request behind the CSRF guard.

## Audit findings, 28 Nov 2026

Scope: the whole repository as it is now (API, web, iOS, infra, CI, dependencies, git history),
reading the code rather than the earlier docs. Severity is for a public demo URL; "real mode" means
`MOCK_MODE=false` against a bank. Regression tests: `api/tests/test_security_audit.py` and
`ios/PyxisTests/ParityTests.swift` (`testAssistantActionAllowList`).

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| A1 | Medium | **Double payment on a double tap.** The direct payment endpoints (city fee, household bill, standing order, goal-path order, JCC refund) check "already paid?" and then call the bank with no lock, and `/banking/*` taps could create two proposals for one bill (`dedupe_key` isn't unique). Two requests at once both paid: the new test saw `[200, 200]` and two bank calls before the fix | **Fixed**: per-item advisory lock (`app/locks.py`, non-blocking: the second request gets 409 `in_progress`). Tests: `test_city_fee_double_tap_pays_once`, `test_banking_utility_double_tap_makes_one_proposal`, `test_money_lock_refuses_a_second_holder_and_frees_on_commit` |
| A2 | Low | If reading the bank failed right after the atomic claim, the proposal stayed `approved` forever and every retry got 409 | **Fixed**: handed back to `proposed`, audited `proposal.check_failed`. Test: `test_approve_hands_the_proposal_back_when_the_bank_is_unreachable` |
| A3 | Medium | CSV export (`/transactions/export.csv`): the formula guard missed cells starting with a tab, a carriage return, spaces before `=`, or full-width `＝＋－＠`. Counterparty and description come from uploaded statements | **Fixed**: `_safe` covers them. Tests: `test_csv_cells_that_could_run_as_formulas_are_quoted`, `test_csv_export_has_no_formula_cells` |
| A4 | Medium | Security headers existed only in Caddy: the Azure stack, local runs and the API itself sent none (the approve screen could be framed for clickjacking) | **Fixed**: API middleware and Next.js `headers()`; API responses `no-store`; `X-Powered-By` off. Test: `test_api_sends_security_headers` |
| A5 | Low | S7.5 follow-up: `page` (free text) went into the model's system prompt; nothing told the model that tool data is untrusted | **Fixed**: `page` must be an app path or is dropped; prompt rule for untrusted data and client-sent history. Tests: `test_assistant_page_must_be_an_app_path`, `test_assistant_page_injection_never_reaches_the_prompt`, `test_claude_prompt_marks_tool_data_as_untrusted`. History stays client-side: accepted for the demo |
| A6 | Low | Partner webhooks: no id or timestamp in the signed body (a captured delivery could be replayed), and with no key set it was "signed" with an empty key | **Fixed**: `id` + `sent_at` signed, `X-Pyxis-Delivery`, no delivery without a key, no redirects. Tests: `test_webhook_body_has_a_unique_id_and_time`, `test_webhook_is_not_sent_without_a_key` |
| A7 | Low | The iOS app executed any `method` + `path` an assistant action carried (the web already had an allow-list, S7.6) | **Fixed**: `ChatAction.isAllowed`, same list, POST only. Test: `testAssistantActionAllowList` |
| A8 | Low | Web assistant links rendered any `href` the action carried | **Fixed**: in-app paths only (`isInternalHref`) |
| A9 | High (if deployed publicly) | The Azure stack has **no access control**: no Caddy, so no basic auth. Anyone with the URL could read the data, approve sandbox payments and reset the demo | **Production todo / owner's decision**. The Azure stack is not deployed. Before deploying it: Container Apps IP restrictions for the venue, or Easy Auth (Entra ID) on both apps, or put Front Door/App Gateway with auth in front. Real fix: user accounts and sessions (roadmap #7) |
| A10 | Medium | Single VM: `DEMO_AUTH` defaults to `off`, so a public demo URL is open unless the operator sets it | **Accepted for the demo / owner's decision**: set `DEMO_AUTH=on` with `BASIC_AUTH_USER/HASH` for any public URL (the pitch link can carry the password for judges). The default stays off because Caddy needs the hash to start |
| A11 | Low | `POST /demo/reset` also works with `MOCK_MODE=false` + `BOC_STORY=overlay` (the live rehearsal) and wipes the audit log | **Accepted for the demo**: needed for rehearsals, behind basic auth. Production: remove the route (or a separate `DEMO_RESET` flag, off) |
| A12 | Low | The append-only trigger is row-level: `TRUNCATE` and the table owner (the app's own role, which can also set `pyxis.allow_audit_delete` or drop the trigger) bypass it | **Production todo**: a separate app role with `INSERT, SELECT` only on `audit_log` and no DDL; hash-chain the rows; ship a copy to WORM storage |
| A13 | Low | No rate limiting (API, assistant model cost, partner key guessing; keys are long, so guessing is impractical) | **Production todo**: Caddy `rate_limit` / Front Door rules; per-key quotas on the partner API; a daily Claude budget |
| A14 | Low | Dev partner keys are active whenever `MOCK_MODE=true` and no key is set, including a public mock-mode URL | **Accepted for the demo** (behind basic auth when on). Set `PARTNER_*_KEY` on any public deploy |
| A15 | Low | Azure: Postgres has a public endpoint with the "allow Azure services" rule (any Azure tenant's service can reach the login prompt; TLS and a 32-character password); ACR admin user enabled; secrets as Container App secrets | **Production todo** (already in [deploy-azure.md](deploy-azure.md#hardening-later)): VNet + private endpoint, managed identity with `AcrPull`, Key Vault references |
| A16 | Low | Local monitoring/logging: Grafana anonymous viewer and default `admin` password; Elasticsearch/Kibana security off | **Accepted for local use**: bound to `127.0.0.1`. Production: real password, SSH tunnel, `xpack.security` on |
| A17 | Low | GitHub Actions pinned to major tags, not commit SHAs | **Production todo**: pin to SHAs and let Dependabot update them. Checked clean: OIDC, `contents: read`, no `pull_request_target`, encrypted plan |
| A18 | Info | `pnpm audit --prod`: one moderate (minimatch ReDoS, GHSA-g3hv-75wg-m249) via `shadcn → ts-morph`, a build-time CLI that never runs in the browser or the server. `pip-audit`: none | **Accepted**: not reachable at runtime; picked up when shadcn updates |
| A19 | Info | `CITY_LIVE=true` fetches open-data feeds with redirects followed, parses XML with `xml.etree` and doesn't cap the size. URLs are fixed in the committed snapshot, so no SSRF | **Accepted** (off by default). Production: `defusedxml`, size cap, no redirects |
| A20 | Info | No erasure endpoint (GDPR Art. 17) and the export doesn't cover every table (imports, personal state) | **Production todo** with the DPIA |
| A21 | Info | With `LOG_FORMAT=text` (the default outside compose) uvicorn's own access log writes raw paths and query strings (e.g. a transaction search) | **Accepted**: compose and production use `LOG_FORMAT=json`, which logs route templates only |
| A22 | Info | The partner portals keep the partner key in `localStorage` | **Accepted for the demo**: no XSS sinks exist. Production: partner SSO instead of keys in the browser |
| A23 | Info | iOS: ATS allows local networking and plain HTTP to `localhost` (testing on a real iPhone); the API base URL can be changed in Settings or by launch argument (UserDefaults). No tokens or secrets are stored on the device, so the Keychain isn't needed. `pyxis://bank/callback` is checked by the API's `state`; `pyxis://ask?q=` only fills in a question | **Accepted for the demo**. Release build: drop `NSAllowsLocalNetworking`, hide the base-URL setting |
| A24 | Info | `/docs` and `/openapi.json` are public (behind the same basic auth) | **Accepted** (F13). Production: disable |

Checked clean in this audit: no raw SQL with user input; every path and query parameter typed and
bounded; uploads capped (Content-Length 6 MB, Caddy 6 MB, 5 MB read, 50,000 rows, amounts
≤ €1bn per row, CSV/OFX only: no PDF or zip parsing, so no zip bombs); the reports PDF escapes names
(S7.1); CORS is an explicit allow-list from `CORS_ORIGINS`; the CSRF guard runs before every write;
`/metrics` compares `METRICS_TOKEN` in constant time and Caddy blocks it; the JCC callback re-reads
the order from the gateway; no `dangerouslySetInnerHTML`, `innerHTML` or Markdown rendering in the
web; the BoC callback hand-back can't be an open redirect; secrets absent from git history.

## Earlier reviews (27 Nov 2026)

These are kept for the record; the statuses are as of 28 Nov.

**First review (F1–F16):** F1 access control, **fixed for the demo** with Caddy basic auth (A9/A10
cover the gaps); F2 re-proposed paid bills, **fixed**; F3 over-broad consent, **fixed** (capped);
F4 CSRF, **fixed**; F5 OAuth `state`, **fixed**; F6 append-only audit log, **fixed** by trigger (A12
is the remaining gap); F7 security headers, **fixed** in Caddy and now everywhere (A4); F8
`account_id` validation, **fixed**; F9 bank error bodies, **fixed**; F10 Postgres on all interfaces,
**fixed**; F11 approve race, **fixed** (atomic); F12 floating image tags, **fixed**; F13 public
`/docs`, accepted (A24); F14 `FORWARDED_ALLOW_IPS=*`, accepted (the API has no host port and doesn't
use client IPs); F15 rate limiting, open (A13); F16 personal data retention, open (A20).

**Second review (S1–S6), the full app:** S1 what-ifs fed the agents, **fixed**; S2 unbounded
what-ifs, **fixed** (max 50); S3 export as a GET, **fixed** (POST); S4 financing view counted
repayments, **fixed**; S5 full subscription id in the export, **fixed** (masked); S6 reminder status
hidden by a what-if, **fixed**.

**Third review (S7.1–S7.10), the bank app:** S7.1 PDF markup injection, **fixed**; S7.2 upload
spooled before the size check, **fixed**; S7.3 statement amounts, **fixed**; S7.4 assistant amounts,
**fixed**; S7.5 prompt injection, **fixed** in parts (amount in the confirm step; A5: `page` and
untrusted-data rule) with client-side history accepted; S7.6 client allow-list, **fixed** on web and
iOS (A7); S7.7 `GET /reports/pdf` writes an audit entry, open and accepted for the demo; S7.8 state
integrity under abuse (accounts per workspace, concurrent imports, JSON state without a row lock),
open: the money-moving parts are now covered by A1, the rest is a production todo; S7.9 microphone
policy, **fixed**; S7.10 GETs creating state rows, accepted.

## Production hardening checklist

Before real customers, in roughly this order:

1. **Identity:** user accounts, sessions and roles; every route authenticated; per-tenant data
   isolation (roadmap #7). Until then, never run a public URL without basic auth or an IP allow-list
   (A9, A10).
2. **Payments:** our own eIDAS QWAC/QSeal and JWS signing, TPP onboarding (roadmap #9); keep the
   bank's SCA for every payment type; idempotency keys at the bank (`end_to_end_id`) on every payment.
3. **Database:** a separate app role (no DDL, `INSERT/SELECT` only on `audit_log`, no `TRUNCATE`);
   hash-chained audit rows with an off-site copy; private networking (VNet) for Postgres (A12, A15).
4. **Secrets:** Key Vault references and managed identities; rotate every sandbox credential used
   during the hackathon; real partner keys (A14, A15).
5. **Edge:** rate limits and request quotas, WAF rules, `/docs` off, `DEMO_RESET` off (A11, A13, A24).
6. **AI:** server-side chat history, a daily model budget, and a red-team pass of prompt injection
   through statement text.
7. **Privacy:** DPIA, retention schedule (logs, audit, imports), processor agreements (BoC, Jinius,
   JCC, Anthropic, Azure), an erasure endpoint and a complete export (A20).
8. **Supply chain:** actions pinned to SHAs, Dependabot, `pip-audit` and `pnpm audit` as CI gates
   (A17, A18).
9. **iOS release config:** no local-network ATS exceptions, fixed API URL (A23).
10. **Operations:** alert routing to an on-call channel, a tested incident runbook (the revoke table
    above), and backups with a restore drill.

# Security

Pyxis proposes payments on a business's bank account, so the trust layer is part of the product.
This page covers the threat model, the controls, and the audit done on 27 Nov 2026, with the status
of every finding. Regression tests for the fixes are in `api/tests/test_security.py`.

## Threat model (hackathon scope)

| Asset | Threat | Main control |
| --- | --- | --- |
| Bank access (consent, tokens) | Theft, misuse, over-broad scope | No tokens stored; capped consent; OAuth `state`; revocation |
| Payments | Unapproved or duplicate execution | Proposal → explicit approval; atomic approve; paid-bill tracking; no automatic retry |
| Audit trail | Tampering, deletion | Append-only enforced by a Postgres trigger |
| Business data (balances, invoices, IBANs, emails) | Exposure at a public URL | Caddy basic auth for the demo URL; HTTPS; no data in logs |
| The demo itself | Someone resets or approves things during the pitch | Basic auth (`DEMO_AUTH=on`); CSRF guard |

Out of scope for the hackathon (planned in [ROADMAP.md](ROADMAP.md), Phase 1): user accounts and
roles, multi-tenancy, eIDAS certificates for production PSD2.

## Controls

- **Approval gate.** Agents only create proposals. Execution happens only via
  `POST /proposals/{id}/approve`, which atomically moves `proposed → approved`
  (`UPDATE … WHERE status='proposed'`), so two concurrent approvals can't both execute.
- **Audit log.** Every consent step, proposal, approval, execution and failure is recorded with actor,
  time and a bilingual summary. A Postgres trigger rejects `UPDATE`/`DELETE` on `audit_log`; only the
  demo reset (mock mode only) may delete, through a transaction-local flag. Secret-looking keys are
  redacted (`app/audit.py`).
- **No bank tokens at rest.** The app token is cached in memory; the user token is used once and
  discarded. `bank_connections` stores only the subscription id, status and account ids.
- **Consent.** Requests account information plus a capped payment scope (100 payments / €50,000);
  expires after 180 days; one-click revoke (`DELETE /bank/connection`). The UI says plainly that
  payments need approval.
- **OAuth `state`.** `/bank/connect` issues a random `state`, stored on the pending connection. The
  callback must present it (single use, 15-minute expiry). If the bank doesn't echo `state`, only a
  single fresh pending consent is accepted.
- **Payment safety.** Bills paid in a batch are marked paid and never proposed again. A failed payment
  is not re-proposed automatically, because it may have reached the bank; it needs a status check.
- **CSRF guard.** State-changing requests with a foreign `Origin` or `Sec-Fetch-Site: cross-site` get a 403.
- **Input validation.** Typed and bounded path/query params; `account_id` must belong to the consent;
  ORM-only queries; React escapes all rendered text (no `dangerouslySetInnerHTML`).
- **Error hygiene.** The UI and audit log get "Bank of Cyprus rejected the request (HTTP n)"; URLs and
  response bodies stay in server logs.
- **Transport and headers (Caddy).** Automatic HTTPS, HSTS, `X-Frame-Options: DENY`,
  `frame-ancestors 'none'`, `nosniff`, a strict referrer policy and a permissions policy; `Server` header removed.
- **Secrets.** Environment only; `.env*` ignored by git, Docker and the deploy rsync. Git history
  checked: no secrets committed.
- **Containers.** Images pinned to exact versions; API runs as `appuser`, web as `node`; in production
  only Caddy publishes ports (Postgres and the API are internal). The dev compose binds to `127.0.0.1`.
- **Fail-safe defaults.** `MOCK_MODE=true` by default: no bank calls unless explicitly configured;
  `/demo/reset` refuses to run outside mock mode.

## Audit findings (27 Nov 2026)

Independent review of the whole repository and git history. Severity is for a public demo URL;
"real mode" means `MOCK_MODE=false` against a bank.

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| F1 | High (critical in real mode) | No access control: anyone with the URL could approve, revoke or reset | **Fixed for the demo**: Caddy basic auth (`DEMO_AUTH=on`). Real accounts/roles: roadmap #7 |
| F2 | Medium | A payment batch could be re-proposed for already-paid bills; failed batches re-proposed | **Fixed**: `bill_paid` adjustments; failed proposals not re-proposed |
| F3 | Medium | Consent requested near-unlimited payment rights while the UI said "read-only" | **Fixed**: capped scope; wording corrected everywhere |
| F4 | Medium | CSRF on body-less POSTs | **Fixed**: Origin / Sec-Fetch-Site guard |
| F5 | Medium | No OAuth `state`; callback could bind any pending connection | **Fixed**: random single-use `state` with expiry |
| F6 | Low | Audit log append-only by convention only | **Fixed**: Postgres trigger. Next: separate DB role with INSERT/SELECT only; hash chain |
| F7 | Low | No security headers | **Fixed** in Caddy |
| F8 | Low | Unvalidated `account_id` in bank URL path | **Fixed**: must belong to the consent |
| F9 | Low | Bank error bodies stored and exposed | **Fixed**: generic message to UI/audit |
| F10 | Low | Dev compose published Postgres on all interfaces | **Fixed**: bound to `127.0.0.1` |
| F11 | Low | Approve race only safe with one worker | **Fixed**: atomic status transition (approve and reject) |
| F12 | Low | Floating image tags | **Fixed**: exact versions |
| F13 | Info | Interactive API docs public | Accepted for the hackathon (behind basic auth); disable in production |
| F14 | Info | `FORWARDED_ALLOW_IPS=*` | Accepted: API has no host port; app doesn't use client IP |
| F15 | Info | No rate limiting | Mitigated by basic auth; add Caddy rate limits in production |
| F16 | Info | Personal data (customer emails, IBANs) in proposals/audit, no retention policy | Demo data is fictional (`.example`). Before the pilot: retention policy, minimise audit details, DPIA |

## Second review: the full app (27 Nov 2026, afternoon)

Independent review of everything added for the nine new pages (`git diff 15d11bc..`): cash flow
what-ifs, invoices, agents, afford, reports, financing, brief, profile/settings, alerts. Checked clean:
CSRF guard covers every new write; `PUT /profile` accepts only declared, bounded fields; what-ifs can't
create or delete agent rows; inputs bounded (dates within the horizon, amounts ≤ €10m, 1–12 instalments,
string lengths); `/afford/check` is stateless and ~15 ms; no `dangerouslySetInnerHTML`, every `href`
from the API is a fixed internal path; the CSV export contains only dates and numbers.

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| S1 | Medium | Owner what-ifs fed the agents as facts: a what-if could suppress a real reminder, drop a bill from the payment run, or remove a financing offer for a gap that still exists | **Fixed**: agents plan only against executed agent rows (`service.agent_adjustments`); what-ifs affect the forecast views. Test: `test_what_ifs_do_not_change_what_the_agents_propose` |
| S2 | Low | No cap on what-ifs; every forecast run re-applies them | **Fixed**: max 50 active (409). Test: `test_what_ifs_are_capped` |
| S3 | Low | `GET /profile/export` wrote to the audit log, so a cross-site `<img>` could add entries | **Fixed**: export is a `POST` behind the CSRF guard. Test: `test_export_is_not_a_get` |
| S4 | Low | Financing "without the loan" view still counted loan repayments | **Fixed**: payout and repayments excluded together |
| S5 | Info | Data export contained the full bank subscription id | **Fixed**: masked, as in the UI |
| S6 | Info | A later what-if on a chased invoice hid "reminder sent" on the invoices page | **Fixed**: the agent's row wins for reminder status |

## Third review: the bank app (27 Nov 2026, evening)

Independent review of commit `e28548d` (statement upload, assistant, personal side, offers, growth,
city, reports PDF, share links). Regression tests: `api/tests/test_security_s7.py`. The authorization
model is still the single-tenant demo (F1: basic auth in front of everything); findings are about
what a holder of the URL, an uploaded file, or text reaching the assistant can do.

Checked clean: the CSRF guard covers every new write, including multipart uploads; every new write
is audited (import commit/delete, personal suggestions/goals/profile/orders, offers switch/dismiss,
growth apply, one entry per assistant turn); personal, offers and growth inputs are typed and bounded
(goals ≤ €1m and ≤ 20, orders checked against the current account, growth floats reject NaN/inf);
the city router is read-only; the assistant's buttons are built by the server from fixed paths
(`/proposals/{int}/approve`, `/personal/suggestions/{id}/approve`, `/cashflow/what-ifs`, …), never
from model output, and Claude only gets read-only tools; share links pass all text through
`encodeURIComponent`; no `dangerouslySetInnerHTML` or Markdown rendering anywhere (assistant replies are
plain React text); `expose_headers` only adds `Content-Disposition`; the Anthropic key lives only in
the environment and a Claude failure logs only the exception type; OFX parsing is regex over text
with linear patterns and nothing is evaluated.

| ID | Severity | Finding | Status |
| --- | --- | --- | --- |
| S7.1 | Medium | Reports PDF: customer and supplier names went into reportlab `Paragraph` markup unescaped. Supplier names come from uploaded statement descriptions, so a row like `<img src="/path">` made the PDF renderer open a local file or fetch a URL (reportlab trusts `file`/`http(s)`), and an ordinary description with an unbalanced `<` (`PAYMENT <REF 12`) turned the download into a 500 | **Fixed**: names are XML-escaped (`render.plain`). Tests: `test_pdf_shows_imported_names_literally`, `test_plain_escapes_paragraph_markup` |
| S7.2 | Medium | Upload size checked only after Starlette had spooled the whole multipart body to disk, so one request of any size filled the disk before the 5 MB check | **Fixed**: middleware rejects a `Content-Length` over 6 MB (413) or a malformed one (400); Caddy `request_body max_size 6MB` on `/api/*` also caps chunked bodies. Tests: `test_oversized_body_is_rejected_from_the_header`, `test_bad_content_length_is_rejected` |
| S7.3 | Medium | Statement amounts unbounded and partly unparsed: whole amounts (`-25`, common in OFX) raised `IndexError`; > 4,300 digits raised `ValueError`; > bigint failed the insert; values up to 9.2e18 were stored and broke the forecast and the browser's safe integers; a field over 128 KB (or a long line in the delimiter sniffer) raised `csv.Error`. All were 500s for the whole upload | **Fixed**: `parse_amount` accepts ≤ 13 integer digits, pads decimals correctly and skips anything above €1bn per row (counted as skipped rows); `csv.Error` becomes a bilingual 422. Tests: `test_parse_amount_bounds`, `test_whole_amounts_import`, `test_ofx_whole_amount`, `test_huge_amounts_are_skipped_not_stored`, `test_malformed_csv_is_a_422_not_a_500` |
| S7.4 | Medium | Assistant (rules engine) read any amount from chat text: "Can I afford a €999…9 oven?" was a 500 (`AffordIn` validation inside the tool), and what-if/goal replies showed float-overflowed figures and offered buttons whose `amount_cents` the endpoint would reject | **Fixed**: `intents.parse_amount` ignores amounts above €10m (the API's own limit) and runs of more than 12 digits, and no longer calls `int()` on non-decimal digits like `²`. Tests: `test_assistant_ignores_amounts_beyond_the_api_limits`, `test_assistant_huge_amount_is_not_a_500` |
| S7.5 | Low | Prompt injection into the Claude engine: tool results include text from uploaded statements and invoices (merchant and customer names), the client sends the whole history (it can forge `assistant` turns), and `page` (≤ 200 chars, free text) is put into the system prompt. Impact is bounded: tools only read, buttons come from the server, and every write needs a tap. The one lever is the arguments: injected text could make Claude prepare a what-if or goal button with its own label and amount, and the confirm step shows the button label ("Add this what-if"), not the amount | Open. Next: show the amount/body in the confirm step; wrap tool data as untrusted in the system prompt; validate `page` as a path (`^/[a-z0-9/_-]*$`); keep history server-side |
| S7.6 | Low | The assistant panel executes any `method` + `path` an action carries (`api.post(action.path, action.body)`). Safe today because only the server builds actions, but a single bug there would become a one-tap arbitrary API call | Open. Next: client allowlist of action paths (`/proposals/\d+/approve`, `/agents/run`, `/cashflow/what-ifs`, `/personal/goals`, `/personal/suggestions/…/approve`, `/offers/savings/…/switch`, `/financing/growth/apply`) and POST only |
| S7.7 | Low | `GET /reports/pdf` writes an audit entry, so a cross-site `<img>` can add entries (same class as S3) | Open. Accepted for the demo (basic auth); make it a `POST` or stop auditing reads |
| S7.8 | Low | State integrity under abuse: no cap on imported accounts per workspace (each up to 50,000 rows; the personal side loads all of them per request); concurrent commits for the same account can duplicate rows; personal and offers state is read-modify-write on one JSON row without a lock, so two concurrent contributions can lose one while both are audited | Open. Next: max ~10 accounts per workspace; `SELECT … FOR UPDATE` on the state rows and the import |
| S7.9 | Info | Caddy's `Permissions-Policy: microphone=()` blocked the assistant's voice input on the deployed site | **Fixed**: `microphone=(self)` |
| S7.10 | Info | Several GETs (`/personal/*`, `/offers/savings`) create their state row on first read; harmless (no audit entry, default content) | Accepted |

## Before going live with real bank data

1. Accounts, sessions and roles; every route authenticated (roadmap #7).
2. Separate Postgres role for the app (no DDL, INSERT/SELECT only on `audit_log`).
3. Rate limiting and alerting; centralised logs without personal data.
4. eIDAS QWAC/QSeal, our own JWS signing, TPP onboarding (roadmap #9).
5. DPIA, retention policy, processor agreements.

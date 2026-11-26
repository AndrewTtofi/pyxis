# Security

Tameio proposes payments on a business's bank account, so the trust layer is part of the product.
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

## Before going live with real bank data

1. Accounts, sessions and roles; every route authenticated (roadmap #7).
2. Separate Postgres role for the app (no DDL, INSERT/SELECT only on `audit_log`).
3. Rate limiting and alerting; centralised logs without personal data.
4. eIDAS QWAC/QSeal, our own JWS signing, TPP onboarding (roadmap #9).
5. DPIA, retention policy, processor agreements.

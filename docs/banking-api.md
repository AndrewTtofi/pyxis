# More Bank of Cyprus and Jinius operations (`/banking`)

Agent actions that live outside the dashboard plan: a Jinius e-invoice for a slow public
customer, electricity and water bills, the payroll as one payment, and holding a supplier batch
when a customer is late. Plus a "can the account cover it?" check and the bank's biller and loan
lists. Code: `api/app/routers/banking.py`, `api/app/agents/banking.py`. Ideas B2–B5, B7, J1 in
[ideas.md](ideas.md).

None of these are part of `POST /agents/run`, so the demo plan, its numbers and "Approve all" are
unchanged. They are worked out on request (Invoices and bills page, the assistant).

**Approval and audit.** Each `POST` is the owner's tap on one suggestion: it is stored as the
agent's proposal and approved in the same step (`orchestrator.create_and_approve`: funds check,
then the bank or Jinius, then the audit log as proposed by the agent, approved by the owner,
executed). The response is the proposal (same shape as `GET /proposals`). `404` when the
suggestion no longer exists, `409` without a bank connection or when the bank can't do it,
`502` when the bank call failed (the failure is on the proposal and in the audit log).

| Method | Path | What it does | Moves money? |
| --- | --- | --- | --- |
| GET | `/banking/suggestions` | `{einvoice, payroll, utilities, holds}`. Each suggestion: `{key, agent, kind, title(_el), rationale(_el), impact_cents, path, payload}`; `path` is where to `POST` to approve it. `utilities` rows: `{bill_id, label(_el), biller_code, biller_name, bill_number, amount_cents, due_date, status: "due"\|"paid", proposal_id, bank_status, path}`. Read only | no |
| POST | `/banking/einvoice/{invoice_id}` | J1 (Collections): send this public-sector customer's invoice as a Jinius e-invoice (government bodies prioritise them for payment within 20 days). Adds the collection to the plan | no |
| POST | `/banking/utilities/{bill_id}/pay` | B2 (Payments): pay this electricity or water bill with Bank of Cyprus on its due date (a payment row with the biller code and bill number) | **yes** |
| POST | `/banking/payroll/{on_date}` | B4 (Payments): pay the payroll due on this date (monthly or the 13th salary) as one BoC payroll (group) payment. Staff who opened a BoC salary account through [staff-api.md](staff-api.md) are paid to it | **yes** |
| POST | `/banking/hold/{batch_proposal_id}` | B5 (Payments): a customer is late, so cancel the pending supplier batch at the bank and propose it again a week later | cancels one |
| POST | `/banking/funds-check` | B3: "can the account cover X on this date?" without paying. Body `{amount_cents, on_date?}` (date within the 90-day forecast, else `422`). Returns `{available, amount_cents, source: "bank"\|"balance"\|"none", available_cents, message(_el), short_date?, short_balance_cents?}`. The same guard runs before every payment | no |
| GET | `/banking/billers` | The bank's utility biller list (code, name) | no |
| GET | `/banking/loans` | B7: the business's existing BoC loans, read from the loan accounts | no |

**Real vs mock.** With `MOCK_MODE=true` all of this runs on the demo scenario and the mock bank.
With the live sandbox, payments go through the BoC sandbox; operations the sandbox doesn't offer
answer `409` (`UnsupportedOperation`). The e-invoice uses the Jinius client (mock unless real
Jinius credentials are configured, see [jinius-setup.md](jinius-setup.md)).

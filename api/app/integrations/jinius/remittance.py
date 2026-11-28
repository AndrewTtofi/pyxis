"""The supplier batch as a Jinius remittance (docs/jinius-api-reference.md §6).

Jinius remittance management *is* a payment channel: submitting an advice file makes Jinius initiate
the payments in 1bank (a signatory approves them there) and email each supplier its remittance
advice. There is no "advice only" call. So, per JINIUS_REMITTANCE_MODE:

- advice (default): the BoC mass payment pays. Afterwards the same batch is built as a Jinius
  remittance advice file and sent to `POST /v3/remittances/filevalidation` (checks only, no money
  moves), and the supplier invoices that came from Jinius are marked paid there
  (`markAsPaid`, reference = the BoC batch id) so the supplier sees the payment.
- pay: Jinius pays instead of the BoC mass payment (never both, so nothing is paid twice).
- off: nothing on Jinius.

Only with a real Jinius connection (credentials set, MOCK_MODE=false); the demo path is unchanged.
Jinius failures never undo or fail a bank payment that already went out: they are recorded in the
proposal's result (and so in the audit log).
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Any

from app.integrations.jinius.base import (
    Bill,
    JiniusClient,
    JiniusUnavailable,
    RemittanceAdvice,
    RemittanceInvoice,
    RemittancePayment,
)


def batch_key(payments: list[dict[str, Any]]) -> str:
    """A stable remittanceAdviceId for these payments (Jinius: unique per file, max 35)."""
    raw = "|".join(sorted(f"{p['bill_id']}:{p['execution_date']}" for p in payments))
    return "PX" + hashlib.sha1(raw.encode()).hexdigest()[:14].upper()


def _digits(account: str) -> str:
    return re.sub(r"\D", "", account or "")


def advices(
    payload: dict[str, Any], bills: list[Bill], debtor_account: str = "", batch_id: str = ""
) -> list[RemittanceAdvice]:
    """One advice file per execution date (a file has a single execution date)."""
    by_id = {b.bill_id: b for b in bills}
    debtor = _digits(debtor_account) or _digits(payload.get("debtor_account_id", ""))
    base = re.sub(r"[^A-Za-z0-9]", "", batch_id)[:24] or batch_key(payload["payments"])
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for p in payload["payments"]:
        groups[p["execution_date"]].append(p)
    out = []
    for n, (day, pays) in enumerate(sorted(groups.items()), start=1):
        advice_id = base if len(groups) == 1 else f"{base}D{n}"
        rows = []
        for i, p in enumerate(pays, start=1):
            bill = by_id.get(p["bill_id"])
            invoice_no = (bill.invoice_number if bill else None) or p["bill_id"]
            issued = (bill.issue_date if bill else None) or date.fromisoformat(day)
            rows.append(
                RemittancePayment(
                    payment_reference=f"{advice_id}-{i}",
                    debtor_account_number=debtor,
                    creditor_iban=p.get("iban") or "",
                    creditor_name=p["supplier"],
                    amount_cents=p["amount_cents"],
                    supplier_name=p["supplier"],
                    supplier_vat=bill.supplier_vat if bill else None,
                    supplier_tin=bill.supplier_tin if bill else None,
                    supplier_reg_no=bill.supplier_reg_no if bill else None,
                    supplier_email=bill.supplier_email if bill else None,
                    invoices=[
                        RemittanceInvoice(
                            buyer_reference=p["bill_id"],
                            supplier_invoice_number=invoice_no,
                            amount_cents=p["amount_cents"],
                            issue_date=issued,
                        )
                    ],
                )
            )
        out.append(
            RemittanceAdvice(
                remittance_advice_id=advice_id,
                created_at=datetime.now(UTC),
                execution_date=date.fromisoformat(day),
                payments=rows,
            )
        )
    return out


async def reflect(
    jinius: JiniusClient,
    payload: dict[str, Any],
    bills: list[Bill],
    batch_id: str,
    debtor_account: str = "",
) -> dict[str, Any]:
    """After the BoC batch: validate it as a remittance file and mark Jinius invoices paid."""
    files = []
    for advice in advices(payload, bills, debtor_account, batch_id):
        row: dict[str, Any] = {
            "remittance_advice_id": advice.remittance_advice_id,
            "execution_date": advice.execution_date.isoformat(),
            "payments": len(advice.payments),
            "total_cents": advice.total_cents,
        }
        try:
            check = await jinius.validate_remittance(advice)
            row.update(status=check.status, errors=check.errors[:20])
        except JiniusUnavailable as e:
            row.update(status="not_validated", error=str(e)[:300])
        files.append(row)
    by_id = {b.bill_id: b for b in bills}
    marked = []
    for p in payload["payments"]:
        bill = by_id.get(p["bill_id"])
        if bill is None or bill.source != "jinius":
            continue
        try:
            marked.append(
                await jinius.mark_bill_paid(
                    bill,
                    date.fromisoformat(p["execution_date"]),
                    reference=batch_id,
                    comment="Paid by Bank of Cyprus B2B mass payment (Pyxis)",
                )
            )
        except (JiniusUnavailable, KeyError) as e:
            marked.append({"invoice_id": bill.bill_id, "status": "failed", "error": str(e)[:300]})
    return {"mode": "advice", "files": files, "marked_paid": marked}


async def pay(
    jinius: JiniusClient, payload: dict[str, Any], bills: list[Bill], debtor_account: str = ""
) -> dict[str, Any]:
    """Jinius pays the batch (instead of the BoC mass payment)."""
    subs = []
    for advice in advices(payload, bills, debtor_account):
        sub = await jinius.submit_remittance(advice)
        subs.append(
            {
                "remittance_advice_id": advice.remittance_advice_id,
                "processing_id": sub.processing_id,
                "status": sub.status,
                "payments_status": sub.payments_status,
                "already_submitted": sub.already_submitted,
                "errors": sub.errors[:20],
                "total_cents": advice.total_cents,
            }
        )
    return {"mode": "pay", "remittances": subs}

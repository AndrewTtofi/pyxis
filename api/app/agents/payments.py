"""Payments agent: times supplier payments so the account never goes negative, and pays them
as one Bank of Cyprus B2B bulk payment run (signed and submitted live in the sandbox).

With a real Jinius connection the batch is also reflected on Jinius (JINIUS_REMITTANCE_MODE,
integrations/jinius/remittance.py): validated as a remittance advice file and the Jinius supplier
invoices marked paid, or (mode "pay") paid by a Jinius remittance instead of the BoC batch."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app import metrics
from app.agents.base import AdjustmentSpec, Agent, Context, Draft
from app.agents.text import day, eur
from app.forecast import service
from app.integrations.bank.base import PaymentRequest, PaymentStatus
from app.integrations.jinius import remittance
from app.integrations.jinius.base import JiniusUnavailable

BATCH_WINDOW_DAYS = 14
MAX_SHIFT_DAYS = 5  # stay well inside supplier terms


class PaymentsAgent(Agent):
    name = "payments"

    def propose(self, ctx: Context) -> list[Draft]:
        drafts = []
        reschedule = self._reschedule(ctx)
        if reschedule:
            drafts.append(reschedule)
        batch = self._batch(ctx)
        if batch:
            drafts.append(batch)
        return drafts

    # --- Move a payment that lands in the gap -------------------------------------------
    def _reschedule(self, ctx: Context) -> Draft | None:
        f = ctx.forecast
        if f.gap_cents == 0 or f.first_negative_date is None:
            return None
        window_start = f.first_negative_date - timedelta(days=7)
        best: tuple[int, int, object] | None = None  # (improvement, shift, bill)
        for bill in ctx.inputs.bills:
            current = ctx.adjustments.bill_dates.get(bill.bill_id, bill.due_date)
            if (
                bill.bill_id in ctx.adjustments.bill_dates
                or bill.bill_id in ctx.adjustments.paid_bills
                or not (window_start <= current <= f.lowest_date + timedelta(days=3))
            ):
                continue
            room = min((bill.latest_date - current).days, MAX_SHIFT_DAYS)
            for shift in range(1, room + 1):
                adj = service.copy_adjustments(ctx.adjustments)
                adj.bill_dates[bill.bill_id] = current + timedelta(days=shift)
                gain = service.run(ctx.inputs, adj).lowest_balance_cents - f.lowest_balance_cents
                if gain > 0 and (best is None or gain > best[0]):
                    best = (gain, shift, bill)
        if not best:
            return None
        _, shift, bill = best
        old = ctx.adjustments.bill_dates.get(bill.bill_id, bill.due_date)
        new = old + timedelta(days=shift)
        return Draft(
            agent=self.name,
            kind="payments.reschedule",
            dedupe_key=f"payments:reschedule:{bill.bill_id}",
            title=f"Pay {bill.supplier_name} on {day(new)} instead of {day(old)}",
            title_el=f"Πληρωμή {bill.supplier_name} στις {day(new, 'el')} αντί για {day(old, 'el')}",
            rationale=(
                f"The {eur(bill.amount_cents)} bill ({bill.description.lower()}) lands right after "
                f"the VAT payment. Paying it {shift} days later is still within the supplier's terms "
                f"(latest {day(bill.latest_date)}) and lets a few more days of sales come in first."
            ),
            rationale_el=(
                f"Ο λογαριασμός των {eur(bill.amount_cents, 'el')} πέφτει αμέσως μετά την πληρωμή "
                f"του ΦΠΑ. Αν πληρωθεί {shift} μέρες αργότερα, παραμένει εντός των όρων του "
                f"προμηθευτή (έως {day(bill.latest_date, 'el')}) και προλαβαίνουν να μπουν "
                f"μερικές μέρες πωλήσεων."
            ),
            payload={
                "bill_id": bill.bill_id,
                "supplier": bill.supplier_name,
                "amount_cents": bill.amount_cents,
                "from_date": old.isoformat(),
                "to_date": new.isoformat(),
                "latest_date": bill.latest_date.isoformat(),
                "shift_days": shift,
            },
            adjustments=[AdjustmentSpec("bill_date", bill.bill_id, new, 0, bill.supplier_name)],
        )

    # --- Pay upcoming bills as one B2B bulk run --------------------------------------
    def _batch(self, ctx: Context) -> Draft | None:
        today = ctx.inputs.today
        horizon = today + timedelta(days=BATCH_WINDOW_DAYS)
        due = [
            b
            for b in ctx.inputs.bills
            if today <= ctx.adjustments.bill_dates.get(b.bill_id, b.due_date) <= horizon
            and b.bill_id not in ctx.adjustments.paid_bills
            and b.supplier_iban  # Jinius documents carry no IBAN: those can't go in a BoC batch
        ]
        if not due:
            return None
        due.sort(key=lambda b: b.due_date)
        total = sum(b.amount_cents for b in due)
        ids = ",".join(b.bill_id for b in due)
        # Lowest balance during the batch window, to show it is safe.
        window = [p for p in ctx.forecast.points if date.fromisoformat(p["date"]) <= horizon]
        low = min((p["balance_cents"] for p in window), default=ctx.forecast.opening_balance_cents)
        n = len(due)
        return Draft(
            agent=self.name,
            kind="payments.batch",
            dedupe_key=f"payments:batch:{ids}",
            title=f"Pay {n} supplier bills ({eur(total)}) in one Bank of Cyprus batch",
            title_el=f"Πληρωμή {n} λογαριασμών προμηθευτών ({eur(total, 'el')}) σε μία δέσμη",
            rationale=(
                f"Each payment goes out on its due date between {day(due[0].due_date)} and "
                f"{day(due[-1].due_date)}. Your balance stays above {eur(low)} throughout, so "
                f"nothing bounces and no supplier is paid late."
            ),
            rationale_el=(
                f"Κάθε πληρωμή γίνεται στην ημερομηνία λήξης της, από {day(due[0].due_date, 'el')} "
                f"έως {day(due[-1].due_date, 'el')}. Το υπόλοιπό σας μένει πάνω από "
                f"{eur(low, 'el')}, οπότε καμία πληρωμή δεν αποτυγχάνει και κανένας "
                f"προμηθευτής δεν πληρώνεται καθυστερημένα."
            ),
            # Each bill is marked paid once the batch is submitted, so it can never be paid twice.
            adjustments=[
                AdjustmentSpec("bill_paid", b.bill_id, b.due_date, 0, b.supplier_name) for b in due
            ],
            payload={
                "debtor_account_id": ctx.inputs.account.account_id,
                "total_cents": total,
                "payments": [
                    {
                        "bill_id": b.bill_id,
                        "supplier": b.supplier_name,
                        "iban": b.supplier_iban,
                        "bic": b.supplier_bic,
                        "amount_cents": b.amount_cents,
                        "execution_date": b.due_date.isoformat(),
                        "reference": f"{b.bill_id} {b.description}"[:35],
                    }
                    for b in due
                ],
            },
        )

    def _jinius_mode(self, ctx: Context) -> str:
        s = ctx.settings
        return s.jinius_remittance_mode if s.jinius_configured and not s.mock_mode else "off"

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        if kind != "payments.batch":
            return {"scheduled_for": payload.get("to_date")}
        mode = self._jinius_mode(ctx)
        if mode == "pay":
            return await self._pay_by_jinius(ctx, payload)
        payments = [
            PaymentRequest(
                debtor_account_id=payload["debtor_account_id"],
                creditor_name=p["supplier"],
                creditor_account_id=p["iban"],
                creditor_bank_id=p.get("bic"),
                amount_cents=p["amount_cents"],
                reference=p["reference"],
                execution_date=date.fromisoformat(p["execution_date"]),
                end_to_end_id=p["bill_id"],
            )
            for p in payload["payments"]
        ]
        result = await metrics.track_payment(
            "mass_payment",
            ctx.bank.submit_bulk_payment(payments, subscription_id=ctx.subscription_id),
        )
        if result.status == PaymentStatus.REJECTED:
            # Every payment in the batch failed the bank's validation: nothing will be paid,
            # so the bills must not be marked paid in the plan.
            raise BankRejectedBatch(result.batch_id)
        out = {
            "batch_id": result.batch_id,
            "bank_status": result.status,
            "bank_reference": result.bank_reference,
            "raw_status": result.raw_status,
            "payment_count": result.payment_count,
            "total_cents": result.total_cents,
        }
        if result.payment_ids:  # live BoC: one bank payment id per bill
            out["bank_payment_ids"] = result.payment_ids
        if result.valid_count is not None:
            out["valid_count"] = result.valid_count
            out["invalid_count"] = result.invalid_count
        if mode == "advice":
            # The money already went out through BoC: a Jinius failure is recorded, never raised.
            out["jinius"] = await remittance.reflect(
                ctx.jinius,
                payload,
                ctx.inputs.bills,
                batch_id=result.batch_id,
                debtor_account=ctx.settings.jinius_debtor_account,
            )
        return out

    async def _pay_by_jinius(self, ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
        """JINIUS_REMITTANCE_MODE=pay: one Jinius remittance per execution date, no BoC batch."""
        try:
            res = await remittance.pay(
                ctx.jinius, payload, ctx.inputs.bills, ctx.settings.jinius_debtor_account
            )
        except JiniusUnavailable as e:
            raise JiniusRemittanceFailed(str(e)) from e
        subs = res["remittances"]
        if subs and all(s["status"] in ("Failed", "ValidationFailed") for s in subs):
            raise JiniusRemittanceFailed(f"Jinius rejected remittance {subs[0]['processing_id']}")
        return {
            "channel": "jinius_remittance",
            "batch_id": ",".join(s["remittance_advice_id"] for s in subs),
            "bank_status": PaymentStatus.PENDING,  # a 1bank signatory approves the payments
            "payment_count": len(payload["payments"]),
            "total_cents": payload["total_cents"],
            "jinius": res,
        }


class JiniusRemittanceFailed(RuntimeError):
    """Jinius could not take the supplier batch (JINIUS_REMITTANCE_MODE=pay): nothing was paid."""


class BankRejectedBatch(RuntimeError):
    def __init__(self, batch_id: str) -> None:
        super().__init__(f"Bank of Cyprus rejected every payment in batch {batch_id}")

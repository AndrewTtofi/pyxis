"""Proposals that live outside the dashboard plan (`/agents/run`), docs/ideas.md B2, B4, B5, J1.

They are worked out on request (Invoices and bills page, the assistant) and, like every agent
action, only run after the owner taps them: the tap creates the proposal and approves it in one
step (`orchestrator.create_and_approve`), so it is audited as proposed by the agent, approved by
the owner and executed. None of them is part of `/agents/run`, so the demo plan, its numbers and
"Approve all" are unchanged; their effect on the forecast is recorded only once approved.

- J1 (Collections): a slow public-sector customer's invoice goes through Jinius e-invoicing,
  because government bodies prioritise Jinius e-invoices for payment within 20 days.
- B2 (Payments): an upcoming electricity or water bill is paid through Bank of Cyprus on its due
  date (a B2B mass-payment row with the biller's code and the bill number).
- B4 (Payments): the next payroll (monthly or the 13th salary) as one BoC payroll payment.
- B5 (Payments): a customer is late, so the supplier batch waiting in 1bank is cancelled and
  proposed again a week later.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sqlalchemy import select, update

from app import metrics
from app.agents.base import AdjustmentSpec, Context, Draft
from app.agents.text import day, eur
from app.forecast.engine import customer_delays, receivable_events, working_day
from app.integrations.bank.base import (
    GroupPaymentLine,
    GroupPaymentRequest,
    PaymentRequest,
    PaymentStatus,
)
from app.integrations.jinius.base import Invoice, InvoiceStatus, JiniusUnavailable
from app.models import PlanAdjustment, Proposal

EINVOICE_DAYS = 20  # government bodies prioritise Jinius e-invoices for payment within 20 days
PAYROLL_WINDOW = 31
UTILITY_WINDOW = 30
HOLD_DAYS = 7
OPEN = ("proposed", "approved", "executed")
PUBLIC_WORDS = ("school", "primary", "municipal", "ministry", "government", "δήμος", "υπουργ")

# Demo staff of Maria's Bakery (6 employees); shares of the monthly payroll, in cents of 8,600.
EMPLOYEES = [
    ("Eleni Georgiou", "CY17002001280000001234500001", 180_000),
    ("Andreas Christou", "CY17002001280000001234500002", 160_000),
    ("Sofia Ioannou", "CY17002001280000001234500003", 140_000),
    ("Marios Kyriakou", "CY17002001280000001234500004", 140_000),
    ("Katerina Nicolaou", "CY17002001280000001234500005", 125_000),
    ("Giorgos Petrou", "CY17002001280000001234500006", 115_000),
]
# Business utilities seen in the forecast -> the BoC biller (codes from the live sandbox list)
# and the business's bill/account number with that biller (demo values).
BUSINESS_UTILITIES = [
    ("electricity", "19", "Electricity Authority", "Ηλεκτρικό ρεύμα (ΑΗΚ)", "7012345678"),
    ("water", "17", "Nicosia Water Board", "Νερό (Συμβούλιο Υδατοπρομήθειας)", "4401234567"),
]


def is_public(inv: Invoice) -> bool:
    if inv.customer_type:
        return inv.customer_type == "public"
    name = inv.customer_name.lower()
    return any(w in name for w in PUBLIC_WORDS)


def _existing(ctx: Context) -> dict[str, Proposal]:
    return {p.dedupe_key: p for p in ctx.db.scalars(select(Proposal)).all()}


# --- J1: send a slow public customer's invoice through Jinius e-invoicing -------------------
def einvoice_drafts(ctx: Context) -> list[Draft]:
    today = ctx.inputs.today
    delays = customer_delays(ctx.inputs.invoices)
    events, _ = receivable_events(
        ctx.inputs.invoices, today, today + timedelta(days=3650), ctx.adjustments
    )
    expected = {e.source.removeprefix("invoice:"): e.date for e in events}
    target = working_day(today + timedelta(days=EINVOICE_DAYS))
    existing = _existing(ctx)
    drafts = []
    for inv in ctx.inputs.invoices:
        if inv.status not in (InvoiceStatus.OPEN, InvoiceStatus.OVERDUE) or not is_public(inv):
            continue
        usual = delays.get(inv.customer_id or "", 0)
        overdue = inv.status == InvoiceStatus.OVERDUE
        if usual <= 0 and not overdue:
            continue  # pays on time: nothing to gain
        current = expected.get(inv.invoice_id)  # None = at risk (overdue, not chased)
        if current is not None and current <= target:
            continue
        key = f"collections:einvoice:{inv.invoice_id}"
        if key in existing and existing[key].status in OPEN + ("rejected",):
            continue
        sooner = (current - target).days if current else None
        when_en = f"around {day(current)}" if current else "at risk"
        when_el = f"γύρω στις {day(current, 'el')}" if current else "επισφαλές"
        drafts.append(
            Draft(
                agent="collections",
                kind="collections.einvoice",
                dedupe_key=key,
                title=(
                    f"Send {inv.customer_name}'s invoice {inv.number} ({eur(inv.amount_cents)}) "
                    f"through Jinius e-invoicing"
                ),
                title_el=(
                    f"Αποστολή του τιμολογίου {inv.number} ({eur(inv.amount_cents, 'el')}) στο "
                    f"{inv.customer_name} μέσω ηλεκτρονικής τιμολόγησης Jinius"
                ),
                rationale=(
                    f"{inv.customer_name} is a public body and usually pays {usual} days late, so "
                    f"the forecast expects this invoice {when_en}. Public bodies pay Jinius "
                    f"e-invoices within {EINVOICE_DAYS} days: the money should arrive by "
                    f"{day(target)}" + (f", {sooner} days sooner." if sooner else ".")
                ),
                rationale_el=(
                    f"Το {inv.customer_name} είναι δημόσιος φορέας και συνήθως πληρώνει με "
                    f"{usual} μέρες καθυστέρηση, οπότε η πρόβλεψη περιμένει το τιμολόγιο "
                    f"{when_el}. Οι δημόσιοι φορείς εξοφλούν τα ηλεκτρονικά τιμολόγια Jinius "
                    f"μέσα σε {EINVOICE_DAYS} μέρες: τα χρήματα αναμένονται έως "
                    f"{day(target, 'el')}" + (f", {sooner} μέρες νωρίτερα." if sooner else ".")
                ),
                payload={
                    "invoice_id": inv.invoice_id,
                    "invoice_number": inv.number,
                    "customer": inv.customer_name,
                    "customer_type": "public",
                    "amount_cents": inv.amount_cents,
                    "usual_delay_days": usual,
                    "expected_date": current.isoformat() if current else None,
                    "einvoice_date": target.isoformat(),
                    "days_sooner": sooner,
                },
                adjustments=[
                    AdjustmentSpec(
                        "collection",
                        inv.invoice_id,
                        target,
                        inv.amount_cents,
                        f"{inv.customer_name}, invoice {inv.number} (Jinius e-invoice)",
                    )
                ],
            )
        )
    return drafts


async def execute_einvoice(ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
    out = {
        "channel": "jinius_einvoice",
        "delivery": "queued" if ctx.settings.demo_story else "pending_jinius_api",
        "invoice_id": payload["invoice_id"],
        "expected_by": payload["einvoice_date"],
    }
    s = ctx.settings
    if s.mock_mode or not s.jinius_configured:
        return out
    # Real Jinius: an invoice read from Jinius is already a Jinius e-invoice, so we confirm its
    # state there. Creating one (POST /v3/invoices) needs line items and a recipient registered on
    # Jinius, which Pyxis's invoices don't carry (docs/jinius-api-reference.md, J1).
    try:
        st = await ctx.jinius.einvoice_status(payload["invoice_id"])
    except (JiniusUnavailable, KeyError):
        return out
    if st.get("jinius_status"):
        out.update(delivery="on_jinius", jinius_status=st["jinius_status"])
    return out


# --- B4: payroll as one group payment -----------------------------------------------------
def _split(total: int) -> list[tuple[str, str, int]]:
    base = sum(c for _, _, c in EMPLOYEES)
    rows = [(n, iban, round(c * total / base)) for n, iban, c in EMPLOYEES]
    diff = total - sum(c for _, _, c in rows)
    n, iban, c = rows[0]
    rows[0] = (n, iban, c + diff)
    return rows


def payroll_drafts(ctx: Context) -> list[Draft]:
    if not ctx.settings.demo_story:
        return []  # the staff list comes from the demo; real payroll data is a later step
    from app.staff.service import hires, payroll_switches  # salary accounts; new hires (funding)

    today = ctx.inputs.today
    existing = _existing(ctx)
    switched = payroll_switches(ctx.db)
    new_staff = hires(ctx.db)
    drafts = []
    for e in ctx.forecast.events:
        if e.category not in ("payroll", "payroll_13th") or e.amount_cents >= 0:
            continue
        if not today <= e.date <= today + timedelta(days=PAYROLL_WINDOW):
            continue
        key = f"payments:payroll:{e.date.isoformat()}:{e.category}"
        if key in existing and existing[key].status in OPEN + ("rejected",):
            continue
        total = -e.amount_cents
        thirteenth = e.category == "payroll_13th"
        # Staff hired through Pyxis (app/funding guided plan) join the monthly payroll from their start.
        joining = [h for h in new_staff if not thirteenth and h["start"] <= e.date.isoformat()]
        team = _split(total)
        hire_lines = [(h["name"], h["iban"], int(h["salary_cents"])) for h in joining]
        total += sum(c for _, _, c in hire_lines)
        people = len(EMPLOYEES) + len(hire_lines)
        what = "13th salary" if thirteenth else "salaries"
        what_el = "13ο μισθό" if thirteenth else "μισθούς"
        drafts.append(
            Draft(
                agent="payments",
                kind="payments.payroll",
                dedupe_key=key,
                title=(
                    f"Pay the {what} ({eur(total)}, {people} people) on {day(e.date)} "
                    f"as one Bank of Cyprus payroll payment"
                ),
                title_el=(
                    f"Πληρωμή μισθοδοσίας ({what_el}, {eur(total, 'el')}, {people} "
                    f"άτομα) στις {day(e.date, 'el')} με μία πληρωμή Τράπεζας Κύπρου"
                ),
                rationale=(
                    f"The forecast already counts this payroll on {day(e.date)}. Sent as one "
                    f"payroll payment, it shows as a single debit on your statement and each "
                    f"person is paid on the day, with the funds checked first."
                ),
                rationale_el=(
                    f"Η πρόβλεψη ήδη υπολογίζει αυτή τη μισθοδοσία στις {day(e.date, 'el')}. Ως "
                    f"μία πληρωμή μισθοδοσίας εμφανίζεται ως μία χρέωση στην κατάστασή σας και "
                    f"κάθε εργαζόμενος πληρώνεται την ίδια μέρα, αφού ελεγχθεί η κάλυψη."
                ),
                payload={
                    "debtor_account_id": ctx.inputs.account.account_id,
                    "execution_date": e.date.isoformat(),
                    "total_cents": total,
                    "kind": "13th" if thirteenth else "monthly",
                    "lines": [
                        {
                            "name": n,
                            "iban": switched.get(n, iban),
                            "amount_cents": c,
                            **({"new_boc_account": True} if n in switched else {}),
                        }
                        for n, iban, c in team + hire_lines
                    ],  # fmt: skip
                },
            )
        )
    return drafts


async def execute_payroll(ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
    label = "13th salary" if payload.get("kind") == "13th" else "Salary"
    when = date.fromisoformat(payload["execution_date"])
    result = await metrics.track_payment(
        "payroll",
        ctx.bank.submit_group_payment(
            GroupPaymentRequest(
                debtor_account_id=payload["debtor_account_id"],
                kind="PAYROLL",
                execution_date=when,
                company_id="CY10000000X",
                company_name="Maria's Bakery",
                reference=f"PAYROLL-{when:%Y%m%d}",
                lines=[
                    GroupPaymentLine(
                        name=x["name"],
                        iban=x["iban"],
                        amount_cents=x["amount_cents"],
                        description=f"{label} {when:%m/%Y}",
                    )
                    for x in payload["lines"]
                ],
            ),
            ctx.subscription_id,
        ),
    )
    if result.status == PaymentStatus.REJECTED:
        raise RuntimeError("Bank of Cyprus rejected the payroll payment")
    return {
        "bank_payment_id": result.payment_id,
        "bank_status": result.status,
        "raw_status": result.raw_status,
        "bank_reference": result.bank_reference,
        "payment_count": result.count,
        "total_cents": result.total_cents,
    }


# --- B2: business utility bills -------------------------------------------------------------
def utility_bills(ctx: Context) -> list[dict[str, Any]]:
    """Upcoming electricity and water bills (the forecast's recurring events) with their biller,
    and whether Pyxis already paid them."""
    if not ctx.settings.demo_story:
        return []
    today = ctx.inputs.today
    paid = {
        p.payload.get("bill_id"): p
        for p in ctx.db.scalars(select(Proposal).where(Proposal.kind == "payments.utility"))
        if p.status in OPEN
    }
    out = []
    for e in ctx.forecast.events:
        if e.category != "utilities" or not today <= e.date <= today + timedelta(
            days=UTILITY_WINDOW
        ):
            continue
        label = e.label.lower()
        match = next(
            (u for u in BUSINESS_UTILITIES if u[0] in label or (u[0] == "electricity" and "eac" in label)),
            None,
        )  # fmt: skip
        if match is None:
            continue
        _, code, biller, label_el, number = match
        bill_id = f"util-{code}-{e.date.isoformat()}"
        prop = paid.get(bill_id)
        out.append(
            {
                "bill_id": bill_id,
                "label": e.label,
                "label_el": label_el,
                "biller_code": code,
                "biller_name": biller,
                "bill_number": number,
                "amount_cents": -e.amount_cents,
                "due_date": e.date.isoformat(),
                "status": "paid" if prop and prop.status == "executed" else "due",
                "proposal_id": prop.id if prop else None,
                "bank_status": (prop.result or {}).get("raw_status") if prop else None,
            }
        )
    return out


def utility_draft(ctx: Context, bill: dict[str, Any]) -> Draft:
    due = date.fromisoformat(bill["due_date"])
    amount = bill["amount_cents"]
    return Draft(
        agent="payments",
        kind="payments.utility",
        dedupe_key=f"payments:utility:{bill['bill_id']}",
        title=f"Pay {bill['biller_name']} ({eur(amount)}) on {day(due)} with Bank of Cyprus",
        title_el=f"Πληρωμή {bill['label_el']} ({eur(amount, 'el')}) στις {day(due, 'el')} μέσω Τράπεζας Κύπρου",
        rationale=(
            f"Bill {bill['bill_number']} is paid on its due date through Bank of Cyprus bill "
            f"payments, so nothing changes in the forecast and nothing is paid late."
        ),
        rationale_el=(
            f"Ο λογαριασμός {bill['bill_number']} πληρώνεται την ημέρα λήξης μέσω των πληρωμών "
            f"λογαριασμών της Τράπεζας Κύπρου, οπότε η πρόβλεψη δεν αλλάζει και τίποτα δεν "
            f"πληρώνεται καθυστερημένα."
        ),
        payload={
            "bill_id": bill["bill_id"],
            "debtor_account_id": ctx.inputs.account.account_id,
            "biller_code": bill["biller_code"],
            "biller_name": bill["biller_name"],
            "bill_number": bill["bill_number"],
            "amount_cents": amount,
            "execution_date": bill["due_date"],
        },
    )


async def execute_utility(ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
    when = date.fromisoformat(payload["execution_date"])
    result = await metrics.track_payment(
        "bill",
        ctx.bank.pay_utility_bill(
            PaymentRequest(
                debtor_account_id=payload["debtor_account_id"],
                creditor_name=payload["biller_name"],
                creditor_account_id=payload["bill_number"],
                company_code=payload["biller_code"],
                amount_cents=payload["amount_cents"],
                reference=f"Bill {payload['bill_number']}",
                execution_date=when,
                end_to_end_id=payload["bill_id"][:35],
            ),
            ctx.subscription_id,
        ),
    )
    if result.status == PaymentStatus.REJECTED:
        raise RuntimeError("Bank of Cyprus rejected the bill payment")
    out = {
        "batch_id": result.batch_id,
        "bank_status": result.status,
        "raw_status": result.raw_status,
        "bank_reference": result.bank_reference,
        "total_cents": result.total_cents,
    }
    if result.payment_ids:
        out["bank_payment_ids"] = result.payment_ids
    return out


# --- B5: a customer is late -> hold the supplier batch -------------------------------------
def _held(p: Proposal) -> bool:
    return bool((p.result or {}).get("cancelled"))


def hold_drafts(ctx: Context) -> list[Draft]:
    today = ctx.inputs.today
    late = sorted(
        (i for i in ctx.inputs.invoices if i.status == InvoiceStatus.OVERDUE),
        key=lambda i: -i.amount_cents,
    )
    if not late:
        return []
    existing = _existing(ctx)
    drafts = []
    batches = ctx.db.scalars(
        select(Proposal).where(Proposal.kind == "payments.batch", Proposal.status == "executed")
    ).all()
    for b in batches:
        result = b.result or {}
        if _held(b) or str(result.get("raw_status", "")).upper() in ("CPLT", "COMPLETED"):
            continue
        future = [
            x
            for x in b.payload.get("payments", [])
            if date.fromisoformat(x["execution_date"]) > today
        ]
        if not future:
            continue
        key = f"payments:hold:{b.id}"
        if key in existing and existing[key].status in OPEN + ("rejected",):
            continue
        cust = late[0]
        days_late = (today - cust.due_date).days
        total = sum(x["amount_cents"] for x in b.payload["payments"])
        new_dates = [
            (date.fromisoformat(x["execution_date"]) + timedelta(days=HOLD_DAYS)).isoformat()
            for x in b.payload["payments"]
        ]
        drafts.append(
            Draft(
                agent="payments",
                kind="payments.hold_batch",
                dedupe_key=key,
                title=(
                    f"Hold the supplier batch ({eur(total)}): {cust.customer_name} is "
                    f"{days_late} days late"
                ),
                title_el=(
                    f"Αναστολή της δέσμης προμηθευτών ({eur(total, 'el')}): το "
                    f"{cust.customer_name} καθυστερεί {days_late} μέρες"
                ),
                rationale=(
                    f"{cust.customer_name} still owes {eur(cust.amount_cents)}. Pyxis cancels the "
                    f"batch waiting in 1bank (it hasn't been paid yet) and proposes it again "
                    f"{HOLD_DAYS} days later, so the cash stays with you until the customer pays. "
                    f"Check the new dates with your suppliers."
                ),
                rationale_el=(
                    f"Το {cust.customer_name} χρωστά ακόμα {eur(cust.amount_cents, 'el')}. Η Pyxis "
                    f"ακυρώνει τη δέσμη που περιμένει στο 1bank (δεν έχει πληρωθεί ακόμα) και την "
                    f"προτείνει ξανά {HOLD_DAYS} μέρες αργότερα, ώστε τα μετρητά να μείνουν σε "
                    f"εσάς μέχρι να πληρώσει ο πελάτης. Επιβεβαιώστε τις νέες ημερομηνίες με τους "
                    f"προμηθευτές σας."
                ),
                payload={
                    "batch_proposal_id": b.id,
                    "batch_id": result.get("batch_id"),
                    "bank_payment_ids": result.get("bank_payment_ids", []),
                    "total_cents": total,
                    "late_customer": cust.customer_name,
                    "late_invoice_id": cust.invoice_id,
                    "days_late": days_late,
                    "new_dates": new_dates,
                },
            )
        )
    return drafts


async def execute_hold(ctx: Context, payload: dict[str, Any]) -> dict[str, Any]:
    db = ctx.db
    batch = db.get(Proposal, payload["batch_proposal_id"])
    if batch is None or _held(batch):
        raise RuntimeError("The batch is no longer pending")
    cancelled = await ctx.bank.cancel_bulk_payment(
        ctx.subscription_id, payload.get("batch_id") or "", payload.get("bank_payment_ids") or []
    )
    # The bills are no longer in a batch: drop the batch's "paid" marks from the plan.
    db.execute(
        update(PlanAdjustment)
        .where(PlanAdjustment.proposal_id == batch.id, PlanAdjustment.kind == "bill_paid")
        .values(active=False)
    )
    batch.result = {**(batch.result or {}), "cancelled": True, "cancelled_ids": cancelled}
    # Propose the same bills again, HOLD_DAYS later (the owner approves it on the Agents page).
    rows = []
    for x, new in zip(batch.payload["payments"], payload["new_dates"], strict=False):
        rows.append({**x, "execution_date": new})
    first, last = min(payload["new_dates"]), max(payload["new_dates"])
    total = payload["total_cents"]
    n = len(rows)
    again = Proposal(
        agent="payments",
        kind="payments.batch",
        status="proposed",
        title=f"Pay {n} supplier bills ({eur(total)}) a week later, from {day(date.fromisoformat(first))}",
        title_el=(
            f"Πληρωμή {n} λογαριασμών προμηθευτών ({eur(total, 'el')}) μία εβδομάδα αργότερα, "
            f"από {day(date.fromisoformat(first), 'el')}"
        ),
        rationale=(
            f"The batch you held, between {day(date.fromisoformat(first))} and "
            f"{day(date.fromisoformat(last))}. Approve it once {payload['late_customer']} pays."
        ),
        rationale_el=(
            f"Η δέσμη που ανεστάλη, από {day(date.fromisoformat(first), 'el')} έως "
            f"{day(date.fromisoformat(last), 'el')}. Εγκρίνετέ την όταν πληρώσει το "
            f"{payload['late_customer']}."
        ),
        impact_cents=0,
        payload={
            **{k: v for k, v in batch.payload.items() if k != "_adjustments"},
            "payments": rows,
            "held_from": batch.id,
            "_adjustments": [
                a
                for x in rows
                for a in (
                    {
                        "kind": "bill_date",
                        "ref_id": x["bill_id"],
                        "on_date": x["execution_date"],
                        "amount_cents": 0,
                        "label": x["supplier"],
                    },
                    {
                        "kind": "bill_paid",
                        "ref_id": x["bill_id"],
                        "on_date": x["execution_date"],
                        "amount_cents": 0,
                        "label": x["supplier"],
                    },
                )
            ],
        },
        dedupe_key=f"payments:batch:held:{batch.id}",
    )
    db.add(again)
    db.flush()
    metrics.proposal_event("payments", "created")
    return {
        "cancelled_batch_id": payload.get("batch_id"),
        "cancelled_payment_ids": cancelled,
        "reproposed_id": again.id,
        "new_dates": payload["new_dates"],
    }


async def execute(ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    """Kinds owned by this module; None for any other kind."""
    handlers = {
        "collections.einvoice": execute_einvoice,
        "payments.payroll": execute_payroll,
        "payments.utility": execute_utility,
        "payments.hold_batch": execute_hold,
    }
    handler = handlers.get(kind)
    return await handler(ctx, payload) if handler else None


def money_out(p: Proposal) -> list[tuple[int, date]]:
    """(amount, date) of every payment a proposal sends, for the B3 funds check."""
    pl = p.payload or {}
    if p.kind == "payments.batch":
        return [
            (x["amount_cents"], date.fromisoformat(x["execution_date"]))
            for x in pl.get("payments", [])
        ]
    if p.kind in ("payments.payroll", "payments.utility"):
        amount = pl.get("total_cents", pl.get("amount_cents", 0))
        return [(amount, date.fromisoformat(pl["execution_date"]))]
    return []

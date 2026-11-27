"""Alerts centre: what needs the owner's attention, computed fresh from the forecast and the DB.

There is no alerts table. Every alert has a stable id (it changes only when the underlying fact
changes), so the browser can remember which ones the owner has already seen.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.text import day, eur
from app.brief import BILL_DESCRIPTIONS_EL, days_text, long_day, vat_period
from app.config import get_settings
from app.db import get_db
from app.forecast import service
from app.forecast.engine import Adjustments, Forecast
from app.integrations.bank.base import BankClient, ConsentStatus
from app.integrations.bank.boc_sandbox import BankApiError
from app.integrations.factory import get_bank_client, get_jinius_client
from app.integrations.jcc import service as jcc_service
from app.integrations.jinius.base import InvoiceStatus, JiniusClient
from app.models import BankConnection, BusinessProfile, Proposal
from app.opportunities import service as opportunities
from app.routers.bank import _bank_error, latest_connection
from app.routers.forecast import first_below

router = APIRouter(tags=["alerts"])

Severity = Literal["critical", "warning", "info"]
SEVERITY_ORDER: dict[str, int] = {"critical": 0, "warning": 1, "info": 2}

CONSENT_VALID_DAYS = 180  # same terms as the Settings page (routers/profile.py)
CONSENT_WARN_DAYS = 30
VAT_WARN_DAYS = 30
BILL_WARN_DAYS = 7


class AlertOut(BaseModel):
    id: str
    kind: str  # shortfall | buffer | overdue | vat | bill | proposals | consent
    severity: Severity
    title: str
    title_el: str
    body: str
    body_el: str
    date: date
    amount_cents: int | None = None
    href: str
    link_label: str
    link_label_el: str


class AlertsOut(BaseModel):
    today: date
    alerts: list[AlertOut]


@dataclass
class Prefs:
    buffer_cents: int = 0
    shortfall: bool = True
    overdue: bool = True


def prefs_from_db(db: Session) -> Prefs:
    row = db.scalars(select(BusinessProfile).order_by(BusinessProfile.id).limit(1)).first()
    if row is None:
        return Prefs()
    return Prefs(
        buffer_cents=max(0, int(row.cash_buffer_cents or 0)),
        shortfall=bool(row.alert_shortfall),
        overdue=bool(row.alert_overdue),
    )


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# --- One function per source -----------------------------------------------------------
def _shortfall(fc: Forecast) -> AlertOut | None:
    neg = fc.first_negative_date
    if neg is None:
        return None
    gap, low = fc.gap_cents, fc.lowest_date
    return AlertOut(
        id=f"shortfall:{neg.isoformat()}",
        kind="shortfall",
        severity="critical",
        title=f"You'll run short of cash on {day(neg)}",
        title_el=f"Θα σας λείψουν μετρητά στις {day(neg, 'el')}",
        body=(
            f"The forecast has your account going below zero on {day(neg)}, and "
            f"{eur(gap)} short at the lowest point on {day(low)}. "
            "Your plan shows how to close the gap."
        ),
        body_el=(
            f"Σύμφωνα με την πρόβλεψη, ο λογαριασμός σας πέφτει κάτω από το μηδέν στις "
            f"{day(neg, 'el')} και το έλλειμμα φτάνει τα {eur(gap, 'el')} στις {day(low, 'el')}. "
            "Το πλάνο σας δείχνει πώς να καλύψετε το κενό."
        ),
        date=neg,
        amount_cents=gap,
        href="/cashflow#plan",
        link_label="Open your plan",
        link_label_el="Ανοίξτε το πλάνο σας",
    )


def _buffer(fc: Forecast, buffer: int, today: date) -> AlertOut | None:
    if buffer <= 0:
        return None
    below = first_below(fc.points, buffer)
    neg = fc.first_negative_date
    # Only worth its own alert when it comes before the balance goes below zero.
    if below is None or (neg is not None and below >= neg):
        return None
    if below <= today:
        title = f"Your cash is below your {eur(buffer)} safety buffer"
        title_el = f"Τα μετρητά σας είναι κάτω από το αποθεματικό ασφαλείας των {eur(buffer, 'el')}"
    else:
        title = f"Your cash drops below your {eur(buffer)} safety buffer on {day(below)}"
        title_el = (
            f"Τα μετρητά σας πέφτουν κάτω από το αποθεματικό ασφαλείας των {eur(buffer, 'el')} "
            f"στις {day(below, 'el')}"
        )
    if neg is not None:
        n = (neg - below).days
        body = (
            f"That's {days_text(n, 'en')} before your account goes below zero on {day(neg)}. "
            "Acting early gives you more options."
        )
        body_el = (
            f"Αυτό συμβαίνει {days_text(n, 'el')} πριν ο λογαριασμός σας πέσει κάτω από το μηδέν "
            f"στις {day(neg, 'el')}. Αν κινηθείτε νωρίς, έχετε περισσότερες επιλογές."
        )
    else:
        low, low_day = fc.lowest_balance_cents, fc.lowest_date
        body = (
            f"It gets down to {eur(low)} on {day(low_day)}: still above zero, but less than "
            "the cushion you asked Pyxis to keep."
        )
        body_el = (
            f"Φτάνει τα {eur(low, 'el')} στις {day(low_day, 'el')}: πάνω από το μηδέν, αλλά "
            "λιγότερα από το περιθώριο που ζητήσατε να κρατά η Pyxis."
        )
    return AlertOut(
        id=f"buffer:{buffer}:{below.isoformat()}",
        kind="buffer",
        severity="warning",
        title=title,
        title_el=title_el,
        body=body,
        body_el=body_el,
        date=below,
        amount_cents=buffer,
        href="/cashflow",
        link_label="See the forecast",
        link_label_el="Δείτε την πρόβλεψη",
    )


def _overdue(
    inputs: service.Inputs, adj: Adjustments, pending: list[Proposal], today: date
) -> list[AlertOut]:
    waiting = {p.dedupe_key for p in pending if p.kind == "collections.reminder"}
    out = []
    for inv in sorted(
        (i for i in inputs.invoices if i.status == InvoiceStatus.OVERDUE), key=lambda i: i.due_date
    ):
        late = max(1, (today - inv.due_date).days)
        expected = adj.collections.get(inv.invoice_id)
        owed = f"{eur(inv.amount_cents)} was due on {day(inv.due_date)}."
        owed_el = (
            f"{eur(inv.amount_cents, 'el')} έπρεπε να πληρωθούν στις {day(inv.due_date, 'el')}."
        )
        if expected:
            nxt = f"Reminder sent, expected around {day(expected)}."
            nxt_el = f"Στάλθηκε υπενθύμιση, αναμένεται γύρω στις {day(expected, 'el')}."
        elif f"collections:{inv.invoice_id}" in waiting:
            nxt = "A reminder is ready for your approval."
            nxt_el = "Μια υπενθύμιση περιμένει την έγκρισή σας."
        else:
            nxt = "Not chased yet."
            nxt_el = "Δεν έχει σταλεί υπενθύμιση ακόμα."
        out.append(
            AlertOut(
                id=f"overdue:{inv.invoice_id}:{'chased' if expected else 'open'}",
                kind="overdue",
                severity="info" if expected else "warning",
                title=(
                    f"{inv.customer_name} is {days_text(late, 'en')} late paying "
                    f"invoice {inv.number}"
                ),
                title_el=(
                    f"{inv.customer_name}: το τιμολόγιο {inv.number} καθυστερεί "
                    f"{days_text(late, 'el')}"
                ),
                body=f"{owed} {nxt}",
                body_el=f"{owed_el} {nxt_el}",
                date=inv.due_date,
                amount_cents=inv.amount_cents,
                href="/invoices",
                link_label="See invoices",
                link_label_el="Δείτε τα τιμολόγια",
            )
        )
    return out


def _vat(fc: Forecast, today: date) -> AlertOut | None:
    if not fc.vat:
        return None
    due = date.fromisoformat(fc.vat["due"])
    left = (due - today).days
    if not 0 <= left <= VAT_WARN_DAYS:
        return None
    period, amount = fc.vat["period"], int(fc.vat["amount_cents"])
    return AlertOut(
        id=f"vat:{period}",
        kind="vat",
        severity="warning",
        title=f"VAT for {vat_period(period, 'en')} is due on {day(due)}",
        title_el=f"Ο ΦΠΑ του {vat_period(period, 'el')} πληρώνεται έως τις {day(due, 'el')}",
        body=f"Pyxis estimates about {eur(amount)}, due in {days_text(left, 'en')}.",
        body_el=(f"Η Pyxis υπολογίζει περίπου {eur(amount, 'el')}, σε {days_text(left, 'el')}."),
        date=due,
        amount_cents=amount,
        href="/cashflow",
        link_label="See the cash flow",
        link_label_el="Δείτε τις ταμειακές ροές",
    )


def _bills(inputs: service.Inputs, adj: Adjustments, today: date) -> list[AlertOut]:
    out = []
    horizon = today + timedelta(days=BILL_WARN_DAYS)
    for b in sorted(inputs.bills, key=lambda b: adj.bill_dates.get(b.bill_id, b.due_date)):
        if b.bill_id in adj.paid_bills:
            continue  # already sent to the bank
        when = max(today, adj.bill_dates.get(b.bill_id, b.due_date))
        if when > horizon:
            continue
        desc_el = BILL_DESCRIPTIONS_EL.get(b.description.lower(), b.description)
        body = f"{eur(b.amount_cents)} for {b.description[:1].lower() + b.description[1:]}."
        body_el = f"{eur(b.amount_cents, 'el')} για {desc_el[:1].lower() + desc_el[1:]}."
        if when != b.due_date and b.bill_id in adj.bill_dates:
            body += f" Moved from {day(b.due_date)} by your plan."
            body_el += f" Μετατέθηκε από τις {day(b.due_date, 'el')} με το πλάνο σας."
        out.append(
            AlertOut(
                id=f"bill:{b.bill_id}:{when.isoformat()}",
                kind="bill",
                severity="warning",
                title=f"{b.supplier_name} bill due on {long_day(when, 'en')}",
                title_el=f"Λογαριασμός {b.supplier_name}: λήγει {long_day(when, 'el')}",
                body=body,
                body_el=body_el,
                date=when,
                amount_cents=b.amount_cents,
                href="/invoices",
                link_label="See bills",
                link_label_el="Δείτε τους λογαριασμούς",
            )
        )
    return out


def _proposals(pending: list[Proposal], today: date) -> AlertOut | None:
    if not pending:
        return None
    n = len(pending)
    top = max(pending, key=lambda p: (p.impact_cents, -p.id))
    title = "1 decision is waiting for you" if n == 1 else f"{n} decisions are waiting for you"
    title_el = (
        "1 απόφαση περιμένει την έγκρισή σας"
        if n == 1
        else f"{n} αποφάσεις περιμένουν την έγκρισή σας"
    )
    lead, lead_el = ("", "") if n == 1 else ("Including: ", "Ανάμεσά τους: ")
    return AlertOut(
        id=f"proposals:{max(p.id for p in pending)}:{n}",
        kind="proposals",
        severity="info",
        title=title,
        title_el=title_el,
        body=f"{lead}{top.title.rstrip('.')}. Nothing happens until you approve it.",
        body_el=(
            f"{lead_el}{(top.title_el or top.title).rstrip('.')}. "
            "Τίποτα δεν γίνεται χωρίς την έγκρισή σας."
        ),
        date=today,
        href="/agents",
        link_label="Review and approve",
        link_label_el="Ελέγξτε και εγκρίνετε",
    )


def _consent(conn: BankConnection, now: datetime) -> AlertOut | None:
    expires = _aware(conn.created_at) + timedelta(days=CONSENT_VALID_DAYS)
    left = (expires - now).days
    if left > CONSENT_WARN_DAYS:
        return None
    left = max(0, left)
    exp = expires.date()
    return AlertOut(
        id=f"consent:{conn.id}:{exp.isoformat()}",
        kind="consent",
        severity="warning",
        title=f"Your bank connection expires on {day(exp)}",
        title_el=f"Η σύνδεση με την τράπεζα λήγει στις {day(exp, 'el')}",
        body=(
            f"Bank permission lasts {CONSENT_VALID_DAYS} days and you have "
            f"{days_text(left, 'en')} left. Renew it so Pyxis keeps seeing your accounts."
        ),
        body_el=(
            f"Η άδεια προς την τράπεζα ισχύει {CONSENT_VALID_DAYS} μέρες και απομένουν "
            f"{days_text(left, 'el')}. Ανανεώστε την για να συνεχίσει η Pyxis να βλέπει "
            "τους λογαριασμούς σας."
        ),
        date=exp,
        href="/settings",
        link_label="Open settings",
        link_label_el="Ανοίξτε τις ρυθμίσεις",
    )


def build_alerts(
    *,
    inputs: service.Inputs,
    adj: Adjustments,
    fc: Forecast,
    prefs: Prefs,
    pending: list[Proposal],
    conn: BankConnection,
    now: datetime,
) -> list[AlertOut]:
    """Every alert for the current state, most urgent first (then soonest first)."""
    today = inputs.today
    alerts: list[AlertOut | None] = []
    if prefs.shortfall:
        alerts += [_shortfall(fc), _buffer(fc, prefs.buffer_cents, today)]
    if prefs.overdue:
        alerts += _overdue(inputs, adj, pending, today)
    alerts += [_vat(fc, today), *_bills(inputs, adj, today), _proposals(pending, today)]
    alerts.append(_consent(conn, now))
    found = [a for a in alerts if a is not None]
    return sorted(found, key=lambda a: (SEVERITY_ORDER[a.severity], a.date, a.id))


@router.get("/alerts", response_model=AlertsOut)
async def get_alerts(
    db: Annotated[Session, Depends(get_db)],
    bank: Annotated[BankClient, Depends(get_bank_client)],
    jinius: Annotated[JiniusClient, Depends(get_jinius_client)],
) -> AlertsOut:
    today = get_settings().today()
    conn = latest_connection(db)
    if conn is None or conn.status != ConsentStatus.ACTIVE:
        return AlertsOut(today=today, alerts=[])  # nothing to watch until a bank is connected
    try:
        inputs = await service.gather(conn.subscription_id, bank, jinius)
    except BankApiError as e:
        raise _bank_error(e) from e
    adj = service.adjustments_from_db(db, inputs)
    pending = list(
        db.scalars(
            select(Proposal).where(Proposal.status == "proposed").order_by(Proposal.id)
        ).all()
    )
    alerts = build_alerts(
        inputs=inputs,
        adj=adj,
        fc=service.run(inputs, adj),
        prefs=prefs_from_db(db),
        pending=pending,
        conn=conn,
        now=datetime.now(UTC),
    )
    # Card payments customers made through JCC pay links or the counter QR (last 7 days)
    paid = [AlertOut(**a) for a in jcc_service.payment_alerts(db, inputs.today)]
    # Bank of Cyprus answers to smart-loan applications, waiting for the customer (app/loans)
    from app.loans import service as loans

    loans.settle_due(db)
    paid += [AlertOut(**a) for a in loans.decision_alerts(db, inputs.today)]
    # Jinius's answers on opportunities the owner sent (app/opportunities)
    paid += [AlertOut(**a) for a in opportunities.result_alerts(db, inputs.today)]
    if paid:
        alerts = sorted(alerts + paid, key=lambda a: (SEVERITY_ORDER[a.severity], a.date, a.id))
    return AlertsOut(today=inputs.today, alerts=alerts)

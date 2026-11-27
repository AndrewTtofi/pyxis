"""Collections agent: chases overdue Jinius invoices with a polite reminder and a pay link."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.agents.base import AdjustmentSpec, Agent, Context, Draft
from app.agents.text import day, eur
from app.forecast.engine import customer_delays
from app.integrations.jinius.base import InvoiceStatus

# Customers we know prefer Greek (demo data); everyone else gets English.
GREEK_CUSTOMERS = {"CUS-CAFE", "CUS-SCHOOL"}


def pay_link(invoice_id: str, amount_cents: int) -> str:
    """Fallback when the JCC gateway could not register an order (the reminder still goes out)."""
    return f"https://pay.pyxis.example/jcc/{invoice_id}?amount={amount_cents / 100:.2f}"


def language_for(inv) -> str:
    return "el" if inv.customer_id in GREEK_CUSTOMERS else "en"


def reminder_targets(ctx: Context) -> list:
    """The overdue invoices a reminder would chase (each needs a JCC pay link)."""
    return [
        inv
        for inv in ctx.inputs.invoices
        if inv.status == InvoiceStatus.OVERDUE and inv.invoice_id not in ctx.adjustments.collections
    ]


def reminder_email(inv, business: str, link: str, lang: str) -> dict[str, str]:
    if lang == "el":
        return {
            "subject": f"Υπενθύμιση: τιμολόγιο {inv.number} ({eur(inv.amount_cents, 'el')})",
            "body": (
                f"Καλημέρα σας,\n\n"
                f"Ελπίζουμε να είστε καλά. Σας υπενθυμίζουμε φιλικά ότι το τιμολόγιο {inv.number} "
                f"ύψους {eur(inv.amount_cents, 'el')}, με ημερομηνία λήξης {day(inv.due_date, 'el')}, "
                f"παραμένει ανεξόφλητο.\n\n"
                f"Μπορείτε να το εξοφλήσετε με κάρτα μέσω JCC εδώ: {link}\n\n"
                f"Αν έχει ήδη εξοφληθεί, παρακαλούμε αγνοήστε αυτό το μήνυμα.\n\n"
                f"Με εκτίμηση,\nΜαρία\n{business}"
            ),
        }
    return {
        "subject": f"Friendly reminder: invoice {inv.number} ({eur(inv.amount_cents)})",
        "body": (
            f"Dear {inv.customer_name} team,\n\n"
            f"I hope all is well. This is a friendly reminder that invoice {inv.number} for "
            f"{eur(inv.amount_cents)}, due on {day(inv.due_date)}, is still open.\n\n"
            f"You can pay it by card through JCC here: {link}\n\n"
            f"If you've already paid, please ignore this message, and thank you.\n\n"
            f"Kind regards,\nMaria\n{business}"
        ),
    }


class CollectionsAgent(Agent):
    name = "collections"

    def propose(self, ctx: Context) -> list[Draft]:
        today = ctx.inputs.today
        delays = customer_delays(ctx.inputs.invoices)
        drafts = []
        for inv in reminder_targets(ctx):
            overdue_days = (today - inv.due_date).days
            usual = delays.get(inv.customer_id or "", 0)
            # A reminder with a pay link usually lands within ~10 days; habitual late payers ~2 weeks.
            expected = today + timedelta(days=14 if usual > 25 else 10)
            lang = language_for(inv)
            # A JCC order registered for this invoice (mock gateway by default); see run_agents
            link = ctx.pay_links.get(inv.invoice_id) or pay_link(inv.invoice_id, inv.amount_cents)
            email = reminder_email(inv, "Maria's Bakery", link, lang)
            drafts.append(
                Draft(
                    agent=self.name,
                    kind="collections.reminder",
                    dedupe_key=f"collections:{inv.invoice_id}",
                    title=f"Chase {inv.customer_name} for {eur(inv.amount_cents)}",
                    title_el=f"Υπενθύμιση στο {inv.customer_name} για {eur(inv.amount_cents, 'el')}",
                    rationale=(
                        f"Invoice {inv.number} is {overdue_days} days overdue. Right now the forecast "
                        f"treats it as at risk. A reminder with a JCC pay link should bring it in "
                        f"around {day(expected)}."
                    ),
                    rationale_el=(
                        f"Το τιμολόγιο {inv.number} έχει λήξει πριν από {overdue_days} μέρες και η "
                        f"πρόβλεψη το θεωρεί επισφαλές. Μια υπενθύμιση με σύνδεσμο πληρωμής JCC "
                        f"αναμένεται να φέρει την πληρωμή γύρω στις {day(expected, 'el')}."
                    ),
                    payload={
                        "invoice_id": inv.invoice_id,
                        "invoice_number": inv.number,
                        "customer": inv.customer_name,
                        "customer_email": inv.customer_email,
                        "amount_cents": inv.amount_cents,
                        "due_date": inv.due_date.isoformat(),
                        "days_overdue": overdue_days,
                        "expected_date": expected.isoformat(),
                        "language": lang,
                        "pay_link": link,
                        "email": email,
                    },
                    adjustments=[
                        AdjustmentSpec(
                            "collection",
                            inv.invoice_id,
                            expected,
                            inv.amount_cents,
                            f"{inv.customer_name}, invoice {inv.number}",
                        )
                    ],
                )
            )
        return drafts

    async def execute(self, ctx: Context, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        # No email provider in the hackathon build: the message is queued in the outbox
        # (proposal result + audit log) exactly as it would be sent.
        return {
            "delivery": "outbox",
            "to": payload.get("customer_email"),
            "subject": payload["email"]["subject"],
            "pay_link": payload["pay_link"],
        }

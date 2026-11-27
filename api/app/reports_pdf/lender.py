"""B9 lender pack: the pages a business banker needs with the growth application, appended to the
reports PDF (`GET /reports/pdf?kind=lender`).

Sections: the growth plan and the loan asked for, existing Bank of Cyprus loans (from the loan
accounts, B7), what Pyxis's plan already did (approved actions), how each customer pays its
Jinius invoices (on time vs late), and the audit trail of the last 90 days. All text is escaped
(`plain`): names and summaries are data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, Spacer

from app.reports_pdf.text import Lang, long_date, money, short_date

AUDIT_ROWS = 60

W = {
    "en": {
        "title": "Lender pack",
        "title_sub": "Prepared by Pyxis for a Bank of Cyprus business banker, with the growth "
        "application. Figures are indicative; the lending decision is the bank's.",
        "plan": "The growth plan",
        "plan_sub_app": "Application {ref}, sent {date}.",
        "plan_sub_none": "Not sent yet: the plan as Pyxis works it out today.",
        "levers": "What the money is for",
        "loan": "Loan asked for",
        "monthly": "Monthly repayment",
        "gain": "Extra cash a year",
        "net": "Left after repayments, a year",
        "coverage": "Repayment cover",
        "payback": "Pays for itself in",
        "months": "{n} months",
        "lever.oven": "A new deck oven (equipment loan)",
        "lever.marketplace": "Selling on Jinius Marketplace",
        "lever.suppliers": "Cheaper suppliers of the same quality",
        "lever.counter": "A second counter",
        "loans": "Existing Bank of Cyprus loans",
        "loans_sub": "Read from the loan accounts in the bank connection.",
        "loans_none": "None: this would be the business's first loan with the bank.",
        "l_account": "Account",
        "l_balance": "Balance",
        "l_rate": "Rate",
        "l_next": "Next instalment",
        "l_left": "Instalments left",
        "l_maturity": "Maturity",
        "actions": "What Pyxis's plan already did",
        "actions_sub": "Actions the owner approved, each executed and logged.",
        "actions_none": "No actions approved yet.",
        "a_date": "Date",
        "a_action": "Action",
        "a_effect": "Effect on the lowest balance",
        "history": "How customers pay (Jinius invoices)",
        "history_sub": "Paid invoices per customer: on time or late, and the usual delay.",
        "h_customer": "Customer",
        "h_type": "Type",
        "h_paid": "Paid",
        "h_on_time": "On time",
        "h_late": "Late",
        "h_delay": "Usual delay",
        "h_open": "Open now",
        "public": "Public body",
        "private": "Business",
        "days": "{n} days",
        "audit": "Audit trail, last 90 days",
        "audit_sub": "Every action by the owner, an agent or the system (append-only log). "
        "Newest first; {shown} of {total} entries.",
        "au_when": "When",
        "au_who": "Who",
        "au_what": "What",
        "dash": "–",
        "yes": "yes",
    },
    "el": {
        "title": "Φάκελος για την τράπεζα",
        "title_sub": "Ετοιμάστηκε από την Pyxis για σύμβουλο επιχειρήσεων της Τράπεζας Κύπρου, "
        "μαζί με την αίτηση ανάπτυξης. Τα ποσά είναι ενδεικτικά· την απόφαση δανεισμού την "
        "παίρνει η τράπεζα.",
        "plan": "Το πλάνο ανάπτυξης",
        "plan_sub_app": "Αίτηση {ref}, στάλθηκε {date}.",
        "plan_sub_none": "Δεν έχει σταλεί ακόμα: το πλάνο όπως το υπολογίζει σήμερα η Pyxis.",
        "levers": "Για τι είναι τα χρήματα",
        "loan": "Δάνειο που ζητείται",
        "monthly": "Μηνιαία δόση",
        "gain": "Επιπλέον μετρητά τον χρόνο",
        "net": "Μένουν μετά τις δόσεις, τον χρόνο",
        "coverage": "Κάλυψη δόσεων",
        "payback": "Αποπληρώνεται σε",
        "months": "{n} μήνες",
        "lever.oven": "Νέος φούρνος (δάνειο εξοπλισμού)",
        "lever.marketplace": "Πωλήσεις στο Jinius Marketplace",
        "lever.suppliers": "Φθηνότεροι προμηθευτές ίδιας ποιότητας",
        "lever.counter": "Δεύτερος πάγκος",
        "loans": "Υφιστάμενα δάνεια στην Τράπεζα Κύπρου",
        "loans_sub": "Από τους λογαριασμούς δανείων στη σύνδεση με την τράπεζα.",
        "loans_none": "Κανένα: θα ήταν το πρώτο δάνειο της επιχείρησης στην τράπεζα.",
        "l_account": "Λογαριασμός",
        "l_balance": "Υπόλοιπο",
        "l_rate": "Επιτόκιο",
        "l_next": "Επόμενη δόση",
        "l_left": "Δόσεις που μένουν",
        "l_maturity": "Λήξη",
        "actions": "Τι έχει ήδη κάνει το πλάνο της Pyxis",
        "actions_sub": "Ενέργειες που ενέκρινε ο ιδιοκτήτης· όλες εκτελέστηκαν και καταγράφηκαν.",
        "actions_none": "Καμία εγκεκριμένη ενέργεια ακόμα.",
        "a_date": "Ημερομηνία",
        "a_action": "Ενέργεια",
        "a_effect": "Επίδραση στο χαμηλότερο υπόλοιπο",
        "history": "Πώς πληρώνουν οι πελάτες (τιμολόγια Jinius)",
        "history_sub": "Εξοφλημένα τιμολόγια ανά πελάτη: στην ώρα τους ή με καθυστέρηση.",
        "h_customer": "Πελάτης",
        "h_type": "Τύπος",
        "h_paid": "Εξοφλημένα",
        "h_on_time": "Στην ώρα",
        "h_late": "Αργά",
        "h_delay": "Συνήθης καθυστέρηση",
        "h_open": "Ανοιχτά τώρα",
        "public": "Δημόσιος φορέας",
        "private": "Επιχείρηση",
        "days": "{n} μέρες",
        "audit": "Ιστορικό ενεργειών, τελευταίες 90 μέρες",
        "audit_sub": "Κάθε ενέργεια του ιδιοκτήτη, ενός πράκτορα ή του συστήματος (αμετάβλητο "
        "αρχείο). Πρώτα οι πιο πρόσφατες· {shown} από {total} εγγραφές.",
        "au_when": "Πότε",
        "au_who": "Ποιος",
        "au_what": "Τι",
        "dash": "–",
        "yes": "ναι",
    },
}


def w(lang: Lang, key: str, **kw: object) -> str:
    return W[lang][key].format(**kw)


@dataclass
class LenderPack:
    application: dict[str, Any] | None
    levers: list[str]
    loan_amount_cents: int
    monthly_cents: int
    gain_year_cents: int
    net_year_cents: int
    coverage: float | None
    payback_months: int | None
    loans: list[Any] = field(default_factory=list)  # LoanFacts
    actions: list[dict[str, Any]] = field(default_factory=list)
    customers: list[dict[str, Any]] = field(default_factory=list)
    audit: list[dict[str, Any]] = field(default_factory=list)
    audit_total: int = 0


def _who(actor: str, lang: Lang) -> str:
    if actor == "user":
        return "Ιδιοκτήτης" if lang == "el" else "Owner"
    if actor == "system":
        return "Σύστημα" if lang == "el" else "System"
    return actor.removeprefix("agent:").replace("_", " ").capitalize()


def story(pack: LenderPack, lang: Lang, s: dict, helpers: dict) -> list:
    """Flowables for the lender pages. `helpers` passes render.py's building blocks
    (_section, _table, _tiles, plain, CONTENT_W, colours) so the pack looks like the report."""
    section, table, tiles, plain = (
        helpers["section"],
        helpers["table"],
        helpers["tiles"],
        helpers["plain"],
    )
    cw = helpers["content_w"]
    dash = w(lang, "dash")
    out: list = [CondPageBreak(120 * mm)]
    out += section(w(lang, "title"), w(lang, "title_sub"), s)

    # The growth plan
    app = pack.application
    sub = (
        w(
            lang,
            "plan_sub_app",
            ref=app["ref"],
            date=long_date(datetime.fromisoformat(str(app["submitted_at"])).date(), lang),
        )
        if app
        else w(lang, "plan_sub_none")
    )
    plan: list = section(w(lang, "plan"), sub, s)
    plan.append(
        tiles(
            [
                (w(lang, "loan"), money(pack.loan_amount_cents, lang), ""),
                (w(lang, "monthly"), money(pack.monthly_cents, lang), ""),
                (w(lang, "gain"), money(pack.gain_year_cents, lang), ""),
                (w(lang, "net"), money(pack.net_year_cents, lang), ""),
                (
                    w(lang, "coverage"),
                    f"{pack.coverage:.1f}×".replace(".", "," if lang == "el" else ".")
                    if pack.coverage
                    else dash,
                    "",
                ),
                (
                    w(lang, "payback"),
                    w(lang, "months", n=pack.payback_months) if pack.payback_months else dash,
                    "",
                ),
            ],
            s,
        )
    )
    plan += [Spacer(1, 2 * mm), Paragraph(w(lang, "levers"), s["muted"])]
    for lv in pack.levers:
        plan.append(Paragraph(f"• {plain(w(lang, f'lever.{lv}'))}", s["body"]))
    out += [KeepTogether(plan)]

    # Existing loans (B7)
    loans: list = section(w(lang, "loans"), w(lang, "loans_sub"), s)
    if pack.loans:
        rows = [
            [
                w(lang, "l_account"),
                w(lang, "l_balance"),
                w(lang, "l_rate"),
                w(lang, "l_next"),
                w(lang, "l_left"),
                w(lang, "l_maturity"),
            ]
        ]
        for ln in pack.loans:
            rows.append(
                [
                    Paragraph(plain(f"{ln.name} ({ln.account_id})"), s["cell"]),
                    money(ln.balance_cents, lang) if ln.balance_cents is not None else dash,
                    f"{ln.interest_rate_pct:.2f}%" if ln.interest_rate_pct is not None else dash,
                    long_date(ln.next_payment_date, lang) if ln.next_payment_date else dash,
                    str(ln.remaining_installments)
                    if ln.remaining_installments is not None
                    else dash,
                    long_date(ln.maturity_date, lang) if ln.maturity_date else dash,
                ]
            )
        fr = [0.3, 0.13, 0.1, 0.17, 0.12, 0.18]
        loans.append(table(rows, [cw * f for f in fr]))
    else:
        loans.append(Paragraph(w(lang, "loans_none"), s["body"]))
    out += [KeepTogether(loans)]

    # Approved actions
    out += section(w(lang, "actions"), w(lang, "actions_sub"), s)
    if pack.actions:
        rows = [[w(lang, "a_date"), w(lang, "a_action"), w(lang, "a_effect")]]
        for a in pack.actions:
            when: date = a["date"]
            rows.append(
                [
                    short_date(when, lang),
                    Paragraph(plain(a["title_el"] if lang == "el" else a["title"]), s["cell"]),
                    money(a["impact_cents"], lang, sign=True) if a["impact_cents"] else dash,
                ]
            )
        out.append(table(rows, [cw * 0.14, cw * 0.62, cw * 0.24], right_from=2))
    else:
        out.append(Paragraph(w(lang, "actions_none"), s["body"]))

    # Jinius payment history
    hist: list = section(w(lang, "history"), w(lang, "history_sub"), s)
    rows = [
        [
            w(lang, "h_customer"),
            w(lang, "h_type"),
            w(lang, "h_paid"),
            w(lang, "h_on_time"),
            w(lang, "h_late"),
            w(lang, "h_delay"),
            w(lang, "h_open"),
        ]
    ]
    for c in pack.customers:
        rows.append(
            [
                Paragraph(plain(c["name"]), s["cell"]),
                w(lang, "public" if c.get("type") == "public" else "private"),
                str(c["paid"]),
                str(c["on_time"]),
                str(c["late"]),
                w(lang, "days", n=c["delay"]) if c["delay"] is not None else dash,
                money(c["open_cents"], lang) if c["open_cents"] else dash,
            ]
        )
    fr = [0.27, 0.15, 0.1, 0.1, 0.09, 0.15, 0.14]
    hist.append(table(rows, [cw * f for f in fr], right_from=2))
    out += [KeepTogether(hist)]

    # Audit trail
    out += section(
        w(lang, "audit"),
        w(lang, "audit_sub", shown=len(pack.audit), total=pack.audit_total),
        s,
    )
    rows = [[w(lang, "au_when"), w(lang, "au_who"), w(lang, "au_what")]]
    for e in pack.audit:
        text = (e.get("summary_el") if lang == "el" else None) or e["summary"]
        rows.append(
            [
                f"{short_date(e['at'].date(), lang)} {e['at']:%H:%M}",
                _who(e["actor"], lang),
                Paragraph(plain(text), s["cell"]),
            ]
        )
    out.append(table(rows, [cw * 0.17, cw * 0.17, cw * 0.66], right_from=3))
    return out

"""All transactions: plain-word types and categories, the owner's changes, filter, sort, summary.

Pure functions over plain rows, so the router (app/routers/transactions.py) only fetches data.

A row is a dict: id, date, description, counterparty, counterparty_key, amount_cents, currency,
account_id, account_name, auto_category (Pyxis's sorting), category (after the owner's changes),
type, changed ("transaction" | "counterparty" | None).

Each workspace has a list of categories; each category belongs to exactly one type (the chips),
so the per-type summary adds up to the whole. "expenses" is a virtual type on top: all money
out except transfers between your own accounts and owner drawings.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from app.categorise.rules import categorise as rule_categorise
from app.categorise.rules import normalise
from app.forecast import engine as forecast
from app.integrations.bank.base import Transaction
from app.personal.scenario import CATEGORIES as PERSONAL_LABELS

Workspace = str  # "business" | "personal"


@dataclass(frozen=True)
class Kind:
    key: str
    label: str
    label_el: str


# ---- Types (chips) and categories -------------------------------------------------------
TYPES: dict[Workspace, list[Kind]] = {
    "business": [
        Kind("money_in", "Money in", "Έσοδα"),
        Kind("payroll", "Salaries and staff", "Μισθοί και προσωπικό"),
        Kind("suppliers", "Suppliers", "Προμηθευτές"),
        Kind("tax", "Tax and VAT", "Φόροι και ΦΠΑ"),
        Kind("bills", "Rent and bills", "Ενοίκιο και λογαριασμοί"),
        Kind("loans", "Loans and repayments", "Δάνεια και δόσεις"),
        Kind("fees", "Bank fees", "Τραπεζικές χρεώσεις"),
        Kind("cards", "Card payments", "Πληρωμές με κάρτα"),
        Kind("transfers", "Transfers", "Μεταφορές"),
        Kind("other", "Other", "Άλλα"),
    ],
    "personal": [
        Kind("money_in", "Money in", "Έσοδα"),
        Kind("home", "Home and bills", "Σπίτι και λογαριασμοί"),
        Kind("everyday", "Day-to-day spending", "Καθημερινά έξοδα"),
        Kind("subscriptions", "Subscriptions", "Συνδρομές"),
        Kind("loans", "Loans and repayments", "Δάνεια και δόσεις"),
        Kind("fees", "Bank fees", "Τραπεζικές χρεώσεις"),
        Kind("cash", "Cash", "Μετρητά"),
        Kind("transfers", "Transfers", "Μεταφορές"),
        Kind("other", "Other", "Άλλα"),
    ],
}
EXPENSES = Kind("expenses", "Expenses", "Έξοδα")
NOT_EXPENSES = {"transfers"}  # money moved between your own accounts is not spending

# category key -> (label, label_el, type)
CATEGORIES: dict[Workspace, dict[str, tuple[str, str, str]]] = {
    "business": {
        "card_sales": ("Card sales", "Πωλήσεις με κάρτα", "money_in"),
        "cash_deposit": ("Cash deposits", "Καταθέσεις μετρητών", "money_in"),
        "customer_receipt": ("Customer payments", "Πληρωμές πελατών", "money_in"),
        "other_income": ("Other money in", "Άλλα έσοδα", "money_in"),
        "payroll": ("Salaries", "Μισθοί", "payroll"),
        "payroll_13th": ("13th salary", "13ος μισθός", "payroll"),
        "social_insurance": (
            "Social insurance and GHS",
            "Κοινωνικές Ασφαλίσεις και ΓεΣΥ",
            "payroll",
        ),
        "supplier": ("Suppliers", "Προμηθευτές", "suppliers"),
        "vat": ("VAT and tax", "ΦΠΑ και φόροι", "tax"),
        "rent": ("Rent", "Ενοίκιο", "bills"),
        "utilities": ("Electricity, water and phone", "Ρεύμα, νερό και τηλέφωνο", "bills"),
        "loan": ("Loan repayments", "Δόσεις δανείων", "loans"),
        "fees": ("Bank fees", "Τραπεζικές χρεώσεις", "fees"),
        "card_payment": ("Card payments", "Πληρωμές με κάρτα", "cards"),
        "drawings": ("Owner drawings", "Αναλήψεις ιδιοκτήτη", "transfers"),
        "transfer": ("Between your accounts", "Μεταξύ των λογαριασμών σας", "transfers"),
        "other": ("Other", "Άλλα", "other"),
    },
    "personal": {
        "income": (*PERSONAL_LABELS["income"], "money_in"),
        "housing": (*PERSONAL_LABELS["housing"], "home"),
        "bills": (*PERSONAL_LABELS["bills"], "home"),
        "groceries": (*PERSONAL_LABELS["groceries"], "everyday"),
        "eating_out": (*PERSONAL_LABELS["eating_out"], "everyday"),
        "transport": (*PERSONAL_LABELS["transport"], "everyday"),
        "health": (*PERSONAL_LABELS["health"], "everyday"),
        "shopping": (*PERSONAL_LABELS["shopping"], "everyday"),
        "leisure": (*PERSONAL_LABELS["leisure"], "everyday"),
        "subscriptions": (*PERSONAL_LABELS["subscriptions"], "subscriptions"),
        "loan": ("Loan repayments", "Δόσεις δανείων", "loans"),
        "fees": (*PERSONAL_LABELS["fees"], "fees"),
        "cash": (*PERSONAL_LABELS["cash"], "cash"),
        "transfers": (*PERSONAL_LABELS["transfers"], "transfers"),
        "other": (*PERSONAL_LABELS["other"], "other"),
    },
}

SORTS = ("date", "amount", "category", "counterparty")


def type_of(workspace: Workspace, category: str) -> str:
    entry = CATEGORIES[workspace].get(category)
    return entry[2] if entry else "other"


# ---- Pyxis's own sorting ----------------------------------------------------------------
_LOAN = re.compile(r"\bloan\b|δανει|\binstal?ments?\b|δοση δανει")
_CARD = re.compile(r"\bpos\b|card purchase|αγορα με καρτα|contactless")


def business_category(tx: Transaction) -> str:
    """The forecast's category (so the list agrees with the forecast), refined where the forecast
    only says "supplier" / "other income": loans, card payments, transfers between accounts, and
    the Cyprus keyword rules (utilities, VAT, bank fees ...)."""
    cat = forecast.categorise(tx)
    if cat not in ("supplier", "other_income") or (tx.category and cat == tx.category):
        return cat if cat in CATEGORIES["business"] else "other"
    text = normalise(tx.description)
    kind = (tx.type or "").upper()
    if tx.amount_cents < 0:
        if _LOAN.search(text):
            return "loan"
        if "INTERNAL" in kind:
            return "transfer"
    refined = rule_categorise(tx.description, tx.amount_cents).business
    if refined in CATEGORIES["business"] and refined not in ("supplier", "customer_receipt"):
        cat = refined
    if cat == "supplier" and ("CARD" in kind or _CARD.search(text)):
        return "card_payment"
    return cat


def business_counterparty(description: str) -> tuple[str, str]:
    """(display name, stable key) from a bank description: "Payroll, 6 employees" -> "Payroll"."""
    name = (description or "").split(",")[0].strip() or (description or "").strip()
    return name[:120], forecast.counterparty(description)[:200]


def personal_counterparty(merchant: str) -> tuple[str, str]:
    key = re.sub(r"\s+", " ", normalise(merchant)).strip()
    return (merchant or "")[:120], key[:200]


# ---- Rows -------------------------------------------------------------------------------
def business_rows(txs: list[Transaction], account_names: dict[str, str]) -> list[dict]:
    rows = []
    for t in txs:
        name, key = business_counterparty(t.description)
        cat = business_category(t)
        rows.append(
            {
                "id": f"{t.account_id}-{t.transaction_id}",
                "date": t.posting_date.isoformat(),
                "description": t.description,
                "counterparty": name,
                "counterparty_key": key,
                "amount_cents": t.amount_cents,
                "currency": t.currency,
                "account_id": t.account_id,
                "account_name": account_names.get(t.account_id, t.account_id),
                "auto_category": cat,
            }
        )
    return rows


def personal_rows(txs: list[dict]) -> list[dict]:
    rows = []
    for t in txs:
        name, key = personal_counterparty(t["merchant"])
        cat = t["category"] if t["category"] in CATEGORIES["personal"] else "other"
        rows.append(
            {
                "id": t["id"],
                "date": t["date"],
                "description": t["merchant"],
                "counterparty": name,
                "counterparty_key": key,
                "amount_cents": t["amount_cents"],
                "currency": "EUR",
                "account_id": None,
                "account_name": None,
                "auto_category": cat,
            }
        )
    return rows


def apply_changes(
    workspace: Workspace,
    rows: list[dict],
    by_tx: dict[str, str],
    by_counterparty: dict[str, str],
) -> list[dict]:
    """The owner's choice wins: one transaction first, then "always for this counterparty"."""
    for r in rows:
        if r["id"] in by_tx:
            r["category"], r["changed"] = by_tx[r["id"]], "transaction"
        elif r["counterparty_key"] in by_counterparty:
            r["category"], r["changed"] = by_counterparty[r["counterparty_key"]], "counterparty"
        else:
            r["category"], r["changed"] = r["auto_category"], None
        if r["category"] not in CATEGORIES[workspace]:  # a category that no longer exists
            r["category"], r["changed"] = r["auto_category"], None
        r["type"] = type_of(workspace, r["category"])
    return rows


# ---- Filter, sort, page, summary ---------------------------------------------------------
@dataclass
class Filters:
    type: str | None = None
    category: str | None = None
    account: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    q: str | None = None
    min_cents: int | None = None  # on the size of the amount (money in or out)
    max_cents: int | None = None
    direction: str | None = None  # "in" | "out"
    changed: bool | None = None  # only the ones you changed


def _matches(r: dict, f: Filters, *, skip_type: bool = False) -> bool:
    amount = r["amount_cents"]
    if not skip_type and f.type:
        if f.type == EXPENSES.key:
            if amount >= 0 or r["type"] in NOT_EXPENSES:
                return False
        elif r["type"] != f.type:
            return False
    if f.category and r["category"] != f.category:
        return False
    if f.account and r["account_id"] != f.account:
        return False
    if f.date_from and r["date"] < f.date_from.isoformat():
        return False
    if f.date_to and r["date"] > f.date_to.isoformat():
        return False
    if f.direction == "in" and amount <= 0:
        return False
    if f.direction == "out" and amount >= 0:
        return False
    if f.min_cents is not None and abs(amount) < f.min_cents:
        return False
    if f.max_cents is not None and abs(amount) > f.max_cents:
        return False
    if f.changed is not None and bool(r["changed"]) != f.changed:
        return False
    if f.q:
        needle = normalise(f.q).strip()
        if needle and needle not in normalise(f"{r['description']} {r['counterparty']}"):
            return False
    return True


def filtered(rows: list[dict], f: Filters, *, skip_type: bool = False) -> list[dict]:
    return [r for r in rows if _matches(r, f, skip_type=skip_type)]


def sort_rows(workspace: Workspace, rows: list[dict], sort: str, order: str) -> list[dict]:
    """date; amount (by size, so "largest first" works for money in and out); category (by its
    English label); counterparty (A to Z). Ties: newest first, then id, so pages are stable."""
    rows = sorted(rows, key=lambda r: r["id"], reverse=True)
    rows.sort(key=lambda r: r["date"], reverse=True)
    reverse = order == "desc"
    labels = CATEGORIES[workspace]
    if sort == "date":
        rows.sort(key=lambda r: r["date"], reverse=reverse)
    elif sort == "amount":
        rows.sort(key=lambda r: abs(r["amount_cents"]), reverse=reverse)
    elif sort == "category":
        rows.sort(key=lambda r: labels.get(r["category"], ("",))[0].lower(), reverse=reverse)
    elif sort == "counterparty":
        rows.sort(key=lambda r: normalise(r["counterparty"]), reverse=reverse)
    return rows


def summary(workspace: Workspace, rows: list[dict], f: Filters, all_rows: list[dict]) -> dict:
    """Totals for the filtered set. `by_type` ignores the type filter (every chip shows its count
    for the other filters); `by_category` is for the full filter. Totals are signed cents."""
    money_in = sum(r["amount_cents"] for r in rows if r["amount_cents"] > 0)
    money_out = sum(r["amount_cents"] for r in rows if r["amount_cents"] < 0)
    expenses = sum(
        r["amount_cents"] for r in rows if r["amount_cents"] < 0 and r["type"] not in NOT_EXPENSES
    )

    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    expense_chip = [0, 0]
    for r in filtered(all_rows, f, skip_type=True):
        by_type[r["type"]][0] += 1
        by_type[r["type"]][1] += r["amount_cents"]
        if r["amount_cents"] < 0 and r["type"] not in NOT_EXPENSES:
            expense_chip[0] += 1
            expense_chip[1] += r["amount_cents"]
    by_type[EXPENSES.key] = expense_chip
    types = [
        {
            "key": k.key,
            "label": k.label,
            "label_el": k.label_el,
            "count": by_type[k.key][0],
            "total_cents": by_type[k.key][1],
        }
        for k in (EXPENSES, *TYPES[workspace])
    ]

    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        by_cat[r["category"]][0] += 1
        by_cat[r["category"]][1] += r["amount_cents"]
    cats = [
        {
            "key": k,
            "label": CATEGORIES[workspace][k][0],
            "label_el": CATEGORIES[workspace][k][1],
            "type": CATEGORIES[workspace][k][2],
            "count": c,
            "total_cents": total,
        }
        for k, (c, total) in by_cat.items()
    ]
    cats.sort(key=lambda c: (-abs(c["total_cents"]), c["key"]))
    return {
        "count": len(rows),
        "in_cents": money_in,
        "out_cents": money_out,
        "net_cents": money_in + money_out,
        "expenses_cents": expenses,
        "changed_count": sum(1 for r in rows if r["changed"]),
        "by_type": types,
        "by_category": cats,
    }


def catalogue(workspace: Workspace) -> dict:
    """The types (with the virtual "expenses" first) and every category you can pick."""
    return {
        "types": [
            {"key": k.key, "label": k.label, "label_el": k.label_el}
            for k in (EXPENSES, *TYPES[workspace])
        ],
        "categories": [
            {"key": k, "label": en, "label_el": el, "type": t}
            for k, (en, el, t) in CATEGORIES[workspace].items()
        ],
    }


def public(workspace: Workspace, r: dict) -> dict:
    """A row as the API returns it (with the category's labels)."""
    en, el, _ = CATEGORIES[workspace][r["category"]]
    out = {k: v for k, v in r.items() if k != "counterparty_key"}
    out["category_label"], out["category_label_el"] = en, el
    return out

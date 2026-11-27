"""Words and number formats for the PDF reports, in English and Greek."""

from __future__ import annotations

from datetime import date
from typing import Literal

Lang = Literal["en", "el"]

MONTHS = {
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
    # Nominative, for month headings ("Ιούνιος 2026").
    "el": [
        "Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος",
        "Ιούλιος", "Αύγουστος", "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος",
    ],
}  # fmt: skip
# Genitive, for full dates ("27 Νοεμβρίου 2026").
MONTHS_EL_GEN = [
    "Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου",
    "Ιουλίου", "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου",
]  # fmt: skip
MONTHS_SHORT = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "el": ["Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαΐ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"],
}
WEEKDAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "el": ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη", "Παρασκευή", "Σάββατο", "Κυριακή"],
}
CATEGORIES = {
    "en": {
        "payroll": "Salaries",
        "payroll_13th": "13th salary",
        "supplier": "Suppliers",
        "rent": "Rent",
        "social_insurance": "Social insurance and GHS",
        "drawings": "Your drawings",
        "utilities": "Electricity and water",
        "vat": "VAT",
        "fees": "Bank and card fees",
        "other": "Other",
    },
    "el": {
        "payroll": "Μισθοί",
        "payroll_13th": "13ος μισθός",
        "supplier": "Προμηθευτές",
        "rent": "Ενοίκιο",
        "social_insurance": "Κοινωνικές Ασφαλίσεις και ΓεΣΥ",
        "drawings": "Αναλήψεις σας",
        "utilities": "Ρεύμα και νερό",
        "vat": "ΦΠΑ",
        "fees": "Τραπεζικές χρεώσεις",
        "other": "Άλλα",
    },
}

T: dict[str, dict[str, str]] = {
    "en": {
        "doc_title": "Business report",
        "period": "Period",
        "generated": "Generated",
        "account": "Account",
        "page": "Page {n} of {total}",
        "demo": "Demo data",
        "footer": "Pyxis · from your bank account and Jinius",
        "key": "Key figures",
        "key_sub": "Monthly averages over the last {count} full months ({first} – {last}).",
        "k_sales": "Average sales",
        "k_costs": "Average running costs",
        "k_left": "Left after running costs",
        "k_suppliers": "Suppliers' share of sales",
        "k_balance": "Balance today",
        "k_runway": "How long your cash lasts",
        "k_paid": "Time to get paid",
        "k_outstanding": "Unpaid invoices",
        "per_month": "a month",
        "n_days": "{n} days",
        "terms": "terms {n} days",
        "overdue_amt": "{amount} overdue",
        "costs_note": "Excludes VAT and drawings",
        "left_note": "Before VAT and drawings",
        "supplier_note": "{cents} cents of every €1",
        "runway_note": "at {daily} a day",
        "monthly": "Money in and out, month by month",
        "month": "Month",
        "in": "Money in",
        "out": "Money out",
        "result": "Result",
        "to_date": "to {date}",
        "expected_row": "Still expected this month",
        "expected_end": "Expected at month end",
        "monthly_note": "{month} is still running: the forecast expects {in_} in and {out} out "
        "before it ends.",
        "legend_expected": "Still expected",
        "spending": "Where the money goes",
        "spending_sub": "Money out by category, last 3 full months ({start} – {end}).",
        "category": "Category",
        "amount": "Amount",
        "share": "Share",
        "total": "Total",
        "weekday": "Card sales by day of the week",
        "weekday_sub": "Average card sales on each day, counted on the day of the sale.",
        "day": "Day",
        "average": "Average",
        "days_counted": "Days",
        "customers": "Customers and how they pay",
        "customers_sub": "Invoices issued since {date}. Your usual terms are {terms} days.",
        "customer": "Customer",
        "invoiced": "Invoiced",
        "pays_in": "Usually pays in",
        "late": "Late by",
        "outstanding": "Unpaid",
        "overdue": "Overdue",
        "suppliers": "Suppliers",
        "suppliers_sub": "{amount} paid to suppliers since {date}, from your bank account.",
        "supplier": "Supplier",
        "paid": "Paid",
        "payments": "Payments",
        "outlook": "The next 90 days",
        "outlook_sub": "Forecast from {start} to {end}, including the plan you have approved.",
        "o_opening": "Balance today",
        "o_in": "Expected in",
        "o_out": "Expected out",
        "o_closing": "Balance on {date}",
        "o_lowest": "Lowest point",
        "o_gap": "Cash gap",
        "o_gap_text": "The balance is forecast to go below zero on {date} and reach {lowest} "
        "on {low_date}: a gap of {gap} to cover.",
        "o_ok_text": "The balance stays above zero for the next 90 days. The lowest point is "
        "{lowest} on {low_date}.",
        "none": "None",
        "dash": "–",
        "no_data": "No data in this period.",
        "chart_balance": "Forecast balance",
    },
    "el": {
        "doc_title": "Αναφορά επιχείρησης",
        "period": "Περίοδος",
        "generated": "Δημιουργήθηκε",
        "account": "Λογαριασμός",
        "page": "Σελίδα {n} από {total}",
        "demo": "Δεδομένα επίδειξης",
        "footer": "Pyxis · από την τράπεζά σας και το Jinius",
        "key": "Βασικά μεγέθη",
        "key_sub": "Μηνιαίοι μέσοι όροι των τελευταίων {count} ολόκληρων μηνών ({first} – {last}).",
        "k_sales": "Μέσες πωλήσεις",
        "k_costs": "Μέσα λειτουργικά έξοδα",
        "k_left": "Μένουν μετά τα έξοδα",
        "k_suppliers": "Μερίδιο προμηθευτών",
        "k_balance": "Υπόλοιπο σήμερα",
        "k_runway": "Πόσο κρατούν τα μετρητά",
        "k_paid": "Χρόνος είσπραξης",
        "k_outstanding": "Ανεξόφλητα τιμολόγια",
        "per_month": "τον μήνα",
        "n_days": "{n} ημέρες",
        "terms": "όροι {n} ημέρες",
        "overdue_amt": "{amount} ληξιπρόθεσμα",
        "costs_note": "Χωρίς ΦΠΑ και αναλήψεις",
        "left_note": "Πριν από ΦΠΑ και αναλήψεις",
        "supplier_note": "{cents} λεπτά από κάθε 1 €",
        "runway_note": "με {daily} την ημέρα",
        "monthly": "Έσοδα και έξοδα ανά μήνα",
        "month": "Μήνας",
        "in": "Μπήκαν",
        "out": "Βγήκαν",
        "result": "Αποτέλεσμα",
        "to_date": "έως {date}",
        "expected_row": "Αναμένονται ακόμη αυτόν τον μήνα",
        "expected_end": "Αναμενόμενο στο τέλος του μήνα",
        "monthly_note": "Ο μήνας {month} δεν έχει τελειώσει: η πρόβλεψη αναμένει να μπουν {in_} "
        "και να βγουν {out} μέχρι το τέλος του.",
        "legend_expected": "Αναμένονται",
        "spending": "Πού πηγαίνουν τα χρήματα",
        "spending_sub": "Έξοδα ανά κατηγορία, τελευταίοι 3 ολόκληροι μήνες ({start} – {end}).",
        "category": "Κατηγορία",
        "amount": "Ποσό",
        "share": "Μερίδιο",
        "total": "Σύνολο",
        "weekday": "Πωλήσεις με κάρτα ανά ημέρα της εβδομάδας",
        "weekday_sub": "Μέσες πωλήσεις με κάρτα κάθε ημέρα, με βάση την ημέρα της πώλησης.",
        "day": "Ημέρα",
        "average": "Μέσος όρος",
        "days_counted": "Ημέρες",
        "customers": "Πελάτες και πώς πληρώνουν",
        "customers_sub": "Τιμολόγια που εκδόθηκαν από {date}. Οι συνήθεις όροι σας είναι {terms} "
        "ημέρες.",
        "customer": "Πελάτης",
        "invoiced": "Τιμολογήθηκαν",
        "pays_in": "Πληρώνει σε",
        "late": "Καθυστέρηση",
        "outstanding": "Ανεξόφλητα",
        "overdue": "Ληξιπρόθεσμα",
        "suppliers": "Προμηθευτές",
        "suppliers_sub": "{amount} πληρώθηκαν σε προμηθευτές από {date}, από τον τραπεζικό σας "
        "λογαριασμό.",
        "supplier": "Προμηθευτής",
        "paid": "Πληρώθηκαν",
        "payments": "Πληρωμές",
        "outlook": "Οι επόμενες 90 ημέρες",
        "outlook_sub": "Πρόβλεψη από {start} έως {end}, μαζί με το πλάνο που έχετε εγκρίνει.",
        "o_opening": "Υπόλοιπο σήμερα",
        "o_in": "Αναμένονται να μπουν",
        "o_out": "Αναμένονται να βγουν",
        "o_closing": "Υπόλοιπο στις {date}",
        "o_lowest": "Χαμηλότερο σημείο",
        "o_gap": "Κενό μετρητών",
        "o_gap_text": "Το υπόλοιπο προβλέπεται να πέσει κάτω από το μηδέν στις {date} και να "
        "φτάσει τα {lowest} στις {low_date}: ένα κενό {gap} που πρέπει να καλυφθεί.",
        "o_ok_text": "Το υπόλοιπο μένει πάνω από το μηδέν τις επόμενες 90 ημέρες. Το χαμηλότερο "
        "σημείο είναι {lowest} στις {low_date}.",
        "none": "Κανένα",
        "dash": "–",
        "no_data": "Δεν υπάρχουν στοιχεία σε αυτή την περίοδο.",
        "chart_balance": "Προβλεπόμενο υπόλοιπο",
    },
}


def t(lang: Lang, key: str, **kw: object) -> str:
    return T[lang][key].format(**kw)


def money(cents: int, lang: Lang, *, sign: bool = False) -> str:
    """Whole euros, per locale: `€8,897` / `8.897 €` (minus sign U+2212)."""
    euros = round(abs(cents) / 100)
    digits = f"{euros:,}"
    if lang == "el":
        digits = digits.replace(",", ".")
    body = f"{digits} €" if lang == "el" else f"€{digits}"
    if cents < 0 and euros:
        return f"−{body}"
    if sign and euros:
        return f"+{body}"
    return body


def days_num(value: float, lang: Lang) -> str:
    text = f"{value:.0f}"
    return t(lang, "n_days", n=text)


def long_date(d: date, lang: Lang) -> str:
    if lang == "el":
        return f"{d.day} {MONTHS_EL_GEN[d.month - 1]} {d.year}"
    return f"{d.day} {MONTHS['en'][d.month - 1]} {d.year}"


def short_date(d: date, lang: Lang) -> str:
    return f"{d.day} {MONTHS_SHORT[lang][d.month - 1]}"


def month_label(key: str, lang: Lang, *, short: bool = False) -> str:
    """'2026-10' -> 'October 2026' / 'Οκτώβριος 2026' (or 'Oct' / 'Οκτ')."""
    y, m = (int(p) for p in key.split("-"))
    if short:
        return MONTHS_SHORT[lang][m - 1]
    return f"{MONTHS[lang][m - 1]} {y}"

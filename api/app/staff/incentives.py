"""The one place for the staff offer's figures: the Bank of Cyprus salary-account package shown on
the invitation, the /join page and the employee's first suggestion, and the owner's benefit.

All figures are illustrative (demo), not a Bank of Cyprus offer. Change them here only.
"""

from __future__ import annotations

from app.agents.text import eur

FREE_MONTHS = 12  # no monthly account fee for the first year
SALARY_DAYS_EARLIER = 1  # salary paid inside Bank of Cyprus lands a day earlier
WELCOME_BONUS_CENTS = 2_500  # when the first salary lands in the new account
FEE_WAIVER_MIN_STAFF = 4  # payroll fees waived when this many staff bank with Bank of Cyprus
LABEL = ("Illustrative figures (demo), not a Bank of Cyprus offer.",
         "Ενδεικτικά ποσά (επίδειξη), όχι προσφορά της Τράπεζας Κύπρου.")  # fmt: skip


def package() -> dict:
    """The employee's package: three plain lines, an icon key each, and the label."""
    bonus = WELCOME_BONUS_CENTS
    return {
        "free_months": FREE_MONTHS,
        "salary_days_earlier": SALARY_DAYS_EARLIER,
        "welcome_bonus_cents": bonus,
        "headline_en": "Open a free Bank of Cyprus account for your salary",
        "headline_el": "Ανοίξτε δωρεάν λογαριασμό μισθοδοσίας στην Τράπεζα Κύπρου",
        "items": [
            {"icon": "fee", "en": "No monthly fee for the first year",
             "el": "Χωρίς μηνιαία χρέωση τον πρώτο χρόνο"},
            {"icon": "fast", "en": "Your salary arrives a day earlier, through your employer's "
             "Bank of Cyprus payroll",
             "el": "Ο μισθός σας μπαίνει μία μέρα νωρίτερα, μέσω της μισθοδοσίας του εργοδότη "
             "σας στην Τράπεζα Κύπρου"},
            {"icon": "gift", "en": f"A {eur(bonus)} welcome bonus when your first salary lands",
             "el": f"Μπόνους καλωσορίσματος {eur(bonus, 'el')} με τον πρώτο μισθό"},
        ],
        "label_en": LABEL[0],
        "label_el": LABEL[1],
    }  # fmt: skip


def owner_benefit(at_boc: int, total: int) -> dict:
    """What the owner gets: one payroll run, fewer failed transfers, and (indicative) the payroll
    fee waiver once enough staff bank with Bank of Cyprus."""
    need = max(0, FEE_WAIVER_MIN_STAFF - at_boc)
    waived = need == 0
    return {
        "at_boc": at_boc,
        "total": total,
        "fee_waiver_min": FEE_WAIVER_MIN_STAFF,
        "fees_waived": waived,
        "lines_en": [
            "One payroll run for everyone, every month",
            "Fewer failed transfers: salaries stay inside Bank of Cyprus",
            ("Payroll fees waived: 4 or more staff bank with Bank of Cyprus (indicative)"
             if waived else
             f"Payroll fees waived when {FEE_WAIVER_MIN_STAFF} or more staff bank with Bank of "
             f"Cyprus: {need} more to go (indicative)"),
        ],
        "lines_el": [
            "Μία πληρωμή μισθοδοσίας για όλους, κάθε μήνα",
            "Λιγότερες αποτυχημένες μεταφορές: οι μισθοί μένουν μέσα στην Τράπεζα Κύπρου",
            ("Χωρίς χρεώσεις μισθοδοσίας: 4 ή περισσότεροι συνεργάτες στην Τράπεζα Κύπρου "
             "(ενδεικτικά)" if waived else
             f"Χωρίς χρεώσεις μισθοδοσίας όταν {FEE_WAIVER_MIN_STAFF} ή περισσότεροι έχουν "
             f"λογαριασμό στην Τράπεζα Κύπρου: λείπουν {need} (ενδεικτικά)"),
        ],
        "label_en": LABEL[0],
        "label_el": LABEL[1],
    }  # fmt: skip

"""Bilingual (EN/EL) money and date formatting for agent-written text."""

from datetime import date

MONTHS_EN = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
# Genitive month names, as used in Greek dates ("12 Φεβρουαρίου").
MONTHS_EL = [
    "Ιανουαρίου",
    "Φεβρουαρίου",
    "Μαρτίου",
    "Απριλίου",
    "Μαΐου",
    "Ιουνίου",
    "Ιουλίου",
    "Αυγούστου",
    "Σεπτεμβρίου",
    "Οκτωβρίου",
    "Νοεμβρίου",
    "Δεκεμβρίου",
]


def eur(cents: int, lang: str = "en") -> str:
    value = abs(cents) / 100
    whole = f"{value:,.0f}" if value >= 100 or value == int(value) else f"{value:,.2f}"
    sign = "-" if cents < 0 else ""
    if lang == "el":
        whole = whole.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{sign}{whole} €"
    return f"{sign}€{whole}"


def pct(value: float, lang: str = "en") -> str:
    text = f"{value:.1f}%"
    return text.replace(".", ",") if lang == "el" else text


def day(d: date, lang: str = "en") -> str:
    return (
        f"{d.day} {MONTHS_EL[d.month - 1]}" if lang == "el" else f"{d.day} {MONTHS_EN[d.month - 1]}"
    )

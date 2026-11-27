"""Parse amounts and dates as they appear in Bank of Cyprus exports (and close variants)."""

from __future__ import annotations

import re
from datetime import date, datetime

DATE_FORMATS = {
    "dd/mm/yyyy": ("%d/%m/%Y", "%d/%m/%y"),
    "dd-mm-yyyy": ("%d-%m-%Y", "%d-%m-%y"),
    "dd.mm.yyyy": ("%d.%m.%Y", "%d.%m.%y"),
    "yyyy-mm-dd": ("%Y-%m-%d", "%Y/%m/%d"),
    "mm/dd/yyyy": ("%m/%d/%Y", "%m/%d/%y"),
}
# One transaction or balance above €1bn is not a small business's statement; it would also
# overflow the database's bigint and the browser's safe integers once summed (S7.3).
MAX_AMOUNT_CENTS = 100_000_000_000
_DATE_PREFIX = re.compile(r"^\s*(\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4})")


def parse_date(raw: str, fmt: str) -> date | None:
    m = _DATE_PREFIX.match(raw or "")
    if not m:
        return None
    text = m.group(1)
    for pattern in DATE_FORMATS.get(fmt, ()):
        try:
            d = datetime.strptime(text, pattern).date()
        except ValueError:
            continue
        if 1990 <= d.year <= 2100:
            return d
    return None


def detect_date_format(samples: list[str]) -> str:
    """The format that parses the most samples; day-first wins ties (Cyprus convention)."""
    best, best_n = "dd/mm/yyyy", -1
    for fmt in ("dd/mm/yyyy", "dd-mm-yyyy", "dd.mm.yyyy", "yyyy-mm-dd", "mm/dd/yyyy"):
        n = sum(parse_date(s, fmt) is not None for s in samples)
        if n > best_n:
            best, best_n = fmt, n
    return best


_NUM = re.compile(r"[-+]?\(?\d[\d.,\s'’]*\)?")


def detect_decimal(samples: list[str]) -> str:
    """'comma' for 1.234,56 and 'point' for 1,234.56, from where the last separator sits."""
    comma = point = 0
    for s in samples:
        s = (s or "").strip()
        m = re.search(r"[.,](\d+)\s*[-+]?\s*(cr|dr)?\s*\)?\s*€?$", s, re.IGNORECASE)
        if not m:
            continue
        sep = s[m.start()]
        decimals = len(m.group(1))
        if decimals == 3 and sep in s[: m.start()]:
            continue  # "1.234.567": thousands only
        if decimals == 3 and not re.search(r"[.,]", s[: m.start()]):
            # "1.234" alone is ambiguous; treat as thousands of the other style
            if sep == ".":
                comma += 1
            else:
                point += 1
            continue
        if sep == ",":
            comma += 1
        else:
            point += 1
    return "comma" if comma > point else "point"


def parse_amount(raw: str, decimal: str) -> int | None:
    """Text to signed integer cents, or None. Handles €, spaces, (neg), trailing -, CR/DR."""
    text = (raw or "").strip().replace(" ", " ").replace("€", "").replace("EUR", "")
    if not text:
        return None
    sign = 1
    low = text.lower()
    if low.endswith("dr") or low.endswith("χρ"):
        sign, text = -1, text[:-2]
    elif low.endswith("cr") or low.endswith("πι"):
        text = text[:-2]
    text = text.strip()
    if text.startswith("(") and text.endswith(")"):
        sign, text = -sign, text[1:-1]
    if text.endswith("-"):
        sign, text = -sign, text[:-1]
    if text.startswith("-"):
        sign, text = -sign, text[1:]
    elif text.startswith("+"):
        text = text[1:]
    text = text.replace(" ", "").replace("'", "").replace("’", "")
    if decimal == "comma":
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")
    if not re.fullmatch(r"\d{1,13}(\.\d{1,6})?", text):
        return None  # also no huge numbers: int() would raise past 4,300 digits (S7.3)
    whole, _, frac = text.partition(".")
    frac = (frac + "000")[:3]  # "25" and "25.5" are amounts too
    cents = int(whole) * 100 + int(frac[:2]) + (1 if int(frac[2]) >= 5 else 0)
    if cents > MAX_AMOUNT_CENTS:
        return None
    return sign * cents

"""Read a Bank of Cyprus 1bank statement export (CSV or OFX) into normalised rows.

Text only: the stdlib `csv` module and a small tag reader for OFX. Nothing in the file is
executed or evaluated. Contract: docs/own-data.md.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date

from app.categorise.rules import normalise
from app.importer.values import (
    DATE_FORMATS,
    detect_date_format,
    detect_decimal,
    parse_amount,
    parse_date,
)

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 50_000
ALLOWED_EXT = (".csv", ".txt", ".ofx", ".qfx")
ENCODINGS = ("utf-8-sig", "utf-8", "cp1253", "latin-1")
FIELDS = (
    "date",
    "description",
    "amount",
    "debit",
    "credit",
    "balance",
    "counterparty",
    "account",
    "currency",
)
PRESET = "boc_1bank"

# Header aliases (normalised: lower case, no accents), Greek and English, as 1bank labels them
# in either language. The first matching column wins; "date" prefers a transaction date.
ALIASES: dict[str, tuple[str, ...]] = {
    "date": (
        "ημερομηνια συναλλαγησ", "ημερομηνια", "ημ/νια", "ημ. συναλλαγησ", "ημερ.",
        "transaction date", "posting date", "booking date", "date", "ημερομηνια αξιασ",
        "value date",
    ),
    "description": (
        "περιγραφη", "αιτιολογια", "λεπτομερειεσ", "description", "details", "narrative",
        "transaction details", "particulars", "reference", "αναφορα",
    ),
    "amount": ("ποσο συναλλαγησ", "ποσο", "amount", "transaction amount"),
    "debit": ("χρεωση", "χρεωσεισ", "χρεωση (eur)", "αναληψη", "debit", "debits", "withdrawal",
              "money out", "paid out"),
    "credit": ("πιστωση", "πιστωσεισ", "πιστωση (eur)", "καταθεση", "credit", "credits",
               "deposit", "money in", "paid in"),
    "balance": ("υπολοιπο", "λογιστικο υπολοιπο", "balance", "running balance",
                "ledger balance", "book balance"),
    "counterparty": ("δικαιουχοσ", "αντισυμβαλλομενοσ", "εντολεασ", "beneficiary",
                     "counterparty", "payee", "payer", "beneficiary name"),
    "account": ("λογαριασμοσ", "αρ. λογαριασμου", "iban", "account", "account number"),
    "currency": ("νομισμα", "currency", "ccy"),
}  # fmt: skip


class StatementError(Exception):
    def __init__(self, status: int, en: str, el: str) -> None:
        super().__init__(en)
        self.status, self.en, self.el = status, en, el


@dataclass
class Row:
    date: date
    description: str
    amount_cents: int
    balance_cents: int | None = None
    counterparty: str = ""
    currency: str = "EUR"
    account: str = ""


@dataclass
class Warning_:
    code: str
    en: str
    el: str


@dataclass
class Parsed:
    format: str  # csv | ofx
    encoding: str = "utf-8"
    delimiter: str = ","
    headers: list[str] = field(default_factory=list)
    mapping: dict[str, str | None] = field(default_factory=dict)
    date_format: str = "dd/mm/yyyy"
    decimal: str = "comma"
    rows: list[Row] = field(default_factory=list)
    skipped: int = 0
    warnings: list[Warning_] = field(default_factory=list)
    looks_like_boc: bool = False
    account_id: str | None = None  # from the file (OFX ACCTID or an account column)
    account_kind: str | None = None  # current | savings | card (OFX)
    ledger_balance_cents: int | None = None  # OFX LEDGERBAL


# ---- Entry ----------------------------------------------------------------------------
def check_file(name: str, data: bytes) -> str:
    """The format from the file name and content; raises StatementError for the wrong file."""
    if len(data) > MAX_BYTES:
        raise StatementError(
            413, "The file is larger than 5 MB.", "Το αρχείο είναι μεγαλύτερο από 5 MB."
        )
    lower = (name or "").lower()
    if not lower.endswith(ALLOWED_EXT):
        raise StatementError(
            415,
            "Upload the CSV or OFX file you exported from 1bank.",
            "Ανεβάστε το αρχείο CSV ή OFX που εξαγάγατε από το 1bank.",
        )
    if not data.strip():
        raise StatementError(422, "The file is empty.", "Το αρχείο είναι κενό.")
    if b"\x00" in data[:4096]:
        raise StatementError(
            415,
            "This looks like a binary file (e.g. Excel). Export CSV or OFX from 1bank instead.",
            "Φαίνεται δυαδικό αρχείο (π.χ. Excel). Εξαγάγετε CSV ή OFX από το 1bank.",
        )
    head = data[:2048].lstrip().upper()
    if lower.endswith((".ofx", ".qfx")) or head.startswith(b"OFXHEADER") or b"<OFX>" in head:
        return "ofx"
    return "csv"


def decode(data: bytes) -> tuple[str, str]:
    for enc in ENCODINGS:
        try:
            text = data.decode(enc)
        except UnicodeDecodeError:
            continue
        return text, enc
    return data.decode("latin-1", errors="replace"), "latin-1"


def parse(
    name: str,
    data: bytes,
    mapping: dict[str, str | None] | None = None,
    date_format: str | None = None,
    decimal: str | None = None,
) -> Parsed:
    fmt = check_file(name, data)
    text, enc = decode(data)
    try:
        parsed = parse_ofx(text) if fmt == "ofx" else parse_csv(text, mapping, date_format, decimal)
    except csv.Error as e:  # e.g. a field over the csv module's 128 KB limit (S7.3)
        raise StatementError(
            422,
            "This file couldn't be read as a statement. Export CSV or OFX from 1bank again.",
            "Το αρχείο δεν διαβάζεται ως κίνηση λογαριασμού. Εξαγάγετε ξανά CSV ή OFX από το 1bank.",
        ) from e
    parsed.encoding = enc
    if not parsed.rows:
        raise StatementError(
            422,
            "No transactions could be read from this file. Check the columns below or export "
            "again from 1bank.",
            "Δεν βρέθηκαν συναλλαγές στο αρχείο. Ελέγξτε τις στήλες ή εξαγάγετε ξανά από το 1bank.",
        )
    if len(parsed.rows) > MAX_ROWS:
        raise StatementError(
            413,
            f"The file has more than {MAX_ROWS:,} transactions. Export a shorter period.",
            f"Το αρχείο έχει πάνω από {MAX_ROWS:,} συναλλαγές. Εξαγάγετε μικρότερη περίοδο.".replace(
                ",", "."
            ),
        )
    if parsed.skipped:
        parsed.warnings.append(
            Warning_(
                "skipped_rows",
                f"{parsed.skipped} row(s) had no valid date or amount and were skipped.",
                f"{parsed.skipped} γραμμή(ές) χωρίς έγκυρη ημερομηνία ή ποσό παραλείφθηκαν.",
            )
        )
    if not parsed.looks_like_boc:
        parsed.warnings.append(
            Warning_(
                "not_boc",
                "This file doesn't look like a Bank of Cyprus 1bank export. Check the preview "
                "carefully before you import it.",
                "Το αρχείο δεν μοιάζει με εξαγωγή του 1bank της Τράπεζας Κύπρου. Ελέγξτε "
                "προσεκτικά την προεπισκόπηση πριν το εισαγάγετε.",
            )
        )
    currencies = {r.currency for r in parsed.rows}
    if currencies - {"EUR"}:
        parsed.warnings.append(
            Warning_(
                "currency",
                "Some transactions aren't in euro; Pyxis treats every amount as EUR.",
                "Ορισμένες συναλλαγές δεν είναι σε ευρώ· η Pyxis θεωρεί όλα τα ποσά σε EUR.",
            )
        )
    return parsed


# ---- CSV ------------------------------------------------------------------------------
def _sniff_delimiter(lines: list[str]) -> str:
    best, best_score = ",", -1.0
    for d in (";", ",", "\t", "|"):
        counts = [len(next(csv.reader([ln], delimiter=d))) for ln in lines if ln.strip()]
        if not counts:
            continue
        common = max(set(counts), key=counts.count)
        if common < 2:
            continue
        score = counts.count(common) * common
        if score > best_score:
            best, best_score = d, score
    return best


def _norm_header(h: str) -> str:
    return re.sub(r"\s+", " ", normalise(h).strip().strip('"').strip())


def _match_header(cells: list[str]) -> dict[str, str | None]:
    norm = [_norm_header(c) for c in cells]
    out: dict[str, str | None] = dict.fromkeys(FIELDS)
    used: set[int] = set()
    for fld in FIELDS:
        for alias in ALIASES[fld]:
            idx = next((i for i, h in enumerate(norm) if i not in used and h == alias), None)
            if idx is None:
                idx = next(
                    (i for i, h in enumerate(norm) if i not in used and h.startswith(alias)),
                    None,
                )
            if idx is not None:
                out[fld] = cells[idx].strip()
                used.add(idx)
                break
    return out


def _score(m: dict[str, str | None]) -> int:
    has_amount = m["amount"] or (m["debit"] and m["credit"]) or m["debit"] or m["credit"]
    return (
        (3 if m["date"] else 0)
        + (3 if has_amount else 0)
        + (1 if m["description"] else 0)
        + (1 if m["balance"] else 0)
    )


def parse_csv(
    text: str,
    mapping: dict[str, str | None] | None = None,
    date_format: str | None = None,
    decimal: str | None = None,
) -> Parsed:
    lines = text.splitlines()
    delim = _sniff_delimiter(lines[:40])
    table = [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    # The header row: the best-scoring row in the first 15 (1bank puts account details above).
    header_idx, header_map = 0, dict.fromkeys(FIELDS)
    best = -1
    for i, row in enumerate(table[:15]):
        m = _match_header(row)
        if _score(m) > best:
            best, header_idx, header_map = _score(m), i, m
    if best < 6 and not mapping:
        raise StatementError(
            422,
            "Couldn't find the date and amount columns. Is this the CSV export from 1bank?",
            "Δεν βρέθηκαν οι στήλες ημερομηνίας και ποσού. Είναι η εξαγωγή CSV από το 1bank;",
        )
    headers = [h.strip() for h in table[header_idx]] if table else []
    parsed = Parsed(format="csv", delimiter=delim, headers=headers)
    m = dict(header_map)
    if mapping:
        for k, v in mapping.items():
            if k in FIELDS:
                m[k] = v if v in headers else None
    if not m["date"] or not (m["amount"] or m["debit"] or m["credit"]):
        raise StatementError(
            422,
            "Pick the date column and an amount column (or debit and credit).",
            "Επιλέξτε τη στήλη ημερομηνίας και μια στήλη ποσού (ή χρέωση και πίστωση).",
        )
    if m["amount"]:
        m["debit"] = m["credit"] = None
    parsed.mapping = m
    col = {k: headers.index(v) for k, v in m.items() if v}
    body = [r for r in table[header_idx + 1 :] if any(c.strip() for c in r)]

    def cell(r: list[str], k: str) -> str:
        i = col.get(k)
        return r[i].strip() if i is not None and i < len(r) else ""

    date_samples = [cell(r, "date") for r in body[:300]]
    parsed.date_format = (
        date_format if date_format in DATE_FORMATS else detect_date_format(date_samples)
    )
    amount_samples = [
        cell(r, k) for r in body[:300] for k in ("amount", "debit", "credit", "balance")
    ]
    parsed.decimal = decimal if decimal in ("comma", "point") else detect_decimal(amount_samples)

    head_text = normalise(
        " ".join(headers) + " " + " ".join(" ".join(r) for r in table[:header_idx])
    )
    parsed.looks_like_boc = bool(
        re.search(r"bank of cyprus|τραπεζα κυπρου|1bank|boc", head_text)
        or re.search(r"cy\d{2}\s?0{0,1}002", head_text)
        or (
            re.search(r"ημερομηνια|date", head_text)
            and re.search(r"χρεωση|debit", head_text)
            and re.search(r"πιστωση|credit", head_text)
            and re.search(r"υπολοιπο|balance", head_text)
        )
    )
    # Account number written above the header (e.g. "Λογαριασμός: 357012345678").
    acct = re.search(r"(?:λογαριασμ\w*|account)[^\d]{0,20}(\d[\d -]{5,30}\d)", head_text)
    if acct:
        parsed.account_id = re.sub(r"\D", "", acct.group(1))[-12:]

    for n, r in enumerate(body):
        if n >= MAX_ROWS + 1:
            break
        d = parse_date(cell(r, "date"), parsed.date_format)
        amount = _row_amount(cell, r, parsed.decimal)
        if d is None or amount is None:
            parsed.skipped += 1
            continue
        bal = cell(r, "balance")
        parsed.rows.append(
            Row(
                date=d,
                description=cell(r, "description")[:500],
                amount_cents=amount,
                balance_cents=parse_amount(bal, parsed.decimal) if bal else None,
                counterparty=cell(r, "counterparty")[:200],
                currency=(cell(r, "currency") or "EUR").upper()[:3],
                account=cell(r, "account")[:64],
            )
        )
    return parsed


def _row_amount(cell, r: list[str], decimal: str) -> int | None:
    single = cell(r, "amount")
    if single:
        return parse_amount(single, decimal)
    debit, credit = cell(r, "debit"), cell(r, "credit")
    d = parse_amount(debit, decimal) if debit else None
    c = parse_amount(credit, decimal) if credit else None
    if d is None and c is None:
        return None
    return (c or 0) - abs(d or 0) if (d or c) else 0


# ---- OFX ------------------------------------------------------------------------------
def _ofx_value(block: str, tag: str) -> str:
    m = re.search(rf"<{tag}>([^<\r\n]*)", block, re.IGNORECASE)
    return m.group(1).strip() if m else ""


def _ofx_date(raw: str) -> date | None:
    m = re.match(r"(\d{4})(\d{2})(\d{2})", raw or "")
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def parse_ofx(text: str) -> Parsed:
    parsed = Parsed(format="ofx", date_format="yyyymmdd", decimal="point")
    upper = text.upper()
    parsed.account_kind = "card" if "<CCSTMTRS>" in upper or "<CCACCTFROM>" in upper else None
    acct_type = _ofx_value(text, "ACCTTYPE").upper()
    if acct_type in ("SAVINGS", "MONEYMRKT"):
        parsed.account_kind = "savings"
    elif acct_type == "CREDITLINE":
        parsed.account_kind = "card"
    elif acct_type and not parsed.account_kind:
        parsed.account_kind = "current"
    acct = _ofx_value(text, "ACCTID")
    parsed.account_id = re.sub(r"[^\w]", "", acct)[-24:] or None
    bank_id = _ofx_value(text, "BANKID") + " " + _ofx_value(text, "ORG") + " " + acct
    parsed.looks_like_boc = bool(
        re.search(r"bank of cyprus|\bboc\b|bcyp|0002|cy\d{2}0{0,1}002", bank_id, re.IGNORECASE)
    )
    currency = (_ofx_value(text, "CURDEF") or "EUR").upper()[:3]
    ledger = re.search(
        r"<LEDGERBAL>(.*?)(?:</LEDGERBAL>|<AVAILBAL>|</STMTRS>|$)", text, re.I | re.S
    )
    if ledger:
        parsed.ledger_balance_cents = parse_amount(_ofx_value(ledger.group(1), "BALAMT"), "point")
    blocks = re.findall(
        r"<STMTTRN>(.*?)(?:</STMTTRN>|(?=<STMTTRN>)|(?=</BANKTRANLIST>))",
        text,
        re.IGNORECASE | re.DOTALL,
    )
    for b in blocks[: MAX_ROWS + 1]:
        d = _ofx_date(_ofx_value(b, "DTPOSTED") or _ofx_value(b, "DTUSER"))
        amount = parse_amount(_ofx_value(b, "TRNAMT"), "point")
        if d is None or amount is None:
            parsed.skipped += 1
            continue
        name, memo = _ofx_value(b, "NAME"), _ofx_value(b, "MEMO")
        desc = name if not memo or memo == name else (f"{name} {memo}".strip())
        parsed.rows.append(
            Row(
                date=d,
                description=_unescape(desc)[:500],
                amount_cents=amount,
                counterparty=_unescape(name)[:200],
                currency=currency,
            )
        )
    parsed.headers = ["DTPOSTED", "NAME", "MEMO", "TRNAMT"]
    parsed.mapping = {
        "date": "DTPOSTED",
        "description": "NAME",
        "amount": "TRNAMT",
        "debit": None,
        "credit": None,
        "balance": None,
        "counterparty": None,
        "account": None,
        "currency": None,
    }
    return parsed


def _unescape(s: str) -> str:
    return s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").strip()

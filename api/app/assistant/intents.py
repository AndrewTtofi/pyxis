"""Bilingual (English / Greek) rules NLU: normalise, parse amounts, dates and instalments, pick an intent.

Everything here is pure (no database), so it is cheap to unit-test. Patterns are written against
the *normalised* text: lower case, Greek accents and diaeresis removed, final sigma folded to σ.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.forecast.engine import HORIZON_DAYS


# ---- Normalisation ----------------------------------------------------------------------
def normalise(text: str) -> str:
    """Lower case, no accents (ά → α, ϊ → ι), ς → σ, single spaces."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    plain = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    plain = plain.replace("ς", "σ").replace("’", "'").replace(";", "?")  # Greek question mark
    return " ".join(plain.split())


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text) is not None


# ---- Number words ----------------------------------------------------------------------
SMALL_WORDS: dict[str, int] = {
    # English
    "one": 1, "a": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
    "fifty": 50,
    # Greek (normalised)
    "ενα": 1, "μια": 1, "ενασ": 1, "δυο": 2, "τρεισ": 3, "τρια": 3,
    "τεσσερισ": 4, "τεσσερα": 4, "πεντε": 5, "εξι": 6, "επτα": 7, "εφτα": 7, "οκτω": 8,
    "οχτω": 8, "εννεα": 9, "εννια": 9, "δεκα": 10, "εντεκα": 11, "δωδεκα": 12,
    "δεκαπεντε": 15, "εικοσι": 20, "πενηντα": 50,
}  # fmt: skip
HUNDRED_WORDS: dict[str, int] = {
    "εκατο": 100, "εκατον": 100, "διακοσια": 200, "τριακοσια": 300, "τετρακοσια": 400,
    "πεντακοσια": 500, "εξακοσια": 600, "επτακοσια": 700, "εφτακοσια": 700,
    "οκτακοσια": 800, "οχτακοσια": 800, "εννιακοσια": 900, "hundred": 100,
}  # fmt: skip
THOUSAND = r"(?:thousand|grand|χιλιαδεσ|χιλιαδα)"


def word_amount(text: str) -> int | None:
    """Euros written in words: "three thousand", "τρεις χιλιάδες", "χίλια", "πεντακόσια"."""
    m = re.search(rf"\b(\w+)\s+{THOUSAND}\b", text)
    if m and (m.group(1) in SMALL_WORDS or (m.group(1).isdecimal() and len(m.group(1)) <= 7)):
        n = SMALL_WORDS.get(m.group(1)) or int(m.group(1))
        return n * 1000
    if _has(r"\bχιλια\b", text):
        return 1000
    for word, value in HUNDRED_WORDS.items():
        if word != "hundred" and _has(rf"\b{word}\b", text):
            return value
    m = re.search(r"\b(\w+)\s+hundred\b", text)
    if m and m.group(1) in SMALL_WORDS:
        return SMALL_WORDS[m.group(1)] * 100
    return None


def small_number(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return SMALL_WORDS.get(token)


# ---- Amounts ---------------------------------------------------------------------------
# The largest amount the endpoints behind the assistant accept (afford check, what-ifs: €10m).
# Anything larger is not read as money, so no reply or button carries an amount the API would
# reject, or one too large for exact arithmetic (S7.4).
MAX_AMOUNT_CENTS = 1_000_000_000
CURRENCY_AFTER = r"(?:€|eur\b|euros?\b|ευρω\b|ευρο\b)"
_NUM = r"(\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,](\d{1,2})(?!\d))?"
_AMOUNT_RE = re.compile(
    rf"(€\s*)?{_NUM}\s*(k\b|χιλ\b\.?|{THOUSAND})?\s*({CURRENCY_AFTER})?",
)
# A number followed by these is a count or a date, not money.
_NOT_MONEY_AFTER = re.compile(
    r"^\s*(?:monthly\s+|μηνιαιεσ\s+)?(?:payments?|instalments?|installments?|parts?|times|months?|"
    r"weeks?|days?|years?|δοσεισ|δοσ|μηνεσ|μηνα|μερεσ|ημερεσ|εβδομαδεσ|χρονια|φορεσ|κομματια|"
    r"st\b|nd\b|rd\b|th\b|ησ\b|η\b)"
)


@dataclass
class _Cand:
    cents: int
    marked: bool  # had a currency sign, "k" or "thousand"
    pos: int


def parse_amount(text: str) -> int | None:
    """Money in the (normalised) text, in cents: "€3,000", "3.000 ευρώ", "3k", "€1.5k"."""
    cands: list[_Cand] = []
    for m in _AMOUNT_RE.finditer(text):
        euro_before, whole, decimals, mult, euro_after = m.groups()
        tail = text[m.end(3) if decimals else m.end(2) :]
        head = text[: m.start(2)].split()
        next_tok = (re.findall(r"\w+", tail) or [""])[0]
        if not (mult or euro_before or euro_after) and (
            _NOT_MONEY_AFTER.match(tail)
            or next_tok in MONTH_TOKENS
            or next_tok == "may"
            or (head and head[-1] in MONTH_TOKENS)
        ):
            continue
        digits = re.sub(r"[.,]", "", whole)
        if len(digits) > 12:
            continue  # far beyond MAX_AMOUNT_CENTS; also keeps int() cheap
        cents = int(digits) * 100 + (int(decimals.ljust(2, "0")) if decimals else 0)
        if mult:
            cents *= 1000
        marked = bool(mult or euro_before or euro_after)
        # A bare four-digit year is not money ("June 2027").
        if not marked and 1900 <= int(digits) <= 2100 and not decimals and "," not in whole:
            continue
        if not 0 < cents <= MAX_AMOUNT_CENTS:
            continue
        cands.append(_Cand(cents, marked, m.start()))
    marked = [c for c in cands if c.marked]
    if marked:
        return marked[0].cents
    words = word_amount(text)
    if words and words * 100 <= MAX_AMOUNT_CENTS:
        return words * 100
    plain = [c for c in cands if c.cents >= 1000]  # a bare number under €10 is rarely money
    return max(plain, key=lambda c: c.cents).cents if plain else None


# ---- Instalments ------------------------------------------------------------------------
_INSTALMENT_RE = re.compile(
    r"(?:\b(?:in|into|over|σε)\s+)?\b(\d{1,2}|\w+)\s+(?:monthly\s+|equal\s+|μηνιαιεσ\s+|ισεσ\s+)?"
    r"(?:payments|instalments|installments|parts|δοσεισ|κομματια)\b"
)
_OVER_MONTHS_RE = re.compile(r"\bover\s+(\d{1,2}|\w+)\s+months\b")
_SPLIT_RE = re.compile(r"\b(?:split|spread|χωρισμεν\w*|μοιρασμεν\w*)\b.*?\b(\d{1,2}|\w+)\b")


def parse_instalments(text: str) -> int | None:
    for rx in (_INSTALMENT_RE, _OVER_MONTHS_RE):
        m = rx.search(text)
        if m:
            n = small_number(m.group(1))
            if n and 1 <= n <= 12:
                return n
    m = re.search(r"\b(?:split|spread)\b(?:\s+it)?\s+(?:in|into|over)\s+(\d{1,2}|\w+)\b", text)
    if m:
        n = small_number(m.group(1))
        if n and 1 <= n <= 12:
            return n
    return None


# ---- Months and dates -------------------------------------------------------------------
MONTH_TOKENS: dict[str, int] = {}
_EN = [
    ("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"), ("may", None),
    ("june", "jun"), ("july", "jul"), ("august", "aug"), ("september", "sep"),
    ("october", "oct"), ("november", "nov"), ("december", "dec"),
]  # fmt: skip
_EL = [
    ("ιανουαριοσ ιανουαριο ιανουαριου ιαν γεναρησ γεναρη"),
    ("φεβρουαριοσ φεβρουαριο φεβρουαριου φεβ φλεβαρησ φλεβαρη"),
    ("μαρτιοσ μαρτιο μαρτιου μαρ μαρτησ μαρτη"),
    ("απριλιοσ απριλιο απριλιου απρ απριλησ απριλη"),
    ("μαιοσ μαιο μαιου μαησ μαη"),
    ("ιουνιοσ ιουνιο ιουνιου ιουν ιουνησ ιουνη"),
    ("ιουλιοσ ιουλιο ιουλιου ιουλ ιουλησ ιουλη"),
    ("αυγουστοσ αυγουστο αυγουστου αυγ"),
    ("σεπτεμβριοσ σεπτεμβριο σεπτεμβριου σεπ σεπτ σεπτεμβρησ σεπτεμβρη"),
    ("οκτωβριοσ οκτωβριο οκτωβριου οκτ οκτωβρησ οκτωβρη"),
    ("νοεμβριοσ νοεμβριο νοεμβριου νοε νοεμβρησ νοεμβρη"),
    ("δεκεμβριοσ δεκεμβριο δεκεμβριου δεκ δεκεμβρησ δεκεμβρη"),
]
for _i, (_full, _abbr) in enumerate(_EN, start=1):
    if _full != "may":
        MONTH_TOKENS[_full] = _i
    if _abbr:
        MONTH_TOKENS[_abbr] = _i
MONTH_TOKENS["sept"] = 9
for _i, _forms in enumerate(_EL, start=1):
    for _f in _forms.split():
        MONTH_TOKENS[_f] = _i


def _first_of(month: int, today: date) -> date:
    """The next 1st of `month` on or after this month; the current month means today."""
    if month == today.month:
        return today
    year = today.year if month > today.month else today.year + 1
    return date(year, month, 1)


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    year, month = d.year + m // 12, m % 12 + 1
    return date(year, month, 1)


@dataclass
class When:
    date: date
    month_only: bool  # "in January" (start of the month) rather than an exact day


def parse_when(text: str, today: date) -> When | None:
    """A month ("January", "τον Ιανουάριο", "Ιαν"), a day + month, or a relative date."""
    tokens = re.findall(r"[\wά-ω]+", text)
    for i, tok in enumerate(tokens):
        month = MONTH_TOKENS.get(tok)
        if month is None and tok == "may":
            prev = tokens[i - 1] if i else ""
            nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
            if prev in ("in", "by", "until", "till", "before", "from", "of", "on", "next") or (
                nxt.isdigit()
            ):
                month = 5
        if month is None:
            continue
        # "15 January" / "January 15" / "15 Ιανουαρίου"
        day_tok = None
        if i and tokens[i - 1].isdigit() and 1 <= int(tokens[i - 1]) <= 31:
            day_tok = int(tokens[i - 1])
        elif i + 1 < len(tokens) and tokens[i + 1].isdigit() and 1 <= int(tokens[i + 1]) <= 31:
            day_tok = int(tokens[i + 1])
        start = _first_of(month, today)
        if day_tok:
            try:
                exact = date(start.year, month, day_tok)
            except ValueError:
                exact = None
            if exact and exact < today:
                exact = date(exact.year + 1, month, day_tok)
            if exact:
                return When(exact, False)
        return When(start, start != today)
    if _has(r"\b(today|now|right now|σημερα|τωρα)\b", text):
        return When(today, False)
    if _has(r"\b(tomorrow|αυριο)\b", text):
        return When(today + timedelta(days=1), False)
    if _has(r"\bnext week\b|\b(την )?(επομενη|αλλη) εβδομαδα\b", text):
        return When(today + timedelta(days=7), False)
    if _has(r"\bnext month\b|\b(τον )?(επομενο|αλλο) μηνα\b", text):
        return When(add_months(today, 1), True)
    m = re.search(r"\b(?:in|σε)\s+(\d{1,2}|\w+)\s+(months?|μηνεσ|μηνα)\b", text)
    if m:
        n = small_number(m.group(1))
        if n:
            return When(add_months(today, n), True)
    m = re.search(r"\b(?:in|σε)\s+(\d{1,2}|\w+)\s+(weeks?|εβδομαδεσ)\b", text)
    if m:
        n = small_number(m.group(1))
        if n:
            return When(today + timedelta(days=7 * n), False)
    return None


def horizon_end(today: date) -> date:
    return today + timedelta(days=HORIZON_DAYS - 1)


# ---- Categories (personal) and purchase items -------------------------------------------
CATEGORY_PATTERNS: dict[str, str] = {
    "eating_out": r"eat(ing)? out|restaurant|dining|take ?away|takeout|food delivery|wolt|foody|"
    r"φαγητο εξω|τρωω εξω|τρωμε εξω|εστιατορι|ταβερν|ντελιβερι|delivery|φαστ φουντ",
    "groceries": r"grocer|supermarket|super market|σουπερ ?μαρκετ|τροφιμα",
    "housing": r"\brent\b|housing|ενοικι|στεγαση",
    "transport": r"transport|fuel|petrol|\bgas\b|taxi|\bbus\b|μετακινησ|βενζιν|καυσιμ|ταξι|"
    r"λεωφορει|συγκοινων",
    "bills": r"\bbills?\b|utilit|electric|water bill|phone bill|internet|"
    r"λογαριασμ(οι|ουσ|ων|ο)\b|ρευμα|ηλεκτρ|\bνερο\b|τηλεφων",
    "health": r"health|pharmac|doctor|medical|dentist|υγει|φαρμακ|γιατρ|οδοντιατρ",
    "shopping": r"shopping|clothes|ψωνια|ρουχα",
    "leisure": r"leisure|entertainment|cinema|going out|ψυχαγωγ|διασκεδ|σινεμα|εξοδουσ",
}

ITEMS: list[tuple[str, str, str]] = [
    # (normalised pattern, English label, Greek label)
    (r"\bovens?\b|φουρν(ο|οσ|ου|οι|ουσ)\b", "Oven", "Φούρνος"),
    (r"coffee machine|espresso|καφετιερ|μηχανη καφε", "Coffee machine", "Μηχανή καφέ"),
    (r"\bmixer|ζυμωτ|μιξερ|κνεαντ", "Mixer", "Ζυμωτήριο"),
    (r"\bvan\b|φορτηγακι|βαν\b", "Van", "Φορτηγάκι"),
    (r"\bcar\b|αυτοκινητ|αμαξι", "Car", "Αυτοκίνητο"),
    (r"fridge|freezer|ψυγει|καταψυκτ", "Fridge", "Ψυγείο"),
    (r"laptop|computer|λαπτοπ|υπολογιστ", "Laptop", "Υπολογιστής"),
    (r"\bphone\b|κινητο", "Phone", "Κινητό"),
    (r"display case|showcase|βιτριν", "Display case", "Βιτρίνα"),
    (r"\bsign\b|ταμπελ|επιγραφ", "New sign", "Ταμπέλα"),
    (r"holiday|vacation|trip|διακοπ|ταξιδι", "Holiday", "Διακοπές"),
    (r"wedding|γαμο", "Wedding", "Γάμος"),
    (r"\bhouse\b|\bhome\b|σπιτι", "Home", "Σπίτι"),
    (r"equipment|machine|εξοπλισμ|μηχανημα", "Equipment", "Εξοπλισμός"),
    (r"renovat|refurb|ανακαινισ", "Renovation", "Ανακαίνιση"),
    (r"\bstaff\b|employee|hire|προσλη|υπαλληλ", "New hire", "Πρόσληψη"),
]


def detect_category(text: str) -> str | None:
    for key, pattern in CATEGORY_PATTERNS.items():
        if _has(pattern, text):
            return key
    return None


def detect_item(text: str) -> tuple[str, str] | None:
    for pattern, en, el in ITEMS:
        if _has(pattern, text):
            return en, el
    return None


_GOAL_NAME_EN = re.compile(
    r"\bfor\s+(?:a\s+|an\s+|the\s+|my\s+|our\s+)?(.+?)(?:\s+(?:by|until|before|in)\b|[?.!,]|$)",
    re.IGNORECASE,
)
_GOAL_NAME_EL = re.compile(
    r"\bγια\s+(?:ένα\s+|ενα\s+|μια\s+|μία\s+|το\s+|τη\s+|την\s+|τον\s+|τα\s+|τις\s+)?(.+?)"
    r"(?:\s+(?:μέχρι|μεχρι|έως|εως|ως|ώς|τον|την|το)\b|[;?.!,]|$)",
    re.IGNORECASE,
)


def goal_name(raw: str, lang: str) -> str | None:
    """What the user is saving for, from the original text (keeps case and accents)."""
    item = detect_item(normalise(raw))
    if item:
        return item[1] if lang == "el" else item[0]
    for rx in (_GOAL_NAME_EL, _GOAL_NAME_EN):
        m = rx.search(raw)
        if m:
            name = re.sub(r"[€\d.,]+\s*(?:ευρώ|ευρω|euros?)?", "", m.group(1)).strip(" -")
            if 1 <= len(name) <= 60:
                return name[:1].upper() + name[1:]
    return None


# ---- Intents ---------------------------------------------------------------------------
BUSINESS_INTENTS = (
    "overview", "lowest_point", "cash_today", "receivables", "bills_due", "vat", "plan",
    "approve_all", "run_agents", "afford", "what_if", "financing", "brief", "grow",
    "payment_status",
    "jinius_invite", "jinius_tenders", "jinius_shop",
    "einvoice", "utility_bills", "payroll",
    "opportunities", "inventory", "staff_pyxis",
)  # fmt: skip
PERSONAL_INTENTS = (
    "p_overview", "p_spending", "p_category", "p_subscriptions", "p_savings", "p_safety_net",
    "p_goals", "p_invest", "p_goal_create", "p_afford", "p_bills",
    "marketplace", "checkout", "big_goal",
)  # fmt: skip
# Both sides: cost cuts (cheaper same-quality suppliers) and price comparison.
OFFERS_INTENTS = ("offers_savings", "offers_search")
# Both sides: smart loans (app/loans): a pre-approval quote and the application's status.
LOAN_INTENTS = ("loan_quote", "loan_status")
GENERAL_INTENTS = (
    "greeting", "thanks", "help", "switch_workspace", "unknown", "next_actions",
)  # fmt: skip
# Both sides: what the business or household owes Nicosia Municipality.
CITY_INTENTS = ("city_fees", "city_weather")

P = {
    # Inventory (app/inventory): "what needs servicing?", "do I need to reorder flour?",
    # "should I replace the oven?", "τι χρειάζεται συντήρηση;", "να αλλάξω τον φούρνο;"
    "inventory": r"\bneeds? servic|\bservic(e|ing) (due|my|the)\b|\bmaintenance\b|\breorder|"
    r"\b(order|buy) more (flour|semolina|butter|eggs|sugar|boxes)\b|"
    r"\brun(ning)? out of (flour|semolina|butter|eggs|sugar|boxes|stock)\b|\binventory\b|"
    r"\b(stock|equipment) (levels?|left|check)\b|\bmy (stock|equipment)\b|\bwarranty\b|"
    r"\breplac\w* (the |my )?(oven|mixer|fridge|van|proofer|proofing|pos|terminal|equipment)\b|"
    r"\bnew (oven|mixer|fridge|van)\b.*\b(need|should|time)\b|"
    r"συντηρησ|\bσερβισ|αναπαραγγελ|ξαναπαραγγειλ|παραγγειλ\w* (ξανα )?(αλευρ|σιμιγδαλ|βουτυρ|αυγ|ζαχαρ|κουτι)|"
    r"\bαποθεμα|\bεξοπλισμ|\bεγγυησ|"
    r"(αλλαξω|αντικαταστησω|αντικατασταση|αλλαγη) (τον |το |τη |την )?(φουρν|ζυμωτ|ψυγει|βαν|θαλαμ|τερματικ)",
    # Smart loans (app/loans): "how's my loan application?", "τι έγινε με την αίτηση δανείου;"
    "loan_status": r"\b(loan|pre-?approval) application|\bmy application\b|"
    r"\bhow('s| is) my (loan|application)\b|\bdid the bank (answer|decide|reply)\b|"
    r"\bαιτησ\w* (μου )?(για )?(δανει|προεγκρισ)|\b(τι εγινε|πωσ παει) (με )?(την |τη )?αιτηση",
    # "Can I get a loan for a €2,500 laptop?", "pre-approve me", "Μπορώ να πάρω δάνειο για…"
    "loan_quote": r"\bpre-?approv|\b(get|take|need|want)( out)? (a )?loan (for|to buy)\b|"
    r"\b(loan|borrow\w*) for (a|an|the|my)\b|\bcan i (get|borrow|take)( out)? (a )?loan\b|"
    r"\bπροεγκρι|\bδανει\w* για\b|\b(παρω|παρουμε|παρει) δανειο\b",
    # Funding advisor (app/funding): "should I pay cash for the oven?", "cash or loan?",
    # «να πληρώσω τον φούρνο μετρητά;», «μετρητά ή δάνειο;»
    "funding": r"\b(pay|paying|buy|buying)\b.*\b(in |with |by )?cash\b|\bcash or (a |take a |get a )?loan\b|"
    r"\bloan or (pay )?cash\b|\bshould i (borrow|finance|take a loan)\b|\bkeep (my|the) cash\b|"
    r"\bμετρητ\w*.*\b(η|ή) (με )?δανει|\bδανει\w*.*\b(η|ή) (με )?μετρητ|\bπληρωσω\b.*\bμετρητ|"
    r"\bμετρητ\w*.*\bπληρωσω\b|\bνα (παρω|παρουμε) δανειο (η|ή)\b",
    # Hiring planner: "can I hire someone?", "should I hire a baker?", «μπορώ να προσλάβω κάποιον;»
    "hire": r"\b(hire|hiring|recruit\w*|take on)\b.*\b(someone|somebody|a |an |baker|staff|employee|person|people)|"
    r"\b(can|could|should) (i|we) (hire|recruit)\b|\b(new|second|extra) (baker|employee|member of staff)\b|"
    r"\bπροσλαβ\w*|\bπροσληψ\w*|\b(νεο|δευτερο) (υπαλληλο|αρτοποιο|ατομο)",
    # "How do I grow without running out of cash?", «πώς να μεγαλώσω χωρίς να μείνω από μετρητά;»
    "grow_cash": r"\bgrow\w*\b.*\b(without|not)\b.*\b(cash|money)\b|\b(run|running) out of (cash|money)\b.*\bgrow|"
    r"\b(αναπτυ\w*|μεγαλωσ\w*)\b.*\bχωρισ\b.*\b(μετρητ|λεφτ|χρηματ)",
    # The active guided plan (app/plans_guided): "what's next?", «ποιο είναι το επόμενο βήμα;»
    "plan_next": r"^what'?s next\b|^what is next\b|\bnext step\b|\bwhat do i do next on (my|the) plan\b|"
    r"\bποιο (ειναι )?το επομενο βημα\b|^(και )?μετα τι\b|\bεπομενο βημα\b",
    # Next best actions (app/actions): "what should I do next?", "τι να κάνω τώρα;"
    "next_actions": r"\b(do|doing) next\b|\bnext (best )?(moves?|steps?|actions?)\b|\bwhat now\b|"
    r"\bbest moves?\b|\bτι (να |πρεπει να |θα πρεπε να )?κανω τωρα\b|\bεπομεν\w* (βημα|κινησ)|"
    r"\bκαλυτερ\w* κινησ",
    # Jinius sales opportunities (app/opportunities): "any new orders?", "υπάρχουν νέες παραγγελίες;"
    "opportunities": r"\bnew orders?\b|\bany orders\b|\border requests?\b|\b(sales )?opportunit|"
    r"\bνε(εσ|α) παραγγελι|\bπαραγγελιεσ\b|\bευκαιρι\w* (πωλησ|στο jinius)|\bευκαιριεσ\b",
    # A personal purchase (Jinius Marketplace offers first): "I want to buy a laptop"
    "want_buy": r"\b(want|like|need|planning|going|looking|thinking of|plan) to buy\b|"
    r"\b(buy|buying|get) (a|an|me a|myself a|new)\b|\bθελω να (αγορασω|παρω)\b|"
    r"\bσκεφτομαι να (αγορασω|παρω)\b|\bψαχνω\b",
    # docs/ideas.md J1, B2, B4: Jinius e-invoicing for public customers, utility bills, payroll.
    "einvoice": r"\be-?invoic|\bgovernment\b.*\bpa(y|id)|\bpublic (sector|bod)|"
    r"\b(get )?paid (sooner|faster|quicker)\b|\bschool\b.*\bpa(y|id)|"
    r"\bηλεκτρονικ\w* τιμολογ|\bδημοσιο\b.*\bπληρω|\bπληρωθω (πιο )?(γρηγορα|νωριτερα)",
    "utility": r"\b(electricity|eac|water( board)?|phone|cyta|epic|broadband|utilit\w*)\b|"
    r"\bρευμα|\bαηκ\b|\bνερο\b|\bνερου\b|\bτηλεφων|\bυδατοπρομηθ",
    "pay_word": r"\bpay\b|\bpaid\b|\bbills?\b|\bπληρω|\bλογαριασμ",
    "payroll": r"\bpayroll\b|\b13th\b|\bsalar(y|ies)\b.*\b(pay|run|send)\b|"
    r"\b(pay|run|send)\b.*\bsalar(y|ies)\b|\bμισθοδοσ|\b13ο\b|\bμισθ\w*.*\bπληρω",
    # Jinius network (J2-J4): invite suppliers, tenders, the Marketplace shop.
    "jinius_invite": r"\b(invite|onboard)\b.*\b(suppliers?|jinius)\b|"
    r"\bπροσκαλ\w*.*\b(προμηθευτ|jinius)|\bπροσκλησ\w*.*\b(προμηθευτ|jinius)",
    "jinius_tenders": r"\btenders?\b|\bbids?\b.*\bsuppliers?\b|\bδιαγωνισμ|\bπροσφορεσ (των )?"
    r"προμηθευτ\w* (ηρθαν|απαντησ)",
    "jinius_shop": r"\b(jinius|marketplace|online|e-?)\s?(shop|store)\b|\bshop draft\b|"
    r"\b(create|open|set up|make)\b.*\b(my |a )?shop\b|\bκαταστημα\w*.*\b(jinius|marketplace)|"
    r"\bηλεκτρονικ\w* καταστημα|\b(φτιαξε|ανοιξε|δημιουργησε)\b.*\bκαταστημα",
    "switch": r"\b(switch|go|take me|change|move)\b( back)?( to| over to)\b.*\b(personal|business|"
    r"work|my own)\b|\b(αλλαξε|αλλαγη|πηγαινε|παμε|μεταβαση)\b.*\b(προσωπικ\w*|επιχειρησ\w*|"
    r"επαγγελματικ\w*|δουλεια)",
    "help": r"\bwhat can you do\b|\bhelp\b|\bhow does this work\b|\bwhat do you do\b|"
    r"\bβοηθεια\b|\bβοηθησε\b|τι μπορεισ|τι κανεισ\b|τι ξερεισ",
    "greeting": r"^(hi|hello|hey|good (morning|afternoon|evening)|yo|γεια( σου| σασ)?|"
    r"καλημερα|καλησπερα|χαιρετε|γεια χαρα)\b",
    "thanks": r"\b(thanks|thank you|cheers|ευχαριστω|ευχαριστουμε|να εισαι καλα)\b",
    # What you owe the Municipality: "what do I owe the municipality?", "τι χρωστάω στον δήμο;"
    "city_fees": r"\bmunicipal\w*|\bcity (council|hall|fees?|taxe?s?)\b|\bcouncil (tax|fees?)\b|"
    r"\b(refuse|rubbish|garbage|bin) (fee|collection)\b|\bprofessional tax\b|\b(owe|pay) the city\b|"
    r"\bbusiness (operating )?licen[cs]e\b|\bδημο(σ|υ)?\b|\bδημοτικ|\bσκυβαλ|\bεπαγγελματικ\w* (φορ|τελ)|"
    r"\bαδεια λειτουργιασ",
    # Rain and sales (Met Department forecast): "will the weather hit my sales?", "θα βρέξει;"
    "city_weather": r"\bweather\b|\brain(y|s|ing)?\b|\bκαιρο|\bβροχ|\bβρεξ",
    "approve_all": r"\bapprove (all|everything|them all|the (whole )?plan)\b|"
    r"\b(εγκρινε|εγκριση|εγκρινω)\b.*\b(ολα|ολεσ|ολουσ|τα παντα|ολων|πλανο|σχεδιο)\b",
    "run_agents": r"\brun (the )?agents\b|\brefresh (the )?plan\b|\bcheck again\b|"
    r"\b(τρεξε|εκτελεσε|ξανατρεξε)\b.*\b(πρακτορ|agents|βοηθ)|\bανανεωσε το (πλανο|σχεδιο)\b",
    "afford": r"\bafford\b|\bcan (i|we) (buy|get|spend|pay for|purchase|invest in)\b|"
    r"\bshould (i|we) buy\b|\bis it ok to (buy|spend)\b|\bαντεξ|\bαντεχ|"
    r"\bμπορ(ω|ουμε) να (αγορασ|παρ|ξοδεψ|πληρωσ|επενδυσ\w* σε)|\bνα (αγορασω|παρω) \w+",
    "what_if": r"\bwhat if\b|\bwhat happens if\b|\bsuppose\b|\bimagine\b|"
    r"\bτι (θα )?γιν(εται|ει) (αν|εαν)\b|\bαν (χασω|χασουμε|κερδισω|ερθει|μου ερθει|παρω|"
    r"ακυρωθει|ακυρωσει)|\bεαν (χασω|ερθει|παρω)",
    "goal_save": r"\b(save|saving|put aside|set aside|put away|goal|target)\b|"
    r"\b(μαζεψ|μαζευ|αποταμιευσ|αποταμιευ|βαλω στην ακρη|βαζω στην ακρη|κρατησω στην ακρη|"
    r"στοχ|καταθεσω)",
    "goal_purpose": r"\bfor\b|\bby\b|\buntil\b|\bγια\b|\bμεχρι\b|\bεωσ\b|\bωσ\b",
    "invest": r"\binvest|\betf\b|\bfunds?\b|\bstocks?\b|\bbonds?\b|\bportfolio\b|"
    r"what fits me|\bεπενδ|\bμετοχ|\bομολογ|\bαμοιβαι|\bχαρτοφυλακ|τι μου ταιριαζει",
    # "Did the hotel pay?", "Has Ledra paid yet?", "Πλήρωσε το ξενοδοχείο;" (not "did I pay")
    "paid_check": r"\b(did|has|have) (?!i\b|we\b)[\w' .-]{1,40}? (pay|paid)\b|\bpaid yet\b|"
    r"\b(πληρωσε|πληρωσαν|εξοφλησε|εξοφλησαν|πληρωθηκε|εξοφληθηκε|"
    r"(εχει|εχουν) (πληρωσει|εξοφλησει))\b.*\?",
    "receivables": r"\bwho owes\b|\bowes? (me|us)\b|\bowe (me|us)\b|\boverdue\b|\blate pay|"
    r"\bunpaid\b|\breceivables?\b|\bdebtors\b|\bpaid me\b|\bpay me\b|\bcollect|"
    r"\bμου χρωστ|\bμασ χρωστ|\bχρωστα(ει|νε)\b|\bχρωστουν\b|\bοφειλετ|\bληξιπροθεσμ|"
    r"\bαπληρωτ|\bμε πληρωσ|\bεισπραξ|\bπελατεσ που (αργουν|καθυστερ)|τιμολογια|\binvoices?\b",
    "bills": r"\bbills?\b.*\b(due|coming|soon|pay|next)\b|\b(what|whom|who) do (i|we) owe\b|"
    r"\bsuppliers?\b|\bpayables\b|\bupcoming payments\b|\bi owe\b|"
    r"\bχρωσταω\b|\bχρωστω\b|\bχρωσταμε\b|\bπρομηθευτ|\bλογαριασμοι (που )?(ληγουν|ερχονται)|"
    r"\bπληρωμεσ (που ερχονται|προμηθευτ)|\b(εχω|εχουμε) να πληρωσ|λογαριασμ\w* .*πληρωσ",
    "vat": r"\bvat\b|\btax(es)?\b|\bφπα\b|\bφορο|\bφορολογ",
    "subscriptions": r"\bsubscriptions?\b|\bnetflix\b|\bspotify\b|\bdisney\b|\bgym\b|\bicloud\b|"
    r"\bσυνδρομ|\bγυμναστηρ",
    "spend": r"\bspen[dt]|\bspending\b|\bexpenses?\b|\bcost me\b|\bhow much (did|do) i\b|"
    r"\bξοδε?(ψα|ψαμε|υω|υα|υουμε|ευω)|\bξοδευ|\bεξοδα\b|\bεξοδων\b|\bδαπαν|\bποσα (εδωσα|πληρωσα)",
    "safety_net": r"safety net|emergency fund|rainy day|cushion|buffer|"
    r"αποθεματικ|ταμειο εκτακτ|εκτακτη αναγκη|εκτακτεσ αναγκεσ|μαξιλαρι",
    "goals": r"\bgoals?\b|\btargets?\b|\bστοχ",
    "savings": r"\bsave money\b|\bhow (can|do|could) i save\b|\bsave more\b|\bcut (costs|back)\b|"
    r"\bsavings? (tips|ideas|suggestions)\b|\bsuggestions?\b|\bwhere can i save\b|"
    r"\bεξοικονομ|\bγλιτωσ|\bπερικοπ|\bπου (να|μπορω να) (κοψω|γλιτωσω|αποταμιευσω)|"
    r"\bπωσ (να|μπορω να) (αποταμιευσω|μαζεψω|γλιτωσω)|\bπροτασεισ\b",
    # Growing the business (the growth package): "how can I grow?", "should I get a loan for the oven?"
    "grow": r"\bgrow\b|\bgrowth\b|\bexpand|\bscale up\b|\bgrow the business\b|"
    r"\bαναπτυ|\bμεγαλωσ\w* (την |τη )?(επιχειρηση|δουλεια)|\bεπεκτα",
    "oven_loan": r"\b(loan|financ\w*|borrow\w*)\b.*\bovens?\b|\bovens?\b.*\b(loan|financ\w*)\b|"
    r"\bδανει\w*.*\bφουρν|\bφουρν\w*.*\bδανει",
    "financing": r"\bloan\b|\bfinanc|\bcredit\b|\boverdraft\b|\bborrow|\blender\b|"
    r"\bδανει|\bχρηματοδοτ|\bυπεραναληψ|\bπιστωσ",
    "plan": r"\bclose (the|my|this) gap\b|\bgap\b|\bshortfall\b|\bfix (it|this)\b|"
    r"\bwhat should (i|we) do\b|\bwhat do (you|the agents) (suggest|recommend|propose)\b|"
    r"\bsuggest|\brecommend|\bproposals?\b|\bthe plan\b|\bmy plan\b|\bagents?\b|"
    r"\bκενο\b|\bελλειμμα|\bτι (να|πρεπει να|θα πρεπε να) κανω|\bτι προτειν|\bπροτασ|"
    r"\bσχεδιο|\bπλανο|\bπρακτορ",
    "lowest": r"\blowest\b|\blow point\b|\bworst (day|point)\b|\brun out\b|\brun short\b|"
    r"\bgo (negative|below zero|into the red)\b|\bχαμηλοτερ|\bχειροτερ|\bτελειωσουν|"
    r"\bθα μου λειψ|\bμηδεν|\bστο κοκκινο|\bποτε (θα )?(μου )?λειψ",
    "brief": r"\bbrief\b|\bweekly\b|\bthis week\b|\bnext week\b|\bweek ahead\b|\bsummary\b|"
    r"\bεβδομαδ|\bσυνοψη|\bενημερωση",
    "cash": r"\bcash\b|\bbalance\b|\bhow much (money|cash)\b|\bin the bank\b|\bmoney do i have\b|"
    r"\bυπολοιπ|\bποσα (λεφτα|χρηματα|μετρητα)|\bστην τραπεζα|\bστον λογαριασμο|\bμετρητα",
    "net_worth": r"\bnet worth\b|\baccounts\b|\bbalances\b|\bwealth\b|\bκαθαρη (μου )?θεση|\bπεριουσια|"
    r"\bλογαριασμοι μου\b|\bλογαριασμουσ μου\b|\bυπολοιπα\b",
    "cut_costs": r"\bcut (my |our |the |business |down )?(costs?|expenses|spending|bills)\b|"
    r"\b(reduce|lower|bring down) (my |our |the )?(costs?|expenses|spending|bills)\b|"
    r"\bcost[- ]?(cuts?|cutting|savings)\b|\bsave on (suppliers|supplies|costs)\b|"
    r"\b(μειωσ|μειωνω|κοψ|κοβω|περικοπ)\w* (τα |το |των )?(κοστ|εξοδ)|"
    r"\bπιο φθην\w* προμηθευτ|\bφθηνοτερ\w* προμηθευτ",
    "cheaper": r"\bcheaper\b|\bcheapest\b|\bbest (price|deal)s?\b|\blowest price|\bcompar(e|ing|ison)\b|"
    r"\bwhere (can|do|should|could) (i|we) (buy|get|find)\b|\bprices? (of|for)\b|"
    r"\bφθηνοτερ|\bφτηνοτερ|\bφθηνοτατ|\bφθην(ο|η|α|ουσ)\b|\bκαλυτερ\w* τιμ|\bσυγκρι|"
    r"\bπου (θα |να )?(βρω|αγορασω|παρω|ψωνισω)\b|\bτιμεσ\b",
    # Asking to look around the market (a search), not to replace what is bought today.
    "compare": r"\bcheapest\b|\bbest (price|deal)|\bcompar(e|ing|ison)\b|\blowest price|"
    r"\bwhere (can|do|should|could) (i|we) (buy|get|find)\b|\bprices? (of|for)\b|"
    r"\bφθηνοτατ|\bκαλυτερ\w* τιμ|\bσυγκρι|\bπου (θα |να )?(βρω|αγορασω|παρω|ψωνισω)\b|\bτιμεσ\b",
    "supplier_words": r"\bsuppliers?\b|\bvendors?\b|\bdeals?\b|\balternatives?\b|\bπρομηθευτ|"
    r"\bεναλλακτικ",
    "overview": r"\bhow am i doing\b|\bhow are we doing\b|\bhow('s| is) (it|business|the business)"
    r"( going)?\b|\boverview\b|\bstatus\b|\bsituation\b|\bhealth check\b|"
    r"\b(is|are) (the business|business|we|things|i) (ok|okay|fine|alright)\b|\bολα καλα\b|"
    r"\bπωσ (παω|παμε|ειμαι|ειμαστε|παει|τα παω|τα παμε)\b|\bεικονα\b|\bκατασταση\b|\bσυνολικ",
}


@dataclass
class Intent:
    name: str
    slots: dict = field(default_factory=dict)


def _slots(raw: str, text: str, today: date, lang: str) -> dict:
    when = parse_when(text, today)
    item = detect_item(text)
    return {
        "amount_cents": parse_amount(text),
        "when": when,
        "instalments": parse_instalments(text),
        "category": detect_category(text),
        "item": item,
    }


def detect(raw: str, workspace: str, today: date, lang: str = "en") -> Intent:
    """The intent of one user message, with its slots (amount, date, instalments, category)."""
    text = normalise(raw)
    s = _slots(raw, text, today, lang)
    personal = workspace == "personal"

    def it(intent: str, **extra) -> Intent:
        return Intent(intent, {**s, **extra})

    if _has(P["switch"], text):
        target = "personal" if _has(r"personal|my own|προσωπικ", text) else "business"
        return it("switch_workspace", target=target)
    if _has(P["approve_all"], text):
        return it("approve_all")
    if _has(P["run_agents"], text):
        return it("run_agents")
    if not personal and _has(P["grow_cash"], text):
        return it("grow_cash")
    if not personal and _has(P["funding"], text) and not _has(P["what_if"], text):
        return it("funding", oven=_has(r"\bovens?\b|φουρν", text))
    if not personal and _has(P["hire"], text):
        return it("hire")
    if _has(P["plan_next"], text):
        return it("plan_next")
    if _has(P["next_actions"], text):
        return it("next_actions")
    from app.assistant import b2c_answers  # lazy: it imports this module

    b2c = b2c_answers.detect(text, workspace)
    if b2c is not None:
        return it(b2c.name, **b2c.slots)
    if _has(P["loan_status"], text) and not s["amount_cents"]:
        return it("loan_status")
    if _has(P["loan_quote"], text) and (s["amount_cents"] or _has(r"pre-?approv|προεγκρι", text)):
        return it("loan_quote")
    if not personal and _has(P["einvoice"], text) and not s["amount_cents"]:
        return it("einvoice")
    if _has(P["utility"], text) and _has(P["pay_word"], text) and not _has(P["what_if"], text):
        return it("p_bills" if personal else "utility_bills")
    if not personal and _has(P["payroll"], text) and not s["amount_cents"]:
        return it("payroll")
    if not personal and _has(P["opportunities"], text) and not s["amount_cents"]:
        return it("opportunities")
    if personal and not s["amount_cents"] and _marketplace_item(text):
        if _has(P["want_buy"], text) or _has(P["afford"], text):
            return it("marketplace", query=raw)
    if not personal:
        for key in ("jinius_invite", "jinius_tenders", "jinius_shop"):
            if _has(P[key], text):
                return it(key)
    if _has(P["city_fees"], text) and not _has(P["what_if"], text):
        return it("city_fees")
    if (
        not personal
        and _has(P["city_weather"], text)
        and not s["amount_cents"]
        and not _has(P["safety_net"], text)
    ):
        return it("city_weather")
    if not personal and _has(P["inventory"], text) and not s["amount_cents"]:
        return it("inventory", **inventory_slots(text))
    if _has(P["what_if"], text) and s["amount_cents"]:
        return it("what_if", sign=_what_if_sign(text))
    if not personal and (_has(P["grow"], text) or _has(P["oven_loan"], text)):
        if not s["amount_cents"] or _has(P["oven_loan"], text):
            return it("grow")
    if _has(P["financing"], text) and not s["amount_cents"]:
        return it("financing")
    if _has(P["afford"], text):
        return it("p_afford" if personal else "afford")
    offers = _offers_intent(text, workspace)
    if offers:
        return it(offers[0], offers_category=offers[1])
    if _has(P["goal_save"], text) and s["amount_cents"] and _has(P["goal_purpose"], text):
        return it("p_goal_create", name=goal_name(raw, lang))
    if _has(P["invest"], text):
        return it("p_invest")
    if not personal and _has(P["paid_check"], text):
        return it("payment_status", question=raw)
    if _has(P["receivables"], text) and not _has(P["bills"], text):
        return it("receivables")
    if _has(P["bills"], text) and not (personal and s["category"] == "bills"):
        return it("bills_due")
    if _has(P["vat"], text):
        return it("vat")
    if _has(P["subscriptions"], text):
        return it("p_subscriptions")
    loose = ("eating_out", "groceries", "leisure", "shopping", "health")
    if s["category"] and (personal or _has(P["spend"], text) or s["category"] in loose):
        return it("p_category")
    if _has(P["spend"], text):
        return it("p_spending")
    if _has(P["safety_net"], text) and (personal or not _has(r"buffer", text)):
        return it("p_safety_net")
    if _has(P["goals"], text):
        return it("p_goals")
    if _has(P["savings"], text) and (personal or not _has(P["plan"], text)):
        if personal or not _has(r"suggest|recommend|προτειν|προτασ", text):
            return it("p_savings")
    if _has(P["financing"], text):
        return it("financing")
    if _has(P["plan"], text):
        return it("p_savings" if personal and not _has(r"gap|κενο|ελλειμμα", text) else "plan")
    if _has(P["lowest"], text):
        return it("lowest_point")
    if _has(P["brief"], text):
        return it("brief")
    if _has(P["net_worth"], text):
        return it("p_overview")
    if _has(P["cash"], text):
        return it("p_overview" if personal else "cash_today")
    if _has(P["overview"], text):
        return it("p_overview" if personal else "overview")
    if _has(P["help"], text):
        return it("help")
    if _has(P["thanks"], text) and len(text.split()) <= 6:
        return it("thanks")
    if _has(P["greeting"], text) and len(text.split()) <= 5:
        return it("greeting")
    if _has(P["what_if"], text):
        return it("what_if", sign=_what_if_sign(text))
    return it("unknown")


INVENTORY_ASSETS = {
    "oven": r"\bovens?\b|φουρν", "mixer": r"\bmixer|ζυμωτ", "fridge": r"\bfridge|ψυγει|βιτριν",
    "van": r"\bvan\b|\bβαν\b", "proofer": r"\bproof|ωριμανσ", "pos": r"\bpos\b|terminal|τερματικ",
}  # fmt: skip
INVENTORY_STOCK = {
    "flour": r"\bflour|αλευρ", "semolina": r"semolina|σιμιγδαλ", "butter": r"\bbutter|βουτυρ",
    "eggs": r"\beggs?\b|\bαυγ", "sugar": r"\bsugar|ζαχαρ", "packaging": r"\bbox(es)?\b|κουτι",
}  # fmt: skip


def inventory_slots(text: str) -> dict:
    """What the inventory question is about: servicing, a reorder, a replacement, or everything."""
    asset = next((k for k, p in INVENTORY_ASSETS.items() if _has(p, text)), None)
    stock = next((k for k, p in INVENTORY_STOCK.items() if _has(p, text)), None)
    if stock or _has(
        r"reorder|order more|run(ning)? out|αναπαραγγελ|παραγγειλ|stock\b|αποθεμα", text
    ):
        topic = "reorder"
    elif _has(r"replac|new (oven|mixer|fridge|van)|αλλαξω|αντικατ|αλλαγη", text):
        topic = "replace"
    elif _has(r"servic|maintenance|warranty|συντηρησ|σερβισ|εγγυησ", text):
        topic = "service"
    else:
        topic = "overview"
    return {"inv_topic": topic, "inv_asset": asset, "inv_stock": stock}


def _marketplace_item(text: str) -> str | None:
    """A Jinius Marketplace category in the text (laptop, phone, bike...)."""
    from app.opportunities import marketplace  # lazy: marketplace imports normalise()

    return marketplace.detect_category(text)


def _offers_intent(text: str, workspace: str) -> tuple[str, str | None] | None:
    """Cost cuts ("where can I cut costs", "find cheaper flour") or a price search ("best price
    for an oven", "compare laptops"). Cheaper + something bought today = cost cut for it."""
    from app.offers import engine as offers  # lazy: the offers engine imports normalise()

    category = offers.detect_category(text)
    bought = category in offers.current_categories(workspace)
    if _has(P["cut_costs"], text):
        return "offers_savings", category if bought else None
    if not _has(P["cheaper"], text):
        return None
    if category:
        if bought and not _has(P["compare"], text):
            return "offers_savings", category
        return "offers_search", category
    if _has(P["supplier_words"], text):
        return "offers_savings", None
    return None


def _what_if_sign(text: str) -> int:
    """+1 for money coming in (a big order), -1 for money lost or spent."""
    if _has(
        r"\b(lose|lost|losing|cancel|cancell?ed|drop|miss|spend|pay|expense|repair|fine|"
        r"χασω|χασουμε|χαθει|ακυρω|πληρωσ|εξοδο|επισκευ|προστιμ|ξοδεψ)",
        text,
    ):
        return -1
    return 1

"""Cyprus-aware keyword rules (English and Greek) for bank statement descriptions.

`categorise(description, amount_cents)` returns a `Categorised` with:
- `personal`: a personal category (app/personal/scenario.py CATEGORIES keys),
- `business`: a forecast category (app/forecast/engine.py: card_sales, supplier, ...),
- `merchant`: a clean display name ("Alphamega") when a rule knows it, else a tidied description.

Matching is case- and accent-insensitive on a normalised text (Greek tonos removed, final sigma
folded). Order matters: the first rule that matches wins.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower().replace("ς", "σ")


@dataclass(frozen=True)
class Rule:
    pattern: re.Pattern[str]
    personal: str
    business: str
    merchant: str | None = None
    direction: str = "any"  # "in" | "out" | "any"


def _r(
    words: str, personal: str, business: str, merchant: str | None = None, direction: str = "any"
) -> Rule:
    return Rule(re.compile(words), personal, business, merchant, direction)


# (regex on normalised text, personal category, business category, display merchant, direction)
RULES: list[Rule] = [
    # --- Money in -----------------------------------------------------------------------
    _r(
        r"jcc.*(settle|payment syst)|card settlement|pos settlement|worldline|viva ?wallet|"
        r"sumup|mypos|nexi|global payments|εκκαθαριση καρτ",
        "income",
        "card_sales",
        None,
        "in",
    ),
    _r(r"cash deposit|καταθεση μετρητων|deposit cash", "income", "cash_deposit", None, "in"),
    _r(r"salary|payroll|wages|μισθοσ|μισθοδοσια|μισθων", "income", "other_income", None, "in"),
    _r(r"interest|τοκοι|τοκων", "income", "other_income", None, "in"),
    _r(r"refund|επιστροφη", "income", "other_income", None, "in"),
    # --- Taxes and the state ---------------------------------------------------------------
    _r(
        r"\bvat\b|φ\.?π\.?α|tax department|τμημα φορολογιασ|φορολογ|tax ?portal",
        "bills",
        "vat",
        "Tax Department",
        "out",
    ),
    _r(
        r"social insurance|κοινωνικ\w* ασφαλισ|\bgesy\b|\bghs\b|γεσυ|οασ|ταμειο κοινων",
        "bills",
        "social_insurance",
        "Social Insurance",
        "out",
    ),
    # --- Payroll (business pays out) -------------------------------------------------------
    _r(
        r"salary|salaries|payroll|wages|μισθοσ|μισθοι|μισθοδοσια|μισθων",
        "transfers",
        "payroll",
        None,
        "out",
    ),
    # --- Home ------------------------------------------------------------------------------
    _r(r"\brent\b|rental|ενοικιο|ενοικ", "housing", "rent", None, "out"),
    _r(r"mortgage|στεγαστικ|housing loan", "housing", "supplier", None, "out"),
    # --- Utilities and telecoms -------------------------------------------------------------
    _r(
        r"\beac\b|electricity authority|αηκ|αρχη ηλεκτρισμου|ηλεκτρισμ",
        "bills",
        "utilities",
        "EAC",
        "out",
    ),
    _r(
        r"water board|συμβουλιο υδατοπρομηθειασ|υδατοπρομηθ|\bwater\b|νερο",
        "bills",
        "utilities",
        "Water Board",
        "out",
    ),
    _r(r"\bcyta\b|cytavision|συτα|αρχη τηλεπικοινωνιων", "bills", "utilities", "CYTA", "out"),
    _r(r"\bepic\b", "bills", "utilities", "Epic", "out"),
    _r(r"cablenet", "bills", "utilities", "Cablenet", "out"),
    _r(r"primetel", "bills", "utilities", "PrimeTel", "out"),
    _r(
        r"sewerage|αποχετευσ|refuse|σκυβαλ|municipal fee|δημοτικ\w* τελ",
        "bills",
        "utilities",
        None,
        "out",
    ),
    _r(
        r"insurance|ασφαλει|ασφαλιστ|universal life|eurolife|genikes|hydra|ydrogios|atlantic ins",
        "health",
        "supplier",
        None,
        "out",
    ),
    # --- Supermarkets and food shops --------------------------------------------------------
    _r(r"alphamega|αλφαμεγα", "groceries", "supplier", "Alphamega", "out"),
    _r(r"sklavenitis|σκλαβενιτ", "groceries", "supplier", "Sklavenitis", "out"),
    _r(r"\blidl\b|λιντλ", "groceries", "supplier", "Lidl", "out"),
    _r(r"\bmetro\b|μετρο", "groceries", "supplier", "Metro", "out"),
    _r(r"athienitis|αθηαινιτ", "groceries", "supplier", "Athienitis", "out"),
    _r(r"papantoniou|παπαντωνιου", "groceries", "supplier", "Papantoniou", "out"),
    _r(
        r"carrefour|\bsupermarket|υπεραγορα|σουπερ ?μαρκετ|kiosk|periptero|περιπτερο|bakery|"
        r"αρτοποι|butcher|κρεοπωλ|fruit|οπωροπωλ|frou ?frou|green ?dot|ομονοια υπεραγ",
        "groceries",
        "supplier",
        None,
        "out",
    ),
    # --- Delivery, restaurants and cafés ----------------------------------------------------
    _r(r"\bwolt\b", "eating_out", "supplier", "Wolt", "out"),
    _r(r"foody", "eating_out", "supplier", "Foody", "out"),
    _r(r"bolt food", "eating_out", "supplier", "Bolt Food", "out"),
    _r(
        r"coffee|cafe|caf[eé]|καφε|costa|starbucks|mikel|island|gloria jean|tavern|ταβερν|"
        r"restaurant|εστιατορ|souvlaki|σουβλακ|pizza|burger|mcdonald|kfc|bar\b|grill|meze|μεζε",
        "eating_out",
        "supplier",
        None,
        "out",
    ),
    # --- Transport ----------------------------------------------------------------------------
    _r(r"\bbolt\b|uber|taxi|ταξι", "transport", "supplier", None, "out"),
    _r(r"petrolina|πετρολινα", "transport", "supplier", "Petrolina", "out"),
    _r(r"\beko\b|εκο\b", "transport", "supplier", "EKO", "out"),
    _r(
        r"esso|shell|agip|total ?energies|fuel|καυσιμ|πρατηριο|staroil|"
        r"\bparking|σταθμευσ|osel|οσελ|cyprus bus|intercity|καρτα κινησησ|\bmot\b|road tax|"
        r"αδεια κυκλοφοριασ|car wash",
        "transport",
        "supplier",
        None,
        "out",
    ),
    # --- Subscriptions ------------------------------------------------------------------------
    _r(r"netflix", "subscriptions", "supplier", "Netflix", "out"),
    _r(r"spotify", "subscriptions", "supplier", "Spotify", "out"),
    _r(r"disney", "subscriptions", "supplier", "Disney+", "out"),
    _r(
        r"hbo|\bmax\.com|prime video|amazon prime|apple\.com/bill|icloud|apple music|youtube|"
        r"google one|google storage|microsoft|office 365|adobe|dropbox|chatgpt|openai|"
        r"anthropic|claude\.ai|canva|deezer|audible",
        "subscriptions",
        "supplier",
        None,
        "out",
    ),
    _r(
        r"\bgym\b|fitness|γυμναστηρ|pilates|crossfit|yoga|olympia|sports club|"
        r"ελλαδα gym|holmes place",
        "subscriptions",
        "supplier",
        None,
        "out",
    ),
    # --- Health -------------------------------------------------------------------------------
    _r(
        r"pharmac|φαρμακ|clinic|κλινικ|hospital|νοσοκομ|doctor|ιατρ|dental|οδοντ|"
        r"laboratory|εργαστηρ|optic|οπτικ",
        "health",
        "supplier",
        None,
        "out",
    ),
    # --- Shopping and leisure -----------------------------------------------------------------
    _r(
        r"\bzara\b|h&m|ikea|jumbo|public|stephanis|στεφανησ|electroline|amazon|ebay|aliexpress|"
        r"temu|shein|superhome|mall|debenhams|marks|bershka|pull ?& ?bear|mango",
        "shopping",
        "supplier",
        None,
        "out",
    ),
    _r(
        r"cinema|cineplex|σινεμα|κινηματογρ|theatre|θεατρ|rialto|ticket|εισιτηρ|concert|"
        r"booking\.com|airbnb|ryanair|wizz|cyprus airways|aegean|hotel|ξενοδοχ|steam|playstation|"
        r"xbox|nintendo",
        "leisure",
        "supplier",
        None,
        "out",
    ),
    # --- Bank fees, cash, transfers -------------------------------------------------------
    _r(
        r"fee|charge|commission|προμηθει|χρεωσ\w* τραπεζ|εξοδα τηρησησ|τηρησησ λογαριασμ|maintenance|"
        r"συνδρομη καρτ|annual card",
        "fees",
        "fees",
        None,
        "out",
    ),
    _r(
        r"\batm\b|cash withdrawal|αναληψη μετρητ|αναληψη απο atm|withdrawal",
        "cash",
        "drawings",
        None,
        "out",
    ),
    _r(r"drawings|αναληψεισ ιδιοκτ", "transfers", "drawings", None, "out"),
    _r(
        r"card repayment|credit card payment|αποπληρωμη καρτ|πληρωμη καρτ|visa payment|"
        r"mastercard payment|repayment thank you",
        "transfers",
        "fees",
        "Card repayment",
        "any",
    ),
    _r(
        r"transfer|μεταφορα|εμβασμα|sepa|iban|standing order|παγια εντολη|revolut|"
        r"savings|αποταμιευ",
        "transfers",
        "supplier",
        None,
        "any",
    ),
]

# Money in with no rule: personal income; business customer receipt.
_IN_DEFAULT = ("income", "customer_receipt")
_OUT_DEFAULT = ("other", "supplier")

_NOISE = re.compile(
    r"\b(pos|purchase|αγορα|card ?\d*|visa|mastercard|debit|contactless|ref[:.]?\s*\S+|"
    r"\d{2}[/.-]\d{2}([/.-]\d{2,4})?|\d{1,2}:\d{2}|cy|cyp|nicosia|lefkosia|limassol|larnaca|"
    r"paphos|λευκωσια|λεμεσοσ|λαρνακα|παφοσ)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Categorised:
    personal: str
    business: str
    merchant: str


def tidy(description: str) -> str:
    """A readable counterparty from a raw description: drop card noise, numbers, extra spaces."""
    text = _NOISE.sub(" ", description or "")
    text = re.sub(r"[*#_]+|\d{4,}", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" -,.;:/")
    if not text:
        text = (description or "").strip()
    return text[:60].title() if text.isupper() else text[:60]


def categorise(description: str, amount_cents: int, counterparty: str = "") -> Categorised:
    text = normalise(f"{description} {counterparty}")
    direction = "in" if amount_cents > 0 else "out"
    for rule in RULES:
        if rule.direction not in ("any", direction):
            continue
        if rule.pattern.search(text):
            merchant = rule.merchant or tidy(counterparty or description)
            business = rule.business
            if direction == "in" and business in ("supplier", "fees", "drawings"):
                business = "customer_receipt"
            personal = rule.personal
            if direction == "in" and personal not in ("income", "transfers"):
                personal = "income" if rule.personal != "transfers" else "transfers"
            return Categorised(personal, business, merchant)
    personal, business = _IN_DEFAULT if direction == "in" else _OUT_DEFAULT
    return Categorised(personal, business, tidy(counterparty or description))

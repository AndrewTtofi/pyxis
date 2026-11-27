"""Personal demo scenario: Maria Georgiou, owner of Maria's Bakery, generated deterministically.

Six months of personal spending in Nicosia, ending on `today` (pinned by `DEMO_TODAY`). The story
is built so the savings agent has something real to say:
- Netflix is billed twice (an old account still on her card), and Disney+ went up in October;
- she pays for a gym she hasn't visited in 74 days;
- €5,840 sits in the current account earning nothing, while the emergency fund covers ~2 months;
- eating out (Wolt, Foody) nearly doubled this month;
- ~50 small card payments a month, so round-ups would put away ~€25 a month.

All merchants are real Cypriot names used generically; amounts are invented. Integer cents.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

PERSON = {"name": "Maria Georgiou", "first_name": "Maria"}

# Balances today, before any action in the app.
CURRENT_BALANCE = 584_000
SAVINGS_BALANCE = 370_000
CARD_BALANCE = -41_235
SAVINGS_RATE_PCT = 2.0  # illustrative instant-access savings rate
CASH_RATE_PCT = 0.5  # what idle cash earns on average (projection baseline)

ACCOUNTS = [
    {"id": "cur", "kind": "current", "name": "Current account", "name_el": "Τρεχούμενος",
     "iban_masked": "CY•• •••• 4821", "base_cents": CURRENT_BALANCE},
    {"id": "sav", "kind": "savings", "name": "Savings account", "name_el": "Αποταμιευτικός",
     "iban_masked": "CY•• •••• 4822", "base_cents": SAVINGS_BALANCE},
    {"id": "card", "kind": "card", "name": "Visa credit card", "name_el": "Πιστωτική κάρτα Visa",
     "iban_masked": "•••• 9034", "base_cents": CARD_BALANCE},
]  # fmt: skip

CATEGORIES: dict[str, tuple[str, str]] = {
    "income": ("Income", "Έσοδα"),
    "housing": ("Rent", "Ενοίκιο"),
    "groceries": ("Groceries", "Σούπερ μάρκετ"),
    "eating_out": ("Eating out", "Φαγητό έξω"),
    "transport": ("Transport", "Μετακινήσεις"),
    "bills": ("Bills", "Λογαριασμοί"),
    "subscriptions": ("Subscriptions", "Συνδρομές"),
    "health": ("Health", "Υγεία"),
    "shopping": ("Shopping", "Ψώνια"),
    "leisure": ("Leisure", "Ψυχαγωγία"),
    "transfers": ("Transfers", "Μεταφορές"),
    # Used by imported statements (the demo never has them):
    "fees": ("Bank fees", "Τραπεζικές χρεώσεις"),
    "cash": ("Cash", "Μετρητά"),
    "other": ("Other", "Άλλα"),
}
# Categories that count towards "essential" monthly costs (the emergency fund target).
ESSENTIAL = ("housing", "groceries", "transport", "bills", "health")
# Spending that recurs but isn't on a fixed schedule (kept in the current account for 30 days).
VARIABLE = ("groceries", "eating_out", "transport", "shopping", "leisure")
DEFAULT_BUDGETS = {"groceries": 35_000, "transport": 15_000, "shopping": 15_000}


# Recurring charges. `day` is the billing day; `previous_cents`/`rise_month` model a price rise.
@dataclass(frozen=True)
class Subscription:
    key: str
    merchant: str
    category: str
    monthly_cents: int
    day: int
    last_used_days_ago: int | None = None
    previous_cents: int | None = None  # set when the price went up
    rise_month: int | None = None  # months ago the new price started (0 = this month)
    flag: str | None = None  # unused | duplicate | price_rise


SUBSCRIPTIONS = [
    Subscription("netflix", "Netflix", "subscriptions", 1599, 3, last_used_days_ago=1),
    Subscription("netflix-old", "Netflix", "subscriptions", 999, 14, last_used_days_ago=212,
                 flag="duplicate"),
    Subscription("spotify", "Spotify", "subscriptions", 1099, 15, last_used_days_ago=0),
    Subscription("disney", "Disney+", "subscriptions", 1199, 12, last_used_days_ago=9,
                 previous_cents=899, rise_month=1, flag="price_rise"),
    Subscription("gym", "Olympia Fitness Strovolos", "subscriptions", 4500, 10,
                 last_used_days_ago=74, flag="unused"),
    Subscription("icloud", "Apple iCloud+", "subscriptions", 299, 21, last_used_days_ago=0),
]  # fmt: skip
SUB_BY_KEY = {s.key: s for s in SUBSCRIPTIONS}
DISNEY_ADS_CENTS = 599  # Disney+ Standard with ads (illustrative)


@dataclass(frozen=True)
class Tx:
    id: str
    date: date
    merchant: str
    category: str
    amount_cents: int
    sub_key: str | None = None


@dataclass
class PersonalScenario:
    """The demo person by default. An imported statement fills the same structure
    (app/personal/imported.py) with `demo=False`."""

    today: date
    transactions: list[Tx] = field(default_factory=list)  # oldest first
    demo: bool = True
    person: dict = field(default_factory=lambda: dict(PERSON))
    accounts: list[dict] = field(default_factory=lambda: [dict(a) for a in ACCOUNTS])
    subscriptions: list[Subscription] = field(default_factory=lambda: list(SUBSCRIPTIONS))
    default_budgets: dict[str, int] = field(default_factory=lambda: dict(DEFAULT_BUDGETS))
    recurring: list = field(default_factory=list)  # app.categorise.Series (imported only)
    months: list[str] | None = None  # full months to average over; None = the last 3
    data_until: date | None = None  # last transaction date in the imported file

    @property
    def sub_by_key(self) -> dict[str, Subscription]:
        return {s.key: s for s in self.subscriptions}


def month_start(d: date, back: int = 0) -> date:
    y, m = d.year, d.month - back
    while m <= 0:
        y, m = y - 1, m + 12
    while m > 12:
        y, m = y + 1, m - 12
    return date(y, m, 1)


def month_end(d: date) -> date:
    nxt = month_start(date(d.year, d.month, 28) + timedelta(days=8))
    return nxt - timedelta(days=1)


def _clip(start: date, day_of_month: int) -> date:
    return min(start.replace(day=1) + timedelta(days=day_of_month - 1), month_end(start))


@lru_cache(maxsize=4)
def build(today: date) -> PersonalScenario:
    rng = random.Random(20261127)
    sc = PersonalScenario(today=today)
    rows: list[tuple[date, str, str, int, str | None]] = []

    def add(d: date, merchant: str, category: str, cents: int, sub: str | None = None) -> None:
        if d <= today:
            rows.append((d, merchant, category, cents, sub))

    for back in range(5, -1, -1):  # six months, the current one last
        m0 = month_start(today, back)
        this_month = back == 0
        last_month = back == 1

        add(_clip(m0, 25), "Maria's Bakery Ltd · salary", "income", 260_000)
        add(_clip(m0, 1), "Rent · Andreas Christou", "housing", -85_000)
        add(_clip(m0, 2), "Transfer to savings", "transfers", -20_000)
        # Card repayment of last month's statement, from the current account.
        add(_clip(m0, 5), "Visa card repayment", "transfers", -rng.randint(35_000, 48_000))

        # Bills: CYTA broadband + Epic mobile monthly, water quarterly-ish, EAC every two months.
        add(_clip(m0, 8), "CYTA", "bills", -4_500)
        add(_clip(m0, 11), "Epic", "bills", -2_000)
        if m0.month % 2 == 0:
            add(_clip(m0, 18), "EAC electricity", "bills", -rng.randint(9_800, 14_200))
        if m0.month % 3 == 0:
            add(_clip(m0, 20), "Nicosia Water Board", "bills", -rng.randint(5_400, 6_900))
        add(_clip(m0, 20), "Universal Life · health plan", "health", -5_800)

        # Subscriptions
        for s in SUBSCRIPTIONS:
            cents = s.monthly_cents
            if s.previous_cents is not None and s.rise_month is not None and back > s.rise_month:
                cents = s.previous_cents
            add(_clip(m0, s.day), s.merchant, s.category, -cents, s.key)

        # Groceries: a big weekly shop plus top-ups
        for week in range(5):
            d = m0 + timedelta(days=week * 7 + rng.randint(0, 2))
            if d.month != m0.month:
                break
            shop = ["Alphamega", "Sklavenitis", "Lidl", "Alphamega", "Lidl"][week]
            add(d, shop, "groceries", -rng.randint(4_200, 7_400))
            add(d + timedelta(days=3), rng.choice(["Lidl", "Kiosk Ledras", "Alphamega"]),
                "groceries", -rng.randint(380, 1_650))  # fmt: skip

        # Coffee most weekdays-ish
        for _ in range(16):
            d = m0 + timedelta(days=rng.randint(0, 27))
            add(d, rng.choice(["Coffee Island", "Mikel Coffee", "Costa Coffee"]), "eating_out",
                -rng.choice([280, 320, 350, 390, 420]))  # fmt: skip

        # Kiosk (periptero) top-ups: water, snacks, a newspaper
        for _ in range(8):
            add(m0 + timedelta(days=rng.randint(0, 27)), rng.choice(["Periptero Makariou",
                "Kiosk Ledras"]), "groceries", -rng.randint(160, 690))  # fmt: skip

        # Eating out: ~€120/month normally (incl. coffee), almost double this month.
        n_orders = 7 if this_month else (4 if last_month else 5)
        for i in range(n_orders):
            d = m0 + timedelta(days=rng.randint(0, 26))
            app = ["Wolt", "Foody"][i % 2]
            add(d, app, "eating_out", -rng.randint(1_490, 2_390))
        if not last_month:
            add(_clip(m0, 14), rng.choice(["Pyxida Fish Tavern", "Zanettos Tavern"]),
                "eating_out", -rng.randint(3_800, 5_200))  # fmt: skip

        # Transport: fuel + parking
        for week in range(4):
            d = m0 + timedelta(days=week * 7 + rng.randint(1, 5))
            add(d, rng.choice(["Petrolina", "EKO", "Petrolina"]), "transport",
                -rng.randint(2_600, 3_400))  # fmt: skip
        for _ in range(3):
            add(m0 + timedelta(days=rng.randint(0, 27)), "Nicosia Municipality parking",
                "transport", -rng.choice([150, 200, 250]))  # fmt: skip

        # Health: pharmacy
        add(m0 + timedelta(days=rng.randint(3, 25)), "Pharmacy Kyriakou", "health",
            -rng.randint(980, 2_890))  # fmt: skip

        # Shopping
        for _ in range(2):
            add(m0 + timedelta(days=rng.randint(0, 27)),
                rng.choice(["Zara Mall of Engomi", "IKEA Nicosia", "Public", "Jumbo"]),
                "shopping", -rng.randint(1_890, 7_450))  # fmt: skip
        # Leisure
        add(m0 + timedelta(days=rng.randint(5, 25)), rng.choice(["K-Cineplex", "Rialto Theatre"]),
            "leisure", -rng.randint(1_200, 2_600))  # fmt: skip

    rows.sort(key=lambda r: (r[0], r[2], r[1]))
    sc.transactions = [
        Tx(f"pt{i + 1}", d, merchant, cat, cents, sub)
        for i, (d, merchant, cat, cents, sub) in enumerate(rows)
    ]
    return sc

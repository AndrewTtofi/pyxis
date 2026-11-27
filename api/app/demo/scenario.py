"""Demo scenario: a small bakery in Nicosia, generated deterministically relative to `today`.

Every mock integration reads from here, so the demo story stays consistent on any day:
- ~6 months of current-account history (card settlements, cash deposits, B2B receipts,
  suppliers incl. the quarterly bulk order, rent, payroll incl. the Cypriot 13th salary in
  December, social insurance, electricity, quarterly VAT).
- Customer invoices (Jinius) with a payment history per customer: most pay within terms, the
  hotel and the café pay late and have one overdue invoice each, the public school is a few
  days slow (the Jinius e-invoicing suggestion).
- Supplier bills to pay, including the quarterly bulk flour order due mid-February,
  right after the Q4 VAT payment (due on the 10th of the second month after the quarter).

The business is profitable (about €23k a year before owner drawings on about €300k of sales,
roughly 8%). The February shortfall is timing only: the 13th salary takes the top off the
December peak, then the Q4 VAT, the quarterly bulk order and two late customers land together.
`tests/test_forecast.py` locks that story.

All names are fictional. Amounts are integer cents.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache

from app.integrations.bank.base import Account, Balance, Transaction
from app.integrations.jinius.base import Bill, Invoice, InvoiceStatus, Sale

CURRENT = "357012345601"
SAVINGS = "357012345602"
TARGET_BALANCE_TODAY = 1_100_000  # €11,000 in the current account today
SAVINGS_BALANCE = 300_000

# Monthly demand factor for a Nicosia bakery (summer exodus, Christmas peak, January lull).
SEASON = {1: 0.86, 2: 0.93, 3: 0.97, 4: 1.05, 5: 1.0, 6: 0.95, 7: 0.9, 8: 0.82,
          9: 1.0, 10: 1.0, 11: 1.04, 12: 1.32}  # fmt: skip
# Quarterly bulk order of flour, semolina and sugar from Pentadaktylos (paid on the 12th).
BULK_ORDER_CENTS = {2: 840_000, 5: 755_000, 8: 760_000, 11: 770_000}
WEEKDAY_BASE = [52_000, 50_000, 52_000, 54_000, 61_500, 87_000, 69_000]  # Mon..Sun card sales


@dataclass(frozen=True)
class Supplier:
    supplier_id: str
    name: str
    iban: str
    bic: str
    category: str
    # Jinius network membership (J2): suppliers not on Jinius get an invitation proposal.
    on_jinius: bool = True
    email: str = ""


@dataclass(frozen=True)
class Customer:
    customer_id: str
    name: str
    email: str
    avg_days_late: int
    kind: str = "private"  # "public": a public body (pays Jinius e-invoices within 20 days)


SUPPLIERS = [
    Supplier("SUP-FLOUR", "Pentadaktylos Flour Mills Ltd", "CY17002001280000001200527600", "BCYPCY2N", "ingredients",
             email="orders@pentadaktylos-mills.example"),
    Supplier("SUP-DAIRY", "Troodos Dairy Co-op", "CY21005001110000000412345601", "HEBACY2N", "ingredients",
             on_jinius=False, email="office@troodos-dairy.example"),
    Supplier("SUP-PACK", "Lemesos Packaging Ltd", "CY67002001950000003571234502", "BCYPCY2N", "packaging",
             email="sales@lemesos-packaging.example"),
    Supplier("SUP-OVEN", "Kition Oven Services", "CY09002004440000004448888801", "BCYPCY2N", "maintenance",
             on_jinius=False, email="service@kition-ovens.example"),
]  # fmt: skip
SUPPLIER_BY_ID = {s.supplier_id: s for s in SUPPLIERS}

# What the bakery sells, for the Jinius Marketplace shop draft (J4). Prices are the bakery's own
# list prices behind its sales: counter bread and pastries, and the trays and boxes its B2B
# customers (office, hotel, café, school) already order. Not used by the forecast.
PRODUCTS = [
    {"id": "P-BREAD", "name": "Village bread loaf", "name_el": "Χωριάτικο ψωμί",
     "unit": "loaf", "unit_el": "καρβέλι", "price_cents": 220, "kind": "bread"},
    {"id": "P-PASTRY", "name": "Pastry box (6 pieces)", "name_el": "Κουτί αρτοσκευασμάτων (6 τεμάχια)",
     "unit": "box", "unit_el": "κουτί", "price_cents": 950, "kind": "pastries"},
    {"id": "P-XMAS", "name": "Christmas box: melomakarona and kourabiedes (1 kg)",
     "name_el": "Χριστουγεννιάτικο κουτί: μελομακάρονα και κουραμπιέδες (1 κιλό)",
     "unit": "box", "unit_el": "κουτί", "price_cents": 2400, "kind": "christmas"},
    {"id": "P-TRAY", "name": "Office catering tray (20 pieces)",
     "name_el": "Δίσκος catering για γραφεία (20 τεμάχια)",
     "unit": "tray", "unit_el": "δίσκος", "price_cents": 4500, "kind": "catering"},
    {"id": "P-VASILOPITA", "name": "Vasilopita (New Year cake)", "name_el": "Βασιλόπιτα",
     "unit": "cake", "unit_el": "πίτα", "price_cents": 1600, "kind": "christmas"},
]  # fmt: skip

CUSTOMERS = [
    Customer("CUS-HOTEL", "Ledra Avenue Hotel", "accounts@ledra-hotel.example", 34),
    Customer("CUS-CAFE", "Plátanos Café", "hello@platanos.example", 21),
    Customer("CUS-OFFICE", "Engomi Business Centre", "finance@engomi-bc.example", -5),
    Customer("CUS-SCHOOL", "Strovolos Primary Canteen", "canteen@strovolos.example", 4, "public"),
    Customer("CUS-MARKET", "Aglantzia Mini Market", "orders@aglantzia-market.example", -6),
    Customer("CUS-NURSERY", "Little Olive Nursery", "office@little-olive.example", -6),
    Customer("CUS-DELI", "Kaimakli Deli", "orders@kaimakli-deli.example", -4),
]
CUSTOMER_BY_ID = {c.customer_id: c for c in CUSTOMERS}


@dataclass
class Scenario:
    today: date
    business: dict
    accounts: list[Account]
    balances: dict[str, Balance]
    transactions: list[Transaction] = field(default_factory=list)
    invoices: list[Invoice] = field(default_factory=list)
    bills: list[Bill] = field(default_factory=list)
    sales: list[Sale] = field(default_factory=list)


def _last_working_day(year: int, month: int) -> date:
    d = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _working(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def _months(start: date, end: date):
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def vat_due_date(quarter_end: date) -> date:
    """Cyprus: VAT return and payment due by the 10th of the second month after the period."""
    m = quarter_end.month + 2
    y = quarter_end.year + (m - 1) // 12
    return date(y, (m - 1) % 12 + 1, 10)


def expected_card_sales(day: date) -> int:
    """Deterministic expected daily card sales (no noise); used for history and by tests."""
    return int(WEEKDAY_BASE[day.weekday()] * SEASON[day.month])


@lru_cache(maxsize=4)
def build_scenario(today: date) -> Scenario:
    rng = random.Random(7)
    start = today - timedelta(days=183)
    txs: list[tuple[date, int, str, str]] = []  # (date, cents, description, type)

    def add(d: date, cents: int, desc: str, kind: str) -> None:
        if start <= d < today:
            txs.append((d, cents, desc, kind))

    # --- Daily trading: card settlements next day, weekly cash deposits ----------
    d = start
    week_cash = 0
    while d < today:
        sales = int(expected_card_sales(d) * rng.uniform(0.88, 1.12))
        add(d + timedelta(days=1), sales, "JCC card settlement", "CREDIT_TRANSFER")
        week_cash += int(sales * 0.12)
        if d.weekday() == 0 and week_cash:
            add(d, week_cash, "Cash deposit, Ledra St branch", "CASH_DEPOSIT")
            week_cash = 0
        d += timedelta(days=1)

    # --- Monthly fixed costs ------------------------------------------------------
    for y, m in _months(start, today):
        add(_working(date(y, m, 1)), -240_000, "Rent, Onasagorou St premises", "STANDING_ORDER")
        add(
            _working(date(y, m, 10)),
            -200_000,
            "Social insurance & GHS contributions",
            "DIRECT_DEBIT",
        )
        add(
            _working(date(y, m, 16)),
            -int(rng.uniform(82_000, 98_000)),
            "EAC electricity",
            "DIRECT_DEBIT",
        )
        add(_working(date(y, m, 15)), -9_200, "Water Board of Nicosia", "DIRECT_DEBIT")
        add(_working(date(y, m, 3)), -23_000, "JCC terminal fees", "DIRECT_DEBIT")
        add(_last_working_day(y, m), -800_000, "Payroll, 6 employees", "SALARY")
        add(_working(date(y, m, 28)) if m != 2 else _working(date(y, m, 26)), -85_000,
            "Owner drawings", "INTERNAL_TRANSFER")  # fmt: skip
        add(
            _working(date(y, m, 6)),
            -35_000,
            f"Lemesos Packaging Ltd, inv {y}{m:02d}",
            "DEBIT_TRANSFER",
        )
        if m == 12:
            add(_working(date(y, 12, 18)), -800_000, "13th salary, 6 employees", "SALARY")
        if m % 3 == 2:  # quarterly bulk order (Feb, May, Aug, Nov); the next one is BILL-0201
            add(_working(date(y, m, 12)), -BULK_ORDER_CENTS[m],
                "Pentadaktylos Flour Mills Ltd, quarterly bulk order", "DEBIT_TRANSFER")  # fmt: skip

    # --- Suppliers on terms -----------------------------------------------------------
    d = start
    while d < today:
        if d.weekday() == 1 and (d - start).days % 14 >= 7:
            add(
                d,
                -int(rng.uniform(118_000, 134_000)),
                "Pentadaktylos Flour Mills Ltd",
                "DEBIT_TRANSFER",
            )
        if d.weekday() == 3:
            add(d, -int(rng.uniform(44_000, 52_000)), "Troodos Dairy Co-op", "DEBIT_TRANSFER")
        d += timedelta(days=1)

    # --- Quarterly VAT payments already made -------------------------------------
    for q_end, amount in ((date(today.year, 3, 31), 470_000), (date(today.year, 6, 30), 490_000),
                          (date(today.year, 9, 30), 520_000)):  # fmt: skip
        add(vat_due_date(q_end), -amount, f"VAT payment, Q{(q_end.month - 1) // 3 + 1}", "TAX")

    # --- Customer invoices (Jinius) and their receipts --------------------------------
    invoices: list[Invoice] = []
    n = 1
    for y, m in _months(start, today - timedelta(days=40)):
        for cust, amount in (("CUS-HOTEL", 185_000), ("CUS-CAFE", 82_000), ("CUS-OFFICE", 115_000),
                             ("CUS-SCHOOL", 107_000), ("CUS-MARKET", 60_000),
                             ("CUS-NURSERY", 45_000), ("CUS-DELI", 40_000)):  # fmt: skip
            issue = date(y, m, 1) + timedelta(days=rng.randint(0, 5))
            due = issue + timedelta(days=30)
            c = CUSTOMER_BY_ID[cust]
            paid = due + timedelta(days=c.avg_days_late + rng.randint(-4, 4))
            amt = int(amount * rng.uniform(0.9, 1.1))
            if paid < today:
                invoices.append(_inv(n, c, issue, due, amt, InvoiceStatus.PAID, paid))
                add(paid, amt, f"Transfer from {c.name}, INV-{n:04d}", "CREDIT_TRANSFER")
                n += 1
    # Two overdue (the demo's "two customers haven't paid") and recent open ones.
    hotel, cafe = CUSTOMER_BY_ID["CUS-HOTEL"], CUSTOMER_BY_ID["CUS-CAFE"]
    invoices.append(_inv(n, hotel, today - timedelta(days=58), today - timedelta(days=28), 192_000,
                         InvoiceStatus.OVERDUE))  # fmt: skip
    invoices.append(_inv(n + 1, cafe, today - timedelta(days=46), today - timedelta(days=16), 86_000,
                         InvoiceStatus.OVERDUE))  # fmt: skip
    n += 2
    for cust, days_ago, amount in (("CUS-OFFICE", 20, 120_000), ("CUS-NURSERY", 17, 46_000),
                                   ("CUS-DELI", 14, 41_000), ("CUS-SCHOOL", 12, 111_000),
                                   ("CUS-MARKET", 10, 61_000),
                                   ("CUS-HOTEL", 8, 178_000), ("CUS-CAFE", 5, 80_000)):  # fmt: skip
        issue = today - timedelta(days=days_ago)
        invoices.append(_inv(n, CUSTOMER_BY_ID[cust], issue, issue + timedelta(days=30), amount,
                             InvoiceStatus.OPEN))  # fmt: skip
        n += 1

    # --- Bills to pay (upcoming supplier invoices) --------------------------------------
    feb = date(today.year + (1 if today.month > 2 else 0), 2, 1)
    bills = [
        _bill("BILL-0101", "SUP-FLOUR", today + timedelta(days=4), 126_000, "Bi-weekly flour"),
        _bill("BILL-0102", "SUP-DAIRY", today + timedelta(days=6), 48_500, "Weekly dairy"),
        _bill("BILL-0103", "SUP-OVEN", today + timedelta(days=21), 64_000, "Oven deck service"),
        _bill("BILL-0104", "SUP-PACK", today + timedelta(days=9), 41_000, "Christmas boxes"),
        _bill(
            "BILL-0105",
            "SUP-DAIRY",
            today + timedelta(days=42),
            160_000,
            "Christmas butter and cream (December deliveries)",
        ),  # fmt: skip
        _bill(
            "BILL-0201",
            "SUP-FLOUR",
            date(feb.year, 2, 12),
            BULK_ORDER_CENTS[2],
            "Quarterly bulk order: flour, semolina, sugar",
            terms_days=10,
        ),  # fmt: skip
    ]

    # --- Opening balance so that today's balance matches the target -------------------
    net = sum(c for _, c, _, _ in txs)
    opening = TARGET_BALANCE_TODAY - net
    txs.sort(key=lambda t: t[0])
    transactions = [
        Transaction(
            transaction_id=f"TX{i:05d}",
            account_id=CURRENT,
            amount_cents=c,
            currency="EUR",
            description=desc,
            posting_date=d,
            value_date=d,
            type=kind,
        )
        for i, (d, c, desc, kind) in enumerate(txs, start=1)
    ]
    transactions.append(
        Transaction(transaction_id="TX-SAV-1", account_id=SAVINGS, amount_cents=SAVINGS_BALANCE,
                    currency="EUR", description="Opening balance", posting_date=start, type="INTERNAL_TRANSFER")
    )  # fmt: skip

    sales = [
        Sale(sale_id=f"S-{i:04d}", date=today - timedelta(days=k), channel="Jinius marketplace",
             amount_cents=int(rng.uniform(1_800, 9_500)))
        for i, k in enumerate(range(1, 120, 3), start=1)
    ]  # fmt: skip

    return Scenario(
        today=today,
        business={
            "name": "Maria's Bakery",
            "name_el": "Φούρνος της Μαρίας",
            "owner": "Maria",
            "sector": "bakery",
            "city": "Nicosia",
            "vat_number": "CY10000000X",
            "opening_balance_cents": opening,
        },
        accounts=[
            Account(
                account_id=CURRENT,
                iban="CY61002003570000357012345601",
                name="Business Current Account",
                type="CURRENT",
                currency="EUR",
            ),
            Account(
                account_id=SAVINGS,
                iban="CY34002003570000357012345602",
                name="Business Savings",
                type="SAVINGS",
                currency="EUR",
            ),
        ],  # fmt: skip
        balances={
            CURRENT: Balance(
                account_id=CURRENT,
                available_cents=TARGET_BALANCE_TODAY,
                current_cents=TARGET_BALANCE_TODAY,
                currency="EUR",
            ),
            SAVINGS: Balance(
                account_id=SAVINGS,
                available_cents=SAVINGS_BALANCE,
                current_cents=SAVINGS_BALANCE,
                currency="EUR",
            ),
        },  # fmt: skip
        transactions=transactions,
        invoices=invoices,
        bills=bills,
        sales=sales,
    )


def _inv(n, c: Customer, issue, due, amount, status, paid=None) -> Invoice:
    return Invoice(
        invoice_id=f"INV-{n:04d}",
        number=f"{n:04d}",
        customer_id=c.customer_id,
        customer_name=c.name,
        customer_email=c.email,
        issue_date=issue,
        due_date=due,
        amount_cents=amount,
        currency="EUR",
        status=status,
        paid_date=paid,
        customer_type=c.kind,
    )


def _bill(bill_id, supplier_id, due, amount, description, terms_days=0) -> Bill:
    s = SUPPLIER_BY_ID[supplier_id]
    return Bill(
        bill_id=bill_id,
        supplier_id=s.supplier_id,
        supplier_name=s.name,
        supplier_iban=s.iban,
        supplier_bic=s.bic,
        description=description,
        due_date=due,
        latest_date=due + timedelta(days=terms_days),
        amount_cents=amount,
        currency="EUR",
    )

# ruff: noqa: E501  (bilingual seed text)
"""The demo bakery's inventory, generated relative to `today` like the rest of the scenario.

Equipment ties to the scenario: the deck oven is serviced every quarter by Kition Oven Services and
its next visit is the scenario's own bill (BILL-0103, €640). Purchase dates and prices are fixed;
service dates follow `today` so every rehearsal tells the same story. Stock usage is not stored:
it is read from the account history (the supplier payments) by the engine. All names are fictional.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.demo.scenario import build_scenario

OVEN_SERVICE_BILL = "BILL-0103"


def _quarters_back(last: date, n: int) -> list[date]:
    out, d = [], last
    for _ in range(n):
        out.append(d)
        m = d.month - 3
        y = d.year + (m - 1) // 12
        d = date(y, (m - 1) % 12 + 1, min(d.day, 28))
    return list(reversed(out))


def assets(today: date) -> list[dict[str, Any]]:
    bill = next((b for b in build_scenario(today).bills if b.bill_id == OVEN_SERVICE_BILL), None)
    oven_service = bill.due_date if bill else today + timedelta(days=21)
    # Kition's quarterly visits: the last eight, getting dearer (the scenario's €640 is the latest).
    history_dates = _quarters_back(oven_service - timedelta(days=91), 8)
    costs = [52_000, 53_500, 55_000, 57_000, 59_000, 61_000, 62_500, 64_000]
    return [
        {
            "id": "asset-oven",
            "kind": "oven",
            "category": "oven",
            "name": "Deck oven, 3 decks",
            "name_el": "Φούρνος δαπέδου, 3 θάλαμοι",
            "purchase_date": "2014-03-10",
            "purchase_price_cents": 520_000,
            "expected_life_years": 13,
            "condition": "worn",
            "service_interval_months": 3,
            "next_service": oven_service.isoformat(),
            "service_cost_cents": 64_000,
            "service_provider": "Kition Oven Services",
            "service_bill_id": OVEN_SERVICE_BILL,
            "warranty_until": None,
            "energy_kwh_day": 62.0,
            "quality": {"grade": "Deck", "grade_el": "Δαπέδου", "decks": 3, "certs": ["CE"]},
            "rating": 4.4,
            "replacement_offer_id": "oven-deck-4-orites",
            "issue": "Full on Fridays, Saturdays and all of December, and every service costs more.",
            "issue_el": "Γεμάτος Παρασκευή, Σάββατο και όλο τον Δεκέμβριο, και κάθε συντήρηση κοστίζει περισσότερο.",
            "service_history": [
                {"date": d.isoformat(), "cost_cents": c}
                for d, c in zip(history_dates, costs, strict=True)
            ],
        },
        {
            "id": "asset-mixer",
            "kind": "mixer",
            "category": "mixer",
            "name": "Spiral mixer, 60 L",
            "name_el": "Ζυμωτήριο σπιράλ, 60 λίτρα",
            "purchase_date": "2017-09-04",
            "purchase_price_cents": 260_000,
            "expected_life_years": 15,
            "condition": "good",
            "service_interval_months": 12,
            "next_service": (today + timedelta(days=86)).isoformat(),
            "service_cost_cents": 18_000,
            "service_provider": "Troulloi Bakery Equipment",
            "warranty_until": None,
            "energy_kwh_day": 6.5,
            "quality": {"grade": "Spiral", "grade_el": "Σπιράλ", "capacity_l": 60, "certs": ["CE"]},
            "rating": 4.4,
            "service_history": [],
        },
        {
            "id": "asset-fridge",
            "kind": "fridge",
            "category": "fridge",
            "name": "Display fridge, 1.5 m",
            "name_el": "Βιτρίνα ψυγείο, 1,5 μ.",
            "purchase_date": "2019-05-15",
            "purchase_price_cents": 320_000,
            "expected_life_years": 10,
            "condition": "fair",
            "service_interval_months": 6,
            "next_service": (today + timedelta(days=118)).isoformat(),
            "service_cost_cents": 12_000,
            "service_provider": "Lakatamia Cooling Services",
            "warranty_until": None,
            "energy_kwh_day": 9.5,
            "quality": {},
            "rating": 4.2,
            "service_history": [],
        },
        {
            "id": "asset-proofer",
            "kind": "proofer",
            "category": "proofer",
            "name": "Proofing cabinet, 16 trays",
            "name_el": "Θάλαμος ωρίμανσης, 16 ταψιά",
            "purchase_date": "2021-02-01",
            "purchase_price_cents": 180_000,
            "expected_life_years": 12,
            "condition": "fair",
            "service_interval_months": 12,
            "next_service": (today + timedelta(days=160)).isoformat(),
            "service_cost_cents": 9_000,
            "service_provider": "Troulloi Bakery Equipment",
            "warranty_until": (today + timedelta(days=65)).isoformat(),
            "energy_kwh_day": 4.0,
            "quality": {},
            "rating": 4.3,
            "issue": "Door seal worn: humidity drops on long proofs.",
            "issue_el": "Φθαρμένο λάστιχο πόρτας: η υγρασία πέφτει στις μεγάλες ωριμάνσεις.",
            "service_history": [],
        },
        {
            "id": "asset-van",
            "kind": "van",
            "category": "van",
            "name": "Delivery van",
            "name_el": "Βαν διανομής",
            "purchase_date": "2018-06-20",
            "purchase_price_cents": 1_850_000,
            "expected_life_years": 10,
            "condition": "fair",
            "service_interval_months": 12,
            "next_service": (today + timedelta(days=73)).isoformat(),
            "service_cost_cents": 42_000,
            "service_provider": "Strovolos Motors",
            "warranty_until": None,
            "energy_kwh_day": None,
            "quality": {},
            "rating": 4.2,
            "issue": "Annual service and roadworthiness test (MOT).",
            "issue_el": "Ετήσιο σέρβις και τεχνικός έλεγχος (ΜΟΤ).",
            "service_history": [],
        },
        {
            "id": "asset-pos",
            "kind": "pos",
            "category": "pos",
            "name": "POS card terminal",
            "name_el": "Τερματικό καρτών POS",
            "purchase_date": "2022-04-01",
            "purchase_price_cents": 45_000,
            "expected_life_years": 6,
            "condition": "good",
            "service_interval_months": None,
            "next_service": None,
            "service_cost_cents": 0,
            "service_provider": "JCC Payment Systems",
            "warranty_until": None,
            "energy_kwh_day": 0.2,
            "quality": {},
            "rating": 4.3,
            "service_history": [],
        },
    ]


def stock() -> list[dict[str, Any]]:
    """Levels are what's on the shelf today. Usage comes from the purchase history: `usage.supplier`
    (a share of that supplier's payments on the statement) or `usage.units_per_year` (bought only in
    the quarterly bulk order, whose payment on the statement also carries flour)."""
    return [
        {
            "id": "stock-flour",
            "category": "flour",
            "name": "Flour T55, 25 kg sacks",
            "name_el": "Αλεύρι τύπου 55, σακιά 25 κιλών",
            "unit": "sack",
            "unit_el": "σακί",
            "level": 52,
            "lead_days": 2,
            "safety_days": 2,
            "supplier": "Pentadaktylos Flour Mills Ltd",
            "unit_price_cents": 2_400,
            # The rest of the Pentadaktylos payments is the semolina and sugar in the bulk order.
            "usage": {"supplier": "Pentadaktylos Flour Mills Ltd", "share": 0.58},
            "delivery_keywords": ["flour"],
        },
        {
            "id": "stock-semolina",
            "category": "semolina",
            "name": "Fine semolina, 25 kg sacks",
            "name_el": "Σιμιγδάλι ψιλό, σακιά 25 κιλών",
            "unit": "sack",
            "unit_el": "σακί",
            "level": 18,
            "lead_days": 2,
            "safety_days": 3,
            "supplier": "Pentadaktylos Flour Mills Ltd",
            "unit_price_cents": 2_750,
            "usage": {"units_per_year": 480},
            "delivery_keywords": ["semolina"],
        },
        {
            "id": "stock-butter",
            "category": "butter",
            "name": "Butter 82%, 1 kg blocks",
            "name_el": "Βούτυρο 82%, πλάκες 1 κιλού",
            "unit": "kg",
            "unit_el": "κιλό",
            "level": 34,
            "lead_days": 1,
            "safety_days": 1,
            "supplier": "Troodos Dairy Co-op",
            "unit_price_cents": 900,
            "usage": {"supplier": "Troodos Dairy Co-op", "share": 0.557},
            "delivery_keywords": ["dairy"],
        },
        {
            "id": "stock-eggs",
            "category": "eggs",
            "name": "Eggs class A, trays of 30",
            "name_el": "Αυγά κατηγορίας Α, θήκες 30 τεμαχίων",
            "unit": "tray",
            "unit_el": "θήκη",
            "level": 56,
            "lead_days": 1,
            "safety_days": 1,
            "supplier": "Troodos Dairy Co-op",
            "unit_price_cents": 430,
            "usage": {"supplier": "Troodos Dairy Co-op", "share": 0.443},
            "delivery_keywords": ["dairy"],
        },
        {
            "id": "stock-sugar",
            "category": "sugar",
            "name": "White sugar, 25 kg sacks",
            "name_el": "Λευκή ζάχαρη, σακιά 25 κιλών",
            "unit": "sack",
            "unit_el": "σακί",
            "level": 140,
            "lead_days": 2,
            "safety_days": 3,
            "supplier": "Pentadaktylos Flour Mills Ltd",
            "unit_price_cents": 2_200,
            "usage": {"units_per_year": 600},
            "delivery_keywords": ["sugar"],
        },
        {
            "id": "stock-boxes",
            "category": "packaging",
            "name": "Cake boxes, packs of 100",
            "name_el": "Κουτιά γλυκών, πακέτα των 100",
            "unit": "pack",
            "unit_el": "πακέτο",
            "level": 6,
            "lead_days": 2,
            "safety_days": 3,
            "supplier": "Lemesos Packaging Ltd",
            "unit_price_cents": 3_500,
            "usage": {"supplier": "Lemesos Packaging Ltd", "share": 1.0},
            "delivery_keywords": ["boxes"],
        },
    ]

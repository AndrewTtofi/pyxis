"""Offers engine: pure functions over the offers provider, the current purchases and saved state.

Nothing here touches the database. Rules, simple enough to say out loud:
- Same quality: same category, same grade (when the current one has a grade), at least the same
  certifications, every numeric spec within 5%, and a rating no more than 0.3 below.
- A cost cut is the cheapest same-quality offer that saves at least 3% on what is bought today.
- Savings are yearly figures (units a year x price difference). They never touch the 90-day
  forecast: switching is a quote request through Jinius Tenders, not a payment.
Contract: docs/offers-api.md.
"""

from __future__ import annotations

import copy
import re
from datetime import date
from functools import lru_cache
from typing import Any

from app.agents.text import eur
from app.assistant.intents import normalise
from app.data import load_data
from app.integrations.offers.base import Offer, OffersProvider, fits_workspace
from app.integrations.offers.demo import CATALOGUE_FILE

MIN_SAVING_PCT = 3.0
SPEC_TOLERANCE = 0.05
RATING_SLACK = 0.3
GOOD_RATING = 4.0  # "best" and the afford hint only pick offers rated at least this
CHANNEL = "jinius_tenders"

SOURCE_NOTE = (
    "Demo catalogue: fictional suppliers presented as listed on the Jinius marketplace, with "
    "invented prices. Live Jinius marketplace prices replace it once the API is available."
)
SOURCE_NOTE_EL = (
    "Κατάλογος επίδειξης: φανταστικοί προμηθευτές, όπως θα εμφανίζονταν στην αγορά του Jinius, με "
    "ενδεικτικές τιμές. Θα αντικατασταθεί από τις πραγματικές τιμές της αγοράς Jinius μόλις "
    "διατεθεί το API."
)
SOURCE_NOTE_LIVE = "Prices from the Jinius marketplace."
SOURCE_NOTE_LIVE_EL = "Τιμές από την αγορά του Jinius."

# ---- Query understanding (EN + EL, against normalised text) ---------------------------------
# Order matters: more specific categories first (oven service before oven, mobile plan before
# phone, car insurance before car).
CATEGORY_PATTERNS: list[tuple[str, str]] = [
    (
        "oven_service",
        r"oven (deck )?servic|oven maintenance|servic\w* (of )?(the |my )?oven|"
        r"συντηρησ\w* φουρν|σερβισ φουρν|τεχνικ\w* φουρν",
    ),
    ("card_fees", r"card (terminal|fees|machine)|terminal fees|\bpos\b|τερματικ|χρεωσ\w* καρτ"),
    (
        "mobile_plan",
        r"mobile (phone )?plan|phone plan|data plan|sim only|προγραμμα κινητ|"
        r"πακετο κινητ|συμβολαιο κινητ|κινητη τηλεφωνια",
    ),
    (
        "insurance_car",
        r"car insurance|motor insurance|insur\w* (for )?(my |the )?car|"
        r"ασφαλει\w* (του )?(αυτοκινητ|αμαξι|οχηματ)|ασφαλιστρ\w* αυτοκινητ",
    ),
    (
        "insurance_home",
        r"home insurance|house insurance|insur\w* (for )?(my |the )?(home|house)|"
        r"ασφαλει\w* (του )?(σπιτι|κατοικι)",
    ),
    ("semolina", r"semolina|σιμιγδαλ"),
    ("flour", r"\bflour|αλευρ"),
    ("sugar", r"\bsugar|ζαχαρ"),
    ("butter", r"\bbutter|βουτυρ"),
    ("eggs", r"\beggs?\b|αυγ(α|ο|ων)\b"),
    ("yeast", r"\byeast|μαγια"),
    ("sesame", r"sesame|σουσαμ"),
    ("packaging", r"\bbox(es)?\b|\bbags?\b|packag|κουτι|σακουλ|συσκευασι"),
    ("mixer", r"\bmixer|ζυμωτ|μιξερ|κνεαντ"),
    ("oven", r"\bovens?\b|φουρν(ο|οσ|ου|οι|ουσ|ων)\b"),
    ("laptop", r"laptop|notebook|computer|λαπτοπ|λαπ τοπ|φορητ\w* υπολογιστ|υπολογιστ"),
    ("phone", r"smartphone|\bphones?\b|κινητο( τηλεφωνο)?\b|κινητα\b|τηλεφωνο\b"),
    ("groceries", r"grocer|supermarket|food basket|\bbasket\b|σουπερ ?μαρκετ|καλαθι|τροφιμα"),
]

# For the words in replies and titles.
CATEGORY_LABELS: dict[str, tuple[str, str]] = {
    "flour": ("flour", "αλεύρι"),
    "semolina": ("semolina", "σιμιγδάλι"),
    "sugar": ("sugar", "ζάχαρη"),
    "butter": ("butter", "βούτυρο"),
    "eggs": ("eggs", "αυγά"),
    "yeast": ("yeast", "μαγιά"),
    "sesame": ("sesame", "σουσάμι"),
    "packaging": ("packaging", "συσκευασίες"),
    "oven": ("ovens", "φούρνοι"),
    "mixer": ("mixers", "ζυμωτήρια"),
    "card_fees": ("card terminal plans", "προγράμματα τερματικού καρτών"),
    "oven_service": ("oven servicing", "συντήρηση φούρνου"),
    "laptop": ("laptops", "λάπτοπ"),
    "phone": ("phones", "κινητά τηλέφωνα"),
    "mobile_plan": ("mobile plans", "προγράμματα κινητής"),
    "insurance_home": ("home insurance", "ασφάλεια κατοικίας"),
    "insurance_car": ("car insurance", "ασφάλεια αυτοκινήτου"),
    "groceries": ("groceries", "ψώνια σούπερ μάρκετ"),
}

# Numeric specs compared within 5%: (EN label, EL label, unit suffix).
SPECS: dict[str, tuple[str, str, str]] = {
    "protein_pct": ("Protein", "Πρωτεΐνη", "%"),
    "fat_pct": ("Fat", "Λιπαρά", "%"),
    "data_gb": ("Data", "Δεδομένα", " GB"),
    "ram_gb": ("RAM", "Μνήμη RAM", " GB"),
    "storage_gb": ("Storage", "Αποθηκευτικός χώρος", " GB"),
    "decks": ("Decks", "Θάλαμοι", ""),
    "trays": ("Trays", "Ταψιά", ""),
    "capacity_l": ("Bowl", "Κάδος", " L"),
    "cover_eur": ("Cover", "Κάλυψη", " €"),
    "items": ("Items", "Προϊόντα", ""),
}


def detect_category(text: str) -> str | None:
    """The offers category in a (raw or normalised) query, EN or EL."""
    t = normalise(text)
    for key, pattern in CATEGORY_PATTERNS:
        if re.search(pattern, t):
            return key
    return None


# Greek accusative where it differs from the nominative ("προσφορές για φούρνους").
CATEGORY_LABELS_EL_ACC = {"oven": "φούρνους"}


def category_label(category: str | None, lang: str, case: str = "nom") -> str:
    en, el = CATEGORY_LABELS.get(category or "", (category or "", category or ""))
    if lang == "el" and case == "acc":
        return CATEGORY_LABELS_EL_ACC.get(category or "", el)
    return el if lang == "el" else en


# ---- Same quality ---------------------------------------------------------------------------
def _num(v: float, lang: str) -> str:
    text = f"{v:,.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"
    if lang == "el":
        text = text.replace(",", "§").replace(".", ",").replace("§", ".")
    return text


def _rating(v: float, lang: str) -> str:
    text = f"{v:.1f}"
    return text.replace(".", ",") if lang == "el" else text


def same_quality(current: Offer, candidate: Offer) -> dict[str, Any]:
    """Is the candidate the same quality as what is bought today? With reasons in EN and EL."""
    en: list[str] = []
    el: list[str] = []
    ok = True
    if candidate.category != current.category:
        return {
            "same_quality": False,
            "reasons": ["Different product"],
            "reasons_el": ["Διαφορετικό προϊόν"],
        }
    cq, kq = current.quality, candidate.quality
    grade = cq.get("grade")
    if grade:
        g_el = cq.get("grade_el", grade)
        if kq.get("grade") == grade:
            en.append(f"Same grade {grade}")
            el.append(f"Ίδια κατηγορία: {g_el}")
        else:
            ok = False
            other = kq.get("grade") or "unknown"
            en.append(f"Grade {other}, not {grade}")
            el.append(f"Κατηγορία {kq.get('grade_el', other)} αντί για {g_el}")
    have = set(kq.get("certs") or [])
    for cert in cq.get("certs") or []:
        if cert in have:
            en.append(f"Also {cert}")
            el.append(f"Επίσης {cert}")
        else:
            ok = False
            en.append(f"No {cert}")
            el.append(f"Χωρίς {cert}")
    for key, (l_en, l_el, unit) in SPECS.items():
        if key not in cq:
            continue
        a, b = cq[key], kq.get(key)
        if b is None:
            ok = False
            en.append(f"{l_en} not stated")
            el.append(f"{l_el}: δεν αναφέρεται")
            continue
        close = abs(b - a) <= SPEC_TOLERANCE * abs(a) if a else b == a
        tail_en = "" if close else ": too different"
        tail_el = "" if close else ": μεγάλη διαφορά"
        if a == b:
            en.append(f"Same {l_en.lower()} {_num(a, 'en')}{unit}")
            el.append(f"{l_el}: ίδια, {_num(a, 'el')}{unit}")
        else:
            en.append(f"{l_en} {_num(b, 'en')}{unit} vs {_num(a, 'en')}{unit}{tail_en}")
            el.append(f"{l_el} {_num(b, 'el')}{unit} έναντι {_num(a, 'el')}{unit}{tail_el}")
        ok = ok and close
    if candidate.rating >= current.rating - RATING_SLACK:
        en.append(f"Rated {_rating(candidate.rating, 'en')} vs {_rating(current.rating, 'en')}")
        el.append(
            f"Βαθμολογία {_rating(candidate.rating, 'el')} έναντι {_rating(current.rating, 'el')}"
        )
    else:
        ok = False
        en.append(
            f"Rated {_rating(candidate.rating, 'en')} vs {_rating(current.rating, 'en')}: lower"
        )
        el.append(
            f"Βαθμολογία {_rating(candidate.rating, 'el')} έναντι "
            f"{_rating(current.rating, 'el')}: χαμηλότερη"
        )
    return {"same_quality": ok, "reasons": en, "reasons_el": el}


# ---- Search ---------------------------------------------------------------------------------
def offer_out(o: Offer) -> dict[str, Any]:
    return o.model_dump()


def source_notes(provider: OffersProvider) -> tuple[str, str]:
    from app.integrations.offers.demo import DemoCatalogueOffers

    if isinstance(provider, DemoCatalogueOffers):
        return SOURCE_NOTE, SOURCE_NOTE_EL
    return SOURCE_NOTE_LIVE, SOURCE_NOTE_LIVE_EL


def search(
    provider: OffersProvider,
    q: str,
    workspace: str | None = None,
    max_cents: int | None = None,
) -> dict[str, Any]:
    """Offers for a query, cheapest first; `best` marks the cheapest well-rated one."""
    category = detect_category(q)
    found = provider.search(q, category, workspace)
    found = [o for o in found if fits_workspace(o, workspace)]
    if max_cents is not None:
        found = [o for o in found if o.unit_price_cents <= max_cents]
    found.sort(key=lambda o: (o.unit_price_cents, -o.rating, o.id))
    best = next((o for o in found if o.rating >= GOOD_RATING), found[0] if found else None)
    note, note_el = source_notes(provider)
    return {
        "query": q,
        "category": category,
        "results": [
            offer_out(o)
            | {
                "total_cents": o.unit_price_cents * max(1, o.min_order_units),
                "same_quality": None,
                "best": best is not None and o.id == best.id,
            }
            for o in found
        ],
        "source_note": note,
        "source_note_el": note_el,
    }


def cheapest_comparable(
    provider: OffersProvider, category: str, workspace: str | None, below_cents: int
) -> Offer | None:
    """The cheapest well-rated offer in a category, if it costs less than `below_cents`."""
    pool = [
        o
        for o in provider.search("", category, workspace)
        if o.rating >= GOOD_RATING and o.unit_price_cents < below_cents
    ]
    return min(pool, key=lambda o: (o.unit_price_cents, -o.rating), default=None)


# ---- What is bought today -------------------------------------------------------------------
def _current_raw() -> list[dict[str, Any]]:
    return copy.deepcopy(load_data(CATALOGUE_FILE)["current"])


@lru_cache
def _current_categories() -> dict[str, frozenset[str]]:
    out: dict[str, set[str]] = {"business": set(), "personal": set()}
    for c in load_data(CATALOGUE_FILE)["current"]:
        out.setdefault(c["workspace"], set()).add(c["category"])
    return {k: frozenset(v) for k, v in out.items()}


def current_categories(workspace: str) -> frozenset[str]:
    """Categories with a current purchase on that side (a cost cut can exist for them)."""
    return _current_categories().get(workspace, frozenset())


def personal_figures(today: date, personal_state: dict | None) -> dict[str, Any]:
    """The mobile plan and the average weekly groceries, read from the personal accounts."""
    from app.personal import engine as personal

    sc = personal.scenario(today)
    state = personal.normalise(personal_state)
    txs = personal.transactions(sc, state)
    mobile = next(
        (t for t in txs if t["merchant"] == "Epic" and t["amount_cents"] < 0), None
    )  # newest first
    spend = personal._spend_by_month(txs)
    months = personal._full_months(today)
    groceries_month = personal._avg(spend, months, ("groceries",))
    weekly = round(groceries_month * 12 / 52 / 10) * 10  # to the nearest 10 cents
    shops: dict[str, int] = {}
    for t in txs:
        if t["category"] == "groceries" and t["date"][:7] in months and t["amount_cents"] < 0:
            shops[t["merchant"]] = shops.get(t["merchant"], 0) - t["amount_cents"]
    top = [m for m, _ in sorted(shops.items(), key=lambda kv: -kv[1])[:3]]
    return {
        "mobile_cents": -mobile["amount_cents"] if mobile else 0,
        "groceries_weekly_cents": weekly,
        "groceries_shops": top,
    }


def current_purchases(
    workspace: str, today: date, personal_state: dict | None = None
) -> list[dict[str, Any]]:
    """What is bought today (each with `units_per_year`, labels and the basis), for one side."""
    rows = [c for c in _current_raw() if c["workspace"] == workspace]
    if workspace == "personal":
        figs = personal_figures(today, personal_state)
        for c in rows:
            if c.get("derive") == "mobile_plan":
                c["unit_price_cents"] = figs["mobile_cents"]
            elif c.get("derive") == "groceries":
                c["unit_price_cents"] = figs["groceries_weekly_cents"]
                if figs["groceries_shops"]:
                    c["supplier"] = ", ".join(figs["groceries_shops"])
    return [c for c in rows if c["unit_price_cents"] > 0]


def _as_offer(c: dict[str, Any]) -> Offer:
    return Offer(**{k: v for k, v in c.items() if k in Offer.model_fields})


# ---- Savings (cost cuts) --------------------------------------------------------------------
def default_state() -> dict[str, Any]:
    return {"decided": {}}  # item id -> {"status": switched|dismissed, "candidate_id": ...}


def normalise_state(state: dict[str, Any] | None) -> dict[str, Any]:
    base = default_state()
    if state:
        base.update(copy.deepcopy(state))
    return base


def _price(cents: int, unit: str, lang: str) -> str:
    return f"{eur(cents, lang)}/{unit}"


def savings(
    provider: OffersProvider,
    workspace: str,
    today: date,
    state: dict[str, Any],
    personal_state: dict | None = None,
) -> dict[str, Any]:
    """Cost-cut opportunities: the cheapest same-quality offer saving at least 3%."""
    items = []
    catalogue = [o for o in provider.catalogue() if fits_workspace(o, workspace)]
    for c in current_purchases(workspace, today, personal_state):
        cur = _as_offer(c)
        best = None
        for o in catalogue:
            if o.category != cur.category or o.unit_price_cents >= cur.unit_price_cents:
                continue
            pct = (cur.unit_price_cents - o.unit_price_cents) / cur.unit_price_cents * 100
            if pct < MIN_SAVING_PCT:
                continue
            sq = same_quality(cur, o)
            if not sq["same_quality"]:
                continue
            if best is None or o.unit_price_cents < best[0].unit_price_cents:
                best = (o, sq, pct)
        if best is None:
            continue
        cand, sq, pct = best
        item_id = "sw-" + cur.id.removeprefix("cur-")
        units = int(c["units_per_year"])
        decided = state["decided"].get(item_id, {})
        status = decided.get("status", "open")
        label, label_el = c["label"], c["label_el"]
        items.append(
            {
                "id": item_id,
                "category": cur.category,
                "current": offer_out(cur),
                "candidate": offer_out(cand),
                "same_quality": True,
                "reasons": sq["reasons"],
                "reasons_el": sq["reasons_el"],
                "units_per_year": units,
                "saving_year_cents": units * (cur.unit_price_cents - cand.unit_price_cents),
                "saving_pct": round(pct, 1),
                "status": status,
                "label": label,
                "label_el": label_el,
                "title": f"Switch {label} to {cand.supplier}",
                "title_el": f"Αλλαγή προμηθευτή για {label_el}: {cand.supplier}",
                "basis": c["basis"],
                "basis_el": c["basis_el"],
            }
        )
    items.sort(key=lambda i: (-i["saving_year_cents"], i["id"]))
    live = [i for i in items if i["status"] != "dismissed"]
    note, note_el = source_notes(provider)
    return {
        "workspace": workspace,
        "total_year_cents": sum(i["saving_year_cents"] for i in live),
        "open_year_cents": sum(i["saving_year_cents"] for i in items if i["status"] == "open"),
        "switched_year_cents": sum(
            i["saving_year_cents"] for i in items if i["status"] == "switched"
        ),
        "items": items,
        "source_note": note,
        "source_note_el": note_el,
    }


def quote_message(item: dict[str, Any]) -> tuple[str, str]:
    cand = item["candidate"]
    price_en = _price(cand["unit_price_cents"], cand["unit"], "en")
    price_el = _price(cand["unit_price_cents"], cand["unit_el"], "el")
    return (
        f"Quote request sent to {cand['supplier']} through Jinius Tenders, at {price_en}.",
        f"Το αίτημα προσφοράς στάλθηκε στην {cand['supplier']} μέσω Jinius Tenders, "
        f"στα {price_el}.",
    )


def audit_summary(item: dict[str, Any]) -> tuple[str, str]:
    cand = item["candidate"]
    s = item["saving_year_cents"]
    return (
        f"Asked {cand['supplier']} for a quote via Jinius Tenders: {item['label']} at "
        f"{_price(cand['unit_price_cents'], cand['unit'], 'en')} (about {eur(s)} a year less)",
        f"Αίτημα προσφοράς μέσω Jinius Tenders στην {cand['supplier']} για {item['label_el']}: "
        f"{_price(cand['unit_price_cents'], cand['unit_el'], 'el')} "
        f"(περίπου {eur(s, 'el')} λιγότερα τον χρόνο)",
    )

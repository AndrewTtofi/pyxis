"""Picked for you on the Jinius Marketplace, from what the person already does.

Interests come from the personal transactions (demo or imported statement), with rules simple
enough to say out loud:
- a subscription that is still running (a gym, Spotify, Netflix) is an interest straight away;
- otherwise, at least 3 payments in the last 90 days to matching shops (cafés, petrol stations,
  supermarkets, a vet, a school) make one.
A cancelled subscription stops being an interest. Each interest maps to Jinius Marketplace
categories (mock listings in api/data/jinius_marketplace.json, until the API is shared), and every
pick says why in one plain sentence ("You pay Olympia Fitness Strovolos every month: €45").
Picks are read only; buying one is the usual marketplace order (cash, Bank of Cyprus instalments
or a smart loan), which is audited there.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from app.agents.text import eur
from app.assistant.intents import normalise
from app.opportunities import marketplace
from app.personal import engine
from app.personal.scenario import PersonalScenario

WINDOW_DAYS = 90
MIN_PAYMENTS = 3
UNUSED_DAYS = 30  # a subscription not used for this long gets a gentle note
PER_ROUND = 2  # picks are interleaved two per interest, so the strongest show both items first


@dataclass(frozen=True)
class Interest:
    key: str
    label: tuple[str, str]
    merchants: str  # regex on the normalised merchant name
    categories: tuple[str, ...]  # Jinius Marketplace categories to pick from
    tx_categories: tuple[str, ...] = ()  # personal categories that count on their own
    exclude: str | None = (
        None  # merchants that look alike but aren't (e.g. "Coffee Island" isn't a gym)
    )


# Order = how much a pick helps, most first (fitness gear is used every week).
INTERESTS: tuple[Interest, ...] = (
    Interest("fitness", ("Fitness", "Γυμναστική"),
             r"\bgym|fitness|pilates|crossfit|yoga|γυμναστ", ("fitness",)),
    Interest("coffee", ("Coffee", "Καφές"),
             r"coffee|\bcaf(e|fe)\b|espresso|καφε", ("coffee",)),
    Interest("car", ("Your car", "Το αυτοκίνητό σας"),
             r"petrolina|\beko\b|\besso\b|\bshell\b|\bfuel|petrol|parking|καυσιμ|πρατηρι|σταθμευσ",
             ("car",)),
    Interest("cooking", ("Cooking at home", "Μαγείρεμα στο σπίτι"),
             r"alphamega|sklavenitis|lidl|supermarket|σουπερ ?μαρκετ|υπεραγορ", ("kitchen",),
             tx_categories=("groceries",), exclude=r"kiosk|periptero|περιπτερ"),
    Interest("music", ("Music", "Μουσική"),
             r"spotify|deezer|tidal|apple music|youtube music", ("music",)),
    Interest("movies", ("Movies and series", "Ταινίες και σειρές"),
             r"netflix|disney|cineplex|cinema|rialto|hbo|prime video|σινεμα", ("tv",)),
    Interest("kids", ("Kids and school", "Παιδιά και σχολείο"),
             r"school|σχολει|kindergarten|nursery|νηπιαγωγ|παιδικ|φροντιστηρι|toy ?(shop|store)",
             ("kids",)),
    Interest("pets", ("Pets", "Κατοικίδια"),
             r"\bpets?\b|pet ?shop|\bvet\b|veterin|κτηνιατρ|κατοικιδ", ("pets",)),
    Interest("cycling", ("Cycling", "Ποδήλατο"),
             r"\bbikes?\b|cycl|ποδηλατ", ("cycling", "bike")),
)  # fmt: skip
BY_KEY = {i.key: i for i in INTERESTS}


def _matches(i: Interest, merchant: str, category: str) -> bool:
    name = normalise(merchant)
    if i.exclude and re.search(i.exclude, name):
        return False
    return category in i.tx_categories or re.search(i.merchants, name) is not None


def detect(sc: PersonalScenario, state: dict) -> list[dict[str, Any]]:
    """The person's interests, in INTERESTS order, each with the plain reason."""
    since = (sc.today - timedelta(days=WINDOW_DAYS)).isoformat()
    spent = [
        t
        for t in engine.transactions(sc, state)
        if t["amount_cents"] < 0
        and t["category"] not in ("transfers", "income")
        and since <= t["date"] <= sc.today.isoformat()
    ]
    live = engine.active_subs(state, sc)
    live_merchants = {s.merchant for s, _ in live}
    stopped = {
        s.merchant for s in sc.subscriptions if s.key in state["cancelled"]
    } - live_merchants  # cancelled and not paid any other way
    out = []
    for i in INTERESTS:
        subs = [(s, p) for s, p in live if _matches(i, s.merchant, s.category)]
        if subs:
            sub, price = max(subs, key=lambda sp: sp[1])
            item = {
                "source": "subscription",
                "merchant": sub.merchant,
                "monthly_cents": price,
                "times": None,
                "why": f"You pay {sub.merchant} every month: {eur(price)}.",
                "why_el": f"Πληρώνετε {sub.merchant} κάθε μήνα: {eur(price, 'el')}.",
                "note": None,
                "note_el": None,
            }
            days = sub.last_used_days_ago
            if days is not None and days >= UNUSED_DAYS:
                item["note"] = (
                    f"You haven't been for {days} days. These can help you start again, "
                    "or you can cancel it on Save."
                )
                item["note_el"] = (
                    f"Δεν έχετε πάει εδώ και {days} ημέρες. Αυτά μπορεί να σας βοηθήσουν να "
                    "ξαναρχίσετε, ή μπορείτε να την ακυρώσετε στην Αποταμίευση."
                )
        else:
            rows = [
                t
                for t in spent
                if t["merchant"] not in stopped and _matches(i, t["merchant"], t["category"])
            ]
            if len(rows) < MIN_PAYMENTS:
                continue
            total = -sum(t["amount_cents"] for t in rows)
            by_merchant: dict[str, int] = {}
            for t in rows:
                by_merchant[t["merchant"]] = by_merchant.get(t["merchant"], 0) - t["amount_cents"]
            top = max(by_merchant.items(), key=lambda kv: (kv[1], kv[0]))[0]
            n = len(rows)
            item = {
                "source": "payments",
                "merchant": top,
                "monthly_cents": round(total * 30 / WINDOW_DAYS / 100) * 100,  # whole euros
                "times": n,
                "why": f"You paid {n} times in the last 3 months, {eur(total)} in all, "
                f"mostly at {top}.",
                "why_el": f"Πληρώσατε {n} φορές τους τελευταίους 3 μήνες, {eur(total, 'el')} "
                f"συνολικά, κυρίως στο {top}.",
                "note": None,
                "note_el": None,
            }
        out.append({"key": i.key, "label": i.label[0], "label_el": i.label[1]} | item)
    return out


def picks(
    sc: PersonalScenario,
    state: dict,
    balance_cents: int | None = None,
    ordered: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """Jinius Marketplace picks for the person's interests. `ordered` = listing ids already on
    their way (left out). Items are interleaved two per interest, cheapest first within one."""
    interests = detect(sc, state)
    pools: list[list[dict[str, Any]]] = []
    for it in interests:
        cats = BY_KEY[it["key"]].categories
        pool = [
            x for x in marketplace.listings() if x["category"] in cats and x["id"] not in ordered
        ]
        # The catalogue order inside a category is the curated one (gym towels before shoes).
        pool.sort(key=lambda x: (cats.index(x["category"]),))
        it["listing_ids"] = [x["id"] for x in pool]
        pools.append([_pick_out(x, it, balance_cents) for x in pool])
    items: list[dict[str, Any]] = []
    while any(pools):
        for pool in pools:
            items += pool[:PER_ROUND]
            del pool[:PER_ROUND]
    return {
        "interests": [it for it in interests if it["listing_ids"]],
        "items": items,
        "balance_cents": balance_cents,
        "source_note": "Sample Jinius Marketplace listings, until Jinius shares its catalogue",
        "source_note_el": (
            "Δείγμα προϊόντων του Jinius Marketplace, μέχρι η Jinius να διαθέσει τον κατάλογό της"
        ),
    }


def _pick_out(x: dict[str, Any], it: dict[str, Any], balance: int | None) -> dict[str, Any]:
    out = marketplace.listing_out(x)
    return out | {
        "cash_ok": None if balance is None else out["total_cents"] <= balance,
        "interest": it["key"],
        "interest_label": it["label"],
        "interest_label_el": it["label_el"],
        "why": it["why"],
        "why_el": it["why_el"],
        "reason": x.get("reason", ""),
        "reason_el": x.get("reason_el", ""),
    }

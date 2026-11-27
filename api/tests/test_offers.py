"""Offers and cost cuts (/offers), the Procurement agent and the account type (business only,
personal only or both): search in EN and EL, same-quality rules, savings totals, switch/dismiss
audited (quote request through Jinius Tenders), reset, 409 without a bank connection, and the
assistant keeping to the side the user has."""

from datetime import date

from sqlalchemy import func, select

from app.db import SessionLocal
from app.integrations.offers.base import Offer
from app.integrations.offers.demo import DemoCatalogueOffers
from app.models import AuditLog, OffersState, PlanAdjustment, Proposal
from app.offers import engine

TODAY = date(2026, 11, 27)
BUSINESS_TOTAL = 557_400  # €5,574 a year
PROFILE = {"name": "Maria's Bakery", "sector": "bakery", "city": "Nicosia"}


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit(action):
    with SessionLocal() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def offer(**kw) -> Offer:
    base = {
        "id": "x",
        "supplier": "Test",
        "category": "flour",
        "product": "Flour",
        "product_el": "Αλεύρι",
        "unit": "sack",
        "unit_el": "σακί",
        "unit_price_cents": 2000,
        "quality": {"grade": "T55", "protein_pct": 11.5, "certs": ["ISO 22000"]},
        "rating": 4.5,
    }
    return Offer(**(base | kw))


# ---- Guard rails -----------------------------------------------------------------------------
def test_409_without_bank_connection(client):
    assert client.get("/offers/search?q=oven").status_code == 409
    assert client.get("/offers/savings").status_code == 409
    assert client.post("/offers/savings/sw-flour-t55/switch").status_code == 409
    assert client.post("/offers/savings/sw-flour-t55/dismiss").status_code == 409


def test_catalogue_is_fictional_and_jinius_flagged():
    offers = DemoCatalogueOffers().catalogue()
    assert 60 <= len(offers) <= 80
    assert len({o.id for o in offers}) == len(offers)
    assert all(o.source == "demo" for o in offers)
    assert all(o.marketplace == "jinius" for o in offers if o.workspace == "business")
    # The scenario's real-sounding suppliers appear only as "what you buy today".
    names = {o.supplier for o in offers}
    for current in ("Pentadaktylos", "Troodos", "Lemesos", "Kition"):
        assert not any(current in n for n in names)
    ovens = [o.unit_price_cents for o in offers if o.category == "oven"]
    assert min(ovens) >= 200_000 and max(ovens) <= 650_000


# ---- Search ---------------------------------------------------------------------------------
def test_search_oven_en_sorted_with_best(client):
    connect(client)
    body = client.get("/offers/search?q=oven&workspace=business").json()
    assert set(body) == {"query", "category", "results", "source_note", "source_note_el"}
    assert body["category"] == "oven" and "Jinius" in body["source_note"]
    prices = [r["unit_price_cents"] for r in body["results"]]
    assert prices == sorted(prices) and len(prices) == 7
    best = [r for r in body["results"] if r["best"]]
    assert len(best) == 1 and best[0]["supplier"] == "Akamas Ovens"
    assert best[0]["unit_price_cents"] == 245_000
    r0 = body["results"][0]
    assert r0["same_quality"] is None and r0["total_cents"] == r0["unit_price_cents"]
    assert r0["marketplace"] == "jinius"


def test_search_greek_keywords(client):
    connect(client)
    for q, cat in [
        ("φούρνος", "oven"),
        ("αλεύρι", "flour"),
        ("λάπτοπ", "laptop"),
        ("ασφάλεια αυτοκινήτου", "insurance_car"),
        ("σιμιγδάλι", "semolina"),
        ("πρόγραμμα κινητής", "mobile_plan"),
    ]:
        body = client.get("/offers/search", params={"q": q, "lang": "el"}).json()
        assert body["category"] == cat, q
        assert body["results"] and all(r["category"] == cat for r in body["results"])


def test_search_filters_workspace_and_max(client):
    connect(client)
    personal = client.get("/offers/search?q=flour&workspace=personal").json()
    assert personal["results"] == []
    cheap = client.get("/offers/search?q=oven&max_cents=250000").json()["results"]
    assert cheap and all(r["unit_price_cents"] <= 250_000 for r in cheap)
    laptops = client.get("/offers/search?q=laptop&workspace=business").json()["results"]
    assert laptops  # laptops are "both"
    assert client.get("/offers/search?q=").status_code == 422
    assert client.get("/offers/search?q=oven&workspace=family").status_code == 422


def test_search_free_text_without_category(client):
    connect(client)
    body = client.get("/offers/search?q=Akamas").json()
    assert body["category"] is None
    assert body["results"] and all("Akamas" in r["supplier"] for r in body["results"])


# ---- Same quality ---------------------------------------------------------------------------
def test_same_quality_rules():
    cur = offer()
    ok = engine.same_quality(
        cur,
        offer(quality={"grade": "T55", "protein_pct": 11.4, "certs": ["ISO 22000", "HACCP"]}),
    )
    assert ok["same_quality"] is True
    assert "Same grade T55" in ok["reasons"] and "Also ISO 22000" in ok["reasons"]
    assert "Protein 11.4% vs 11.5%" in ok["reasons"]
    assert "Πρωτεΐνη 11,4% έναντι 11,5%" in ok["reasons_el"]
    # Each rule on its own makes it "not the same quality".
    for bad in (
        offer(category="semolina"),
        offer(quality={"grade": "T65", "protein_pct": 11.5, "certs": ["ISO 22000"]}),
        offer(quality={"grade": "T55", "protein_pct": 11.5, "certs": []}),
        offer(quality={"grade": "T55", "protein_pct": 10.5, "certs": ["ISO 22000"]}),
        offer(quality={"grade": "T55", "certs": ["ISO 22000"]}),
        offer(rating=4.1),
    ):
        assert engine.same_quality(cur, bad)["same_quality"] is False
    # Within 5% and a rating 0.3 below are still fine.
    edge = offer(quality={"grade": "T55", "protein_pct": 11.0, "certs": ["ISO 22000"]}, rating=4.2)
    assert engine.same_quality(cur, edge)["same_quality"] is True


# ---- Savings --------------------------------------------------------------------------------
def test_business_savings_totals(client):
    connect(client)
    body = client.get("/offers/savings?workspace=business").json()
    items = {i["id"]: i for i in body["items"]}
    assert (
        body["total_year_cents"]
        == BUSINESS_TOTAL
        == sum(i["saving_year_cents"] for i in items.values())
    )
    flour = items["sw-flour-t55"]
    assert flour["current"]["supplier"] == "Pentadaktylos Flour Mills Ltd"
    assert flour["candidate"]["supplier"] == "Akamas Mills"
    assert flour["units_per_year"] == 1665 and flour["saving_year_cents"] == 266_400
    assert flour["saving_pct"] == 6.7 and flour["status"] == "open"
    assert flour["title"] == "Switch flour T55 to Akamas Mills" and flour["title_el"]
    # Every item is same quality and saves at least 3%; sugar (2.3% at best) is left out.
    assert all(i["same_quality"] and i["saving_pct"] >= 3 for i in items.values())
    assert "sw-sugar" not in items
    assert {i["current"]["supplier"] for i in items.values()} == {
        "Pentadaktylos Flour Mills Ltd",
        "Troodos Dairy Co-op",
        "Lemesos Packaging Ltd",
        "Kition Oven Services",
    }
    # The bi-weekly flour bill is reproduced: 80 sacks x €24.00 = €1,920.
    assert 80 * flour["current"]["unit_price_cents"] == 192_000


def test_personal_savings_from_personal_accounts(client):
    connect(client)
    body = client.get("/offers/savings?workspace=personal").json()
    items = {i["category"]: i for i in body["items"]}
    assert set(items) == {"mobile_plan", "groceries", "insurance_car", "insurance_home"}
    assert items["mobile_plan"]["current"]["supplier"] == "Epic"
    assert items["mobile_plan"]["current"]["unit_price_cents"] == 2_000
    assert items["mobile_plan"]["saving_year_cents"] == 6_000
    assert body["total_year_cents"] == sum(i["saving_year_cents"] for i in body["items"])
    assert all(i["candidate"]["workspace"] in ("personal", "both") for i in body["items"])


def test_switch_and_dismiss_are_audited_and_change_nothing_else(client):
    connect(client)
    client.post("/agents/run")
    with SessionLocal() as db:
        before = (
            db.scalar(select(func.count()).select_from(Proposal)),
            db.scalar(select(func.count()).select_from(PlanAdjustment)),
        )
    lowest = client.get("/forecast").json()["summary"]["lowest_balance_cents"]
    r = client.post("/offers/savings/sw-flour-t55/switch")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "switched"
    assert body["message"] == (
        "Quote request sent to Akamas Mills through Jinius Tenders, at €22.40/sack."
    )
    assert "Jinius Tenders" in body["message_el"] and "22,40 €/σακί" in body["message_el"]
    (row,) = audit("offers.switch")
    assert row.actor == "user" and row.entity_id == "sw-flour-t55"
    assert row.details["channel"] == "jinius_tenders"
    assert row.details["from_supplier"] == "Pentadaktylos Flour Mills Ltd"
    assert row.details["to_supplier"] == "Akamas Mills"
    assert row.details["saving_year_cents"] == 266_400
    # A second decision on the same item is refused; unknown ids are 404.
    assert client.post("/offers/savings/sw-flour-t55/switch").status_code == 409
    assert client.post("/offers/savings/sw-flour-t55/dismiss").status_code == 409
    assert client.post("/offers/savings/nope/switch").status_code == 404

    assert client.post("/offers/savings/sw-mobile/dismiss").json()["status"] == "dismissed"
    (row,) = audit("offers.dismiss")
    assert row.actor == "user" and row.entity_id == "sw-mobile"

    savings = client.get("/offers/savings?workspace=business").json()
    flour = next(i for i in savings["items"] if i["id"] == "sw-flour-t55")
    assert flour["status"] == "switched"
    assert savings["switched_year_cents"] == 266_400
    assert savings["open_year_cents"] == BUSINESS_TOTAL - 266_400
    personal = client.get("/offers/savings?workspace=personal").json()
    mobile = next(i for i in personal["items"] if i["id"] == "sw-mobile")
    assert mobile["status"] == "dismissed"
    assert personal["total_year_cents"] == sum(
        i["saving_year_cents"] for i in personal["items"] if i["status"] != "dismissed"
    )
    # A quote request is not a payment: the forecast and the plan are untouched.
    assert client.get("/forecast").json()["summary"]["lowest_balance_cents"] == lowest
    with SessionLocal() as db:
        after = (
            db.scalar(select(func.count()).select_from(Proposal)),
            db.scalar(select(func.count()).select_from(PlanAdjustment)),
        )
    assert after == before


def test_reset_clears_offers_state(client):
    connect(client)
    client.post("/offers/savings/sw-flour-t55/switch")
    with SessionLocal() as db:
        assert db.get(OffersState, 1) is not None
    assert client.post("/demo/reset").status_code == 200
    with SessionLocal() as db:
        assert db.get(OffersState, 1) is None
    connect(client)
    items = client.get("/offers/savings").json()["items"]
    assert all(i["status"] == "open" for i in items)


# ---- Procurement agent ----------------------------------------------------------------------
def test_procurement_agent_listed_but_never_proposes(client):
    connect(client)
    names = [a["agent"] for a in client.get("/agents/summary").json()["agents"]]
    assert "procurement" in names
    proposals = client.post("/agents/run").json()
    assert all(p["agent"] != "procurement" for p in proposals)
    assert client.get("/agents/history?agent=procurement").json() == []


# ---- Account type ---------------------------------------------------------------------------
def test_account_type_round_trip(client):
    assert client.get("/profile").json()["account_type"] == "both"
    r = client.put("/profile", json=PROFILE | {"account_type": "personal"})
    assert r.status_code == 200 and r.json()["account_type"] == "personal"
    assert client.get("/profile").json()["account_type"] == "personal"
    assert client.put("/profile", json=PROFILE | {"account_type": "family"}).status_code == 422
    # Omitted keeps the stored value, so saving other settings never resets it.
    assert client.put("/profile", json=PROFILE).json()["account_type"] == "personal"
    assert (
        client.put("/profile", json=PROFILE | {"account_type": "both"}).json()["account_type"]
        == "both"
    )
    row = audit("profile.updated")[-1]
    assert "account_type" in row.details["fields"]


def chat(client, text, workspace="business", lang="en"):
    r = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "workspace": workspace,
            "lang": lang,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_personal_only_assistant_is_coerced(client):
    connect(client)
    client.put("/profile", json=PROFILE | {"account_type": "personal"})
    # Asked from the business side, it answers on the personal side.
    body = chat(client, "How am I doing?", workspace="business")
    assert "net worth" in body["reply"]
    sugg = client.get("/assistant/suggestions?workspace=business&lang=en").json()["suggestions"]
    assert not any("gap" in s or "owes" in s or "oven" in s for s in sugg)
    # Business questions and "switch to business" get an honest answer.
    for text, lang, needle in [
        ("Switch to business", "en", "only have a personal account"),
        ("Who owes me money?", "en", "add a business in Settings"),
        ("Πήγαινε στην επιχείρηση", "el", "μόνο προσωπικό λογαριασμό"),
    ]:
        body = chat(client, text, workspace="business", lang=lang)
        assert needle in body["reply"], body["reply"]
        assert [a.get("href") for a in body["actions"]] == ["/settings"]
        assert not any("gap" in s or "κενό" in s for s in body["suggestions"])
    # Cost cuts work on the side the user has.
    body = chat(client, "Where can I cut costs?", workspace="business")
    assert any(a.get("href") == "/personal/offers" for a in body["actions"])


def test_business_only_assistant_is_coerced(client):
    connect(client)
    client.put("/profile", json=PROFILE | {"account_type": "business"})
    body = chat(client, "What's my net worth?", workspace="personal")
    assert "only have a business account" in body["reply"]
    body = chat(client, "Πήγαινε στα προσωπικά", workspace="business", lang="el")
    assert "μόνο επαγγελματικό λογαριασμό" in body["reply"]
    sugg = client.get("/assistant/suggestions?workspace=personal&lang=en").json()["suggestions"]
    assert sugg[0] == "How do I close the February gap?"

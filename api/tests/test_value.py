"""Money Pyxis found you (/value): only approved items count, at the figure the owner saw; estimates
are marked; what is still open is "waiting"; nothing before a decision; read only."""

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import AuditLog


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit_count():
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(AuditLog))


def value(client, workspace="business"):
    r = client.get("/value", params={"workspace": workspace})
    assert r.status_code == 200, r.text
    return r.json()


def test_needs_a_bank_connection(client):
    assert client.get("/value").status_code == 409
    assert client.get("/value", params={"workspace": "personal"}).status_code == 409
    assert client.get("/value", params={"workspace": "nope"}).status_code == 422


def test_business_empty_before_any_decision(client):
    connect(client)
    client.post("/agents/run")
    n = audit_count()
    v = value(client)
    assert audit_count() == n  # read only
    assert v["found_year_cents"] == 0 and v["items"] == [] and v["sooner_cents"] == 0
    offers = client.get("/offers/savings").json()
    assert v["waiting_cents"] == offers["open_year_cents"] > 0
    assert v["waiting_count"] == len([i for i in offers["items"] if i["status"] == "open"])
    assert v["next"]["href"] == "/offers" and v["next"]["label_el"]
    assert v["explain"] and v["explain_el"]


def test_business_counts_what_was_approved(client):
    connect(client)
    before = value(client)
    # A cheaper supplier: the offer's own yearly saving, labelled expected.
    flour = client.get("/offers/savings").json()["items"][0]
    assert client.post(f"/offers/savings/{flour['id']}/switch").status_code == 200
    v = value(client)
    assert v["found_year_cents"] == flour["saving_year_cents"]
    [it] = v["items"]
    assert (it["source"], it["ref"], it["kind"], it["basis"]) == (
        "offers",
        flour["id"],
        "saved",
        "expected",
    )
    assert it["at"] and flour["candidate"]["supplier"] in it["label"]
    assert v["waiting_cents"] == before["waiting_cents"] - flour["saving_year_cents"]
    assert v["waiting_count"] == before["waiting_count"] - 1

    # The plan's free fixes: overdraft costs avoided (estimate), and money brought in sooner (not
    # counted). VAT set aside and the bridge loan add nothing.
    for _ in range(3):
        for p in client.post("/agents/run").json():
            if p["status"] == "proposed":
                assert client.post(f"/proposals/{p['id']}/approve").status_code == 200
    v = value(client)
    by = {i["source"]: i for i in v["items"]}
    assert set(by) == {"offers", "plan"}
    plan = by["plan"]
    assert (plan["kind"], plan["basis"]) == ("avoided", "estimate") and plan["yearly_cents"] > 0
    assert "reminder" in plan["label"] and plan["at"]
    assert v["found_year_cents"] == sum(i["yearly_cents"] for i in v["items"])
    proposals = client.get("/proposals").json()
    reminders = [
        p for p in proposals if p["kind"] == "collections.reminder" and p["status"] == "executed"
    ]
    assert reminders
    assert v["sooner_cents"] == sum(p["payload"]["amount_cents"] for p in reminders)
    assert client.get("/financing").json()["situation"]["closed_by_plan_cents"] > 0


def test_growth_counts_only_once_applied_and_without_suppliers(client):
    connect(client)
    plan = client.get("/financing/growth").json()
    assert not [i for i in value(client)["items"] if i["source"] == "growth"]
    levers = [lv["id"] for lv in plan["levers"] if lv["included"]]
    assert "suppliers" in levers
    assert client.post("/financing/growth/apply", json={"levers": levers}).status_code == 200
    app_ = client.get("/financing/growth/application").json()
    suppliers = next(lv for lv in plan["levers"] if lv["id"] == "suppliers")["gain_year_cents"]
    [g] = [i for i in value(client)["items"] if i["source"] == "growth"]
    assert (g["kind"], g["basis"]) == ("earned", "expected")
    assert g["yearly_cents"] == app_["net_year_cents"] - suppliers > 0


def test_personal_empty_then_counts_approved_suggestions(client):
    connect(client)
    v = value(client, "personal")
    assert v["found_year_cents"] == 0 and v["items"] == []
    savings = client.get("/personal/savings").json()
    open_ = [s for s in savings["suggestions"] if s["status"] == "proposed"]
    assert v["waiting_count"] >= len(open_)
    assert v["next"]["href"] in ("/personal/save", "/personal/offers", "/personal/spending")

    n = audit_count()
    value(client, "personal")
    assert audit_count() == n  # read only

    gym = next(s for s in open_ if s["id"] == "sub-gym-unused")
    idle = next(s for s in open_ if s["id"] == "move-idle-cash")
    for s in (gym, idle):
        assert client.post(f"/personal/suggestions/{s['id']}/approve").status_code == 200
    deal = client.get("/offers/savings", params={"workspace": "personal"}).json()["items"][0]
    assert client.post(f"/offers/savings/{deal['id']}/switch").status_code == 200

    after = value(client, "personal")
    by = {i["ref"]: i for i in after["items"]}
    assert by["sub-gym-unused"]["yearly_cents"] == gym["yearly_saving_cents"]
    assert (by["sub-gym-unused"]["kind"], by["sub-gym-unused"]["basis"]) == ("saved", "exact")
    assert (by["move-idle-cash"]["kind"], by["move-idle-cash"]["basis"]) == ("earned", "estimate")
    assert by[deal["id"]]["yearly_cents"] == deal["saving_year_cents"]
    assert all(i["at"] for i in after["items"])
    assert after["found_year_cents"] == (
        gym["yearly_saving_cents"] + idle["yearly_saving_cents"] + deal["saving_year_cents"]
    )
    # Approved ideas leave "waiting" (the idle-cash approval can change other open figures, so
    # compare against a fresh read of the open suggestions).
    refs = {i["ref"] for i in after["waiting"]}
    assert not refs & set(by)
    assert after["waiting_cents"] == sum(i["yearly_cents"] for i in after["waiting"])
    # Dismissed ideas leave "waiting" and are never counted as found.
    rest = next(i for i in after["waiting"] if i["ref"] == "sub-netflix-dup")
    client.post("/personal/suggestions/sub-netflix-dup/dismiss")
    last = value(client, "personal")
    assert last["found_year_cents"] == after["found_year_cents"]
    assert last["waiting_cents"] == after["waiting_cents"] - rest["yearly_cents"]


def test_business_and_personal_deals_stay_apart(client):
    connect(client)
    deal = client.get("/offers/savings", params={"workspace": "personal"}).json()["items"][0]
    client.post(f"/offers/savings/{deal['id']}/switch")
    assert value(client)["found_year_cents"] == 0
    assert value(client, "personal")["found_year_cents"] == deal["saving_year_cents"]

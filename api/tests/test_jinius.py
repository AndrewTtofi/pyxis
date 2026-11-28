"""Jinius network features on the mock gateway: supplier invitations (J2), tenders end to end (J3),
the Marketplace shop draft (J4), the activity panel (J5) and the assistant intents. Every write is
audited, nothing touches the forecast or the plan, and /agents/run proposes none of it."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.demo.scenario import PRODUCTS, SUPPLIER_BY_ID
from app.integrations.jinius import mock as mock_mod
from app.integrations.jinius.api_client import JiniusApiClient
from app.integrations.jinius.base import JiniusUnavailable, TenderRequest
from app.integrations.jinius.mock import MockJiniusClient, reply_price
from app.integrations.jinius.mock_store import MemoryStore
from app.models import AuditLog, JiniusState, PlanAdjustment, Proposal


@pytest.fixture(autouse=True)
def _rules_engine(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "rules")
    monkeypatch.setattr(s, "anthropic_api_key", "")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit(action):
    with SessionLocal() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def counts():
    with SessionLocal() as db:
        return (
            db.scalar(select(func.count()).select_from(Proposal)),
            db.scalar(select(func.count()).select_from(PlanAdjustment)),
        )


def ask(client, text, lang="en"):
    r = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "workspace": "business",
            "lang": lang,
        },
    )
    assert r.status_code == 200, r.text
    return r.json()


# ---- Guard rails ------------------------------------------------------------------------------
def test_409_without_bank_connection(client):
    assert client.get("/jinius/suppliers").status_code == 409
    assert client.get("/jinius/tenders").status_code == 409
    assert client.get("/jinius/shop").status_code == 409
    assert client.get("/jinius/activity").status_code == 409
    assert client.post("/jinius/shop").status_code == 409
    assert client.post("/jinius/suppliers/SUP-DAIRY/invite").status_code == 409


def test_scenario_marks_two_suppliers_off_jinius_without_changing_amounts():
    off = sorted(s for s, sup in SUPPLIER_BY_ID.items() if not sup.on_jinius)
    assert off == ["SUP-DAIRY", "SUP-OVEN"]
    assert all(sup.email.endswith(".example") for sup in SUPPLIER_BY_ID.values())


def test_real_client_has_no_invitation_or_tender_endpoints():
    c = JiniusApiClient(base_url="https://jinius.invalid", client_id="i", client_secret="s")
    with pytest.raises(JiniusUnavailable, match="no endpoint for supplier invitations"):
        asyncio.run(c.invite_supplier("SUP-DAIRY", "Dairy", "a@b.example", "hi"))
    with pytest.raises(JiniusUnavailable, match="no endpoint for Tenders"):
        asyncio.run(c.list_tenders())


# ---- Mock gateway (no database) ---------------------------------------------------------------
def test_reply_prices():
    assert reply_price(2240, 0) == 2240  # the picked supplier quotes its listing
    assert reply_price(2310, 1) == 2290  # 1% under, to 10 cents
    assert reply_price(2090, 2) == 2050  # 2% under
    assert reply_price(2090, 5) == 2050  # never more than 2%


def test_mock_tender_replies_arrive_after_the_delay(monkeypatch):
    asyncio.run(_tender_lifecycle(monkeypatch))


async def _tender_lifecycle(monkeypatch):
    j = MockJiniusClient(store=MemoryStore())
    req = TenderRequest(
        reference="sw-x",
        category="flour",
        title="Flour",
        title_el="Αλεύρι",
        quantity=10,
        unit="sack",
        unit_el="σακί",
        invitees=[
            {"offer_id": "a", "supplier": "A", "listing": {"unit_price_cents": 1000}},
            {"offer_id": "b", "supplier": "B", "listing": {"unit_price_cents": 1100}},
        ],
    )
    t = await j.create_tender(req)
    assert t.status == "open" and not t.replies
    assert (await j.list_tenders())[0].status == "open"
    later = datetime.now(UTC) + mock_mod.REPLY_DELAY + timedelta(seconds=1)
    monkeypatch.setattr(mock_mod, "_now", lambda: later)
    (t,) = await j.list_tenders()
    assert t.status == "replies_in"
    assert [r.unit_price_cents for r in t.replies] == [1000, 1090]
    with pytest.raises(KeyError):
        await j.award_tender(t.tender_id, "nope")
    t = await j.award_tender(t.tender_id, t.replies[0].reply_id)
    assert t.status == "awarded"
    with pytest.raises(ValueError):
        await j.award_tender(t.tender_id, t.replies[0].reply_id)


# ---- J2: invite suppliers ---------------------------------------------------------------------
def test_suppliers_not_on_jinius_get_an_invitation_proposal(client):
    connect(client)
    body = client.get("/jinius/suppliers").json()
    by = {i["supplier_id"]: i for i in body["items"]}
    assert set(by) == {"SUP-FLOUR", "SUP-DAIRY", "SUP-PACK", "SUP-OVEN"}
    assert by["SUP-FLOUR"]["status"] == "on_jinius" and "message" not in by["SUP-FLOUR"]
    assert by["SUP-DAIRY"]["status"] == "proposed"
    assert by["SUP-OVEN"]["status"] == "proposed"
    assert body["to_invite"] == 2 and body["on_jinius"] == 2 and body["invited"] == 0
    dairy = by["SUP-DAIRY"]
    assert dairy["title"] == "Invite Troodos Dairy Co-op to Jinius"
    assert dairy["open_cents"] == 48_500 + 160_000  # weekly dairy + the Christmas butter and cream
    assert "Maria's Bakery" in dairy["message"] and "Jinius" in dairy["message"]
    assert "Φούρνος της Μαρίας" in dairy["message_el"] and "Jinius" in dairy["message_el"]
    assert dairy["subject_el"] and dairy["rationale_el"]
    assert body["source_note"] == "Jinius (mock until the API is shared)"
    assert [i["status"] for i in body["items"]][:2] == ["proposed", "proposed"]


def test_invite_is_audited_and_changes_nothing_else(client):
    connect(client)
    client.post("/agents/run")
    before = counts()
    lowest = client.get("/forecast").json()["summary"]["lowest_balance_cents"]
    r = client.post("/jinius/suppliers/SUP-DAIRY/invite")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "invited"
    assert r.json()["result"] == "Invitation sent to Troodos Dairy Co-op through Jinius."
    (row,) = audit("jinius.invite")
    assert row.actor == "user" and row.entity_id == "SUP-DAIRY"
    assert row.details["proposed_by"] == "agent:procurement"
    assert row.details["email"] == "office@troodos-dairy.example"
    assert client.post("/jinius/suppliers/SUP-DAIRY/invite").status_code == 409
    assert client.post("/jinius/suppliers/SUP-FLOUR/invite").status_code == 409  # on Jinius
    assert client.post("/jinius/suppliers/NOPE/invite").status_code == 404
    by = {i["supplier_id"]: i for i in client.get("/jinius/suppliers").json()["items"]}
    assert by["SUP-DAIRY"]["status"] == "invited" and by["SUP-DAIRY"]["invited_at"]

    assert client.post("/jinius/suppliers/SUP-OVEN/dismiss").json()["status"] == "dismissed"
    (row,) = audit("jinius.invite.dismiss")
    assert row.entity_id == "SUP-OVEN"
    assert client.post("/jinius/suppliers/SUP-OVEN/dismiss").status_code == 409
    # A dismissed invitation can still be sent later.
    assert client.post("/jinius/suppliers/SUP-OVEN/invite").json()["status"] == "invited"

    assert counts() == before
    assert client.get("/forecast").json()["summary"]["lowest_balance_cents"] == lowest
    client.post("/agents/run")
    with SessionLocal() as db:
        kinds = set(db.scalars(select(Proposal.kind)))
    assert not any("jinius" in k for k in kinds)


# ---- J3: tenders end to end -------------------------------------------------------------------
def test_quote_request_opens_a_tender_and_the_winner_is_awarded(client):
    connect(client)
    client.post("/agents/run")
    before = counts()
    lowest = client.get("/forecast").json()["summary"]["lowest_balance_cents"]
    sw = client.post("/offers/savings/sw-flour-t55/switch").json()
    assert sw["status"] == "switched" and sw["tender_id"] == "TND-0001"
    (row,) = audit("jinius.tender.opened")
    assert row.actor == "agent:procurement" and row.entity_id == "TND-0001"

    body = client.get("/jinius/tenders").json()
    (t,) = body["items"]
    assert t["status"] == "open" and t["saving_id"] == "sw-flour-t55"
    assert t["invitees"] == ["Akamas Mills", "Marathasa Milling", "Mesaoria Grain Co"]
    assert 0 < t["seconds_to_replies"] <= 45
    assert [s["done"] for s in t["timeline"]] == [True, False, False, False]
    assert client.post("/jinius/tenders/TND-0001/award").status_code == 409  # no replies yet

    t = client.post("/jinius/tenders/TND-0001/simulate-replies").json()
    assert t["status"] == "replies_in"
    cmp = t["comparison"]
    by = {r["supplier"]: r for r in cmp["replies"]}
    assert by["Akamas Mills"]["unit_price_cents"] == 2240
    assert by["Marathasa Milling"]["unit_price_cents"] == 2290
    assert by["Mesaoria Grain Co"]["unit_price_cents"] == 2050
    assert by["Akamas Mills"]["same_quality"] and by["Marathasa Milling"]["same_quality"]
    assert not by["Mesaoria Grain Co"]["same_quality"]
    assert cmp["winner_reply_id"] == by["Akamas Mills"]["reply_id"]
    assert cmp["cheapest_reply_id"] == by["Mesaoria Grain Co"]["reply_id"]
    assert cmp["saving_year_cents"] == 266_400  # same as the cost cut: 1,665 sacks x €1.60
    assert cmp["recommendation"].startswith("Award Akamas Mills: €22.40/sack, the same quality")
    assert (
        "Mesaoria Grain Co quoted less (€20.50/sack) but isn't the same quality"
        in (cmp["recommendation"])
    )
    assert "No ISO 22000" in cmp["recommendation"]
    assert "Akamas Mills" in cmp["recommendation_el"] and "22,40 €/σακί" in cmp["recommendation_el"]
    assert [s["done"] for s in t["timeline"]] == [True, True, True, False]

    r = client.post("/jinius/tenders/TND-0001/award")
    assert r.status_code == 200, r.text
    t = r.json()
    assert t["status"] == "awarded" and t["awarded_reply_id"] == cmp["winner_reply_id"]
    assert t["timeline"][-1]["label"] == "Awarded to Akamas Mills"
    assert "Nothing is paid" in t["message"]
    (row,) = audit("jinius.tender.awarded")
    assert row.actor == "user" and row.details["supplier"] == "Akamas Mills"
    assert row.details["recommended"] is True and row.details["saving_year_cents"] == 266_400
    assert client.post("/jinius/tenders/TND-0001/award").status_code == 409
    assert client.post("/jinius/tenders/TND-9999/award").status_code == 404
    body = client.get("/jinius/tenders").json()
    assert body["awarded"] == 1 and body["awarded_year_cents"] == 266_400

    assert counts() == before
    assert client.get("/forecast").json()["summary"]["lowest_balance_cents"] == lowest


def test_award_another_reply_and_personal_switches_open_no_tender(client):
    connect(client)
    assert client.post("/offers/savings/sw-mobile/switch").json()["tender_id"] is None
    assert client.get("/jinius/tenders").json()["items"] == []
    tid = client.post("/offers/savings/sw-oven-service/switch").json()["tender_id"]
    t = client.post(f"/jinius/tenders/{tid}/simulate-replies").json()
    assert t["invitees"][0] == "Lefkara Oven Care"
    other = next(
        r for r in t["comparison"]["replies"] if r["supplier"] == "Kalavasos Kitchen Systems"
    )
    assert client.post(f"/jinius/tenders/{tid}/award", json={"reply_id": "nope"}).status_code == 404
    t = client.post(f"/jinius/tenders/{tid}/award", json={"reply_id": other["reply_id"]}).json()
    assert t["awarded_reply_id"] == other["reply_id"]
    (row,) = audit("jinius.tender.awarded")
    assert row.details["recommended"] is False


def test_simulate_replies_is_demo_only(client, monkeypatch):
    connect(client)
    tid = client.post("/offers/savings/sw-flour-t55/switch").json()["tender_id"]
    monkeypatch.setattr(type(get_settings()), "demo_story", property(lambda self: False))
    assert client.post(f"/jinius/tenders/{tid}/simulate-replies").status_code == 403


# ---- J4: marketplace shop ---------------------------------------------------------------------
def test_shop_draft_with_her_products_is_audited(client):
    connect(client)
    body = client.get("/jinius/shop").json()
    assert body["shop"] is None
    names = [p["name"] for p in body["draft"]["products"]]
    assert len(names) == len(PRODUCTS) == 5
    assert any("Christmas box" in n for n in names) and any("catering" in n for n in names)
    assert all(p["price_cents"] > 0 for p in body["draft"]["products"])
    r = client.post("/jinius/shop")
    assert r.status_code == 200, r.text
    shop = r.json()["shop"]
    assert shop["status"] == "draft" and shop["name"] == "Maria's Bakery"
    assert shop["name_el"] == "Φούρνος της Μαρίας"
    assert shop["preview_path"] == "/jinius#shop" and shop["public_url"] is None
    assert len(shop["products"]) == 5
    (row,) = audit("jinius.shop.created")
    assert row.actor == "user" and row.entity_id == shop["shop_id"]
    assert client.post("/jinius/shop").status_code == 409
    assert client.get("/jinius/shop").json()["shop"]["shop_id"] == shop["shop_id"]


# ---- J5: activity -----------------------------------------------------------------------------
def test_activity_panel(client):
    connect(client)
    client.post("/jinius/suppliers/SUP-DAIRY/invite")
    tid = client.post("/offers/savings/sw-flour-t55/switch").json()["tender_id"]
    client.post(f"/jinius/tenders/{tid}/simulate-replies")
    client.post("/jinius/shop")
    a = client.get("/jinius/activity").json()
    inv = a["invoices"]
    assert inv["sent"] == inv["paid"] + inv["open"] + inv["overdue"]
    assert inv["sent_cents"] == inv["paid_cents"] + inv["open_cents"] + inv["overdue_cents"]
    assert inv["overdue"] >= 1
    ps = a["public_sector"]
    assert ps["pay_days"] == 20 and ps["count"] >= 1
    assert all(p["customer_name"] == "Strovolos Primary Canteen" for p in ps["invoices"])
    first = ps["invoices"][0]
    assert first["promise_date"] > first["issue_date"]
    assert a["tenders"] == {
        "requested": 1,
        "waiting": 0,
        "replies_in": 1,
        "awarded": 0,
        "awarded_year_cents": 0,
    }
    assert a["suppliers"] == {"on_jinius": 2, "invited": 1, "to_invite": 1}
    assert a["marketplace"]["orders"] > 0 and a["marketplace"]["shop_status"] == "draft"
    assert a["source_note"] == "Jinius (mock until the API is shared)"


def test_reset_clears_jinius_state(client):
    connect(client)
    client.post("/jinius/shop")
    client.post("/jinius/suppliers/SUP-DAIRY/invite")
    assert client.post("/demo/reset").status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(JiniusState)) == 0
    connect(client)
    assert client.get("/jinius/shop").json()["shop"] is None
    assert client.get("/jinius/suppliers").json()["to_invite"] == 2


# ---- Assistant --------------------------------------------------------------------------------
def test_assistant_invite_tenders_and_shop(client):
    connect(client)
    body = ask(client, "Invite my suppliers to Jinius")
    assert "Troodos Dairy Co-op" in body["reply"] and "mock" in body["reply"]
    paths = [a.get("path") for a in body["actions"]]
    assert "/jinius/suppliers/SUP-DAIRY/invite" in paths
    assert "/jinius/suppliers/SUP-OVEN/invite" in paths
    el = ask(client, "Προσκάλεσε τους προμηθευτές μου στο Jinius", "el")
    assert "Jinius" in el["reply"] and "πρόσκληση" in el["reply"]

    body = ask(client, "How are my tenders going?")
    assert "no Jinius tenders" in body["reply"]
    tid = client.post("/offers/savings/sw-flour-t55/switch").json()["tender_id"]
    client.post(f"/jinius/tenders/{tid}/simulate-replies")
    body = ask(client, "how are my tenders going?")
    assert "Award Akamas Mills" in body["reply"]
    award = next(a for a in body["actions"] if a.get("path") == f"/jinius/tenders/{tid}/award")
    assert award["body"]["reply_id"].startswith(tid)
    el = ask(client, "Πώς πάνε οι διαγωνισμοί μου;", "el")
    assert "Akamas Mills" in el["reply"]

    body = ask(client, "Create my Jinius shop")
    assert any(a.get("path") == "/jinius/shop" for a in body["actions"])
    el = ask(client, "Φτιάξε το κατάστημά μου στο Jinius", "el")
    assert "Jinius Marketplace" in el["reply"]
    # The assistant only reads: nothing was created or sent.
    assert client.get("/jinius/shop").json()["shop"] is None
    assert client.get("/jinius/suppliers").json()["invited"] == 0

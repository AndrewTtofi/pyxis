"""Smart loans, customer side: quote (affordability first, options, risk), consent, application,
the mock bank's auto-decision, acceptance. Numbers are read from the API, not hardcoded."""

import io

import pytest
from pypdf import PdfReader
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, PlanAdjustment
from app.routers.financing import monthly_payment


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def close_the_gap(client):
    for p in client.post("/agents/run").json():
        client.post(f"/proposals/{p['id']}/approve")
    offer = next(p for p in client.get("/proposals").json() if p["kind"] == "financing.offer")
    client.post(f"/proposals/{offer['id']}/approve")


@pytest.fixture
def instant(monkeypatch):
    """The mock bank decides at once (demo data)."""
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", 0)


@pytest.fixture
def never(monkeypatch):
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", -1)


def quote(client, **body):
    body.setdefault("workspace", "business")
    body.setdefault("purpose", "Deck oven")
    body.setdefault("amount_cents", 650_000)
    r = client.post("/loans/quote", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def apply(client, q, option_id=None, consent=True):
    return client.post(
        "/loans/applications",
        json={
            "workspace": q["workspace"],
            "quote_id": q["id"],
            "option_id": option_id or q["recommended_option_id"],
            "consent": consent,
        },
    )


def summary(client):
    return client.get("/forecast").json()["summary"]


def test_quote_needs_a_bank_connection(client):
    assert (
        client.post("/loans/quote", json={"purpose": "Oven", "amount_cents": 1000}).status_code
        == 409
    )


def test_business_quote_options_and_risk(client):
    connect(client)
    q = quote(client)
    assert q["affordability"]["cash_verdict"] in ("yes", "tight", "no")
    assert 2 <= len(q["options"]) <= 3
    ids = [o["id"] for o in q["options"]]
    assert q["recommended_option_id"] in ids
    for o in q["options"]:
        assert o["monthly_cents"] == monthly_payment(o["amount_cents"], o["apr"], o["term_months"])
        assert o["total_repayable_cents"] == o["amount_cents"] + o["total_interest_cents"]
        assert o["lowest_cents"] is not None and o["lowest_date"]
        assert o["risk"]["grade"] in "ABCDE"
        keys = {f["key"] for f in o["risk"]["factors"]}
        assert {
            "dscr",
            "buffer",
            "lowest",
            "volatility",
            "days_to_pay",
            "on_time",
            "existing",
        } <= keys
        for f in o["risk"]["factors"]:
            assert f["reason_en"] and f["reason_el"]
    best = next(o for o in q["options"] if o["id"] == q["recommended_option_id"])
    assert q["risk"] == best["risk"]
    assert q["shared"]["en"] and len(q["shared"]["en"]) == len(q["shared"]["el"])


def test_free_fixes_come_first_while_the_gap_is_open(client):
    connect(client)
    q = quote(client)
    if summary(client)["gap_cents"] > 0:
        assert q["affordability"]["recommend"] == "fix_first"
        assert q["affordability"]["free_fixes"]


def test_small_personal_purchase_recommends_cash(client):
    connect(client)
    q = quote(client, workspace="personal", purpose="Headphones", amount_cents=10_000)
    assert q["affordability"]["cash_verdict"] == "yes"
    assert q["affordability"]["recommend"] == "cash"
    assert {o["kind"] for o in q["options"]} <= {"instalments", "consumer"}
    for o in q["options"]:
        assert o["free_monthly_after_cents"] is not None
        assert {f["key"] for f in o["risk"]["factors"]} == {
            "income",
            "free_cash",
            "safety_net",
            "commitments",
            "overdraft",
        }


def test_consent_is_required(client):
    connect(client)
    q = quote(client, workspace="personal", purpose="Laptop", amount_cents=250_000)
    assert apply(client, q, consent=False).status_code == 422
    r = client.post(
        "/loans/applications",
        json={
            "workspace": "personal",
            "quote_id": q["id"],
            "option_id": q["recommended_option_id"],
        },
    )
    assert r.status_code == 422
    assert client.get("/loans/applications").json()["applications"] == []


def test_grade_e_is_never_submitted(client):
    connect(client)
    q = quote(client, workspace="personal", purpose="Car", amount_cents=9_000_000)
    worst = [o for o in q["options"] if o["risk"]["grade"] == "E"]
    assert worst, [o["risk"]["grade"] for o in q["options"]]
    e = worst[0]
    assert e["risk"]["submittable"] is False
    assert e["risk"]["improve_en"] and len(e["risk"]["improve_en"]) == len(e["risk"]["improve_el"])
    r = apply(client, q, e["id"])
    assert r.status_code == 422
    assert r.json()["code"] == "grade_e"
    assert client.get("/loans/applications").json()["applications"] == []


def test_personal_flow_auto_decision_and_accept(client, instant):
    connect(client)
    q = quote(client, workspace="personal", purpose="Laptop", amount_cents=250_000)
    before = client.get("/personal/overview").json()["upcoming"]
    r = apply(client, q)
    assert r.status_code == 201, r.text
    app = r.json()
    assert app["status"] == "submitted" and app["ref"].startswith("BOC-")
    got = client.get(f"/loans/applications/{app['id']}").json()
    assert got["status"] == "decided"
    d = got["decision"]
    assert d["decision"] in ("preapproved", "conditional") and d["auto"] is True
    assert got["can_accept"] is True
    # Nothing in the plan before acceptance
    assert client.get("/personal/overview").json()["upcoming"] == before
    acc = client.post(f"/loans/applications/{app['id']}/accept").json()
    assert acc["status"] == "accepted"
    after = client.get("/personal/overview").json()["upcoming"]
    loan_rows = [u for u in after if "Bank of Cyprus loan" in u["label"]]
    assert loan_rows and loan_rows[0]["amount_cents"] == -acc["decision"]["monthly_cents"]
    assert client.post(f"/loans/applications/{app['id']}/accept").status_code == 409


def test_business_numbers_move_only_after_acceptance(client, instant):
    connect(client)
    close_the_gap(client)
    start = summary(client)
    q = quote(client)
    assert summary(client) == start
    app = apply(client, q).json()
    got = client.get(f"/loans/applications/{app['id']}").json()
    assert got["status"] == "decided"
    assert summary(client) == start
    with SessionLocal() as db:
        assert not db.scalars(select(PlanAdjustment).where(PlanAdjustment.source == "loan")).all()
    acc = client.post(f"/loans/applications/{app['id']}/accept").json()
    assert acc["status"] == "accepted"
    with SessionLocal() as db:
        rows = db.scalars(select(PlanAdjustment).where(PlanAdjustment.source == "loan")).all()
        assert len(rows) == 2 + acc["decision"]["term_months"]
        actions = {a.action for a in db.scalars(select(AuditLog))}
    assert {
        "loans.quote",
        "loans.consent",
        "partner.item.created",
        "partner.item.decided",
        "partner.item.accepted",
    } <= actions
    assert summary(client)["lowest_balance_cents"] < start["lowest_balance_cents"]


def test_alert_when_the_bank_answers(client, instant):
    connect(client)
    q = quote(client, workspace="personal", purpose="Laptop", amount_cents=250_000)
    app = apply(client, q).json()
    alerts = client.get("/alerts").json()["alerts"]
    loan = [a for a in alerts if a["kind"] == "loan"]
    assert loan and str(app["id"]) in loan[0]["href"]


def test_packs_are_pdfs_with_no_id_numbers(client, never):
    connect(client)
    q = quote(client, workspace="personal", purpose="Laptop", amount_cents=250_000)
    app = apply(client, q).json()
    for lang in ("en", "el"):
        r = client.get(f"/loans/applications/{app['id']}/pack.pdf?lang={lang}")
        assert r.status_code == 200
        assert r.headers["content-type"] == "application/pdf"
        text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
        assert app["ref"] in text
        assert "Maria Georgiou" in text
        assert "IBAN" not in text and "CY••" not in text
    qb = quote(client)
    appb = apply(client, qb).json()
    r = client.get(f"/loans/applications/{appb['id']}/pack.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert len(PdfReader(io.BytesIO(r.content)).pages) > 2  # application + business lender pack


def ask(client, text, workspace="business", lang="en"):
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


def test_assistant_loan_quote_links_to_consent(client):
    connect(client)
    for text, lang in [
        ("Can I get a loan for a €2,500 laptop?", "en"),
        ("Μπορώ να πάρω δάνειο για laptop 2.500 ευρώ;", "el"),
    ]:
        body = ask(client, text, "personal", lang)
        hrefs = [a.get("href") or "" for a in body["actions"]]
        assert any(h.startswith("/personal/loans?") and "amount=250000" in h for h in hrefs)
    # Nothing was saved or shared by asking
    assert client.get("/loans/applications").json()["applications"] == []


def test_assistant_pre_approve_me_and_status(client, instant):
    connect(client)
    body = ask(client, "pre-approve me")
    assert "grade" in body["reply"].lower()
    empty = ask(client, "how's my loan application?")
    assert "no loan applications" in empty["reply"]
    q = quote(client, workspace="personal", purpose="Laptop", amount_cents=250_000)
    app = apply(client, q).json()
    st = ask(client, "how's my loan application?", "personal")
    assert app["ref"] in st["reply"]
    accept = [
        a for a in st["actions"] if a.get("path") == f"/loans/applications/{app['id']}/accept"
    ]
    assert accept and accept[0]["method"] == "POST"

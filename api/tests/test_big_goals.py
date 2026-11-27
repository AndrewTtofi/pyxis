"""Big goals (app/personal/big_goals.py): home and car templates, the deposit and saving plan, the
standing order, readiness with a date, the mortgage/car pre-approval into the BoC queue with the
savings history, next best moves, the guided plan and the assistant (rules and Claude engines).
Values come from the API, not hardcoded."""

import sys
import types
from datetime import date

from app.config import get_settings
from app.loans import engine as E
from app.personal import big_goals as B

BOC = {"X-Partner-Key": "dev-boc-partner-key"}


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def instant(monkeypatch):
    monkeypatch.setattr(get_settings(), "partner_auto_decision_s", 0)


HOME_PRICE = B.TEMPLATES["home"]["price_cents"]


def create_home(client, price=HOME_PRICE, place="Latsia", start=0):
    r = client.post("/personal/goals/big",
                    json={"template": "home", "price_cents": price, "place": place,
                          "start_cents": start})  # fmt: skip
    assert r.status_code == 201, r.text
    return r.json()


def test_templates_keep_the_simple_goals(client):
    connect(client)
    t = client.get("/personal/goals/templates").json()
    keys = [x["key"] for x in t["big"]]
    assert keys == ["home", "car"]
    assert {x["key"] for x in t["simple"]} >= {"holiday"}
    home = t["big"][0]
    ex = home["example"]
    assert ex["deposit_cents"] == B.deposit_for(home["price_cents"], home["deposit_pct"])
    assert ex["loan_cents"] == home["price_cents"] - ex["deposit_cents"]
    assert "Indicative" in t["rules_en"] and t["rules_el"]
    # The existing goal is untouched
    assert any(
        g["name"] == "Summer in Crete" for g in client.get("/personal/savings").json()["goals"]
    )


def test_home_goal_plan_and_readiness(client):
    connect(client)
    g = create_home(client)
    big = g["big"]
    assert g["name"] == "Home in Latsia" and big["kind"] == "mortgage"
    pct = B.TEMPLATES["home"]["deposit_pct"]
    assert g["target_cents"] == B.deposit_for(HOME_PRICE, pct) == HOME_PRICE * pct // 100
    assert big["loan_cents"] == HOME_PRICE - g["target_cents"]
    r = g["readiness"]
    assert 0 <= r["score"] < 100 and r["ready"] is False
    assert r["months_to_ready"] == -(-g["target_cents"] // big["monthly_cents"])
    assert f"about {r['months_to_ready']} months" in r["sentence_en"]
    assert "Τράπεζα Κύπρου" in r["sentence_el"]
    assert r["loan"]["rent_replaced_cents"] > 0  # a home loan replaces the rent
    assert [s["key"] for s in r["steps"]][:2] == ["target", "standing_order"]
    assert r["steps"][1]["status"] == "next"
    assert {f["key"] for f in r["factors"]} >= {"pace", "income", "commitments"}


def test_default_first_home_is_ready_within_about_two_years(client):
    """The demo line "Pyxis tells you the month you'll be ready" needs a believable month: a
    first-time buyer's flat, 10% down, with idle current-account cash as the head start."""
    connect(client)
    t = client.get("/personal/goals/templates").json()
    home = t["big"][0]
    assert home["deposit_pct"] == 10 and "first home" in t["rules_en"]
    ex = home["example"]
    assert ex["start_cents"] == min(t["start_cents"], ex["deposit_cents"]) > 0
    assert 18 <= ex["months"] <= 30
    before = client.get("/personal/overview").json()
    cur = next(a for a in before["accounts"] if a["kind"] == "current")["balance_cents"]
    g = create_home(client, start=ex["start_cents"])
    assert g["saved_cents"] == ex["start_cents"]
    r = g["readiness"]
    assert r["months_to_ready"] == ex["months"] and r["fits"] is True
    assert r["ready_date"] == str(ex["ready_by"])
    after = client.get("/personal/overview").json()
    assert next(a for a in after["accounts"] if a["kind"] == "current")["balance_cents"] == (
        cur - ex["start_cents"]
    )


def test_standing_order_then_check_now(client):
    connect(client)
    g = create_home(client)
    monthly = g["big"]["monthly_cents"]
    r = client.post(f"/personal/goals/{g['id']}/standing-order",
                    json={"amount_cents": monthly, "frequency": "MONTHLY"})  # fmt: skip
    assert r.status_code == 200, r.text
    check = client.post(f"/personal/goals/{g['id']}/check").json()
    assert check["factors"][0]["status"] == "good"
    assert check["steps"][1]["status"] == "done"


def test_ready_when_deposit_saved_then_pre_approval_with_savings(client, monkeypatch):
    instant(monkeypatch)
    connect(client)
    t = client.get("/personal/goals/templates").json()
    car = next(x for x in t["big"] if x["key"] == "car")
    r = client.post("/personal/goals/big", json={"template": "car", "price_cents": 1_000_000})
    g = r.json()
    # Save the whole deposit now (it fits in the current account in the demo)
    c = client.post(
        f"/personal/goals/{g['id']}/contribute", json={"amount_cents": g["target_cents"]}
    )
    assert c.status_code == 200, c.text
    ready = client.get(f"/personal/goals/{g['id']}/readiness").json()
    assert ready["ready"] is True and ready["score"] == 100
    assert "now" in ready["sentence_en"]
    pre = ready["preapproval"]
    assert pre["kind"] == "car" and pre["amount_cents"] == 1_000_000 - g["target_cents"]
    q = client.post("/loans/quote", json={"workspace": "personal", **pre}).json()
    assert q["kind"] == "car" and all(o["kind"] == "car" for o in q["options"])
    assert {o["term_months"] for o in q["options"]} == set(E.CAR_TERMS)
    assert any("savings" in s.lower() for s in q["shared"]["en"])
    app = client.post("/loans/applications", json={"workspace": "personal", "quote_id": q["id"],
                                                   "option_id": q["recommended_option_id"],
                                                   "consent": True})  # fmt: skip
    assert app.status_code == 201, app.text
    a = app.json()
    assert a["goal_id"] == g["id"] and a["kind"] == "car"
    full = client.get(f"/partner/v1/boc/applications/{a['id']}", headers=BOC).json()
    assert full["savings"]["saved_cents"] == g["target_cents"]
    pdf = client.get(f"/loans/applications/{a['id']}/pack.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    after = client.get(f"/personal/goals/{g['id']}/readiness").json()
    assert after["application"]["id"] == a["id"]
    assert car["kind"] == "car"


def test_mortgage_quote_long_terms(client):
    connect(client)
    g = create_home(client)
    q = client.post("/loans/quote", json={"workspace": "personal",
                                          **g["readiness"]["preapproval"]}).json()  # fmt: skip
    assert sorted(o["term_months"] for o in q["options"]) == sorted(E.MORTGAGE_TERMS)
    assert q["indicative_en"].startswith("Indicative")


def test_next_moves_and_guided_plan(client):
    connect(client)
    acts = client.get("/actions/next?workspace=personal&lang=en&limit=20").json()["actions"]
    start = next(a for a in acts if a["id"] == "big_goal:start:home")
    assert start["title"].startswith("Start saving for your home deposit:")
    assert "a month gets you there by" in start["title"] and start["href"].startswith(
        "/personal/goals"
    )
    el = client.get("/actions/next?workspace=personal&lang=el&limit=20").json()["actions"]
    assert any(a["id"] == "big_goal:start:home" and "προκαταβολή" in a["title"] for a in el)
    g = create_home(client)
    acts = client.get("/actions/next?workspace=personal&lang=en&limit=20").json()["actions"]
    so = next(a for a in acts if a["id"] == f"big_goal:standing_order:{g['id']}")
    assert so["path"] == f"/personal/goals/{g['id']}/standing-order"
    assert so["body"]["amount_cents"] == g["big"]["monthly_cents"]
    assert not any(a["id"] == "big_goal:start:home" for a in acts)
    plans = client.get("/plans?workspace=personal").json()
    items = plans if isinstance(plans, list) else plans.get("plans", plans.get("items", []))
    plan = next(p for p in items if p["kind"] == "personal.home_deposit")
    assert len(plan["steps"]) == 8 and plan["steps"][0]["status"] == "done"
    assert date.fromisoformat(plan["steps"][3]["due"]) == date.fromisoformat(g["target_date"])


def ask(client, text, lang="en"):
    r = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": text}],
                                             "workspace": "personal", "lang": lang})  # fmt: skip
    assert r.status_code == 200, r.text
    return r.json()


def test_assistant_rules_engine_en_el(client):
    connect(client)
    t = client.get("/personal/goals/templates").json()
    home = t["big"][0]["example"]
    en = ask(client, "When can I buy a house?")
    assert "deposit" in en["reply"] and any(a.get("path") == "/personal/goals/big"
                                            for a in en["actions"])  # fmt: skip
    el = ask(client, "Πότε μπορώ να πάρω σπίτι;", "el")
    assert "προκαταβολή" in el["reply"]
    car = ask(client, "Save for a car")
    assert "car" in car["reply"]
    # Nothing was created by asking
    assert all(not g.get("big") for g in client.get("/personal/savings").json()["goals"])
    create_home(client)
    again = ask(client, "When can I buy a house?")
    assert "pre-approval" in again["reply"]
    assert home["monthly_cents"] > 0


class _Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def test_assistant_claude_engine_tool(client, monkeypatch):
    connect(client)
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "claude")
    monkeypatch.setattr(s, "anthropic_api_key", "test-key-not-real")
    log: list[dict] = []

    class Messages:
        async def create(self, **kw):
            log.append(kw)
            if len(log) == 1:
                return _Block(stop_reason="tool_use", content=[_Block(
                    type="tool_use", id="t1", name="goal_readiness",
                    input={"template": "home", "price_cents": HOME_PRICE})])  # fmt: skip
            return _Block(stop_reason="end_turn", content=[_Block(type="text", text="Soon.")])

    fake = types.ModuleType("anthropic")

    class AsyncAnthropic:
        def __init__(self, **kw):
            self.messages = Messages()

    fake.AsyncAnthropic = AsyncAnthropic
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    body = ask(client, "home?")
    assert body["engine"] == "claude"
    result = log[1]["messages"][-1]["content"][0]
    deposit = B.deposit_for(HOME_PRICE, B.TEMPLATES["home"]["deposit_pct"])
    assert result["type"] == "tool_result" and f'"deposit_cents": {deposit}' in result["content"]
    assert any(a.get("path") == "/personal/goals/big" for a in body["actions"])

# ruff: noqa: E501  (long assertions on bilingual copy)
"""Cash or loan? (app/funding), the hiring planner, the Funding agent, guided plans
(app/plans_guided) and their assistant answers.

Every expected number is derived from the API or the engines (the demo scenario is being retuned in
parallel), never hard-coded euros.
"""

import sys
import types
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.assistant.intents import detect
from app.config import get_settings
from app.db import SessionLocal
from app.funding import engine as E
from app.growth.plan import HistoryStats
from app.models import AuditLog, PlanAdjustment, Proposal
from app.plans_guided import engine as G

TODAY = date(2026, 11, 27)


@pytest.fixture(autouse=True)
def _rules_engine(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "rules")
    monkeypatch.setattr(s, "anthropic_api_key", "")
    monkeypatch.setattr(s, "assistant_timeout_s", 8.0)


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def compare(client, **params):
    r = client.get("/funding/compare", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def ask(client, text, lang="en"):
    r = client.post("/assistant/chat", json={
        "messages": [{"role": "user", "content": text}], "workspace": "business", "lang": lang})  # fmt: skip
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def always_loan(monkeypatch):
    """Make the engine recommend the loan whatever the scenario says (to test the flow)."""
    monkeypatch.setattr(E, "MIN_ADVANTAGE_CENTS", -(10**12))


# ---- Engine: honest recommendation (synthetic facts) ---------------------------------------
def _facts(balance: int, monthly: int) -> E.PathFacts:
    daily = {TODAY + timedelta(days=i): balance for i in range(91)}
    months = [f"{2026 + (11 + i) // 12}-{(11 + i) % 12 + 1:02d}" for i in range(12)]
    stats = HistoryStats(avg_net_month=monthly, avg_sales_month=2_500_000, avg_season=1.0,
                         peak_share=0.35, margin=0.67, payroll_month=800_000)  # fmt: skip
    return E.PathFacts(today=TODAY, daily=daily, horizon_end=TODAY + timedelta(days=90),
                       months=months, baseline_month_cents=[monthly] * 12, extra=[],
                       floor_cents=100_000, fixed_month_cents=1_000_000, stats=stats, headcount=6,
                       payroll_month_cents=800_000, entry_salary_cents=109_000)  # fmt: skip


OVEN = E.Purchase(key="oven", label="Deck oven", label_el="Φούρνος", amount_cents=650_000,
                  on=date(2026, 12, 15), gains_month_cents=[30_000] * 12, oven=True)  # fmt: skip
TERMS = E.LoanTerms(product="BoC equipment loan", product_el="Δάνειο", apr=0.069, term_months=48)
RATES = E.Rates(deposit_apr=0.025, bridge_apr=0.069, bridge_term=12)


def test_recommends_cash_when_the_kept_cash_has_no_better_use():
    c = E.compare(_facts(10_000_000, 0), OVEN, TERMS, RATES)  # plenty of cash: hire either way
    assert c.cash.hire_month == c.loan.hire_month
    assert c.best_use == "deposit"
    deposit = next(u for u in c.uses if u.id == "deposit").value_cents
    assert deposit < c.loan_terms.interest_year_cents
    assert c.net_vs_cash_cents == deposit - c.loan_terms.interest_year_cents < 0
    assert c.recommendation == "cash" and "cash" in c.headline


def test_recommends_the_loan_only_when_the_kept_cash_earns_more():
    c = E.compare(_facts(700_000, -30_000), OVEN, TERMS, RATES)  # paying cash blocks the hire
    assert c.cash.hire_month is None and c.loan.hire_month is not None
    hire = next(u for u in c.uses if u.id == "hire")
    assert hire.best and hire.value_cents > c.loan_terms.interest_year_cents
    assert c.net_vs_cash_cents > 0 and c.recommendation == "loan"
    assert c.cash.blocks and "hire" in c.cash.blocks[0]
    assert c.headline.startswith("I'd finance the oven")
    # The net result is exactly: loan year end - still owed - cash year end.
    assert c.net_vs_cash_cents == c.loan.year_end_cents - c.loan.owed_cents - c.cash.year_end_cents


def test_no_loan_when_the_bank_would_not_approve_it():
    terms = E.LoanTerms(product="x", product_el="x", apr=0.069, term_months=48, submittable=False)
    c = E.compare(_facts(700_000, -30_000), OVEN, terms, RATES)
    assert c.net_vs_cash_cents > 0 and c.recommendation == "cash"


def test_hire_cost_follows_cyprus_rules():
    h = E.hire_cost(150_000)
    assert h.employer_month_cents == round(150_000 * sum(E.EMPLOYER_RATES.values()))
    assert h.month_cents == 150_000 + h.employer_month_cents
    assert h.year_cents == 13 * h.month_cents  # 13 salaries a year


def test_hire_payback_and_cash_needed():
    nets = [0, -500, 200, 200, 200, 200]
    assert E.payback(nets, 1) == (4, 500)  # -500, -300, -100, +100
    assert E.payback([0, -500, 10], 1) == (None, 500)


# ---- API: the demo comparison is consistent with growth and loans ---------------------------
def test_compare_matches_growth_and_loans(client):
    connect(client)
    growth = client.get("/financing/growth").json()
    oven = next(lv for lv in growth["levers"] if lv["id"] == "oven")
    c = compare(client)
    assert c["purchase"]["amount_cents"] == oven["investment_cents"]
    assert c["purchase"]["date"] == growth["loan"]["payout_date"]
    assert c["purchase"]["gains_year_cents"] == oven["gain_year_cents"]
    lt = c["loan_terms"]
    assert lt["monthly_cents"] == growth["loan"]["monthly_cents"]
    assert (
        lt["total_interest_cents"]
        == growth["loan"]["total_interest_cents"]
        == c["bank_interest_cents"]
    )
    q = client.post("/loans/quote", json={"workspace": "business", "purpose": "Deck oven",
                                          "amount_cents": lt["amount_cents"]}).json()  # fmt: skip
    eq = next(o for o in q["options"] if o["id"] == "equipment_48")
    assert eq["monthly_cents"] == lt["monthly_cents"] and eq["risk"]["grade"] == lt["grade"]
    assert c["net_vs_cash_cents"] == (
        c["loan"]["year_end_cents"]
        - c["loan"]["owed_cents"]
        - c["cash"]["year_end_cents"]
        + next(u["value_cents"] for u in c["uses"] if u["id"] == "buffer")
    )
    assert c["recommendation"] == (
        "loan" if c["net_vs_cash_cents"] >= E.MIN_ADVANTAGE_CENTS else "cash"
    )
    assert c["path"][0]["date"] == TODAY.isoformat() and len(c["path"]) >= 13
    assert c["for_you"] and c["for_bank"] and c["for_you_el"] and c["for_bank_el"]
    assert "Deck+oven" in c["pre_approve_href"] and str(lt["amount_cents"]) in c["pre_approve_href"]


def test_compare_validation(client):
    assert client.get("/funding/compare").status_code == 409  # no bank connection
    connect(client)
    assert client.get("/funding/compare", params={"purchase": "custom"}).status_code == 422
    r = client.get("/funding/compare", params={"purchase": "custom", "amount_cents": 50_000})
    assert r.status_code == 422  # under €1,000
    c = compare(client, purchase="custom", label="Delivery van", amount_cents=1_200_000)
    assert c["purchase"]["label"] == "Delivery van" and c["purchase"]["gains_year_cents"] == 0


def test_hire_planner(client):
    connect(client)
    growth = client.get("/financing/growth").json()
    oven = next(lv for lv in growth["levers"] if lv["id"] == "oven")
    h = client.get("/funding/hire").json()
    assert (
        h["cost"]["month_cents"]
        == h["cost"]["salary_month_cents"] + h["cost"]["employer_month_cents"]
    )
    assert h["combined_peak_pct"] == oven["assumptions"]["uplift_pct"] + E.BAKER_PEAK_PCT
    assert h["payroll_after_cents"] == h["payroll_now_cents"] + h["cost"]["salary_month_cents"]
    assert h["cost"]["salary_month_cents"] >= E.CY_MIN_WAGE_CENTS
    if h["start"]:
        months = [m["month"] for m in h["months"]]
        idx = months.index(h["start"][:7])
        nets = [m["net_cents"] for m in h["months"]]
        total, worst = 0, 0
        for n in nets[idx:]:
            total += n
            worst = min(worst, total)
        assert h["cash_needed_cents"] >= -worst  # the search runs beyond the 12 months shown
        if h["payback_months"] and idx + h["payback_months"] <= len(nets):
            assert sum(nets[idx : idx + h["payback_months"]]) >= 0
    without = client.get("/funding/hire", params={"with_oven": "false"}).json()
    assert without["peak_pct"] == 0 and without["gain_month_cents"] < h["gain_month_cents"]
    assert client.get("/funding/hire", params={"salary_cents": 10}).status_code == 422


def test_nudge(client):
    connect(client)
    c = compare(client)
    n = client.get("/funding/nudge", params={"context": "oven"}).json()
    assert n["show"] and n["recommendation"] == c["recommendation"] and n["href"] == "/funding"
    assert n["text"].startswith("Pyxis suggests") and n["text_el"].startswith("Η Pyxis προτείνει")
    small = client.get(
        "/funding/nudge", params={"context": "afford", "amount_cents": 50_000}
    ).json()
    assert small["show"] is False
    big = client.get("/funding/nudge", params={"context": "afford", "label": "Mixer",
                                               "amount_cents": 300_000}).json()  # fmt: skip
    assert big["show"] and big["href"].startswith("/funding?") and "Mixer" in big["href"]


# ---- The Funding agent: off the plan, approve -> guided plan --------------------------------
def test_funding_proposal_is_not_in_the_plan_maths(client, always_loan):
    connect(client)
    before = client.post("/agents/run").json()
    gap = client.get("/forecast").json()["summary"]["gap_cents"]
    assert not any(p["agent"] == "funding" for p in before)
    agent = client.get("/funding/agent").json()
    assert agent["proposal"]["kind"] == "funding.finance_and_hire" and not agent["accepted"]

    r = client.post("/funding/accept", json={"purchase": "oven"})
    assert r.status_code == 200, r.text
    out = r.json()
    with SessionLocal() as db:
        p = db.get(Proposal, out["proposal_id"])
        assert p.agent == "funding" and p.status == "executed" and p.impact_cents == 0
        assert not db.scalars(
            select(PlanAdjustment).where(PlanAdjustment.proposal_id == p.id)
        ).all()
        actions = [a.action for a in db.scalars(select(AuditLog)).all()]
    assert {"proposal.approved", "funding.finance_and_hire.executed", "guided_plan.created"} <= set(
        actions
    )
    # The dashboard plan and its gap are unchanged.
    assert client.get("/forecast").json()["summary"]["gap_cents"] == gap
    after = client.post("/agents/run").json()
    plan_ids = lambda ps: sorted(x["id"] for x in ps if x["agent"] != "funding")  # noqa: E731
    assert plan_ids(after) == plan_ids(before)
    assert client.get("/funding/agent").json()["accepted"] is True
    # Accepting again returns the same plan.
    again = client.post("/funding/accept", json={"purchase": "oven"}).json()
    assert again["plan"]["id"] == out["plan"]["id"]
    summary = client.get("/agents/summary").json()
    assert next(a for a in summary["agents"] if a["agent"] == "funding")["counts"]["executed"] == 1


def test_accept_refused_when_cash_is_recommended(client, monkeypatch):
    connect(client)
    monkeypatch.setattr(E, "MIN_ADVANTAGE_CENTS", 10**12)
    assert client.post("/funding/accept", json={"purchase": "oven"}).status_code == 409


def test_next_moves_offer_funding_until_the_plan_starts(client, always_loan):
    connect(client)

    def ids():
        return [
            a["id"] for a in client.get("/actions/next", params={"limit": 20}).json()["actions"]
        ]

    assert "funding:oven" in ids()
    move = next(a for a in client.get("/actions/next", params={"limit": 20}).json()["actions"]
                if a["id"] == "funding:oven")  # fmt: skip
    assert move["href"] == "/funding" and move["path"] is None
    client.post("/funding/accept", json={"purchase": "oven"})
    assert "funding:oven" not in ids()


# ---- Guided plans ---------------------------------------------------------------------------
def _spec(i: str) -> G.StepSpec:
    return G.StepSpec(id=i, title=i, title_el=i, how="h", how_el="h", who="you")


def test_guided_engine_orders_and_unlocks_in_order():
    steps = G.number([_spec("a"), _spec("b"), _spec("c")])
    assert [s.status for s in steps] == ["ready", "locked", "locked"]
    with pytest.raises(G.StepLocked):
        G.complete(steps, "b", datetime.now(UTC))
    steps = G.complete(steps, "a", datetime.now(UTC))
    assert [s.status for s in steps] == ["done", "ready", "locked"]
    assert G.next_step(steps).id == "b" and G.progress(steps) == (1, 3)
    with pytest.raises(ValueError):
        G.number([_spec("a"), _spec("a")])


def test_funding_plan_steps_complete_and_auto_tick(client, always_loan):
    connect(client)
    plan = client.post("/funding/accept", json={"purchase": "oven"}).json()["plan"]
    ids = [s["id"] for s in plan["steps"]]
    assert ids[:2] == ["preapprove", "accept"] and ids[-1] == "check_in"
    dues = [s["due"] for s in plan["steps"]]
    assert dues == sorted(dues)
    assert plan["steps"][0]["action"]["href"].startswith("/loans?")
    assert {s["who"] for s in plan["steps"]} <= {"you", "pyxis", "boc", "jinius"}
    if "job_ad" in ids:
        ad = next(s for s in plan["steps"] if s["id"] == "job_ad")
        assert ad["draft"] and ad["draft_el"]
    # Locked steps can't be ticked off out of order.
    r = client.post(f"/plans/{plan['id']}/steps/check_in/complete")
    assert r.status_code == 409 and r.json()["detail_el"]
    nxt = client.get("/plans/next").json()["next"]
    assert nxt["step"]["id"] == "preapprove" and nxt["total"] == len(ids)
    # Applying for the loan ticks step 1 off by itself.
    amount = plan["context"]["loan_amount_cents"]
    q = client.post("/loans/quote", json={"workspace": "business", "purpose": "Deck oven",
                                          "amount_cents": amount}).json()  # fmt: skip
    eq = next(o for o in q["options"] if o["id"] == "equipment_48")
    r = client.post("/loans/applications", json={"workspace": "business", "quote_id": q["id"],
                                                  "option_id": eq["id"], "consent": True})  # fmt: skip
    assert r.status_code == 201, r.text
    p = client.get(f"/plans/{plan['id']}").json()
    assert p["steps"][0]["status"] == "done" and p["steps"][0]["done_by"] == "auto:loan_applied"
    assert p["next_step_id"] == "accept"
    # The owner ticks the next one off by hand: audited.
    p = client.post(f"/plans/{plan['id']}/steps/accept/complete").json()
    assert p["done"] == 2 and p["steps"][1]["done_by"] == "user"
    with SessionLocal() as db:
        done = [
            a for a in db.scalars(select(AuditLog)).all() if a.action == "guided_plan.step_done"
        ]
    assert len(done) == 2
    assert client.get("/plans").json()["plans"][0]["id"] == plan["id"]
    assert client.post(f"/plans/{plan['id']}/cancel").json()["status"] == "cancelled"
    assert client.get("/plans/next").json()["next"] is None


# ---- Assistant ------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("Should I pay cash for the oven?", "funding"),
        ("να πληρώσω τον φούρνο μετρητά;", "funding"),
        ("Cash or loan for a €2,500 laptop?", "funding"),
        ("Can I hire someone?", "hire"),
        ("μπορώ να προσλάβω κάποιον;", "hire"),
        ("How do I grow without running out of cash?", "grow_cash"),
        ("What's next?", "plan_next"),
        ("ποιο είναι το επόμενο βήμα;", "plan_next"),
        ("Should I get a loan for the oven?", "grow"),  # unchanged
        ("What should I do next?", "next_actions"),  # unchanged
    ],
)
def test_detect_funding_intents(text, intent):
    assert detect(text, "business", TODAY).name == intent


def test_assistant_cash_or_loan(client):
    connect(client)
    c = compare(client)
    a = ask(client, "Should I pay cash for the oven?")
    assert c["headline"] in a["reply"] and c["for_bank"] in a["reply"]
    assert any(
        card["type"] == "forecast" and len(card.get("labels", [])) == 2 for card in a["cards"]
    )
    hrefs = [x.get("href") for x in a["actions"]]
    paths = [x.get("path") for x in a["actions"]]
    if c["recommendation"] == "loan":
        assert "/funding/accept" in paths and c["pre_approve_href"] in hrefs
    else:
        assert "/funding/accept" not in paths
    el = ask(client, "να πληρώσω τον φούρνο μετρητά;", "el")
    assert c["headline_el"] in el["reply"]


def test_assistant_hire_and_next_step(client, always_loan):
    connect(client)
    h = client.get("/funding/hire").json()
    a = ask(client, "Can I hire someone?")
    assert h["headline"] in a["reply"]
    assert ask(client, "μπορώ να προσλάβω κάποιον;", "el")["reply"].startswith(h["headline_el"])
    # No plan yet: "what's next?" falls back to the next best moves.
    assert "step 1 of" not in ask(client, "What's next?")["reply"]
    plan = client.post("/funding/accept", json={"purchase": "oven"}).json()["plan"]
    a = ask(client, "What's next?")
    assert plan["steps"][0]["title"] in a["reply"]
    assert f"/plans/{plan['id']}/steps/preapprove/complete" in [x.get("path") for x in a["actions"]]
    el = ask(client, "ποιο είναι το επόμενο βήμα;", "el")
    assert plan["steps"][0]["title_el"] in el["reply"]


class _Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _FakeMessages:
    def __init__(self, log, tool):
        self.log, self.tool = log, tool

    async def create(self, **kw):
        self.log.append({**kw, "messages": list(kw["messages"])})
        if len(self.log) == 1:
            return _Block(stop_reason="tool_use", content=[
                _Block(type="tool_use", id="t1", name=self.tool[0], input=self.tool[1])])  # fmt: skip
        return _Block(
            stop_reason="end_turn", content=[_Block(type="text", text="I'd finance the oven.")]
        )


@pytest.mark.parametrize(
    "tool",
    [("funding_compare", {"purchase": "oven"}), ("hire_plan", {}), ("guided_plan_next", {})],
)
def test_claude_engine_funding_tools(client, monkeypatch, tool):
    connect(client)
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "claude")
    monkeypatch.setattr(s, "anthropic_api_key", "test-key-not-real")
    log: list[dict] = []
    fake = types.ModuleType("anthropic")

    class AsyncAnthropic:
        def __init__(self, **kw):
            self.messages = _FakeMessages(log, tool)

    fake.AsyncAnthropic = AsyncAnthropic
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    body = ask(client, "Should I pay cash for the oven?")
    assert body["engine"] == "claude" and body["reply"] == "I'd finance the oven."
    assert {"funding_compare", "hire_plan", "guided_plan_next"} <= {
        t["name"] for t in log[0]["tools"]
    }
    assert "I'd finance the oven" in log[0]["system"] and "guided_plan_next" in log[0]["system"]
    result = log[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and "is_error" not in result
    if tool[0] == "funding_compare":
        c = compare(client)
        assert str(c["net_vs_cash_cents"]) in result["content"]


def test_hiring_step_puts_the_baker_on_the_payroll_staff_list(client, always_loan):
    connect(client)
    plan = client.post("/funding/accept", json={"purchase": "oven"}).json()["plan"]
    ids = [s["id"] for s in plan["steps"]]
    if "payroll" not in ids:
        pytest.skip("no hire in this scenario")
    before = client.get("/staff").json()["counts"]["total"]
    for sid in ids[: ids.index("payroll") + 1]:
        r = client.post(f"/plans/{plan['id']}/steps/{sid}/complete")
        assert r.status_code == 200, r.text
    staff = client.get("/staff").json()
    assert staff["counts"]["total"] == before + 1
    new = staff["people"][-1]
    assert new["name"].startswith("New baker") and new["status"] == "not_invited"
    # Completing again doesn't add a second baker; the invitation works for them.
    client.post(f"/plans/{plan['id']}/steps/payroll/complete")
    assert client.get("/staff").json()["counts"]["total"] == before + 1
    r = client.post("/staff/invitations", json={"consent": True, "lang": "en",
                                               "people": [{"id": new["id"], "contact": "+357 99 123456"}]})  # fmt: skip
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert any(a.action == "staff.hired" for a in db.scalars(select(AuditLog)).all())

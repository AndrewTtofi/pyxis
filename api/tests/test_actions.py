"""Next best actions (/actions/next): ranked Bank of Cyprus, Jinius and JCC steps that help the
customer now. Free fixes before loans, no loan without a reason, EN/EL, and every action calls an
endpoint on the assistant's allow-list (the web's defence in depth)."""

import re
from pathlib import Path

import pytest

from app.actions import engine
from app.config import get_settings

PANEL = Path(__file__).resolve().parents[2] / "web/components/assistant/assistant-panel.tsx"


@pytest.fixture(autouse=True)
def _rules_engine(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "assistant_engine", "rules")
    monkeypatch.setattr(s, "anthropic_api_key", "")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def nxt(client, workspace="business", lang="en", limit=20):
    r = client.get("/actions/next", params={"workspace": workspace, "lang": lang, "limit": limit})
    assert r.status_code == 200, r.text
    return r.json()


def by_kind(d, kind):
    return [a for a in d["actions"] if a["kind"] == kind]


def allowed_patterns() -> list[tuple[str, re.Pattern]]:
    """The web assistant's ALLOWED_ACTIONS, read from its source (same regex syntax here)."""
    src = PANEL.read_text()
    block = src[src.index("const ALLOWED_ACTIONS") : src.index("function isAllowed")]
    return [(m, re.compile(rx)) for m, rx in re.findall(r'\["(\w+)", /(.+?)/\]', block)]


def approve_fixes(client):
    for p in client.get("/proposals").json():
        if p["status"] == "proposed" and p["agent"] != "financing":
            assert client.post(f"/proposals/{p['id']}/approve").status_code == 200


def test_needs_a_bank_connection(client):
    assert client.get("/actions/next").status_code == 409
    assert client.get("/actions/next", params={"workspace": "personal"}).status_code == 409


def test_free_fixes_come_before_any_loan(client):
    connect(client)
    d = nxt(client)
    # Before the agents have run: the free plan first, no bridge yet, the growth loan below it.
    assert d["actions"][0]["id"] == "plan:run"
    assert d["actions"][0]["path"] == "/agents/run" and d["actions"][0]["benefit_cents"] > 0
    assert not by_kind(d, "bridge")
    growth = by_kind(d, "growth_loan")[0]
    assert growth["score"] < d["actions"][0]["score"]

    client.post("/agents/run")
    d = nxt(client)
    fixes = by_kind(d, "free_fix")
    assert len(fixes) >= 3 and not by_kind(d, "bridge")
    growth = by_kind(d, "growth_loan")[0]
    assert all(f["score"] > growth["score"] for f in fixes)
    assert growth["score_parts"]["fit"] == engine.FIT["growth_loan"] - engine.LOANS_AFTER_FIXES
    # A reminder carries a JCC pay link; each fix's benefit is the proposal's own impact.
    props = {f"proposal:{p['id']}": p for p in client.get("/proposals").json()}
    for f in fixes:
        assert f["benefit_cents"] == props[f["id"]]["impact_cents"] > 0
        assert f["path"] == f"/proposals/{props[f['id']]['id']}/approve"
    assert {f["partner"] for f in fixes} >= {"jcc", "boc"}


def test_bridge_only_for_the_gap_left_after_the_fixes(client):
    connect(client)
    client.post("/agents/run")
    approve_fixes(client)
    client.post("/agents/run")
    d = nxt(client)
    assert not by_kind(d, "free_fix")
    bridge = by_kind(d, "bridge")[0]
    offer = client.get("/financing").json()["offer"]
    assert bridge["amount_cents"] == offer["amount_cents"] == 150_000  # €1,500, as in the demo
    assert bridge["benefit_cents"] == offer["gap_cents"] < 100_000
    assert bridge["path"] == f"/proposals/{offer['proposal_id']}/approve"
    # Once accepted there is no gap left, so no loan is offered for it.
    assert client.post(bridge["path"]).status_code == 200
    assert not by_kind(nxt(client), "bridge")


def test_growth_loan_matches_the_growth_page_and_goes_once_applied(client):
    connect(client)
    g = client.get("/financing/growth").json()
    growth = by_kind(nxt(client), "growth_loan")[0]
    assert growth["amount_cents"] == g["loan"]["amount_cents"] == 650_000
    assert growth["benefit_cents"] == g["summary"]["net_year_cents"]
    assert f"{g['summary']['payback_months']} months" in growth["title"]
    assert growth["body"] == {"levers": ["oven", "marketplace", "suppliers"]}
    assert client.post(growth["path"], json=growth["body"]).status_code == 200
    assert not by_kind(nxt(client), "growth_loan")


def test_no_growth_loan_without_a_growth_case():
    from app.growth.plan import Loan, Summary

    class Plan:
        loan = Loan(
            product="x",
            product_el="x",
            amount_cents=650_000,
            apr=0.069,
            term_months=48,
            monthly_cents=15_535,
            total_interest_cents=95_674,
            payout_date="2026-12-15",
            first_repayment_date="2027-01-15",
        )
        levers: list = []

    weak = Plan()
    weak.summary = Summary(
        gain_year_cents=200_000,
        repayments_year_cents=170_000,
        net_year_cents=30_000,
        coverage=1.2,
        payback_months=40,
    )
    assert engine._growth(weak, False) == []
    weak.summary = Summary(
        gain_year_cents=2_000_000,
        repayments_year_cents=170_000,
        net_year_cents=1_830_000,
        coverage=11.8,
        payback_months=60,  # longer than the loan
    )
    assert engine._growth(weak, False) == []
    assert engine._growth(None, False) == []


def test_ranking_and_jinius_and_boc_services(client):
    connect(client)
    d = nxt(client)
    scores = [a["score"] for a in d["actions"]]
    assert scores == sorted(scores, reverse=True)
    for a in d["actions"]:
        p = a["score_parts"]
        assert a["score"] == pytest.approx(p["benefit"] + p["urgency"] + p["fit"], abs=0.11)
        assert a["title"] and a["why"] and a["cta"] and a["done"]
        assert a["partner"] in ("boc", "jinius", "jcc", "city")
    kinds = {a["kind"] for a in d["actions"]}
    assert {"payroll", "utility", "einvoice", "invite", "shop", "tender"} <= kinds
    flour = next(a for a in d["actions"] if a["id"] == "tender:sw-flour-t55")
    assert flour["benefit_cents"] == 380_800 and "€3,808" in flour["title"]
    # The new oven ends the service visits: no tender for them while the oven is in the plan.
    assert "tender:sw-oven-service" not in {a["id"] for a in d["actions"]}
    shop = by_kind(d, "shop")[0]
    assert shop["due_date"] == "2026-12-04"  # before the Christmas market
    assert d["total"] == len(d["actions"])
    assert len(nxt(client, limit=3)["actions"]) == 3


def test_every_action_path_is_on_the_assistant_allow_list(client):
    connect(client)
    patterns = allowed_patterns()
    assert len(patterns) >= 10
    seen = []
    for step in range(3):
        for ws in ("business", "personal"):
            for a in nxt(client, ws)["actions"]:
                if a["href"]:
                    assert a["href"].startswith("/") and a["path"] is None
                    continue
                assert any(m == a["method"] and rx.fullmatch(a["path"]) for m, rx in patterns), a
                seen.append(a["path"])
        if step == 0:
            client.post("/agents/run")
        elif step == 1:
            approve_fixes(client)
            client.post("/agents/run")
    assert any(p.startswith("/proposals/") for p in seen)
    assert any(p.startswith("/personal/goals/") for p in seen)


def test_taking_an_action_is_audited_and_it_leaves_the_list(client):
    connect(client)
    d = nxt(client)
    flour = next(a for a in d["actions"] if a["id"] == "tender:sw-flour-t55")
    assert client.post(flour["path"]).status_code == 200
    audit = client.get("/audit").json()
    assert any(e["action"] == "offers.switch" for e in audit)
    assert "tender:sw-flour-t55" not in {a["id"] for a in nxt(client)["actions"]}


def test_greek(client):
    connect(client)
    en, el = nxt(client), nxt(client, lang="el")
    assert [a["id"] for a in en["actions"]] == [a["id"] for a in el["actions"]]
    for a, b in zip(en["actions"], el["actions"], strict=True):
        assert a["title"] != b["title"] and a["score"] == b["score"]
    growth = by_kind(el, "growth_loan")[0]
    assert "6.500 €" in growth["title"] and "μήνες" in growth["title"]
    assert re.search(r"[α-ω]", by_kind(el, "tender")[0]["why"])


def test_personal_actions(client):
    connect(client)
    d = nxt(client, "personal")
    ids = [a["id"] for a in d["actions"]]
    assert "suggestion:move-idle-cash" in ids
    so = by_kind(d, "standing_order")[0]
    goal = client.get("/personal/savings").json()["goals"][0]
    assert so["body"] == {"amount_cents": goal["monthly_needed_cents"], "frequency": "MONTHLY"}
    assert by_kind(d, "bill") and all(a["partner"] == "boc" for a in d["actions"])
    # Taking the standing order removes it; the audit log records it.
    assert client.post(so["path"], json=so["body"]).status_code in (200, 201)
    assert not by_kind(nxt(client, "personal"), "standing_order")
    el = nxt(client, "personal", "el")
    assert "Τράπεζα" in el["actions"][0]["title"]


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


def test_assistant_what_should_i_do_next(client):
    connect(client)
    top = nxt(client, limit=3)["actions"]
    a = ask(client, "What should I do next?")
    assert a["reply"].startswith("Your next best moves")
    assert top[0]["title"] in a["reply"]
    paths = [x.get("path") for x in a["actions"] if x.get("path")]
    assert paths == [t["path"] for t in top if t["path"]]
    g = ask(client, "τι να κάνω τώρα;", lang="el")
    assert g["reply"].startswith("Οι επόμενες καλύτερες κινήσεις")
    p = ask(client, "what's my next best move?", workspace="personal")
    assert p["reply"].startswith("Your next best moves") and p["actions"]

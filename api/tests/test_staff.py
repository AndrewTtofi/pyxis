"""Staff get Pyxis free (app/staff): consent, invitations, the public join page, the mock salary
account that switches the next payroll line, the owner's counts, next best moves, the guided plan
and the assistant (rules and Claude engines). Values come from the API, not hardcoded."""

import sys
import types

from sqlalchemy import select

from app.agents.banking import EMPLOYEES
from app.config import get_settings
from app.db import SessionLocal
from app.models import AuditLog, Proposal
from app.staff import incentives


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def actions(client, workspace="business", lang="en"):
    r = client.get(f"/actions/next?workspace={workspace}&lang={lang}&limit=20")
    assert r.status_code == 200, r.text
    return r.json()["actions"]


def audit_actions():
    with SessionLocal() as db:
        return [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]


def invite_two(client):
    r = client.post(
        "/staff/invitations",
        json={"consent": True, "lang": "el", "people": [
            {"id": "s2", "contact": "+357 99 123456"}, {"id": "s3", "contact": "s@example.com"}]},
    )  # fmt: skip
    assert r.status_code == 200, r.text
    return r.json()


def test_owner_needs_the_bank_and_join_is_public(client):
    assert client.get("/staff").status_code == 409
    assert client.get("/staff/join/deadbeef00").status_code == 404


def test_overview_shares_names_only(client):
    connect(client)
    ov = client.get("/staff").json()
    assert ov["counts"]["total"] == len(EMPLOYEES)
    assert [p["name"] for p in ov["people"]] == [e[0] for e in EMPLOYEES]
    body = str(ov)
    for _, iban, _ in EMPLOYEES:
        assert iban not in body  # no IBANs and no salaries in the owner's offer
    assert all("amount_cents" not in p for p in ov["people"])
    assert ov["package"]["welcome_bonus_cents"] == incentives.WELCOME_BONUS_CENTS
    assert "Illustrative" in ov["package"]["label_en"]
    assert ov["headline_en"] == "Every small business brings its staff."


def test_consent_and_contact_are_required(client):
    connect(client)
    r = client.post("/staff/invitations", json={"consent": False, "people": [
        {"id": "s1", "contact": "+357 99 123456"}]})  # fmt: skip
    assert r.status_code == 422 and r.json()["detail_el"]
    r = client.post("/staff/invitations", json={"consent": True, "people": [
        {"id": "s1", "contact": "not a contact"}]})  # fmt: skip
    assert r.status_code == 422
    assert client.get("/staff").json()["counts"]["invited"] == 0


def test_invite_join_open_account_switches_payroll(client):
    connect(client)
    ov = invite_two(client)
    p = next(x for x in ov["people"] if x["id"] == "s2")
    assert p["status"] == "invited" and p["link"].endswith(f"/join/{p['code']}")
    assert p["link"] in p["text_en"] and p["link"] in p["text_el"]
    assert "Bank of Cyprus" in p["text_en"] and "Τράπεζας Κύπρου" in p["text_el"]
    assert ov["counts"]["invited"] == 2 and ov["consent"]["shared"] == ["name", "phone_or_email"]

    page = client.get(f"/staff/join/{p['code']}").json()
    assert page["first_name"] == p["name"].split()[0]
    assert page["suggestions"][0]["kind"] == "salary_account"
    assert "Bank of Cyprus account" in page["suggestions"][0]["body_en"]
    assert page["steps"][0]["key"] == "account" and page["steps"][0]["status"] == "next"
    assert client.post(f"/staff/join/{p['code']}").json()["joined"] is True

    bad = client.post(
        f"/staff/join/{p['code']}/account",
        json={"name": "A C", "phone": "+357 99 765432", "consent": False},
    )
    assert bad.status_code == 422
    opened = client.post(
        f"/staff/join/{p['code']}/account",
        json={"name": p["name"], "phone": "+357 99 765432", "consent": True},
    )
    assert opened.status_code == 200, opened.text
    acc = opened.json()["account"]
    assert acc["demo"] is True and "iban" not in acc and acc["iban_masked"].startswith("CY")
    again = client.post(
        f"/staff/join/{p['code']}/account",
        json={"name": p["name"], "phone": "+357 99 765432", "consent": True},
    )
    assert again.status_code == 409

    ov = client.get("/staff").json()
    assert ov["counts"]["accounts_opened"] == 1
    assert ov["counts"]["at_boc"] == ov["owner_benefit"]["at_boc"]

    # The next payroll payment pays this person into the new account
    sugg = client.get("/banking/suggestions").json()
    for s in sugg["payroll"]:
        line = next(x for x in s["payload"]["lines"] if x["name"] == p["name"])
        assert line.get("new_boc_account") is True and line["iban"].endswith(
            acc["iban_masked"][-4:]
        )
    acts = audit_actions()
    for a in ("staff.consent", "staff.invited", "staff.joined", "staff.account.opened",
              "staff.payroll.switched"):  # fmt: skip
        assert a in acts


def test_demo_joins_and_fee_waiver(client):
    connect(client)
    client.post("/staff/invitations", json={"consent": True, "people": [
        {"id": p["id"], "contact": f"+357 99 00000{i}"}
        for i, p in enumerate(client.get("/staff").json()["people"])]})  # fmt: skip
    ov = client.post("/staff/demo-joins").json()
    c = ov["counts"]
    assert c["joined"] == c["total"]
    assert 0 < c["accounts_opened"] < c["total"]
    assert ov["owner_benefit"]["fees_waived"] == (c["at_boc"] >= incentives.FEE_WAIVER_MIN_STAFF)


def test_next_moves_and_guided_plan(client):
    connect(client)
    ids = [a["id"] for a in actions(client)]
    assert "staff:invite" in ids
    give = next(a for a in actions(client) if a["id"] == "staff:invite")
    assert give["href"] == "/staff" and give["title"] == "Give your staff Pyxis free"
    el = next(a for a in actions(client, lang="el") if a["id"] == "staff:invite")
    assert "Pyxis" in el["title"] and "προσωπικό" in el["title"]
    invite_two(client)
    ids = [a["id"] for a in actions(client)]
    assert "staff:invite" in ids  # not everyone yet
    plans = client.get("/plans?workspace=business").json()
    items = plans if isinstance(plans, list) else plans.get("plans", plans.get("items", []))
    staff = next(p for p in items if p["kind"] == "business.staff_onboarding")
    assert staff["steps"][0]["status"] == "done"


def test_payroll_paid_is_detected(client):
    connect(client)
    assert client.get("/staff").json()["payroll_paid"] is False
    with SessionLocal() as db:
        db.add(
            Proposal(
                agent="payments",
                kind="payments.payroll",
                status="executed",
                title="Payroll",
                rationale="",
                payload={},
                dedupe_key="t:payroll",
            )
        )
        db.commit()
    assert client.get("/staff").json()["payroll_paid"] is True


def ask(client, text, workspace="business", lang="en"):
    r = client.post("/assistant/chat", json={"messages": [{"role": "user", "content": text}],
                                             "workspace": workspace, "lang": lang})  # fmt: skip
    assert r.status_code == 200, r.text
    return r.json()


def test_assistant_rules_engine_en_el(client):
    connect(client)
    en = ask(client, "Give my staff Pyxis")
    assert f"{len(EMPLOYEES)} staff" in en["reply"] and "never salaries" in en["reply"]
    assert any(a.get("href") == "/staff" for a in en["actions"])
    el = ask(client, "Δώσε την Pyxis στο προσωπικό μου", lang="el")
    assert "Τράπεζας Κύπρου" in el["reply"]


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
                    type="tool_use", id="t1", name="staff_invite_status", input={})])  # fmt: skip
            return _Block(stop_reason="end_turn",
                          content=[_Block(type="text", text="Invite your 6 staff.")])  # fmt: skip

    fake = types.ModuleType("anthropic")

    class AsyncAnthropic:
        def __init__(self, **kw):
            self.messages = Messages()

    fake.AsyncAnthropic = AsyncAnthropic
    monkeypatch.setitem(sys.modules, "anthropic", fake)
    body = ask(client, "My payroll is done. Anything else?")
    assert body["engine"] == "claude"
    names = {t["name"] for t in log[0]["tools"]}
    assert {"staff_invite_status", "checkout_quote", "goal_readiness"} <= names
    assert "staff_invite_status" in log[0]["system"]  # the prompt says when to recommend it
    result = log[1]["messages"][-1]["content"][0]
    assert result["type"] == "tool_result" and f'"staff": {len(EMPLOYEES)}' in result["content"]
    assert any(a.get("href") == "/staff" for a in body["actions"])


def test_detect_intents_en_el():
    from datetime import date

    from app.assistant.intents import detect

    today = date(2026, 11, 27)
    for text, ws, lang, name in [
        ("Give my staff Pyxis", "business", "en", "staff_pyxis"),
        ("Δώσε την Pyxis στο προσωπικό μου", "business", "el", "staff_pyxis"),
        ("Can I pay for this in instalments?", "personal", "en", "checkout"),
        ("Μπορώ να πάρω κινητό σε δόσεις;", "personal", "el", "checkout"),
        ("When can I buy a house?", "personal", "en", "big_goal"),
        ("Πότε μπορώ να πάρω σπίτι;", "personal", "el", "big_goal"),
        ("Save for a car", "personal", "en", "big_goal"),
        ("Can I afford a €3,000 oven in January?", "business", "en", "afford"),
        ("Pay the payroll", "business", "en", "payroll"),
    ]:
        assert detect(text, ws, today, lang).name == name, text

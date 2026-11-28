"""The proposal -> approve -> execute -> audit loop, end to end on demo data."""


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def by_kind(proposals):
    return {p["kind"]: p for p in proposals}


def test_agents_need_a_bank_connection(client):
    assert client.post("/agents/run").status_code == 409


def test_agents_propose_the_demo_actions(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    kinds = [p["kind"] for p in proposals]
    assert kinds.count("collections.reminder") == 2
    assert {"payments.reschedule", "payments.batch", "compliance.vat_reserve"} <= set(kinds)
    assert "financing.offer" not in kinds  # only after the helpful actions are decided
    assert all(p["status"] == "proposed" for p in proposals)
    assert by_kind(proposals)["payments.reschedule"]["impact_cents"] > 0
    # Bilingual and explainable
    assert all(p["title_el"] and p["rationale"] and p["rationale_el"] for p in proposals)
    # Internal fields stay internal
    assert all("_adjustments" not in p["payload"] for p in proposals)


def test_running_agents_twice_does_not_duplicate(client):
    connect(client)
    first = client.post("/agents/run").json()
    second = client.post("/agents/run").json()
    assert [p["id"] for p in first] == [p["id"] for p in second]


def test_nothing_changes_until_approved(client):
    connect(client)
    before = client.get("/forecast").json()["summary"]["gap_cents"]
    client.post("/agents/run")
    assert client.get("/forecast").json()["summary"]["gap_cents"] == before


def test_full_demo_flow_ends_with_financing_closing_the_gap(client):
    connect(client)
    baseline_gap = client.get("/forecast").json()["summary"]["gap_cents"]
    proposals = client.post("/agents/run").json()

    for p in proposals:
        res = client.post(f"/proposals/{p['id']}/approve")
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "executed"

    after_actions = client.get("/forecast").json()["summary"]
    assert 0 < after_actions["gap_cents"] < baseline_gap
    assert after_actions["baseline_gap_cents"] == baseline_gap

    offer = by_kind(client.get("/proposals").json())["financing.offer"]
    assert offer["status"] == "proposed"
    assert offer["payload"]["amount_cents"] >= after_actions["gap_cents"]

    executed = client.post(f"/proposals/{offer['id']}/approve").json()
    assert executed["result"]["decision"] == "approved"
    assert client.get("/forecast").json()["summary"]["gap_cents"] == 0


def test_batch_payment_is_submitted_to_the_bank(client):
    connect(client)
    batch = by_kind(client.post("/agents/run").json())["payments.batch"]
    result = client.post(f"/proposals/{batch['id']}/approve").json()["result"]
    assert result["payment_count"] == len(batch["payload"]["payments"])
    assert result["batch_id"].startswith("PYXIS")


def test_reject_and_double_approve(client):
    connect(client)
    p = client.post("/agents/run").json()[0]
    assert client.post(f"/proposals/{p['id']}/reject").json()["status"] == "rejected"
    assert client.post(f"/proposals/{p['id']}/approve").status_code == 409
    assert client.post("/proposals/9999/approve").status_code == 404


def test_every_step_is_audited(client):
    connect(client)
    p = client.post("/agents/run").json()[0]
    client.post(f"/proposals/{p['id']}/approve")
    actions = [e["action"] for e in client.get("/audit").json()]
    assert "proposal.created" in actions
    assert "proposal.approved" in actions
    assert f"{p['kind']}.executed" in actions
    entry = next(e for e in client.get("/audit").json() if e["action"] == "proposal.approved")
    assert entry["actor"] == "user" and entry["details"]["summary_el"]


def test_demo_reset(client):
    connect(client)
    client.post("/agents/run")
    assert client.post("/demo/reset").json() == {"status": "reset"}
    assert client.get("/proposals").json() == []
    assert client.get("/bank/status").json()["connected"] is False


def test_approve_says_409_when_the_proposal_vanishes_mid_execution(client, monkeypatch):
    """A demo reset while a slow (live sandbox) approval runs must not surface as a 500."""
    from app.agents import orchestrator
    from app.db import SessionLocal
    from app.models import Proposal

    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})
    proposals = client.post("/agents/run").json()
    target = next(p for p in proposals if p["agent"] == "payments")
    real_execute = orchestrator.banking.execute

    async def vanish_then_execute(ctx, kind, payload):
        with SessionLocal() as other:
            from sqlalchemy import delete, text

            other.execute(text("SET LOCAL pyxis.allow_audit_delete = 'on'"))
            other.execute(delete(Proposal).where(Proposal.id == target["id"]))
            other.commit()
        return await real_execute(ctx, kind, payload)

    monkeypatch.setattr(orchestrator.banking, "execute", vanish_then_execute)
    r = client.post(f"/proposals/{target['id']}/approve")
    assert r.status_code == 409
    assert "reset" in r.json()["detail"]

"""The agents page: summary per agent, proposal history with filters, and reminder messages."""


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def by_kind(proposals):
    return {p["kind"]: p for p in proposals}


def agent(summary, name):
    return next(a for a in summary["agents"] if a["agent"] == name)


def test_summary_is_empty_before_any_run(client):
    summary = client.get("/agents/summary").json()
    assert [a["agent"] for a in summary["agents"]] == [
        "collections",
        "payments",
        "compliance",
        "financing",
        "procurement",  # listed, never proposes (its output is /offers/savings)
        "funding",  # off-plan: proposes on request (app/funding), never in /agents/run
    ]
    assert summary["added_cents"] == 0
    assert summary["last_activity_at"] is None
    assert client.get("/agents/history").json() == []
    assert client.get("/agents/messages").json() == []


def test_summary_counts_and_euros_follow_the_loop(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    summary = client.get("/agents/summary").json()
    assert summary["totals"]["proposed"] == len(proposals)
    assert agent(summary, "collections")["counts"]["proposed"] == 2
    assert agent(summary, "financing")["counts"]["proposed"] == 0
    assert summary["added_cents"] == 0
    assert summary["waiting_cents"] > 0
    assert summary["last_activity_at"] is not None

    reminder = by_kind(proposals)["collections.reminder"]
    client.post(f"/proposals/{reminder['id']}/approve")
    vat = by_kind(proposals)["compliance.vat_reserve"]
    client.post(f"/proposals/{vat['id']}/reject")

    summary = client.get("/agents/summary").json()
    col = agent(summary, "collections")
    assert col["counts"] == {
        "proposed": 1,
        "approved": 0,
        "executed": 1,
        "rejected": 0,
        "failed": 0,
    }
    assert col["added_cents"] == reminder["impact_cents"] > 0
    assert agent(summary, "compliance")["counts"]["rejected"] == 1
    assert summary["added_cents"] == sum(a["added_cents"] for a in summary["agents"])


def test_history_is_newest_first_and_filters(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    history = client.get("/agents/history").json()
    assert [p["id"] for p in history] == sorted((p["id"] for p in proposals), reverse=True)
    assert all("_adjustments" not in p["payload"] for p in history)

    batch = by_kind(proposals)["payments.batch"]
    client.post(f"/proposals/{batch['id']}/approve")

    executed = client.get("/agents/history", params={"status": "executed"}).json()
    assert [p["id"] for p in executed] == [batch["id"]]
    result = executed[0]["result"]
    assert result["batch_id"].startswith("PYXIS")
    assert executed[0]["decided_at"] and executed[0]["executed_at"]

    payments = client.get("/agents/history", params={"agent": "payments"}).json()
    assert {p["agent"] for p in payments} == {"payments"}
    both = client.get("/agents/history", params={"agent": "payments", "status": "proposed"})
    assert all(p["status"] == "proposed" and p["agent"] == "payments" for p in both.json())


def test_history_rejects_unknown_filters(client):
    assert client.get("/agents/history", params={"status": "nope"}).status_code == 422
    assert client.get("/agents/history", params={"agent": "nope"}).status_code == 422


def test_messages_show_drafts_then_the_outbox(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    messages = client.get("/agents/messages").json()
    assert len(messages) == 2
    assert all(m["delivery"] == "draft" and m["sent_at"] is None for m in messages)
    assert {m["language"] for m in messages} == {"en", "el"}
    for m in messages:
        assert m["pay_link"] in m["body"]
        assert m["to"] and m["subject"] and m["customer"]

    reminders = [p for p in proposals if p["kind"] == "collections.reminder"]
    client.post(f"/proposals/{reminders[0]['id']}/approve")
    client.post(f"/proposals/{reminders[1]['id']}/reject")

    by_id = {m["proposal_id"]: m for m in client.get("/agents/messages").json()}
    sent = by_id[reminders[0]["id"]]
    assert sent["delivery"] == "outbox"
    assert sent["sent_at"] is not None
    assert by_id[reminders[1]["id"]]["delivery"] == "not_sent"

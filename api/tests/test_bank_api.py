from urllib.parse import parse_qs, urlparse


def connect(client) -> dict:
    res = client.post("/bank/connect")
    assert res.status_code == 200
    body = res.json()
    q = parse_qs(urlparse(body["authorize_url"]).query)
    res = client.post(
        "/bank/callback",
        json={"code": q["code"][0], "subscription_id": q["subscription_id"][0]},
    )
    assert res.status_code == 200
    return res.json()


def test_status_before_connecting(client):
    body = client.get("/bank/status").json()
    assert body["connected"] is False and body["mock_mode"] is True


def test_accounts_require_connection(client):
    assert client.get("/bank/accounts").status_code == 409


def test_connect_flow_and_account_data(client):
    conn = connect(client)
    assert conn["connected"] is True and conn["account_count"] >= 1

    accounts = client.get("/bank/accounts").json()
    assert accounts and isinstance(accounts[0]["balance"]["available_cents"], int)

    txs = client.get("/bank/transactions", params={"days": 730}).json()
    assert txs
    dates = [t["posting_date"] for t in txs]
    assert dates == sorted(dates, reverse=True)


def test_every_consent_step_is_audited(client):
    connect(client)
    client.delete("/bank/connection")
    actions = [e["action"] for e in client.get("/audit").json()]
    assert actions == ["bank.consent.revoked", "bank.consent.granted", "bank.consent.requested"]
    assert client.get("/bank/status").json()["connected"] is False

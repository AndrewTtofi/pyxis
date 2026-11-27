from tests.test_bank_api import connect

VALID = {
    "name": "Maria's Bakery",
    "owner_name": "Maria Georgiou",
    "sector": "bakery",
    "city": "Nicosia",
    "vat_number": "cy10000000x",
    "email": "Maria@Bakery.example",
    "language": "el",
    "cash_buffer_cents": 200_000,
    "brief_enabled": True,
    "brief_weekday": 0,
    "alert_shortfall": True,
    "alert_overdue": False,
}


def test_defaults_come_from_the_demo_scenario(client):
    body = client.get("/profile").json()
    assert body["saved"] is False
    assert body["name"] == "Maria's Bakery" and body["name_el"] == "Φούρνος της Μαρίας"
    assert body["owner_name"] == "Maria" and body["vat_number"] == "CY10000000X"
    assert body["language"] == "en" and body["cash_buffer_cents"] == 0
    assert body["brief_weekday"] == 0 and body["alert_shortfall"] is True


def test_save_normalises_and_persists(client):
    res = client.put("/profile", json=VALID)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["saved"] is True and body["updated_at"]
    assert body["vat_number"] == "CY10000000X" and body["email"] == "maria@bakery.example"
    again = client.get("/profile").json()
    assert again["language"] == "el" and again["cash_buffer_cents"] == 200_000
    assert again["alert_overdue"] is False

    client.put("/profile", json={**VALID, "city": "Limassol"})
    assert client.get("/profile").json()["city"] == "Limassol"


def test_changes_are_audited_without_personal_values(client):
    client.put("/profile", json=VALID)
    client.put("/profile", json={**VALID, "email": "new@bakery.example", "brief_weekday": 4})
    entry = client.get("/audit").json()[0]
    assert entry["action"] == "profile.updated"
    assert entry["summary"] == "Updated business settings: email, brief day"
    assert entry["details"]["summary_el"] == "Ενημέρωση ρυθμίσεων: email, ημέρα ενημέρωσης"
    assert entry["details"]["fields"] == ["email", "brief_weekday"]
    assert entry["details"]["changes"] == {"brief_weekday": {"from": 0, "to": 4}}
    assert "new@bakery.example" not in str(entry)


def test_saving_without_changes_is_not_logged_again(client):
    client.put("/profile", json=VALID)
    n = len(client.get("/audit").json())
    client.put("/profile", json=VALID)
    assert len(client.get("/audit").json()) == n


def test_validation(client):
    bad = [
        {"email": "not-an-email"},
        {"vat_number": "12345"},
        {"cash_buffer_cents": -1},
        {"brief_weekday": 7},
        {"language": "fr"},
        {"name": "   "},
        {"name": "x" * 201},
        {"owner_name": "x" * 121},
    ]
    for patch in bad:
        res = client.put("/profile", json={**VALID, **patch})
        assert res.status_code == 422, patch
    assert client.get("/profile").json()["saved"] is False
    # Empty optional fields are fine
    ok = client.put("/profile", json={**VALID, "email": "", "vat_number": "", "owner_name": ""})
    assert ok.status_code == 200


def test_consent_details(client):
    assert client.get("/profile/consent").json()["connected"] is False
    conn = connect(client)
    body = client.get("/profile/consent").json()
    assert body["connected"] is True and body["status"] == "active"
    assert body["provider"] == "boc"
    assert len(body["account_ids"]) == conn["account_count"]
    masked = body["subscription_id_masked"]
    assert "•" in masked and masked != conn["subscription_id"]
    assert masked[-4:] == conn["subscription_id"][-4:]
    assert body["valid_days"] == 180 and body["days_left"] in (179, 180)
    assert body["max_payments"] == 100 and body["max_amount_cents"] == 5_000_000

    assert client.delete("/bank/connection").status_code == 200
    after = client.get("/profile/consent").json()
    assert after["connected"] is False and after["status"] == "revoked"


def test_export_contains_profile_proposals_and_audit(client):
    connect(client)
    client.put("/profile", json=VALID)
    res = client.post("/profile/export")
    assert res.status_code == 200
    assert "attachment" in res.headers["content-disposition"]
    data = res.json()
    assert data["profile"]["email"] == "maria@bakery.example"
    assert data["bank_connection"]["status"] == "active"
    assert isinstance(data["proposals"], list)
    actions = [e["action"] for e in data["audit_log"]]
    assert "profile.updated" in actions and "bank.consent.granted" in actions
    assert "token" not in str(data).lower()
    assert client.get("/audit").json()[0]["action"] == "profile.exported"


def test_demo_reset_clears_the_profile(client):
    client.put("/profile", json=VALID)
    assert client.post("/demo/reset").status_code == 200
    assert client.get("/profile").json()["saved"] is False

"""What you owe the city: Nicosia Municipality fees as upcoming payments, paid after an approval
tap (audited), never added to the 90-day forecast; plus the assistant intent."""

from datetime import date

import pytest

from app.assistant.intents import detect
from app.signals import city_fees, nicosia_open_data

TODAY = date(2026, 11, 27)


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_needs_a_bank_connection(client):
    assert client.get("/city/fees").status_code == 409
    assert client.post("/city/fees/biz-refuse-2027/pay", json={"method": "boc"}).status_code == 409


def test_business_fees_are_upcoming_payments_outside_the_forecast(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    d = client.get("/city/fees").json()
    assert d["payer"] == "business" and d["payee"] == "Nicosia Municipality"
    kinds = {i["kind"] for i in d["items"]}
    assert kinds == {"refuse", "licence", "professional_tax"}
    assert d["total_cents"] == sum(i["amount_cents"] for i in d["items"]) == 84_000
    for i in d["items"]:
        assert i["estimate"] and not i["in_forecast"] and i["status"] == "due"
        # Every bill falls due after the 90-day horizon, so the demo forecast is untouched.
        assert date.fromisoformat(i["due"]) > date.fromisoformat(d["horizon_end"])
        assert not i["inside_horizon"]
    assert d["next_due"] == "2027-09-30"
    assert d["payee_account"].startswith("CY••")
    # Property tax: the state tax went in 2017; the municipal one is billed to the owner.
    assert d["not_owed"][0]["id"] == "property-tax-2027" and "rent" in d["not_owed"][0]["reason"]
    assert {f["id"] for f in d["facts"]} == {"fees-2025", "property-tax", "payment"}
    assert all(f["url"].startswith("https://") for f in d["facts"])
    assert client.get("/forecast").json()["summary"] == forecast


def test_household_side_in_greek(client):
    connect(client)
    d = client.get("/city/fees", params={"payer": "household", "lang": "el"}).json()
    assert [i["id"] for i in d["items"]] == ["home-refuse-2027"]
    assert d["items"][0]["name"].startswith("Τέλος σκυβάλων")
    assert d["payee"] == "Δήμος Λευκωσίας" and "πρόβλεψη" in d["forecast_note"]
    assert client.get("/city/fees", params={"payer": "shop"}).status_code == 422


def test_pay_by_bank_of_cyprus_is_scheduled_once_and_audited(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    res = client.post("/city/fees/biz-refuse-2027/pay", json={"method": "boc"})
    assert res.status_code == 200
    item = res.json()
    assert item["status"] == "scheduled" and item["payment"]["method"] == "boc"
    assert item["payment"]["execution_date"] == "2027-09-30" and item["payment"]["reference"]
    assert client.post("/city/fees/biz-refuse-2027/pay", json={"method": "boc"}).status_code == 409
    d = client.get("/city/fees").json()
    assert d["total_cents"] == 84_000 - 38_000
    audit = client.get("/audit").json()
    entries = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    assert any(
        e["action"] == "city.fee.pay"
        and e["actor"] == "user"
        and e["entity_id"] == "biz-refuse-2027"
        for e in entries
    )
    assert client.get("/forecast").json()["summary"] == forecast
    client.post("/demo/reset")
    connect(client)
    assert client.get("/city/fees").json()["total_cents"] == 84_000


def test_pay_by_jcc_link(client):
    connect(client)
    item = client.post("/city/fees/biz-licence-2027/pay", json={"method": "jcc"}).json()
    assert item["status"] == "link" and item["payment"]["pay_url"].startswith("https://")
    assert item["payment"]["pay_url"] == "https://www.jccsmart.com/businesses/19336015"
    assert client.post("/city/fees/nope/pay", json={"method": "jcc"}).status_code == 404
    assert (
        client.post("/city/fees/biz-licence-2027/pay", json={"method": "cash"}).status_code == 422
    )


def test_build_skips_past_bills():
    out = city_fees.build(date(2027, 10, 1), "business", "en", {})
    assert out.items == [] and out.total_cents == 0 and out.next_due is None


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("What do I owe the municipality?", "en"),
        ("τι χρωστάω στον δήμο;", "el"),
        ("Πόσο είναι το τέλος σκυβάλων;", "el"),
        ("when is the refuse fee due", "en"),
        ("professional tax", "en"),
    ],
)
def test_intent(text, lang):
    assert detect(text, "business", TODAY, lang).name == "city_fees"


@pytest.mark.parametrize(
    "text", ["What bills are due soon?", "Τι χρωστάω στους προμηθευτές;", "When is VAT due?"]
)
def test_intent_leaves_other_questions_alone(text):
    assert detect(text, "business", TODAY).name != "city_fees"


@pytest.mark.parametrize(
    ("workspace", "lang", "text", "expect"),
    [
        ("business", "en", "What do I owe the municipality?", "€840"),
        ("business", "el", "τι χρωστάω στον δήμο;", "840 €"),
        ("personal", "en", "What do I owe the municipality?", "€185"),
    ],
)
def test_assistant_answers(client, workspace, lang, text, expect):
    connect(client)
    d = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": text}],
            "lang": lang,
            "workspace": workspace,
        },
    ).json()
    assert expect in d["reply"]
    pay = next(a for a in d["actions"] if a.get("path", "").startswith("/city/fees/"))
    assert pay["confirm"] and pay["body"] == {"method": "boc"}


def test_open_data_snapshot_is_cited_and_offline(monkeypatch):
    monkeypatch.delenv("CITY_LIVE", raising=False)
    data = nicosia_open_data.open_data()
    assert data["live"] is False and data["licence"] == "CC BY 4.0"
    for ds in data["datasets"].values():
        assert ds["dataset_url"].startswith("https://") and ds["feed_url"].startswith("http")
    sq = nicosia_open_data.find("squares", "Πλατεία Ελευθερίας", data)
    assert sq and sq["lat"] == pytest.approx(35.1697, abs=1e-3)
    parks = nicosia_open_data.nearest("car_parks", (35.170634, 33.361241), 2, data)
    assert len(parks) == 2 and parks[0]["distance_m"] <= parks[1]["distance_m"] < 1000


def test_live_refresh_falls_back_to_the_snapshot(monkeypatch):
    monkeypatch.setenv("CITY_LIVE", "true")
    monkeypatch.setitem(nicosia_open_data._live_cache, "data", None)

    def boom(_snapshot):
        raise RuntimeError("no Wi-Fi")

    monkeypatch.setattr(nicosia_open_data, "_refresh", boom)
    data = nicosia_open_data.open_data()
    assert data["live"] is False and data["datasets"]["squares"]["items"]

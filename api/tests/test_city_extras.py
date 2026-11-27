"""More city data that moves money: weather risk (never in the forecast), parking pricing,
the household bus nudge and the weekly Economic pulse PDF."""

from datetime import date

import pytest

from app.assistant.intents import detect
from app.signals import city_extras


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_weather_risk_is_separate_from_the_forecast(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    w = client.get("/city/weather").json()
    assert w["in_forecast"] is False and w["days"]
    assert all(d["date"] >= "2026-11-27" for d in w["days"])
    # The real Met Dept snapshot has 2.8 mm on Monday 30 November
    mon = next(d for d in w["days"] if d["date"] == "2026-11-30")
    assert mon["rain_mm"] >= 2 and mon["impact_pct"] == -15 and mon["effect_cents"] < 0
    assert w["total_effect_cents"] == sum(d["effect_cents"] for d in w["days"])
    assert "30 November" in w["summary"] and "base forecast" in w["summary"]
    assert w["source"]["licence"] == "CC BY 4.0"
    assert client.get("/forecast").json()["summary"] == forecast
    el = client.get("/city/weather", params={"lang": "el"}).json()
    assert "Νοεμβρίου" in el["summary"]


def test_parking_pricing_follows_footfall_events_and_closures(client):
    connect(client)
    d = client.get("/city/parking-pricing").json()
    assert d["base_cents"] == 100 and d["areas"]
    cfg = city_extras.config()
    for a in d["areas"]:
        assert a["distance_m"] <= cfg["car_park_radius_m"] and len(a["weeks"]) == cfg["weeks"]
        for w in a["weeks"]:
            assert cfg["min_cents"] <= w["price_cents"] <= cfg["max_cents"]
            assert w["change_cents"] == w["price_cents"] - 100
    # The Christmas market lifts prices near Eleftheria Square in early December
    assert any(w["change_cents"] > 0 for a in d["areas"] for w in a["weeks"])
    assert set(d["sources"]) == {"car_parks", "events", "road_closures"}


def test_price_for_is_clamped():
    cfg = city_extras.config()
    assert city_extras.price_for(100, cfg) == 100
    assert city_extras.price_for(300, cfg) == cfg["max_cents"]
    assert city_extras.price_for(10, cfg) == cfg["min_cents"]


def test_mobility_nudge_from_the_households_own_spending(client):
    assert client.get("/city/mobility").status_code == 409
    connect(client)
    m = client.get("/city/mobility").json()
    assert m["fuel_month_cents"] > 0 and m["parking_month_cents"] >= 0
    assert m["net_month_cents"] == m["saved_month_cents"] - m["fares_month_cents"]
    assert m["stop_home"]["distance_m"] < 1500 and m["stop_work"]["distance_m"] < 1500
    assert m["bike_work"]["distance_m"] < 1000
    assert m["headline"]


def test_economic_pulse_pdf_is_anonymised_and_audited(client):
    connect(client)
    res = client.get("/city/pulse.pdf", params={"lang": "el"})
    assert res.status_code == 200 and res.headers["content-type"] == "application/pdf"
    assert (
        res.content.startswith(b"%PDF")
        and "nicosia-pulse-2026-11-27" in res.headers["content-disposition"]
    )
    from io import BytesIO

    from pypdf import PdfReader

    text = "".join(
        p.extract_text() for p in PdfReader(BytesIO(client.get("/city/pulse.pdf").content)).pages
    )
    assert "Economic pulse of Nicosia" in text and "Onasagorou" in text
    assert "Arsinois" not in text  # fewer than 5 businesses: never shown
    audit = client.get("/audit").json()
    entries = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    assert any(e["action"] == "city.pulse.export" for e in entries)


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("Will the weather hit my sales?", "en"),
        ("θα βρέξει;", "el"),
        ("Θα επηρεάσει ο καιρός τις πωλήσεις;", "el"),
    ],
)
def test_weather_intent(text, lang):
    assert detect(text, "business", date(2026, 11, 27), lang).name == "city_weather"


def test_weather_intent_leaves_rainy_day_fund_alone():
    assert detect("how is my rainy day fund", "business", date(2026, 11, 27)).name != "city_weather"


def test_assistant_weather(client):
    connect(client)
    d = client.post(
        "/assistant/chat",
        json={
            "messages": [{"role": "user", "content": "Will rain affect my sales?"}],
            "lang": "en",
            "workspace": "business",
        },
    ).json()
    assert "Rain" in d["reply"] and "base forecast" in d["reply"]

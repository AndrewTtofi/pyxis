"""Roadworks policy simulator: move a planned works item and compare; k-anonymity; the Bank of
Cyprus roadworks bridge offer (proposal only, audited, never touches the forecast)."""

import pytest


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_needs_a_bank_connection(client):
    assert client.get("/city/roadworks").status_code == 409


def test_as_planned_versus_moved(client):
    connect(client)
    d = client.get("/city/roadworks", params={"shift_weeks": 6}).json()
    p, m = d["planned"], d["moved"]
    assert d["selected"] == "roadworks-onasagorou-2027" and d["sample"]
    assert (p["start"], p["end"]) == ("2027-01-18", "2027-01-31")
    assert (m["start"], m["end"], m["shift_weeks"]) == ("2027-03-01", "2027-03-14", 6)
    # The January low season makes the planned dates the worst: moving them helps.
    assert m["below_buffer"] < p["below_buffer"]
    assert m["bridge_cents"] < p["bridge_cents"]
    assert p["sales_at_risk_cents"] > 0 and p["bridge_cents"] > 0
    assert p["below_buffer"] >= p["pushed_below"] > 0
    assert d["best"]["below_buffer"] <= m["below_buffer"]
    # Totals are the sum of the streets
    assert p["below_buffer"] == sum(s["planned"]["below_buffer"] for s in d["streets"])
    assert m["bridge_cents"] == sum(s["moved"]["bridge_cents"] for s in d["streets"])
    assert any(s["is_your_street"] for s in d["streets"])
    assert d["insight"].startswith("On 1–14 March")
    # Same street model as the Municipality view: Onasagorou is 28% squeezed in the works week
    ona = next(s for s in d["streets"] if s["id"] == "onasagorou")
    assert ona["planned"]["worst_pct"] == 28


def test_k_anonymity(client):
    connect(client)
    d = client.get("/city/roadworks").json()
    assert d["k_min"] == 5
    assert all(s["businesses"] >= 5 for s in d["streets"])
    assert "arsinois" not in {s["id"] for s in d["streets"]} and d["groups_hidden"] == 1
    assert d["planned"]["businesses"] == sum(s["businesses"] for s in d["streets"])


def test_shift_is_clamped_and_works_can_be_picked(client):
    connect(client)
    d = client.get("/city/roadworks", params={"shift_weeks": 40}).json()
    assert d["moved"]["shift_weeks"] == d["shift_max"] == 16
    assert d["shift_min"] == 0  # works can be postponed, not brought forward
    for w in d["works"]:
        other = client.get("/city/roadworks", params={"works_id": w["id"], "lang": "el"})
        assert other.status_code == 200 and other.json()["insight"]
    assert client.get("/city/roadworks", params={"works_id": "nope"}).status_code == 404
    assert client.get("/city/roadworks", params={"shift_weeks": 99}).status_code == 422


def test_real_car_parks_nearby(client):
    connect(client)
    d = client.get("/city/roadworks").json()
    assert len(d["car_parks"]) == 3
    assert all(c["distance_m"] < 1000 and c["url"] for c in d["car_parks"])
    assert d["car_parks_source"]["licence"] == "CC BY 4.0"


def test_shop_offer_and_bridge_requests_change_nothing(client):
    connect(client)
    client.post("/agents/run")
    forecast = client.get("/forecast").json()["summary"]
    proposals = client.get("/proposals").json()
    d = client.get("/city/roadworks").json()
    offer = d["shop_offer"]
    assert offer["product"] == "Bank of Cyprus roadworks bridge"
    assert offer["amount_cents"] >= offer["lost_sales_cents"] > 0 and offer["term_months"] == 6
    assert offer["amount_cents"] % 50_000 == 0
    # Ledra Street paving doesn't touch the shop's forecast: no shop offer
    assert (
        client.get("/city/roadworks", params={"works_id": "ledra-paving-2027"}).json()["shop_offer"]
        is None
    )

    shop = client.post("/city/roadworks/bridge", json={"works_id": "roadworks-onasagorou-2027"})
    assert shop.status_code == 200 and shop.json()["ref"].startswith("RWB-")
    assert shop.json()["amount_cents"] == offer["amount_cents"]
    street = client.post(
        "/city/roadworks/bridge",
        json={"works_id": "roadworks-onasagorou-2027", "audience": "street", "shift_weeks": 6},
    ).json()
    assert (
        street["businesses"]
        == client.get("/city/roadworks", params={"shift_weeks": 6}).json()["moved"]["below_buffer"]
    )
    assert (
        client.post("/city/roadworks/bridge", json={"works_id": "ledra-paving-2027"}).status_code
        == 409
    )
    assert len(client.get("/city/roadworks").json()["requests"]) == 2

    audit = client.get("/audit").json()
    entries = audit if isinstance(audit, list) else audit.get("entries", audit.get("items", []))
    actions = {e["action"] for e in entries}
    assert {"city.roadworks_bridge.request", "city.roadworks_bridge.propose"} <= actions
    assert client.get("/forecast").json()["summary"] == forecast
    assert client.get("/proposals").json() == proposals


@pytest.mark.parametrize("audience", ["bank", ""])
def test_bridge_validates(client, audience):
    connect(client)
    res = client.post(
        "/city/roadworks/bridge",
        json={"works_id": "roadworks-onasagorou-2027", "audience": audience},
    )
    assert res.status_code == 422


def test_real_road_closures_and_events(client, monkeypatch):
    monkeypatch.delenv("CITY_LIVE", raising=False)
    assert client.get("/city/live").status_code == 409
    connect(client)
    d = client.get("/city/roadworks").json()
    assert d["closures_total"] > 0 and d["closures_source"]["licence"] == "CC BY 4.0"
    assert all(c["distance_m"] <= 1500 for c in d["closures"])
    live = client.get("/city/live").json()
    assert live["live"] is False and live["events"]
    # Real Municipality events from today on, each multi-day event once
    assert all(e["end"] >= "2026-11-27" for e in live["events"])
    names = [(e["name"], e["venue"]) for e in live["events"]]
    assert len(names) == len(set(names))
    assert any("Πλατεία Ελευθερίας" in e["venue"] for e in live["events"])
    assert live["events_source"]["url"] == "https://www.nicosia.org.cy/el-GR/rss/events/"
    assert all(c["distance_m"] <= 1200 for c in live["closures_near_shop"])


def test_feed_parsers():
    from app.signals.nicosia_open_data import parse_events, parse_waze

    events = parse_events(
        "<rss><channel><item><title>Fest</title><link>https://x</link><description>"
        "&lt;p&gt;28/11/2026- 29/11/2026 (10:30) | Λεωφόρος 28ης Οκτωβρίου&lt;/p&gt;"
        "&lt;p&gt;Text&lt;/p&gt;"
        "</description></item></channel></rss>"
    )
    assert events == [
        {
            "name_el": "Fest",
            "start": "2026-11-28",
            "end": "2026-11-29",
            "time": "10:30",
            "venue_el": "Λεωφόρος 28ης Οκτωβρίου",
            "url": "https://x",
        }
    ]
    xml = (
        '<d xmlns:t="t" xmlns:c="c" xmlns:l="l"><t:trafficElement><c:comment><c:commentType>type'
        "</c:commentType><c:value>ROAD_CLOSED</c:value></c:comment><c:comment><c:commentType>street"
        "</c:commentType><c:value>Ledras</c:value></c:comment><l:latitude>35.17</l:latitude>"
        "<l:longitude>33.36</l:longitude></t:trafficElement><t:trafficElement><c:comment>"
        "<c:commentType>type</c:commentType><c:value>ROAD_CLOSED</c:value></c:comment>"
        "<l:latitude>34.7</l:latitude><l:longitude>33.0</l:longitude></t:trafficElement></d>"
    )
    rows = parse_waze(xml)
    assert len(rows) == 1 and rows[0]["street"] == "Ledras"  # the Limassol one is outside Nicosia

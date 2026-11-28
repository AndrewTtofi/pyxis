"""Smart Nicosia inside the business (stock and staffing tips, chart bands, Home line) and for a
resident (fees, parking, usual drive, weekend events, bus, local shops on Jinius)."""

from datetime import date

from app.models import AuditLog
from app.signals import city_life


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_stock_pct_rounds_to_five():
    assert city_life.stock_pct(0.18) == 20
    assert city_life.stock_pct(0.15) == 15
    assert city_life.stock_pct(0.072) == 5
    assert city_life.stock_pct(-0.072) == 5
    assert city_life.stock_pct(0.01) == 5


def test_weekend_is_this_saturday_and_sunday():
    assert city_life.weekend(date(2026, 11, 27)) == (date(2026, 11, 28), date(2026, 11, 29))
    assert city_life.weekend(date(2026, 11, 28)) == (date(2026, 11, 28), date(2026, 11, 29))
    assert city_life.weekend(date(2026, 11, 29)) == (date(2026, 11, 28), date(2026, 11, 29))


def test_prep_turns_city_events_into_stock_and_staff_tips(client):
    assert client.get("/city/prep").status_code == 409
    connect(client)
    forecast = client.get("/forecast").json()
    p = client.get("/city/prep").json()
    assert p["sample"] is True and p["signal_enabled"] is True
    # Same events and uplifts as the forecast
    by_id = {s["id"]: s["uplift"] for s in forecast["signals"]}
    assert {m["id"]: m["uplift"] for m in p["marks"]} == by_id
    works = next(m for m in p["marks"] if m["id"] == "roadworks-onasagorou-2027")
    assert works["direction"] == "down"
    # Christmas market first: +18% -> order 20% more, one Saturday shift
    assert p["headline_event_id"] == "xmas-market-2026"
    assert "20% more flour and butter" in p["headline"]
    assert "add one shift on Saturdays" in p["headline"]
    tips = {t["id"]: t for t in p["tips"]}
    assert tips["xmas-market-2026:stock"]["href"] == "/inventory#stock"
    assert tips["xmas-market-2026:staff"]["href"] == "/staff"
    assert "29–31 December" in tips["nye-2026:staff"]["text"]  # short event: those days
    assert "valentines-2027:staff" not in tips  # +9%: no extra shift
    assert "5% less" in tips["roadworks-onasagorou-2027:stock"]["text"]
    assert "before 7" in tips["roadworks-onasagorou-2027:delivery"]["text"]
    el = client.get("/city/prep", params={"lang": "el"}).json()
    assert "αλεύρι" in el["headline"] and "Σάββατα" in el["headline"]
    # Read only: the forecast is unchanged
    assert client.get("/forecast").json()["summary"] == forecast["summary"]


def test_resident_view(client):
    assert client.get("/city/resident").status_code == 409
    connect(client)
    r = client.get("/city/resident").json()
    assert r["sample"] is True
    kinds = [c["kind"] for c in r["cards"]]
    assert kinds[0] == "fees" and {"parking", "route", "events", "transport", "local"} <= set(kinds)
    fee = r["cards"][0]
    assert fee["action"] == "pay_fee" and fee["amount_cents"] == 18_500 and fee["partner"] == "boc"
    # Parking: from the household's own street parking, half price at the municipal car park
    pk = r["parking"]
    assert pk["month_cents"] > 0 and pk["car_park"] == "Tripoli Bastion"
    assert pk["saving_month_cents"] % 50 == 0 and pk["saving_month_cents"] > 0
    # Usual drive: real Waze closures nearby + the Onasagorou works (Jan) inside 90 days
    assert "Konstantinou Palaiologou Ave" in r["closures"]
    assert any(w["id"] == "roadworks-onasagorou-2027" for w in r["works"])
    # This weekend (28–29 Nov) from the Municipality's real events feed, free first, no duplicates
    assert (r["weekend_start"], r["weekend_end"]) == ("2026-11-28", "2026-11-29")
    ids = [e["id"] for e in r["weekend"]]
    assert len(ids) == len(set(ids)) and "22884" in ids and "22825" in ids
    assert r["weekend"][0]["free"] is True
    assert next(e for e in r["weekend"] if e["id"] == "22825")["price_cents"] == 800
    assert "free" in next(c for c in r["cards"] if c["kind"] == "events")["title"]
    el = client.get("/city/resident", params={"lang": "el"}).json()
    assert "Σαββατοκύριακο" in next(c for c in el["cards"] if c["kind"] == "events")["title"]
    assert el["parking"]["car_park"] == "Προμαχώνας Τρίπολης"


def test_local_order_is_audited_and_once(client):
    connect(client)
    card = next(c for c in client.get("/city/resident").json()["cards"] if c["kind"] == "local")
    shop_id = card["target_id"]
    assert client.post("/city/resident/local/nope/order").status_code == 404
    res = client.post(f"/city/resident/local/{shop_id}/order")
    assert res.status_code == 200
    shop = res.json()
    assert shop["ordered"] is True and shop["reference"].startswith("JM-")
    assert client.post(f"/city/resident/local/{shop_id}/order").status_code == 409
    after = client.get("/city/resident").json()
    assert next(s for s in after["shops"] if s["id"] == shop_id)["ordered"] is True
    # The card moves on to the next shop
    assert next(c for c in after["cards"] if c["kind"] == "local")["target_id"] != shop_id
    from app.db import SessionLocal

    with SessionLocal() as db:
        row = db.query(AuditLog).filter(AuditLog.action == "city.local.order").one()
        assert row.entity_id == shop_id and row.details["mock"] is True


def test_household_fee_from_the_resident_card_schedules_with_boc(client):
    connect(client)
    card = client.get("/city/resident").json()["cards"][0]
    res = client.post(f"/city/fees/{card['target_id']}/pay", json={"method": "boc"})
    assert res.status_code == 200 and res.json()["status"] == "scheduled"
    after = client.get("/city/resident").json()["cards"][0]
    assert after["kind"] == "fees" and after["action"] is None and "scheduled" in after["title"]

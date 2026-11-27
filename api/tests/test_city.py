"""Smart Nicosia: the city view matches the forecast's signal exactly, in both languages."""

import re
from datetime import date

from app.data import load_data
from app.routers.city import footfall_on, visible, week_buckets

GREEK = re.compile(r"[Ͱ-Ͽ]")


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def get(client, path):
    r = client.get(path)
    assert r.status_code == 200, r.text
    return r.json()


def test_needs_a_bank_connection(client):
    assert client.get("/city/overview").status_code == 409
    assert client.get("/city/municipality").status_code == 409


def test_overview_matches_the_forecast_signal(client):
    connect(client)
    fc = get(client, "/forecast")
    city = get(client, "/city/overview")

    signals = {s["id"]: s for s in fc["signals"]}
    modelled = [e for e in city["events"] if e["in_forecast"]]
    assert {e["id"] for e in modelled} == set(signals)
    for e in modelled:
        assert e["uplift"] == signals[e["id"]]["uplift"]
        assert e["footfall_index"] == signals[e["id"]]["footfall_index"]

    # The concept's headline: Christmas market week means +18% expected sales.
    xmas = next(e for e in modelled if e["id"] == "xmas-market-2026")
    assert xmas["uplift"] == 0.18 and xmas["effect_cents"] > 0
    roadworks = next(e for e in modelled if e["kind"] == "roadworks")
    assert roadworks["uplift"] < 0 and roadworks["effect_cents"] < 0

    # Expected sales are the forecast's own card + cash takings, cent for cent: everything that
    # comes in, minus the other inflows /forecast lists (it leaves the daily sales out).
    inflow = sum(p["inflow_cents"] for p in fc["points"])
    takings = inflow - sum(e["amount_cents"] for e in fc["events"] if e["amount_cents"] > 0)
    assert city["expected_sales_cents"] == takings
    assert sum(w["expected_sales_cents"] for w in city["weeks"]) == takings
    assert sum(w["effect_cents"] for w in city["weeks"]) == city["total_effect_cents"]
    assert city["total_effect_cents"] == city["expected_sales_cents"] - city["normal_sales_cents"]
    # Events don't overlap in the sample, so their effects add up to the total.
    assert sum(e["effect_cents"] for e in modelled) == city["total_effect_cents"]

    assert len(city["weeks"]) == 13
    peak = max(city["weeks"], key=lambda w: w["footfall_index"])
    assert peak["footfall_index"] == 130 and peak["start"] == "2026-12-04"
    assert city["shop"]["street"] == "Onasagorou Street"
    assert city["sample"] is True and "sample" in city["source_label"]

    # A notice with no measured effect is shown, but never given a number.
    notice = next(e for e in city["events"] if not e["in_forecast"])
    assert notice["kind"] == "parking" and notice["effect_cents"] is None

    # Viewing the city page never changes the forecast.
    assert get(client, "/forecast")["summary"] == fc["summary"]


def test_suggestions_name_the_partners(client):
    connect(client)
    city = get(client, "/city/overview")
    sug = city["suggestions"]
    assert {s["partner"] for s in sug} == {"boc", "jinius"}
    assert {s["href"] for s in sug} == {"/cashflow", "/offers", "/financing"}
    assert "+18%" in sug[0]["title"]
    xmas = next(e for e in city["events"] if e["id"] == "xmas-market-2026")
    assert f"€{round(xmas['effect_cents'] / 100):,}" in sug[0]["body"]


def test_greek(client):
    connect(client)
    en = get(client, "/city/overview?lang=en")
    el = get(client, "/city/overview?lang=el")
    assert el["shop"]["street"] == "Οδός Ονασαγόρου"
    assert el["total_effect_cents"] == en["total_effect_cents"]
    for e in el["events"]:
        assert GREEK.search(e["name"]) and GREEK.search(e["source"])
    for s in el["suggestions"]:
        assert GREEK.search(s["body"]) and GREEK.search(s["cta"])
    assert " €" in el["suggestions"][0]["body"]  # Greek money format: "3.242 €"

    m = get(client, "/city/municipality?lang=el")
    assert all(GREEK.search(i["text"]) for i in m["insights"])
    assert "Δήμος Λευκωσίας" in m["source_label"]
    assert client.get("/city/overview?lang=fr").status_code == 422


def test_municipality_view_is_aggregated_and_k_anonymous(client):
    connect(client)
    m = get(client, "/city/municipality")
    cohort = load_data("nicosia_city.json")["cohort"]
    small = {s["id"] for s in cohort["streets"] if s["businesses"] < cohort["k_min"]}
    assert small, "the sample needs a small group to prove it is hidden"

    assert m["k_min"] == 5
    assert m["groups_hidden"] == len(small)
    assert all(s["businesses"] >= 5 for s in m["streets"])
    assert not {s["id"] for s in m["streets"]} & small
    # Totals and event reach never include hidden groups (no working them out by subtraction).
    assert m["businesses"] == sum(s["businesses"] for s in m["streets"])
    shown = {s["id"]: s["businesses"] for s in m["streets"]}
    for ev in m["events"]:
        assert set(ev["street_ids"]) <= set(shown)
        assert ev["businesses"] == sum(shown[i] for i in ev["street_ids"])

    # Ranked worst first; Maria's street is in the cohort and flagged for her.
    worst = [s["worst_tight_pct"] for s in m["streets"]]
    assert worst == sorted(worst, reverse=True)
    yours = [s for s in m["streets"] if s["is_your_street"]]
    assert len(yours) == 1 and yours[0]["id"] == "onasagorou"

    # The roadworks push Onasagorou Street into "squeezed" in the works' weeks.
    week = next(w for w in yours[0]["weeks"] if w["start"] == "2027-01-22")
    assert week["level"] == "squeezed" and week["footfall_index"] < 100
    roadworks = next(e for e in m["events"] if e["direction"] == "down")
    assert "onasagorou" in roadworks["street_ids"]
    assert m["insights"][0]["id"] == f"move-{roadworks['id']}"

    # Only aggregates: no field names or identifies an individual business.
    text = str(m)
    assert "Maria" not in text and "IBAN" not in text and "CY17" not in text


def test_pure_helpers():
    assert visible([{"businesses": 4}, {"businesses": 5}], 5) == [{"businesses": 5}]
    weeks = week_buckets(date(2026, 11, 27))
    assert len(weeks) == 13 and weeks[-1] == (date(2027, 2, 19), date(2027, 2, 24))
    idx = [
        (date(2026, 12, 4), date(2026, 12, 24), 130),
        (date(2026, 12, 20), date(2026, 12, 21), 110),
    ]
    assert footfall_on(date(2026, 12, 1), idx) == 100
    assert round(footfall_on(date(2026, 12, 20), idx)) == 143

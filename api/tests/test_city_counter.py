"""Location in the growth plan: the optional "second counter" lever from city data. Off by
default, so the demo's growth numbers stay exactly the same."""


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def test_default_plan_is_unchanged(client):
    connect(client)
    d = client.get("/financing/growth").json()
    assert [lv["id"] for lv in d["levers"]] == ["oven", "marketplace", "suppliers"]
    s = d["summary"]
    assert s["net_year_cents"] == 2_044_758 and s["coverage"] == 13.0 and s["payback_months"] == 9
    assert d["loan"]["amount_cents"] == 650_000
    # The counter is offered, switched off
    assert [lv["id"] for lv in d["optional_levers"]] == ["counter"]
    assert d["optional_levers"][0]["included"] is False
    locs = d["counter_locations"]
    assert [loc["id"] for loc in locs][0] == "eleftheria-kiosk" and locs[0]["selected"]
    for loc in locs:
        assert loc["lat"] and loc["url"].startswith("https://www.nicosia.org.cy/")
        assert loc["sales_year_cents"] > loc["gain_year_cents"] > 0
    assert d["city_source"]["licence"] == "CC BY 4.0"


def test_switching_the_counter_on(client):
    connect(client)
    base = client.get("/financing/growth").json()
    d = client.get("/financing/growth", params={"include_counter": "true"}).json()
    counter = next(lv for lv in d["levers"] if lv["id"] == "counter")
    assert counter["included"] and d["optional_levers"] == []
    assert counter["month_cents"][0] == 0 and counter["gain_year_cents"] > 0
    assert "open data" in counter["detail"] and counter["detail_el"]
    # Fit-out on the same equipment loan as the oven
    assert d["loan"]["amount_cents"] == 650_000 + counter["investment_cents"]
    assert (
        d["summary"]["gain_year_cents"]
        == base["summary"]["gain_year_cents"] + counter["gain_year_cents"]
    )
    assert d["summary"]["payback_months"] == 9  # still the oven's own payback
    assert any(i["id"] == "counter" for i in d["win_win"]["business"])

    other = client.get(
        "/financing/growth",
        params={"include_counter": "true", "counter_location": "ochi-market-stall"},
    ).json()
    assert (
        next(lv for lv in other["levers"] if lv["id"] == "counter")["assumptions"]["location"]
        == "ochi-market-stall"
    )
    assert (
        client.get("/financing/growth", params={"counter_location": "nowhere"}).status_code == 422
    )


def test_counter_without_the_oven_gets_its_own_loan(client):
    connect(client)
    d = client.get(
        "/financing/growth", params={"include_counter": "true", "include_oven": "false"}
    ).json()
    counter = next(lv for lv in d["levers"] if lv["id"] == "counter")
    assert d["loan"]["amount_cents"] == counter["investment_cents"]
    assert d["summary"]["payback_months"] and d["summary"]["payback_months"] <= 48


def test_apply_with_the_counter(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    app_ = client.post(
        "/financing/growth/apply",
        json={"levers": ["counter", "oven"], "counter_location": "agios-antonios-stall"},
    ).json()
    assert app_["levers"] == ["oven", "counter"]
    assert app_["counter_location"] == "agios-antonios-stall"
    assert app_["loan_amount_cents"] > 650_000
    assert client.get("/forecast").json()["summary"] == forecast
    path = client.get("/financing/growth/path").json()
    assert path["levers"] == ["oven", "counter"]

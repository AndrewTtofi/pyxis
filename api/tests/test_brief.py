"""The weekly brief: deterministic, bilingual, and true to the forecast in every plan state."""

from datetime import date

from app.db import SessionLocal
from app.models import BusinessProfile
from tests.test_agents import connect


def sections(brief):
    return {s["id"]: s for s in brief["sections"]}


def approve_all_pending(client):
    for p in client.get("/proposals").json():
        if p["status"] == "proposed":
            assert client.post(f"/proposals/{p['id']}/approve").status_code == 200


def test_brief_needs_a_bank_connection(client):
    assert client.get("/brief").status_code == 409


def test_default_is_the_next_monday_brief(client):
    connect(client)
    b = client.get("/brief").json()
    # Demo today is Friday 27 Nov 2026, so the next brief is Monday 30 November's.
    assert b["today"] == "2026-11-27"
    assert b["week"]["offset"] == 1
    assert b["week"]["start"] == "2026-11-30" and b["week"]["end"] == "2026-12-06"
    assert b["week"]["send_date"] == "2026-11-30" and not b["week"]["sent"]
    assert [w["offset"] for w in b["weeks"]] == [0, 1, 2]
    assert b["weeks"][0]["sent"]  # this week's went out on Monday 23 November
    assert b["greeting"] == "Good morning Maria,"
    assert b["business_name"] == "Maria's Bakery"


def test_before_any_plan_the_brief_flags_the_february_gap(client):
    connect(client)
    forecast = client.get("/forecast").json()["summary"]
    b = client.get("/brief").json()
    h = b["headline"]
    assert h["status"] == "short"
    assert h["gap_cents"] == forecast["gap_cents"] > 0
    assert h["first_negative_date"].startswith("2027-02")
    assert h["pending_count"] == 0
    assert "February" in b["subject"] and "€4,607" in b["subject"]
    assert "€4,607 short" in b["intro"][0]
    assert "Open your plan" in b["intro"][1]

    s = sections(b)
    assert "decisions" not in s  # no proposals at all: the section is skipped
    assert list(s) == ["week", "late", "coming", "good"]
    week = s["week"]["items"]
    assert week[0]["text"].startswith("Card and cash sales")
    assert any(i["text"] == "Salaries" and i["amount_cents"] == -800_000 for i in week)
    assert all(
        b["week"]["start"] <= (i["date"] or b["week"]["start"]) <= "2026-12-06" for i in week
    )
    late = s["late"]["items"]
    assert [i["text"].split(",")[0] for i in late] == ["Ledra Avenue Hotel", "Plátanos Café"]
    assert all("Not chased yet" in i["detail"] for i in late)
    coming = s["coming"]["items"]
    vat = next(i for i in coming if i["text"].startswith("VAT"))
    assert vat["date"] == "2027-02-10" and vat["amount_cents"] < 0
    assert any(i["tone"] == "shortfall" for i in coming)  # red only for running short
    assert "Christmas market" in s["good"]["items"][0]["text"]


def test_pending_proposals_appear_as_decisions(client):
    connect(client)
    proposals = client.post("/agents/run").json()
    b = client.get("/brief").json()
    decisions = sections(b)["decisions"]
    assert len(decisions["items"]) == len(proposals) == b["headline"]["pending_count"]
    assert decisions["link"]["href"] == "/agents"
    chase = next(i for i in decisions["items"] if i["text"].startswith("Chase Ledra"))
    assert chase["amount_cents"] > 0 and chase["tone"] == "positive"
    assert f"{len(proposals)} decisions" in b["subject"]
    assert all("reminder is ready" in i["detail"] for i in sections(b)["late"]["items"])


def test_after_the_plan_the_gap_shrinks_and_financing_closes_it(client):
    connect(client)
    baseline_gap = client.get("/brief").json()["headline"]["gap_cents"]
    client.post("/agents/run")
    approve_all_pending(client)

    b = client.get("/brief").json()
    h = b["headline"]
    assert 0 < h["gap_cents"] < baseline_gap
    assert h["baseline_gap_cents"] == baseline_gap
    assert "already approved cut that gap" in b["intro"][1]
    s = sections(b)
    assert [i["text"] for i in s["decisions"]["items"]][0].startswith("Bank of Cyprus can cover")
    assert all("Reminder sent" in i["detail"] for i in s["late"]["items"])
    vat = next(i for i in s["coming"]["items"] if i["text"].startswith("VAT"))
    assert "set this aside" in vat["detail"]
    flour = next(i for i in s["coming"]["items"] if "bulk order" in i["text"])
    assert flour["date"] == "2027-02-17" and "Moved from 12 February" in flour["detail"]

    approve_all_pending(client)  # the financing offer
    b = client.get("/brief").json()
    assert b["headline"]["status"] == "covered" and b["headline"]["gap_cents"] == 0
    assert "covered" in b["subject"]
    assert "decisions" not in sections(b)
    assert "thanks to the plan you approved" in b["intro"][1]
    assert not any(i["tone"] == "shortfall" for s in b["sections"] for i in s["items"])


def test_week_selector(client):
    connect(client)
    this_week = client.get("/brief?week=0").json()
    assert this_week["week"]["start"] == "2026-11-23"
    assert "in the bank today" in this_week["intro"][0]
    # The current week only covers what is still ahead.
    assert all(
        i["date"] is None or i["date"] >= "2026-11-27" for i in sections(this_week)["week"]["items"]
    )
    later = client.get("/brief?week=2").json()
    assert later["week"]["start"] == "2026-12-07"
    assert (
        later["headline"]["balance_cents"]
        == client.get("/brief?week=1").json()["headline"]["week_end_balance_cents"]
    )
    assert client.get("/brief?week=3").status_code == 422


def test_greek_brief_reads_in_greek(client):
    connect(client)
    client.post("/agents/run")
    b = client.get("/brief?lang=el").json()
    assert b["lang"] == "el"
    assert b["greeting"] == "Καλημέρα Μαρία,"
    assert b["business_name"] == "Φούρνος της Μαρίας"
    assert "4.607 €" in b["intro"][0] and "Φεβρουαρίου" in b["intro"][0]
    titles = [s["title"] for s in b["sections"]]
    assert titles[0] == "Χρειάζεται η απόφασή σας"
    text = str(b)
    assert "€8" not in text and "February" not in text and " late" not in text
    assert all(
        i["amount"] is None or i["amount"].endswith(" €") for s in b["sections"] for i in s["items"]
    )


def test_plain_text_email(client):
    connect(client)
    res = client.get("/brief/email.txt?lang=en")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/plain")
    body = res.text
    assert body.startswith("Subject: Your week ahead")
    assert "Good morning Maria," in body and "Late payers" in body and "Have a good week," in body


def test_business_profile_drives_name_language_and_delivery(client):
    connect(client)
    with SessionLocal() as db:
        db.add(
            BusinessProfile(
                name="Eleni's Café",
                owner_name="Eleni Georgiou",
                email="eleni@example.cy",
                language="el",
                brief_enabled=True,
                brief_weekday=6,  # Sunday evening, for the week ahead
            )
        )
        db.commit()
    b = client.get("/brief").json()
    assert b["lang"] == "el"  # from the profile when the request doesn't say
    assert b["greeting"] == "Καλημέρα Eleni,"
    assert b["business_name"] == "Eleni's Café"
    assert b["week"]["send_date"] == str(date(2026, 11, 29))
    assert "Κυριακή" in b["delivery"]["summary"] and "eleni@example.cy" in b["delivery"]["summary"]
    en = client.get("/brief?lang=en").json()
    assert en["delivery"]["summary"].startswith("Arrives every Sunday at 07:00")

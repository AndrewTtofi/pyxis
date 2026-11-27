"""Bank of Cyprus statement import (/import): parsing, categories, recurring payments, personal
and business on imported data, delete and demo reset. Fixtures: docs/samples/."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.categorise import Item, categorise, detect
from app.db import SessionLocal
from app.importer.statement import StatementError, parse
from app.importer.values import detect_decimal, parse_amount, parse_date
from app.models import AuditLog, ImportedTransaction
from app.personal.imported import Line, build_imported, covered_months

SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"
HOUSEHOLD = "boc-household-el.csv"
CAFE = "boc-cafe-en.csv"
CARD = "boc-card.ofx"


def sample(name: str) -> bytes:
    return (SAMPLES / name).read_bytes()


def upload(client, path, name, workspace, data=None, **fields):
    return client.post(
        path,
        files={"file": (name, data if data is not None else sample(name), "text/csv")},
        data={"workspace": workspace, **fields},
    )


def commit(client, name, workspace, **fields):
    r = upload(client, "/import/commit", name, workspace, **fields)
    assert r.status_code == 200, r.text
    return r.json()


def connect_demo(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def audit_actions():
    with SessionLocal() as db:
        return [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]


def imported_rows(workspace=None):
    with SessionLocal() as db:
        stmt = select(func.count()).select_from(ImportedTransaction)
        if workspace:
            stmt = stmt.where(ImportedTransaction.workspace == workspace)
        return db.scalar(stmt)


# ---- Values -------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "decimal", "cents"),
    [
        ("1.234,56", "comma", 123456),
        ("-1.234,56", "comma", -123456),
        ("1,234.56", "point", 123456),
        ("(12.50)", "point", -1250),
        ("12,50-", "comma", -1250),
        ("€ 2.000,00", "comma", 200000),
        ("45,00 DR", "comma", -4500),
        ("45.00 CR", "point", 4500),
        ("0,005", "comma", 1),
        ("", "comma", None),
        ("abc", "point", None),
        ("=1+1", "point", None),  # never evaluated
    ],
)
def test_parse_amount(raw, decimal, cents):
    assert parse_amount(raw, decimal) == cents


def test_detect_decimal_and_dates():
    assert detect_decimal(["1.234,56", "12,30", ""]) == "comma"
    assert detect_decimal(["1,234.56", "12.30"]) == "point"
    assert parse_date("25/11/2026", "dd/mm/yyyy") == date(2026, 11, 25)
    assert parse_date("25.11.2026 14:03", "dd.mm.yyyy") == date(2026, 11, 25)
    assert parse_date("2026-11-25", "yyyy-mm-dd") == date(2026, 11, 25)
    assert parse_date("25/11/26", "dd/mm/yyyy") == date(2026, 11, 25)
    assert parse_date("13/25/2026", "dd/mm/yyyy") is None


# ---- Parsing -------------------------------------------------------------------------------
def test_greek_household_csv():
    p = parse(HOUSEHOLD, sample(HOUSEHOLD))
    assert (p.format, p.delimiter, p.decimal, p.date_format) == ("csv", ";", "comma", "dd/mm/yyyy")
    assert p.mapping["debit"] == "Χρέωση" and p.mapping["credit"] == "Πίστωση"
    assert p.mapping["balance"] == "Υπόλοιπο" and p.mapping["amount"] is None
    assert p.looks_like_boc and p.account_id == "357000012345"
    assert p.skipped == 0 and len(p.rows) > 200
    salary = next(r for r in p.rows if "ΜΙΣΘΟΔΟΣΙΑ" in r.description)
    assert salary.amount_cents == 215000
    assert all(r.amount_cents < 0 for r in p.rows if "NETFLIX" in r.description)


def test_greek_csv_in_windows_greek_encoding():
    data = sample(HOUSEHOLD).decode("utf-8-sig").encode("cp1253")
    p = parse(HOUSEHOLD, data)
    assert p.encoding == "cp1253" and p.mapping["date"] == "Ημερομηνία" and len(p.rows) > 200


def test_english_cafe_csv():
    p = parse(CAFE, sample(CAFE))
    assert (p.delimiter, p.decimal) == (",", "point")
    assert p.mapping["date"] == "Date" and p.rows[0].balance_cents is not None
    assert p.looks_like_boc


def test_signed_amount_tab_and_iso_dates():
    text = "Date\tDescription\tAmount\n2026-11-02\tALPHAMEGA\t-45.20\n2026-11-03\tREFUND\t10.00\n"
    p = parse("x.csv", text.encode())
    assert p.delimiter == "\t" and p.date_format == "yyyy-mm-dd"
    assert [r.amount_cents for r in p.rows] == [-4520, 1000]
    assert any(w.code == "not_boc" for w in p.warnings)  # a warning, never a failure


def test_ofx():
    p = parse(CARD, sample(CARD))
    assert p.format == "ofx" and p.account_kind == "card" and p.looks_like_boc
    assert p.ledger_balance_cents == -41235
    assert len(p.rows) > 20 and any(r.amount_cents > 0 for r in p.rows)


def test_mapping_override_and_errors():
    text = "Ημ/νία;Κείμενο;Ποσό\n01/11/2026;ΤΕΣΤ;-1,00\n"
    p = parse("x.csv", text.encode(), mapping={"description": "Κείμενο"})
    assert p.rows[0].description == "ΤΕΣΤ" and p.rows[0].amount_cents == -100
    with pytest.raises(StatementError) as e:
        parse("x.csv", b"just,some\ntext,here\n")
    assert e.value.status == 422
    with pytest.raises(StatementError) as e:
        parse("x.xlsx", b"PK\x03\x04")
    assert e.value.status == 415
    with pytest.raises(StatementError) as e:
        parse("x.csv", b"a" * (5 * 1024 * 1024 + 1))
    assert e.value.status == 413


# ---- Categories and recurring ---------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "amount", "personal", "business"),
    [
        ("ALPHAMEGA STROVOLOS", -4500, "groceries", "supplier"),
        ("ΑΗΚ ΛΟΓΑΡΙΑΣΜΟΣ ΡΕΥΜΑΤΟΣ", -9000, "bills", "utilities"),
        ("CYTA ΗΛΕΚΤΡΟΝΙΚΗ ΠΛΗΡΩΜΗ", -4200, "bills", "utilities"),
        ("WOLT CYPRUS", -2000, "eating_out", "supplier"),
        ("PETROLINA AGLANTZIA", -3000, "transport", "supplier"),
        ("NETFLIX.COM", -1599, "subscriptions", "supplier"),
        ("SAMPLE FITNESS CLUB", -4500, "subscriptions", "supplier"),
        ("ΠΑΓΙΑ ΕΝΤΟΛΗ ΕΝΟΙΚΙΟ", -78000, "housing", "rent"),
        ("ΜΙΣΘΟΔΟΣΙΑ ΕΤΑΙΡΕΙΑ", 215000, "income", "other_income"),
        ("SALARIES PAYROLL STAFF", -640000, "transfers", "payroll"),
        ("SOCIAL INSURANCE SERVICES", -165000, "bills", "social_insurance"),
        ("TAX DEPARTMENT VAT PAYMENT", -900000, "bills", "vat"),
        ("ΦΠΑ ΠΛΗΡΩΜΗ", -900000, "bills", "vat"),
        ("JCC PAYMENT SYSTEMS CARD SETTLEMENT", 40000, "income", "card_sales"),
        ("CASH DEPOSIT BRANCH", 70000, "income", "cash_deposit"),
        ("ΧΡΕΩΣΗ ΤΗΡΗΣΗΣ ΛΟΓΑΡΙΑΣΜΟΥ", -300, "fees", "fees"),
        ("ATM CASH WITHDRAWAL", -5000, "cash", "drawings"),
        ("CARD REPAYMENT THANK YOU", 35000, "transfers", "customer_receipt"),
        ("SOMETHING UNKNOWN", -1000, "other", "supplier"),
        ("TRANSFER FROM CUSTOMER", 50000, "transfers", "customer_receipt"),
    ],
)
def test_categorise(text, amount, personal, business):
    c = categorise(text, amount)
    assert (c.personal, c.business) == (personal, business)


def test_recurring_monthly_weekly_duplicate_and_price_rise():
    d0 = date(2026, 5, 3)
    items = []
    for i in range(6):
        month = date(2026, 5 + i, 3)
        items.append(Item(month, -1599, "Netflix", "subscriptions"))
        items.append(Item(month.replace(day=14), -999, "Netflix", "subscriptions"))
        spotify = -1099 if i < 4 else -1199
        items.append(Item(month.replace(day=15), spotify, "Spotify", "subscriptions"))
        items.append(Item(month.replace(day=25), 215000, "Salary", "income"))
    for w in range(20):
        items.append(Item(d0 + timedelta(days=7 * w), -4500, "Coffee Roasters", "groceries"))
    items.append(Item(date(2026, 6, 9), -2300, "Once Only", "shopping"))
    series = detect(items)
    by = {(s.merchant, s.amount_cents): s for s in series}
    assert by[("Netflix", -1599)].cadence == by[("Netflix", -999)].cadence == "monthly"
    assert by[("Coffee Roasters", -4500)].cadence == "weekly"
    assert by[("Salary", 215000)].day == 25
    spotify = next(s for s in series if s.merchant == "Spotify")
    assert spotify.previous_cents == -1099 and spotify.amount_cents == -1199
    assert not any(s.merchant == "Once Only" for s in series)


def test_covered_months():
    assert covered_months(date(2026, 5, 1), date(2026, 11, 25)) == ["2026-10", "2026-09", "2026-08"]
    assert covered_months(date(2026, 11, 3), date(2026, 11, 20)) == ["2026-11"]


def test_personal_scenario_from_lines():
    lines = [
        Line("cur", date(2026, 8 + i, 3), -1599, "NETFLIX", "Netflix", "subscriptions")
        for i in range(3)
    ] + [
        Line("cur", date(2026, 8 + i, 14), -999, "NETFLIX", "Netflix", "subscriptions")
        for i in range(3)
    ]
    ws = {"accounts": {"357": {"kind": "current", "name": "Current account", "balance_cents": 500}}}
    sc = build_imported(lines, ws, "Eleni Sample", today=date(2026, 11, 2))
    assert sc.person == {"name": "Eleni Sample", "first_name": "Eleni"}
    assert sc.accounts[0]["id"] == "cur" and sc.accounts[0]["base_cents"] == 500
    flags = {s.monthly_cents: s.flag for s in sc.subscriptions}
    assert flags == {1599: None, 999: "duplicate"}


# ---- API: preview, commit, personal ------------------------------------------------------------
def test_preview_does_not_store(client):
    r = upload(client, "/import/preview", HOUSEHOLD, "personal")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["preset"] == "boc_1bank" and body["looks_like_boc"] is True
    assert body["decimal"] == "comma" and len(body["rows"]) == 20
    assert body["account"]["balance_cents"] == 486128 and body["account"]["balance_from"] == "file"
    assert {"date", "description", "amount_cents", "category"} <= set(body["rows"][0])
    assert imported_rows() == 0
    assert client.get("/import/status").json()["personal"]["source"] == "demo"


def test_upload_limits(client):
    too_big = b"a" * (5 * 1024 * 1024 + 10)
    big = upload(client, "/import/preview", "big.csv", "personal", data=too_big)
    assert big.status_code == 413
    wrong = upload(client, "/import/preview", "statement.pdf", "personal", data=b"%PDF-1.7")
    assert wrong.status_code == 415
    assert wrong.json()["detail"]["el"]
    bad_ws = upload(client, "/import/preview", HOUSEHOLD, "family")
    assert bad_ws.status_code == 422


def test_personal_on_imported_data(client):
    # No bank connection needed: the upload is the connection.
    assert client.get("/personal/overview").status_code == 409
    out = commit(client, HOUSEHOLD, "personal")
    assert out["source"] == "import" and out["rows"] > 200
    st = client.get("/bank/status").json()
    assert st["connected"] is True and st["source"] == "import"
    assert client.get("/profile").json()["account_type"] == "personal"

    ov = client.get("/personal/overview").json()
    assert ov["source"] == "import" and ov["data_until"] == "2026-11-25"
    assert ov["as_of"] == date.today().isoformat()  # the real date, not DEMO_TODAY's story
    assert "Maria" not in str(ov) and ov["person"]["first_name"] == ""
    cur = next(a for a in ov["accounts"] if a["id"] == "cur")
    assert cur["balance_cents"] == 486128
    assert any(h["income_cents"] == 215000 for h in ov["history"])
    assert {c["key"] for c in ov["categories"]} >= {"groceries", "eating_out"}

    sv = client.get("/personal/savings").json()
    subs = {(s["merchant"], s["monthly_cents"]): s["flag"] for s in sv["subscriptions"]}
    assert subs[("Netflix", 999)] == "duplicate" and subs[("Netflix", 1599)] is None
    rises = [s["merchant"] for s in sv["subscriptions"] if s["flag"] == "price_rise"]
    assert "Spotify" in rises
    assert sv["goals"] == []  # no demo goal for a real person
    ids = {s["id"] for s in sv["suggestions"]}
    assert any(i.startswith("sub-dup-") for i in ids)
    assert any(i.startswith("sub-rise-") for i in ids)
    assert any(i.startswith("sub-check-") for i in ids)  # the gym: asks, never claims "unused"
    assert "move-idle-cash" in ids or "round-up" in ids
    assert "Maria" not in str(sv) and "Olympia" not in str(sv)

    dup = next(s for s in sv["suggestions"] if s["id"].startswith("sub-dup-"))
    assert client.post(f"/personal/suggestions/{dup['id']}/approve").status_code == 200
    after = client.get("/personal/savings").json()["subscriptions"]
    assert ("Netflix", 999) not in {(s["merchant"], s["monthly_cents"]) for s in after}

    up = ov["upcoming"]
    assert all(u["date"] > date.today().isoformat() for u in up)
    assert client.get("/personal/invest").status_code == 200
    assert client.get("/personal/transactions?limit=5").json()[0]["date"] == "2026-11-25"
    assert "import.committed" in audit_actions()


def test_owner_name_greets(client):
    commit(client, HOUSEHOLD, "personal")
    client.put(
        "/profile",
        json={"name": "My home", "owner_name": "Eleni Sample", "sector": "other", "city": "Nicosia",
              "account_type": "personal"},
    )  # fmt: skip
    assert client.get("/personal/overview").json()["person"]["first_name"] == "Eleni"


def test_second_account_and_reupload_do_not_duplicate(client):
    commit(client, HOUSEHOLD, "personal")
    n = imported_rows("personal")
    commit(client, HOUSEHOLD, "personal")
    assert imported_rows("personal") == n
    commit(client, CARD, "personal")
    assert imported_rows("personal") > n
    kinds = {a["kind"] for a in client.get("/personal/overview").json()["accounts"]}
    assert {"current", "card"} <= kinds


# ---- API: business ---------------------------------------------------------------------------
def test_business_on_imported_data(client):
    commit(client, CAFE, "business")
    status = client.get("/bank/status").json()
    assert status["connected"] and status["source"] == "import"
    assert client.get("/profile").json()["account_type"] == "business"

    fc = client.get("/forecast").json()
    s = fc["summary"]
    assert s["today"] == date.today().isoformat()
    assert s["opening_balance_cents"] == 2389485
    assert fc["signals"] == []  # no Smart Nicosia signal outside the demo
    cats = {e["category"] for e in fc["events"]}
    assert {"rent", "payroll"} <= cats and "receivable" not in cats and "bill" not in cats
    inflow = sum(p["inflow_cents"] for p in fc["points"])
    assert inflow > 0  # card sales forecast from the JCC settlements

    ledger = client.get("/ledger").json()
    assert ledger["invoices"] == [] if "invoices" in ledger else True
    run = client.post("/agents/run")
    assert run.status_code == 200, run.text
    kinds = {p["kind"] for p in client.get("/proposals").json()}
    assert not any(k.startswith(("collections", "payments")) for k in kinds)

    for path in (
        "/cashflow", "/reports", "/alerts", "/brief", "/bank/accounts", "/financing",
        "/agents/summary", "/agents/messages", "/assistant/suggestions",
    ):  # fmt: skip
        r = client.get(path)
        assert r.status_code == 200, (path, r.text)
        assert "Maria" not in r.text, path
    afford = client.post(
        "/afford/check",
        json={"label": "Oven", "amount_cents": 100_000, "start_date": date.today().isoformat()},
    )
    assert afford.status_code == 200, afford.text
    txs = client.get("/bank/transactions?limit=3").json()
    assert txs and txs[0]["type"] == "IMPORTED"
    ask = client.post(
        "/assistant/chat", json={"messages": [{"role": "user", "content": "Will I run short?"}]}
    )
    assert ask.status_code == 200, ask.text
    assert "Maria" not in ask.text and "bakery" not in ask.text.lower()


def test_business_import_keeps_demo_invoices_out(client):
    connect_demo(client)
    assert client.get("/forecast").json()["summary"]["at_risk_cents"] > 0  # demo invoices
    commit(client, CAFE, "business")
    s = client.get("/forecast").json()["summary"]
    assert s["at_risk_cents"] == 0 and s["opening_balance_cents"] == 2389485


# ---- Delete and reset ----------------------------------------------------------------------
def test_delete_returns_to_demo(client):
    commit(client, HOUSEHOLD, "personal")
    commit(client, CAFE, "business")
    assert client.get("/profile").json()["account_type"] == "both"
    r = client.delete("/import?workspace=personal")
    assert r.status_code == 200 and r.json()["personal"]["source"] == "demo"
    assert imported_rows("personal") == 0 and imported_rows("business") > 0
    assert client.get("/profile").json()["account_type"] == "business"
    client.delete("/import?workspace=business")
    assert imported_rows() == 0
    assert client.get("/bank/status").json()["connected"] is False
    assert client.get("/profile").json()["account_type"] == "both"
    assert client.get("/profile").json()["name"]  # demo defaults back
    assert audit_actions().count("import.deleted") == 2
    assert client.delete("/import?workspace=business").status_code == 200  # idempotent


def test_demo_reset_clears_imports(client):
    commit(client, HOUSEHOLD, "personal")
    commit(client, CAFE, "business")
    assert client.post("/demo/reset").status_code == 200
    assert imported_rows() == 0
    st = client.get("/import/status").json()
    assert st["business"]["source"] == st["personal"]["source"] == "demo"
    connect_demo(client)
    fc = client.get("/forecast").json()
    assert fc["summary"]["today"] == "2026-11-27" and fc["summary"]["first_negative_date"]
    ov = client.get("/personal/overview").json()
    assert ov["person"]["first_name"] == "Maria" and "source" not in ov

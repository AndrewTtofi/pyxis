"""All transactions (/transactions): filters, sort, paging, summary, change a category, rules,
reset, audit, CSV, and that the forecast never moves. See docs/transactions-api.md."""

from pathlib import Path

from sqlalchemy import select

from app.categorise import listing
from app.db import SessionLocal
from app.integrations.bank.base import Transaction
from app.models import AuditLog
from tests.test_personal import connect

SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"


def get(client, **params):
    r = client.get("/transactions", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def audit_actions():
    with SessionLocal() as db:
        return [(a.actor, a.action) for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]


def test_needs_a_connection(client):
    assert client.get("/transactions").status_code == 409


def test_list_pages_and_summary(client):
    connect(client)
    d = get(client, page_size=10)
    assert d["total"] > 300 and d["page_count"] == -(-d["total"] // 10)
    assert len(d["items"]) == 10 and d["page"] == 1
    dates = [i["date"] for i in d["items"]]
    assert dates == sorted(dates, reverse=True)
    assert {a["name"] for a in d["accounts"]} >= {"Business Current Account"}
    s = d["summary"]
    assert s["count"] == d["total"]
    assert s["net_cents"] == s["in_cents"] + s["out_cents"] and s["in_cents"] > 0 > s["out_cents"]
    # The real groups partition everything; "expenses" is money out without transfers.
    by_type = {t["key"]: t for t in s["by_type"]}
    assert sum(t["count"] for k, t in by_type.items() if k != "expenses") == d["total"]
    assert by_type["expenses"]["total_cents"] == s["expenses_cents"]
    assert by_type["payroll"]["count"] > 0 and by_type["suppliers"]["count"] > 0
    assert sum(c["total_cents"] for c in s["by_category"]) == s["net_cents"]
    assert [t["key"] for t in d["types"]][:2] == ["expenses", "money_in"]
    # Page 2 continues page 1 with no overlap.
    p2 = get(client, page_size=10, page=2)
    assert not {i["id"] for i in p2["items"]} & {i["id"] for i in d["items"]}


def test_filters(client):
    connect(client)
    payroll = get(client, type="payroll")
    assert payroll["total"] > 0 and {i["type"] for i in payroll["items"]} == {"payroll"}
    # by_type ignores the type filter, so every chip keeps its count.
    assert {t["key"] for t in payroll["summary"]["by_type"] if t["count"]} > {"payroll"}

    expenses = get(client, type="expenses", page_size=100)
    assert all(i["amount_cents"] < 0 and i["type"] != "transfers" for i in expenses["items"])

    money_in = get(client, direction="in", page_size=100)
    assert all(i["amount_cents"] > 0 for i in money_in["items"])

    dairy = get(client, q="troodos dairy")
    assert dairy["total"] > 0 and all("Troodos" in i["counterparty"] for i in dairy["items"])
    assert get(client, q="ΤΡΟΟΔΟΣ-nothing")["total"] == 0

    rent = get(client, category="rent")
    assert rent["total"] > 0 and {i["category"] for i in rent["items"]} == {"rent"}

    big = get(client, min_cents=100_000, max_cents=500_000, page_size=100)
    assert all(100_000 <= abs(i["amount_cents"]) <= 500_000 for i in big["items"])

    savings = get(client, account="357012345602")
    assert all(i["account_id"] == "357012345602" for i in savings["items"])

    window = get(client, **{"from": "2026-10-01", "to": "2026-10-31"}, page_size=100)
    assert window["total"] > 0
    assert all("2026-10-01" <= i["date"] <= "2026-10-31" for i in window["items"])

    assert client.get("/transactions", params={"type": "nope"}).status_code == 422
    assert client.get("/transactions", params={"category": "nope"}).status_code == 422
    bad_range = {"from": "2026-10-31", "to": "2026-10-01"}
    assert client.get("/transactions", params=bad_range).status_code == 422


def test_sort(client):
    connect(client)
    by_amount = get(client, sort="amount", order="desc", page_size=20)["items"]
    sizes = [abs(i["amount_cents"]) for i in by_amount]
    assert sizes == sorted(sizes, reverse=True)
    oldest = get(client, sort="date", order="asc", page_size=5)["items"]
    assert [i["date"] for i in oldest] == sorted(i["date"] for i in oldest)
    names = [
        i["counterparty"].lower() for i in get(client, sort="counterparty", order="asc")["items"]
    ]
    assert names == sorted(names)
    cats = [i["category_label"].lower() for i in get(client, sort="category", order="asc")["items"]]
    assert cats == sorted(cats)


def test_change_one_transaction_then_undo(client):
    connect(client)
    tx = get(client, q="troodos dairy", page_size=1)["items"][0]
    assert tx["category"] == "supplier" and tx["changed"] is None
    r = client.put(
        f"/transactions/{tx['id']}/category", json={"workspace": "business", "category": "other"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["item"]["category"] == "other" and body["item"]["changed"] == "transaction"
    assert body["item"]["auto_category"] == "supplier"
    assert body["previous"] == {"category": "supplier", "changed": None}
    # Only that one moved; the summary and the "changed" filter see it.
    dairy = get(client, q="troodos dairy", page_size=100)
    assert sum(1 for i in dairy["items"] if i["category"] == "other") == 1
    assert get(client, changed=True)["total"] == 1
    assert get(client)["summary"]["changed_count"] == 1
    # Undo: back to Pyxis's choice.
    back = client.delete(f"/transactions/{tx['id']}/category").json()
    assert back["item"]["category"] == "supplier" and back["item"]["changed"] is None
    assert get(client, changed=True)["total"] == 0
    assert ("user", "transactions.category.changed") in audit_actions()
    assert ("user", "transactions.category.reset") in audit_actions()


def test_always_for_counterparty_rule(client):
    connect(client)
    before = get(client, q="lemesos packaging", page_size=100)
    assert before["total"] > 1
    tx = before["items"][0]
    r = client.put(
        f"/transactions/{tx['id']}/category",
        json={"workspace": "business", "category": "card_payment", "always": True},
    )
    assert r.status_code == 200, r.text
    after = get(client, q="lemesos packaging", page_size=100)
    assert {i["category"] for i in after["items"]} == {"card_payment"}
    assert {i["changed"] for i in after["items"]} == {"counterparty"}
    assert {i["type"] for i in after["items"]} == {"cards"}
    rules = client.get("/transactions/rules").json()
    assert [(x["counterparty"], x["category"]) for x in rules] == [
        ("Lemesos Packaging Ltd", "card_payment")
    ]
    assert ("user", "transactions.rule.saved") in audit_actions()

    # Removing the rule puts them all back.
    assert client.delete(f"/transactions/rules/{rules[0]['id']}").status_code == 200
    again = get(client, q="lemesos packaging", page_size=100)
    assert {i["category"] for i in again["items"]} == {"supplier"}
    assert client.get("/transactions/rules").json() == []
    assert ("user", "transactions.rule.removed") in audit_actions()
    assert client.delete("/transactions/rules/999999").status_code == 404


def test_one_off_beats_rule_and_reset_drops_rule(client):
    connect(client)
    items = get(client, q="lemesos packaging", page_size=100)["items"]
    first, second = items[0], items[1]
    client.put(
        f"/transactions/{first['id']}/category",
        json={"category": "other", "always": True},
    )
    client.put(f"/transactions/{second['id']}/category", json={"category": "loan"})
    cats = {i["id"]: i for i in get(client, q="lemesos packaging", page_size=100)["items"]}
    assert (
        cats[second["id"]]["category"] == "loan" and cats[second["id"]]["changed"] == "transaction"
    )
    assert (
        cats[first["id"]]["category"] == "other" and cats[first["id"]]["changed"] == "counterparty"
    )
    # Reset on a rule-sorted row removes the rule (rule=true is the default).
    client.delete(f"/transactions/{first['id']}/category")
    cats = {i["id"]: i for i in get(client, q="lemesos packaging", page_size=100)["items"]}
    assert cats[first["id"]]["category"] == "supplier"
    assert cats[second["id"]]["category"] == "loan"


def test_change_validation(client):
    connect(client)
    tx = get(client, page_size=1)["items"][0]
    bad = client.put(f"/transactions/{tx['id']}/category", json={"category": "nope"})
    assert bad.status_code == 422
    missing = client.put("/transactions/nope/category", json={"category": "other"})
    assert missing.status_code == 404
    # A personal category is not a business one.
    wrong = client.put(f"/transactions/{tx['id']}/category", json={"category": "groceries"})
    assert wrong.status_code == 422


def test_recategorising_never_moves_the_forecast(client):
    connect(client)
    before = client.get("/forecast").json()["summary"]
    payroll = get(client, type="payroll", page_size=1)["items"][0]
    client.put(
        f"/transactions/{payroll['id']}/category", json={"category": "supplier", "always": True}
    )
    assert client.get("/forecast").json()["summary"] == before


def test_personal_workspace(client):
    connect(client)
    d = get(client, workspace="personal", page_size=5)
    assert d["total"] > 100 and d["accounts"] == []
    assert {t["key"] for t in d["types"]} >= {"expenses", "money_in", "everyday", "home"}
    groceries = get(client, workspace="personal", category="groceries", page_size=100)
    assert {i["type"] for i in groceries["items"]} == {"everyday"}
    # The same data as /personal/transactions.
    legacy = client.get("/personal/transactions", params={"limit": 5}).json()
    assert [i["id"] for i in d["items"]] == [t["id"] for t in legacy]

    tx = get(client, workspace="personal", q="alphamega", page_size=1)["items"][0]
    r = client.put(
        f"/transactions/{tx['id']}/category",
        json={"workspace": "personal", "category": "eating_out", "always": True},
    )
    assert r.status_code == 200, r.text
    alpha = get(client, workspace="personal", q="alphamega", page_size=100)
    assert {i["category"] for i in alpha["items"]} == {"eating_out"}
    # Business stays untouched, and the personal page keeps its own categories.
    assert client.get("/transactions/rules").json() == []
    assert len(client.get("/transactions/rules", params={"workspace": "personal"}).json()) == 1
    assert client.get("/personal/transactions", params={"limit": 1}).status_code == 200


def test_csv_export(client):
    connect(client)
    r = client.get("/transactions/export.csv", params={"type": "payroll"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.lstrip("﻿").strip().splitlines()
    assert lines[0].startswith("date,counterparty")
    assert len(lines) - 1 == get(client, type="payroll")["total"]


def test_imported_statement(client):
    r = client.post(
        "/import/commit",
        files={"file": ("boc-cafe-en.csv", (SAMPLES / "boc-cafe-en.csv").read_bytes(), "text/csv")},
        data={"workspace": "business"},
    )
    assert r.status_code == 200, r.text
    d = get(client, page_size=100)
    assert d["total"] > 0 and all(i["id"].count("imp-") == 1 for i in d["items"])
    assert any(t["count"] for t in d["summary"]["by_type"] if t["key"] == "payroll")


def test_business_category_refinements():
    def tx(desc, cents, kind=None, cat=None):
        return Transaction(
            transaction_id="1",
            account_id="a",
            amount_cents=cents,
            currency="EUR",
            description=desc,
            posting_date="2026-11-01",
            type=kind,
            category=cat,
        )

    assert listing.business_category(tx("Business loan instalment", -50_000)) == "loan"
    assert listing.business_category(tx("CYTA bill", -5_000)) == "utilities"
    assert listing.business_category(tx("POS purchase Lidl", -2_000)) == "card_payment"
    assert listing.business_category(tx("To savings", -2_000, "INTERNAL_TRANSFER")) == "transfer"
    assert listing.business_category(tx("Payroll", -100_000)) == "payroll"
    assert listing.business_category(tx("Anything", -100, cat="rent")) == "rent"

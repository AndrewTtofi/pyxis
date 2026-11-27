"""Reports PDF export: a real PDF, in English and Greek, logged in the audit trail."""

import io

import pytest
from pypdf import PdfReader

from app.reports_pdf.text import money


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def pdf_text(content: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages)


def test_needs_a_bank_connection(client):
    assert client.get("/reports/pdf").status_code == 409


@pytest.mark.parametrize("lang", ["en", "el"])
def test_pdf_downloads(client, lang):
    connect(client)
    r = client.get(f"/reports/pdf?lang={lang}")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"] == 'attachment; filename="pyxis-report-2026-11-27.pdf"'
    assert r.content.startswith(b"%PDF")
    assert len(r.content) > 5_000


def test_numbers_match_the_page(client):
    connect(client)
    key = client.get("/reports").json()["key"]
    text = pdf_text(client.get("/reports/pdf?lang=en").content)
    assert "Key figures" in text
    assert money(key["avg_sales_cents"], "en") in text
    assert money(key["balance_cents"], "en") in text
    assert "The next 90 days" in text


def test_greek_renders(client):
    connect(client)
    content = client.get("/reports/pdf?lang=el").content
    text = pdf_text(content)
    assert "Βασικά μεγέθη" in text
    assert "Οι επόμενες 90 ημέρες" in text
    assert "Σελίδα 1 από" in text
    assert b"DejaVuSans" in content  # the Unicode font is embedded
    key = client.get("/reports").json()["key"]
    assert money(key["avg_sales_cents"], "el") in text  # "8.897 €" style


def test_export_is_audited(client):
    connect(client)
    client.get("/reports/pdf?lang=el")
    entries = client.get("/audit").json()
    rows = [e for e in entries if e["action"] == "reports.export_pdf"]
    assert len(rows) == 1
    assert rows[0]["actor"] == "user"
    assert rows[0]["details"]["lang"] == "el"


def test_money_format():
    assert money(889_700, "en") == "€8,897"
    assert money(889_700, "el") == "8.897 €"
    assert money(-123_456, "en") == "−€1,235"
    assert money(50_000, "el", sign=True) == "+500 €"

"""B9: the lender pack PDF and its link from the growth application."""

import io

import pytest
from pypdf import PdfReader


def connect(client):
    client.post("/bank/connect")
    client.post("/bank/callback", json={"code": "x"})


def pdf_text(content: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages)


def test_lender_pack_downloads_with_its_sections(client):
    connect(client)
    for p in client.post("/agents/run").json():
        client.post(f"/proposals/{p['id']}/approve")
    r = client.get("/reports/pdf?kind=lender&lang=en")
    assert r.status_code == 200
    assert "pyxis-lender-pack-2026-11-27.pdf" in r.headers["content-disposition"]
    text = pdf_text(r.content)
    for heading in (
        "Lender pack",
        "The growth plan",
        "Existing Bank of Cyprus loans",
        "What Pyxis's plan already did",
        "How customers pay (Jinius invoices)",
        "Audit trail, last 90 days",
    ):
        assert heading in text
    assert "Strovolos Primary Canteen" in text and "Public body" in text
    assert "Chase Ledra Avenue Hotel" in text  # an approved action
    assert "first loan with the bank" in text  # demo: no existing loans
    # The report itself is still there, unchanged, before the lender pages
    plain = pdf_text(client.get("/reports/pdf?lang=en").content)
    assert "Lender pack" not in plain
    assert len(text) > len(plain)


def test_lender_pack_in_greek_and_audited(client):
    connect(client)
    r = client.get("/reports/pdf?kind=lender&lang=el")
    text = pdf_text(r.content)
    assert "Φάκελος για την τράπεζα" in text and "Δημόσιος φορέας" in text
    actions = [e["action"] for e in client.get("/audit").json()]
    assert "reports.export_lender_pack" in actions


@pytest.mark.parametrize("kind", ["nope"])
def test_unknown_kind(client, kind):
    connect(client)
    assert client.get(f"/reports/pdf?kind={kind}").status_code == 422


def test_growth_application_carries_the_lender_pack(client):
    connect(client)
    app_ = client.post("/financing/growth/apply", json={"levers": ["oven", "marketplace"]}).json()
    assert app_["lender_pack"] == "/reports/pdf?kind=lender"
    assert client.get("/financing/growth/application").json()["lender_pack"] == app_["lender_pack"]
    text = pdf_text(client.get(app_["lender_pack"]).content)
    assert app_["ref"] in text

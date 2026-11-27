"""Regression tests for the third security review (S7, docs/security.md): statement upload,
reports PDF, assistant amounts."""

import io

import pytest
from pypdf import PdfReader

from app.assistant import intents
from app.importer.statement import StatementError, parse
from app.importer.values import MAX_AMOUNT_CENTS, parse_amount
from app.main import MAX_BODY_BYTES
from app.reports_pdf.render import plain
from tests.test_import import commit, connect_demo, imported_rows, sample, upload

HEADER = "Date,Description,Amount,Balance\n"


def csv_bytes(*rows: str) -> bytes:
    return (HEADER + "".join(r + "\n" for r in rows)).encode()


# ---- S7.1: reports PDF markup injection ------------------------------------------------------
MARKUP_NAMES = [
    '<img src="/etc/hosts" width="9" height="9"/> METRO',
    "PAYMENT <REF 12 METRO",
    "A & B <b>METRO",
]


def pdf_text(content: bytes) -> str:
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(content)).pages)


def test_plain_escapes_paragraph_markup():
    assert plain('<img src="x"/> & <b>') == '&lt;img src="x"/&gt; &amp; &lt;b&gt;'
    assert plain("") == ""


def test_pdf_shows_imported_names_literally(client, monkeypatch):
    """Supplier names come from an uploaded statement: markup in them is text, never a tag
    (`<img src>` read local files or URLs; an unbalanced tag made the PDF a 500)."""
    import reportlab.lib.utils as rl_utils

    opened: list[str] = []
    real_open = rl_utils.open_for_read

    def spy(name, *a, **kw):
        opened.append(str(name))
        return real_open(name, *a, **kw)

    monkeypatch.setattr(rl_utils, "open_for_read", spy)
    extra = "".join(
        f'25/11/2026,"{n}",{100 + i}.00,,23000.00\n' for i, n in enumerate(MARKUP_NAMES)
    )
    commit(client, "boc-cafe-en.csv", "business", data=sample("boc-cafe-en.csv") + extra.encode())
    r = client.get("/reports/pdf?lang=en")
    assert r.status_code == 200, r.text
    text = pdf_text(r.content)
    assert "PAYMENT <REF 12 METRO" in text
    assert "A & B <b>METRO" in text
    assert not any("hosts" in o for o in opened)


# ---- S7.2: request body size checked before the upload is spooled ----------------------------
def test_oversized_body_is_rejected_from_the_header(client):
    r = client.post(
        "/import/preview",
        content=b"x",
        headers={"content-length": str(MAX_BODY_BYTES + 1), "content-type": "text/plain"},
    )
    assert r.status_code == 413
    assert r.json()["detail"]["en"].startswith("The file is larger")


def test_bad_content_length_is_rejected(client):
    r = client.post("/import/preview", content=b"x", headers={"content-length": "1e9"})
    assert r.status_code == 400


def test_normal_upload_still_works(client):
    r = upload(client, "/import/preview", "boc-cafe-en.csv", "business")
    assert r.status_code == 200, r.text


# ---- S7.3: amounts and malformed files --------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "decimal", "cents"),
    [
        ("25", "point", 2500),  # whole amounts used to raise IndexError (a 500 for the file)
        ("-25", "point", -2500),
        ("10.5", "point", 1050),
        ("1.000", "comma", 100000),
        ("1,000,000,000.00", "point", MAX_AMOUNT_CENTS),
        ("1,000,000,000.01", "point", None),  # above €1bn: not a small business's statement
        ("99999999999999999999", "point", None),  # past the database's bigint
        ("9" * 5000, "point", None),  # past Python's 4,300-digit int() limit
    ],
)
def test_parse_amount_bounds(raw, decimal, cents):
    assert parse_amount(raw, decimal) == cents


def test_whole_amounts_import(client):
    data = csv_bytes("01/11/2026,COFFEE,-25,1000", "02/11/2026,JCC CARD SETTLEMENT,40,1040")
    r = upload(client, "/import/preview", "s.csv", "business", data=data)
    assert r.status_code == 200, r.text
    assert [x["amount_cents"] for x in r.json()["rows"]] == [-2500, 4000]


def test_ofx_whole_amount():
    ofx = (
        "<OFX><BANKTRANLIST><STMTTRN><DTPOSTED>20261101<TRNAMT>-25<NAME>SHOP"
        "</STMTTRN></BANKTRANLIST></OFX>"
    )
    assert parse("a.ofx", ofx.encode()).rows[0].amount_cents == -2500


def test_huge_amounts_are_skipped_not_stored(client):
    connect_demo(client)
    data = csv_bytes(
        "01/11/2026,OK,-10.00,100.00",
        "02/11/2026,BIG," + "9" * 25 + ",100.00",
        "03/11/2026,HUGE," + "9" * 5000 + ",100.00",
    )
    r = upload(client, "/import/commit", "s.csv", "business", data=data)
    assert r.status_code == 200, r.text
    assert r.json()["rows"] == 1
    assert imported_rows("business") == 1


@pytest.mark.parametrize(
    "data",
    [
        csv_bytes('01/11/2026,"' + "a" * 200_000 + '",10.00,1.00'),  # field over csv's limit
        ("Date|Amount|" + "x" * 200_000 + "\n01/11/2026|1.00|x\n").encode(),  # sniffer
    ],
)
def test_malformed_csv_is_a_422_not_a_500(client, data):
    with pytest.raises(StatementError) as e:
        parse("a.csv", data)
    assert e.value.status == 422
    r = upload(client, "/import/preview", "s.csv", "business", data=data)
    assert r.status_code == 422
    assert "en" in r.json()["detail"]


# ---- S7.4: assistant amounts ------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    [
        "can i afford a €" + "9" * 25 + " oven",
        "can i afford a €20,000,000 oven",
        "what if i get a €" + "9" * 30 + " order",
        "² thousand",
    ],
)
def test_assistant_ignores_amounts_beyond_the_api_limits(text):
    assert intents.parse_amount(text) is None


def test_assistant_still_reads_normal_amounts():
    assert intents.parse_amount("can i afford a €3,000 oven") == 300_000
    assert intents.parse_amount("€10,000,000") == 1_000_000_000


@pytest.mark.parametrize("workspace", ["business", "personal"])
def test_assistant_huge_amount_is_not_a_500(client, workspace):
    connect_demo(client)
    for text in (
        "Can I afford a €" + "9" * 25 + " oven?",
        "What if I get a €" + "9" * 30 + " order?",
    ):
        r = client.post(
            "/assistant/chat",
            json={"messages": [{"role": "user", "content": text}], "workspace": workspace},
        )
        assert r.status_code == 200, r.text
        for a in r.json()["actions"]:
            body = a.get("body") or {}
            assert abs(body.get("amount_cents", 0)) <= 1_000_000_000

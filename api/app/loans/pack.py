"""The application pack (PDF, EN/EL) built from data already on the platform.

- Business: the application pages first (purpose, option, risk grade and factors, 12-month
  projection with the loan, consent), then the full business report and lender pack
  (`/reports/pdf?kind=lender`: profile, 90-day forecast, the approved plan, Jinius invoice
  history, audit trail).
- Personal: the application pages plus an identity summary (name only, no ID numbers) and the
  income and spending summary. Nothing else.
"""

from __future__ import annotations

import io
from datetime import date, datetime
from importlib import import_module
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.integrations.bank.base import BankClient
from app.integrations.jinius.base import JiniusClient
from app.models import PartnerItem
from app.reports_pdf.text import Lang, long_date, money

# The module, not the `render` function that app.reports_pdf re-exports under the same name.
R = import_module("app.reports_pdf.render")

W: dict[str, dict[str, str]] = {
    "en": {
        "title": "Loan application pack",
        "app": "Application to Bank of Cyprus · {ref}",
        "app_sub": "Prepared by Pyxis from the customer's own data, with their consent on {date}.",
        "purpose": "Purpose", "amount": "Amount", "merchant": "Seller", "product": "Product",
        "term": "Term", "monthly": "Monthly payment", "apr": "APR (indicative)",
        "interest": "Total interest", "months": "{n} months",
        "risk": "Cash-flow risk assessment", "grade": "Grade {g}",
        "factor": "Factor", "value": "Value", "status": "Status", "why": "Why",
        "good": "Good", "ok": "OK", "weak": "Weak", "bad": "Bad",
        "proj": "12-month projection with the loan",
        "proj_sub": "Free cash each month after the repayment (indicative, from the last full months).",
        "month": "Month", "free": "Free cash", "repay": "Repayment", "net": "Left", "cum": "Cumulative",
        "who": "Applicant", "name": "Name", "type": "Type", "business": "Business",
        "personal": "Personal", "sector": "Sector", "city": "City",
        "money": "Income and spending summary", "income": "Income a month",
        "essentials": "Essential costs a month", "commitments": "Existing repayments a month",
        "no_id": "Identity summary only: no ID numbers are shared.",
        "consent": "Customer consent", "shared": "Shared with Bank of Cyprus",
        "decision": "Bank decision", "dec_preapproved": "Pre-approved",
        "dec_conditional": "Approved with conditions", "dec_declined": "Declined",
        "expires": "Valid until", "conditions": "Conditions", "reason": "Reason",
        "aff": "Affordability", "cash": "Paying cash",
        "full": "The business report and lender pack follow.",
        "savings": "Savings history for this goal", "saved": "Saved so far",
        "target": "Deposit target", "so": "Standing order a month", "since": "Since",
        "price": "Price",
    },
    "el": {
        "title": "Φάκελος αίτησης δανείου",
        "app": "Αίτηση προς την Τράπεζα Κύπρου · {ref}",
        "app_sub": "Ετοιμάστηκε από την Pyxis με τα δεδομένα του πελάτη, με τη συγκατάθεσή του στις {date}.",
        "purpose": "Σκοπός", "amount": "Ποσό", "merchant": "Πωλητής", "product": "Προϊόν",
        "term": "Διάρκεια", "monthly": "Μηνιαία δόση", "apr": "ΣΕΠΕ (ενδεικτικά)",
        "interest": "Συνολικοί τόκοι", "months": "{n} μήνες",
        "risk": "Αξιολόγηση κινδύνου ταμειακών ροών", "grade": "Βαθμός {g}",
        "factor": "Παράγοντας", "value": "Τιμή", "status": "Κατάσταση", "why": "Γιατί",
        "good": "Καλό", "ok": "Εντάξει", "weak": "Αδύναμο", "bad": "Κακό",
        "proj": "Πρόβλεψη 12 μηνών με το δάνειο",
        "proj_sub": "Ελεύθερα μετρητά κάθε μήνα μετά τη δόση (ενδεικτικά, από τους τελευταίους πλήρεις μήνες).",
        "month": "Μήνας", "free": "Ελεύθερα", "repay": "Δόση", "net": "Μένουν", "cum": "Σωρευτικά",
        "who": "Αιτών", "name": "Όνομα", "type": "Τύπος", "business": "Επιχείρηση",
        "personal": "Ιδιώτης", "sector": "Κλάδος", "city": "Πόλη",
        "money": "Σύνοψη εισοδήματος και εξόδων", "income": "Εισόδημα τον μήνα",
        "essentials": "Βασικά έξοδα τον μήνα", "commitments": "Υφιστάμενες δόσεις τον μήνα",
        "no_id": "Μόνο σύνοψη ταυτότητας: δεν κοινοποιούνται αριθμοί ταυτότητας.",
        "consent": "Συγκατάθεση πελάτη", "shared": "Κοινοποιούνται στην Τράπεζα Κύπρου",
        "decision": "Απόφαση τράπεζας", "dec_preapproved": "Προεγκρίθηκε",
        "dec_conditional": "Εγκρίθηκε υπό όρους", "dec_declined": "Απορρίφθηκε",
        "expires": "Ισχύει έως", "conditions": "Όροι", "reason": "Αιτιολογία",
        "aff": "Οικονομική δυνατότητα", "cash": "Πληρωμή μετρητοίς",
        "full": "Ακολουθούν η αναφορά της επιχείρησης και ο φάκελος για την τράπεζα.",
        "savings": "Ιστορικό αποταμίευσης για τον στόχο", "saved": "Αποταμιεύσεις μέχρι τώρα",
        "target": "Στόχος προκαταβολής", "so": "Πάγια εντολή τον μήνα", "since": "Από",
        "price": "Τιμή",
    },
}  # fmt: skip


def _w(lang: Lang, key: str, **kw: object) -> str:
    return W[lang][key].format(**kw)


def _pct(apr: float, lang: Lang) -> str:
    s = f"{apr * 100:.1f}%"
    return s.replace(".", ",") if lang == "el" else s


def _l(lang: Lang, obj: dict, key: str) -> str:
    return str(obj.get(f"{key}_el" if lang == "el" else f"{key}_en", obj.get(key, "")))


def application_pages(item: PartnerItem, lang: Lang, s: dict, h: dict) -> list:
    section, table, tiles, plain, cw = (h["section"], h["table"], h["tiles"], h["plain"],
                                        h["content_w"])  # fmt: skip
    d = item.data
    opt, risk, cust = d["option"], d["risk"], d["customer"]
    consent_at = datetime.fromisoformat(d["consent"]["at"]).date()
    out: list = [Paragraph(_w(lang, "app", ref=item.ref), s["h2"]),
                 Paragraph(_w(lang, "app_sub", date=long_date(consent_at, lang)), s["muted"]),
                 Spacer(1, 3 * mm)]  # fmt: skip
    out.append(tiles([
        (_w(lang, "amount"), money(d["amount_cents"], lang), plain(d["purpose"])),
        (_w(lang, "monthly"), money(opt["monthly_cents"], lang),
         _w(lang, "months", n=opt["term_months"])),
        (_w(lang, "apr"), _pct(float(opt["apr"]), lang),
         f"{_w(lang, 'interest')}: {money(opt['total_interest_cents'], lang)}"),
        (_w(lang, "risk"), _w(lang, "grade", g=risk["grade"]), plain(_l(lang, risk, "headline"))),
    ], s))  # fmt: skip

    # Applicant
    out += section(_w(lang, "who"), _w(lang, "no_id") if cust["type"] == "personal" else None, s)
    rows = [[_w(lang, "who"), ""], [_w(lang, "name"), plain(cust.get("name", ""))],
            [_w(lang, "type"), _w(lang, cust["type"])]]  # fmt: skip
    if cust["type"] == "business":
        rows += [[_w(lang, "sector"), plain(cust.get("sector", ""))],
                 [_w(lang, "city"), plain(cust.get("city", ""))]]  # fmt: skip
    rows += [[_w(lang, "purpose"), plain(d["purpose"])],
             [_w(lang, "product"), plain(_l(lang, opt, "product"))]]  # fmt: skip
    if d.get("merchant"):
        rows.append([_w(lang, "merchant"), plain(d["merchant"])])
    out.append(table(rows, [cw * 0.3, cw * 0.7], right_from=2))

    if cust["type"] == "personal":
        out += section(_w(lang, "money"), None, s)
        out.append(table([
            [_w(lang, "money"), ""],
            [_w(lang, "income"), money(cust.get("income_monthly_cents", 0), lang)],
            [_w(lang, "essentials"), money(cust.get("essentials_monthly_cents", 0), lang)],
            [_w(lang, "commitments"), money(cust.get("existing_monthly_cents", 0), lang)],
        ], [cw * 0.6, cw * 0.4]))  # fmt: skip

    sv = d.get("savings") or {}
    if sv:
        out += section(_w(lang, "savings"), plain(sv.get("goal", "")), s)
        rows = [[_w(lang, "savings"), ""]]
        if sv.get("price_cents"):
            rows.append([_w(lang, "price"), money(sv["price_cents"], lang)])
        rows += [[_w(lang, "target"), money(sv.get("target_cents") or 0, lang)],
                 [_w(lang, "saved"), money(sv.get("saved_cents") or 0, lang)]]  # fmt: skip
        if sv.get("standing_order_monthly_cents"):
            rows += [[_w(lang, "so"), money(sv["standing_order_monthly_cents"], lang)],
                     [_w(lang, "since"), str(sv.get("standing_order_since") or "")]]  # fmt: skip
        out.append(table(rows, [cw * 0.6, cw * 0.4]))

    # Affordability and risk
    aff = d["affordability"]
    out += section(_w(lang, "aff"), None, s)
    out.append(Paragraph(f"<b>{plain(_l(lang, aff, 'headline'))}</b> "
                         f"{plain(_l(lang, aff, 'detail'))}", s["body"]))  # fmt: skip
    out += section(_w(lang, "risk"), plain(_l(lang, risk, "headline")), s)
    rows = [[_w(lang, "factor"), _w(lang, "value"), _w(lang, "status"), _w(lang, "why")]]
    for f in risk["factors"]:
        rows.append([Paragraph(plain(_l(lang, f, "label")), s["cell"]),
                     Paragraph(plain(_l(lang, f, "value")), s["cell"]),
                     Paragraph(_w(lang, f["status"]), s["cell"]),
                     Paragraph(plain(_l(lang, f, "reason")), s["cell"])])  # fmt: skip
    out.append(table(rows, [cw * 0.21, cw * 0.18, cw * 0.11, cw * 0.5], right_from=4))

    # Projection
    months = d.get("projection", {}).get("months", [])
    if months:
        out += section(_w(lang, "proj"), _w(lang, "proj_sub"), s)
        rows = [[_w(lang, "month"), _w(lang, "free"), _w(lang, "repay"), _w(lang, "net"),
                 _w(lang, "cum")]]  # fmt: skip
        for m in months:
            rows.append([m["month"], money(m["free_cents"], lang),
                         money(-m["repayment_cents"], lang),
                         money(m["net_cents"], lang, sign=True),
                         money(m["cumulative_cents"], lang, sign=True)])  # fmt: skip
        out.append(table(rows, [cw * 0.2] * 5))

    # Consent and decision
    out += section(_w(lang, "consent"), long_date(consent_at, lang), s)
    shared = d["consent"]["shared_el" if lang == "el" else "shared"]
    out.append(table([[_w(lang, "shared")], *[[Paragraph(plain(x), s["cell"])] for x in shared]],
                     [cw], right_from=2))  # fmt: skip
    dec = item.decision or {}
    if dec.get("decision"):
        out += section(_w(lang, "decision"), None, s)
        rows = [[_w(lang, "decision"), _w(lang, f"dec_{dec['decision']}")]]
        if dec.get("amount_cents"):
            rows += [[_w(lang, "amount"), money(dec["amount_cents"], lang)],
                     [_w(lang, "term"), _w(lang, "months", n=dec["term_months"])],
                     [_w(lang, "apr"), _pct(float(dec["apr"]), lang)],
                     [_w(lang, "expires"), long_date(date.fromisoformat(dec["expires_at"]), lang)]]  # fmt: skip
        conds = dec.get("conditions_el" if lang == "el" else "conditions") or []
        if conds:
            rows.append([_w(lang, "conditions"), Paragraph(plain("; ".join(conds)), s["cell"])])
        rows.append([_w(lang, "reason"),
                     Paragraph(plain(dec.get("reason_el" if lang == "el" else "reason", "")),
                               s["cell"])])  # fmt: skip
        out.append(table(rows, [cw * 0.3, cw * 0.7], right_from=2))
    if cust["type"] == "business":
        out += [Spacer(1, 4 * mm), Paragraph(_w(lang, "full"), s["muted"])]
    return out


def _personal_pdf(item: PartnerItem, lang: Lang) -> bytes:
    R._register_fonts()
    s = R._styles()
    st = get_settings()
    meta = R.Meta(lang, item.data["customer"].get("name", ""), "", item.ref,
                  long_date(st.today("personal"), lang), st.demo_story, _w(lang, "title"))  # fmt: skip
    buf = io.BytesIO()
    bottom = 17 * mm
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=R.MARGIN, rightMargin=R.MARGIN,
                          topMargin=R.HEADER_H, bottomMargin=bottom,
                          title=f"Pyxis · {_w(lang, 'title')} · {item.ref}", author="Pyxis",
                          lang=lang)  # fmt: skip
    first = Frame(R.MARGIN, bottom, R.CONTENT_W, R.PAGE_H - R.HEADER_H - bottom, id="first")
    rest = Frame(R.MARGIN, bottom, R.CONTENT_W, R.PAGE_H - R.TOP_LATER - bottom, id="rest")
    doc.addPageTemplates([PageTemplate(id="first", frames=[first], autoNextPageTemplate="rest"),
                          PageTemplate(id="rest", frames=[rest])])  # fmt: skip

    class _Canvas(R._NumberedCanvas):
        pass

    _Canvas.meta = meta
    doc.build(application_pages(item, lang, s, R.building_blocks()), canvasmaker=_Canvas)
    return buf.getvalue()


async def build_pdf(
    db: Session, bank: BankClient, jinius: JiniusClient, item: PartnerItem, lang: Lang
) -> bytes:
    if item.workspace == "personal":
        return _personal_pdf(item, lang)
    from app import lender_pack
    from app.routers.bank import active_connection
    from app.routers.profile import _current, _out
    from app.routers.reports import _report

    inputs, forecast, report = await _report(db, bank, jinius)
    pack = await lender_pack.build(db, bank, active_connection(db).subscription_id, inputs)
    profile = _out(_current(db))
    name = (profile.name_el if lang == "el" and profile.name_el else profile.name) or ""
    st = get_settings()

    def prelude(s: dict[str, ParagraphStyle], h: dict[str, Any]) -> list:
        return application_pages(item, lang, s, h)

    return R.render(report, forecast, lang=lang, business=name,
                    account=inputs.account.iban or inputs.account.name or "",
                    generated=st.today(), demo=st.demo_story, lender=pack, prelude=prelude,
                    title=_w(lang, "title"))  # fmt: skip

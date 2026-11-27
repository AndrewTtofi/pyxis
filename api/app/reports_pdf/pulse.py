# ruff: noqa: E501  (bilingual prose templates)
"""The "Economic pulse of Nicosia": a weekly, anonymised PDF for the Municipality (N4).

Built from the same aggregates as the Municipality view (k-anonymity: street groups with fewer
than 5 businesses are never shown or counted), the roadworks simulator and the parking pricing
recommendations. Reuses the business report's fonts, colours and table helpers; it does not
change the business report.
"""

from __future__ import annotations

import io
from datetime import date

from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer

from app.reports_pdf.render import (
    BOLD,
    CONTENT_W,
    COPPER,
    FONT,
    INK,
    MARGIN,
    MUTED,
    PAGE_H,
    PAGE_W,
    _register_fonts,
    _section,
    _styles,
    _table,
    _tiles,
    draw_mark,
    plain,
)
from app.reports_pdf.text import long_date, money, short_date

T = {
    "en": {
        "title": "Economic pulse of Nicosia",
        "sub": "Weekly, anonymised cash health of Pyxis businesses in the old town",
        "week": "Week of {d}",
        "tiles": (
            "Businesses (opted in)",
            "Streets shown",
            "Groups hidden (k < {k})",
            "Street-weeks squeezed, next 4 weeks",
        ),
        "streets": "Cash pressure by street",
        "streets_sub": "Share of businesses expected below their cash buffer. Streets with fewer than {k} businesses are left out of every figure.",
        "cols": ("Street", "Businesses", "This week", "Worst in 4 weeks", "Week of"),
        "events": "City events and works: how many businesses they touch",
        "ecols": ("Event", "Dates", "Streets", "Businesses", "Effect"),
        "up": "lifts footfall",
        "down": "cuts footfall",
        "insights": "What the Municipality could do",
        "works": "Roadworks: as planned versus the least harmful dates",
        "wcols": ("Works", "Planned", "Below buffer", "Best dates", "Below buffer", "Bridge saved"),
        "parking": "Parking pricing recommendations (this week)",
        "pcols": ("Car park", "Street", "Demand", "Price an hour", "Why"),
        "base": "Base tariff {b} an hour (sample setting).",
        "sources": "Sources",
        "src": "Cohort, footfall indexes and works programme: sample data for the demo. Real open data: Nicosia Municipality car parks, squares and events (data.gov.cy / nicosia.org.cy, CC BY 4.0), Waze road closures (traffic4cyprus.org.cy, CC BY 4.0). No name, IBAN or figure of a single business appears in this report.",
        "footer": "Pyxis · Economic pulse of Nicosia · anonymised (k ≥ {k})",
    },
    "el": {
        "title": "Οικονομικός παλμός της Λευκωσίας",
        "sub": "Εβδομαδιαία, ανώνυμη εικόνα της ταμειακής υγείας των επιχειρήσεων της Pyxis στην παλιά πόλη",
        "week": "Εβδομάδα από {d}",
        "tiles": (
            "Επιχειρήσεις (με συναίνεση)",
            "Δρόμοι",
            "Κρυμμένες ομάδες (k < {k})",
            "Εβδομάδες πίεσης ανά δρόμο, επόμενες 4",
        ),
        "streets": "Ταμειακή πίεση ανά δρόμο",
        "streets_sub": "Ποσοστό επιχειρήσεων κάτω από το ταμειακό τους απόθεμα. Δρόμοι με λιγότερες από {k} επιχειρήσεις μένουν εκτός από όλους τους αριθμούς.",
        "cols": (
            "Δρόμος",
            "Επιχειρήσεις",
            "Αυτή την εβδομάδα",
            "Χειρότερη σε 4 εβδομάδες",
            "Εβδομάδα",
        ),
        "events": "Εκδηλώσεις και έργα: πόσες επιχειρήσεις αγγίζουν",
        "ecols": ("Εκδήλωση", "Ημερομηνίες", "Δρόμοι", "Επιχειρήσεις", "Επίδραση"),
        "up": "αυξάνει την κίνηση",
        "down": "μειώνει την κίνηση",
        "insights": "Τι θα μπορούσε να κάνει ο Δήμος",
        "works": "Οδικά έργα: όπως προγραμματίστηκαν και με τις λιγότερο επιβαρυντικές ημερομηνίες",
        "wcols": (
            "Έργα",
            "Αρχικά",
            "Κάτω από απόθεμα",
            "Καλύτερες ημ/νίες",
            "Κάτω από απόθεμα",
            "Λιγότερη γέφυρα",
        ),
        "parking": "Προτάσεις τιμολόγησης στάθμευσης (αυτή την εβδομάδα)",
        "pcols": ("Χώρος στάθμευσης", "Δρόμος", "Ζήτηση", "Τιμή την ώρα", "Γιατί"),
        "base": "Βασική χρέωση {b} την ώρα (δειγματική ρύθμιση).",
        "sources": "Πηγές",
        "src": "Επιχειρήσεις, δείκτες κίνησης και πρόγραμμα έργων: δείγμα για την επίδειξη. Πραγματικά ανοικτά δεδομένα: χώροι στάθμευσης, πλατείες και εκδηλώσεις του Δήμου Λευκωσίας (data.gov.cy / nicosia.org.cy, CC BY 4.0), κλειστοί δρόμοι από το Waze (traffic4cyprus.org.cy, CC BY 4.0). Η αναφορά δεν περιέχει όνομα, IBAN ή αριθμό καμίας μεμονωμένης επιχείρησης.",
        "footer": "Pyxis · Οικονομικός παλμός της Λευκωσίας · ανώνυμα (k ≥ {k})",
    },
}


def render_pulse(muni, works: list, parking, lang: str, generated: date) -> bytes:
    """`muni`: MunicipalityOut; `works`: RoadworksOut per works item; `parking`: ParkingOut."""
    _register_fonts()
    s = _styles()
    tx = T["el" if lang == "el" else "en"]
    k = muni.k_min
    buf = io.BytesIO()

    def on_page(c, doc):
        c.saveState()
        top = PAGE_H - MARGIN
        draw_mark(c, MARGIN, top - 11 * 2.8346, 11 * 2.8346)
        c.setFillColor(INK)
        c.setFont(BOLD, 15)
        c.drawString(MARGIN + 38, top - 22, tx["title"])
        c.setFont(FONT, 8)
        c.setFillColor(MUTED)
        c.drawString(MARGIN + 38, top - 34, tx["sub"])
        c.drawRightString(
            PAGE_W - MARGIN, top - 22, tx["week"].format(d=long_date(muni.today, lang))
        )
        c.setStrokeColor(COPPER)
        c.setLineWidth(1.2)
        c.line(MARGIN, top - 44, PAGE_W - MARGIN, top - 44)
        c.setFont(FONT, 7)
        c.drawString(MARGIN, 10 * 2.8346, tx["footer"].format(k=k))
        c.drawRightString(PAGE_W - MARGIN, 10 * 2.8346, f"{doc.page}")
        c.restoreState()

    doc = BaseDocTemplate(buf, pagesize=(PAGE_W, PAGE_H), leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=MARGIN + 52, bottomMargin=MARGIN + 6, title=tx["title"], author="Pyxis")  # fmt: skip
    frame = Frame(MARGIN, MARGIN + 6, CONTENT_W, PAGE_H - 2 * MARGIN - 58, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])

    four = muni.week_starts[:4]
    squeezed = sum(
        1 for st in muni.streets for w in st.weeks if w.start in four and w.level == "squeezed"
    )
    story: list = [
        _tiles(
            [
                (tx["tiles"][0], str(muni.businesses), ""),
                (tx["tiles"][1], str(muni.streets_shown), ""),
                (tx["tiles"][2].format(k=k), str(muni.groups_hidden), ""),
                (tx["tiles"][3], str(squeezed), ""),
            ],
            s,
        )
    ]

    story += _section(tx["streets"], tx["streets_sub"].format(k=k), s)
    rows: list[list] = [list(tx["cols"])]
    for st in muni.streets:
        nxt = [w for w in st.weeks if w.start in four]
        worst = max(nxt, key=lambda w: w.tight_pct)
        rows.append(
            [
                Paragraph(plain(st.name), s["cell"]),
                str(st.businesses),
                f"{st.weeks[0].tight_pct}%",
                f"{worst.tight_pct}%",
                short_date(worst.start, lang),
            ]
        )
    story.append(_table(rows, [CONTENT_W * f for f in (0.34, 0.14, 0.16, 0.2, 0.16)]))

    story += _section(tx["events"], None, s)
    rows = [list(tx["ecols"])]
    for e in muni.events:
        rows.append(
            [
                Paragraph(plain(e.name), s["cell"]),
                f"{short_date(e.start, lang)} – {short_date(e.end, lang)}",
                str(e.streets),
                str(e.businesses),
                tx["up"] if e.direction == "up" else tx["down"],
            ]
        )
    story.append(_table(rows, [CONTENT_W * f for f in (0.36, 0.22, 0.1, 0.14, 0.18)], right_from=2))

    story += _section(tx["insights"], None, s)
    for i in muni.insights:
        story += [Paragraph("• " + plain(i.text), s["body"]), Spacer(1, 2)]

    story += _section(tx["works"], None, s)
    rows = [list(tx["wcols"])]
    for w in works:
        name = next((x.name for x in w.works if x.id == w.selected), w.selected)
        rows.append([
            Paragraph(plain(name), s["cell"]),
            f"{short_date(w.planned.start, lang)} – {short_date(w.planned.end, lang)}",
            str(w.planned.below_buffer),
            f"{short_date(w.best.start, lang)} – {short_date(w.best.end, lang)}",
            str(w.best.below_buffer),
            money(w.planned.bridge_cents - w.best.bridge_cents, lang),
        ])  # fmt: skip
    story.append(
        _table(rows, [CONTENT_W * f for f in (0.28, 0.16, 0.12, 0.16, 0.12, 0.16)], right_from=2)
    )

    story += _section(tx["parking"], tx["base"].format(b=price(parking.base_cents, lang)), s)
    rows = [list(tx["pcols"])]
    for a in parking.areas[:8]:
        w = a.weeks[0]
        rows.append(
            [
                Paragraph(plain(a.car_park), s["cell"]),
                Paragraph(plain(a.street), s["cell"]),
                str(w.demand_index),
                price(w.price_cents, lang),
                Paragraph(plain(", ".join(w.reasons) or "–"), s["cell"]),
            ]
        )
    story.append(_table(rows, [CONTENT_W * f for f in (0.26, 0.2, 0.1, 0.12, 0.32)], right_from=2,
                        extra=[("ALIGN", (4, 0), (4, -1), "LEFT")]))  # fmt: skip

    story += _section(tx["sources"], None, s)
    story.append(Paragraph(tx["src"], s["muted"]))
    doc.build(story)
    return buf.getvalue()


def price(cents: int, lang: str) -> str:
    """Euros and cents: €1.20 / 1,20 €."""
    body = f"{cents / 100:.2f}"
    return f"{body.replace('.', ',')} €" if lang == "el" else f"€{body}"

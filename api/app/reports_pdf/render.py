"""Draw the Reports PDF: an A4, bank-statement style summary of the /reports data.

Everything comes from the same `ReportsOut` the page shows plus the same forecast the dashboard
uses, so the numbers on paper match the app. Fonts are DejaVu Sans (embedded, covers Greek).
"""

from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.pdfgen.canvas import FILL_NON_ZERO
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.forecast.engine import Forecast
from app.reports_pdf.text import (
    CATEGORIES,
    WEEKDAYS,
    Lang,
    days_num,
    long_date,
    money,
    month_label,
    short_date,
    t,
)

if TYPE_CHECKING:
    from app.routers.reports import ReportsOut

# ---- Brand -----------------------------------------------------------------------------
INK = colors.HexColor("#0b2a30")
VERDIGRIS = colors.HexColor("#1b6a60")
SHORTFALL = colors.HexColor("#c93a3a")
SHORTFALL_SOFT = colors.HexColor("#fbe9e9")
COPPER = colors.HexColor("#a95a26")
COPPER_SOFT = colors.HexColor("#f7e9df")
MUTED = colors.HexColor("#4b6166")
BORDER = colors.HexColor("#d5dedc")
ZEBRA = colors.HexColor("#f2f4f3")
TILE = colors.HexColor("#f6f8f7")

FONT, BOLD = "PyxisSans", "PyxisSans-Bold"
_FONTS = Path(__file__).parent / "fonts"


def _register_fonts() -> None:
    if FONT in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont(FONT, str(_FONTS / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(_FONTS / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=BOLD, italic=FONT, boldItalic=BOLD)


PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN
HEADER_H = 38 * mm  # first page band
TOP_LATER = 16 * mm  # later pages: a slim running header


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("base", fontName=FONT, fontSize=8.5, leading=11.5, textColor=INK)
    return {
        "body": base,
        "muted": ParagraphStyle("muted", parent=base, textColor=MUTED, fontSize=8),
        "h2": ParagraphStyle(
            "h2", parent=base, fontName=BOLD, fontSize=12, leading=15, spaceBefore=4, spaceAfter=2
        ),
        "cell": ParagraphStyle("cell", parent=base, fontSize=8, leading=10),
        "cell_r": ParagraphStyle("cell_r", parent=base, fontSize=8, leading=10, alignment=TA_RIGHT),
        "tile_label": ParagraphStyle(
            "tile_label", parent=base, fontSize=7, leading=9, textColor=MUTED
        ),
        "tile_value": ParagraphStyle(
            "tile_value", parent=base, fontName=BOLD, fontSize=13, leading=16
        ),
        "tile_note": ParagraphStyle(
            "tile_note", parent=base, fontSize=6.8, leading=8.5, textColor=MUTED
        ),
    }


# ---- Header, footer and the mark ------------------------------------------------------
# Logo F1 · Copper compass (docs/brand/logo-v3/brief.md): a copper coin with a white-over-ink
# needle on bearing 016.5° (β→γ Pyxidis). Drawn from circles and triangles in the brief's
# 64-unit box, so reportlab needs no SVG.
COPPER_SHADE = colors.HexColor("#763b16")
NEEDLE_NORTH = ((38.82, 8.99), (40.63, 34.56), (23.37, 29.44))
NEEDLE_SOUTH = ((25.18, 55.01), (23.37, 29.44), (40.63, 34.56))
# The outlined wordmark (Commissioner 600, FLAR 100; SIL OFL 1.1): M/L/Q/Z in a WORD_W x 64
# box, baseline 45.5, the same outline as WORD in web/components/brand/logo-v3.tsx.
WORD_W = 93.08
WORD = (
    "M2.63 45.5 Q2.85 43.29 2.94 41.24 Q3.04 39.18 3.04 36.66 L3.04 27.52 Q3.04 24.95 2.94 "
    "22.84 Q2.85 20.73 2.63 18.5 Q4.54 18.5 7.27 18.42 Q10 18.34 13.43 18.34 Q16.64 18.34 18.79 "
    "19.19 Q20.93 20.05 22.01 21.9 Q23.09 23.75 23.09 26.75 Q23.09 29.35 22.14 31.36 Q21.2 "
    "33.38 19.08 34.53 Q16.95 35.68 13.38 35.68 Q12.46 35.68 11.38 35.66 Q10.31 35.64 9.3 35.62 "
    "Q8.29 35.6 7.57 35.6 L7.57 31.4 L12.22 31.4 Q14.14 31.4 15.34 30.93 Q16.55 30.45 17.13 "
    "29.44 Q17.7 28.43 17.7 26.81 Q17.7 25.49 17.28 24.69 Q16.86 23.88 16.18 23.47 Q15.51 23.05 "
    "14.69 22.89 Q13.87 22.74 13.07 22.74 L5.7 22.74 L8.67 19.32 Q8.43 21.55 8.34 23.66 Q8.26 "
    "25.77 8.26 28.34 L8.26 36.66 Q8.26 39.18 8.34 41.24 Q8.43 43.29 8.67 45.5 Z M27.74 52.92 "
    "Q28.81 51.01 29.69 49.04 Q30.56 47.07 31.33 45.17 L31.12 46.14 Q30.59 44.2 29.91 42.22 "
    "Q29.23 40.24 28.53 38.35 L27.31 34.93 Q26.6 32.91 25.79 30.78 Q24.98 28.65 24.08 26.64 "
    "L29.74 26.49 Q30.24 28.67 30.8 30.76 Q31.36 32.84 31.98 35.02 L33.52 40.44 L33.94 40.44 "
    "L35.63 35.02 Q36.3 32.9 36.89 30.82 Q37.49 28.75 37.96 26.64 L43.55 26.64 Q42.88 28.17 "
    "42.29 29.59 Q41.71 31 41.04 32.7 Q40.36 34.4 39.45 36.77 L37.38 42.07 Q35.98 45.67 35.05 "
    "48.2 Q34.11 50.73 33.49 52.77 Z M44.62 45.5 Q45.54 44.2 46.2 43.24 Q46.85 42.27 47.4 41.41 "
    "Q47.94 40.55 48.54 39.57 L51.16 35.23 L51.18 36.36 L48.57 32.3 Q47.96 31.35 47.39 30.51 "
    "Q46.82 29.67 46.16 28.75 Q45.5 27.82 44.6 26.64 L50.54 26.49 Q51.09 27.68 51.6 28.68 "
    "Q52.11 29.68 52.73 30.8 L54.31 33.58 L54.68 33.58 L56.23 30.81 Q56.83 29.7 57.3 28.76 "
    "Q57.78 27.81 58.29 26.64 L64.22 26.64 Q63.3 27.87 62.67 28.76 Q62.03 29.64 61.49 30.44 "
    "Q60.94 31.23 60.3 32.2 L57.6 36.28 L57.35 35.2 L60.37 39.63 Q61.31 41.01 62.27 42.31 "
    "Q63.22 43.62 64.69 45.5 L58.41 45.5 Q57.89 44.42 57.39 43.5 Q56.9 42.58 56.25 41.48 L54.48 "
    "38.43 L54.14 38.43 L52.55 41.33 Q51.93 42.48 51.47 43.4 Q51.01 44.33 50.52 45.5 Z M67.69 "
    "45.5 Q67.88 43.45 67.98 41.53 Q68.07 39.62 68.07 37.28 L68.07 35.39 Q68.07 33.58 68.02 "
    "32.11 Q67.97 30.64 67.87 29.32 Q67.77 28 67.64 26.64 L73.32 26.5 Q73.18 27.87 73.08 29.21 "
    "Q72.99 30.56 72.94 32.05 Q72.88 33.54 72.88 35.39 L72.88 37.28 Q72.88 39.62 72.98 41.53 "
    "Q73.07 43.45 73.28 45.5 Z M84.19 45.97 Q82.69 45.97 81.43 45.74 Q80.17 45.52 79.15 45.23 "
    "Q78.13 44.94 77.35 44.74 L77.67 40.31 Q78.71 40.82 79.8 41.21 Q80.9 41.6 81.95 41.83 Q83 "
    "42.06 83.86 42.06 Q84.67 42.02 85.36 41.88 Q86.04 41.73 86.45 41.32 Q86.87 40.9 86.87 "
    "40.05 Q86.87 39.46 86.46 39.08 Q86.06 38.7 85.13 38.38 Q84.2 38.06 82.6 37.64 Q80.98 37.22 "
    "79.82 36.57 Q78.66 35.93 78.04 34.87 Q77.41 33.8 77.41 32.11 Q77.41 29.28 79.23 27.72 "
    "Q81.05 26.16 84.06 26.16 Q85.16 26.16 86.4 26.37 Q87.64 26.58 88.76 26.85 Q89.88 27.13 "
    "90.62 27.35 L90.31 31.74 Q89.15 31.17 88.11 30.81 Q87.07 30.45 86.27 30.28 Q85.46 30.1 "
    "84.98 30.1 Q84.36 30.14 83.75 30.32 Q83.15 30.5 82.75 30.9 Q82.35 31.29 82.35 31.97 Q82.35 "
    "32.52 82.62 32.92 Q82.88 33.32 83.63 33.67 Q84.38 34.02 85.82 34.41 Q87.8 34.97 89.12 "
    "35.58 Q90.44 36.19 91.1 37.18 Q91.76 38.17 91.76 39.88 Q91.76 41.69 90.98 43.06 Q90.2 "
    "44.43 88.53 45.2 Q86.86 45.97 84.19 45.97Z"
)
WORD_NEEDLE = "M71.64 16.73 L73.05 21.52 L69.26 24.77 L67.85 19.98Z"


def draw_mark(c: pdfcanvas.Canvas, x: float, y: float, size: float, color=COPPER) -> None:
    """The Pyxis coin (64-unit box), bottom-left at (x, y). Rim and pivot only from 8 mm up."""
    s = size / 64

    def pt(px: float, py: float) -> tuple[float, float]:
        return x + px * s, y + (64 - py) * s

    def tri(points, fill) -> None:
        path = c.beginPath()
        path.moveTo(*pt(*points[0]))
        for p in points[1:]:
            path.lineTo(*pt(*p))
        path.close()
        c.setFillColor(fill)
        c.drawPath(path, stroke=0, fill=1)

    cx, cy = pt(32, 32)
    detail = size >= 8 * mm
    c.saveState()
    c.setFillColor(color)
    c.circle(cx, cy, 29 * s, stroke=0, fill=1)
    if detail:  # coin rim: the annulus r 26.1-27, as a stroke on its mid-line
        c.setStrokeColor(COPPER_SHADE)
        c.setLineWidth(0.9 * s)
        c.circle(cx, cy, 26.55 * s, stroke=1, fill=0)
    tri(NEEDLE_NORTH, colors.white)
    tri(NEEDLE_SOUTH, INK)
    if detail:
        c.setFillColor(color)
        c.circle(cx, cy, 2 * s, stroke=0, fill=1)
    c.restoreState()


def _svg_path(c: pdfcanvas.Canvas, d: str, x: float, y: float, s: float):
    """An absolute M/L/Q/Z path (y down, 64 high) as a reportlab path, top-left at (x, y + 64 s)."""
    path = c.beginPath()
    nums: list[float] = []
    cmd = ""
    cur = (0.0, 0.0)

    def pt(px: float, py: float) -> tuple[float, float]:
        return x + px * s, y + (64 - py) * s

    for ch in "MLQZ":
        d = d.replace(ch, f" {ch} ")
    for tok in d.split():
        if tok in "MLQZ":
            cmd = tok
            if cmd == "Z":
                path.close()
            continue
        nums.append(float(tok))
        if cmd in "ML" and len(nums) == 2:
            cur = (nums[0], nums[1])
            (path.moveTo if cmd == "M" else path.lineTo)(*pt(*cur))
            cmd = "L" if cmd == "M" else cmd
            nums = []
        elif cmd == "Q" and len(nums) == 4:
            (qx, qy), end = (nums[0], nums[1]), (nums[2], nums[3])
            c1 = (cur[0] + 2 / 3 * (qx - cur[0]), cur[1] + 2 / 3 * (qy - cur[1]))
            c2 = (end[0] + 2 / 3 * (qx - end[0]), end[1] + 2 / 3 * (qy - end[1]))
            path.curveTo(*pt(*c1), *pt(*c2), *pt(*end))
            cur = end
            nums = []
    return path


def draw_logo(c: pdfcanvas.Canvas, x: float, y: float, size: float) -> float:
    """Mark + outlined wordmark (the brief's lockup: gap 13/64, word as high as the mark),
    bottom-left at (x, y). Also writes an invisible "Pyxis" so the PDF stays searchable.
    Returns the lockup's width."""
    draw_mark(c, x, y, size)
    s = size / 64
    wx = x + size + 13 * s
    c.saveState()
    c.setFillColor(INK)
    # The outlines overlap inside a glyph (as fonts do), so fill non-zero, not reportlab's even-odd.
    c.drawPath(_svg_path(c, WORD, wx, y, s), stroke=0, fill=1, fillMode=FILL_NON_ZERO)
    c.setFillColor(COPPER)
    c.drawPath(_svg_path(c, WORD_NEEDLE, wx, y, s), stroke=0, fill=1, fillMode=FILL_NON_ZERO)
    text = c.beginText(wx + 2.6 * s, y + (64 - 45.5) * s)
    text.setTextRenderMode(3)
    text.setFont(BOLD, 27 * s / 0.73)
    text.textOut("Pyxis")
    c.drawText(text)
    c.restoreState()
    return size + 13 * s + WORD_W * s


@dataclass
class Meta:
    lang: Lang
    business: str
    account: str
    period: str
    generated: str
    demo: bool
    title: str | None = None  # replaces "Business report" under the logo (e.g. a loan pack)


class _NumberedCanvas(pdfcanvas.Canvas):
    """Defers page drawing so the footer can say "Page n of N"."""

    meta: Meta

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self):  # noqa: N802 (reportlab API)
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int) -> None:
        m = self.meta
        n = self._pageNumber
        if n == 1:
            _first_header(self, m)
        else:
            self.saveState()
            draw_logo(self, MARGIN, PAGE_H - 13 * mm, 8 * mm)  # 8 mm: the brief's print minimum
            self.setFont(FONT, 8)
            self.setFillColor(MUTED)
            self.drawRightString(PAGE_W - MARGIN, PAGE_H - 10.6 * mm, f"{m.business} · {m.period}")
            self.setStrokeColor(BORDER)
            self.setLineWidth(0.5)
            self.line(MARGIN, PAGE_H - 13.5 * mm, PAGE_W - MARGIN, PAGE_H - 13.5 * mm)
            self.restoreState()
        # Footer
        self.saveState()
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.5)
        self.line(MARGIN, 12 * mm, PAGE_W - MARGIN, 12 * mm)
        self.setFont(FONT, 7)
        self.setFillColor(MUTED)
        self.drawString(MARGIN, 8 * mm, t(m.lang, "footer"))
        self.drawRightString(PAGE_W - MARGIN, 8 * mm, t(m.lang, "page", n=n, total=total))
        if m.demo:
            label = t(m.lang, "demo")
            page_w = pdfmetrics.stringWidth(t(m.lang, "page", n=n, total=total), FONT, 7)
            w = pdfmetrics.stringWidth(label, BOLD, 7) + 4 * mm
            x = PAGE_W - MARGIN - page_w - 3 * mm - w
            self.setFillColor(COPPER_SOFT)
            self.roundRect(x, 6.8 * mm, w, 3.8 * mm, 1.2 * mm, stroke=0, fill=1)
            self.setFillColor(COPPER)
            self.setFont(BOLD, 7)
            self.drawCentredString(x + w / 2, 8 * mm, label)
        self.restoreState()


def _first_header(c: pdfcanvas.Canvas, m: Meta) -> None:
    c.saveState()
    top = PAGE_H - MARGIN
    draw_logo(c, MARGIN, top - 11 * mm, 11 * mm)
    c.setFont(FONT, 8.5)
    c.setFillColor(MUTED)
    # Under the wordmark, aligned with the P's stem (2.6 of 64 units in).
    sub_x = MARGIN + 11 * mm * (64 + 13 + 2.6) / 64
    c.drawString(sub_x, top - 13.4 * mm, m.title or t(m.lang, "doc_title"))

    right = PAGE_W - MARGIN
    c.setFillColor(INK)
    c.setFont(BOLD, 11)
    c.drawRightString(right, top - 4 * mm, m.business)
    c.setFont(FONT, 8)
    rows = [(t(m.lang, "period"), m.period), (t(m.lang, "generated"), m.generated)]
    if m.account:
        rows.insert(0, (t(m.lang, "account"), m.account))
    y = top - 8.6 * mm
    for label, value in rows:
        c.setFillColor(INK)
        c.drawRightString(right, y, value)
        c.setFillColor(MUTED)
        c.drawRightString(right - pdfmetrics.stringWidth(value, FONT, 8) - 2 * mm, y, label)
        y -= 3.8 * mm
    c.setStrokeColor(COPPER)
    c.setLineWidth(1.2)
    c.line(MARGIN, top - 18 * mm, right, top - 18 * mm)
    c.restoreState()


# ---- Building blocks ---------------------------------------------------------------------
def building_blocks() -> dict:
    """What add-on pages (lender pack, loan application) use to look like the report."""
    return {"section": _section, "table": _table, "tiles": _tiles, "plain": plain,
            "content_w": CONTENT_W}  # fmt: skip


def plain(text: str) -> str:
    """Data (customer and supplier names, from Jinius or an uploaded statement) as literal
    Paragraph text. Paragraph parses markup: `<img src>` would read a local file or fetch a URL,
    and an unbalanced tag would break the whole PDF (S7.1)."""
    return escape(text or "")


def _table(
    rows: list[list],
    widths: list[float],
    *,
    right_from: int = 1,
    total: bool = False,
    extra: list | None = None,
) -> Table:
    head = ParagraphStyle("th", fontName=BOLD, fontSize=7.5, leading=9, textColor=MUTED)
    head_r = ParagraphStyle("th_r", parent=head, alignment=TA_RIGHT)
    rows = [
        [Paragraph(h, head_r if i >= right_from else head) if isinstance(h, str) and h else h
         for i, h in enumerate(rows[0])],
        *rows[1:],
    ]  # fmt: skip
    tbl = Table(rows, colWidths=widths, repeatRows=1)
    style = [
        ("FONT", (0, 0), (-1, -1), FONT, 8),
        ("FONT", (0, 0), (-1, 0), BOLD, 7.5),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK),
        ("TEXTCOLOR", (0, 0), (-1, 0), MUTED),
        ("ALIGN", (right_from, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), ZEBRA))
    if total:
        style += [
            ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK),
            ("FONT", (0, -1), (-1, -1), BOLD, 8),
            ("BACKGROUND", (0, -1), (-1, -1), colors.white),
        ]
    tbl.setStyle(TableStyle(style + (extra or [])))
    return tbl


def _section(title: str, sub: str | None, s: dict[str, ParagraphStyle]) -> list:
    out: list = [CondPageBreak(60 * mm), Spacer(1, 5 * mm), Paragraph(title, s["h2"])]
    if sub:
        out += [Paragraph(sub, s["muted"]), Spacer(1, 2.5 * mm)]
    return out


def _bar(share: float, width: float, color=VERDIGRIS) -> Drawing:
    d = Drawing(width, 7)
    d.add(Rect(0, 1, width, 5, fillColor=ZEBRA, strokeColor=None))
    d.add(Rect(0, 1, max(0.5, width * min(1.0, share)), 5, fillColor=color, strokeColor=None))
    return d


def _ticks(lo: int, hi: int, n: int = 4) -> list[int]:
    """Round axis ticks in cents covering lo..hi."""
    span = max(hi - lo, 1)
    raw = span / n
    mag = 10 ** (len(str(int(raw))) - 1)
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = int((lo // step) * step)
    ticks = []
    v = start
    while v <= hi + step * 0.001:
        ticks.append(int(v))
        v += step
    if ticks[-1] < hi:
        ticks.append(int(ticks[-1] + step))
    return ticks


def _axis_label(cents: int, lang: Lang) -> str:
    euros = cents / 100
    if abs(euros) >= 1000:
        k = euros / 1000
        txt = f"{k:.0f}k" if k == int(k) else f"{k:.1f}k"
        if lang == "el":
            txt = txt.replace(".", ",")
    else:
        txt = f"{euros:.0f}"
    txt = txt.replace("-", "−")
    return f"{txt} €" if lang == "el" else f"€{txt}".replace("€−", "−€")


def _monthly_chart(rep: ReportsOut, lang: Lang) -> Drawing:
    w, h = CONTENT_W, 52 * mm
    left, bottom, top = 13 * mm, 9 * mm, 4 * mm
    d = Drawing(w, h)
    months = rep.months
    if not months:
        return d
    hi = max(
        max(m.in_cents + m.expected_in_cents, -(m.out_cents + m.expected_out_cents)) for m in months
    )
    ticks = _ticks(0, hi)
    top_v = ticks[-1]
    plot_h = h - bottom - top
    plot_w = w - left - 2 * mm

    def y(v: int) -> float:
        return bottom + plot_h * v / top_v

    for tv in ticks:
        d.add(Line(left, y(tv), left + plot_w, y(tv), strokeColor=BORDER, strokeWidth=0.4))
        d.add(
            String(
                left - 2,
                y(tv) - 2.5,
                _axis_label(tv, lang),
                fontName=FONT,
                fontSize=6.5,
                fillColor=MUTED,
                textAnchor="end",
            )
        )
    slot = plot_w / len(months)
    bw = min(slot * 0.3, 11 * mm)
    for i, m in enumerate(months):
        cx = left + slot * (i + 0.5)
        x_in, x_out = cx - bw - 0.6, cx + 0.6
        d.add(Rect(x_in, y(0), bw, y(m.in_cents) - y(0), fillColor=VERDIGRIS, strokeColor=None))
        d.add(Rect(x_out, y(0), bw, y(-m.out_cents) - y(0), fillColor=INK, strokeColor=None))
        if m.partial and (m.expected_in_cents or m.expected_out_cents):
            d.add(
                Rect(
                    x_in,
                    y(m.in_cents),
                    bw,
                    y(m.expected_in_cents) - y(0),
                    fillColor=colors.white,
                    strokeColor=VERDIGRIS,
                    strokeWidth=0.8,
                    strokeDashArray=[2, 1.5],
                )
            )
            d.add(
                Rect(
                    x_out,
                    y(-m.out_cents),
                    bw,
                    y(-m.expected_out_cents) - y(0),
                    fillColor=colors.white,
                    strokeColor=INK,
                    strokeWidth=0.8,
                    strokeDashArray=[2, 1.5],
                )
            )
        net = m.net_cents + (m.expected_in_cents + m.expected_out_cents if m.partial else 0)
        label = month_label(m.month, lang, short=True)
        d.add(
            String(
                cx, bottom - 8, label, fontName=FONT, fontSize=7, fillColor=INK, textAnchor="middle"
            )
        )
        d.add(
            String(
                cx,
                bottom - 15.5,
                money(net, lang, sign=True),
                fontName=BOLD,
                fontSize=6.5,
                fillColor=SHORTFALL if net < 0 else VERDIGRIS,
                textAnchor="middle",
            )
        )
    d.add(Line(left, y(0), left + plot_w, y(0), strokeColor=INK, strokeWidth=0.6))
    return d


def _legend(items: list[tuple[str, object, bool]], width: float) -> Drawing:
    d = Drawing(width, 9)
    x = 0.0
    for label, color, dashed in items:
        if dashed:
            d.add(
                Rect(
                    x,
                    2,
                    7,
                    5,
                    fillColor=colors.white,
                    strokeColor=color,
                    strokeWidth=0.8,
                    strokeDashArray=[2, 1.5],
                )
            )
        else:
            d.add(Rect(x, 2, 7, 5, fillColor=color, strokeColor=None))
        d.add(String(x + 9.5, 2.6, label, fontName=FONT, fontSize=7, fillColor=MUTED))
        x += 9.5 + pdfmetrics.stringWidth(label, FONT, 7) + 10
    return d


def _outlook_chart(fc: Forecast, lang: Lang) -> Drawing:
    w, h = CONTENT_W, 46 * mm
    left, bottom, top = 13 * mm, 7 * mm, 3 * mm
    d = Drawing(w, h)
    pts = fc.points
    if not pts:
        return d
    vals = [p["balance_cents"] for p in pts]
    lo, hi = min(0, min(vals)), max(vals)
    ticks = _ticks(lo, hi)
    vmin, vmax = ticks[0], ticks[-1]
    plot_h, plot_w = h - bottom - top, w - left - 2 * mm

    def y(v: int) -> float:
        return bottom + plot_h * (v - vmin) / (vmax - vmin)

    def x(i: int) -> float:
        return left + plot_w * i / max(1, len(pts) - 1)

    for tv in ticks:
        d.add(Line(left, y(tv), left + plot_w, y(tv), strokeColor=BORDER, strokeWidth=0.4))
        d.add(
            String(
                left - 2,
                y(tv) - 2.5,
                _axis_label(tv, lang),
                fontName=FONT,
                fontSize=6.5,
                fillColor=MUTED,
                textAnchor="end",
            )
        )
    # Red fill wherever the balance is below zero.
    zero = y(0)
    run: list[tuple[float, float]] = []
    for i, v in enumerate(vals + [1]):
        if i < len(vals) and v < 0:
            run.append((x(i), y(v)))
        elif run:
            poly = [run[0][0], zero] + [c for p in run for c in p] + [run[-1][0], zero]
            d.add(Polygon(poly, fillColor=SHORTFALL_SOFT, strokeColor=None))
            run = []
    d.add(Line(left, zero, left + plot_w, zero, strokeColor=INK, strokeWidth=0.6))
    # The line itself: ink above zero, shortfall red below.
    for i in range(1, len(vals)):
        color = SHORTFALL if vals[i] < 0 or vals[i - 1] < 0 else INK
        d.add(Line(x(i - 1), y(vals[i - 1]), x(i), y(vals[i]), strokeColor=color, strokeWidth=1.3))
    # Lowest point marker.
    li = vals.index(min(vals))
    d.add(
        Rect(
            x(li) - 1.8,
            y(vals[li]) - 1.8,
            3.6,
            3.6,
            fillColor=SHORTFALL if vals[li] < 0 else INK,
            strokeColor=colors.white,
            strokeWidth=0.6,
        )
    )
    anchor = "end" if li > len(vals) * 0.7 else "start"
    dx = -4 if anchor == "end" else 4
    d.add(
        String(
            x(li) + dx,
            y(vals[li]) - 2.5,
            money(vals[li], lang),
            fontName=BOLD,
            fontSize=7,
            fillColor=SHORTFALL if vals[li] < 0 else INK,
            textAnchor=anchor,
        )
    )
    # Month ticks on the x axis.
    for i, p in enumerate(pts):
        day = p["date"] if isinstance(p["date"], date) else date.fromisoformat(str(p["date"]))
        if i == 0 or (day.day == 1 and i >= 6):
            d.add(Line(x(i), bottom, x(i), bottom - 2, strokeColor=MUTED, strokeWidth=0.4))
            d.add(
                String(
                    x(i),
                    bottom - 8,
                    short_date(day, lang),
                    fontName=FONT,
                    fontSize=6.5,
                    fillColor=MUTED,
                    textAnchor="start" if i == 0 else "middle",
                )
            )
    return d


def _tiles(items: list[tuple[str, str, str]], s: dict[str, ParagraphStyle]) -> Table:
    """Key figures as a 4-column grid of tiles (label, big value, note)."""
    cols, gap = 4, 2.2 * mm
    w = (CONTENT_W - gap * (cols - 1)) / cols
    cells = [
        [
            Paragraph(label, s["tile_label"]),
            Spacer(1, 1),
            Paragraph(value, s["tile_value"]),
            Paragraph(note, s["tile_note"]),
        ]
        for label, value, note in items
    ]
    grid: list[list] = []
    heights: list[float | None] = []
    for i in range(0, len(cells), cols):
        if grid:
            grid.append([""] * (cols * 2 - 1))
            heights.append(gap)
        row = cells[i : i + cols]
        grid.append([cell for c in row for cell in (c, "")][:-1])
        heights.append(None)
    widths = [wd for _ in range(cols) for wd in (w, gap)][:-1]
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2.4 * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6 * mm),
    ]
    for r in range(0, len(grid), 2):
        for ci in range(0, len(grid[r]), 2):
            style.append(("BACKGROUND", (ci, r), (ci, r), TILE))
            style.append(("LINEABOVE", (ci, r), (ci, r), 1.4, INK))
    for r in range(1, len(grid), 2):
        style += [("TOPPADDING", (0, r), (-1, r), 0), ("BOTTOMPADDING", (0, r), (-1, r), 0)]
    return Table(grid, colWidths=widths, rowHeights=heights, style=TableStyle(style))


# ---- The document ------------------------------------------------------------------------
def render(
    rep: ReportsOut,
    fc: Forecast,
    *,
    lang: Lang,
    business: str,
    account: str,
    generated: date,
    demo: bool,
    lender: object | None = None,
    prelude: Callable[[dict, dict], list] | None = None,
    title: str | None = None,
) -> bytes:
    """`lender` (a `lender.LenderPack`) appends the lender pages (B9, ?kind=lender). `prelude`
    returns flowables put first (a loan application, app/loans/pack.py), given the styles and
    the building blocks; `title` replaces "Business report" in the header."""
    _register_fonts()
    s = _styles()
    k = rep.key
    months = rep.months
    period = (
        f"{long_date(months[0].start, lang)} – {long_date(months[-1].end, lang)}" if months else ""
    )
    meta = Meta(lang, business, account, period, long_date(generated, lang), demo, title)

    story: list = []
    if prelude is not None:
        story += prelude(s, building_blocks())

    # Key figures
    story += [Spacer(1, 1 * mm)]
    story += [Paragraph(t(lang, "key"), s["h2"])]
    if k.full_months:
        story += [
            Paragraph(
                t(
                    lang,
                    "key_sub",
                    count=k.full_months,
                    first=month_label(k.first_full_month, lang),
                    last=month_label(k.last_full_month, lang),
                ),
                s["muted"],
            )
        ]
    story += [Spacer(1, 2.5 * mm)]
    per = t(lang, "per_month")
    paid = days_num(k.avg_days_to_pay, lang) if k.avg_days_to_pay is not None else t(lang, "dash")
    story.append(
        _tiles(
            [
                (t(lang, "k_sales"), money(k.avg_sales_cents, lang), per),
                (
                    t(lang, "k_costs"),
                    money(k.avg_running_costs_cents, lang),
                    f"{per} · {t(lang, 'costs_note')}",
                ),
                (
                    t(lang, "k_left"),
                    money(k.avg_left_cents, lang),
                    f"{per} · {t(lang, 'left_note')}",
                ),
                (
                    t(lang, "k_suppliers"),
                    f"{round(k.supplier_share * 100)}%",
                    t(lang, "supplier_note", cents=round(k.supplier_share * 100)),
                ),
                (t(lang, "k_balance"), money(k.balance_cents, lang), long_date(rep.today, lang)),
                (
                    t(lang, "k_runway"),
                    t(lang, "n_days", n=k.runway_days),
                    t(lang, "runway_note", daily=money(k.avg_daily_out_cents, lang)),
                ),
                (t(lang, "k_paid"), paid, t(lang, "terms", n=k.payment_terms_days)),
                (
                    t(lang, "k_outstanding"),
                    money(k.outstanding_cents, lang),
                    t(lang, "overdue_amt", amount=money(k.overdue_cents, lang)),
                ),
            ],
            s,
        )
    )

    # The next 90 days
    end = fc.points[-1]["date"] if fc.points else rep.today + timedelta(days=89)
    end = end if isinstance(end, date) else date.fromisoformat(str(end))
    outlook: list = _section(
        t(lang, "outlook"),
        t(lang, "outlook_sub", start=long_date(fc.start, lang), end=long_date(end, lang)),
        s,
    )
    gap = fc.gap_cents
    text_key = "o_gap_text" if gap else "o_ok_text"
    outlook.append(
        Paragraph(
            t(
                lang,
                text_key,
                date=long_date(fc.first_negative_date, lang) if fc.first_negative_date else "",
                lowest=money(fc.lowest_balance_cents, lang),
                low_date=long_date(fc.lowest_date, lang),
                gap=money(gap, lang),
            ),
            ParagraphStyle(
                "o",
                parent=s["body"],
                textColor=SHORTFALL if gap else INK,
                fontName=BOLD if gap else FONT,
            ),
        )
    )
    outlook += [Spacer(1, 3 * mm), _outlook_chart(fc, lang), Spacer(1, 3 * mm)]
    total_in = sum(p["inflow_cents"] for p in fc.points)
    total_out = sum(p["outflow_cents"] for p in fc.points)
    closing = fc.points[-1]["balance_cents"] if fc.points else fc.opening_balance_cents
    rows = [
        [
            t(lang, "o_opening"),
            t(lang, "o_in"),
            t(lang, "o_out"),
            t(lang, "o_closing", date=short_date(end, lang)),
            t(lang, "o_lowest"),
            t(lang, "o_gap"),
        ],
        [
            money(fc.opening_balance_cents, lang),
            money(total_in, lang),
            money(-abs(total_out), lang),
            money(closing, lang),
            money(fc.lowest_balance_cents, lang),
            money(gap, lang) if gap else t(lang, "none"),
        ],
    ]
    ex = [("ALIGN", (0, 0), (-1, -1), "LEFT"), ("FONT", (0, 1), (-1, 1), BOLD, 9)]
    if gap:
        ex += [("TEXTCOLOR", (4, 1), (5, 1), SHORTFALL)]
    outlook.append(_table(rows, [CONTENT_W / 6] * 6, right_from=6, extra=ex))
    story += [KeepTogether(outlook)]

    # Month by month
    story += _section(t(lang, "monthly"), None, s)
    story.append(_monthly_chart(rep, lang))
    items = [(t(lang, "in"), VERDIGRIS, False), (t(lang, "out"), INK, False)]
    cur = months[-1] if months and months[-1].partial else None
    if cur:
        items.append((t(lang, "legend_expected"), INK, True))
    story += [Spacer(1, 1.5 * mm), _legend(items, CONTENT_W), Spacer(1, 3 * mm)]
    rows: list[list] = [[t(lang, "month"), t(lang, "in"), t(lang, "out"), t(lang, "result")]]
    extra = []
    for m in months:
        name = month_label(m.month, lang)
        if m.partial:
            name += f" ({t(lang, 'to_date', date=short_date(m.end, lang))})"
        rows.append(
            [
                name,
                money(m.in_cents, lang),
                money(m.out_cents, lang),
                money(m.net_cents, lang, sign=True),
            ]
        )
        if m.net_cents < 0:
            extra.append(("TEXTCOLOR", (3, len(rows) - 1), (3, len(rows) - 1), SHORTFALL))
    if cur:
        rows.append(
            [
                t(lang, "expected_row"),
                money(cur.expected_in_cents, lang),
                money(cur.expected_out_cents, lang),
                money(cur.expected_in_cents + cur.expected_out_cents, lang, sign=True),
            ]
        )
        end_net = cur.net_cents + cur.expected_in_cents + cur.expected_out_cents
        rows.append([t(lang, "expected_end"), "", "", money(end_net, lang, sign=True)])
        n = len(rows)
        extra += [
            ("TEXTCOLOR", (0, n - 2), (-1, n - 2), MUTED),
            ("LINEABOVE", (0, n - 1), (-1, n - 1), 0.6, INK),
            ("FONT", (0, n - 1), (-1, n - 1), BOLD, 8),
        ]
        if end_net < 0:
            extra.append(("TEXTCOLOR", (3, n - 1), (3, n - 1), SHORTFALL))
    w0 = CONTENT_W * 0.4
    mark = len(story)
    story.append(_table(rows, [w0] + [(CONTENT_W - w0) / 3] * 3, extra=extra))
    if cur:
        story += [
            Spacer(1, 2 * mm),
            Paragraph(
                t(
                    lang,
                    "monthly_note",
                    month=month_label(cur.month, lang),
                    in_=money(cur.expected_in_cents, lang),
                    out=money(-cur.expected_out_cents, lang),
                ),
                s["muted"],
            ),
        ]
    story[mark:] = [KeepTogether(story[mark:])]

    # Where the money goes (last 3 full months)
    sp = next((p for p in rep.spending if p.key == "last_3_months"), None)
    if sp and sp.categories:
        story += _section(
            t(lang, "spending"),
            t(lang, "spending_sub", start=long_date(sp.start, lang), end=long_date(sp.end, lang)),
            s,
        )
        bar_w = CONTENT_W * 0.3
        rows = [[t(lang, "category"), t(lang, "amount"), t(lang, "share"), ""]]
        for c in sp.categories:
            rows.append(
                [
                    CATEGORIES[lang].get(c.category, c.category),
                    money(c.amount_cents, lang),
                    f"{round(c.share * 100)}%",
                    _bar(
                        c.share,
                        bar_w - 8,
                        COPPER if c.category in ("vat", "drawings") else VERDIGRIS,
                    ),
                ]
            )
        rows.append([t(lang, "total"), money(sp.total_out_cents, lang), "100%", ""])
        w0 = CONTENT_W * 0.38
        story.append(
            _table(
                rows,
                [w0, CONTENT_W * 0.18, CONTENT_W * 0.14, bar_w],
                total=True,
                extra=[("ALIGN", (3, 0), (3, -1), "LEFT")],
            )
        )

    # Sales by weekday
    story += _section(t(lang, "weekday"), t(lang, "weekday_sub"), s)
    wk = [w for w in rep.weekdays if w.days]
    if wk:
        best = max(w.average_cents for w in wk) or 1
        bar_w = CONTENT_W * 0.42
        rows = [[t(lang, "day"), t(lang, "average"), t(lang, "days_counted"), ""]]
        extra = [("ALIGN", (3, 0), (3, -1), "LEFT")]
        for w in rep.weekdays:
            rows.append(
                [
                    WEEKDAYS[lang][w.weekday],
                    money(w.average_cents, lang),
                    str(w.days),
                    _bar(w.average_cents / best, bar_w - 8),
                ]
            )
            if w.average_cents == best:
                extra.append(("FONT", (0, len(rows) - 1), (1, len(rows) - 1), BOLD, 8))
        story.append(
            _table(rows, [CONTENT_W * 0.24, CONTENT_W * 0.2, CONTENT_W * 0.14, bar_w], extra=extra)
        )
    else:
        story.append(Paragraph(t(lang, "no_data"), s["muted"]))

    # Customers and suppliers, kept on one page
    since = months[0].start if months else rep.history_start
    people = len(story)
    story += _section(
        t(lang, "customers"),
        t(lang, "customers_sub", date=long_date(since, lang), terms=k.payment_terms_days),
        s,
    )
    if rep.customers:
        rows = [
            [
                t(lang, "customer"),
                t(lang, "invoiced"),
                t(lang, "share"),
                t(lang, "pays_in"),
                t(lang, "late"),
                t(lang, "outstanding"),
                t(lang, "overdue"),
            ]
        ]
        extra = []
        dash = t(lang, "dash")
        for c in rep.customers:
            rows.append(
                [
                    Paragraph(plain(c.name), s["cell"]),
                    money(c.invoiced_cents, lang),
                    f"{round(c.share * 100)}%",
                    days_num(c.avg_days_to_pay, lang) if c.avg_days_to_pay is not None else dash,
                    days_num(c.avg_days_late, lang) if c.avg_days_late else dash,
                    money(c.outstanding_cents, lang) if c.outstanding_cents else dash,
                    money(c.overdue_cents, lang) if c.overdue_cents else dash,
                ]
            )
            if c.overdue_cents:
                extra.append(("TEXTCOLOR", (6, len(rows) - 1), (6, len(rows) - 1), SHORTFALL))
            if c.avg_days_late and c.avg_days_late > 0:
                extra.append(("TEXTCOLOR", (4, len(rows) - 1), (4, len(rows) - 1), SHORTFALL))
        fr = [0.25, 0.13, 0.09, 0.14, 0.13, 0.12, 0.14]
        story.append(_table(rows, [CONTENT_W * f for f in fr], extra=extra))
    else:
        story.append(Paragraph(t(lang, "no_data"), s["muted"]))

    # Suppliers
    total_sup = sum(x.spent_cents for x in rep.suppliers)
    story += _section(
        t(lang, "suppliers"),
        t(lang, "suppliers_sub", amount=money(total_sup, lang), date=long_date(since, lang)),
        s,
    )
    if rep.suppliers:
        bar_w = CONTENT_W * 0.26
        rows = [[t(lang, "supplier"), t(lang, "paid"), t(lang, "payments"), t(lang, "share"), ""]]
        for x in rep.suppliers[:12]:
            rows.append(
                [
                    Paragraph(plain(x.name), s["cell"]),
                    money(x.spent_cents, lang),
                    str(x.payments),
                    f"{round(x.share * 100)}%",
                    _bar(x.share, bar_w - 8),
                ]
            )
        w0 = CONTENT_W * 0.36
        story.append(
            _table(
                rows,
                [w0, CONTENT_W * 0.15, CONTENT_W * 0.11, CONTENT_W * 0.12, bar_w],
                extra=[("ALIGN", (4, 0), (4, -1), "LEFT")],
            )
        )
    else:
        story.append(Paragraph(t(lang, "no_data"), s["muted"]))
    story[people:] = [KeepTogether(story[people:])]

    if lender is not None:
        from app.reports_pdf import lender as lender_pages

        story += lender_pages.story(lender, lang, s, building_blocks())  # type: ignore[arg-type]

    buf = io.BytesIO()
    bottom = 17 * mm
    doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=HEADER_H,
        bottomMargin=bottom,
        title=f"Pyxis · {t(lang, 'doc_title')} · {business}",
        author="Pyxis",
        subject=period,
        lang=lang,
    )
    first = Frame(MARGIN, bottom, CONTENT_W, PAGE_H - HEADER_H - bottom, id="first")
    rest = Frame(MARGIN, bottom, CONTENT_W, PAGE_H - TOP_LATER - bottom, id="rest")
    doc.addPageTemplates(
        [
            PageTemplate(id="first", frames=[first], autoNextPageTemplate="rest"),
            PageTemplate(id="rest", frames=[rest]),
        ]
    )

    class _Canvas(_NumberedCanvas):
        pass

    _Canvas.meta = meta
    doc.build(story, canvasmaker=_Canvas)
    return buf.getvalue()

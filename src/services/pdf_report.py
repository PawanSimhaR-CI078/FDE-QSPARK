"""ReportLab renderer for the Revenue Collection Report.

Inter TTF source: https://github.com/google/fonts/tree/main/ofl/inter (OFL).
Renders the same dict produced by ``build_revenue_report_data`` as the DOCX.
"""

import re
from copy import deepcopy
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
    TableStyle,
)

_FONTS = Path(__file__).resolve().parents[2] / "src" / "static" / "fonts"
_ACCENT = colors.HexColor("#2563EB")
_BRAND = colors.HexColor("#0F172A")
_BRAND_RED = colors.HexColor("#FA143B")
_BRAND_META = colors.HexColor("#BFDBFE")
_BRAND_SUBTLE = colors.HexColor("#CBD5E1")
_NAVY = colors.HexColor("#1E293B")
_BODY = colors.HexColor("#475569")
_PALE_BLUE = colors.HexColor("#EFF6FF")
_PALE_GRAY = colors.HexColor("#F8FAFC")
_BORDER = colors.HexColor("#D8E0EA")
_MARGIN = 1.6 * cm
_HEADER_HEIGHT = 78
_WAVE_HEIGHT = A4[0] / 12
_TOP_MARGIN = _HEADER_HEIGHT + _WAVE_HEIGHT + 16
_registered = False


class ReportRenderError(Exception):
    """Raised when the PDF cannot be produced safely."""


def _register_fonts():
    global _registered
    if _registered:
        return
    try:
        pdfmetrics.registerFont(TTFont("Inter", str(_FONTS / "Inter-Regular.ttf")))
        pdfmetrics.registerFont(
            TTFont("Inter-SemiBold", str(_FONTS / "Inter-SemiBold.ttf")))
    except Exception as exc:
        raise ReportRenderError(f"Inter fonts unavailable: {exc}") from exc
    _registered = True


def _styles():
    return {
        "h1": ParagraphStyle("h1", fontName="Inter-SemiBold", fontSize=12,
                             textColor=_NAVY, spaceAfter=6, leading=15),
        "h2": ParagraphStyle("h2", fontName="Inter-SemiBold", fontSize=9.5,
                             textColor=_NAVY, spaceAfter=3, spaceBefore=7, leading=12),
        "body": ParagraphStyle("body", fontName="Inter", fontSize=8.5,
                               textColor=_BODY, leading=11, spaceAfter=2),
        "note": ParagraphStyle("note", fontName="Inter", fontSize=7,
                               textColor=_BODY, leading=9, spaceAfter=2),
        "cell": ParagraphStyle("cell", fontName="Inter", fontSize=8,
                               textColor=_BODY, leading=10),
        "cell_right": ParagraphStyle("cell_right", fontName="Inter", fontSize=8,
                                     textColor=_BODY, leading=10, alignment=TA_RIGHT),
        "header": ParagraphStyle("header", fontName="Inter-SemiBold", fontSize=8,
                                 textColor=colors.white, leading=10),
        "header_right": ParagraphStyle("header_right", fontName="Inter-SemiBold",
                                       fontSize=8, textColor=colors.white, leading=10,
                                       alignment=TA_RIGHT),
        "card_label": ParagraphStyle("card_label", fontName="Inter-SemiBold", fontSize=8,
                                     textColor=_BODY, leading=18),
        "kpi": ParagraphStyle("kpi", fontName="Inter-SemiBold", fontSize=8,
                              textColor=_BODY, leading=21),
    }


def _table(rows, widths, styles, right_columns=(), padding=6):
    data = []
    for index, row in enumerate(rows):
        data.append([
            Paragraph(escape(str(value)),
                      styles["header_right" if index == 0 and col in right_columns
                             else "header" if index == 0
                             else "cell_right" if col in right_columns else "cell"])
            for col, value in enumerate(row)
        ])
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), _ACCENT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _PALE_GRAY]),
        ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), padding),
        ("BOTTOMPADDING", (0, 0), (-1, -1), padding),
        ("LEFTPADDING", (0, 0), (-1, -1), padding),
        ("RIGHTPADDING", (0, 0), (-1, -1), padding),
    ]
    return Table(data, colWidths=widths, style=TableStyle(commands), repeatRows=1)


def _footer(canvas, document, total_pages):
    canvas.saveState()
    canvas.setFont("Inter", 8)
    canvas.setFillColor(_BODY)
    canvas.drawString(_MARGIN, 18, "QSPARK confidential · Generated from ORDS data")
    canvas.drawRightString(A4[0] - _MARGIN, 18,
                           f"Page {document.page} of {total_pages}")
    canvas.restoreState()


def _brand_header(canvas, data, logo, wave):
    top = A4[1]
    canvas.saveState()
    canvas.setFillColor(_BRAND)
    canvas.rect(0, top - _HEADER_HEIGHT, A4[0], _HEADER_HEIGHT, stroke=0, fill=1)

    wave_width, wave_height = wave.getSize()
    canvas.drawImage(wave, 0, top - _HEADER_HEIGHT - _WAVE_HEIGHT,
                     width=A4[0], height=A4[0] * wave_height / wave_width,
                     preserveAspectRatio=True, anchor="n")

    image_width, image_height = logo.getSize()
    scale = min(112 / image_width, 30 / image_height)
    canvas.drawImage(logo, _MARGIN, top - 52,
                     width=image_width * scale, height=image_height * scale,
                     preserveAspectRatio=True, anchor="l")

    text_x = _MARGIN + 125
    canvas.setFillColor(colors.white)
    canvas.setFont("Inter-SemiBold", 15)
    canvas.drawString(text_x, top - 29, "QSPARK  |  Revenue Collection Report")
    canvas.setFillColor(_BRAND_META)
    canvas.setFont("Inter", 8)
    canvas.drawString(text_x, top - 47, data["report_period"])
    canvas.setFillColor(_BRAND_SUBTLE)
    canvas.setFont("Inter", 7.5)
    canvas.drawString(text_x, top - 61,
                      "Generated " + data["generated_at"] + " by " + data["generated_by"])
    canvas.setFillColor(_BRAND_RED)
    canvas.rect(text_x, top - 70, 42, 2, stroke=0, fill=1)
    canvas.restoreState()


def render_pdf(data):
    """Render one data dict to a two-page (or longer) PDF byte string."""
    _register_fonts()
    styles = _styles()
    width = A4[0] - 2 * _MARGIN
    story = []
    story.append(Paragraph("1 · Revenue overview", styles["h1"]))

    kpis = [
        ("Gross Collections", data["gross_revenue"]),
        ("Refund Reversals", data["total_refunds"]),
        ("Net Revenue", data["net_revenue"]),
        ("Completed Bookings", str(data["completed_bookings"])),
    ]
    kpi_data = []
    for row in range(0, 4, 2):
        kpi_data.append([
            Paragraph(f'<font color="#475569" size="8">{escape(kpis[row][0])}</font><br/>'
                      f'<font color="#2563EB" size="18">{escape(str(kpis[row][1]))}</font>',
                      styles["kpi"]),
            Paragraph(f'<font color="#475569" size="8">{escape(kpis[row + 1][0])}</font><br/>'
                      f'<font color="#2563EB" size="18">{escape(str(kpis[row + 1][1]))}</font>',
                      styles["kpi"]),
        ])
    story.append(Table(
        kpi_data, colWidths=[(width - 8) / 2] * 2,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _PALE_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.4, _BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ])))
    story.append(Paragraph("Average per completed booking: "
                           + escape(str(data["avg_revenue_per_booking"])), styles["body"]))

    status_rows = [["Status", "Bookings"]] + [
        [label, str(data[key])] for label, key in (
            ("Total bookings", "total_bookings"),
            ("Completed", "completed_bookings"),
            ("Cancelled", "cancelled_bookings"),
            ("Pending (HELD + CONFIRMED)", "pending_bookings"),
            ("Other statuses", "other_bookings"),
        )
    ]
    collection_rows = [["Collection type", "Count", "Amount"]] + [
        [row["type"], str(row["count"]), row["amount"]] for row in data["collection_rows"]
    ]
    story.append(KeepTogether([
        Paragraph("Booking status summary", styles["h2"]),
        _table(status_rows, [width * 0.7, width * 0.3], styles,
               right_columns=(1,), padding=10),
    ]))
    story.append(KeepTogether([
        Paragraph("Collections by type", styles["h2"]),
        _table(collection_rows, [width * 0.53, width * 0.17, width * 0.30],
               styles, right_columns=(1, 2), padding=10),
    ]))
    summary = [[
        Paragraph("Executive summary", styles["h2"]),
        Paragraph(escape(data["executive_summary"]), styles["body"]),
        Paragraph(escape(data["reconciliation"]), styles["body"]),
        Paragraph(escape(data["basis_note"]), styles["note"]),
    ]]
    story.append(Spacer(1, 8))
    story.append(Table(
        summary, colWidths=[width],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _PALE_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.4, _BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ])))

    story.append(PageBreak())
    story.append(Paragraph("2 · Revenue analytics", styles["h1"]))

    floor_rows = [["Floor", data["column_labels"]["floor_bookings"], "Gross", "Net"]] + [
        [row["floor"], str(row["bookings"]), row["gross"], row["net"]]
        for row in data["floor_rows"]
    ]
    vehicle_rows = [["Vehicle type", data["column_labels"]["vehicle_amount"], "Bookings"]] + [
        [row["type"], row["collected_amount"], str(row["bookings"])]
        for row in data["vehicle_rows"]
    ]
    story.append(KeepTogether([
        Paragraph("Floor-wise revenue", styles["h2"]),
        _table(floor_rows, [width * 0.2, width * 0.28, width * 0.26, width * 0.26],
               styles, right_columns=(1, 2, 3)),
    ]))
    story.append(KeepTogether([
        Paragraph("Vehicle-type collections", styles["h2"]),
        _table(vehicle_rows, [width * 0.44, width * 0.34, width * 0.22],
               styles, right_columns=(1, 2)),
    ]))

    chart = Image(BytesIO(data["daily_chart_png"]), width=width,
                  height=width * 620 / 1600)
    story.append(KeepTogether([
        Paragraph("Daily collections", styles["h2"]), chart,
    ]))

    insight_items = [(item["label"], item["value"]) for item in data["insights"]]
    insight_data = []
    for row in range(0, 4, 2):
        insight_data.append([
            Paragraph(f'<font color="#475569" size="8">{escape(insight_items[row][0])}</font><br/>'
                      f'<font color="#1E293B" size="11">{escape(insight_items[row][1])}</font>',
                      styles["card_label"]),
            Paragraph(f'<font color="#475569" size="8">{escape(insight_items[row + 1][0])}</font><br/>'
                      f'<font color="#1E293B" size="11">{escape(insight_items[row + 1][1])}</font>',
                      styles["card_label"]),
        ])
    story.append(Table(
        insight_data, colWidths=[(width - 8) / 2] * 2,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _PALE_BLUE),
            ("BOX", (0, 0), (-1, -1), 0.4, _BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ])))
    story.append(Paragraph("Management observations", styles["h2"]))
    for observation in data["observations"]:
        story.append(Paragraph(escape(observation), styles["body"]))
    story.append(Paragraph(escape(data["contribution_text"]), styles["body"]))

    def build(total_pages):
        buffer = BytesIO()

        def decorate(canvas, doc):
            _brand_header(
                canvas, data,
                ImageReader(BytesIO(data["logo_png"])),
                ImageReader(BytesIO(data["wave_png"])),
            )
            _footer(canvas, doc, total_pages)

        document = SimpleDocTemplate(
            buffer, pagesize=A4, leftMargin=_MARGIN, rightMargin=_MARGIN,
            topMargin=_TOP_MARGIN, bottomMargin=_MARGIN,
            title="QSPARK Revenue Collection Report",
        )
        document.build(deepcopy(story),
                       onFirstPage=decorate, onLaterPages=decorate)
        return buffer.getvalue()

    try:
        first_pass = build(1)
        match = re.search(rb"/Count\s+(\d+)\s*/Kids\s*\[[^\]]*\]\s*/Type\s*/Pages",
                          first_pass, re.S)
        total_pages = int(match.group(1)) if match else 1
        return build(total_pages) if total_pages != 1 else first_pass
    except ReportRenderError:
        raise
    except Exception as exc:
        raise ReportRenderError(f"PDF rendering failed: {exc}") from exc
